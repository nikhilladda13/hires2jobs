"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Discovery } from "@/components/Discovery";
import { api, type Discovery as Disc, type Gap } from "@/lib/api";

const LEV: Record<string, string> = {
  high: "bg-rose-600 text-white",
  medium: "bg-amber-500 text-white",
  low: "bg-slate-200 text-slate-700",
};

export default function GapsPage() {
  const [jobs, setJobs] = useState<{ id: string; title: string; company: string }[]>([]);
  const [gaps, setGaps] = useState<Gap[]>([]);
  const [found, setFound] = useState<Disc[]>([]);

  const load = useCallback(async () => {
    const r = await api.gaps();
    setJobs(r.jobs);
    setGaps(r.gaps);
    setFound(r.discoveries);
  }, []);
  useEffect(() => { load(); }, [load]);

  const open = gaps.filter((g) => !g.covered && !g.said_no);
  const saidNo = gaps.filter((g) => g.said_no);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold tracking-tight">Skill gaps</h1>
        <p className="text-sm text-slate-500">
          Skills your target jobs ask for that your resume doesn't show yet, across {jobs.length} job{jobs.length === 1 ? "" : "s"}
          {" "}(your saved and applied jobs, or your top matches if you haven't saved any). Gaps that appear in more jobs come first:
          one answer helps several applications.
        </p>
      </header>

      <section className="card">
        <div className="mb-3 flex flex-wrap gap-3 text-xs text-slate-500">
          <span><span className={`chip ${LEV.high}`}>high</span> in 3+ jobs</span>
          <span><span className={`chip ${LEV.medium}`}>medium</span> in 2 jobs</span>
          <span><span className={`chip ${LEV.low}`}>low</span> in 1 job</span>
        </div>
        {open.length === 0 ? (
          <p className="text-sm text-slate-500">No open gaps for these jobs.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {open.map((g) => (
              <div key={g.gap} className="flex flex-wrap items-center gap-3 py-2">
                <span className={`chip ${LEV[g.leverage]}`}>{g.leverage}</span>
                <span className="w-40 font-medium">{g.gap}</span>
                <span className="flex-1 text-sm text-slate-500">
                  {g.jobs.map((j, i) => (
                    <span key={j.id}>{i > 0 && ", "}<Link href={`/jobs/${j.id}`} className="hover:text-indigo-700">{j.title} @ {j.company}</Link></span>
                  ))}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>

      {open.length > 0 && <Discovery title="Answer once, help every application" onSaved={load} />}

      <section className="card">
        <h2 className="mb-2 font-semibold">Experience you've added ({found.length})</h2>
        {found.length === 0 ? (
          <p className="text-sm text-slate-500">Nothing yet. Bullets you approve above show up here and are used in scoring and tailoring.</p>
        ) : (
          <ul className="space-y-2">
            {found.map((d) => (
              <li key={d.id} className="flex items-start justify-between gap-3 rounded-lg bg-slate-50 p-3 text-sm">
                <div>
                  <span className="chip mr-2">{d.gap}</span>
                  {d.context && <span className="text-xs text-slate-500">{d.context}</span>}
                  <p className="mt-1">{d.bullet}</p>
                </div>
                <button className="text-xs text-rose-600" onClick={() => api.deleteDiscovery(d.id).then(load)}>Remove</button>
              </li>
            ))}
          </ul>
        )}
        {saidNo.length > 0 && (
          <p className="mt-4 text-xs text-slate-500">
            You said you haven't used:{" "}
            {saidNo.map((g, i) => (
              <span key={g.gap}>{i > 0 && ", "}{g.gap} <button className="text-indigo-600" onClick={() => api.unskipGap(g.gap).then(load)}>(ask again)</button></span>
            ))}
            . These are worth learning: they appear in jobs you want.
          </p>
        )}
      </section>
    </div>
  );
}
