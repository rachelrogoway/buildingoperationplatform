"use client";

import { useEffect, useState } from "react";
import MainLayout from "@/components/layout/MainLayout";
import { getEvents } from "@/lib/api";
import { Event } from "@/lib/types";
import clsx from "clsx";
import { format } from "date-fns";

const SEVERITY_DOT: Record<string, string> = {
  critical: "bg-red-500",
  warning: "bg-orange-400",
  info: "bg-blue-400",
};

const SYSTEM_BADGE: Record<string, string> = {
  shelly: "bg-amber-100 text-amber-800",
  yolink: "bg-cyan-100 text-cyan-800",
  coolautomation: "bg-violet-100 text-violet-800",
  mock: "bg-slate-100 text-slate-600",
};

export default function EventsPage() {
  const [events, setEvents] = useState<Event[]>([]);
  const [loading, setLoading] = useState(true);
  const [severityFilter, setSeverityFilter] = useState("");
  const [systemFilter, setSystemFilter] = useState("");

  useEffect(() => {
    setLoading(true);
    getEvents({
      limit: 100,
      severity: severityFilter || undefined,
      source_system: systemFilter || undefined,
    })
      .then(setEvents)
      .finally(() => setLoading(false));
  }, [severityFilter, systemFilter]);

  return (
    <MainLayout>
      <div className="p-8 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Event Log</h1>
          <p className="text-sm text-slate-500 mt-1">All normalized events from integrated systems</p>
        </div>

        {/* Filters */}
        <div className="flex gap-6">
          <div className="flex gap-1">
            {["", "critical", "warning", "info"].map((s) => (
              <button
                key={s || "all"}
                onClick={() => setSeverityFilter(s)}
                className={clsx(
                  "px-3 py-1.5 rounded-lg text-xs font-medium border capitalize",
                  severityFilter === s
                    ? "bg-slate-800 text-white border-slate-800"
                    : "border-slate-300 text-slate-600 hover:bg-slate-50"
                )}
              >
                {s || "All Severity"}
              </button>
            ))}
          </div>
          <div className="flex gap-1">
            {["", "shelly", "yolink", "coolautomation"].map((s) => (
              <button
                key={s || "all"}
                onClick={() => setSystemFilter(s)}
                className={clsx(
                  "px-3 py-1.5 rounded-lg text-xs font-medium border capitalize",
                  systemFilter === s
                    ? "bg-slate-800 text-white border-slate-800"
                    : "border-slate-300 text-slate-600 hover:bg-slate-50"
                )}
              >
                {s || "All Systems"}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center h-64 text-slate-400">Loading events…</div>
        ) : (
          <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr>
                  {["Time", "System", "Device", "Location", "Type", "Value", "Message"].map((h) => (
                    <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wide">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {events.map((ev) => (
                  <tr key={ev.id} className="hover:bg-slate-50 transition-colors">
                    <td className="px-4 py-2.5 whitespace-nowrap font-mono">
                      <div className="text-xs text-slate-700">{format(new Date(ev.timestamp), "MMM dd, yyyy")}</div>
                      <div className="text-[10px] text-slate-400">{format(new Date(ev.timestamp), "HH:mm:ss")}</div>
                    </td>
                    <td className="px-4 py-2.5">
                      <span className={clsx("text-[10px] font-bold uppercase px-1.5 py-0.5 rounded", SYSTEM_BADGE[ev.source_system] || "bg-slate-100 text-slate-600")}>
                        {ev.source_system}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 font-medium text-slate-700">{ev.device_name}</td>
                    <td className="px-4 py-2.5 text-slate-500">{ev.location}</td>
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-1.5">
                        <span className={clsx("w-1.5 h-1.5 rounded-full flex-shrink-0", SEVERITY_DOT[ev.severity] || "bg-slate-300")} />
                        <span className="text-xs text-slate-600">{ev.event_type.replace(/_/g, " ")}</span>
                      </div>
                    </td>
                    <td className="px-4 py-2.5 text-slate-700 whitespace-nowrap">
                      {ev.value != null ? `${ev.value} ${ev.unit || ""}` : "—"}
                    </td>
                    <td className="px-4 py-2.5 text-xs text-slate-500 max-w-xs truncate">{ev.message}</td>
                  </tr>
                ))}
                {events.length === 0 && (
                  <tr>
                    <td colSpan={7} className="text-center py-12 text-slate-400 text-sm">
                      No events found
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </MainLayout>
  );
}
