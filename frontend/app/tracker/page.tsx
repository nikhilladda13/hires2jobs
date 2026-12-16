"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, SIZE_LABEL, type JobSummary, type Stats } from "@/lib/api";

const COLS = [
  ["saved", "Saved"],
  ["applied", "Applied"],
  ["interview", "Interview"],
  ["offer", "Offer"],
  ["rejected", "Rejected"],
];

export default function Tracker() {
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);

  const load = async () => {
    const [j, s] = await Promise.all([api.jobs({ include_out_of_domain: "true" }), api.stats()]);
    setJobs(j.jobs.filter((x) => x.application));
    setStats(s);
  };
  useEffect(() => { load(); }, []);

  async function move(id: string, status: string) {
    await api.setStatus(id, status);
    load();
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold tracking-tight">Application tracker</h1>
        <p className="text-sm text-slate-500">Save jobs from your matches, then move them along as you hear back.</p>
      </header>

      {stats && Object.keys(stats.by_size).length > 0 && (
        <div className="card flex flex-wrap gap-6 p-4 text-sm">
          <span className="font-semibold">Reply rate by company type:</span>
          {Object.entries(stats.by_size).map(([size, d]) => (
            <span key={size}>
              {SIZE_LABEL[size]}: <b>{d.applied ? Math.round((100 * d.responses) / d.applied) : 0}%</b>{" "}
              <span className="text-slate-500">({d.responses}/{d.applied})</span>
            </span>
          ))}
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-5">
        {COLS.map(([key, label]) => {
          const list = jobs.filter((j) => j.application?.status === key);
          return (
            <div key={key} className="rounded-xl bg-slate-100 p-3">
              <p className="mb-2 text-sm font-semibold">{label} <span className="text-slate-500">{list.length}</span></p>
              <div className="space-y-2">
                {list.map((j) => (
                  <div key={j.id} className="rounded-lg border border-slate-200 bg-white p-3 text-sm shadow-sm">
                    <Link href={`/jobs/${j.id}`} className="font-medium hover:text-indigo-700">{j.title}</Link>
                    <p className="text-xs text-slate-500">{j.company} · {j.score.score.toFixed(1)}/10</p>
                    <select className="input mt-2 py-1 text-xs" value={key} onChange={(e) => move(j.id, e.target.value)}>
                      {COLS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                    </select>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
