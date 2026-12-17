import os

from fastapi import FastAPI, Depends, HTTPException, File, UploadFile, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import engine, Base, SessionLocal, get_db, add_missing_columns
from . import models, schemas, utils
from .resume_parser import parse_resume_pdf, parse_resume_text
from .skills import SKILL_ALIASES, extract_skills, parse_skill_list, skill_in_text

# Create tables, and add any new columns to an existing database
Base.metadata.create_all(bind=engine)
add_missing_columns()

app = FastAPI(title="GetHired API")

# Allow frontend to talk to backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",   # Create React App
        "http://localhost:5173",   # Vite (React frontend)
        "http://localhost:8501",   # Streamlit
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============= HEALTH CHECKS =============

@app.get("/")
def read_root():
    return {"message": "GetHired API is running"}

@app.get("/health")
def health_check():
    return {"status": "ok"}

# ============= AUTH ENDPOINTS =============

@app.post("/auth/register", response_model=schemas.TokenResponse)
def register(user_data: schemas.UserRegister, db: Session = Depends(get_db)):
    """Register a new user"""
    
    # Check if user already exists
    existing_user = db.query(models.User).filter(models.User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Hash password and create user
    hashed_password = utils.hash_password(user_data.password)
    db_user = models.User(
        email=user_data.email,
        name=user_data.name,
        password=hashed_password
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    # Create token
    access_token = utils.create_access_token(db_user.id)
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": db_user.id,
            "email": db_user.email,
            "name": db_user.name,
            "created_at": db_user.created_at
        }
    }

@app.post("/auth/login", response_model=schemas.TokenResponse)
def login(user_data: schemas.UserLogin, db: Session = Depends(get_db)):
    """Login user"""
    
    # Find user
    db_user = db.query(models.User).filter(models.User.email == user_data.email).first()
    if not db_user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    # Check password
    if not utils.verify_password(user_data.password, db_user.password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    # Create token
    access_token = utils.create_access_token(db_user.id)
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": db_user.id,
            "email": db_user.email,
            "name": db_user.name,
            "created_at": db_user.created_at
        }
    }

