"use client";

import { useEffect, useState } from "react";
import MainLayout from "@/components/layout/MainLayout";
import { format } from "date-fns";
import { generateReport, getReports } from "@/lib/api";
import { Report } from "@/lib/types";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import clsx from "clsx";

const SEVERITY_COLORS: Record<string, string> = {
  critical: "#ef4444",
  warning: "#f97316",
  info: "#3b82f6",
};

function HealthRing({ score }: { score: number }) {
  const radius = 40;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;
  const color = score >= 80 ? "#10b981" : score >= 50 ? "#f97316" : "#ef4444";

  return (
    <div className="flex flex-col items-center">
      <svg width="100" height="100" viewBox="0 0 100 100">
        <circle cx="50" cy="50" r={radius} fill="none" stroke="#e2e8f0" strokeWidth="8" />
        <circle
          cx="50"
          cy="50"
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth="8"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          strokeLinecap="round"
          transform="rotate(-90 50 50)"
        />
        <text x="50" y="54" textAnchor="middle" fontSize="18" fontWeight="700" fill={color}>
          {score}%
        </text>
      </svg>
      <span className="text-xs text-slate-500 mt-1">Health Score</span>
    </div>
  );
}

function ReportCard({ report, selected, onClick }: { report: Report; selected: boolean; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className={clsx(
        "w-full text-left rounded-xl border p-4 transition-all",
        selected ? "border-blue-500 bg-blue-50" : "border-slate-200 bg-white hover:bg-slate-50"
      )}
    >
      <div className="flex items-center gap-2 mb-1">
        <span className="text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-blue-100 text-blue-700">
          {report.report_type}
        </span>
        <span className="text-xs text-slate-400">
          {format(new Date(report.created_at), "MMM d, HH:mm")}
        </span>
      </div>
      <p className="text-sm font-semibold text-slate-800 line-clamp-1">{report.title}</p>
      <p className="text-xs text-slate-500 mt-1 line-clamp-2">{report.summary}</p>
    </button>
  );
}

