"""Gemini calls are faked here, so these tests need no API key or internet."""
import json

from google.genai import errors

from app import utils

ARGS = dict(resume_text="Python, FastAPI", job_title="Backend Engineer", job_description="APIs",
            required_skills="Python, FastAPI, API Design", match_score=67,
            matched_skills=["Python", "FastAPI"], missing_skills=["API Design"])
GOOD = json.dumps({"fit_summary": "Good fit.", "strengths": ["FastAPI project"], "gaps": ["API Design"],
                   "next_steps": ["Design a REST API"]})


class FakeModels:
    """Fails with the given error codes in order, then succeeds."""
    def __init__(self, failures):
        self.failures, self.calls = list(failures), []

    def generate_content(self, model, contents, config):
        self.calls.append(model)
        if self.failures:
            code = self.failures.pop(0)
            raise errors.APIError(code, {"error": {"code": code, "message": "fake", "status": "FAKE"}})
        return type("Resp", (), {"text": GOOD})()


def run(monkeypatch, failures):
    fake = FakeModels(failures)
    monkeypatch.setattr(utils, "_get_client", lambda: type("Client", (), {"models": fake})())
    monkeypatch.setattr(utils.time, "sleep", lambda s: None)
    return utils.generate_match_reasoning(**ARGS), fake.calls


def test_success_first_try(monkeypatch):
    result, calls = run(monkeypatch, [])
    assert result["source"] == utils.GEMINI_MODEL and calls == [utils.GEMINI_MODEL]


def test_retries_when_overloaded(monkeypatch):
    result, calls = run(monkeypatch, [503])
    assert result["source"] == utils.GEMINI_MODEL and len(calls) == 2


def test_switches_to_fallback_model(monkeypatch):
    result, calls = run(monkeypatch, [503, 503])
    assert result["source"] == utils.GEMINI_FALLBACK_MODEL


def test_rules_when_everything_fails(monkeypatch):
    result, calls = run(monkeypatch, [503, 503, 503, 503])
    assert result["source"] == "rules" and len(calls) == 4


def test_bad_api_key_does_not_retry(monkeypatch):
    result, calls = run(monkeypatch, [401])
    assert result["source"] == "rules" and len(calls) == 1


def test_no_api_key(monkeypatch):
    monkeypatch.setattr(utils, "_get_client", lambda: None)
    assert utils.generate_match_reasoning(**ARGS)["source"] == "rules"
