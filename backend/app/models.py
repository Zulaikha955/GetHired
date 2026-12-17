from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from datetime import datetime, timezone
from .database import Base


def utcnow() -> datetime:
    """Current UTC time (stored without timezone, as SQLite expects)"""
    return datetime.now(timezone.utc).replace(tzinfo=None)

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    name = Column(String)
    password = Column(String)
    created_at = Column(DateTime, default=utcnow)

class Resume(Base):
    __tablename__ = "resumes"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    raw_text = Column(Text)  # full extracted resume text (nothing thrown away)
    skills = Column(Text)  # comma-separated canonical skills, e.g. "Python, FastAPI, React"
    education = Column(Text)
    experience = Column(Text)
    projects = Column(Text)
    uploaded_at = Column(DateTime, default=utcnow)

class Job(Base):
    __tablename__ = "jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String)
    company = Column(String)
    description = Column(Text)
    required_skills = Column(Text)  # JSON
    experience_level = Column(String)  # junior, mid, senior
    created_at = Column(DateTime, default=utcnow)

class Application(Base):
    __tablename__ = "applications"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    job_id = Column(Integer, ForeignKey("jobs.id"))
    match_score = Column(Integer)  # 0-100
    applied_at = Column(DateTime, default=utcnow)
