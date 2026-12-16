"""Job sources. Everything is normalised into one job shape:

{id, source, ats, title, company, company_size (small|mid|large), location, cities, remote,
 description, url, posted_at, experience_min, experience_max, salary_min_lpa, salary_max_lpa,
 skills, is_sample}

Sources:
  * Greenhouse / Lever / Ashby public job boards (companies listed in data/companies.json)
  * Adzuna India API (set ADZUNA_APP_ID and ADZUNA_APP_KEY)
  * data/sample_jobs.json - fictional demo jobs so the dashboard works offline

Naukri, LinkedIn and Indeed have no public job API and forbid scraping in their terms,
so they are handled by the browser extension (autofill on pages the user opens), not here.
"""
import hashlib
import html
import json
import os
import re
from datetime import datetime, timedelta, timezone

import httpx

from .skills import extract_skills, normalize_city

DATA = os.path.join(os.path.dirname(__file__), "..", "data")


def _id(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def _strip_html(s: str) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"<(br|p|li|div|h\d)[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", s)).strip()


EXP_RE = re.compile(r"(\d{1,2})\s*(?:\+|plus)?\s*(?:(?:-|–|to)\s*(\d{1,2}))?\s*\+?\s*(?:years|yrs)", re.I)
LPA_RE = re.compile(r"(?:₹|inr|rs\.?)?\s*(\d{1,3}(?:\.\d)?)\s*(?:-|–|to)\s*(\d{1,3}(?:\.\d)?)\s*(?:lpa|lakhs?|l\b)", re.I)


def parse_experience(text: str) -> tuple[float | None, float | None]:
    m = EXP_RE.search(text or "")
    if not m:
        if re.search(r"\b(fresher|freshers|new grad|graduate trainee|intern)\b", text or "", re.I):
            return 0, 1
        return None, None
    lo = float(m.group(1))
    hi = float(m.group(2)) if m.group(2) else lo + 3
    return lo, hi


def parse_salary_lpa(text: str) -> tuple[float | None, float | None]:
    m = LPA_RE.search(text or "")
    return (float(m.group(1)), float(m.group(2))) if m else (None, None)


def normalise(raw: dict) -> dict:
    desc = raw.get("description", "")
    loc = raw.get("location", "")
    exp = (raw.get("experience_min"), raw.get("experience_max"))
    if exp[0] is None:
        exp = parse_experience(f"{raw.get('title', '')}\n{desc}")
    sal = (raw.get("salary_min_lpa"), raw.get("salary_max_lpa"))
    if sal[0] is None:
        sal = parse_salary_lpa(desc)
    cities = [c for c in {normalize_city(part) for part in re.split(r"[,/;|]", loc)} if c]
    return {
        **raw,
        "id": raw.get("id") or _id(raw.get("source", ""), raw.get("company", ""), raw.get("title", ""), raw.get("url", "")),
        "cities": raw.get("cities") or cities,
        "remote": raw.get("remote", bool(re.search(r"\bremote\b|work from home|wfh", f"{loc} {desc}", re.I))),
        "experience_min": exp[0], "experience_max": exp[1],
        "salary_min_lpa": sal[0], "salary_max_lpa": sal[1],
        "skills": raw.get("skills") or extract_skills(f"{raw.get('title', '')}\n{desc}"),
        "company_size": raw.get("company_size", "mid"),
        "is_sample": raw.get("is_sample", False),
    }


def _india(loc: str) -> bool:
    return bool(normalize_city(loc) or re.search(r"india|remote", loc or "", re.I))


# ---------- ATS public boards ----------
def fetch_greenhouse(c: httpx.Client, co: dict) -> list[dict]:
    r = c.get(f"https://boards-api.greenhouse.io/v1/boards/{co['token']}/jobs", params={"content": "true"})
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        loc = (j.get("location") or {}).get("name", "")
        if not _india(loc):
            continue
        out.append(normalise({"source": "greenhouse", "ats": "greenhouse", "title": j["title"], "company": co["name"],
                              "company_size": co.get("size", "mid"), "location": loc, "url": j["absolute_url"],
                              "description": _strip_html(j.get("content", "")), "posted_at": j.get("updated_at")}))
    return out


