"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

const LINKS = [
  ["/", "Job matches"],
  ["/tracker", "Tracker"],
  ["/gaps", "Skill gaps"],
  ["/profile", "Profile & resume"],
  ["/answers", "Answer bank"],
  ["/builder", "Resume builder"],
];

export function Nav() {
  const path = usePathname();
  const [ai, setAi] = useState<boolean | null>(null);
  const [providers, setProviders] = useState<string[]>([]);
  useEffect(() => {
    api.health().then((h) => { setAi(h.ai); setProviders(h.providers); }).catch(() => setAi(null));
  }, []);
  return (
    <aside className="flex w-full flex-col gap-1 border-b border-slate-200 bg-white p-4 md:min-h-screen md:w-60 md:border-r md:border-b-0">
      <Link href="/" className="mb-4 flex items-center gap-2 px-2">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white">h2</span>
        <span className="text-lg font-bold tracking-tight">hires2jobs</span>
      </Link>
      <nav className="flex flex-row flex-wrap gap-1 md:flex-col">
        {LINKS.map(([href, label]) => {
          const active = href === "/" ? path === "/" || path.startsWith("/jobs") : path.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={`rounded-lg px-3 py-2 text-sm font-medium ${active ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-100"}`}
            >
              {label}
            </Link>
          );
        })}
      </nav>
      <div className="mt-auto hidden rounded-lg bg-slate-50 p-3 text-xs text-slate-500 md:block">
        AI features:{" "}
        <span className={ai ? "font-semibold text-emerald-600" : "font-semibold text-amber-600"}>
          {ai == null ? "API offline" : ai ? "on" : "off"}
        </span>
        {ai && <p className="mt-1 capitalize">Using: {providers.join(" + ")}</p>}
        {ai === false && <p className="mt-1">Add GEMINI_API_KEY and/or GROQ_API_KEY to backend/.env to turn on tailoring, reviews and AI parsing.</p>}
      </div>
    </aside>
  );
}
