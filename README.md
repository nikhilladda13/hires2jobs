# hires2jobs

A job-hunting dashboard for India. It finds jobs that fit your resume, your chosen domain, or both, scores each job out of 10 with reasons, checks your resume against ATS keywords, tailors it per company, and keeps an answer bank so applications can be filled in automatically.

## What works today (MVP)

| Feature | Status |
|---|---|
| Resume upload (PDF / DOCX) and parsing: skills, experience, links | ✅ rule-based; AI parsing when an AI key is set |
| Matching by **resume**, **domain**, or **both** | ✅ |
| Score out of 10 with 7 parts: skills, experience, domain, ATS keywords, location & CTC, company type, freshness | ✅ |
| India specifics: CTC in LPA, notice period, Indian cities, 10th/12th/CGPA, bond and shift questions | ✅ |
| Startup / mid-size / large-company filters and a playbook for each | ✅ |
| ATS keyword check per job | ✅ |
| Resume tailoring, cover letter, "why this company", LinkedIn note | ✅ needs an AI key (Gemini / Groq / Claude) |
| AI recruiter review of a job | ✅ needs an AI key |
| "What this job really wants": must-haves, hidden preferences, risks for you, the company's wording | ✅ needs an AI key |
| Experience discovery: asks about missing skills, one follow-up on vague answers, turns real answers into bullets you approve | ✅ (AI-written questions with a key; standard questions without) |
| Skill gaps across all saved jobs, ranked by leverage (high = in 3+ jobs) | ✅ |
| Per-bullet match score (direct / transferable / adjacent / weak), rewording shown before/after with why it is still true | ✅ needs an AI key |
| Gap plan, interview prep and a downloadable tailoring report | ✅ needs an AI key |
| GitHub and portfolio analysis (skills you can prove) | ✅ |
| Resume builder for people without a resume, DOCX export | ✅ (AI rewrites bullets when key is set) |
| Answer bank (39 common Indian application questions, pre-filled from your profile) | ✅ |
| `POST /api/answers/match`: form label → saved answer (for the autofill extension) | ✅ |
| Application tracker with reply rate by company type | ✅ |
| Live jobs from Greenhouse / Lever / Ashby boards and the Adzuna India API | ✅ code ready; add companies / keys (see below) |
| Chrome extension that fills application forms | ⏳ next phase |
| WebMCP tools (`navigator.modelContext`) | ⏳ next phase |

The app ships with 22 **fictional sample jobs** (marked "sample") so it works before any live source is configured.

## Run it

Backend (Python 3.11+):

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

Frontend (Node 20+), in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The frontend forwards `/api/*` to the backend (`H2J_API` changes the backend URL).

### Turn on AI features (Gemini + Groq, optional Claude)

Copy `backend/.env.example` to `backend/.env` and add one or more keys:

```
GEMINI_API_KEY=...   # free: aistudio.google.com
GROQ_API_KEY=...     # free: console.groq.com
```

With both keys, each task uses the provider that suits it and falls back to the other if one fails or hits its rate limit:

| Task | First choice | Why |
|---|---|---|
| Resume parsing, tailoring, resume builder | Gemini | Long documents, careful writing |
| Job review, application answers (autofill) | Groq | Short and very fast |

`ANTHROPIC_API_KEY` adds Claude as a further option. Change the order with `AI_PROVIDER=groq` (first for everything) or `AI_ROUTE_TAILOR=groq,gemini` (one task), and the models with `GEMINI_MODEL` / `GROQ_MODEL`. The sidebar shows which providers are active.

Without any key everything else still works; the AI buttons explain what is missing. When hosting, put the keys in the host's environment settings instead of a file.

### Live job sources

- **Company boards**: add companies to `backend/data/companies.json` (`ats` = greenhouse / lever / ashby, `token` = board name from the careers URL, `size` = small / mid / large). Only India-based or remote jobs are kept.
- **Adzuna India**: get free keys at developer.adzuna.com, then `export ADZUNA_APP_ID=... ADZUNA_APP_KEY=...`.
- Click **Refresh jobs** on the dashboard.

Naukri, LinkedIn and Indeed have no public job API and forbid scraping, so they will be supported by the browser extension (filling forms on pages you open yourself), not by fetching.

Optional: `GITHUB_TOKEN` raises the GitHub API rate limit for profile analysis.

## How scoring works

| Part | Weight | How |
|---|---|---|
| Skill match | 3.0 | Skills in the job vs. skills from your resume + GitHub + portfolio (or your domain's core skills in domain mode) |
| Experience fit | 1.5 | Your years vs. the job's range; flags over-qualification |
| Domain fit | 1.5 | Job title matches one of your chosen domains |
| ATS keywords | 1.5 | Share of the job's keywords that appear in your resume text |
| Location & CTC | 1.0 | Preferred city or remote; disclosed CTC vs. your expected CTC |
| Company type | 1.0 | Startup / mid-size / large matches your preference |
| Freshness | 0.5 | Newer postings get more replies |

In **both** mode, jobs outside your chosen domains are hidden (toggle "Include other domains" to see them).

## Project layout

```
backend/
  app/main.py            API routes
  app/scoring.py         score out of 10 + ATS report
  app/skills.py          skill taxonomy, domains, Indian cities
  app/resume_parser.py   PDF/DOCX text + rule-based parsing
  app/llm.py             AI features (parse, review, tailor, answers, builder)
  app/providers.py       Gemini / Groq / Claude routing with fallback
  app/job_sources.py     Greenhouse, Lever, Ashby, Adzuna, sample jobs
  app/github_profile.py  GitHub + portfolio analysis
  app/answers.py         answer bank questions and form-label matching
  app/discovery.py       skill gaps across jobs + experience discovery
  app/resume_docx.py     ATS-friendly DOCX export
  app/db.py              SQLite storage
  data/                  companies.json, sample_jobs.json
frontend/                Next.js + Tailwind dashboard
```

## Roadmap

1. **Chrome extension (autofill)**: reads application forms on Greenhouse, Lever, Ashby, Workday and Naukri, fills them from the answer bank via `/api/answers/match`, attaches the tailored resume, and stops before Submit so you review and click it yourself.
2. **WebMCP**: expose `searchJobs`, `scoreJob`, `tailorResume`, `getAnswer` as tools so browser AI agents can use hires2jobs.
3. Accounts and Postgres + pgvector for many users; embedding-based matching.
4. PDF export, referral finder, interview prep per company size.
