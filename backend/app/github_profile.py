"""Read a candidate's public GitHub profile and portfolio site to find skills they can prove."""
import os
import re
from collections import Counter

import httpx

from .skills import extract_skills

GH = "https://api.github.com"


def _headers() -> dict:
    h = {"Accept": "application/vnd.github+json", "User-Agent": "hires2jobs"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    return h


def fetch_github(username: str) -> dict:
    username = username.strip().strip("/").split("/")[-1]
    with httpx.Client(timeout=15, headers=_headers()) as c:
        u = c.get(f"{GH}/users/{username}")
        u.raise_for_status()
        user = u.json()
        r = c.get(f"{GH}/users/{username}/repos", params={"per_page": 100, "sort": "pushed", "type": "owner"})
        r.raise_for_status()
        repos = [x for x in r.json() if not x.get("fork")]

    langs = Counter(x["language"] for x in repos if x.get("language"))
    text = " ".join(f"{x['name'].replace('-', ' ')} {x.get('description') or ''} {' '.join(x.get('topics') or [])} "
                    f"{x.get('language') or ''}" for x in repos)
    top = sorted(repos, key=lambda x: (x.get("stargazers_count", 0), x.get("pushed_at") or ""), reverse=True)[:6]
    return {
        "username": username,
        "name": user.get("name") or "",
        "bio": user.get("bio") or "",
        "public_repos": user.get("public_repos", 0),
        "followers": user.get("followers", 0),
        "languages": dict(langs.most_common(8)),
        "skills": extract_skills(text),
        "total_stars": sum(x.get("stargazers_count", 0) for x in repos),
        "last_push": max((x.get("pushed_at") or "" for x in repos), default=""),
        "top_repos": [{"name": x["name"], "description": x.get("description") or "", "stars": x.get("stargazers_count", 0),
                       "language": x.get("language") or "", "url": x["html_url"], "topics": x.get("topics") or []}
                      for x in top],
    }


def fetch_portfolio(url: str) -> dict:
    if not url.startswith("http"):
        url = "https://" + url
    with httpx.Client(timeout=15, follow_redirects=True, headers={"User-Agent": "hires2jobs"}) as c:
        r = c.get(url)
        r.raise_for_status()
    html = r.text
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return {"url": url, "title": title.group(1).strip() if title else "", "skills": extract_skills(text),
            "text_sample": text[:1500]}
