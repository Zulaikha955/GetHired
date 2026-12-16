from pydantic import BaseModel
from typing import Optional
from datetime import datetime

# Auth schemas
class UserRegister(BaseModel):
    email: str
    name: str
    password: str

class UserLogin(BaseModel):
    email: str
    password: str

class UserResponse(BaseModel):
    id: int
    email: str
    name: str
    created_at: datetime
    
    class Config:
        from_attributes = True

class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

# Resume schemas
class ResumeResponse(BaseModel):
    id: int
    user_id: int
    skills: str
    education: str
    experience: str
    projects: Optional[str] = ""
    uploaded_at: datetime
    
    class Config:
        from_attributes = True

# Job schemas
class JobResponse(BaseModel):
    id: int
    title: str
    company: str
    description: str
    required_skills: str
    experience_level: str
    
    class Config:
        from_attributes = True

# Application schemas
class ApplicationResponse(BaseModel):
    id: int
    user_id: int
    job_id: int
    match_score: int
    applied_at: datetime
    job: JobResponse

    class Config:
        from_attributes = True