"use client";
import { useState } from "react";
import { api, type Captured, type DiscoveryItem, type DiscoveryQuestion } from "@/lib/api";

type Q = DiscoveryQuestion & { answer: string; isFollowUp?: boolean };
type Row = DiscoveryItem & { approve: boolean; bullet: string };

/**
 * Experience discovery: asks about missing skills, follows up once on vague answers,
 * turns real answers into resume bullets, and saves only what the user approves.
 */
export function Discovery({ jobIds, title, onSaved }: { jobIds?: string[]; title?: string; onSaved?: () => void }) {
  const [qs, setQs] = useState<Q[] | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [noExp, setNoExp] = useState<string[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [source, setSource] = useState<string | null>(null);

  async function start() {
    setBusy("q");
    setNote(null);
    try {
      const r = await api.discoverQuestions(jobIds);
      setSource(r.source);
      setRows([]);
      setNoExp([]);
      if (!r.questions.length) setNote(r.note ?? "No open gaps. Nice!");
      setQs(r.questions.map((q) => ({ ...q, answer: "" })));
    } catch (e) {
      setNote((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  async function submit() {
    if (!qs) return;
    setBusy("a");
    try {
      const answered = qs.filter((q) => q.answer.trim());
      const skipped = qs.filter((q) => !q.answer.trim()).map((q) => q.gap);
      const r = await api.discoverAnswers(
        answered.map((q) => ({ gap: q.gap, question: q.question, answer: q.answer, is_follow_up: q.isFollowUp })),
      );
      const captured = r.items.filter((i) => i.status === "captured" && i.experience?.bullet);
      const follow = r.items.filter((i) => i.status === "follow_up");
      setRows((old) => [...old, ...captured.map((i) => ({ ...i, approve: true, bullet: i.experience!.bullet }))]);
      setNoExp((old) => [...old, ...r.items.filter((i) => i.status === "no_experience").map((i) => i.gap)]);
      // only one follow-up round per gap; unanswered questions are simply left for later
      setQs(
        follow.map((i) => ({
          gap: i.gap,
          question: i.follow_up_question,
          why_it_matters: "Follow-up: a few specifics make the bullet much stronger.",
          examples: [],
          answer: "",
          isFollowUp: true,
        })),
      );
      if (!follow.length && !captured.length && skipped.length === qs.length) setNote("Nothing answered yet.");
    } catch (e) {
      setNote((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  async function save() {
    setBusy("s");
    try {
      const approve = rows
        .filter((r) => r.approve)
        .map((r) => ({ gap: r.gap, experience: { ...(r.experience as Captured), bullet: r.bullet } }));
      await api.saveDiscoveries(approve, noExp, jobIds);
      setNote(`Saved ${approve.length} experience${approve.length === 1 ? "" : "s"} to your profile. They now count in scores and tailoring.`);
      setRows([]);
      setQs(null);
      setNoExp([]);
      onSaved?.();
    } catch (e) {
      setNote((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  const band = (c: number) => (c >= 90 ? "Direct" : c >= 75 ? "Transferable" : c >= 60 ? "Adjacent" : "Weak");

  return (
    <section className="card space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-semibold">{title ?? "Find experience you forgot to write down"}</h2>
          <p className="text-sm text-slate-500">
            A few questions about the skills you're missing. Many people have done it in a project, internship or course
            but never put it on their resume. Nothing is added without your approval.
          </p>
        </div>
        {!qs && !rows.length && (
          <button className="btn" onClick={start} disabled={busy === "q"}>{busy === "q" ? "Preparing…" : "Start (2-5 min)"}</button>
        )}
      </div>

      {note && <p className="rounded-lg bg-indigo-50 p-3 text-sm text-indigo-800">{note}</p>}

      {qs && qs.length > 0 && (
        <div className="space-y-4">
          {qs.map((q, i) => (
            <div key={q.gap + i} className="rounded-lg border border-slate-200 p-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="chip bg-rose-50 text-rose-700">{q.gap}</span>
                {q.isFollowUp && <span className="chip bg-amber-50 text-amber-700">follow-up</span>}
                <span className="text-xs text-slate-500">{q.why_it_matters}</span>
              </div>
              <p className="mt-2 text-sm font-medium">{q.question}</p>
              {q.examples.length > 0 && <p className="text-xs text-slate-500">Counts: {q.examples.join(" · ")}</p>}
              <textarea
                className="input mt-2 h-16"
                placeholder="Describe it in your own words, or write 'no'. Leave empty to skip."
                value={q.answer}
                onChange={(e) => setQs(qs.map((x, j) => (j === i ? { ...x, answer: e.target.value } : x)))}
              />
            </div>
          ))}
          <div className="flex gap-2">
            <button className="btn" onClick={submit} disabled={busy === "a"}>{busy === "a" ? "Reading answers…" : "Submit answers"}</button>
            <button className="btn-ghost" onClick={() => setQs([])}>Skip the rest</button>
          </div>
          {source === "template" && <p className="text-xs text-slate-400">Standard questions (add an AI key for questions written for you).</p>}
        </div>
      )}

      {rows.length > 0 && (
        <div className="space-y-3">
          <p className="text-sm font-semibold">Resume bullets from your answers. Edit, untick what's wrong, then save.</p>
          {rows.map((r, i) => (
            <div key={r.gap + i} className="flex gap-3 rounded-lg bg-emerald-50 p-3">
              <input type="checkbox" className="mt-1" checked={r.approve} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, approve: e.target.checked } : x)))} />
              <div className="flex-1 space-y-1">
                <div className="flex flex-wrap gap-2 text-xs">
                  <span className="chip bg-white">{r.gap}</span>
                  <span className="text-emerald-800">{band(r.experience?.confidence ?? 0)} match · {r.experience?.confidence}%</span>
                  {r.experience?.context && <span className="text-slate-500">{r.experience.context}</span>}
                </div>
                <textarea className="input h-14 bg-white" value={r.bullet} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, bullet: e.target.value } : x)))} />
              </div>
            </div>
          ))}
        </div>
      )}

      {(rows.length > 0 || (qs && qs.length === 0 && noExp.length > 0)) && (
        <div className="flex flex-wrap items-center gap-3">
          <button className="btn" onClick={save} disabled={busy === "s"}>{busy === "s" ? "Saving…" : "Save to my profile"}</button>
          {noExp.length > 0 && <span className="text-xs text-slate-500">Won't ask again about: {noExp.join(", ")}</span>}
        </div>
      )}
    </section>
  );
}
