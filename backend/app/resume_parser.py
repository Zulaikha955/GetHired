"""
Resume parsing: PDF -> full text -> sections -> skills.

Nothing is thrown away: the full text is kept in `raw_text`, and the
education / experience / projects / skills sections are split out by their headings.
"""
import io
import re
from typing import BinaryIO

from pypdf import PdfReader

from .skills import extract_skills, join_skills

# Section headings people commonly use, mapped to our section names.
SECTION_HEADINGS: dict[str, list[str]] = {
    "skills": [
        "skills", "technical skills", "core skills", "key skills", "skills & tools",
        "skills and tools", "technologies", "tech stack", "tools", "tools & technologies",
        "tools and technologies", "technical expertise", "competencies", "core competencies",
    ],
    "education": ["education", "academic background", "academics", "academic qualifications", "qualifications"],
    "experience": [
        "experience", "work experience", "professional experience", "employment", "employment history",
        "work history", "internships", "internship", "internship experience", "research experience",
        "relevant experience",
    ],
    "projects": ["projects", "personal projects", "academic projects", "key projects", "selected projects", "project"],
    # Sections we recognise only so they stop the previous section; not stored separately.
    "other": [
        "summary", "profile", "professional summary", "objective", "career objective", "about me",
        "certifications", "certificates", "courses", "achievements", "awards", "honors",
        "languages", "interests", "hobbies", "activities", "extracurricular activities",
        "leadership", "volunteering", "publications", "references", "contact", "contact information",
    ],
}
_HEADING_LOOKUP = {h: section for section, headings in SECTION_HEADINGS.items() for h in headings}


def extract_text_from_pdf(file: BinaryIO | bytes) -> str:
    """Read every page of a PDF. Raises ValueError if the PDF can't be read or has no text."""
    data = file if isinstance(file, bytes) else file.read()
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [(page.extract_text() or "") for page in reader.pages]
    except Exception as e:  # corrupt / encrypted PDFs
        raise ValueError(f"Could not read PDF: {e}") from e
    text = "\n".join(pages)
    if not text.strip():
        raise ValueError("No text found in PDF. It may be a scanned image; please upload a text-based PDF.")
    return clean_text(text)


def clean_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r", "\n")
    text = text.replace("•", "\n• ").replace("", "\n• ")  # bullet glyphs -> new lines
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def _match_heading(line: str) -> tuple[str | None, str]:
    """If the line is a section heading, return (section, text after a colon on the same line)."""
    stripped = line.strip().strip("•-*#|").strip()
    if not stripped or len(stripped) > 60:
        return None, ""
    head, sep, rest = stripped.partition(":")
    key = re.sub(r"[^a-z&/ ]", "", head.lower()).strip()
    key = re.sub(r"\s+", " ", key)
    section = _HEADING_LOOKUP.get(key)
    if section is None:
        return None, ""
    if not sep and len(key.split()) > 4:
        return None, ""
    return section, rest.strip()


def split_sections(text: str) -> dict[str, str]:
    """Split resume text into sections by heading. Text before the first heading goes to 'header'."""
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.split("\n"):
        section, inline = _match_heading(line)
        if section:
            current = section
            sections.setdefault(current, [])
            if inline:
                sections[current].append(inline)
        else:
            sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip()}


def parse_resume_text(text: str) -> dict:
    """Turn resume text into the fields we store."""
    text = clean_text(text)
    sections = split_sections(text)
    skills = extract_skills(text, skills_section=sections.get("skills", ""))
    return {
        "raw_text": text,
        "skills": join_skills(skills),
        "education": sections.get("education", ""),
        "experience": sections.get("experience", ""),
        "projects": sections.get("projects", ""),
    }


def parse_resume_pdf(file: BinaryIO | bytes) -> dict:
    return parse_resume_text(extract_text_from_pdf(file))
