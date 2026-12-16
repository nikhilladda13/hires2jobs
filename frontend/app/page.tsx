"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ScoreBadge } from "@/components/ScoreBadge";
import { ago, api, exp, lpa, SIZE_LABEL, type JobSummary, type Profile, type Stats } from "@/lib/api";

const MODES: [string, string][] = [
  ["", "Auto"],
  ["resume", "By resume"],
  ["domain", "By domain"],
  ["both", "Both"],
];

export default function Dashboard() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [mode, setMode] = useState("");
  const [activeMode, setActiveMode] = useState("");
  const [size, setSize] = useState("");
  const [q, setQ] = useState("");
  const [minScore, setMinScore] = useState("0");
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const params: Record<string, string> = { min_score: minScore };
      if (mode) params.mode = mode;
      if (size) params.size = size;
      if (q) params.q = q;
      if (remoteOnly) params.remote = "true";
      if (showAll) params.include_out_of_domain = "true";
      const [p, s, j] = await Promise.all([api.profile(), api.stats(), api.jobs(params)]);
      setProfile(p);
      setStats(s);
      setJobs(j.jobs);
      setActiveMode(j.mode);
      setErr(null);
    } catch (e) {
      setErr(`Could not reach the API: ${(e as Error).message}. Is the backend running on port 8000?`);
    }
  }, [mode, size, q, minScore, remoteOnly, showAll]);

  useEffect(() => {
    load();
  }, [load]);

  async function refresh() {
    setBusy(true);
    setMsg(null);
    try {
      const r = await api.refresh();
      setMsg(
        `Fetched ${r.fetched} live jobs (${r.total} total).` +
          (r.note ? ` ${r.note}` : "") +
          (r.errors.length ? ` ${r.errors.length} source error(s): ${r.errors.slice(0, 2).join("; ")}` : ""),
      );
      await load();
    } finally {
      setBusy(false);
    }
  }

  async function save(id: string) {
    await api.setStatus(id, "saved");
    load();
  }

  const noProfile = profile && profile.mode === "none";

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Job matches</h1>
          <p className="text-sm text-slate-500">
            {activeMode === "both" && "Jobs in your chosen domains, ranked by how well your resume fits."}
            {activeMode === "resume" && "Ranked by how well your resume fits. Choose domains in your profile to narrow it down."}
            {activeMode === "domain" && "Ranked by your chosen domains. Upload a resume for a personal fit score."}
            {activeMode === "none" && "Upload a resume or choose a domain to get personal scores."}
          </p>
        </div>
        <button className="btn" onClick={refresh} disabled={busy}>
          {busy ? "Refreshing…" : "Refresh jobs"}
        </button>
      </header>

      {err && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{err}</div>}
      {msg && <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-3 text-sm text-indigo-800">{msg}</div>}

      {noProfile && (
        <div className="card flex flex-wrap items-center justify-between gap-3 border-indigo-200 bg-indigo-50">
          <div>
            <p className="font-semibold">Start here: tell us what you're looking for</p>
            <p className="text-sm text-slate-600">Upload your resume, pick a domain, or both. No resume? Build one in 5 minutes.</p>
          </div>
          <div className="flex gap-2">
            <Link href="/profile" className="btn">Set up profile</Link>
            <Link href="/builder" className="btn-ghost">Build a resume</Link>
          </div>
        </div>
      )}

      {stats && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Strong matches (7+)" value={stats.strong_matches} sub={`of ${stats.jobs} jobs`} />
          <Stat label="Applied" value={stats.by_status.applied + stats.by_status.interview + stats.by_status.offer + stats.by_status.rejected} sub={`${stats.by_status.interview} interviews`} />
          <Stat label="Answer bank" value={`${stats.answers_filled}/${stats.answers_total}`} sub="questions ready for autofill" href="/answers" />
          <Stat label="Profile strength" value={`${stats.profile_strength.percent}%`} sub={Object.entries(stats.profile_strength.checks).find(([, v]) => !v)?.[0] ? `Next: ${Object.entries(stats.profile_strength.checks).find(([, v]) => !v)![0]}` : "Complete"} href="/profile" />
        </div>
      )}

      <div className="card flex flex-wrap items-end gap-3 p-4">
        <div>
          <span className="label">Match by</span>
          <div className="flex rounded-lg border border-slate-300 p-0.5">
            {MODES.map(([v, l]) => (
              <button
                key={v}
                onClick={() => setMode(v)}
                className={`rounded-md px-3 py-1.5 text-sm ${mode === v ? "bg-indigo-600 text-white" : "text-slate-600 hover:bg-slate-100"}`}
              >
                {l}
              </button>
            ))}
          </div>
        </div>
        <div>
          <span className="label">Company type</span>
          <select className="input" value={size} onChange={(e) => setSize(e.target.value)}>
            <option value="">All</option>
            <option value="small">Startup</option>
            <option value="mid">Mid-size</option>
            <option value="large">Large / MNC</option>
          </select>
        </div>
        <div>
          <span className="label">Min score</span>
          <select className="input" value={minScore} onChange={(e) => setMinScore(e.target.value)}>
            {["0", "5", "6.5", "8"].map((v) => (
              <option key={v} value={v}>{v === "0" ? "Any" : `${v}+`}</option>
            ))}
          </select>
        </div>
        <div className="min-w-48 flex-1">
          <span className="label">Search</span>
          <input className="input" placeholder="Title, company, skill, city…" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <label className="flex items-center gap-2 pb-2 text-sm">
          <input type="checkbox" checked={remoteOnly} onChange={(e) => setRemoteOnly(e.target.checked)} /> Remote only
        </label>
        <label className="flex items-center gap-2 pb-2 text-sm">
          <input type="checkbox" checked={showAll} onChange={(e) => setShowAll(e.target.checked)} /> Include other domains
        </label>
      </div>

      <div className="space-y-3">
        {jobs.length === 0 && !err && <p className="text-sm text-slate-500">No jobs match these filters.</p>}
        {jobs.map((j) => (
          <div key={j.id} className="card flex gap-4 transition hover:border-indigo-300">
            <ScoreBadge score={j.score} />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <Link href={`/jobs/${j.id}`} className="text-lg font-semibold hover:text-indigo-700">{j.title}</Link>
                  <p className="text-sm text-slate-600">
                    {j.company} · <span className="font-medium">{SIZE_LABEL[j.company_size]}</span> · {j.remote ? "Remote" : j.location}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {j.is_sample && <span className="chip bg-amber-50 text-amber-700">sample</span>}
                  {j.application ? (
                    <span className="chip bg-indigo-50 text-indigo-700 capitalize">{j.application.status}</span>
                  ) : (
                    <button className="btn-ghost py-1" onClick={() => save(j.id)}>Save</button>
                  )}
                  <Link href={`/jobs/${j.id}`} className="btn py-1">Open</Link>
                </div>
              </div>
              <p className="mt-1 text-sm text-slate-500">
                {exp(j.experience_min, j.experience_max)} · {lpa(j.salary_min_lpa, j.salary_max_lpa)} · {ago(j.posted_at)}
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {j.score.matched_skills.map((s) => (
                  <span key={s} className="chip bg-emerald-50 text-emerald-700">✓ {s}</span>
                ))}
                {j.score.missing_skills.slice(0, 5).map((s) => (
                  <span key={s} className="chip bg-rose-50 text-rose-700">✗ {s}</span>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function Stat({ label, value, sub, href }: { label: string; value: number | string; sub: string; href?: string }) {
  const body = (
    <div className="card p-4">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-bold">{value}</p>
      <p className="text-xs text-slate-500">{sub}</p>
    </div>
  );
  return href ? <Link href={href}>{body}</Link> : body;
}
