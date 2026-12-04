"""
analyzer.py
===========
Core analysis and auto-fix engine for "AI CV Error Detection and Fix It".

The engine uses transparent, rule-based NLP (regular expressions plus curated
dictionaries) instead of a black-box model.  This makes the demo deterministic,
private, fully offline, and easy to explain in a university presentation.

Public API
----------
extract_text_from_upload(file)          -> plain text from a PDF or DOCX upload
analyze_cv(text, job_description="")    -> AnalysisResult
fix_cv(text, result=None)               -> FixResult
build_docx_bytes(text)                  -> bytes for the .docx download button
SAMPLE_CV                               -> deliberately broken demo CV
"""

from __future__ import annotations

import io
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Iterable

# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

SEVERITIES = ("Critical", "Warning", "Suggestion")
SEVERITY_ORDER = {name: index for index, name in enumerate(SEVERITIES)}
SEVERITY_WEIGHTS = {"Critical": 30, "Warning": 12, "Suggestion": 4}


@dataclass(frozen=True)
class Issue:
    """A single finding produced by the analyzer."""

    category: str
    severity: str
    title: str
    detail: str
    fix: str
    evidence: str = ""


@dataclass
class KeywordReport:
    """ATS keyword comparison between the CV and an optional job description."""

    job_description_used: bool
    coverage: float | None
    jd_keywords: list[str] = field(default_factory=list)
    matched: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    top_cv_keywords: list[str] = field(default_factory=list)


@dataclass
class AnalysisResult:
    """Everything the UI needs after analyzing one CV."""

    text: str
    score: int
    category_scores: dict[str, int]
    issues: list[Issue]
    stats: dict[str, Any]
    sections: dict[str, bool]
    keywords: KeywordReport

    @property
    def severity_counts(self) -> dict[str, int]:
        return {
            severity: sum(1 for issue in self.issues if issue.severity == severity)
            for severity in SEVERITIES
        }

    def issues_for(self, severity: str) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == severity]


@dataclass
class FixResult:
    """The rewritten CV plus a human-readable change log."""

    text: str
    changes: list[str] = field(default_factory=list)
    manual_actions: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

CATEGORIES: dict[str, float] = {
    "Contact & Essentials": 0.30,
    "Formatting & Readability": 0.20,
    "Language & Grammar": 0.20,
    "Action Verbs & Impact": 0.15,
    "ATS & Keywords": 0.15,
}

SECTION_ALIASES: dict[str, set[str]] = {
    "summary": {
        "summary", "professional summary", "career summary", "profile",
        "professional profile", "career objective", "objective", "about me",
        "personal statement", "sumary", "profle",
    },
    "education": {
        "education", "academic background", "academic qualifications",
        "qualifications", "education and training", "educaton", "eductaion",
    },
    "experience": {
        "experience", "work experience", "professional experience",
        "employment history", "work history", "internship experience",
        "internships", "work experiance", "work exprience", "experiance",
        "exprience", "professional experiance",
    },
    "projects": {
        "projects", "academic projects", "personal projects", "selected projects",
        "key projects", "projets",
    },
    "skills": {
        "skills", "technical skills", "core competencies", "competencies",
        "technical proficiencies", "technologies", "skill set", "skils",
        "technical skils",
    },
    "certifications": {
        "certifications", "certificates", "licenses", "licenses and certifications",
        "certifications and licenses",
    },
    "awards": {"awards", "honors", "honours", "achievements", "accomplishments"},
    "languages": {"languages", "language skills"},
}

STANDARD_HEADINGS: dict[str, set[str]] = {
    "summary": {"summary", "professional summary", "profile", "career objective", "objective"},
    "education": {"education", "academic background", "academic qualifications", "qualifications"},
    "experience": {
        "experience", "work experience", "professional experience",
        "employment history", "work history", "internships", "internship experience",
    },
    "projects": {"projects", "academic projects", "personal projects", "selected projects"},
    "skills": {
        "skills", "technical skills", "core competencies", "competencies",
        "technical proficiencies", "technologies",
    },
    "certifications": {
        "certifications", "certificates", "licenses", "licenses and certifications",
    },
    "awards": {"awards", "honors", "honours", "achievements"},
    "languages": {"languages"},
}

DISPLAY_HEADINGS = {
    "summary": "SUMMARY",
    "education": "EDUCATION",
    "experience": "EXPERIENCE",
    "projects": "PROJECTS",
    "skills": "SKILLS",
    "certifications": "CERTIFICATIONS",
    "awards": "AWARDS",
    "languages": "LANGUAGES",
}

BULLET_RE = re.compile(r"^\s*(?:[•▪◦‣·]|[-*–—])\s+")
PLACEHOLDER_RE = re.compile(r"\[[^\]\n]{2,90}\]")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(
    r"(?<![\d/])(?:"
    r"(?:\+\d{1,3}[\s.\-]?)?(?:\(\d{2,4}\)[\s.\-]?|\d{2,4}[\s.\-])\d{3,4}(?:[\s.\-]?\d{2,4})?"
    r"|\+?\d{10,15}"
    r")(?![\d/])"
)
LINKEDIN_RE = re.compile(r"\blinkedin\b", re.I)
GITHUB_RE = re.compile(r"\bgithub\b", re.I)

# Words that add no meaning when comparing a CV with a job advert.
STOPWORDS: set[str] = set("""
a about above after again against all am an and any are as at be because been
before being below between both but by can could did do does doing down during
each few for from further had has have having he her here hers herself him
himself his how i if in into is it its itself just me more most my myself no
nor not now of off on once only or other our ours ourselves out over own same
she should so some such than that the their theirs them themselves then there
these they this those through to too under until up very was we were what when
where which while who whom why will with would you your yours yourself
yourselves also etc via per within across among around
job jobs role roles position positions candidate candidates applicant applicants
company companies team teams work working works worked year years experience
experiences skill skills ability abilities knowledge understanding familiarity
proficiency proficient required require requires requirement requirements
preferred plus bonus responsibilities responsibility duties duty including
include includes included strong excellent good great must should will able
opportunity opportunities looking seeking seek join hiring apply application
applications benefits salary please contact email phone
""".split())

# Common CV keywords / technologies.  Used for ATS extraction and for building
# a skills section when one is missing.
KNOWN_KEYWORDS: list[str] = [
    "python", "java", "javascript", "typescript", "c++", "c#", "sql", "nosql",
    "html", "css", "react", "angular", "vue", "node.js", "django", "flask",
    "fastapi", "spring", "rest api", "graphql", "aws", "azure", "gcp",
    "docker", "kubernetes", "git", "github", "linux", "excel", "tableau",
    "power bi", "machine learning", "deep learning", "data analysis",
    "data science", "nlp", "computer vision", "project management", "agile",
    "scrum", "communication", "leadership", "problem solving", "teamwork",
    "time management", "customer service", "marketing", "seo", "accounting",
    "finance", "sales", "photoshop", "figma", "ui design", "ux design",
    "testing", "automation", "cybersecurity", "cloud", "devops", "research",
]

KEYWORD_ALIASES: dict[str, list[str]] = {
    "javascript": ["js"],
    "typescript": ["ts"],
    "machine learning": ["ml"],
    "artificial intelligence": ["ai"],
    "aws": ["amazon web services"],
    "gcp": ["google cloud"],
    "power bi": ["powerbi"],
    "postgresql": ["postgres"],
    "node.js": ["nodejs", "node"],
    "rest api": ["restful api", "rest apis"],
}

KEYWORD_DISPLAY = {
    "python": "Python", "java": "Java", "javascript": "JavaScript",
    "typescript": "TypeScript", "sql": "SQL", "nosql": "NoSQL", "html": "HTML",
    "css": "CSS", "react": "React", "angular": "Angular", "vue": "Vue",
    "node.js": "Node.js", "django": "Django", "flask": "Flask",
    "fastapi": "FastAPI", "spring": "Spring", "rest api": "REST API",
    "graphql": "GraphQL", "aws": "AWS", "azure": "Azure", "gcp": "GCP",
    "docker": "Docker", "kubernetes": "Kubernetes", "git": "Git",
    "github": "GitHub", "linux": "Linux", "excel": "Excel",
    "tableau": "Tableau", "power bi": "Power BI", "machine learning": "Machine Learning",
    "deep learning": "Deep Learning", "data analysis": "Data Analysis",
    "data science": "Data Science", "nlp": "NLP", "computer vision": "Computer Vision",
    "project management": "Project Management", "agile": "Agile", "scrum": "Scrum",
    "communication": "Communication", "leadership": "Leadership",
    "problem solving": "Problem Solving", "teamwork": "Teamwork",
    "time management": "Time Management", "customer service": "Customer Service",
    "marketing": "Marketing", "seo": "SEO", "accounting": "Accounting",
    "finance": "Finance", "sales": "Sales", "photoshop": "Photoshop",
    "figma": "Figma", "ui design": "UI Design", "ux design": "UX Design",
    "testing": "Testing", "automation": "Automation",
    "cybersecurity": "Cybersecurity", "cloud": "Cloud", "devops": "DevOps",
    "research": "Research",
}

