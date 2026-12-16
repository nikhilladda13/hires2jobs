"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type Meta, type Prefs, type Profile } from "@/lib/api";

export default function ProfilePage() {
  const [p, setP] = useState<Profile | null>(null);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [prefs, setPrefs] = useState<Prefs>({});
  const [skills, setSkills] = useState("");
  const [gh, setGh] = useState("");
  const [pf, setPf] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);

  function apply(x: Profile) {
    setP(x);
    setPrefs({ remote_ok: true, ...(x.prefs ?? {}) });
    setSkills((x.skills ?? []).join(", "));
    setGh(x.github?.username ?? x.links?.github?.split("/").filter(Boolean).pop() ?? "");
    setPf(x.portfolio?.url ?? x.links?.portfolio ?? "");
  }

  useEffect(() => {
    Promise.all([api.profile(), api.meta()]).then(([x, m]) => { apply(x); setMeta(m); });
  }, []);

  async function run(name: string, fn: () => Promise<string>) {
    setBusy(name);
    setNote(null);
    try {
      setNote({ ok: true, text: await fn() });
    } catch (e) {
      setNote({ ok: false, text: (e as Error).message });
    } finally {
      setBusy(null);
    }
  }

  const toggle = (k: "domains" | "cities" | "company_sizes", v: string) =>
    setPrefs((x) => {
      const cur = x[k] ?? [];
      return { ...x, [k]: cur.includes(v) ? cur.filter((y) => y !== v) : [...cur, v] };
    });
  const num = (v: string) => (v === "" ? undefined : Number(v));

  if (!p || !meta) return <p className="text-sm text-slate-500">Loading…</p>;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold tracking-tight">Profile & resume</h1>
        <p className="text-sm text-slate-500">Upload a resume, choose domains, or both. Matching uses whatever you give it.</p>
      </header>
      {note && (
        <div className={`rounded-lg border p-3 text-sm ${note.ok ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-red-200 bg-red-50 text-red-700"}`}>
          {note.text}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card space-y-3">
          <h2 className="font-semibold">1. Resume</h2>
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 p-6 text-center hover:border-indigo-400">
            <span className="font-medium">{busy === "upload" ? "Reading your resume…" : "Drop or choose a PDF / DOCX"}</span>
            <span className="text-xs text-slate-500">{p.resume_filename ? `Current: ${p.resume_filename} (parsed by ${p.parsed_by})` : "Max 5 MB, text-based PDF"}</span>
            <input
              type="file"
              accept=".pdf,.docx,.txt"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) run("upload", async () => { const r = await api.uploadResume(f); apply(r.profile); return r.warning ?? `Parsed ${r.profile.skills?.length ?? 0} skills and ${r.profile.total_years ?? 0} years of experience. Answer bank updated.`; });
              }}
            />
          </label>
          <p className="text-sm text-slate-500">No resume? <Link href="/builder" className="text-indigo-600">Build one here</Link>.</p>
          {(p.name || p.email) && (
            <div className="grid grid-cols-2 gap-2 text-sm">
              <Field k="Name" v={p.name} /><Field k="Email" v={p.email} /><Field k="Phone" v={p.phone} />
              <Field k="City" v={p.location} /><Field k="Experience" v={p.total_years != null ? `${p.total_years} yrs` : ""} />
              <Field k="LinkedIn" v={p.links?.linkedin} />
            </div>
          )}
          <div>
            <span className="label">Skills (edit freely, comma separated)</span>
            <textarea className="input h-20" value={skills} onChange={(e) => setSkills(e.target.value)} />
          </div>
        </section>

        <section className="card space-y-4">
          <h2 className="font-semibold">2. GitHub & portfolio</h2>
          <div>
            <span className="label">GitHub username</span>
            <div className="flex gap-2">
              <input className="input" value={gh} onChange={(e) => setGh(e.target.value)} placeholder="e.g. torvalds" />
              <button className="btn-ghost shrink-0" disabled={!gh || busy === "gh"} onClick={() => run("gh", async () => { apply(await api.linkGithub(gh)); return "GitHub linked."; })}>
                {busy === "gh" ? "Reading…" : "Analyse"}
              </button>
            </div>
          </div>
          {p.github && (
            <div className="rounded-lg bg-slate-50 p-3 text-sm">
              <p><b>{p.github.public_repos}</b> repos · <b>{p.github.total_stars}</b> stars · {Object.keys(p.github.languages).join(", ")}</p>
              <p className="mt-1 text-slate-600">Skills proven on GitHub: {p.github.skills.join(", ") || "none detected"}</p>
              <ul className="mt-2 space-y-1">
                {p.github.top_repos.slice(0, 4).map((r) => (
                  <li key={r.name}><a href={r.url} target="_blank" rel="noreferrer" className="font-medium text-indigo-600">{r.name}</a> <span className="text-slate-500">★{r.stars} {r.description}</span></li>
                ))}
              </ul>
            </div>
          )}
          <div>
            <span className="label">Portfolio website</span>
            <div className="flex gap-2">
              <input className="input" value={pf} onChange={(e) => setPf(e.target.value)} placeholder="yourname.dev" />
              <button className="btn-ghost shrink-0" disabled={!pf || busy === "pf"} onClick={() => run("pf", async () => { apply(await api.linkPortfolio(pf)); return "Portfolio linked."; })}>
                {busy === "pf" ? "Reading…" : "Analyse"}
              </button>
            </div>
            {p.portfolio && <p className="mt-1 text-sm text-slate-600">Skills found: {p.portfolio.skills.join(", ") || "none"}</p>}
          </div>
        </section>
      </div>

      <section className="card space-y-5">
        <h2 className="font-semibold">3. What you're looking for</h2>
        <div>
          <span className="label">Domains (leave empty to match on resume only)</span>
          <div className="flex flex-wrap gap-2">
            {meta.domains.map((d) => <Pill key={d} on={prefs.domains?.includes(d)} onClick={() => toggle("domains", d)}>{d}</Pill>)}
          </div>
        </div>
        <div>
          <span className="label">Preferred cities</span>
          <div className="flex flex-wrap gap-2">
            {meta.cities.map((c) => <Pill key={c} on={prefs.cities?.includes(c)} onClick={() => toggle("cities", c)}>{c}</Pill>)}
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={prefs.remote_ok ?? true} onChange={(e) => setPrefs({ ...prefs, remote_ok: e.target.checked })} /> Open to remote</label>
          </div>
        </div>
        <div>
          <span className="label">Company type</span>
          <div className="flex flex-wrap gap-2">
            {[["small", "Startup"], ["mid", "Mid-size"], ["large", "Large / MNC"]].map(([v, l]) => (
              <Pill key={v} on={prefs.company_sizes?.includes(v)} onClick={() => toggle("company_sizes", v)}>{l}</Pill>
            ))}
          </div>
        </div>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <NumField label="Current CTC (LPA)" value={prefs.current_ctc_lpa} onChange={(v) => setPrefs({ ...prefs, current_ctc_lpa: num(v) })} />
          <NumField label="Expected CTC (LPA)" value={prefs.expected_ctc_lpa} onChange={(v) => setPrefs({ ...prefs, expected_ctc_lpa: num(v) })} />
          <NumField label="Notice period (days)" value={prefs.notice_period_days} onChange={(v) => setPrefs({ ...prefs, notice_period_days: num(v) })} />
          <NumField label="Years of experience" value={prefs.years_experience ?? p.total_years} onChange={(v) => setPrefs({ ...prefs, years_experience: num(v) })} />
        </div>
        <button
          className="btn"
          disabled={busy === "save"}
          onClick={() => run("save", async () => {
            apply(await api.updateProfile({ prefs, skills: skills.split(",").map((s) => s.trim()).filter(Boolean) }));
            return "Saved. Your matches and answer bank are updated.";
          })}
        >
          {busy === "save" ? "Saving…" : "Save preferences"}
        </button>
      </section>
    </div>
  );
}

function Field({ k, v }: { k: string; v?: string }) {
  return <div><span className="text-xs text-slate-500">{k}</span><p className="truncate font-medium">{v || "-"}</p></div>;
}

function Pill({ on, onClick, children }: { on?: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button onClick={onClick} className={`rounded-full border px-3 py-1 text-sm ${on ? "border-indigo-600 bg-indigo-600 text-white" : "border-slate-300 bg-white text-slate-700 hover:border-indigo-400"}`}>
      {children}
    </button>
  );
}

function NumField({ label, value, onChange }: { label: string; value?: number; onChange: (v: string) => void }) {
  return (
    <div>
      <span className="label">{label}</span>
      <input type="number" min={0} step="0.5" className="input" value={value ?? ""} onChange={(e) => onChange(e.target.value)} />
    </div>
  );
}