function ReportDetail({ report }: { report: Report }) {
  const content = report.content || {};
  const stats = content.stats || {};
  const alertBreakdown = content.alert_breakdown || {};
  const eventBreakdown = content.event_breakdown || {};
  const topAlerts = content.top_alerts || [];
  const healthScore = content.health_score ?? 100;

  const alertChartData = Object.entries(alertBreakdown).map(([sev, count]) => ({
    name: sev,
    count,
  }));

  const eventChartData = Object.entries(eventBreakdown).map(([sev, count]) => ({
    name: sev,
    count,
  }));

  return (
    <div className="space-y-6">
      {/* Title + period */}
      <div>
        <h2 className="text-xl font-bold text-slate-900">{report.title}</h2>
        {report.period_start && report.period_end && (
          <p className="text-xs text-slate-400 mt-1">
            {format(new Date(report.period_start), "MMM d, HH:mm")} —{" "}
            {format(new Date(report.period_end), "MMM d, HH:mm")}
          </p>
        )}
      </div>

      {/* Summary + health score */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 flex gap-6 items-start">
        <HealthRing score={healthScore} />
        <div className="flex-1">
          <h3 className="text-sm font-semibold text-slate-700 mb-2">AI Summary</h3>
          <p className="text-sm text-slate-600 leading-relaxed">{report.summary}</p>
        </div>
      </div>

      {/* KPI grid */}
      <div className="grid grid-cols-4 gap-4">
        {[
          { label: "Total Events", value: stats.total_events ?? 0, color: "text-slate-700" },
          { label: "Critical Alerts", value: stats.critical_alerts ?? 0, color: "text-red-600" },
          { label: "Warning Alerts", value: stats.warning_alerts ?? 0, color: "text-orange-500" },
          {
            label: "Devices Online",
            value: `${stats.devices_online ?? 0}/${stats.devices_total ?? 0}`,
            color: "text-blue-600",
          },
        ].map((k) => (
          <div key={k.label} className="bg-white rounded-xl border border-slate-200 p-4">
            <p className="text-xs text-slate-500 uppercase tracking-wide font-medium">{k.label}</p>
            <p className={clsx("text-2xl font-bold mt-1", k.color)}>{k.value}</p>
          </div>
        ))}
      </div>

      {/* Charts */}
      {(alertChartData.length > 0 || eventChartData.length > 0) && (
        <div className="grid grid-cols-2 gap-4">
          {alertChartData.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <h4 className="text-sm font-semibold text-slate-700 mb-4">Alerts by Severity</h4>
              <ResponsiveContainer width="100%" height={160}>
                <BarChart data={alertChartData} barSize={32}>
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count">
                    {alertChartData.map((entry, i) => (
                      <Cell key={i} fill={SEVERITY_COLORS[entry.name] || "#94a3b8"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
          {eventChartData.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <h4 className="text-sm font-semibold text-slate-700 mb-4">Events by Severity</h4>
              <ResponsiveContainer width="100%" height={160}>
                <BarChart data={eventChartData} barSize={32}>
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count">
                    {eventChartData.map((entry, i) => (
                      <Cell key={i} fill={SEVERITY_COLORS[entry.name] || "#94a3b8"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      )}

      {/* Top alerts table */}
      {topAlerts.length > 0 && (
        <div className="bg-white rounded-xl border border-slate-200 p-5">
          <h4 className="text-sm font-semibold text-slate-700 mb-4">Notable Alerts</h4>
          <div className="space-y-2">
            {topAlerts.map((a, i) => (
              <div key={i} className="flex items-start gap-3 text-xs">
                <span
                  className={clsx(
                    "mt-0.5 flex-shrink-0 px-1.5 py-0.5 rounded font-bold uppercase",
                    a.severity === "critical"
                      ? "bg-red-100 text-red-700"
                      : a.severity === "warning"
                      ? "bg-orange-100 text-orange-700"
                      : "bg-blue-100 text-blue-700"
                  )}
                >
                  {a.severity}
                </span>
                <span className="text-slate-700 flex-1">{a.summary}</span>
                <span className="text-slate-400 whitespace-nowrap">{a.device_name}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function ReportsPage() {
  const [reports, setReports] = useState<Report[]>([]);
  const [selected, setSelected] = useState<Report | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const data = await getReports();
      setReports(data);
      if (data.length > 0 && !selected) setSelected(data[0]);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const report = await generateReport();
      setReports((prev) => [report, ...prev]);
      setSelected(report);
    } catch (e) {
      console.error(e);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <MainLayout>
      <div className="p-8 space-y-6">
        <div className="flex items-end justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Reports</h1>
            <p className="text-sm text-slate-500 mt-1">
              AI-generated daily summaries and incident reports
            </p>
          </div>
          <button
            onClick={handleGenerate}
            disabled={generating}
            className="text-sm px-4 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {generating ? "Generating…" : "Generate Report Now"}
          </button>
        </div>

        {loading ? (
          <div className="flex items-center justify-center h-64 text-slate-400">
            Loading reports…
          </div>
        ) : reports.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 flex flex-col items-center justify-center h-64 gap-4">
            <p className="text-slate-400 text-sm">No reports yet</p>
            <button
              onClick={handleGenerate}
              disabled={generating}
              className="text-sm px-4 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {generating ? "Generating…" : "Generate First Report"}
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-4 gap-6 items-start">
            {/* Sidebar list */}
            <div className="col-span-1 space-y-2">
              {reports.map((r) => (
                <ReportCard
                  key={r.id}
                  report={r}
                  selected={selected?.id === r.id}
                  onClick={() => setSelected(r)}
                />
              ))}
            </div>
            {/* Detail */}
            <div className="col-span-3">
              {selected ? (
                <ReportDetail report={selected} />
              ) : (
                <div className="flex items-center justify-center h-48 text-slate-400 text-sm">
                  Select a report
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </MainLayout>
  );
}
