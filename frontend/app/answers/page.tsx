"use client";
import { useEffect, useMemo, useState } from "react";
import { api, type Answer } from "@/lib/api";

const ORDER = ["personal", "links", "experience", "compensation", "availability", "eligibility", "education", "pitch", "diversity", "other", "learned", "custom"];

export default function AnswersPage() {
  const [items, setItems] = useState<Answer[]>([]);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [saved, setSaved] = useState<string | null>(null);
  const [newQ, setNewQ] = useState("");
  const [newA, setNewA] = useState("");

  const load = () => api.answers().then(setItems);
  useEffect(() => { load(); }, []);

  const groups = useMemo(() => {
    const g: Record<string, Answer[]> = {};
    for (const a of items) (g[a.category] ??= []).push(a);
    return Object.entries(g).sort(([a], [b]) => ORDER.indexOf(a) - ORDER.indexOf(b));
  }, [items]);

  async function save(a: Answer) {
    await api.saveAnswer({ ...a, answer: edits[a.key] ?? a.answer, approved: 1 });
    setSaved(a.key);
    setTimeout(() => setSaved(null), 1200);
    load();
  }

  const filled = items.filter((a) => a.answer).length;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold tracking-tight">Answer bank</h1>
        <p className="text-sm text-slate-500">
          Most applications ask the same questions. Answer them once here; the autofill extension reuses them on every form.
          New questions it meets are saved under <b>learned</b> for you to approve. {filled}/{items.length} answered.
        </p>
      </header>

      {groups.map(([cat, list]) => (
        <section key={cat} className="card">
          <h2 className="mb-3 font-semibold capitalize">{cat}</h2>
          <div className="space-y-3">
            {list.map((a) => (
              <div key={a.key} className="grid items-start gap-2 md:grid-cols-[1fr_1.4fr_auto]">
                <label className="pt-2 text-sm font-medium">
                  {a.question}
                  {!a.approved && <span className="chip ml-2 bg-amber-50 text-amber-700">AI draft - review</span>}
                </label>
                <textarea
                  rows={a.category === "pitch" || a.category === "learned" ? 3 : 1}
                  className="input"
                  value={edits[a.key] ?? a.answer}
                  onChange={(e) => setEdits({ ...edits, [a.key]: e.target.value })}
                />
                <div className="flex gap-1">
                  <button className="btn-ghost py-1.5" onClick={() => save(a)}>{saved === a.key ? "Saved" : a.approved ? "Save" : "Approve"}</button>
                  {(a.category === "custom" || a.category === "learned") && (
                    <button className="btn-ghost py-1.5 text-rose-600" onClick={() => api.deleteAnswer(a.key).then(load)}>✕</button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      ))}

      <section className="card">
        <h2 className="mb-3 font-semibold">Add your own question</h2>
        <div className="grid gap-2 md:grid-cols-[1fr_1.4fr_auto]">
          <input className="input" placeholder="e.g. Are you comfortable with a 6-day week?" value={newQ} onChange={(e) => setNewQ(e.target.value)} />
          <input className="input" placeholder="Your answer" value={newA} onChange={(e) => setNewA(e.target.value)} />
          <button
            className="btn"
            disabled={!newQ}
            onClick={async () => {
              const key = "custom_" + newQ.toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 50);
              await api.saveAnswer({ key, question: newQ, answer: newA, category: "custom", approved: 1 });
              setNewQ(""); setNewA(""); load();
            }}
          >
            Add
          </button>
        </div>
      </section>
    </div>
  );
}
