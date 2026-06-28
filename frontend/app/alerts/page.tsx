"use client";

import { useCallback, useEffect, useState } from "react";
import MainLayout from "@/components/layout/MainLayout";
import AlertCard from "@/components/alerts/AlertCard";
import { getAlerts, getAlertStats } from "@/lib/api";
import { Alert, AlertStats } from "@/lib/types";
import clsx from "clsx";

// ── Location parsing ─────────────────────────────────────────────────────────

function parseLocation(raw: string): { floor: string; room: string } {
  if (!raw || raw.toLowerCase() === "unknown") return { floor: "Unknown", room: raw || "Unknown" };

  const m = raw.match(/\b(floor\s*\d+|ground\s*floor|basement|mezzanine)\b/i);
  if (m) {
    const floor = m[1].replace(/\s+/g, " ").trim();
    const room = raw.replace(m[0], "").replace(/\s+/g, " ").trim() || floor;
    return {
      floor: floor.charAt(0).toUpperCase() + floor.slice(1).toLowerCase(),
      room: room || raw,
    };
  }
  return { floor: "Other", room: raw };
}

function floorSortKey(floor: string): number {
  if (floor === "Basement") return -1;
  if (floor === "Ground floor") return 0;
  const n = floor.match(/(\d+)/);
  if (n) return parseInt(n[1], 10);
  if (floor === "Mezzanine") return 0.5;
  return 9999; // Other / Unknown at the end
}

type RoomMap = Map<string, Alert[]>;
type FloorMap = Map<string, RoomMap>;

function groupByLocation(alerts: Alert[]): FloorMap {
  const map: FloorMap = new Map();
  for (const a of alerts) {
    const { floor, room } = parseLocation(a.location);
    if (!map.has(floor)) map.set(floor, new Map());
    const rooms = map.get(floor)!;
    if (!rooms.has(room)) rooms.set(room, []);
    rooms.get(room)!.push(a);
  }
  return map;
}

// ── Severity helpers ──────────────────────────────────────────────────────────

const SEV_ORDER = ["critical", "warning", "info"] as const;

function topSeverity(alerts: Alert[]): "critical" | "warning" | "info" {
  for (const s of SEV_ORDER) {
    if (alerts.some((a) => a.severity === s)) return s;
  }
  return "info";
}

const SEV_CUBIC: Record<string, { border: string; header: string; dot: string; badge: string }> = {
  critical: {
    border: "border-red-300",
    header: "bg-red-50",
    dot: "bg-red-500",
    badge: "bg-red-100 text-red-700",
  },
  warning: {
    border: "border-orange-300",
    header: "bg-orange-50",
    dot: "bg-orange-400",
    badge: "bg-orange-100 text-orange-700",
  },
  info: {
    border: "border-blue-200",
    header: "bg-blue-50",
    dot: "bg-blue-400",
    badge: "bg-blue-100 text-blue-700",
  },
};

const SYSTEM_ICON: Record<string, string> = {
  shelly: "⚡",
  yolink: "📡",
  coolautomation: "❄️",
  coolremote: "❄️",
  mock: "🔧",
};

// ── Location Cubic ────────────────────────────────────────────────────────────

