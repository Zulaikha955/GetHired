import os
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

# Read backend/.env into environment variables (GEMINI_API_KEY, SECRET_KEY, ...)
load_dotenv()

# Set SECRET_KEY in .env for anything beyond local testing; the fallback is public on GitHub.
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-change-me")
ALGORITHM = "HS256"

# A current Gemini model; override with GEMINI_MODEL in .env when Google releases newer ones.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
# Tried if the main model is overloaded or unavailable.
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash")

# Errors worth retrying: rate limit, server error, overloaded, timeout
RETRYABLE_CODES = {429, 500, 503, 504}
ATTEMPTS_PER_MODEL = 2


def hash_password(password: str) -> str:
    """Hash a password"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def create_access_token(user_id: int, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT token"""
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(days=7)

    to_encode = {"user_id": user_id, "exp": expire}
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def decode_token(token: str) -> Optional[int]:
    """Decode a JWT token and return user_id"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("user_id")
        return user_id
    except jwt.InvalidTokenError:
        return None


# ============= GEMINI MATCH REASONING =============

class MatchReasoning(BaseModel):
    """The structured answer we ask Gemini for (easy for the React frontend to display)."""
    fit_summary: str          # 2-3 sentences: overall, why this job fits or doesn't
    strengths: list[str]      # specific evidence from the resume
    gaps: list[str]           # missing skills / experience that matter for this job
    next_steps: list[str]     # concrete actions to close the gaps


_client: Optional[genai.Client] = None


def _get_client() -> Optional[genai.Client]:
    """Create the Gemini client on first use, so the app still starts without an API key."""
    global _client
    if _client is None and os.getenv("GEMINI_API_KEY"):
        _client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    return _client


def _fallback_reasoning(job_title: str, matched: list[str], missing: list[str], note: str) -> dict:
    """Rule-based explanation used when Gemini is unavailable, so the endpoint never breaks."""
    summary = (f"You have {len(matched)} of {len(matched) + len(missing)} required skills for {job_title}."
               if matched or missing else f"No required skills are listed for {job_title}.")
    return {
        "fit_summary": summary,
        "strengths": [f"Has {s}" for s in matched],
        "gaps": [f"Missing {s}" for s in missing],
        "next_steps": [f"Build a small project that uses {s}" for s in missing[:3]],
        "source": "rules",
        "note": note,
    }


def generate_match_reasoning(resume_text: str, job_title: str, job_description: str, required_skills: str,
                             match_score: int, matched_skills: list[str], missing_skills: list[str]) -> dict:
    """Ask Gemini to explain the match, grounded in the skill comparison we already computed."""
    client = _get_client()
    if client is None:
        return _fallback_reasoning(job_title, matched_skills, missing_skills,
                                   "GEMINI_API_KEY is not set in backend/.env")

    prompt = f"""You are a career advisor for students and junior candidates.
The candidate will read your answer in the app, so speak to them directly as "you" / "your"
(never use their name or "the candidate"). Explain how well they fit the job. Base every point on
the resume text and the skill comparison below; do not invent experience the resume does not show.

JOB
Title: {job_title}
Description: {job_description}
Required skills: {required_skills}

SKILL COMPARISON (computed by our system)
Score: {match_score}%
Matched: {", ".join(matched_skills) or "none"}
Missing: {", ".join(missing_skills) or "none"}

CANDIDATE RESUME
{resume_text}

Return:
- fit_summary: 2-3 sentences on the overall fit
- strengths: up to 4 specific strengths, citing projects or experience from the resume
- gaps: up to 4 gaps that matter for this job (missing skills, or skills listed but not shown in any project)
- next_steps: up to 3 concrete actions to close the most important gaps"""

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=MatchReasoning,
        temperature=0.3,
    )
    models_to_try = [m for m in dict.fromkeys([GEMINI_MODEL, GEMINI_FALLBACK_MODEL]) if m]
    last_error = "unknown error"

    for model in models_to_try:
        for attempt in range(1, ATTEMPTS_PER_MODEL + 1):
            try:
                response = client.models.generate_content(model=model, contents=prompt, config=config)
                result = MatchReasoning.model_validate_json(response.text).model_dump()
                result["source"] = model
                return result
            except errors.APIError as e:
                last_error = f"{model}: {e.code} {e.status or ''}".strip()
                if e.code in RETRYABLE_CODES:
                    if attempt < ATTEMPTS_PER_MODEL:
                        time.sleep(attempt)  # wait 1s, then try again
                        continue
                    break  # still failing: move on to the fallback model
                if e.code == 404:
                    break  # model not found: try the fallback model
                # 400 / 401 / 403: bad request or API key; another model won't help
                return _fallback_reasoning(job_title, matched_skills, missing_skills, f"Gemini request failed: {e}")
            except Exception as e:  # e.g. the model returned invalid JSON
                last_error = f"{model}: {e}"
                break

    return _fallback_reasoning(job_title, matched_skills, missing_skills,
                               f"Gemini unavailable after retries ({last_error})")