SPELLING: dict[str, str] = {
    "acomplish": "accomplish", "acheive": "achieve", "achive": "achieve",
    "adress": "address", "alot": "a lot", "begining": "beginning",
    "buisness": "business", "collage": "college", "commited": "committed",
    "commitee": "committee", "comunication": "communication",
    "definately": "definitely", "developement": "development",
    "enviroment": "environment", "excellant": "excellent",
    "experiance": "experience", "exprience": "experience",
    "goverment": "government", "independant": "independent",
    "intersted": "interested", "langauge": "language",
    "maintainance": "maintenance", "managment": "management",
    "neccessary": "necessary", "occassion": "occasion", "occured": "occurred",
    "oppurtunity": "opportunity", "posess": "possess", "prefered": "preferred",
    "priviledge": "privilege", "profesional": "professional",
    "recomend": "recommend", "recieve": "receive", "refered": "referred",
    "responsable": "responsible", "responsiblity": "responsibility",
    "seperate": "separate", "succesful": "successful", "sucess": "success",
    "sucessful": "successful", "superviser": "supervisor", "teh": "the",
    "thier": "their", "tommorow": "tomorrow", "truely": "truly",
    "untill": "until", "usefull": "useful", "universaty": "university",
    "wich": "which", "writting": "writing", "wether": "whether",
    "skils": "skills", "degre": "degree", "degreee": "degree",
    "recieved": "received", "analize": "analyze", "analised": "analyzed",
    "publically": "publicly", "reccomend": "recommend", "seperated": "separated",
    "freind": "friend", "beleive": "believe", "calender": "calendar",
    "excelent": "excellent", "indipendent": "independent", "persue": "pursue",
    "proffesional": "professional", "responsibilty": "responsibility",
    "succesfully": "successfully", "thourough": "thorough", "withing": "within",
    "accross": "across", "arguement": "argument", "basicly": "basically",
    "carefull": "careful", "collegue": "colleague", "comittee": "committee",
    "completly": "completely", "concensus": "consensus", "coordonate": "coordinate",
    "dependancy": "dependency", "descision": "decision", "diferent": "different",
    "dissapoint": "disappoint", "embarass": "embarrass", "existance": "existence",
    "familar": "familiar", "finaly": "finally", "foriegn": "foreign",
    "fourty": "forty", "guarentee": "guarantee", "harrass": "harass",
    "immediatly": "immediately", "knowlege": "knowledge", "liason": "liaison",
    "libary": "library", "maintenence": "maintenance", "millenium": "millennium",
    "noticable": "noticeable", "occurence": "occurrence", "persistant": "persistent",
    "posession": "possession", "prefering": "preferring",
    "pronounciation": "pronunciation", "recomendation": "recommendation",
    "referance": "reference", "remeber": "remember", "resistence": "resistance",
    "seperately": "separately", "tendancy": "tendency", "threshhold": "threshold",
    "transfered": "transferred", "unforseen": "unforeseen", "usualy": "usually",
    "vaccuum": "vacuum", "vehical": "vehicle", "writeing": "writing",
    "youself": "yourself", "sucesses": "successes", "managable": "manageable",
}

WEAK_PHRASES: list[str] = [
    "responsible for", "worked on", "worked with", "helped with", "helped to",
    "assisted with", "assisted in", "duties included", "in charge of",
    "was tasked with", "participated in", "was involved in", "involved in",
    "handled", "made sure",
]

STRONG_VERBS: set[str] = set("""
achieved adapted administered analyzed automated built collaborated
communicated conducted contributed coordinated created delivered designed
developed directed documented drove enhanced established evaluated executed
facilitated generated implemented improved increased initiated led launched
maintained managed mentored negotiated optimized organized owned performed
planned presented produced reduced researched resolved reviewed saved
streamlined supervised supported tested trained transformed
""".split())

WEAK_START_VERBS: set[str] = set("""
assisted did duties handled helped involved made participated responsible
supported tasked worked
""".split())

CLICHES: dict[str, str] = {
    "hard working": "diligent",
    "hard-working": "diligent",
    "team player": "collaborative team member",
    "go-getter": "self-starter",
    "think outside the box": "solve problems creatively",
    "detail oriented": "detail-oriented",
    "results driven": "results-focused",
    "results-driven": "results-focused",
}

GRAMMAR_FIXES: dict[str, str] = {
    "should of": "should have",
    "could of": "could have",
    "would of": "would have",
    "must of": "must have",
    "more better": "better",
    "most best": "best",
    "amount of people": "number of people",
    "less people": "fewer people",
    "different than": "different from",
}

SAMPLE_CV = """JOHN DOE
john.doe@gmail,com
i am a final year computer science student at the University of Lagos. i am hard working and a team player. i have experiance in python, java and sql.

EDUCATION
BSc Computer Science, University of Lagos, 2021 - 2025

WORK EXPERIANCE
Intern at Tech Solutions Ltd, Lagos (2023)
worked on a web application for a local business. responsible for developing the front end using react. helped with testing and bug fixing. was responsible for comunication with the client.

PROJECTS
Student Attendance System | Python, Django
developed a student attendance system using python and django. it was created by me and 2 other students.

SKILLS
python, javascript, react, sql, git"""

# ---------------------------------------------------------------------------
# Basic text helpers
# ---------------------------------------------------------------------------

_TYPOGRAPHY = {
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2013": "-", "\u2014": "-", "\u2022": "•", "\u00a0": " ",
    "\u200b": "", "\ufeff": "", "\t": "    ",
}


def normalize_text(text: str) -> str:
    """Normalize line endings, smart punctuation, and stray whitespace."""
    if not text:
        return ""
    for old, new in _TYPOGRAPHY.items():
        text = text.replace(old, new)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'+#.-]+\b", text))


def _words(text: str) -> list[str]:
    return re.findall(r"\b[\w'+#.-]+\b", text)


def _sentences(text: str) -> list[str]:
    chunks = re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text).strip())
    return [chunk.strip() for chunk in chunks if len(_words(chunk)) >= 3]


def _syllables(word: str) -> int:
    word = re.sub(r"[^a-z]", "", word.lower())
    if not word:
        return 0
    if len(word) <= 3:
        return 1
    word = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", word)
    word = re.sub(r"^y", "", word)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", word)))


def flesch_reading_ease(text: str) -> float:
    words = _words(text)
    sentences = _sentences(text)
    if not words or not sentences:
        return 0.0
    syllables = sum(_syllables(word) for word in words)
    score = 206.835 - 1.015 * (len(words) / len(sentences)) - 84.6 * (syllables / len(words))
    return round(max(0.0, min(100.0, score)), 1)


