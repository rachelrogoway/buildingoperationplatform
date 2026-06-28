"use client";

import { Event } from "@/lib/types";
import clsx from "clsx";
import { formatDistanceToNow } from "date-fns";

const SEVERITY_DOT: Record<string, string> = {
  critical: "bg-red-500",
  warning: "bg-orange-400",
  info: "bg-blue-400",
};

const SYSTEM_META: Record<string, { icon: string; label: string; color: string }> = {
  shelly:         { icon: "⚡", label: "Shelly",  color: "bg-yellow-100 text-yellow-800" },
  yolink:         { icon: "📡", label: "YoLink",  color: "bg-cyan-100 text-cyan-800" },
  coolautomation: { icon: "❄️",  label: "HVAC",    color: "bg-violet-100 text-violet-800" },
  coolremote:     { icon: "❄️",  label: "HVAC",    color: "bg-violet-100 text-violet-800" },
  mock:           { icon: "🔧", label: "Demo",    color: "bg-slate-100 text-slate-600" },
};

function getSysMeta(system: string) {
  return SYSTEM_META[system?.toLowerCase()] ?? { icon: "🏢", label: system, color: "bg-slate-100 text-slate-600" };
}

interface Props {
  events: Event[];
}

export default function LiveEventFeed({ events }: Props) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 flex flex-col h-full">
      <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
        <div>
          <h2 className="font-semibold text-slate-900 text-sm">Live Event Stream</h2>
          <p className="text-xs text-slate-400 mt-0.5">Real-time from all systems</p>
        </div>
        <span className="flex items-center gap-1.5 text-xs text-green-600 font-medium">
          <span className="w-1.5 h-1.5 rounded-full bg-green-500 animate-pulse" />
          Live
        </span>
      </div>
      <div className="flex-1 overflow-y-auto">
        {events.length === 0 ? (
          <div className="flex items-center justify-center h-32 text-slate-400 text-sm">
            Waiting for events…
          </div>
        ) : (
          <ul className="divide-y divide-slate-50">
            {events.map((ev) => (
              <li key={ev.id} className="px-4 py-3 hover:bg-slate-50 transition-colors">
                <div className="flex items-start gap-3">
                  <span
                    className={clsx(
                      "mt-1.5 flex-shrink-0 w-2 h-2 rounded-full",
                      SEVERITY_DOT[ev.severity] || "bg-slate-300"
                    )}
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2 mb-0.5">
                      {(() => {
                        const s = getSysMeta(ev.source_system);
                        return (
                          <span className={clsx("text-[10px] font-semibold px-1.5 py-0.5 rounded flex items-center gap-1", s.color)}>
                            <span>{s.icon}</span>
                            <span>{s.label}</span>
                          </span>
                        );
                      })()}
                      <span className="text-[10px] text-slate-400">{ev.location}</span>
                    </div>
                    <p className="text-xs text-slate-700 leading-snug truncate">{ev.message}</p>
                    <p className="text-[10px] text-slate-400 mt-0.5">
                      {formatDistanceToNow(new Date(ev.timestamp), { addSuffix: true })}
                    </p>
                  </div>
                  {ev.value != null && (
                    <div className="text-right flex-shrink-0">
                      <span className="text-sm font-semibold text-slate-800">
                        {ev.value}
                      </span>
                      <span className="text-[10px] text-slate-400 ml-0.5">{ev.unit}</span>
                    </div>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
