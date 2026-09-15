import bcrypt
import jwt
from datetime import datetime, timedelta
from typing import Optional
import google.generativeai as genai
import os

SECRET_KEY = "your-secret-key-change-this-in-production"
ALGORITHM = "HS256"

def hash_password(password: str) -> str:
    """Hash a password"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def create_access_token(user_id: int, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT token"""
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=7)
    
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

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

def generate_match_reasoning(resume_text: str, job_title: str, job_description: str, required_skills: str, match_score: int) -> str:
    """Use Gemini to explain why a resume matches (or doesn't match) a job"""

    model = genai.GenerativeModel("gemini-1.5-flash")

    prompt = f"""You are a career advisor. Briefly explain why this candidate's resume matches this job posting.

Job Title: {job_title}
Required Skills: {required_skills}
Job Description: {job_description}

Candidate Resume Summary: {resume_text}

Keyword Match Score: {match_score}%

In 2-3 sentences, explain the strengths of this match and any notable gaps. Be specific about which skills align and which are missing. Keep it concise and professional."""

    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        return f"Reasoning unavailable: {str(e)}"