def _match_case(original: str, replacement: str) -> str:
    if original.isupper():
        return replacement.upper()
    if original[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


def _canonical_heading(line: str) -> str | None:
    """Return the section key if this line is a recognised CV heading."""
    raw = line.strip()
    if not raw or raw[:1] in {"•", "▪", "◦", "‣", "·"}:
        return None
    raw = raw.lstrip("#").strip()
    if raw[:1] in {"-", "*"} and raw[1:2] == " ":
        return None
    raw = re.sub(r"[*_`]+", "", raw).strip().rstrip(":").strip()
    raw = re.sub(r"\([^)]*\)", "", raw).strip()
    if not raw or len(raw) > 55 or raw.endswith("."):
        return None
    if len(raw.split()) > 7:
        return None
    low = re.sub(r"[^a-z&/ ]+", " ", raw.lower())
    low = re.sub(r"\s+", " ", low).strip()
    for key, aliases in SECTION_ALIASES.items():
        if low in aliases:
            return key
    return None


def _split_sections(text: str) -> tuple[list[str], list[dict[str, Any]]]:
    """Split a CV into its preamble and a list of heading/body sections."""
    preamble: list[str] = []
    sections: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for line in text.splitlines():
        key = _canonical_heading(line)
        if key:
            if current is not None:
                sections.append(current)
            current = {"key": key, "heading": line.strip(), "lines": []}
        elif current is None:
            preamble.append(line)
        else:
            current["lines"].append(line)

    if current is not None:
        sections.append(current)
    return preamble, sections


def _section_text(text: str, keys: Iterable[str]) -> str:
    wanted = set(keys)
    _, sections = _split_sections(text)
    parts: list[str] = []
    for section in sections:
        if section["key"] in wanted:
            parts.append("\n".join(section["lines"]))
    return "\n".join(parts)


def _bullet_lines(text: str) -> list[str]:
    return [BULLET_RE.sub("", line).strip() for line in text.splitlines() if BULLET_RE.match(line)]


def _has_metric(line: str) -> bool:
    """True when a bullet contains a number that is not simply a year."""
    cleaned = re.sub(r"\b(?:19|20)\d{2}\b", "", line)
    return bool(re.search(r"\d", cleaned))


# ---------------------------------------------------------------------------
# Contact / profile detection
# ---------------------------------------------------------------------------

def _find_phone(text: str) -> str | None:
    for match in PHONE_RE.finditer(text):
        candidate = match.group(0).strip(" .,-|")
        digits = re.sub(r"\D", "", candidate)
        if not 7 <= len(digits) <= 15:
            continue
        parts = re.findall(r"\d+", candidate)
        if len(parts) >= 2 and all(len(part) == 4 and part[:2] in {"19", "20"} for part in parts):
            continue  # a year range such as 2021 - 2025
        if len(parts) == 1 and len(parts[0]) == 4:
            continue
        return candidate
    return None


def _has_malformed_email(text: str) -> bool:
    pattern = re.compile(
        r"\b[\w.+\-]+\s*(?:@\s*)?(?:gmail|yahoo|outlook|hotmail|icloud)"
        r"\s*[,.;]\s*(?:com|net|org)\b",
        re.I,
    )
    return bool(pattern.search(text))


def _profile(text: str) -> dict[str, Any]:
    email_match = EMAIL_RE.search(text)
    return {
        "email": email_match.group(0) if email_match else None,
        "phone": _find_phone(text),
        "linkedin": bool(LINKEDIN_RE.search(text)),
        "github": bool(GITHUB_RE.search(text)),
    }


# ---------------------------------------------------------------------------
# Upload handling
# ---------------------------------------------------------------------------

def extract_text_from_upload(uploaded_file: Any) -> str:
    """Extract plain text from a Streamlit PDF or DOCX upload."""
    name = str(getattr(uploaded_file, "name", "")).lower()
    try:
        uploaded_file.seek(0)
    except Exception:
        pass
    data = uploaded_file.read()
    if not data:
        raise ValueError("The uploaded file is empty.")

    if name.endswith(".pdf"):
        try:
            from pypdf import PdfReader
        except ImportError as exc:  # pragma: no cover - dependency guard
            raise ValueError("PDF support requires the 'pypdf' package.") from exc
        try:
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception as exc:
            raise ValueError("Could not read this PDF. Try exporting it again as PDF.") from exc
    elif name.endswith(".docx"):
        try:
            from docx import Document
        except ImportError as exc:  # pragma: no cover - dependency guard
            raise ValueError("DOCX support requires the 'python-docx' package.") from exc
        try:
            document = Document(io.BytesIO(data))
        except Exception as exc:
            raise ValueError("Could not read this DOCX file. It may be corrupted.") from exc
        parts = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                if any(cells):
                    parts.append(" | ".join(cells))
        text = "\n".join(parts)
    else:
        raise ValueError("Unsupported file type. Please upload a PDF or DOCX file.")

    text = normalize_text(text.replace("\x00", ""))
    if word_count(text) < 10:
        raise ValueError(
            "No readable text was found. If this is a scanned PDF, run OCR or paste the text instead."
        )
    return text


# ---------------------------------------------------------------------------
# Keyword extraction (ATS)
# ---------------------------------------------------------------------------

_ALIAS_LOOKUP: dict[str, str] = {keyword: keyword for keyword in KNOWN_KEYWORDS}
for _canonical, _aliases in KEYWORD_ALIASES.items():
    for _alias in _aliases:
        _ALIAS_LOOKUP[_alias] = _canonical
_KNOWN_MULTIWORD = {keyword for keyword in KNOWN_KEYWORDS if " " in keyword}


def _normalize_for_match(text: str) -> str:
    return re.sub(r"[^a-z0-9+#.]+", " ", text.lower()).strip()


def _keyword_in_text(text_norm: str, keyword: str) -> bool:
    """Match a keyword (plus its aliases) against already-normalised text."""
    variants = [keyword] + KEYWORD_ALIASES.get(keyword, [])
    for variant in variants:
        variant_norm = _normalize_for_match(variant)
        if not variant_norm:
            continue
        if " " in variant_norm:
            if variant_norm in text_norm:
                return True
        else:
            pattern = rf"(?<![a-z0-9]){re.escape(variant_norm)}(?![a-z0-9])"
            if re.search(pattern, text_norm):
                return True
    return False


def _extract_keywords(text: str, limit: int = 18) -> list[str]:
    """Rank the most useful ATS keywords in a piece of text."""
    text_norm = _normalize_for_match(text)
    if not text_norm:
        return []

    tokens = [token.strip(".") for token in text_norm.split() if token.strip(".")]
    unigrams: Counter[str] = Counter()
    for token in tokens:
        if len(token) < 3 or token.isdigit() or token in STOPWORDS:
            continue
        canonical = _ALIAS_LOOKUP.get(token, token)
        unigrams[canonical] += 1

    bigrams: Counter[str] = Counter()
    for left, right in zip(tokens, tokens[1:]):
        if left in STOPWORDS or right in STOPWORDS:
            continue
        if len(left) < 3 or len(right) < 3:
            continue
        if left.isdigit() or right.isdigit():
            continue
        phrase = f"{left} {right}"
        if phrase in _KNOWN_MULTIWORD:
            bigrams[phrase] += 1

    known_found = [
        keyword for keyword in KNOWN_KEYWORDS
        if _keyword_in_text(text_norm, keyword)
    ]
    known_ranked = sorted(
        known_found,
        key=lambda keyword: (-(unigrams.get(keyword, 0) + bigrams.get(keyword, 0)), keyword),
    )

    ranked: list[tuple[str, float]] = []
    for keyword in known_ranked:
        frequency = unigrams.get(keyword, 0) + bigrams.get(keyword, 0)
        ranked.append((keyword, frequency + 4.0))
    for phrase, count in bigrams.items():
        if phrase not in known_found:
            ranked.append((phrase, count * 1.8))
    for token, count in unigrams.items():
        if token not in known_found:
            ranked.append((token, float(count)))
    ranked.sort(key=lambda item: (-item[1], item[0]))

    selected: list[str] = []
    multiword_selected: list[str] = []
    for keyword, _score in ranked:
        if keyword in selected:
            continue
        components = keyword.split()
        if len(components) == 1 and any(
            keyword in phrase.split() for phrase in multiword_selected
        ):
            continue
        selected.append(keyword)
        if len(components) > 1:
            multiword_selected.append(keyword)
        if len(selected) >= limit:
            break
    return selected


def _keyword_report(cv_text: str, job_description: str) -> KeywordReport:
    top_cv_keywords = _extract_keywords(cv_text, limit=10)
    jd = (job_description or "").strip()
    if not jd:
        return KeywordReport(
            job_description_used=False,
            coverage=None,
            top_cv_keywords=top_cv_keywords,
        )

    jd_keywords = _extract_keywords(jd, limit=18)
    cv_norm = _normalize_for_match(cv_text)
    matched = [keyword for keyword in jd_keywords if _keyword_in_text(cv_norm, keyword)]
    missing = [keyword for keyword in jd_keywords if keyword not in matched]
    coverage = round(100.0 * len(matched) / len(jd_keywords), 1) if jd_keywords else 0.0
    return KeywordReport(
        job_description_used=True,
        coverage=coverage,
        jd_keywords=jd_keywords,
        matched=matched,
        missing=missing,
        top_cv_keywords=top_cv_keywords,
    )


def display_keyword(keyword: str) -> str:
    """Return a presentation-friendly spelling for a keyword."""
    return KEYWORD_DISPLAY.get(keyword, keyword.title())


# ---------------------------------------------------------------------------
# Detection helpers
# ---------------------------------------------------------------------------

_SPELLING_REGEX = re.compile(
    r"\b(" + "|".join(sorted((re.escape(key) for key in SPELLING), key=len, reverse=True)) + r")\b",
    re.I,
)
_PASSIVE_REGEX = re.compile(
    r"\b(?:was|were|is|are|been|being|be)\s+"
    r"(?:\w+ed|built|made|done|written|shown|given|taken|chosen|driven|led|"
    r"held|found|kept|left|sent|set|run)\b",
    re.I,
)
_FIRST_PERSON_REGEX = re.compile(r"\b(?:I|i|me|my|mine|myself|we|our|ours)\b", re.I)
_DOUBLE_WORD_REGEX = re.compile(r"\b([A-Za-z]+)\s+\1\b", re.I)
_WEAK_REGEX = re.compile(
    r"\b(?:" + "|".join(re.escape(phrase) for phrase in sorted(WEAK_PHRASES, key=len, reverse=True)) + r")\b",
    re.I,
)

SECTION_LABELS = {
    "email": "Email",
    "phone": "Phone",
    "linkedin": "LinkedIn",
    "github": "GitHub",
    "summary": "Summary",
    "education": "Education",
    "experience": "Experience",
    "projects": "Projects",
    "skills": "Skills",
}


def score_verdict(score: int) -> tuple[str, str, str]:
    """Return (label, colour, one-line advice) for a health score."""
    if score >= 85:
        return "Excellent", "#16a34a", "This CV is well structured and ready for tailoring."
    if score >= 70:
        return "Good", "#2563eb", "A solid CV. Fix the remaining warnings to stand out."
    if score >= 50:
        return "Needs work", "#d97706", "Several important issues are holding this CV back."
    return "High risk", "#dc2626", "Recruiters and ATS software may reject this CV."


def _spelling_hits(text: str) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    seen: set[str] = set()
    for match in _SPELLING_REGEX.finditer(text):
        wrong = match.group(0)
        key = wrong.lower()
        if key in seen:
            continue
        seen.add(key)
        hits.append((wrong, SPELLING[key]))
    return hits


def _first_person_hits(text: str) -> list[str]:
    return [match.group(0) for match in _FIRST_PERSON_REGEX.finditer(text)]


def _evidence_line(text: str, pattern: re.Pattern[str]) -> str:
    for line in text.splitlines():
        if pattern.search(line):
            clean = line.strip()
            return clean[:160] + ("..." if len(clean) > 160 else "")
    return ""


def _cliche_hits(text: str) -> list[str]:
    found: list[str] = []
    for phrase in CLICHES:
        if re.search(rf"\b{re.escape(phrase)}\b", text, re.I):
            found.append(phrase)
    return found


def _grammar_hits(text: str) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    for wrong, right in GRAMMAR_FIXES.items():
        if re.search(rf"\b{re.escape(wrong)}\b", text, re.I):
            hits.append((wrong, right))
    return hits


def _weak_phrase_hits(text: str) -> list[str]:
    return [match.group(0).lower() for match in _WEAK_REGEX.finditer(text)]


def _double_word_hits(text: str) -> list[str]:
    return [match.group(0) for match in _DOUBLE_WORD_REGEX.finditer(text)]


def _known_skills(text: str) -> list[str]:
    text_norm = _normalize_for_match(text)
    return [keyword for keyword in KNOWN_KEYWORDS if _keyword_in_text(text_norm, keyword)]


def _nonstandard_headings(text: str) -> list[str]:
    _, sections = _split_sections(text)
    bad: list[str] = []
    for section in sections:
        clean = re.sub(r"[^a-z ]+", " ", section["heading"].lower())
        clean = re.sub(r"\s+", " ", clean).strip()
        if clean not in STANDARD_HEADINGS.get(section["key"], set()):
            bad.append(section["heading"].strip())
    return sorted(set(bad))


def _detected_sections(text: str, profile: dict[str, Any] | None = None) -> dict[str, bool]:
    _, sections = _split_sections(text)
    keys = {section["key"] for section in sections}
    profile = profile or _profile(text)
    return {
        "email": bool(profile["email"]),
        "phone": bool(profile["phone"]),
        "linkedin": bool(profile["linkedin"]),
        "github": bool(profile["github"]),
        "summary": "summary" in keys,
        "education": "education" in keys,
        "experience": "experience" in keys,
        "projects": "projects" in keys,
        "skills": "skills" in keys,
    }


def _strong_bullet_ratio(text: str) -> tuple[float, int]:
    bullets = _bullet_lines(text)
    if not bullets:
        return 0.0, 0
    strong = 0
    for bullet in bullets:
        words = _words(bullet)
        if not words:
            continue
        first = words[0].lower()
        if first in STRONG_VERBS or first in {"co-created", "experienced"}:
            strong += 1
    return round(strong / len(bullets), 2), len(bullets)


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------

def analyze_cv(text: str, job_description: str = "") -> AnalysisResult:
    """Analyze a CV and return a score, issues, statistics, and ATS report."""
    cleaned = normalize_text(text)
    if not cleaned.strip():
        empty_stats = {
            "words": 0, "characters": 0, "non_empty_lines": 0, "bullets": 0,
            "sentences": 0, "reading_time_min": 0, "avg_sentence_words": 0.0,
            "flesch": 0.0, "section_count": 0, "skills_found": [],
        }
        issue = Issue(
            "Contact & Essentials", "Critical", "No CV content",
            "The CV appears to be empty.",
            "Upload a CV, paste your text, or load the sample CV.",
        )
        return AnalysisResult(
            text="", score=0,
            category_scores={category: 0 for category in CATEGORIES},
            issues=[issue], stats=empty_stats,
            sections={key: False for key in SECTION_LABELS},
            keywords=KeywordReport(False, None),
        )

    issues: list[Issue] = []

    def add(
        category: str, severity: str, title: str, detail: str, fix: str, evidence: str = ""
    ) -> None:
        issues.append(Issue(category, severity, title, detail, fix, evidence))

    profile = _profile(cleaned)
    sections = _detected_sections(cleaned, profile)
    _, section_list = _split_sections(cleaned)
    words = word_count(cleaned)
    bullets = _bullet_lines(cleaned)
    sentences = _sentences(cleaned)
    readability = flesch_reading_ease(cleaned)
    known_skills = _known_skills(cleaned)
    experience_text = _section_text(cleaned, ["experience"])
    has_experience_or_projects = sections["experience"] or sections["projects"]

    stats = {
        "words": words,
        "characters": len(cleaned),
        "non_empty_lines": sum(1 for line in cleaned.splitlines() if line.strip()),
        "bullets": len(bullets),
        "sentences": len(sentences),
        "reading_time_min": max(1, round(words / 200)),
        "avg_sentence_words": round(words / max(1, len(sentences)), 1),
        "flesch": readability,
        "section_count": len({section["key"] for section in section_list}),
        "skills_found": known_skills[:10],
    }

    # --- Contact & essentials ------------------------------------------------
    if not profile["email"]:
        if _has_malformed_email(cleaned):
            add(
                "Contact & Essentials", "Critical", "Email address looks malformed",
                "An email-like string was found, but it is not a valid address. "
                "Recruiters and ATS parsers may be unable to contact you.",
                "Write a valid address such as firstname.lastname@example.com "
                "(use '@' and '.', not commas).",
                _evidence_line(cleaned, re.compile(r"gmail|yahoo|outlook|hotmail", re.I)),
            )
        else:
            add(
                "Contact & Essentials", "Critical", "Missing email address",
                "No valid email address could be found. Email is the primary way "
                "recruiters contact candidates.",
                "Add a professional email address near the top of the CV.",
            )
    if not profile["phone"]:
        add(
            "Contact & Essentials", "Critical", "Missing phone number",
            "No phone number was detected. Some recruiters and ATS profiles "
            "require a contact number.",
            "Add a phone number with its country code, for example +1 (555) 123-4567.",
        )
    if not profile["linkedin"] and not profile["github"]:
        add(
            "Contact & Essentials", "Warning", "No LinkedIn or GitHub link",
            "Neither a LinkedIn profile nor a GitHub portfolio was found. "
            "These give recruiters a way to verify your work.",
            "Add at least one professional link near your contact details.",
        )
    if not sections["summary"]:
        add(
            "Contact & Essentials", "Suggestion", "No professional summary",
            "A short summary at the top helps recruiters understand your target "
            "role and strongest skills in seconds.",
            "Add a 2-3 sentence summary focused on your target role.",
        )
    if not sections["education"]:
        add(
            "Contact & Essentials", "Critical", "Missing Education section",
            "No education section was detected. Education is essential for "
            "students and early-career applicants.",
            "Add an EDUCATION section with your degree, institution, and dates.",
        )
    if not sections["skills"]:
        add(
            "Contact & Essentials", "Critical", "Missing Skills section",
            "No skills section was detected. Recruiters and ATS software scan "
            "this section for role-specific keywords.",
            "Add a SKILLS section with 6-10 relevant technical and soft skills.",
        )
    if not has_experience_or_projects:
        add(
            "Contact & Essentials", "Critical", "No Experience or Projects section",
            "Neither work experience nor projects were detected. Practical "
            "evidence is one of the strongest parts of a CV.",
            "Add an EXPERIENCE or PROJECTS section with 2-4 achievement bullets.",
        )
    elif not sections["projects"] and not sections["experience"]:
        add(
            "Contact & Essentials", "Suggestion", "No projects section",
            "Projects are not required when you have strong experience, but "
            "they are useful for demonstrating practical skills.",
            "Consider adding 1-2 relevant academic or personal projects.",
        )
    placeholders = PLACEHOLDER_RE.findall(cleaned)
    if placeholders:
        examples = ", ".join(placeholders[:3])
        add(
            "Contact & Essentials", "Suggestion", "Placeholder text still present",
            f"Found {len(placeholders)} bracketed placeholder(s): {examples}.",
            "Replace every [placeholder] with your real information before sending the CV.",
        )

    # --- Formatting & readability -------------------------------------------
    if words < 60:
        add(
            "Formatting & Readability", "Critical", "CV is far too short",
            f"The CV contains only {words} words. It lacks enough evidence for a recruiter.",
            "Expand your education, experience, projects, and skills with concrete details.",
        )
    elif words < 120:
        add(
            "Formatting & Readability", "Warning", "CV is quite short",
            f"The CV contains about {words} words. It may look thin for most roles.",
            "Add specific achievements, tools used, and outcomes to reach 250-600 words.",
        )
    elif words > 1500:
        add(
            "Formatting & Readability", "Critical", "CV is excessively long",
            f"The CV contains about {words} words, far beyond the 1-2 page norm.",
            "Cut older or irrelevant content and keep the strongest achievements.",
        )
    elif words > 1000:
        add(
            "Formatting & Readability", "Warning", "CV is very long",
            f"The CV contains about {words} words. Recruiters usually skim for 6-10 seconds.",
            "Trim to 1-2 pages and remove duplicated or low-value content.",
        )

    if has_experience_or_projects:
        if not bullets:
            add(
                "Formatting & Readability", "Critical", "No bullet points found",
                "Experience and project content appears as paragraphs. Bullet "
                "points are easier to scan and are expected on modern CVs.",
                "Convert each achievement into its own bullet starting with a strong verb.",
            )
        elif len(bullets) < 3 and words > 120:
            add(
                "Formatting & Readability", "Suggestion", "Very few bullet points",
                f"Only {len(bullets)} bullet point(s) were detected.",
                "Use 3-6 achievement bullets for each experience or project entry.",
            )

    long_bullets = [bullet for bullet in bullets if len(_words(bullet)) > 45]
    if long_bullets:
        add(
            "Formatting & Readability", "Warning", "Bullet points are too long",
            f"{len(long_bullets)} bullet(s) contain more than 45 words.",
            "Keep each bullet to 1-2 lines (roughly 12-30 words) and focus on one result.",
        )

    dense_lines = [
        line.strip() for line in cleaned.splitlines()
        if len(_words(line)) > 55
        and not _canonical_heading(line)
        and not BULLET_RE.match(line)
    ]
    if dense_lines:
        add(
            "Formatting & Readability", "Warning", "Dense paragraph detected",
            "At least one paragraph contains more than 55 words, making the CV hard to scan.",
            "Break long paragraphs into short bullet points.",
        )

    caps_lines = [
        line.strip() for line in cleaned.splitlines()
        if len(_words(line)) >= 5
        and line.strip().isupper()
        and not _canonical_heading(line)
    ]
    if caps_lines:
        add(
            "Formatting & Readability", "Suggestion", "ALL CAPS sentence found",
            "Long stretches of uppercase text reduce readability and may read as shouting.",
            "Use normal sentence case; reserve capitals for headings.",
            caps_lines[0][:160],
        )

    if sections["experience"] and not re.search(r"\b(?:19|20)\d{2}\b", experience_text):
        add(
            "Formatting & Readability", "Warning", "Experience has no dates",
            "The experience section does not contain any years, so recruiters "
            "cannot judge how recent or long your experience is.",
            "Add start and end dates (for example Jun 2023 - Sep 2023) to every role.",
        )

    # --- Language & grammar --------------------------------------------------
    spelling_hits = _spelling_hits(cleaned)
    if spelling_hits:
        examples = ", ".join(f"'{wrong}' -> '{right}'" for wrong, right in spelling_hits[:6])
        add(
            "Language & Grammar", "Warning" if len(spelling_hits) >= 2 else "Suggestion",
            "Spelling mistakes detected",
            f"Found {len(spelling_hits)} likely spelling mistake(s): {examples}.",
            "Correct every spelling mistake, then proofread once more manually.",
        )

    first_person = _first_person_hits(cleaned)
    if first_person:
        add(
            "Language & Grammar", "Warning", "First-person pronouns found",
            f"Found {len(first_person)} first-person pronoun(s) such as 'I', 'my', or 'we'. "
            "CVs normally omit the subject and start directly with action verbs.",
            "Remove 'I', 'my', and 'we'; start bullets with verbs such as Led, Built, or Delivered.",
            _evidence_line(cleaned, _FIRST_PERSON_REGEX),
        )

    if _PASSIVE_REGEX.search(cleaned):
        passive_count = len(_PASSIVE_REGEX.findall(cleaned))
        add(
            "Language & Grammar", "Warning", "Passive voice detected",
            f"Found {passive_count} passive construction(s). Passive sentences hide "
            "who performed the action and sound less confident.",
            "Rewrite passively in the active voice: 'The report was written by me' -> 'Wrote the report'.",
            _evidence_line(cleaned, _PASSIVE_REGEX),
        )

    cliches = _cliche_hits(cleaned)
    if cliches:
        add(
            "Language & Grammar", "Suggestion", "Generic clichés used",
            "Phrases such as " + ", ".join(f"'{item}'" for item in cliches[:4])
            + " are overused and do not prove anything.",
            "Replace clichés with specific evidence, tools, or measured results.",
        )

    long_sentences = [sentence for sentence in sentences if len(_words(sentence)) > 35]
    if long_sentences:
        add(
            "Language & Grammar", "Suggestion", "Very long sentences",
            f"{len(long_sentences)} sentence(s) contain more than 35 words.",
            "Split long sentences into shorter bullets so each idea is easy to scan.",
        )

    double_words = _double_word_hits(cleaned)
    if double_words:
        add(
            "Language & Grammar", "Suggestion", "Repeated words found",
            "Repeated words were detected: " + ", ".join(f"'{item}'" for item in double_words[:3]) + ".",
            "Remove the duplicated word.",
        )

    grammar_hits = _grammar_hits(cleaned)
    if grammar_hits:
        examples = ", ".join(f"'{wrong}' -> '{right}'" for wrong, right in grammar_hits[:4])
        add(
            "Language & Grammar", "Warning", "Grammar errors detected",
            f"Common grammar errors were found: {examples}.",
            "Apply the suggested corrections and read the sentence aloud to check it.",
        )

    if re.search(r"[,;:](?=[A-Za-z])", cleaned):
        add(
            "Language & Grammar", "Suggestion", "Missing space after punctuation",
            "A comma, semicolon, or colon is directly followed by a letter.",
            "Add a space after punctuation, for example 'Python, Java, and SQL'.",
        )

    if readability < 25 and words >= 150:
        add(
            "Language & Grammar", "Suggestion", "Text is difficult to read",
            f"Estimated Flesch reading ease is {readability}/100.",
            "Use shorter sentences, simpler words, and more bullet points.",
        )

    # --- Action verbs & impact ----------------------------------------------
    weak_phrases = _weak_phrase_hits(cleaned)
    if weak_phrases:
        unique_weak = list(dict.fromkeys(weak_phrases))
        examples = ", ".join(f"'{phrase}'" for phrase in unique_weak[:6])
        add(
            "Action Verbs & Impact", "Warning", "Weak or passive action language",
            f"Found {len(weak_phrases)} weak phrase(s): {examples}.",
            "Replace them with strong verbs such as Led, Built, Delivered, Analyzed, or Improved.",
            _evidence_line(cleaned, _WEAK_REGEX),
        )

    strong_ratio, bullet_total = _strong_bullet_ratio(cleaned)
    if bullet_total >= 4 and strong_ratio < 0.5:
        add(
            "Action Verbs & Impact", "Warning", "Bullets start with weak verbs",
            f"Only {int(strong_ratio * 100)}% of bullets start with a strong action verb.",
            "Start every bullet with a specific verb such as Developed, Reduced, or Coordinated.",
        )

    if len(bullets) >= 2 and not any(_has_metric(bullet) for bullet in bullets):
        add(
            "Action Verbs & Impact", "Suggestion", "No measurable achievements",
            "None of the experience or project bullets contains a number or measurable result.",
            "Add truthful metrics such as %, time saved, users reached, or records processed.",
        )

    # --- ATS & keywords ------------------------------------------------------
    keyword_report = _keyword_report(cleaned, job_description)

    if keyword_report.job_description_used and keyword_report.jd_keywords:
        coverage = keyword_report.coverage or 0.0
        missing_display = ", ".join(
            display_keyword(keyword) for keyword in keyword_report.missing[:8]
        )
        detail = (
            f"The CV matches {len(keyword_report.matched)} of "
            f"{len(keyword_report.jd_keywords)} job-description keywords "
            f"({coverage:.0f}%)."
        )
        if missing_display:
            detail += f" Missing: {missing_display}."
        if coverage < 45:
            add(
                "ATS & Keywords", "Critical", "Low ATS keyword match",
                detail,
                "Tailor the CV truthfully by adding the missing skills and mirroring "
                "the job description's language. Never claim skills you do not have.",
            )
        elif coverage < 70:
            add(
                "ATS & Keywords", "Warning", "Partial ATS keyword match",
                detail,
                "Add the most relevant missing keywords to your Skills and experience bullets.",
            )
        elif coverage < 85:
            add(
                "ATS & Keywords", "Suggestion", "ATS keyword match can improve",
                detail,
                "Add a few more relevant keywords where they truthfully describe your work.",
            )

    nonstandard = _nonstandard_headings(cleaned)
    if nonstandard:
        add(
            "ATS & Keywords", "Warning", "Non-standard section headings",
            "ATS software looks for standard headings. Unrecognised or misspelled "
            "headings found: " + ", ".join(f"'{heading}'" for heading in nonstandard[:4]) + ".",
            "Rename sections to standard forms such as EDUCATION, EXPERIENCE, SKILLS.",
        )

    if not known_skills:
        add(
            "ATS & Keywords", "Suggestion", "No recognisable industry keywords",
            "No common technical or professional keywords were found in the CV.",
            "Add a Skills section with tools, technologies, and methods relevant to your target role.",
        )

    issues.sort(
        key=lambda issue: (
            SEVERITY_ORDER[issue.severity],
            list(CATEGORIES).index(issue.category),
            issue.title,
        )
    )

    category_scores: dict[str, int] = {}
    for category in CATEGORIES:
        penalty = sum(
            SEVERITY_WEIGHTS[issue.severity]
            for issue in issues
            if issue.category == category
        )
        category_scores[category] = max(0, 100 - penalty)

    overall = int(round(sum(
        category_scores[category] * weight for category, weight in CATEGORIES.items()
    )))

    return AnalysisResult(
        text=cleaned,
        score=overall,
        category_scores=category_scores,
        issues=issues,
        stats=stats,
        sections=sections,
        keywords=keyword_report,
    )


# ---------------------------------------------------------------------------
# Auto-fix helpers
# ---------------------------------------------------------------------------

_TECH_CASING = {
    "javascript": "JavaScript", "typescript": "TypeScript", "python": "Python",
    "django": "Django", "flask": "Flask", "react": "React", "angular": "Angular",
    "vue": "Vue", "node.js": "Node.js", "html": "HTML", "css": "CSS",
    "sql": "SQL", "nosql": "NoSQL", "java": "Java", "git": "Git",
    "excel": "Excel", "tableau": "Tableau", "power bi": "Power BI",
    "aws": "AWS", "azure": "Azure", "docker": "Docker", "linux": "Linux",
    "api": "API", "rest api": "REST API", "figma": "Figma", "devops": "DevOps",
}

_PROPER_TERMS = {
    "computer science": "Computer Science",
    "information technology": "Information Technology",
    "software engineering": "Software Engineering",
    "computer engineering": "Computer Engineering",
    "data science": "Data Science",
    "electrical engineering": "Electrical Engineering",
    "business administration": "Business Administration",
}

_GERUND_PAST = {
    "developing": "developed", "building": "built", "creating": "created",
    "designing": "designed", "managing": "managed", "leading": "led",
    "testing": "tested", "writing": "wrote", "analyzing": "analyzed",
    "implementing": "implemented", "maintaining": "maintained",
    "supporting": "supported", "organizing": "organized",
    "coordinating": "coordinated", "improving": "improved",
    "automating": "automated", "researching": "researched",
    "presenting": "presented", "training": "trained", "handling": "managed",
    "conducting": "conducted", "reviewing": "reviewed",
    "documenting": "documented", "deploying": "deployed", "coding": "coded",
    "planning": "planned", "running": "ran", "making": "made",
    "doing": "did", "overseeing": "oversaw", "assisting": "assisted",
    "helping": "helped", "working": "worked", "participating": "participated",
    "communicating": "communicated", "collaborating": "collaborated",
    "teaching": "taught", "mentoring": "mentored", "launching": "launched",
    "delivering": "delivered",
}

_EMAIL_REPAIR_A = re.compile(
    r"\b([A-Za-z0-9._%+\-]+)\s*@\s*(gmail|yahoo|outlook|hotmail|icloud)"
    r"\s*(?:[,.]|\s+)\s*(com|net|org)\b",
    re.I,
)
_EMAIL_REPAIR_B = re.compile(
    r"\b([A-Za-z0-9._%+\-]*\.[A-Za-z0-9._%+\-]+)\s+"
    r"(gmail|yahoo|outlook|hotmail|icloud)\s*[,.]\s*(com|net|org)\b",
    re.I,
)

_WEAK_REPLACEMENTS: list[tuple[str, str]] = [
    (r"\b(?:was|were)\s+tasked\s+with\b", "Led"),
    (r"\bwas\s+responsible\s+for\b", "Owned"),
    (r"\bresponsible\s+for\b", "Owned"),
    (r"\bduties\s+included\b", "Performed"),
    (r"\bparticipated\s+in\b", "Contributed to"),
    (r"\b(?:was|were)\s+involved\s+in\b", "Contributed to"),
    (r"\binvolved\s+in\b", "Contributed to"),
    (r"\bworked\s+on\b", "Delivered"),
    (r"\bworked\s+with\b", "Collaborated with"),
    (r"\bworked\s+as\b", "Served as"),
    (r"\bhelped\s+(?:with|to)\b", "Supported"),
    (r"\bassisted\s+(?:with|in)\b", "Supported"),
    (r"\bin\s+charge\s+of\b", "Led"),
    (r"\bmade\s+sure\b", "Ensured"),
    (r"\bhandled\b", "Managed"),
]


def _capitalize_replacement(match: re.Match[str], replacement: str) -> str:
    """Capitalise a replacement when it starts a line, sentence, or bullet."""
    prefix = match.string[: match.start()].rstrip()
    at_start = not prefix or prefix[-1] in ".!?:;•-–—\n"
    if at_start and replacement:
        return replacement[0].upper() + replacement[1:]
    return replacement


def _past_tense(gerund: str) -> str:
    verb = gerund.lower()
    if verb in _GERUND_PAST:
        return _GERUND_PAST[verb]
    stem = verb[:-3] if verb.endswith("ing") else verb
    return (stem + "ed") if stem else gerund


def _repair_emails(text: str) -> tuple[str, int]:
    def repl(match: re.Match[str]) -> str:
        return f"{match.group(1)}@{match.group(2).lower()}.{match.group(3).lower()}"

    before = text
    text, count = _EMAIL_REPAIR_A.subn(repl, text)
    text, count_b = _EMAIL_REPAIR_B.subn(repl, text)
    count += count_b
    if text == before:
        return text, 0
    return text, count


def _spellcheck_text(text: str) -> tuple[str, list[tuple[str, str]]]:
    hits: list[tuple[str, str]] = []

    def repl(match: re.Match[str]) -> str:
        original = match.group(0)
        correct = SPELLING[original.lower()]
        hits.append((original, correct))
        return _match_case(original, correct)

    return _SPELLING_REGEX.sub(repl, text), hits


def _replace_weak_language(text: str) -> tuple[str, int]:
    total = 0

    responsible_gerund = re.compile(
        r"\b(?:(?:was|were|am|is|are)\s+)?responsible\s+for\s+([A-Za-z]+ing)\b",
        re.I,
    )

    def gerund_repl(match: re.Match[str]) -> str:
        return _capitalize_replacement(match, _past_tense(match.group(1)))

    text, count = responsible_gerund.subn(gerund_repl, text)
    total += count

    for pattern, replacement in _WEAK_REPLACEMENTS:
        text, count = re.subn(
            pattern,
            lambda match, repl=replacement: _capitalize_replacement(match, repl),
            text,
            flags=re.I,
        )
        total += count
    return text, total


def _fix_passive_phrases(text: str) -> tuple[str, int]:
    total = 0

    def co_created(match: re.Match[str]) -> str:
        return _capitalize_replacement(match, "Co-created it with ")

    text, count = re.subn(
        r"\b(?:it|this|the project)\s+was\s+(?:created|developed|designed|built)\s+by\s+me\s+and\s+",
        co_created,
        text,
        flags=re.I,
    )
    total += count

    text, count = re.subn(
        r"\b(?:was|were)\s+(?:created|developed|designed|built)\s+by\s+me\b",
        lambda match: _capitalize_replacement(match, "Co-created"),
        text,
        flags=re.I,
    )
    total += count
    return text, total


def _replace_cliches(text: str) -> tuple[str, int]:
    total = 0
    for phrase, replacement in CLICHES.items():
        def repl(match: re.Match[str], repl_text: str = replacement) -> str:
            original = match.group(0)
            if original[:1].isupper():
                return repl_text[:1].upper() + repl_text[1:]
            return repl_text

        text, count = re.subn(
            rf"\b{re.escape(phrase)}\b", repl, text, flags=re.I
        )
        total += count
    return text, total


def _remove_first_person(text: str) -> tuple[str, int]:
    total = 0
    boundary = r"(^|[.!?]\s+|•\s*)"

    patterns: list[tuple[str, Any]] = [
        (
            boundary + r"(?:I|i)\s+am\s+(?:a|an)\s+([a-z])",
            lambda match: match.group(1) + match.group(2).upper(),
        ),
        (
            boundary + r"(?:I|i)\s+am\s+([a-z])",
            lambda match: match.group(1) + match.group(2).upper(),
        ),
        (
            boundary + r"(?:I|i)\s+have\s+experience\s+in\s+([a-z])",
            lambda match: match.group(1) + "Experienced in " + match.group(2).upper(),
        ),
        (
            boundary + r"(?:I|i)\s+([a-z])",
            lambda match: match.group(1) + match.group(2).upper(),
        ),
    ]
    for pattern, replacement in patterns:
        text, count = re.subn(pattern, replacement, text, flags=re.M)
        total += count

    text, count = re.subn(r"\bby\s+me\s+and\b", "with", text, flags=re.I)
    total += count
    return text, total


def _apply_grammar_fixes(text: str) -> tuple[str, int]:
    total = 0
    for wrong, right in GRAMMAR_FIXES.items():
        text, count = re.subn(rf"\b{re.escape(wrong)}\b", right, text, flags=re.I)
        total += count
    text, count = re.subn(r"\bfinal year\b", "final-year", text, flags=re.I)
    total += count
    return text, total


def _apply_tech_casing(text: str) -> tuple[str, int]:
    total = 0
    for lower, display in sorted(_TECH_CASING.items(), key=lambda item: len(item[0]), reverse=True):
        def repl(match: re.Match[str], target: str = display) -> str:
            nonlocal total
            if match.group(0) != target:
                total += 1
            return target

        text = re.sub(rf"\b{re.escape(lower)}\b", repl, text, flags=re.I)
    return text, total


def _looks_like_role_line(line: str) -> bool:
    words = _words(line)
    if len(words) <= 3:
        return True
    if len(words) <= 14 and re.search(r"\b(?:19|20)\d{2}\b", line):
        return True
    if line.rstrip().endswith(":") and len(words) <= 10:
        return True
    if "|" in line and len(words) <= 12 and not line.rstrip().endswith("."):
        return True
    return False


def _bulletize_sections(text: str) -> tuple[str, int]:
    lines = text.splitlines()
    output: list[str] = []
    current: str | None = None
    converted = 0

    for line in lines:
        key = _canonical_heading(line)
        if key:
            current = key
            output.append(line)
            continue

        stripped = line.strip()
        if current in {"experience", "projects"} and stripped:
            if BULLET_RE.match(line):
                output.append("• " + BULLET_RE.sub("", line).strip())
            elif _looks_like_role_line(stripped):
                output.append(stripped)
            else:
                for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", stripped):
                    sentence = sentence.strip()
                    if sentence:
                        output.append("• " + sentence)
                        converted += 1
        else:
            output.append(line)

    return "\n".join(output), converted


def _normalize_headings(text: str) -> str:
    lines: list[str] = []
    for line in text.splitlines():
        key = _canonical_heading(line)
        lines.append(DISPLAY_HEADINGS[key] if key else line)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Section repair helpers
# ---------------------------------------------------------------------------

def _looks_like_name_line(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 50 or _canonical_heading(stripped):
        return False
    if re.search(r"[@\d:|]", stripped):
        return False
    words = stripped.split()
    if not 1 <= len(words) <= 4:
        return False
    return all(re.fullmatch(r"[A-Za-z.'\-]+", word) for word in words)


def _detect_degree(text: str) -> str | None:
    pattern = re.compile(
        r"\b(?:BSc|B\.Sc\.?|BA|B\.A\.?|BEng|MSc|M\.Sc\.?|MBA|PhD|"
        r"Bachelor(?:'s)?|Master(?:'s)?)\b[^\n,|]{0,55}",
        re.I,
    )
    match = pattern.search(text)
    if not match:
        return None
    value = re.sub(r"\s+", " ", match.group(0)).strip(" .,-")
    value = re.split(r"\s+(?:at|from)\s+|\s+(?:University|College|Institute)\b", value, maxsplit=1)[0]
    return value.strip(" .,-") or None


def _build_summary(text: str) -> str:
    degree = _detect_degree(text)
    skills = [display_keyword(skill) for skill in _known_skills(text)[:5]]
    is_student = bool(re.search(r"\b(?:student|final[- ]year|currently studying)\b", text, re.I))

    if degree:
        lead = f"{degree} candidate" if is_student else f"{degree} graduate"
    else:
        lead = "Motivated graduate" if not is_student else "Motivated student"

    if skills:
        if len(skills) == 1:
            joined = skills[0]
        elif len(skills) == 2:
            joined = f"{skills[0]} and {skills[1]}"
        else:
            joined = ", ".join(skills[:-1]) + f", and {skills[-1]}"
        return (
            f"{lead} with hands-on experience in {joined}. Eager to apply these "
            "skills to deliver measurable results in a collaborative team."
        )
    return (
        f"{lead} with strong communication, analytical, and problem-solving skills. "
        "Eager to contribute to a collaborative team and grow professionally."
    )


def _preamble_prose_indices(lines: list[str]) -> list[int]:
    first_heading = next(
        (index for index, line in enumerate(lines) if _canonical_heading(line)),
        len(lines),
    )
    indices: list[int] = []
    for index in range(first_heading):
        line = lines[index]
        if len(_words(line)) < 8:
            continue
        if EMAIL_RE.search(line) or "@" in line:
            continue
        if re.search(r"https?://|linkedin\.com|github\.com", line, re.I):
            continue
        if re.match(r"^(?:email|phone|linkedin|github|location|address)\s*:", line, re.I):
            continue
        if _canonical_heading(line):
            continue
        indices.append(index)
    return indices


def _add_contact_placeholders(text: str) -> tuple[str, bool]:
    profile = _profile(text)
    bits: list[str] = []
    if not profile["email"]:
        bits.append("Email: [your.email@example.com]")
    if not profile["phone"]:
        bits.append("Phone: [+1 (555) 123-4567]")
    if not profile["linkedin"]:
        bits.append("LinkedIn: [linkedin.com/in/yourname]")
    if not profile["github"]:
        bits.append("GitHub: [github.com/yourname]")
    if not bits:
        return text, False

    lines = text.splitlines()
    insert_at = 0
    for index, line in enumerate(lines):
        if line.strip():
            if _looks_like_name_line(line):
                insert_at = index + 1
            break
    lines.insert(insert_at, " | ".join(bits))
    return "\n".join(lines), True


def _add_summary_section(text: str) -> tuple[str, int]:
    """Return (text, mode) where mode 0=none, 1=wrapped existing prose, 2=generated."""
    _, sections = _split_sections(text)
    if any(section["key"] == "summary" for section in sections):
        return text, 0

    lines = text.splitlines()
    prose_indices = _preamble_prose_indices(lines)
    if prose_indices:
        lines.insert(prose_indices[0], "SUMMARY")
        return "\n".join(lines), 1

    first_heading = next(
        (index for index, line in enumerate(lines) if _canonical_heading(line)),
        len(lines),
    )
    block = ["SUMMARY", _build_summary(text)]
    if first_heading > 0 and lines[first_heading - 1].strip():
        block.insert(0, "")
    if first_heading < len(lines):
        block.append("")
    lines[first_heading:first_heading] = block
    return "\n".join(lines), 2


def _add_missing_sections(text: str) -> tuple[str, list[str]]:
    _, sections = _split_sections(text)
    keys = {section["key"] for section in sections}
    lines = text.splitlines()
    messages: list[str] = []

    def append_block(block: list[str]) -> None:
        if lines and lines[-1].strip():
            lines.append("")
        lines.extend(block)

    if "skills" not in keys:
        detected = _known_skills(text)
        if detected:
            body = ", ".join(display_keyword(skill) for skill in detected[:10])
            messages.append("Added a SKILLS section using tools already mentioned in the CV.")
        else:
            body = "Communication, Problem Solving, Time Management, Teamwork"
            messages.append("Added a starter SKILLS section - edit it to match your real skills.")
        append_block(["SKILLS", body])

    if "education" not in keys:
        append_block(["EDUCATION", "[Degree], [University], [Graduation Year]"])
        messages.append("Added an EDUCATION placeholder - fill in your degree details.")

    if "experience" not in keys and "projects" not in keys:
        append_block(["PROJECTS", "[Add 1-2 academic or personal projects and their outcomes]"])
        messages.append("Added a PROJECTS placeholder - describe at least one project.")

    return "\n".join(lines), messages


def _final_cleanup(text: str) -> str:
    text = re.sub(r"(?im)^\s*references?\s+(?:available|on request).*$\n?", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = re.sub(r",(?=[A-Za-z])", ", ", text)

    lines: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if re.match(r"^[-*]\s+(?=[A-Za-z])", line):
            line = "• " + re.sub(r"^[-*]\s+", "", line)
        if line and line[0].islower() and not re.match(r"^(?:https?://|www\.|[\w.+-]+@)", line):
            line = line[0].upper() + line[1:]
        if BULLET_RE.match(line):
            content = BULLET_RE.sub("", line).strip()
            if content:
                if content[0].islower():
                    content = content[0].upper() + content[1:]
                line = "• " + content
        if not _canonical_heading(line):
            for term, display in _PROPER_TERMS.items():
                line = re.sub(rf"\b{re.escape(term)}\b", display, line, flags=re.I)
        lines.append(line)

    spaced: list[str] = []
    for line in lines:
        if _canonical_heading(line):
            while spaced and spaced[-1] == "":
                spaced.pop()
            if spaced:
                spaced.append("")
        spaced.append(line)

    compact: list[str] = []
    for line in spaced:
        if line == "" and (not compact or compact[-1] == ""):
            continue
        compact.append(line)
    while compact and compact[-1] == "":
        compact.pop()
    return "\n".join(compact).strip()


# ---------------------------------------------------------------------------
# Main fix routine
# ---------------------------------------------------------------------------

def fix_cv(text: str, result: AnalysisResult | None = None) -> FixResult:
    """Rewrite a CV to fix the issues the analyzer can correct automatically."""
    fixed = normalize_text(text)
    if not fixed.strip():
        return FixResult("", [], ["Paste or upload a CV before using Fix It."])

    changes: list[str] = []
    manual: list[str] = []

    fixed, email_fixes = _repair_emails(fixed)
    if email_fixes:
        changes.append("Repaired the malformed email address.")

    fixed, spelling_hits = _spellcheck_text(fixed)
    if spelling_hits:
        examples = ", ".join(
            f"{wrong} -> {right}" for wrong, right in dict.fromkeys(spelling_hits)
        )
        changes.append(f"Corrected {len(spelling_hits)} spelling mistake(s): {examples}.")

    fixed, weak_fixes = _replace_weak_language(fixed)
    if weak_fixes:
        changes.append(f"Replaced {weak_fixes} weak phrase(s) with stronger action verbs.")

    fixed, passive_fixes = _fix_passive_phrases(fixed)
    if passive_fixes:
        changes.append(f"Rewrote {passive_fixes} passive construction(s) in the active voice.")

    fixed, cliche_fixes = _replace_cliches(fixed)
    if cliche_fixes:
        changes.append(f"Replaced {cliche_fixes} generic cliché(s) with specific wording.")

    fixed, grammar_fixes = _apply_grammar_fixes(fixed)
    if grammar_fixes:
        changes.append(f"Fixed {grammar_fixes} grammar or style issue(s).")

    fixed, pronoun_fixes = _remove_first_person(fixed)
    if pronoun_fixes:
        changes.append(f"Removed first-person wording from {pronoun_fixes} phrase(s).")

    fixed, casing_fixes = _apply_tech_casing(fixed)
    if casing_fixes:
        changes.append(f"Standardised the capitalisation of {casing_fixes} technology name(s).")

    fixed, bullet_fixes = _bulletize_sections(fixed)
    if bullet_fixes:
        changes.append(f"Converted {bullet_fixes} paragraph line(s) into scannable bullet points.")

    before_headings = fixed
    fixed = _normalize_headings(fixed)
    if fixed != before_headings:
        changes.append("Standardised section headings to ATS-friendly names.")

    fixed, contact_added = _add_contact_placeholders(fixed)
    if contact_added:
        changes.append("Added labelled placeholders for missing contact details.")

    fixed, summary_mode = _add_summary_section(fixed)
    if summary_mode == 1:
        changes.append("Created a SUMMARY section from your opening paragraph.")
    elif summary_mode == 2:
        changes.append("Generated a professional SUMMARY from your degree and skills.")

    fixed, section_messages = _add_missing_sections(fixed)
    changes.extend(section_messages)

    fixed = _normalize_headings(fixed)
    fixed = _final_cleanup(fixed)

    if PLACEHOLDER_RE.search(fixed):
        manual.append(
            "Replace the bracketed placeholders (email, phone, LinkedIn, GitHub, "
            "or education) with your real information."
        )

    bullets = _bullet_lines(fixed)
    if bullets and not any(_has_metric(bullet) for bullet in bullets):
        manual.append(
            "Add truthful measurable results to your best bullets (%, time saved, "
            "users reached, records processed)."
        )

    if word_count(fixed) < 120:
        manual.append(
            "Add 2-3 more achievement bullets: the fixed CV is still short for most roles."
        )

    if result is not None and result.keywords.job_description_used and result.keywords.missing:
        keywords = ", ".join(display_keyword(item) for item in result.keywords.missing[:8])
        manual.append(
            f"If you genuinely have them, add these job-description keywords: {keywords}."
        )

    existing_manual = {item for item in manual if item}
    manual = list(dict.fromkeys(existing_manual))
    manual.append("Proofread the fixed CV before sending; automated edits are suggestions.")

    if fixed != normalize_text(text) and not changes:
        changes.append("Tidied spacing, capitalisation, and bullet markers for a consistent layout.")

    return FixResult(text=fixed, changes=changes, manual_actions=manual)


# ---------------------------------------------------------------------------
# Download helpers
# ---------------------------------------------------------------------------

def build_docx_bytes(text: str) -> bytes:
    """Create a clean, ATS-friendly DOCX document from plain CV text."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt, RGBColor

    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(3)
    normal.paragraph_format.line_spacing = 1.08

    first_content = True

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        key = _canonical_heading(line)
        if key:
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.space_before = Pt(10)
            paragraph.paragraph_format.space_after = Pt(3)
            run = paragraph.add_run(DISPLAY_HEADINGS[key])
            run.bold = True
            run.font.size = Pt(12)
            run.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
            first_content = False
        elif BULLET_RE.match(line):
            content = BULLET_RE.sub("", line).strip()
            paragraph = document.add_paragraph(content, style="List Bullet")
            paragraph.paragraph_format.space_after = Pt(2)
            first_content = False
        elif first_content and len(line.split()) <= 5 and not re.search(r"[@\d:]", line):
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_after = Pt(2)
            run = paragraph.add_run(line)
            run.bold = True
            run.font.size = Pt(20)
            run.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)
            first_content = False
        else:
            document.add_paragraph(line)
            first_content = False

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()

