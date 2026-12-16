"use client";
import Link from "next/link";
import { use, useCallback, useEffect, useState } from "react";
import { Discovery } from "@/components/Discovery";
import { Breakdown, ScoreBadge } from "@/components/ScoreBadge";
import { ago, api, exp, lpa, SIZE_LABEL, type JobDetail, type SuccessProfile, type Tailored } from "@/lib/api";

type Review = Awaited<ReturnType<typeof api.review>>;
const STATUSES = ["saved", "applied", "interview", "offer", "rejected"];

const SIZE_TIPS: Record<string, string[]> = {
  small: [
    "Founders read applications themselves: send a short LinkedIn note or email along with the application.",
    "Lead with things you built and shipped end to end; link GitHub and live demos.",
    "Expect a take-home task or a pairing round rather than pure DSA.",
  ],
  mid: [
    "Find the hiring manager or a team engineer on LinkedIn and ask for a referral.",
    "Show measurable impact (latency, users, revenue) and depth in their core stack.",
    "Expect DSA + one system design or project deep-dive round.",
  ],
  large: [
    "ATS filters first: mirror the job's exact keywords where they are true.",
    "A referral roughly doubles your chances; ask alumni from your college.",
    "Prepare DSA (LeetCode medium), system design basics and behavioural (STAR) answers.",
  ],
};