# Reads "Authorization: Bearer <token>" and adds the Authorize button to /docs
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    """Get the logged-in user from the Authorization header"""
    unauthorized = HTTPException(
        status_code=401,
        detail="Not logged in or token expired",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    user_id = utils.decode_token(credentials.credentials)
    if not user_id:
        raise unauthorized

    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise unauthorized

    return user


def admin_emails() -> set[str]:
    return {e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()}


def require_admin(user: models.User = Depends(get_current_user)) -> models.User:
    """Only emails listed in ADMIN_EMAILS (backend/.env) may use admin endpoints"""
    if user.email.lower() not in admin_emails():
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

@app.get("/user/me", response_model=schemas.UserResponse)
def get_user(current_user: models.User = Depends(get_current_user)):
    """Get current user info"""
    return {
        "id": current_user.id,
        "email": current_user.email,
        "name": current_user.name,
        "created_at": current_user.created_at
    }

# ============= JOBS ENDPOINTS =============

def seed_sample_jobs(db: Session) -> int:
    """Add the sample jobs if the jobs table is empty. Returns how many were added."""
    if db.query(models.Job).count() > 0:
        return 0

    sample_jobs = [
        {
            "title": "Junior Python Developer",
            "company": "Tech Startup A",
            "description": "Looking for a junior developer with Python experience",
            "required_skills": "Python, FastAPI, SQLAlchemy, Git",
            "experience_level": "junior"
        },
        {
            "title": "ML Engineer",
            "company": "AI Company B",
            "description": "ML engineer for computer vision projects",
            "required_skills": "Python, Machine Learning, YOLOv8, PyTorch, OpenCV",
            "experience_level": "mid"
        },
        {
            "title": "Full Stack Developer",
            "company": "Startup C",
            "description": "Full stack developer for web applications",
            "required_skills": "Python, FastAPI, React, SQLAlchemy, JavaScript",
            "experience_level": "mid"
        },
        {
            "title": "AI/ML Internship",
            "company": "Tech Corp D",
            "description": "Internship in AI and machine learning",
            "required_skills": "Python, Machine Learning, Data Science",
            "experience_level": "junior"
        },
        {
            "title": "Backend Engineer",
            "company": "Fintech E",
            "description": "Backend engineer for financial systems",
            "required_skills": "Python, FastAPI, PostgreSQL, API Design",
            "experience_level": "mid"
        },
        {
            "title": "Computer Vision Intern",
            "company": "Robotics F",
            "description": "Computer vision internship for robotics",
            "required_skills": "Python, OpenCV, YOLOv8, Image Processing",
            "experience_level": "junior"
        }
    ]
    
    for job_data in sample_jobs:
        db.add(models.Job(**job_data))
    db.commit()
    return len(sample_jobs)


# Sample jobs are added automatically on startup, so local testing needs no admin step
with SessionLocal() as _db:
    seed_sample_jobs(_db)


@app.post("/admin/seed-jobs")
def seed_jobs(admin: models.User = Depends(require_admin), db: Session = Depends(get_db)):
    """Re-add the sample jobs if the table is empty (admin only)"""
    added = seed_sample_jobs(db)
    if added == 0:
        return {"message": f"{db.query(models.Job).count()} jobs already exist"}
    return {"message": f"Seeded {added} jobs"}

@app.get("/jobs", response_model=list[schemas.JobResponse])
def get_all_jobs(db: Session = Depends(get_db)):
    """Get all jobs"""
    jobs = db.query(models.Job).all()
    return [
        {
            "id": job.id,
            "title": job.title,
            "company": job.company,
            "description": job.description,
            "required_skills": job.required_skills,
            "experience_level": job.experience_level
        }
        for job in jobs
    ]

# ============= MATCHING ENDPOINT =============

def resume_full_text(resume: models.Resume) -> str:
    """Full resume text; older rows saved before raw_text existed fall back to the stored fields."""
    if resume.raw_text:
        return resume.raw_text
    return " ".join(filter(None, [resume.skills, resume.education, resume.experience]))


def resume_skill_set(resume: models.Resume) -> set[str]:
    """Skills stored at upload time, plus anything the dictionary finds in the full text."""
    return set(parse_skill_list(resume.skills)) | set(extract_skills(resume_full_text(resume)))


def compute_match(resume_skills: set[str], resume_text: str, job: models.Job) -> dict:
    """Compare the resume's skills with the job's required skills (whole-skill matching)."""
    required = parse_skill_list(job.required_skills)
    matched, missing = [], []
    for skill in required:
        known = skill in SKILL_ALIASES
        has_it = skill in resume_skills if known else skill_in_text(skill, resume_text)
        (matched if has_it else missing).append(skill)
    score = round(len(matched) / len(required) * 100) if required else 0
    return {"match_score": score, "matched_skills": matched, "missing_skills": missing}


def match_resume_to_job(resume: models.Resume, job: models.Job) -> dict:
    return compute_match(resume_skill_set(resume), resume_full_text(resume), job)

@app.get("/user/matches")
def get_job_matches(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get job matches for current user based on their resume"""
    
    
    # Get user's resume
    resume = db.query(models.Resume).filter(models.Resume.user_id == user.id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found. Please upload a resume first.")
    
    # Work out the resume's skills once, then compare against every job
    resume_text = resume_full_text(resume)
    resume_skills = resume_skill_set(resume)

    all_jobs = db.query(models.Job).all()
    matches = []

    for job in all_jobs:
        result = compute_match(resume_skills, resume_text, job)

        # Only return jobs with at least 20% match
        if result["match_score"] >= 20:
            matches.append({
                "id": job.id,
                "title": job.title,
                "company": job.company,
                "description": job.description,
                "required_skills": job.required_skills,
                "experience_level": job.experience_level,
                **result,
            })
    
    # Sort by match score (highest first)
    matches.sort(key=lambda x: x["match_score"], reverse=True)
    
    return {
        "user_id": user.id,
        "total_matches": len(matches),
        "matches": matches
    }

@app.get("/jobs/{job_id}/match-reasoning")
def get_match_reasoning(job_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get AI-generated reasoning for why user matches a specific job"""


    job = db.query(models.Job).filter(models.Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    resume = db.query(models.Resume).filter(models.Resume.user_id == user.id).first()
    if not resume:
        raise HTTPException(status_code=400, detail="Upload a resume first")

    match = match_resume_to_job(resume, job)
    match_score = match["match_score"]

    reasoning = utils.generate_match_reasoning(
        resume_text=resume_full_text(resume)[:4000],
        job_title=job.title,
        job_description=job.description,
        required_skills=job.required_skills,
        match_score=match_score,
        matched_skills=match["matched_skills"],
        missing_skills=match["missing_skills"],
    )

    return {
        "job_id": job.id,
        "job_title": job.title,
        "match_score": match_score,
        "matched_skills": match["matched_skills"],
        "missing_skills": match["missing_skills"],
        "reasoning": reasoning
    }

# ============= APPLICATION ENDPOINTS =============

@app.post("/jobs/{job_id}/apply")
def apply_to_job(job_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Apply to a job"""


    # Check job exists
    job = db.query(models.Job).filter(models.Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    # Prevent duplicate applications
    existing = db.query(models.Application).filter(
        models.Application.user_id == user.id,
        models.Application.job_id == job_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="You already applied to this job")

    # Get resume to calculate match score
    resume = db.query(models.Resume).filter(models.Resume.user_id == user.id).first()
    if not resume:
        raise HTTPException(status_code=400, detail="Upload a resume before applying")

    match_score = match_resume_to_job(resume, job)["match_score"]

    # Save application
    db_application = models.Application(
        user_id=user.id,
        job_id=job_id,
        match_score=match_score
    )
    db.add(db_application)
    db.commit()
    db.refresh(db_application)

    return {
        "id": db_application.id,
        "user_id": db_application.user_id,
        "job_id": db_application.job_id,
        "match_score": db_application.match_score,
        "applied_at": db_application.applied_at,
        "job_title": job.title,
        "company": job.company
    }

@app.get("/user/applications")
def get_my_applications(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get all applications for current user"""


    applications = db.query(models.Application).filter(
        models.Application.user_id == user.id
    ).order_by(models.Application.applied_at.desc()).all()

    result = []
    for app_record in applications:
        job = db.query(models.Job).filter(models.Job.id == app_record.job_id).first()
        result.append({
            "id": app_record.id,
            "job_id": app_record.job_id,
            "job_title": job.title if job else "Unknown",
            "company": job.company if job else "Unknown",
            "match_score": app_record.match_score,
            "applied_at": app_record.applied_at
        })

    return {
        "user_id": user.id,
        "total_applications": len(result),
        "applications": result
    }
    
# ============= RESUME ENDPOINTS =============

def resume_to_dict(resume: models.Resume) -> dict:
    return {
        "id": resume.id,
        "user_id": resume.user_id,
        "skills": resume.skills or "",
        "education": resume.education or "",
        "experience": resume.experience or "",
        "projects": resume.projects or "",
        "uploaded_at": resume.uploaded_at,
    }


def save_resume(db: Session, user: models.User, resume_data: dict) -> models.Resume:
    """Replace the user's resume with newly parsed data."""
    old_resume = db.query(models.Resume).filter(models.Resume.user_id == user.id).first()
    if old_resume:
        db.delete(old_resume)

    db_resume = models.Resume(user_id=user.id, **resume_data)
    db.add(db_resume)
    db.commit()
    db.refresh(db_resume)
    return db_resume

@app.post("/user/resume", response_model=schemas.ResumeResponse)
async def upload_resume(user: models.User = Depends(get_current_user), file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Upload and parse resume"""
    
    
    # Check file is PDF
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files allowed")
    
    # Parse resume (reads every page; keeps the full text)
    try:
        resume_data = parse_resume_pdf(await file.read())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return resume_to_dict(save_resume(db, user, resume_data))

@app.get("/user/resume", response_model=schemas.ResumeResponse)
def get_resume(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get user's resume"""
    
    resume = db.query(models.Resume).filter(models.Resume.user_id == user.id).first()
    
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    return resume_to_dict(resume)
@app.post("/user/resume-text", response_model=schemas.ResumeResponse)
def upload_resume_text(user: models.User = Depends(get_current_user), resume_text: str = Body(..., embed=True), db: Session = Depends(get_db)):
    """Upload resume as plain text (for testing without PDF).
    Send JSON in the request body: {"resume_text": "..."}"""

    if not resume_text.strip():
        raise HTTPException(status_code=400, detail="resume_text is empty")

    return resume_to_dict(save_resume(db, user, parse_resume_text(resume_text)))