function LocationCubic({
  room,
  alerts,
  onUpdated,
}: {
  room: string;
  alerts: Alert[];
  onUpdated: () => void;
}) {
  const [open, setOpen] = useState(false);
  const top = topSeverity(alerts);
  const sev = SEV_CUBIC[top];

  const counts = SEV_ORDER.reduce(
    (acc, s) => ({ ...acc, [s]: alerts.filter((a) => a.severity === s).length }),
    {} as Record<string, number>
  );

  const systems = [...new Set(alerts.map((a) => a.source_system.toLowerCase()))];

  return (
    <div className={clsx("rounded-xl border-2 overflow-hidden flex flex-col", sev.border)}>
      {/* Cubic header */}
      <button
        onClick={() => setOpen((v) => !v)}
        className={clsx(
          "w-full text-left px-4 py-3 flex flex-col gap-2 hover:brightness-95 transition-all",
          sev.header
        )}
      >
        {/* Severity counts */}
        <div className="flex items-center gap-2 flex-wrap">
          {counts.critical > 0 && (
            <span className="inline-flex items-center gap-1 text-xs font-bold px-2 py-0.5 rounded-full bg-red-100 text-red-700">
              <span className="w-1.5 h-1.5 rounded-full bg-red-500 inline-block" />
              {counts.critical} critical
            </span>
          )}
          {counts.warning > 0 && (
            <span className="inline-flex items-center gap-1 text-xs font-bold px-2 py-0.5 rounded-full bg-orange-100 text-orange-700">
              <span className="w-1.5 h-1.5 rounded-full bg-orange-400 inline-block" />
              {counts.warning} warning
            </span>
          )}
          {counts.info > 0 && (
            <span className="inline-flex items-center gap-1 text-xs font-bold px-2 py-0.5 rounded-full bg-blue-100 text-blue-700">
              <span className="w-1.5 h-1.5 rounded-full bg-blue-400 inline-block" />
              {counts.info} info
            </span>
          )}
        </div>

        {/* Room name */}
        <div>
          <p className="text-sm font-bold text-slate-800 leading-tight">📍 {room}</p>
        </div>

        {/* System icons + expand hint */}
        <div className="flex items-center justify-between">
          <div className="flex gap-1">
            {systems.map((s) => (
              <span key={s} className="text-sm" title={s}>
                {SYSTEM_ICON[s] ?? "🏢"}
              </span>
            ))}
          </div>
          <span className="text-[10px] text-slate-400 font-medium">
            {alerts.length} alert{alerts.length !== 1 ? "s" : ""} {open ? "▲" : "▼"}
          </span>
        </div>
      </button>

      {/* Expanded alert list */}
      {open && (
        <div className="bg-white divide-y divide-slate-100">
          {alerts.map((a) => (
            <div key={a.id} className="p-3">
              <AlertCard alert={a} onUpdated={onUpdated} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Floor Section ─────────────────────────────────────────────────────────────

function FloorSection({
  floor,
  rooms,
  onUpdated,
}: {
  floor: string;
  rooms: RoomMap;
  onUpdated: () => void;
}) {
  const [collapsed, setCollapsed] = useState(false);
  const totalAlerts = [...rooms.values()].reduce((n, a) => n + a.length, 0);
  const allAlerts = [...rooms.values()].flat();
  const top = topSeverity(allAlerts);
  const dotColor = { critical: "bg-red-500", warning: "bg-orange-400", info: "bg-blue-400" }[top];

  return (
    <div>
      {/* Floor header */}
      <button
        onClick={() => setCollapsed((v) => !v)}
        className="w-full flex items-center gap-3 py-2 group"
      >
        <span className={clsx("w-2.5 h-2.5 rounded-full flex-shrink-0", dotColor)} />
        <span className="text-sm font-bold text-slate-700 uppercase tracking-wide capitalize">
          {floor}
        </span>
        <span className="text-xs text-slate-400 font-medium">
          {rooms.size} location{rooms.size !== 1 ? "s" : ""} · {totalAlerts} alert{totalAlerts !== 1 ? "s" : ""}
        </span>
        <div className="flex-1 h-px bg-slate-200 mx-2" />
        <span className="text-xs text-slate-400 group-hover:text-slate-600">
          {collapsed ? "▶" : "▼"}
        </span>
      </button>

      {/* Room cubics grid */}
      {!collapsed && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3 mt-2 mb-6">
          {[...rooms.entries()].map(([room, alerts]) => (
            <LocationCubic key={room} room={room} alerts={alerts} onUpdated={onUpdated} />
          ))}
        </div>
      )}
    </div>
  );
}

// ── Page ──────────────────────────────────────────────────────────────────────

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [stats, setStats] = useState<AlertStats>({ open: 0, critical: 0, warning: 0 });
  const [statusFilter, setStatusFilter] = useState("open");
  const [severityFilter, setSeverityFilter] = useState("");
  const [view, setView] = useState<"location" | "list">("location");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [al, st] = await Promise.all([
        getAlerts({ status: statusFilter || undefined, severity: severityFilter || undefined }),
        getAlertStats(),
      ]);
      setAlerts(al);
      setStats(st);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, severityFilter]);

  useEffect(() => { load(); }, [load]);

  const grouped = groupByLocation(alerts);
  const sortedFloors = [...grouped.entries()].sort(
    (a, b) => floorSortKey(a[0]) - floorSortKey(b[0])
  );

  return (
    <MainLayout>
      <div className="p-8 space-y-6">
        {/* Header */}
        <div className="flex items-start justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Alert Center</h1>
            <p className="text-sm text-slate-500 mt-1">
              {stats.open} open · {stats.critical} critical · {stats.warning} warning
            </p>
          </div>
          {/* View toggle */}
          <div className="flex rounded-lg border border-slate-200 overflow-hidden text-xs font-medium">
            <button
              onClick={() => setView("location")}
              className={clsx(
                "px-3 py-2 transition-colors",
                view === "location"
                  ? "bg-slate-800 text-white"
                  : "bg-white text-slate-600 hover:bg-slate-50"
              )}
            >
              🏢 By Location
            </button>
            <button
              onClick={() => setView("list")}
              className={clsx(
                "px-3 py-2 border-l border-slate-200 transition-colors",
                view === "list"
                  ? "bg-slate-800 text-white"
                  : "bg-white text-slate-600 hover:bg-slate-50"
              )}
            >
              ☰ List
            </button>
          </div>
        </div>

        {/* Summary cards */}
        <div className="grid grid-cols-3 gap-4">
          {[
            { label: "Critical", value: stats.critical, color: "text-red-600", bg: "bg-red-50 border-red-200" },
            { label: "Warning", value: stats.warning, color: "text-orange-500", bg: "bg-orange-50 border-orange-200" },
            { label: "Total Open", value: stats.open, color: "text-slate-700", bg: "bg-white border-slate-200" },
          ].map((s) => (
            <div key={s.label} className={clsx("rounded-xl border p-5", s.bg)}>
              <div className="text-xs font-medium text-slate-500 uppercase tracking-wide">{s.label}</div>
              <div className={clsx("text-3xl font-bold mt-1", s.color)}>{s.value}</div>
            </div>
          ))}
        </div>

        {/* Filters */}
        <div className="flex gap-3 flex-wrap">
          <div className="flex gap-1">
            {["open", "acknowledged", "resolved", ""].map((s) => (
              <button
                key={s || "all"}
                onClick={() => setStatusFilter(s)}
                className={clsx(
                  "px-3 py-1.5 rounded-lg text-xs font-medium border capitalize",
                  statusFilter === s
                    ? "bg-slate-800 text-white border-slate-800"
                    : "border-slate-300 text-slate-600 hover:bg-slate-50"
                )}
              >
                {s || "All"}
              </button>
            ))}
          </div>
          <div className="flex gap-1 ml-4">
            {["", "critical", "warning", "info"].map((sv) => (
              <button
                key={sv || "any"}
                onClick={() => setSeverityFilter(sv)}
                className={clsx(
                  "px-3 py-1.5 rounded-lg text-xs font-medium border capitalize",
                  severityFilter === sv
                    ? "bg-slate-800 text-white border-slate-800"
                    : "border-slate-300 text-slate-600 hover:bg-slate-50"
                )}
              >
                {sv || "Any Severity"}
              </button>
            ))}
          </div>
        </div>

        {/* Content */}
        {loading ? (
          <div className="flex items-center justify-center h-64 text-slate-400">Loading alerts…</div>
        ) : alerts.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 flex items-center justify-center h-48 text-slate-400 text-sm">
            No alerts match the current filter
          </div>
        ) : view === "location" ? (
          <div className="space-y-1">
            {sortedFloors.map(([floor, rooms]) => (
              <FloorSection key={floor} floor={floor} rooms={rooms} onUpdated={load} />
            ))}
          </div>
        ) : (
          <div className="space-y-3">
            {alerts.map((al) => (
              <AlertCard key={al.id} alert={al} onUpdated={load} />
            ))}
          </div>
        )}
      </div>
    </MainLayout>
  );
}
