"""Hires2Jobs API."""
import os

# Load backend/.env (KEY=value lines) so keys don't have to be exported by hand.
_env = os.path.join(os.path.dirname(__file__), "..", ".env")
if os.path.exists(_env):
    for _line in open(_env, encoding="utf-8"):
        _k, _, _v = _line.strip().partition("=")
        _v = _v.split(" #")[0].strip().strip('"').strip("'")  # drop inline comments
        if _k and not _k.startswith("#") and _v and not _v.startswith("#"):
            os.environ.setdefault(_k.strip(), _v)

from fastapi import Body, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from . import answers as answer_bank
from . import db, job_sources, llm, resume_docx, resume_parser, scoring
from .github_profile import fetch_github, fetch_portfolio
from .skills import DOMAINS, INDIA_CITIES, extract_skills, guess_domains

app = FastAPI(title="Hires2Jobs API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get("H2J_CORS", "http://localhost:3000").split(","),
                   allow_methods=["*"], allow_headers=["*"])

STATUSES = ["saved", "applied", "interview", "offer", "rejected"]


@app.on_event("startup")
def startup():
    db.init()
    if not db.all_jobs():
        db.upsert_jobs(job_sources.sample_jobs())
    have = {a["key"] for a in db.answers()}
    for key, q, cat, _ in answer_bank.DEFAULT_QUESTIONS:
        if key not in have:
            db.upsert_answer(key, q, "", cat)


def _ai_error(e: Exception):
    raise HTTPException(503, f"AI feature unavailable: {e}")


# ---------------- meta / profile ----------------
@app.get("/api/health")
def health():
    from .providers import DEFAULT_ROUTES, route
    return {"ok": True, "ai": llm.available(), "providers": llm.configured(), "models": llm.models(),
            "routes": {t: route(t) for t in DEFAULT_ROUTES}}


@app.get("/api/meta")
def meta():
    return {"domains": list(DOMAINS), "cities": INDIA_CITIES, "sizes": ["small", "mid", "large"], "statuses": STATUSES}


@app.get("/api/profile")
def get_profile():
    p = db.get_profile()
    p["mode"] = scoring.detect_mode(p)
    return p


@app.put("/api/profile")
def update_profile(patch: dict = Body(...)):
    p = db.get_profile()
    if "prefs" in patch:
        p["prefs"] = {**(p.get("prefs") or {}), **patch.pop("prefs")}
    p.update(patch)
    if "skills" in patch:
        p["skills"] = [s.strip() for s in p["skills"] if s.strip()]
    db.save_profile(p)
    _fill_answers(p)
    return get_profile()


def _fill_answers(p: dict, overwrite: bool = False):
    current = {a["key"]: a for a in db.answers()}
    for key, val in answer_bank.defaults_from_profile(p).items():
        a = current.get(key)
        if a and (overwrite or not a["answer"]):
            db.upsert_answer(key, a["question"], val, a["category"])


@app.post("/api/profile/resume")
async def upload_resume(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "Resume must be under 5 MB")
    try:
        text = resume_parser.extract_text(file.filename or "resume.pdf", data)
    except Exception as e:
        raise HTTPException(400, f"Could not read this file: {e}")
    if len(text.strip()) < 50:
        raise HTTPException(400, "No text found. If this is a scanned PDF, export it as a text PDF or DOCX.")
    parsed = resume_parser.parse_resume(text)
    warning = None
    if llm.available():
        try:
            ai = llm.parse_resume(text)
            parsed.update({
                "name": ai["name"] or parsed["name"], "email": ai["email"] or parsed["email"],
                "phone": ai["phone"] or parsed["phone"], "location": ai["location"] or parsed["location"],
                "summary": ai["summary"] or parsed["summary"],
                "skills": list(dict.fromkeys(ai["skills"] + parsed["skills"])),
                "experience": ai["experience"], "education": ai["education"], "projects": ai["projects"],
                "certifications": ai["certifications"], "total_years": ai["total_years_experience"],
                "parsed_by": f"ai ({ai['ai_provider']})",
            })
            for k in ("linkedin", "github", "portfolio"):
                parsed["links"][k] = ai[k] or parsed["links"][k]
        except Exception as e:
            warning = f"AI parsing failed, used rule-based parsing instead ({e})"
    p = db.get_profile()
    prefs, gh, pf = p.get("prefs"), p.get("github"), p.get("portfolio")
    p = {**parsed, "prefs": prefs or {}, "github": gh, "portfolio": pf, "resume_filename": file.filename}
    db.save_profile(p)
    _fill_answers(p, overwrite=True)
    return {"profile": get_profile(), "warning": warning}