export default function JobPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [job, setJob] = useState<JobDetail | null>(null);
  const [review, setReview] = useState<Review | null>(null);
  const [tailored, setTailored] = useState<Tailored | null>(null);
  const [sp, setSp] = useState<SuccessProfile | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    const j = await api.job(id);
    setJob(j);
    setTailored(j.tailored);
    setSp(j.success_profile);
  }, [id]);
  useEffect(() => {
    load().catch((e) => setErr(e.message));
  }, [load]);

  async function run(name: string, fn: () => Promise<void>) {
    setBusy(name);
    setErr(null);
    try {
      await fn();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  if (!job) return <p className="text-sm text-slate-500">{err ?? "Loading…"}</p>;

  return (
    <div className="space-y-6">
      <Link href="/" className="text-sm text-indigo-600 hover:underline">← All matches</Link>

      <div className="card flex flex-wrap items-start gap-5">
        <ScoreBadge score={job.score} size="lg" />
        <div className="min-w-0 flex-1">
          <h1 className="text-2xl font-bold tracking-tight">{job.title}</h1>
          <p className="text-slate-600">
            {job.company} · {SIZE_LABEL[job.company_size]} · {job.remote ? "Remote" : job.location}
          </p>
          <p className="mt-1 text-sm text-slate-500">
            {exp(job.experience_min, job.experience_max)} · {lpa(job.salary_min_lpa, job.salary_max_lpa)} · posted {ago(job.posted_at)} · via {job.source}
            {job.is_sample && <span className="chip ml-2 bg-amber-50 text-amber-700">sample job</span>}
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <a href={job.url} target="_blank" rel="noreferrer" className="btn">Open application ↗</a>
            <select
              className="input w-auto"
              value={job.application?.status ?? ""}
              onChange={(e) => run("status", async () => { await api.setStatus(job.id, e.target.value); await load(); })}
            >
              <option value="" disabled>Track status…</option>
              {STATUSES.map((s) => <option key={s} value={s}>{s[0].toUpperCase() + s.slice(1)}</option>)}
            </select>
          </div>
        </div>
      </div>

      {err && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{err}</div>}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-1">
          <section className="card">
            <h2 className="mb-3 font-semibold">Why {job.score.score.toFixed(1)} / 10</h2>
            <Breakdown score={job.score} />
          </section>

          <section className="card">
            <h2 className="mb-2 font-semibold">AI recruiter review</h2>
            {!review ? (
              <button className="btn-ghost" disabled={busy === "review"} onClick={() => run("review", async () => setReview(await api.review(job.id)))}>
                {busy === "review" ? "Reviewing…" : "Get a second opinion"}
              </button>
            ) : (
              <div className="space-y-2 text-sm">
                <p><span className="font-semibold">{review.fit_score.toFixed(1)}/10</span> · {review.verdict}</p>
                <List title="Strengths" items={review.strengths} tone="text-emerald-700" />
                <List title="Gaps" items={review.gaps} tone="text-rose-700" />
                <List title="Red flags" items={review.red_flags} tone="text-amber-700" />
                <List title="How to stand out" items={review.how_to_stand_out} tone="text-indigo-700" />
              </div>
            )}
          </section>

          <section className="card">
            <h2 className="mb-2 font-semibold">What this job really wants</h2>
            {!sp ? (
              <>
                <p className="mb-2 text-sm text-slate-500">Must-haves, hidden preferences and risks for you, read from the job description.</p>
                <button className="btn-ghost" disabled={busy === "sp"} onClick={() => run("sp", async () => setSp(await api.successProfile(job.id)))}>
                  {busy === "sp" ? "Analysing…" : "Analyse this job"}
                </button>
              </>
            ) : (
              <div className="space-y-2 text-sm">
                <p className="text-slate-600">{sp.role_archetype} · {sp.company_stage}</p>
                <List title="Must have" items={sp.must_have} tone="text-slate-700" />
                <List title="Nice to have" items={sp.nice_to_have} tone="text-slate-500" />
                <List title="Hidden preferences" items={sp.implicit_preferences} tone="text-indigo-700" />
                <List title="Risks for you" items={sp.red_flags} tone="text-amber-700" />
                <List title="How to handle them" items={sp.risk_mitigations} tone="text-emerald-700" />
                {sp.terminology_map.length > 0 && (
                  <div>
                    <p className="text-xs font-semibold uppercase text-slate-500">Use their words</p>
                    <ul className="text-slate-600">{sp.terminology_map.map((t) => <li key={t.yours}>{t.yours} → <b>{t.theirs}</b></li>)}</ul>
                  </div>
                )}
              </div>
            )}
          </section>

          <section className="card">
            <h2 className="mb-2 font-semibold">Playbook: {SIZE_LABEL[job.company_size]}</h2>
            <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">
              {SIZE_TIPS[job.company_size].map((t) => <li key={t}>{t}</li>)}
            </ul>
          </section>
        </div>

        <div className="space-y-6 lg:col-span-2">
          <section className="card">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-semibold">ATS check</h2>
              {job.ats && <span className="text-sm text-slate-500">Your resume covers <b>{job.ats.match_percent}%</b> of the job's keywords</span>}
            </div>
            {!job.ats ? (
              <p className="text-sm text-slate-500">Upload or <Link className="text-indigo-600" href="/builder">build</Link> a resume to run the ATS check.</p>
            ) : (
              <>
                <div className="flex flex-wrap gap-1.5">
                  {job.ats.present.map((k) => <span key={k} className="chip bg-emerald-50 text-emerald-700">✓ {k}</span>)}
                  {job.ats.missing.map((k) => <span key={k} className="chip bg-rose-50 text-rose-700">✗ {k}</span>)}
                </div>
                <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600">
                  {job.ats.tips.map((t) => <li key={t}>{t}</li>)}
                </ul>
                <div className="mt-4 flex flex-wrap gap-2">
                  <button className="btn" disabled={busy === "tailor"} onClick={() => run("tailor", async () => setTailored(await api.tailor(job.id)))}>
                    {busy === "tailor" ? "Tailoring… (about a minute)" : tailored ? "Re-tailor resume" : "Tailor my resume for this job"}
                  </button>
                  {tailored && <a className="btn-ghost" href={`/api/jobs/${job.id}/resume.docx`}>Download tailored DOCX</a>}
                </div>
              </>
            )}
          </section>

          {job.gaps.length > 0 && job.ats && (
            <Discovery jobIds={[job.id]} title={`Missing ${job.gaps.slice(0, 4).join(", ")}? Let's check`} onSaved={load} />
          )}

          {tailored && <TailoredView t={tailored} jobId={job.id} />}

          <section className="card">
            <h2 className="mb-2 font-semibold">Job description</h2>
            <p className="whitespace-pre-line text-sm leading-relaxed text-slate-700">{job.description}</p>
          </section>
        </div>
      </div>
    </div>
  );
}

function List({ title, items, tone }: { title: string; items: string[]; tone: string }) {
  if (!items.length) return null;
  return (
    <div>
      <p className={`text-xs font-semibold uppercase ${tone}`}>{title}</p>
      <ul className="list-disc pl-5 text-slate-600">{items.map((i) => <li key={i}>{i}</li>)}</ul>
    </div>
  );
}

const BAND: Record<string, string> = {
  direct: "bg-emerald-50 text-emerald-700",
  transferable: "bg-indigo-50 text-indigo-700",
  adjacent: "bg-amber-50 text-amber-700",
  weak: "bg-rose-50 text-rose-700",
};

function TailoredView({ t, jobId }: { t: Tailored; jobId: string }) {
  const [copied, setCopied] = useState<string | null>(null);
  const copy = (k: string, v: string) => navigator.clipboard.writeText(v).then(() => { setCopied(k); setTimeout(() => setCopied(null), 1500); });
  return (
    <section className="card space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold">Tailored resume</h2>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <span>ATS keywords: <b className="text-slate-500">{t.ats_before}%</b> → <b className="text-emerald-600">{t.ats_after}%</b></span>
          {t.jd_coverage_percent != null && <span>Must-haves covered: <b>{t.jd_coverage_percent}%</b></span>}
          <a className="text-indigo-600 hover:underline" href={`/api/jobs/${jobId}/report.md`}>Download report</a>
        </div>
      </div>
      <div>
        <p className="font-medium">{t.headline}</p>
        <p className="text-sm text-slate-600">{t.summary}</p>
      </div>
      <div className="flex flex-wrap gap-1.5">{t.skills.map((s) => <span key={s} className="chip">{s}</span>)}</div>
      {t.experience.map((e) => (
        <div key={e.title + e.company} className="text-sm">
          <p className="font-medium">{e.title}, {e.company} <span className="font-normal text-slate-400">{e.start} – {e.end}</span></p>
          <ul className="list-disc pl-5 text-slate-600">{e.bullets.map((b) => <li key={b}>{b}</li>)}</ul>
        </div>
      ))}
      {t.bullet_map && t.bullet_map.length > 0 && (
        <details className="rounded-lg border border-slate-200 p-3" open>
          <summary className="cursor-pointer text-sm font-semibold">How each bullet matches the job</summary>
          <div className="mt-3 space-y-3">
            {t.bullet_map.map((b, i) => (
              <div key={i} className="text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`chip capitalize ${BAND[b.match_type] ?? ""}`}>{b.match_type} · {b.confidence}%</span>
                  <span className="text-xs text-slate-500">for: {b.requirement}</span>
                </div>
                <p className="mt-1">{b.final_bullet}</p>
                {b.change_made && (
                  <p className="mt-1 text-xs text-slate-500">
                    <b>{b.change_made}</b>. Was: “{b.original_bullet || "from your discovery answers"}”. Still true because {b.why_truthful}
                  </p>
                )}
              </div>
            ))}
          </div>
        </details>
      )}
      {t.gap_plan && t.gap_plan.length > 0 && (
        <div className="rounded-lg bg-slate-50 p-3 text-sm">
          <p className="font-semibold">Gaps and what to do</p>
          <ul className="list-disc pl-5 text-slate-600">{t.gap_plan.map((g) => <li key={g.requirement}><b>{g.requirement}</b>: {g.recommendation}. {g.note}</li>)}</ul>
        </div>
      )}
      {t.interview_prep && t.interview_prep.length > 0 && (
        <div className="rounded-lg bg-indigo-50 p-3 text-sm">
          <p className="font-semibold text-indigo-800">Prepare for the interview</p>
          <ul className="list-disc pl-5 text-indigo-900">{t.interview_prep.map((x) => <li key={x}>{x}</li>)}</ul>
        </div>
      )}
      {t.gaps_to_learn.length > 0 && (
        <div className="rounded-lg bg-amber-50 p-3 text-sm">
          <p className="font-semibold text-amber-800">Not added (you don't have these yet) - worth learning:</p>
          <p className="text-amber-800">{t.gaps_to_learn.join(", ")}</p>
        </div>
      )}
      {(
        [
          ["cover", "Cover letter", t.cover_letter],
          ["why", "Why this company?", t.why_this_company],
          ["dm", "LinkedIn note to recruiter / founder", t.outreach_message],
        ] as const
      ).map(([k, title, v]) => (
        <div key={k}>
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold uppercase text-slate-500">{title}</p>
            <button className="text-xs text-indigo-600" onClick={() => copy(k, v)}>{copied === k ? "Copied" : "Copy"}</button>
          </div>
          <p className="whitespace-pre-line rounded-lg bg-slate-50 p-3 text-sm text-slate-700">{v}</p>
        </div>
      ))}
    </section>
  );
}
