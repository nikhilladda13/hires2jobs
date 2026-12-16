"""Gap analysis and experience discovery.

Gaps are the job skills the candidate's resume, GitHub, portfolio and confirmed
discoveries do not cover. Across several jobs they are de-duplicated and ranked
by leverage: a gap in 3+ jobs is high, in 2 jobs medium, in 1 job low, so one
answer can help several applications.
"""
import re
import time
import uuid

from . import scoring

LEVERAGE = {3: "high", 2: "medium", 1: "low"}


def covered_skills(profile: dict) -> set[str]:
    return scoring.user_skills(profile)


def job_gaps(profile: dict, job: dict) -> list[str]:
    have = covered_skills(profile)
    return [s for s in scoring.ats_keywords(job) if s not in have][:8]


def aggregate_gaps(profile: dict, jobs: list[dict]) -> list[dict]:
    have = covered_skills(profile)
    asked = {d.get("gap") for d in profile.get("discovery_skipped") or []}
    gap_map: dict[str, dict] = {}
    for j in jobs:
        for g in job_gaps(profile, j):
            e = gap_map.setdefault(g, {"gap": g, "jobs": []})
            e["jobs"].append({"id": j["id"], "title": j["title"], "company": j["company"]})
    out = []
    for g in gap_map.values():
        n = len(g["jobs"])
        g["count"] = n
        g["leverage"] = LEVERAGE[min(3, n)]
        g["covered"] = g["gap"] in have
        g["said_no"] = g["gap"] in asked
        out.append(g)
    out.sort(key=lambda x: (-x["count"], x["gap"]))
    return out


# ---------- rule-based fallbacks (used when no AI key works) ----------
def template_questions(gaps: list[dict]) -> list[dict]:
    out = []
    for g in gaps:
        skill = g["gap"]
        where = f" It appears in {g['count']} of your target jobs." if g.get("count", 1) > 1 else ""
        out.append({
            "gap": skill,
            "question": f"Have you used {skill} or something similar anywhere - at work, an internship, a college "
                        f"project, a hackathon, a course or a personal project? What did you do with it?",
            "why_it_matters": f"The job asks for {skill} and it is not on your resume yet.{where}",
            "examples": ["A college or personal project", "An internship task", "A course with a project you built"],
        })
    return out


NO_RE = re.compile(r"^\s*(no|nope|never|not really|nothing|n/?a|none|haven'?t|have not)\b", re.I)


def rule_evaluate(qa: list[dict]) -> list[dict]:
    items = []
    for x in qa:
        a = (x.get("answer") or "").strip()
        if not a or NO_RE.match(a):
            items.append({"gap": x["gap"], "status": "no_experience", "follow_up_question": "", "experience": None})
        elif len(a.split()) < 8 and not x.get("is_follow_up"):
            items.append({"gap": x["gap"], "status": "follow_up", "experience": None,
                          "follow_up_question": f"Tell me a bit more: what did you build with {x['gap']}, what was "
                                                f"your part, and was there a result (users, speed, marks, prize)?"})
        else:
            bullet = a[0].upper() + a[1:]
            bullet = bullet if bullet.endswith(".") else bullet + "."
            items.append({"gap": x["gap"], "status": "captured", "follow_up_question": "", "experience": {
                "title": f"{x['gap']} experience", "context": "", "bullet": bullet, "skills": [x["gap"]],
                "confidence": 60}})
    return items


def new_discovery(exp: dict, gap: str, job_ids: list[str]) -> dict:
    return {"id": uuid.uuid4().hex[:10], "gap": gap, "title": exp.get("title", ""), "context": exp.get("context", ""),
            "bullet": exp.get("bullet", ""), "skills": exp.get("skills") or [gap],
            "confidence": exp.get("confidence", 60), "job_ids": job_ids, "added_at": int(time.time())}