@app.post("/api/profile/github")
def link_github(body: dict = Body(...)):
    try:
        gh = fetch_github(body["username"])
    except Exception as e:
        raise HTTPException(400, f"Could not read GitHub profile: {e}")
    p = db.get_profile()
    p["github"] = gh
    p.setdefault("links", {})["github"] = f"https://github.com/{gh['username']}"
    db.save_profile(p)
    _fill_answers(p)
    return get_profile()


@app.post("/api/profile/portfolio")
def link_portfolio(body: dict = Body(...)):
    try:
        pf = fetch_portfolio(body["url"])
    except Exception as e:
        raise HTTPException(400, f"Could not read portfolio: {e}")
    p = db.get_profile()
    p["portfolio"] = pf
    p.setdefault("links", {})["portfolio"] = pf["url"]
    db.save_profile(p)
    _fill_answers(p)
    return get_profile()


# ---------------- jobs ----------------
@app.get("/api/jobs")
def list_jobs(mode: str | None = None, min_score: float = 0, size: str | None = None, q: str | None = None,
              remote: bool | None = None, include_out_of_domain: bool = False, status: str | None = None):
    p = db.get_profile()
    apps = db.applications()
    out = []
    for j in db.all_jobs():
        if size and j.get("company_size") != size:
            continue
        if remote is not None and bool(j.get("remote")) != remote:
            continue
        if q and q.lower() not in f"{j['title']} {j['company']} {j.get('location', '')} {' '.join(j.get('skills', []))}".lower():
            continue
        s = scoring.score_job(p, j, mode)
        if not include_out_of_domain and not s["in_domain"]:
            continue
        if s["score"] < min_score:
            continue
        a = apps.get(j["id"])
        if status and (a or {}).get("status") != status:
            continue
        out.append({**_summary(j), "score": s, "application": a})
    out.sort(key=lambda x: -x["score"]["score"])
    return {"mode": mode or scoring.detect_mode(p), "count": len(out), "jobs": out}


def _summary(j: dict) -> dict:
    keys = ["id", "title", "company", "company_size", "location", "cities", "remote", "url", "posted_at", "source",
            "ats", "experience_min", "experience_max", "salary_min_lpa", "salary_max_lpa", "skills", "is_sample"]
    return {k: j.get(k) for k in keys}


@app.post("/api/jobs/refresh")
def refresh_jobs():
    p = db.get_profile()
    queries = (p.get("prefs") or {}).get("domains") or guess_domains("", list(scoring.user_skills(p)))
    res = job_sources.refresh(queries)
    if res["jobs"]:
        db.upsert_jobs(res["jobs"])
    db.upsert_jobs(job_sources.sample_jobs())  # keeps demo jobs' dates fresh
    return {"fetched": len(res["jobs"]), "errors": res["errors"], "total": len(db.all_jobs()),
            "note": None if res["jobs"] else "No live jobs fetched. Add companies to backend/data/companies.json "
                                             "or set ADZUNA_APP_ID / ADZUNA_APP_KEY. Showing sample jobs."}


def _job_or_404(job_id: str) -> dict:
    j = db.get_job(job_id)
    if not j:
        raise HTTPException(404, "Job not found")
    return j


@app.get("/api/jobs/{job_id}")
def job_detail(job_id: str):
    j = _job_or_404(job_id)
    p = db.get_profile()
    return {**j, "score": scoring.score_job(p, j), "ats": scoring.ats_report(p, j) if p.get("resume_text") else None,
            "application": db.applications().get(job_id), "tailored": db.get_tailored(job_id)}


