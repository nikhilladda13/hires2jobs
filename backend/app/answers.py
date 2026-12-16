"""Answer bank: questions asked once at setup and reused on every application.

match_question() maps a form field label (as the autofill extension sees it) to a saved answer.
"""
import re
from difflib import SequenceMatcher

# key, question, category, match patterns
DEFAULT_QUESTIONS: list[tuple[str, str, str, list[str]]] = [
    ("full_name", "Full name", "personal", [r"full name", r"^name$", r"your name"]),
    ("first_name", "First name", "personal", [r"first name", r"given name"]),
    ("last_name", "Last name", "personal", [r"last name", r"surname", r"family name"]),
    ("email", "Email", "personal", [r"e-?mail"]),
    ("phone", "Phone number (with +91)", "personal", [r"phone", r"mobile", r"contact number"]),
    ("current_city", "Current city", "personal", [r"current (city|location)", r"where are you (based|located)", r"^location$", r"^city$"]),
    ("gender", "Gender", "diversity", [r"gender"]),
    ("dob", "Date of birth", "personal", [r"date of birth", r"\bdob\b"]),
    ("linkedin", "LinkedIn URL", "links", [r"linkedin"]),
    ("github", "GitHub URL", "links", [r"github"]),
    ("portfolio", "Portfolio / website URL", "links", [r"portfolio", r"website", r"personal (site|url)"]),
    ("total_experience", "Total years of experience", "experience", [r"total (years of )?experience", r"years of (relevant )?experience", r"how many years"]),
    ("current_company", "Current company", "experience", [r"current (company|employer|organi[sz]ation)"]),
    ("current_title", "Current job title", "experience", [r"current (title|designation|role)"]),
    ("current_ctc", "Current CTC (LPA)", "compensation", [r"current ctc", r"current (salary|compensation|package)"]),
    ("expected_ctc", "Expected CTC (LPA)", "compensation", [r"expected ctc", r"expected (salary|compensation|package)", r"salary expectation"]),
    ("notice_period", "Notice period", "availability", [r"notice period", r"how soon can you (join|start)", r"earliest (start|joining) date", r"availability to (start|join)"]),
    ("serving_notice", "Are you currently serving notice? Last working day?", "availability", [r"serving notice", r"last working day"]),
    ("relocate", "Willing to relocate?", "availability", [r"relocat"]),
    ("work_mode", "Preferred work mode (onsite / hybrid / remote)", "availability", [r"work mode", r"(hybrid|onsite|on-site|remote) (work|preference)", r"comfortable working from (the )?office"]),
    ("preferred_locations", "Preferred job locations", "availability", [r"preferred (job )?locations?"]),
    ("work_auth_india", "Are you legally authorised to work in India?", "eligibility", [r"authori[sz]ed to work", r"work authori[sz]ation", r"eligible to work"]),
    ("sponsorship", "Will you need visa sponsorship?", "eligibility", [r"sponsor"]),
    ("highest_degree", "Highest qualification (degree, branch)", "education", [r"highest (qualification|degree|education)", r"^degree$"]),
    ("college", "College / university", "education", [r"college", r"university", r"institut"]),
    ("graduation_year", "Graduation year (batch)", "education", [r"graduation year", r"year of (passing|graduation)", r"\bbatch\b", r"passing year"]),
    ("cgpa", "Graduation CGPA / percentage", "education", [r"cgpa", r"gpa", r"graduation (percentage|marks)", r"aggregate"]),
    ("class_12", "Class 12 percentage", "education", [r"12th", r"class (xii|12)", r"higher secondary", r"intermediate"]),
    ("class_10", "Class 10 percentage", "education", [r"10th", r"class (x|10)\b", r"secondary school", r"sslc|matric"]),
    ("backlogs", "Any active backlogs?", "education", [r"backlog"]),
    ("gap_years", "Any education or career gap? Reason", "education", [r"\bgap\b"]),
    ("bond_ok", "Okay with a service agreement / bond?", "availability", [r"\bbond\b", r"service agreement"]),
    ("shifts_ok", "Okay with night or rotational shifts?", "availability", [r"shift"]),
    ("referral", "How did you hear about us?", "other", [r"how did you (hear|find|learn)", r"source of application"]),
    ("previously_applied", "Have you applied / worked here before?", "other", [r"(applied|worked) (here|with us|for us) before", r"former employee"]),
    ("disability", "Disability status", "diversity", [r"disabilit"]),
    ("why_switch", "Why are you looking for a change?", "pitch", [r"why (are you )?(looking|leaving|switch)", r"reason for (leaving|change)"]),
    ("about_me", "Tell us about yourself (short pitch)", "pitch", [r"tell us about yourself", r"about you", r"introduce yourself", r"summary"]),
    ("biggest_project", "Describe a project you are proud of", "pitch", [r"project you('| a)re proud", r"most (challenging|impactful) project"]),
]


def defaults_from_profile(p: dict) -> dict[str, str]:
    links = p.get("links") or {}
    prefs = p.get("prefs") or {}
    name = (p.get("name") or "").strip()
    first, _, last = name.partition(" ")
    edu = (p.get("education") or [{}])[0] if p.get("education") else {}
    exp = (p.get("experience") or [{}])[0] if p.get("experience") else {}
    v = {
        "full_name": name, "first_name": first, "last_name": last, "email": p.get("email", ""),
        "phone": p.get("phone", ""), "current_city": p.get("location", ""),
        "linkedin": links.get("linkedin", ""), "github": links.get("github", ""), "portfolio": links.get("portfolio", ""),
        "total_experience": f"{p['total_years']:g}" if p.get("total_years") is not None else "",
        "current_company": exp.get("company", ""), "current_title": exp.get("title", ""),
        "current_ctc": f"{prefs['current_ctc_lpa']:g} LPA" if prefs.get("current_ctc_lpa") else "",
        "expected_ctc": f"{prefs['expected_ctc_lpa']:g} LPA" if prefs.get("expected_ctc_lpa") else "",
        "notice_period": f"{prefs['notice_period_days']} days" if prefs.get("notice_period_days") is not None else "",
        "preferred_locations": ", ".join(prefs.get("cities") or []),
        "work_auth_india": "Yes", "sponsorship": "No",
        "highest_degree": edu.get("degree", ""), "college": edu.get("institution", ""),
        "graduation_year": edu.get("year", ""), "cgpa": edu.get("score", ""),
        "gender": "Prefer not to say", "disability": "Prefer not to say",
        "about_me": p.get("summary", ""),
    }
    return {k: x for k, x in v.items() if x}


def match_question(label: str, saved: list[dict]) -> dict | None:
    text = re.sub(r"\s+", " ", (label or "").lower()).strip(" *:?")
    if not text:
        return None
    by_key = {a["key"]: a for a in saved}
    for key, _, _, pats in DEFAULT_QUESTIONS:
        if any(re.search(p, text) for p in pats) and by_key.get(key, {}).get("answer"):
            return {**by_key[key], "match": "pattern"}
    best, best_r = None, 0.0
    for a in saved:
        if not a.get("answer"):
            continue
        r = SequenceMatcher(None, text, a["question"].lower()).ratio()
        if r > best_r:
            best, best_r = a, r
    return {**best, "match": f"similar ({best_r:.2f})"} if best and best_r >= 0.72 else None
