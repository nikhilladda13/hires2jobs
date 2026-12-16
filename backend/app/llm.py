"""Claude-powered features: resume parsing, job review, tailoring, answers, resume builder.

Every feature here has a rule-based fallback elsewhere, so the app still works
without credentials. Set ANTHROPIC_API_KEY (or sign in with `ant auth login`
and set H2J_AI=1) to turn these on.
"""
import json
import os

import anthropic
from pydantic import BaseModel

MODEL = os.environ.get("H2J_MODEL", "claude-opus-5-5")
_client: anthropic.Anthropic | None = None


class AIUnavailable(Exception):
    pass


def available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or os.environ.get("H2J_AI") == "1")


def client() -> anthropic.Anthropic:
    global _client
    if not available():
        raise AIUnavailable("No Claude credentials configured (set ANTHROPIC_API_KEY).")
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def _ask(system: str, prompt: str, schema: type[BaseModel], effort: str = "low", max_tokens: int = 16000):
    resp = client().beta.messages.parse(
        model=MODEL,
        max_tokens=max_tokens,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": effort},
        system=system,
        messages=[{"role": "user", "content": prompt}],
        output_format=schema,
    )
    if resp.stop_reason == "refusal":
        raise AIUnavailable("The model declined this request.")
    if resp.stop_reason == "max_tokens" or resp.parsed_output is None:
        raise AIUnavailable("The model response was incomplete; try again.")
    return resp.parsed_output


# ---------- schemas ----------
class Experience(BaseModel):
    title: str
    company: str
    start: str
    end: str
    bullets: list[str]


class Education(BaseModel):
    degree: str
    institution: str
    year: str
    score: str  # CGPA / percentage, as written


class Project(BaseModel):
    name: str
    description: str
    tech: list[str]
    link: str


class ParsedResume(BaseModel):
    name: str
    email: str
    phone: str
    location: str
    linkedin: str
    github: str
    portfolio: str
    summary: str
    skills: list[str]
    experience: list[Experience]
    education: list[Education]
    projects: list[Project]
    certifications: list[str]
    total_years_experience: float


class JobReview(BaseModel):
    fit_score: float  # 0-10
    verdict: str
    strengths: list[str]
    gaps: list[str]
    red_flags: list[str]
    how_to_stand_out: list[str]


class TailoredResume(BaseModel):
    headline: str
    summary: str
    skills: list[str]
    experience: list[Experience]
    projects: list[Project]
    keywords_added: list[str]
    gaps_to_learn: list[str]
    cover_letter: str
    why_this_company: str
    outreach_message: str


class Answer(BaseModel):
    answer: str
    confidence: str  # high / medium / low
    needs_user_input: bool


NO_FABRICATION = (
    "Never invent experience, employers, dates, degrees, metrics or skills the candidate does not have. "
    "You may reword, reorder, emphasise and quantify only with numbers already present. "
    "If a job needs something the candidate lacks, list it as a gap instead of adding it."
)


def parse_resume(text: str) -> dict:
    out = _ask(
        "You extract structured data from resumes of Indian job seekers. Copy facts exactly; use empty "
        "strings or empty lists for anything missing. total_years_experience counts full-time and internship "
        "work only (internships at half weight).",
        f"<resume>\n{text}\n</resume>", ParsedResume)
    return out.model_dump()


def review_job(profile: dict, job: dict, rule_breakdown: dict) -> dict:
    out = _ask(
        "You are a senior Indian tech recruiter. Judge how well this candidate fits this job, honestly. "
        "fit_score is 0-10. Consider skills, seniority, domain, location, CTC and company type "
        "(startup / mid-size / large enterprise or MNC). Keep each list to at most 4 short items.",
        json.dumps({"candidate": _brief(profile), "job": _job_brief(job), "rule_based_scores": rule_breakdown}),
        JobReview, effort="medium")
    return out.model_dump()


SIZE_STRATEGY = {
    "small": "Startup: stress ownership, shipping end to end, breadth, speed, side projects and GitHub work.",
    "mid": "Mid-size: balance measurable impact with depth in the core stack; show you scale systems and teams.",
    "large": "Large company / MNC: strict ATS keyword match, measurable impact at scale, clean standard format, "
             "fundamentals (DSA, system design) and process (testing, code review).",
}


def tailor_resume(profile: dict, job: dict, missing_keywords: list[str]) -> dict:
    size = job.get("company_size", "mid")
    out = _ask(
        "You tailor resumes for Applicant Tracking Systems used by Indian employers. " + NO_FABRICATION +
        " Use the job's exact wording for skills the candidate really has. Bullets start with a strong verb, "
        "show impact, at most 25 words. Cover letter under 180 words. why_this_company under 80 words. "
        "outreach_message is a short LinkedIn note (under 300 characters) to a recruiter or founder.",
        json.dumps({
            "strategy": SIZE_STRATEGY.get(size, SIZE_STRATEGY["mid"]),
            "candidate": _brief(profile, full=True),
            "job": _job_brief(job, full=True),
            "keywords_missing_from_resume": missing_keywords,
        }),
        TailoredResume, effort="medium")
    return out.model_dump()


def draft_answer(profile: dict, question: str, saved_answers: list[dict], job: dict | None) -> dict:
    out = _ask(
        "You fill job application questions for this candidate, in first person, briefly. Use saved answers and "
        "the profile. If the answer needs a fact you do not have (e.g. a personal preference), give your best "
        "draft and set needs_user_input=true. " + NO_FABRICATION,
        json.dumps({"question": question, "candidate": _brief(profile),
                    "saved_answers": [{"q": a["question"], "a": a["answer"]} for a in saved_answers if a["answer"]],
                    "job": _job_brief(job) if job else None}),
        Answer)
    return out.model_dump()


def build_resume(intake: dict) -> dict:
    out = _ask(
        "You write a first resume for an Indian student or job seeker from their answers. Write an ATS-friendly "
        "one-page resume. Turn plain descriptions into strong, specific bullets. " + NO_FABRICATION,
        json.dumps(intake), ParsedResume, effort="medium")
    return out.model_dump()


def _brief(p: dict, full: bool = False) -> dict:
    keys = ["name", "location", "summary", "skills", "total_years", "experience", "education", "projects",
            "certifications", "prefs", "github"]
    d = {k: p.get(k) for k in keys if p.get(k)}
    if full and not p.get("experience"):
        d["resume_text"] = p.get("resume_text", "")[:12000]
    return d


def _job_brief(j: dict, full: bool = False) -> dict:
    d = {k: j.get(k) for k in ["title", "company", "company_size", "location", "remote", "experience_min",
                               "experience_max", "salary_min_lpa", "salary_max_lpa", "skills"]}
    d["description"] = (j.get("description") or "")[: 12000 if full else 4000]
    return d
