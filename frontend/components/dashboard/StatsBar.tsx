"use client";

import clsx from "clsx";

interface Stat {
  label: string;
  value: string | number;
  sub?: string;
  color?: string;
}

interface Props {
  stats: Stat[];
}

export default function StatsBar({ stats }: Props) {
  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
      {stats.map((s) => (
        <div key={s.label} className="bg-white rounded-xl border border-slate-200 p-5">
          <div className="text-xs font-medium text-slate-500 uppercase tracking-wide mb-1">
            {s.label}
          </div>
          <div className={clsx("text-3xl font-bold", s.color || "text-slate-900")}>
            {s.value}
          </div>
          {s.sub && <div className="text-xs text-slate-400 mt-1">{s.sub}</div>}
        </div>
      ))}
    </div>
  );
}
