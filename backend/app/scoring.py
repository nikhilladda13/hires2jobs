"""Rule-based job scoring out of 10, with a reason for every part.

Search modes:
  resume - match against the skills and experience in the uploaded resume
  domain - match against the chosen domains' core skills (no resume needed)
  both   - only jobs in the chosen domains, ranked by resume fit
"""
import re
from datetime import datetime, timezone

from .skills import DOMAINS, guess_domains, skill_counts

WEIGHTS = {"skills": 3.0, "experience": 1.5, "domain": 1.5, "ats": 1.5, "location_salary": 1.0,
           "company": 1.0, "freshness": 0.5}


def user_skills(profile: dict) -> set[str]:
    s = set(profile.get("skills") or [])
    s |= set((profile.get("github") or {}).get("skills") or [])
    s |= set((profile.get("portfolio") or {}).get("skills") or [])
    for d in profile.get("discoveries") or []:  # experience the candidate confirmed in discovery
        s |= set(d.get("skills") or [])
    return s


def detect_mode(profile: dict) -> str:
    has_resume = bool(profile.get("resume_text") or profile.get("skills"))
    has_domain = bool((profile.get("prefs") or {}).get("domains"))
    return "both" if has_resume and has_domain else "resume" if has_resume else "domain" if has_domain else "none"


def domain_fit(job: dict, domains: list[str]) -> tuple[float, str | None]:
    title = job.get("title", "").lower()
    best, best_d = 0.0, None
    for d in domains:
        info = DOMAINS.get(d)
        if not info:
            continue
        t = 1.0 if any(re.search(r"\b" + re.escape(k) + r"\b", title) for k in info["titles"]) else 0.0
        overlap = len(set(job.get("skills", [])) & set(info["skills"])) / max(3, min(6, len(info["skills"])))
        # a title match is what puts a job in a domain; skill overlap alone only counts a little
        s = 1.0 if t else min(0.25, overlap)
        if s > best:
            best, best_d = s, d
    return best, best_d


def ats_keywords(job: dict) -> list[str]:
    counts = skill_counts(f"{job.get('title', '')}\n{job.get('description', '')}")
    return [k for k, _ in sorted(counts.items(), key=lambda x: -x[1])][:15]


def ats_report(profile: dict, job: dict) -> dict:
    kws = ats_keywords(job)
    resume_counts = skill_counts(profile.get("resume_text", "") + " " + " ".join(profile.get("skills") or []))
    present = [k for k in kws if k in resume_counts]
    have_elsewhere = user_skills(profile) - set(resume_counts)
    missing = [k for k in kws if k not in resume_counts]
    title_words = [w for w in re.findall(r"[a-z]+", job.get("title", "").lower()) if len(w) > 3]
    title_hit = any(w in (profile.get("resume_text", "").lower()) for w in title_words)
    pct = round(100 * len(present) / len(kws)) if kws else 0
    tips = []
    if missing:
        addable = [m for m in missing if m in have_elsewhere]
        if addable:
            tips.append(f"Your GitHub/portfolio shows {', '.join(addable)} - add them to the resume's skills section.")
        tips.append("Add the missing keywords only where they are true; list the rest as skills to learn.")
    if not title_hit:
        tips.append(f"Use words from the job title ('{job.get('title')}') in your headline or summary.")
    tips.append("Use a single-column layout, standard headings (Experience, Education, Skills) and no tables or images.")
    return {"keywords": kws, "present": present, "missing": missing, "match_percent": pct,
            "addable_from_profile": [m for m in missing if m in have_elsewhere], "tips": tips}


def _days_old(job: dict) -> int | None:
    p = job.get("posted_at")
    if not p:
        return None
    try:
        dt = datetime.fromisoformat(p.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0, (datetime.now(timezone.utc) - dt).days)
    except ValueError:
        return None