@app.post("/api/jobs/{job_id}/review")
def ai_review(job_id: str):
    j = _job_or_404(job_id)
    p = db.get_profile()
    try:
        return llm.review_job(p, j, scoring.score_job(p, j)["breakdown"])
    except Exception as e:
        _ai_error(e)


@app.post("/api/jobs/{job_id}/tailor")
def tailor(job_id: str):
    j = _job_or_404(job_id)
    p = db.get_profile()
    if not p.get("resume_text") and not p.get("experience"):
        raise HTTPException(400, "Upload or build a resume first")
    ats = scoring.ats_report(p, j)
    try:
        t = llm.tailor_resume(p, j, ats["missing"])
    except Exception as e:
        _ai_error(e)
    # re-check ATS coverage on the tailored text
    text = " ".join([t["headline"], t["summary"], " ".join(t["skills"])] +
                    [" ".join(e["bullets"]) for e in t["experience"]] + [pr["description"] for pr in t["projects"]])
    after = scoring.ats_report({**p, "resume_text": text, "skills": t["skills"]}, j)
    t["ats_before"], t["ats_after"] = ats["match_percent"], after["match_percent"]
    db.save_tailored(job_id, t)
    return t


@app.get("/api/jobs/{job_id}/resume.docx")
def tailored_docx(job_id: str):
    j = _job_or_404(job_id)
    p = db.get_profile()
    t = db.get_tailored(job_id)
    if not t:
        raise HTTPException(404, "Tailor the resume for this job first")
    data = resume_docx.render({**_contact(p), **t, "education": p.get("education", []),
                               "certifications": p.get("certifications", [])})
    name = f"{(p.get('name') or 'resume').replace(' ', '_')}_{j['company'].replace(' ', '_')}.docx"
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/resume.docx")
def base_docx():
    p = db.get_profile()
    if not p.get("experience") and not p.get("projects") and not p.get("skills"):
        raise HTTPException(404, "No structured resume yet")
    data = resume_docx.render({**_contact(p), "summary": p.get("summary", ""), "skills": p.get("skills", []),
                               "experience": p.get("experience", []), "projects": p.get("projects", []),
                               "education": p.get("education", []), "certifications": p.get("certifications", [])})
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": 'attachment; filename="resume.docx"'})


def _contact(p: dict) -> dict:
    links = p.get("links") or {}
    return {"name": p.get("name", ""), "email": p.get("email", ""), "phone": p.get("phone", ""),
            "location": p.get("location", ""), "linkedin": links.get("linkedin", ""),
            "github": links.get("github", ""), "portfolio": links.get("portfolio", "")}


# ---------------- applications ----------------
@app.put("/api/applications/{job_id}")
def set_application(job_id: str, body: dict = Body(...)):
    _job_or_404(job_id)
    if body.get("status") not in STATUSES:
        raise HTTPException(400, f"status must be one of {STATUSES}")
    db.set_application(job_id, body["status"], body.get("notes", ""))
    return db.applications()[job_id]


@app.get("/api/stats")
def stats():
    p = db.get_profile()
    jobs = db.all_jobs()
    apps = db.applications()
    scored = [scoring.score_job(p, j) for j in jobs]
    by_status = {s: sum(1 for a in apps.values() if a["status"] == s) for s in STATUSES}
    jm = {j["id"]: j for j in jobs}
    by_size = {}
    for jid, a in apps.items():
        size = jm.get(jid, {}).get("company_size", "mid")
        d = by_size.setdefault(size, {"applied": 0, "responses": 0})
        if a["status"] != "saved":
            d["applied"] += 1
        if a["status"] in ("interview", "offer"):
            d["responses"] += 1
    answered = sum(1 for a in db.answers() if a["answer"])
    return {"jobs": len(jobs), "strong_matches": sum(1 for s in scored if s["score"] >= 7 and s["in_domain"]),
            "by_status": by_status, "by_size": by_size, "answers_filled": answered,
            "answers_total": len(db.answers()), "profile_strength": _strength(p)}


