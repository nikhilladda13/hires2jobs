"""AI features: resume parsing, job review, tailoring, answers, resume builder.

Runs on Gemini, Groq and/or Claude through providers.py (each task picks the best
available provider and falls back to the next). Every feature has a rule-based
fallback elsewhere, so the app still works with no key at all.
"""
import json

from pydantic import BaseModel

from .providers import AIUnavailable, ask, configured, models  # noqa: F401


def available() -> bool:
    return bool(configured())


def _ask(task: str, system: str, prompt: str, schema: type[BaseModel], effort: str = "low") -> tuple[dict, str]:
    out, provider = ask(task, system, prompt, schema, effort=effort)
    return out.model_dump(), provider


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


class BulletMatch(BaseModel):
    section: str            # e.g. "Experience: SDE, Acme" or "Projects: Crop predictor"
    final_bullet: str
    original_bullet: str    # the candidate's own wording it came from ("" if from a confirmed discovery)
    requirement: str        # which job requirement this bullet serves
    match_type: str         # direct | transferable | adjacent | weak
    confidence: int         # 0-100, see rubric
    change_made: str        # "" if unchanged; else keyword alignment / emphasis shift / abstraction / scale emphasis
    why_truthful: str       # why the reworded bullet is still accurate


class GapPlan(BaseModel):
    requirement: str
    recommendation: str     # cover letter / learn it / omit / ask in discovery
    note: str


class TailoredResume(BaseModel):
    headline: str
    summary: str
    skills: list[str]
    experience: list[Experience]
    projects: list[Project]
    bullet_map: list[BulletMatch]
    jd_coverage_percent: int
    keywords_added: list[str]
    gaps_to_learn: list[str]
    gap_plan: list[GapPlan]
    interview_prep: list[str]
    cover_letter: str
    why_this_company: str
    outreach_message: str


class TermMap(BaseModel):
    yours: str
    theirs: str


class SuccessProfile(BaseModel):
    role_archetype: str             # e.g. hands-on IC backend, full-stack generalist, analyst, people lead
    company_stage: str              # startup / growth / large enterprise, from the JD only
    must_have: list[str]
    nice_to_have: list[str]
    implicit_preferences: list[str]  # cultural or hidden signals in the wording
    red_flags: list[str]            # risks for THIS candidate (over/under-qualified, location, bond, shifts...)
    narrative_themes: list[str]     # what story the resume should tell
    terminology_map: list[TermMap]  # candidate's words -> the company's words
    risk_mitigations: list[str]


class DiscoveryQuestion(BaseModel):
    gap: str
    question: str
    why_it_matters: str
    examples: list[str]  # kinds of experience that count (college project, internship, course...)


class DiscoveryQuestions(BaseModel):
    questions: list[DiscoveryQuestion]


class CapturedExperience(BaseModel):
    title: str
    context: str        # where / when: internship at X 2025, final-year project, personal project...
    bullet: str
    skills: list[str]
    confidence: int     # 0-100: how well it fills the gap


class DiscoveryItem(BaseModel):
    gap: str
    status: str               # captured | follow_up | no_experience
    follow_up_question: str   # set when status == follow_up, else ""
    experience: CapturedExperience  # filled when captured; empty strings / 0 otherwise


class DiscoveryResult(BaseModel):
    items: list[DiscoveryItem]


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
    out, p = _ask("parse",
        "You extract structured data from resumes of Indian job seekers. Copy facts exactly; use empty "
        "strings or empty lists for anything missing. total_years_experience counts full-time and internship "
        "work only (internships at half weight).",
        f"<resume>\n{text}\n</resume>", ParsedResume)
    return {**out, "ai_provider": p}


def review_job(profile: dict, job: dict, rule_breakdown: dict) -> dict:
    out, p = _ask("review",
        "You are a senior Indian tech recruiter. Judge how well this candidate fits this job, honestly. "
        "fit_score is 0-10. Consider skills, seniority, domain, location, CTC and company type "
        "(startup / mid-size / large enterprise or MNC). Keep each list to at most 4 short items.",
        json.dumps({"candidate": _brief(profile), "job": _job_brief(job), "rule_based_scores": rule_breakdown}),
        JobReview, effort="medium")
    return {**out, "ai_provider": p}


SIZE_STRATEGY = {
    "small": "Startup: stress ownership, shipping end to end, breadth, speed, side projects and GitHub work.",
    "mid": "Mid-size: balance measurable impact with depth in the core stack; show you scale systems and teams.",
    "large": "Large company / MNC: strict ATS keyword match, measurable impact at scale, clean standard format, "
             "fundamentals (DSA, system design) and process (testing, code review).",
}


MATCHING_RUBRIC = """Score every final bullet against the job requirement it serves:
  overall = direct*0.4 + transferable*0.3 + adjacent*0.2 + impact*0.1
  direct: same skill/tech/domain/outcome as asked; transferable: same capability in another context;
  adjacent: related tool or secondary responsibility; impact: achievement type the role values.
Bands: 90-100 direct, 75-89 transferable, 60-74 adjacent (reframe allowed), 45-59 weak, below 45 = gap (do not force it).
Allowed rewording (keep facts identical): keyword alignment (use the company's term for the same thing), emphasis shift
(same facts, lead with what this role values), abstraction level (more or less technical detail), scale emphasis
(highlight the relevant scale). For every changed bullet say what changed and why it is still true.
For each must-have with no bullet above 60: add a gap_plan entry (cover letter, learn it, omit, or ask in discovery)."""


