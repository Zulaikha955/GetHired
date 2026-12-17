"""Test settings: runs before any test imports the app.
Uses a throwaway database, so your real gethired.db is never touched, and never calls Gemini."""
import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp())
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["ADMIN_EMAILS"] = "admin@test.com"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-at-least-32-bytes-long"
os.environ["GEMINI_API_KEY"] = ""  # empty: load_dotenv() won't override it, so no real Gemini calls
