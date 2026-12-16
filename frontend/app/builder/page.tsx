"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Exp = { title: string; company: string; start: string; end: string; text: string };
type Proj = { name: string; tech: string; link: string; text: string };

const emptyExp: Exp = { title: "", company: "", start: "", end: "", text: "" };
const emptyProj: Proj = { name: "", tech: "", link: "", text: "" };

export default function Builder() {
  const [ai, setAi] = useState(false);
  const [f, setF] = useState({
    name: "", email: "", phone: "", location: "", linkedin: "", github: "", portfolio: "",
    target_role: "", summary: "", skills: "",
    degree: "", institution: "", year: "", cgpa: "", class_12: "", class_10: "",
    achievements: "",
  });
  const [exps, setExps] = useState<Exp[]>([{ ...emptyExp }]);
  const [projs, setProjs] = useState<Proj[]>([{ ...emptyProj }]);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => { api.health().then((h) => setAi(h.ai)).catch(() => {}); }, []);

  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setF({ ...f, [k]: e.target.value });
  const lines = (s: string) => s.split("\n").map((x) => x.replace(/^[-•*]\s*/, "").trim()).filter(Boolean);

  async function submit() {
    setBusy(true);
    setErr(null);
    try {
      const education = [{ degree: f.degree, institution: f.institution, year: f.year, score: f.cgpa ? `CGPA ${f.cgpa}` : "" }];
      if (f.class_12) education.push({ degree: "Class XII", institution: "", year: "", score: `${f.class_12}%` });
      if (f.class_10) education.push({ degree: "Class X", institution: "", year: "", score: `${f.class_10}%` });
      await api.build({
        name: f.name, email: f.email, phone: f.phone, location: f.location,
        linkedin: f.linkedin, github: f.github, portfolio: f.portfolio,
        target_role: f.target_role,
        summary: f.summary,
        skills: f.skills.split(",").map((s) => s.trim()).filter(Boolean),
        experience: exps.filter((e) => e.title || e.company).map((e) => ({ title: e.title, company: e.company, start: e.start, end: e.end, bullets: lines(e.text) })),
        projects: projs.filter((p) => p.name).map((p) => ({ name: p.name, description: p.text, tech: p.tech.split(",").map((s) => s.trim()).filter(Boolean), link: p.link })),
        education: education.filter((e) => e.degree),
        certifications: lines(f.achievements),
      });
      setDone(ai ? "Resume written by AI from your answers." : "Resume assembled from your answers.");
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold tracking-tight">Resume builder</h1>
        <p className="text-sm text-slate-500">
          No resume yet? Answer these in plain words. {ai ? "AI turns them into strong, ATS-friendly bullets without inventing anything." : "We'll format them into a clean ATS-friendly resume. (Turn on AI on the backend for rewritten bullets.)"}
        </p>
      </header>

      <section className="card grid gap-3 md:grid-cols-3">
        <h2 className="font-semibold md:col-span-3">About you</h2>
        <In label="Full name" v={f.name} on={set("name")} />
        <In label="Email" v={f.email} on={set("email")} />
        <In label="Phone (+91)" v={f.phone} on={set("phone")} />
        <In label="City" v={f.location} on={set("location")} />
        <In label="LinkedIn URL" v={f.linkedin} on={set("linkedin")} />
        <In label="GitHub URL" v={f.github} on={set("github")} />
        <In label="Portfolio URL" v={f.portfolio} on={set("portfolio")} />
        <In label="Role you want" v={f.target_role} on={set("target_role")} ph="e.g. Backend developer" />
        <In label="Skills (comma separated)" v={f.skills} on={set("skills")} ph="Python, SQL, React" />
        <div className="md:col-span-3">
          <span className="label">A few lines about yourself</span>
          <textarea className="input h-20" value={f.summary} onChange={set("summary")} placeholder="Final-year CSE student who likes building backend systems…" />
        </div>
      </section>

      <section className="card grid gap-3 md:grid-cols-3">
        <h2 className="font-semibold md:col-span-3">Education</h2>
        <In label="Degree & branch" v={f.degree} on={set("degree")} ph="B.Tech, Computer Science" />
        <In label="College" v={f.institution} on={set("institution")} />
        <In label="Graduation year" v={f.year} on={set("year")} ph="2026" />
        <In label="CGPA" v={f.cgpa} on={set("cgpa")} ph="8.2" />
        <In label="Class 12 %" v={f.class_12} on={set("class_12")} />
        <In label="Class 10 %" v={f.class_10} on={set("class_10")} />
      </section>

      <section className="card space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">Jobs & internships</h2>
          <button className="btn-ghost py-1" onClick={() => setExps([...exps, { ...emptyExp }])}>+ Add</button>
        </div>
        {exps.map((e, i) => (
          <div key={i} className="grid gap-3 rounded-lg bg-slate-50 p-3 md:grid-cols-4">
            {(["title", "company", "start", "end"] as const).map((k) => (
              <In key={k} label={{ title: "Role", company: "Company", start: "From", end: "To" }[k]} v={e[k]} ph={k === "end" ? "Present" : k === "start" ? "Jun 2025" : ""}
                on={(ev) => setExps(exps.map((x, j) => (j === i ? { ...x, [k]: ev.target.value } : x)))} />
            ))}
            <div className="md:col-span-4">
              <span className="label">What did you do? One point per line</span>
              <textarea className="input h-20" value={e.text} onChange={(ev) => setExps(exps.map((x, j) => (j === i ? { ...x, text: ev.target.value } : x)))} />
            </div>
          </div>
        ))}
      </section>

      <section className="card space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">Projects</h2>
          <button className="btn-ghost py-1" onClick={() => setProjs([...projs, { ...emptyProj }])}>+ Add</button>
        </div>
        {projs.map((p, i) => (
          <div key={i} className="grid gap-3 rounded-lg bg-slate-50 p-3 md:grid-cols-3">
            {(["name", "tech", "link"] as const).map((k) => (
              <In key={k} label={{ name: "Project name", tech: "Tech used", link: "Link (GitHub / live)" }[k]} v={p[k]}
                on={(ev) => setProjs(projs.map((x, j) => (j === i ? { ...x, [k]: ev.target.value } : x)))} />
            ))}
            <div className="md:col-span-3">
              <span className="label">What does it do? What was the result?</span>
              <textarea className="input h-16" value={p.text} onChange={(ev) => setProjs(projs.map((x, j) => (j === i ? { ...x, text: ev.target.value } : x)))} />
            </div>
          </div>
        ))}
      </section>

      <section className="card">
        <span className="label">Achievements, certifications, hackathons (one per line)</span>
        <textarea className="input h-20" value={f.achievements} onChange={set("achievements")} />
      </section>

      {err && <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{err}</div>}
      {done ? (
        <div className="card flex flex-wrap items-center justify-between gap-3 border-emerald-200 bg-emerald-50">
          <p className="text-sm text-emerald-800">{done} It is now your profile resume and is used for matching.</p>
          <div className="flex gap-2">
            <a className="btn" href="/api/resume.docx">Download DOCX</a>
            <a className="btn-ghost" href="/">See job matches</a>
          </div>
        </div>
      ) : (
        <button className="btn" onClick={submit} disabled={busy || !f.name}>{busy ? "Building…" : "Build my resume"}</button>
      )}
    </div>
  );
}

function In({ label, v, on, ph }: { label: string; v: string; on: (e: React.ChangeEvent<HTMLInputElement>) => void; ph?: string }) {
  return (
    <div>
      <span className="label">{label}</span>
      <input className="input" value={v} onChange={on} placeholder={ph} />
    </div>
  );
}