def tailor_resume(profile: dict, job: dict, missing_keywords: list[str], success_profile: dict | None = None) -> dict:
    size = job.get("company_size", "mid")
    out, p = _ask("tailor",
        "You tailor resumes for Applicant Tracking Systems used by Indian employers. " + NO_FABRICATION +
        " confirmed_experiences were confirmed by the candidate in an interview and may be used like resume content."
        " Use the job's exact wording for skills the candidate really has. Bullets start with a strong verb, "
        "show impact, at most 25 words. One-page resume: at most 4 bullets per role and 3 projects. "
        "Cover letter under 180 words. why_this_company under 80 words. outreach_message is a short LinkedIn "
        "note (under 300 characters) to a recruiter or founder. interview_prep: 4-6 stories or topics to prepare. "
        "jd_coverage_percent: share of must-haves covered by a bullet scoring 60+.\n\n" + MATCHING_RUBRIC,
        json.dumps({
            "strategy": SIZE_STRATEGY.get(size, SIZE_STRATEGY["mid"]),
            "success_profile": success_profile,
            "candidate": _brief(profile, full=True),
            "confirmed_experiences": profile.get("discoveries") or [],
            "job": _job_brief(job, full=True),
            "keywords_missing_from_resume": missing_keywords,
        }),
        TailoredResume, effort="medium")
    return {**out, "ai_provider": p}


def success_profile(profile: dict, job: dict) -> dict:
    out, p = _ask("review",
        "You analyse job descriptions for Indian job seekers. Build a success profile from the job description only "
        "(no outside research). must_have = explicit requirements; nice_to_have = 'plus', 'preferred', 'bonus'. "
        "implicit_preferences = signals in the wording (pace, ownership, process, language, culture). red_flags = "
        "risks for this candidate specifically (over/under-qualified, location, bond, shifts, CTC). "
        "terminology_map maps the candidate's words to the job's words for the same thing (max 6). "
        "Each list at most 6 short items.",
        json.dumps({"candidate": _brief(profile), "job": _job_brief(job, full=True)}),
        SuccessProfile)
    return {**out, "ai_provider": p}


def discovery_questions(profile: dict, gaps: list[dict]) -> dict:
    out, p = _ask("answer",
        "You help Indian students and early-career job seekers find experience they forgot to put on their resume. "
        "For each gap write ONE friendly, open question in simple English (max 30 words) that asks whether they have "
        "done it OR something related: at work, internship, college project, hackathon, course, freelance or personal "
        "project. If a gap appears in several jobs, say so in why_it_matters. examples: 2-3 short kinds of experience "
        "that would count. Do not ask about skills already on the resume.",
        json.dumps({"candidate": _brief(profile), "gaps": gaps}),
        DiscoveryQuestions)
    return {**out, "ai_provider": p}


def evaluate_answers(profile: dict, qa: list[dict]) -> dict:
    out, p = _ask("answer",
        "You turn a job seeker's interview answers into resume content, honestly. For each answer pick a branch: "
        "captured = real, specific experience (write ONE resume bullet: strong verb, what, how, result, max 25 words; "
        "only facts they stated, never add numbers they did not give); follow_up = promising but vague (ask ONE "
        "specific question to get scale, tech, their role or a result; at most one follow-up per gap, so if this is "
        "already a follow-up answer, choose captured or no_experience); no_experience = they have not done it. "
        "confidence 0-100 = how well it fills the gap (90+ direct, 75+ transferable, 60+ adjacent, lower = weak).",
        json.dumps({"candidate": _brief(profile), "answers": qa}),
        DiscoveryResult)
    return {**out, "ai_provider": p}


def draft_answer(profile: dict, question: str, saved_answers: list[dict], job: dict | None) -> dict:
    out, p = _ask("answer",
        "You fill job application questions for this candidate, in first person, briefly. Use saved answers and "
        "the profile. If the answer needs a fact you do not have (e.g. a personal preference), give your best "
        "draft and set needs_user_input=true. " + NO_FABRICATION,
        json.dumps({"question": question, "candidate": _brief(profile),
                    "saved_answers": [{"q": a["question"], "a": a["answer"]} for a in saved_answers if a["answer"]],
                    "job": _job_brief(job) if job else None}),
        Answer)
    return {**out, "ai_provider": p}


def build_resume(intake: dict) -> dict:
    out, p = _ask("build",
        "You write a first resume for an Indian student or job seeker from their answers. Write an ATS-friendly "
        "one-page resume. Turn plain descriptions into strong, specific bullets. " + NO_FABRICATION,
        json.dumps(intake), ParsedResume, effort="medium")
    return {**out, "ai_provider": p}


def _brief(p: dict, full: bool = False) -> dict:
    keys = ["name", "location", "summary", "skills", "total_years", "experience", "education", "projects",
            "certifications", "prefs", "github", "discoveries"]
    d = {k: p.get(k) for k in keys if p.get(k)}
    if full and not p.get("experience"):
        d["resume_text"] = p.get("resume_text", "")[:12000]
    return d


def _job_brief(j: dict, full: bool = False) -> dict:
    d = {k: j.get(k) for k in ["title", "company", "company_size", "location", "remote", "experience_min",
                               "experience_max", "salary_min_lpa", "salary_max_lpa", "skills"]}
    d["description"] = (j.get("description") or "")[: 12000 if full else 4000]
    return d
