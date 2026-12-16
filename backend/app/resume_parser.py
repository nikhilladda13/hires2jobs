"""Resume text extraction + a rule-based parser.

The rule-based parser always runs (no API key needed). When ANTHROPIC_API_KEY or
another Claude credential is configured, llm.parse_resume refines the result.
"""
import io
import re
from datetime import date

from .skills import extract_skills, normalize_city

SECTION_HEADS = {
    "summary": ["summary", "profile", "objective", "about me", "professional summary"],
    "experience": ["experience", "work experience", "employment", "professional experience", "internships", "internship"],
    "education": ["education", "academics", "academic details", "qualifications"],
    "projects": ["projects", "personal projects", "academic projects", "key projects"],
    "skills": ["skills", "technical skills", "core skills", "tech stack", "technologies"],
    "certifications": ["certifications", "certificates", "courses", "achievements", "awards"],
}

MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        import pdfplumber
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            return "\n".join((p.extract_text() or "") for p in pdf.pages)
    if name.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(data))
        parts = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        return "\n".join(parts)
    return data.decode("utf-8", errors="ignore")


def _split_sections(text: str) -> dict[str, str]:
    out: dict[str, list[str]] = {"header": []}
    cur = "header"
    for line in text.splitlines():
        s = line.strip()
        key = re.sub(r"[^a-z ]", "", s.lower()).strip()
        hit = next((sec for sec, heads in SECTION_HEADS.items() if key in heads), None)
        if hit and len(s) < 40:
            cur = hit
            out.setdefault(cur, [])
            continue
        out.setdefault(cur, []).append(s)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def _parse_month_year(s: str) -> date | None:
    s = s.lower().strip()
    if s in ("present", "current", "now", "till date", "ongoing"):
        return date.today()
    m = re.match(r"([a-z]{3})[a-z]*\.?\s*'?(\d{2,4})", s)
    if m and m.group(1) in MONTHS:
        y = int(m.group(2))
        return date(y + 2000 if y < 100 else y, MONTHS[m.group(1)], 1)
    m = re.match(r"(\d{1,2})/(\d{4})", s)
    if m:
        return date(int(m.group(2)), max(1, min(12, int(m.group(1)))), 1)
    m = re.match(r"(\d{4})", s)
    if m:
        return date(int(m.group(1)), 6, 1)
    return None


DATE_TOKEN = r"(?:[A-Za-z]{3,9}\.?\s*'?\d{2,4}|\d{1,2}/\d{4}|\d{4}|present|current|till date|now|ongoing)"
RANGE_RE = re.compile(rf"({DATE_TOKEN})\s*(?:-|–|—|to)\s*({DATE_TOKEN})", re.I)


def estimate_years(experience_text: str, full_text: str) -> float:
    months = 0
    for a, b in RANGE_RE.findall(experience_text or ""):
        d1, d2 = _parse_month_year(a), _parse_month_year(b)
        if d1 and d2 and d2 >= d1:
            months += (d2.year - d1.year) * 12 + d2.month - d1.month
    if months:
        return round(months / 12, 1)
    m = re.search(r"(\d+(?:\.\d+)?)\+?\s*(?:years|yrs)\s+(?:of\s+)?experience", full_text, re.I)
    return float(m.group(1)) if m else 0.0


def parse_resume(text: str) -> dict:
    sections = _split_sections(text)
    header = sections.get("header", "")
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
    phone = re.search(r"(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}", text)
    links = {
        "linkedin": _find(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w-]+/?", text),
        "github": _find(r"(?:https?://)?(?:www\.)?github\.com/[\w-]+/?", text),
        "portfolio": "",
    }
    no_email = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", " ", text)
    for u in re.findall(r"(?:https?://)?(?:[\w-]+\.)+(?:dev|me|io|in|com|app|site|tech)(?:/[\w./-]*)?", no_email):
        if not any(x in u for x in ("linkedin", "github.com", "gmail", "@", "yahoo", "outlook")):
            links["portfolio"] = u
            break
    first_lines = [l for l in header.splitlines() if l.strip()]
    name = first_lines[0] if first_lines and len(first_lines[0]) < 40 and "@" not in first_lines[0] else ""
    skills = extract_skills(text)
    gh_user = re.search(r"github\.com/([\w-]+)", links["github"] or "")
    return {
        "name": name,
        "email": email.group(0) if email else "",
        "phone": phone.group(0) if phone else "",
        "location": normalize_city(header) or "",
        "links": links,
        "github_username": gh_user.group(1) if gh_user else "",
        "summary": sections.get("summary", "")[:800],
        "skills": skills,
        "experience_text": sections.get("experience", ""),
        "projects_text": sections.get("projects", ""),
        "education_text": sections.get("education", ""),
        "certifications_text": sections.get("certifications", ""),
        "total_years": estimate_years(sections.get("experience", ""), text),
        "resume_text": text,
        "parsed_by": "rules",
    }


def _find(pat: str, text: str) -> str:
    m = re.search(pat, text, re.I)
    return m.group(0) if m else ""