def fetch_lever(c: httpx.Client, co: dict) -> list[dict]:
    r = c.get(f"https://api.lever.co/v0/postings/{co['token']}", params={"mode": "json"})
    r.raise_for_status()
    out = []
    for j in r.json():
        loc = (j.get("categories") or {}).get("location", "") or ""
        if not _india(loc):
            continue
        desc = j.get("descriptionPlain", "") + "\n" + "\n".join(
            f"{l.get('text', '')}\n{_strip_html(l.get('content', ''))}" for l in j.get("lists", []))
        posted = datetime.fromtimestamp(j.get("createdAt", 0) / 1000, timezone.utc).isoformat()
        out.append(normalise({"source": "lever", "ats": "lever", "title": j["text"], "company": co["name"],
                              "company_size": co.get("size", "mid"), "location": loc, "url": j["hostedUrl"],
                              "description": desc, "posted_at": posted}))
    return out


def fetch_ashby(c: httpx.Client, co: dict) -> list[dict]:
    r = c.get(f"https://api.ashbyhq.com/posting-api/job-board/{co['token']}", params={"includeCompensation": "true"})
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        loc = j.get("location", "") or ""
        if not _india(loc) and not j.get("isRemote"):
            continue
        out.append(normalise({"source": "ashby", "ats": "ashby", "title": j["title"], "company": co["name"],
                              "company_size": co.get("size", "small"), "location": loc, "url": j["jobUrl"],
                              "remote": bool(j.get("isRemote")), "description": j.get("descriptionPlain", ""),
                              "posted_at": j.get("publishedAt")}))
    return out


def fetch_adzuna(c: httpx.Client, what: str, where: str = "") -> list[dict]:
    app_id, key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and key):
        return []
    r = c.get("https://api.adzuna.com/v1/api/jobs/in/search/1",
              params={"app_id": app_id, "app_key": key, "what": what, "where": where, "results_per_page": 50,
                      "max_days_old": 30})
    r.raise_for_status()
    out = []
    for j in r.json().get("results", []):
        lo, hi = j.get("salary_min"), j.get("salary_max")
        out.append(normalise({
            "source": "adzuna", "ats": "other", "title": j.get("title", ""),
            "company": (j.get("company") or {}).get("display_name", ""), "company_size": "mid",
            "location": (j.get("location") or {}).get("display_name", ""), "url": j.get("redirect_url", ""),
            "description": _strip_html(j.get("description", "")), "posted_at": j.get("created"),
            "salary_min_lpa": round(lo / 1e5, 1) if lo else None, "salary_max_lpa": round(hi / 1e5, 1) if hi else None}))
    return out


FETCHERS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever, "ashby": fetch_ashby}


def refresh(queries: list[str]) -> dict:
    """Fetch from every configured live source. Returns {jobs, errors}."""
    with open(os.path.join(DATA, "companies.json")) as f:
        companies = json.load(f)["companies"]
    jobs, errors = [], []
    with httpx.Client(timeout=20, headers={"User-Agent": "hires2jobs"}) as c:
        for co in companies:
            try:
                jobs += FETCHERS[co["ats"]](c, co)
            except Exception as e:  # one bad board must not stop the rest
                errors.append(f"{co['name']} ({co['ats']}): {e.__class__.__name__}: {str(e)[:120]}")
        for q in queries[:5]:
            try:
                jobs += fetch_adzuna(c, q)
            except Exception as e:
                errors.append(f"Adzuna '{q}': {e.__class__.__name__}: {str(e)[:120]}")
    return {"jobs": jobs, "errors": errors}


def sample_jobs() -> list[dict]:
    with open(os.path.join(DATA, "sample_jobs.json")) as f:
        raw = json.load(f)
    now = datetime.now(timezone.utc)
    out = []
    for j in raw:
        j = dict(j)
        j["posted_at"] = (now - timedelta(days=j.pop("days_ago", 3))).isoformat()
        j["source"], j["is_sample"] = "sample", True
        j["id"] = "sample-" + _id(j["company"], j["title"])
        out.append(normalise(j))
    return out