def _strength(p: dict) -> dict:
    checks = {
        "Resume uploaded": bool(p.get("resume_text") or p.get("experience")),
        "Domains chosen": bool((p.get("prefs") or {}).get("domains")),
        "Preferred cities": bool((p.get("prefs") or {}).get("cities")),
        "Expected CTC": bool((p.get("prefs") or {}).get("expected_ctc_lpa")),
        "GitHub linked": bool(p.get("github")),
        "Portfolio linked": bool(p.get("portfolio")),
        "8+ skills": len(scoring.user_skills(p)) >= 8,
    }
    return {"percent": round(100 * sum(checks.values()) / len(checks)), "checks": checks}


# ---------------- answer bank ----------------
@app.get("/api/answers")
def list_answers():
    order = {k: i for i, (k, *_) in enumerate(answer_bank.DEFAULT_QUESTIONS)}
    return sorted(db.answers(), key=lambda a: order.get(a["key"], len(order)))


@app.put("/api/answers/{key}")
def save_answer(key: str, body: dict = Body(...)):
    db.upsert_answer(key, body.get("question") or key, body.get("answer", ""), body.get("category", "custom"),
                     body.get("approved", True))
    return {"ok": True}


@app.delete("/api/answers/{key}")
def remove_answer(key: str):
    db.delete_answer(key)
    return {"ok": True}


@app.post("/api/answers/match")
def match_answer(body: dict = Body(...)):
    """Used by the autofill extension: form label -> saved answer, or an AI draft for a new question."""
    label = body.get("label", "")
    saved = db.answers()
    hit = answer_bank.match_question(label, saved)
    if hit:
        return {"source": "bank", "key": hit["key"], "answer": hit["answer"], "match": hit["match"]}
    if body.get("draft") and llm.available():
        job = db.get_job(body["job_id"]) if body.get("job_id") else None
        try:
            d = llm.draft_answer(db.get_profile(), label, saved, job)
        except Exception as e:
            _ai_error(e)
        key = "q_" + "_".join(label.lower().split())[:60]
        db.upsert_answer(key, label, d["answer"], "learned", approved=False)  # user approves it once in the UI
        return {"source": "ai_draft", "key": key, **d}
    return {"source": None, "answer": None}


# ---------------- resume builder ----------------
@app.post("/api/builder")
def build_resume(intake: dict = Body(...)):
    """Build a resume for users without one. Uses Claude when available, else assembles the answers as written."""
    if llm.available():
        try:
            r = llm.build_resume(intake)
            r["parsed_by"] = f"ai ({r['ai_provider']})"
        except Exception as e:
            _ai_error(e)
    else:
        r = {**intake, "parsed_by": "builder"}
        r.setdefault("skills", [])
        r["skills"] = list(dict.fromkeys(r["skills"] + extract_skills(str(intake))))
    p = db.get_profile()
    links = {"linkedin": r.get("linkedin", ""), "github": r.get("github", ""), "portfolio": r.get("portfolio", "")}
    text_parts = [r.get("summary", ""), " ".join(r.get("skills", []))]
    for e in r.get("experience", []):
        text_parts += [e.get("title", ""), e.get("company", "")] + e.get("bullets", [])
    for pr in r.get("projects", []):
        text_parts += [pr.get("name", ""), pr.get("description", ""), " ".join(pr.get("tech", []))]
    p.update({k: r.get(k) for k in ("name", "email", "phone", "location", "summary", "skills", "experience",
                                     "education", "projects", "certifications") if r.get(k) is not None})
    p["links"] = {**(p.get("links") or {}), **{k: v for k, v in links.items() if v}}
    p["total_years"] = r.get("total_years_experience", p.get("total_years", 0)) or 0
    p["resume_text"] = "\n".join(x for x in text_parts if x)
    p["parsed_by"] = r["parsed_by"]
    db.save_profile(p)
    _fill_answers(p, overwrite=True)
    return get_profile()
