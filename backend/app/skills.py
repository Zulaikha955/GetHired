"""
Skill dictionary + extraction.

Each canonical skill maps to the different ways people write it on a resume.
Matching uses word boundaries, so "Java" no longer matches inside "JavaScript".
"""
import re
from typing import Iterable

# canonical name -> aliases (lowercase). The canonical name itself is always an alias.
SKILL_ALIASES: dict[str, list[str]] = {
    # Programming languages
    "Python": ["python", "python3"],
    "Java": ["java"],
    "JavaScript": ["javascript", "js", "es6"],
    "TypeScript": ["typescript"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp"],
    "PHP": ["php"],
    "Kotlin": ["kotlin"],
    "Swift": ["swift", "swiftui"],
    "Dart": ["dart"],
    "Rust": ["rust"],
    "SQL": ["sql"],
    "MATLAB": ["matlab"],
    "Bash": ["bash", "shell scripting"],
    # Ambiguous short names: only taken from a Skills section, case-sensitive (see AMBIGUOUS)
    "C": [],
    "R": [],
    "Go": ["golang"],

    # Web / backend
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    "React": ["react", "react.js", "reactjs"],
    "Next.js": ["next.js", "nextjs"],
    "Angular": ["angular"],
    "Vue.js": ["vue", "vue.js", "vuejs"],
    "Node.js": ["node.js", "nodejs"],
    "Express.js": ["express.js", "expressjs"],
    "Tailwind CSS": ["tailwind", "tailwindcss", "tailwind css"],
    "Bootstrap": ["bootstrap"],
    "FastAPI": ["fastapi", "fast api"],
    "Django": ["django"],
    "Flask": ["flask"],
    "Spring Boot": ["spring boot", "springboot"],
    "Laravel": ["laravel"],
    ".NET": [".net", "asp.net", "dotnet"],
    "REST API": ["rest api", "rest apis", "restful", "restful api", "restful apis"],
    "GraphQL": ["graphql"],
    "API Design": ["api design"],
    "SQLAlchemy": ["sqlalchemy"],
    "Streamlit": ["streamlit"],

    # Databases
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "SQLite": ["sqlite"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "Firebase": ["firebase", "firestore"],
    "Supabase": ["supabase"],

    # Mobile
    "Flutter": ["flutter"],
    "React Native": ["react native"],
    "Android": ["android", "android studio"],
    "iOS": ["ios"],

    # AI / ML / data
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning", "dl"],
    "Computer Vision": ["computer vision"],
    "NLP": ["nlp", "natural language processing"],
    "Data Science": ["data science"],
    "Data Analysis": ["data analysis", "data analytics"],
    "PyTorch": ["pytorch", "torch"],
    "TensorFlow": ["tensorflow"],
    "Keras": ["keras"],
    "scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Matplotlib": ["matplotlib"],
    "OpenCV": ["opencv", "cv2"],
    "YOLOv8": ["yolov8", "yolo v8", "yolo", "ultralytics"],
    "SAM": ["segment anything"],
    "Hugging Face": ["hugging face", "huggingface", "transformers"],
    "LLM": ["llm", "llms", "large language models", "large language model"],
    "RAG": ["rag", "retrieval augmented generation", "retrieval-augmented generation"],
    "LangChain": ["langchain"],
    "LangGraph": ["langgraph"],
    "Agentic AI": ["agentic ai", "ai agents", "multi-agent"],
    "Prompt Engineering": ["prompt engineering"],
    "Vector Databases": ["vector database", "vector databases", "vector db", "chromadb", "chroma", "pinecone", "faiss", "pgvector"],
    "Gemini API": ["gemini", "gemini api"],
    "OpenAI API": ["openai", "openai api", "gpt-4", "chatgpt api"],
    "Image Processing": ["image processing"],
    "Data Labelling": ["data labelling", "data labeling", "annotation", "dataset labelling", "dataset labeling"],
    "Google Colab": ["colab", "google colab"],
    "Jupyter": ["jupyter", "jupyter notebook"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Excel": ["ms excel", "microsoft excel"],

    # DevOps / tools
    "Git": ["git"],
    "GitHub": ["github"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure"],
    "GCP": ["gcp", "google cloud"],
    "Linux": ["linux", "ubuntu"],
    "CI/CD": ["ci/cd", "github actions"],
    "Postman": ["postman"],

    # Design
    "Figma": ["figma"],
    "UI/UX Design": ["ui/ux", "ui ux", "ux design", "ui design", "user experience"],
    "Canva": ["canva"],

    # Other
    "OOP": ["oop", "object oriented programming", "object-oriented programming"],
    "Data Structures": ["data structures", "dsa", "data structures and algorithms"],
    "Agile": ["agile", "scrum"],
    "Unit Testing": ["unit testing", "pytest", "jest"],
}

# These collide with ordinary English, so we only accept them inside a Skills section,
# written exactly (case-sensitive) as a standalone token.
AMBIGUOUS = {"C": r"C", "R": r"R", "Go": r"Go"}

# Characters that count as "part of a word" for skill names (so C++ and C# work).
_WORD = r"A-Za-z0-9+#"


def _pattern(alias: str, case_sensitive: bool = False) -> re.Pattern:
    # not preceded by a word char; not followed by a word char or ".something" (so "Node.js" != "Node")
    body = re.escape(alias).replace(r"\ ", r"[\s\-]+")
    regex = rf"(?<![{_WORD}.]){body}(?![{_WORD}]|\.[A-Za-z0-9])"
    return re.compile(regex, 0 if case_sensitive else re.IGNORECASE)


# Pre-compile once at import time
_COMPILED: list[tuple[str, re.Pattern]] = []
_ALIAS_TO_CANONICAL: dict[str, str] = {}
for canonical, aliases in SKILL_ALIASES.items():
    names = set(a.lower() for a in aliases)
    if canonical not in AMBIGUOUS:
        names.add(canonical.lower())
    for alias in names:
        _ALIAS_TO_CANONICAL[alias] = canonical
        _COMPILED.append((canonical, _pattern(alias)))
_AMBIGUOUS_COMPILED = [(c, _pattern(p, case_sensitive=True)) for c, p in AMBIGUOUS.items()]
for c in AMBIGUOUS:
    _ALIAS_TO_CANONICAL[c.lower()] = c


def extract_skills(text: str, skills_section: str = "") -> list[str]:
    """Return canonical skill names found in the text, in dictionary order, no duplicates."""
    found: set[str] = set()
    for canonical, pattern in _COMPILED:
        if canonical not in found and pattern.search(text):
            found.add(canonical)
    # Ambiguous names (C, R, Go) only count when listed in the Skills section
    if skills_section:
        for canonical, pattern in _AMBIGUOUS_COMPILED:
            if pattern.search(skills_section):
                found.add(canonical)
    return [s for s in SKILL_ALIASES if s in found]


def canonicalize(skill: str) -> str:
    """Map a written skill ('reactjs', 'Postgres') to its canonical name; unknown skills pass through."""
    cleaned = skill.strip()
    return _ALIAS_TO_CANONICAL.get(cleaned.lower(), cleaned)


def parse_skill_list(skills: str | None) -> list[str]:
    """'Python, FastAPI , reactjs' -> ['Python', 'FastAPI', 'React'] (deduplicated, order kept)."""
    if not skills:
        return []
    out: list[str] = []
    for part in re.split(r"[,;\n|]", skills):
        if part.strip():
            name = canonicalize(part)
            if name not in out:
                out.append(name)
    return out


def skill_in_text(skill: str, text: str) -> bool:
    """Fallback for job skills that aren't in the dictionary: whole-word search in the resume text."""
    return bool(_pattern(skill.lower()).search(text))


def join_skills(skills: Iterable[str]) -> str:
    return ", ".join(skills)
