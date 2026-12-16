import type { Score } from "@/lib/api";

const tone = (s: number) =>
  s >= 8 ? "bg-emerald-600" : s >= 6.5 ? "bg-indigo-600" : s >= 5 ? "bg-amber-500" : "bg-slate-400";

export function ScoreBadge({ score, size = "md" }: { score: Score; size?: "md" | "lg" }) {
  const big = size === "lg";
  return (
    <div className="flex flex-col items-center">
      <div
        className={`${tone(score.score)} ${big ? "h-20 w-20 text-3xl" : "h-14 w-14 text-xl"} flex items-center justify-center rounded-full font-bold text-white`}
      >
        {score.score.toFixed(1)}
      </div>
      <span className="mt-1 text-xs font-medium text-slate-500">{score.label}</span>
    </div>
  );
}

const NAMES: Record<string, string> = {
  skills: "Skill match",
  experience: "Experience fit",
  domain: "Domain fit",
  ats: "ATS keywords",
  location_salary: "Location & CTC",
  company: "Company type",
  freshness: "Freshness",
};

export function Breakdown({ score }: { score: Score }) {
  return (
    <div className="space-y-2.5">
      {Object.entries(score.breakdown).map(([k, p]) => (
        <div key={k}>
          <div className="flex justify-between text-sm">
            <span className="font-medium">{NAMES[k] ?? k}</span>
            <span className="tabular-nums text-slate-500">
              {p.points.toFixed(1)} / {p.weight}
            </span>
          </div>
          <div className="mt-1 h-1.5 rounded-full bg-slate-100">
            <div className="h-1.5 rounded-full bg-indigo-500" style={{ width: `${Math.round(p.value * 100)}%` }} />
          </div>
          {p.reason && <p className="mt-0.5 text-xs text-slate-500">{p.reason}</p>}
        </div>
      ))}
    </div>
  );
}