def score_job(profile: dict, job: dict, mode: str | None = None) -> dict:
    prefs = profile.get("prefs") or {}
    mode = mode or detect_mode(profile)
    chosen = prefs.get("domains") or []
    mine = user_skills(profile)
    parts: dict[str, dict] = {}

    # -- domain
    domains = chosen or guess_domains(profile.get("headline", "") or "", list(mine))
    dfit, dname = domain_fit(job, domains) if domains else (0.5, None)
    parts["domain"] = {"value": dfit, "reason": f"Matches {dname}" if dname and dfit >= 0.5 else
                       ("Outside your chosen domains" if chosen else "Domain not set")}

    # -- skills
    req = job.get("skills") or []
    req_core = req[:12]
    if mode == "domain":
        target = set().union(*[set(DOMAINS[d]["skills"]) for d in chosen if d in DOMAINS]) if chosen else set()
        matched = [s for s in req_core if s in target]
        missing = [s for s in req_core if s not in target]
        why = "Job uses your domain's core skills" if matched else "Few core skills of your domain"
    else:
        matched = [s for s in req_core if s in mine]
        missing = [s for s in req_core if s not in mine]
        why = f"You have {len(matched)} of {len(req_core)} skills asked" if req_core else "Job lists no clear skills"
    skill_v = len(matched) / max(4, len(req_core)) if req_core else 0.5
    parts["skills"] = {"value": min(1.0, skill_v * (1.15 if len(req_core) <= 4 else 1.0)), "reason": why}

    # -- experience
    yrs = profile.get("total_years")
    lo, hi = job.get("experience_min"), job.get("experience_max")
    if yrs is None or (mode == "domain" and not profile.get("resume_text")):
        yrs = prefs.get("years_experience")
    if lo is None or yrs is None:
        ev, er = 0.6, "Experience level not stated" if lo is None else "Add your years of experience"
    elif lo <= yrs <= (hi if hi is not None else lo + 3):
        ev, er = 1.0, f"Asks {lo:g}-{hi:g} yrs; you have {yrs:g}"
    elif yrs < lo:
        gap = lo - yrs
        ev, er = max(0.0, 1 - gap / 2.5), f"Asks {lo:g}+ yrs; you have {yrs:g}"
    else:
        over = yrs - (hi or lo)
        ev, er = max(0.4, 1 - over / 6), f"You may be over-qualified ({yrs:g} yrs vs {lo:g}-{hi:g})"
    parts["experience"] = {"value": ev, "reason": er}

    # -- ATS keyword coverage
    if profile.get("resume_text"):
        rep = ats_report(profile, job)
        parts["ats"] = {"value": rep["match_percent"] / 100, "reason": f"Resume covers {rep['match_percent']}% of job keywords"}
    else:
        parts["ats"] = {"value": 0.5, "reason": "Upload or build a resume to check ATS keywords"}

    # -- location + salary
    cities = prefs.get("cities") or []
    remote_ok = prefs.get("remote_ok", True)
    if job.get("remote") and remote_ok:
        lv, lr = 1.0, "Remote"
    elif not cities:
        lv, lr = 0.8, "No preferred city set"
    elif set(job.get("cities") or []) & set(cities):
        lv, lr = 1.0, f"In {', '.join(sorted(set(job['cities']) & set(cities)))}"
    else:
        lv, lr = 0.2, f"Located in {job.get('location') or 'unknown'}"
    exp_ctc = prefs.get("expected_ctc_lpa")
    smin, smax = job.get("salary_min_lpa"), job.get("salary_max_lpa")
    if not exp_ctc:
        sv, sr = 0.7, ""
    elif smax is None:
        sv, sr = 0.6, "CTC not disclosed"
    elif smax >= exp_ctc:
        sv, sr = 1.0, f"CTC up to {smax:g} LPA"
    else:
        sv, sr = max(0.0, smax / exp_ctc - 0.2), f"CTC up to {smax:g} LPA, below your {exp_ctc:g}"
    parts["location_salary"] = {"value": 0.6 * lv + 0.4 * sv, "reason": "; ".join(x for x in (lr, sr) if x)}

    # -- company size preference
    sizes = prefs.get("company_sizes") or []
    size = job.get("company_size", "mid")
    label = {"small": "Startup", "mid": "Mid-size", "large": "Large company"}.get(size, size)
    parts["company"] = {"value": 0.8 if not sizes else 1.0 if size in sizes else 0.4,
                        "reason": f"{label}" + (" (your preference)" if size in sizes else "")}

    # -- freshness
    d = _days_old(job)
    fv = 0.5 if d is None else 1.0 if d <= 3 else 0.8 if d <= 7 else 0.6 if d <= 14 else 0.3 if d <= 30 else 0.1
    parts["freshness"] = {"value": fv, "reason": "Posting date unknown" if d is None else
                          f"Posted {d} day{'s' if d != 1 else ''} ago" + (" - apply early" if d <= 3 else "")}

    total = sum(WEIGHTS[k] * parts[k]["value"] for k in WEIGHTS)
    # in "both" mode a job outside the chosen domains is capped so it sinks below in-domain jobs
    if mode in ("both", "domain") and chosen and dfit < 0.3:
        total = min(total, 5.0)
    total = round(total, 1)
    for k in parts:
        parts[k]["weight"] = WEIGHTS[k]
        parts[k]["points"] = round(WEIGHTS[k] * parts[k]["value"], 2)
        parts[k]["value"] = round(parts[k]["value"], 2)
    return {
        "score": total,
        "label": "Excellent" if total >= 8 else "Good" if total >= 6.5 else "Fair" if total >= 5 else "Weak",
        "mode": mode,
        "in_domain": dfit >= 0.3 if chosen else True,
        "matched_skills": matched,
        "missing_skills": missing,
        "breakdown": parts,
    }
