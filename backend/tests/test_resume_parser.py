"""Run from the backend folder:  python -m pytest tests -q"""
from app.resume_parser import parse_resume_text, split_sections
from app.skills import extract_skills, parse_skill_list

SAMPLE = """Zulaikha Ghaffar
Islamabad, Pakistan | zulaikha@example.com

SUMMARY
AI student who likes to rest after building computer vision projects. Ready to go!

EDUCATION
BS Artificial Intelligence, COMSATS University Islamabad, 2023 - 2027

EXPERIENCE
Research Assistant, Department of AI
• Dataset labelling and data cleaning for computer vision research
• Paper reviews on agentic AI

PROJECTS
VisionAI Segmentation Studio - YOLOv8 + Segment Anything in a Streamlit app
GetHired - FastAPI backend with SQLAlchemy and Gemini API

SKILLS
Python, C, PyTorch, TensorFlow, OpenCV, Git, GitHub, reactjs, Postgres
"""


def test_sections_are_split():
    sections = split_sections(SAMPLE)
    assert "COMSATS" in sections["education"]
    assert "Research Assistant" in sections["experience"]
    assert "VisionAI" in sections["projects"]
    assert "PyTorch" in sections["skills"]


def test_nothing_is_thrown_away():
    parsed = parse_resume_text(SAMPLE)
    assert "Postgres" in parsed["raw_text"]  # last line of the resume is kept


def test_skills_found_anywhere_and_aliases_normalised():
    skills = parse_resume_text(SAMPLE)["skills"].split(", ")
    for expected in ["Python", "PyTorch", "OpenCV", "YOLOv8", "SAM", "Streamlit", "FastAPI",
                     "SQLAlchemy", "Gemini API", "React", "PostgreSQL", "Computer Vision",
                     "Agentic AI", "Data Labelling", "C"]:
        assert expected in skills, expected


def test_english_words_are_not_skills():
    # "rest", "go" and "C" in normal sentences are not REST API / Go / C
    skills = extract_skills("I need to rest. Ready to go! Grade C in the course.")
    assert skills == []


def test_java_does_not_match_javascript():
    assert extract_skills("JavaScript developer") == ["JavaScript"]
    assert "Java" not in extract_skills("JavaScript, TypeScript")


def test_cpp_and_csharp():
    assert extract_skills("C++ and C# developer") == ["C++", "C#"]


def test_parse_skill_list_normalises_job_skills():
    assert parse_skill_list("Python, reactjs , Postgres, Some New Skill") == [
        "Python", "React", "PostgreSQL", "Some New Skill"]
