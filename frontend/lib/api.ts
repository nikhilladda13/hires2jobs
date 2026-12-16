export type Part = { value: number; weight: number; points: number; reason: string };
export type Score = {
  score: number;
  label: "Excellent" | "Good" | "Fair" | "Weak";
  mode: string;
  in_domain: boolean;
  matched_skills: string[];
  missing_skills: string[];
  breakdown: Record<string, Part>;
};
export type Application = { job_id: string; status: string; notes: string; updated_at: string };
export type JobSummary = {
  id: string;
  title: string;
  company: string;
  company_size: "small" | "mid" | "large";
  location: string;
  cities: string[];
  remote: boolean;
  url: string;
  posted_at: string;
  source: string;
  ats: string;
  experience_min: number | null;
  experience_max: number | null;
  salary_min_lpa: number | null;
  salary_max_lpa: number | null;
  skills: string[];
  is_sample: boolean;
  score: Score;
  application: Application | null;
};
export type Ats = {
  keywords: string[];
  present: string[];
  missing: string[];
  match_percent: number;
  addable_from_profile: string[];
  tips: string[];
};
export type Experience = { title: string; company: string; start: string; end: string; bullets: string[] };
export type Project = { name: string; description: string; tech: string[]; link: string };
export type Education = { degree: string; institution: string; year: string; score: string };
export type BulletMatch = {
  section: string;
  final_bullet: string;
  original_bullet: string;
  requirement: string;
  match_type: "direct" | "transferable" | "adjacent" | "weak";
  confidence: number;
  change_made: string;
  why_truthful: string;
};
export type SuccessProfile = {
  role_archetype: string;
  company_stage: string;
  must_have: string[];
  nice_to_have: string[];
  implicit_preferences: string[];
  red_flags: string[];
  narrative_themes: string[];
  terminology_map: { yours: string; theirs: string }[];
  risk_mitigations: string[];
  ai_provider?: string;
};
export type Gap = {
  gap: string;
  count: number;
  leverage: "high" | "medium" | "low";
  covered: boolean;
  said_no: boolean;
  jobs: { id: string; title: string; company: string }[];
};
export type DiscoveryQuestion = { gap: string; question: string; why_it_matters: string; examples: string[] };
export type Captured = { title: string; context: string; bullet: string; skills: string[]; confidence: number };
export type DiscoveryItem = {
  gap: string;
  status: "captured" | "follow_up" | "no_experience";
  follow_up_question: string;
  experience: Captured | null;
};
export type Discovery = Captured & { id: string; gap: string; job_ids: string[]; added_at: number };
export type Tailored = {
  bullet_map?: BulletMatch[];
  jd_coverage_percent?: number;
  gap_plan?: { requirement: string; recommendation: string; note: string }[];
  interview_prep?: string[];
  ai_provider?: string;
  headline: string;
  summary: string;
  skills: string[];
  experience: Experience[];
  projects: Project[];
  keywords_added: string[];
  gaps_to_learn: string[];
  cover_letter: string;
  why_this_company: string;
  outreach_message: string;
  ats_before: number;
  ats_after: number;
};
export type JobDetail = Omit<JobSummary, "score" | "application"> & {
  description: string;
  score: Score;
  ats: Ats | null;
  application: Application | null;
  tailored: Tailored | null;
  success_profile: SuccessProfile | null;
  gaps: string[];
};
export type Prefs = {
  domains?: string[];
  cities?: string[];
  remote_ok?: boolean;
  expected_ctc_lpa?: number;
  current_ctc_lpa?: number;
  notice_period_days?: number;
  company_sizes?: string[];
  years_experience?: number;
};
export type Github = {
  username: string;
  public_repos: number;
  total_stars: number;
  languages: Record<string, number>;
  skills: string[];
  top_repos: { name: string; description: string; stars: number; language: string; url: string }[];
};
export type Profile = {
  name?: string;
  email?: string;
  phone?: string;
  location?: string;
  summary?: string;
  skills?: string[];
  total_years?: number;
  links?: { linkedin?: string; github?: string; portfolio?: string };
  experience?: Experience[];
  education?: Education[];
  projects?: Project[];
  resume_text?: string;
  resume_filename?: string;
  parsed_by?: string;
  prefs?: Prefs;
  github?: Github | null;
  portfolio?: { url: string; title: string; skills: string[] } | null;
  mode: "resume" | "domain" | "both" | "none";
};
export type Answer = { key: string; question: string; answer: string; category: string; approved: number };
export type Meta = { domains: string[]; cities: string[]; sizes: string[]; statuses: string[] };
export type Stats = {
  jobs: number;
  strong_matches: number;
  by_status: Record<string, number>;
  by_size: Record<string, { applied: number; responses: number }>;
  answers_filled: number;
  answers_total: number;
  profile_strength: { percent: number; checks: Record<string, boolean> };
};

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { cache: "no-store", ...init });
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`;
    try {
      const j = await r.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j);
    } catch {}
    throw new Error(msg);
  }
  return r.json();
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "content-type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  health: () => req<{ ok: boolean; ai: boolean; providers: string[]; routes: Record<string, string[]> }>("/api/health"),
  meta: () => req<Meta>("/api/meta"),
  profile: () => req<Profile>("/api/profile"),
  updateProfile: (patch: Partial<Profile>) => req<Profile>("/api/profile", json("PUT", patch)),
  uploadResume: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<{ profile: Profile; warning: string | null }>("/api/profile/resume", { method: "POST", body: fd });
  },
  linkGithub: (username: string) => req<Profile>("/api/profile/github", json("POST", { username })),
  linkPortfolio: (url: string) => req<Profile>("/api/profile/portfolio", json("POST", { url })),
  jobs: (params: Record<string, string>) =>
    req<{ mode: string; count: number; jobs: JobSummary[] }>("/api/jobs?" + new URLSearchParams(params)),
  job: (id: string) => req<JobDetail>(`/api/jobs/${id}`),
  refresh: () => req<{ fetched: number; errors: string[]; total: number; note: string | null }>("/api/jobs/refresh", { method: "POST" }),
  review: (id: string) =>
    req<{ fit_score: number; verdict: string; strengths: string[]; gaps: string[]; red_flags: string[]; how_to_stand_out: string[] }>(
      `/api/jobs/${id}/review`,
      { method: "POST" },
    ),
  tailor: (id: string) => req<Tailored>(`/api/jobs/${id}/tailor`, { method: "POST" }),
  setStatus: (id: string, status: string, notes = "") => req<Application>(`/api/applications/${id}`, json("PUT", { status, notes })),
  stats: () => req<Stats>("/api/stats"),
  answers: () => req<Answer[]>("/api/answers"),
  saveAnswer: (a: Partial<Answer> & { key: string }) => req(`/api/answers/${encodeURIComponent(a.key)}`, json("PUT", a)),
  deleteAnswer: (key: string) => req(`/api/answers/${encodeURIComponent(key)}`, { method: "DELETE" }),
  build: (intake: unknown) => req<Profile>("/api/builder", json("POST", intake)),
  successProfile: (id: string) => req<SuccessProfile>(`/api/jobs/${id}/success-profile`, { method: "POST" }),
  gaps: (jobIds?: string[]) =>
    req<{ jobs: { id: string; title: string; company: string }[]; gaps: Gap[]; discoveries: Discovery[] }>(
      "/api/gaps" + (jobIds?.length ? `?job_ids=${jobIds.join(",")}` : ""),
    ),
  discoverQuestions: (jobIds?: string[], limit = 5) =>
    req<{ questions: DiscoveryQuestion[]; source: string | null; note?: string }>(
      "/api/discover/questions",
      json("POST", { job_ids: jobIds, limit }),
    ),
  discoverAnswers: (answers: { gap: string; question: string; answer: string; is_follow_up?: boolean }[]) =>
    req<{ items: DiscoveryItem[]; source: string }>("/api/discover/answers", json("POST", { answers })),
  saveDiscoveries: (approve: { gap: string; experience: Captured }[], noExperience: string[], jobIds?: string[]) =>
    req<{ discoveries: Discovery[] }>("/api/discoveries", json("POST", { approve, no_experience: noExperience, job_ids: jobIds })),
  deleteDiscovery: (id: string) => req(`/api/discoveries/${id}`, { method: "DELETE" }),
  unskipGap: (gap: string) => req(`/api/discoveries/skipped/${encodeURIComponent(gap)}`, { method: "DELETE" }),
};

export const SIZE_LABEL: Record<string, string> = { small: "Startup", mid: "Mid-size", large: "Large / MNC" };

export function lpa(min: number | null, max: number | null) {
  if (min == null && max == null) return "CTC not disclosed";
  if (min != null && max != null) return `₹${min}-${max} LPA`;
  return `₹${min ?? max} LPA`;
}

export function exp(min: number | null, max: number | null) {
  if (min == null) return "Exp. not stated";
  if (min === 0 && (max ?? 0) <= 1) return "Fresher";
  return `${min}-${max ?? min + 3} yrs`;
}

export function ago(iso: string) {
  const d = Math.floor((Date.now() - new Date(iso).getTime()) / 86400000);
  return d <= 0 ? "today" : d === 1 ? "1 day ago" : `${d} days ago`;
}
