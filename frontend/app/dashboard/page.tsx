"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import MainLayout from "@/components/layout/MainLayout";
import StatsBar from "@/components/dashboard/StatsBar";
import LiveEventFeed from "@/components/dashboard/LiveEventFeed";
import AlertCard from "@/components/alerts/AlertCard";
import { useWebSocket } from "@/lib/websocket";
import {
  getAlertStats,
  getDeviceStats,
  getOpenAlerts,
  getRecentEvents,
  triggerBurst,
  triggerRandomEvent,
  triggerScenario,
} from "@/lib/api";
import {
  AIAnalysis,
  Alert,
  AlertStats,
  DeviceStats,
  Event,
  WsMessage,
} from "@/lib/types";
import clsx from "clsx";

const SCENARIOS = [
  { id: "critical_alert", label: "Critical Alert", color: "text-white bg-red-600 border-red-600 hover:bg-red-700" },
  { id: "hvac_not_cooling", label: "HVAC Not Cooling", color: "text-orange-600 border-orange-200 hover:bg-orange-50" },
  { id: "water_leak", label: "Water Leak", color: "text-red-600 border-red-200 hover:bg-red-50" },
  { id: "energy_waste", label: "Energy Waste", color: "text-yellow-700 border-yellow-200 hover:bg-yellow-50" },
  { id: "auto_hvac_schedule", label: "Auto HVAC Schedule", color: "text-purple-700 border-purple-200 hover:bg-purple-50" },
];

const SEVERITY_COLOR: Record<string, string> = {
  critical: "border-red-400 bg-red-50",
  warning: "border-orange-300 bg-orange-50",
  info: "border-blue-300 bg-blue-50",
};

export default function DashboardPage() {
  const [events, setEvents] = useState<Event[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [deviceStats, setDeviceStats] = useState<DeviceStats>({ total: 0, online: 0, offline: 0 });
  const [alertStats, setAlertStats] = useState<AlertStats>({ open: 0, critical: 0, warning: 0 });
  const [scenarioLoading, setScenarioLoading] = useState<string | null>(null);
  const [aiInsight, setAiInsight] = useState<AIAnalysis | null>(null);
  const [emailPreview, setEmailPreview] = useState<{ to: string; subject: string; body: string } | null>(null);
  const aiDismissTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const MAX_EVENTS = 50;

  const loadData = useCallback(async () => {
    try {
      const [ev, al, ds, as_] = await Promise.all([
        getRecentEvents(MAX_EVENTS),
        getOpenAlerts(),
        getDeviceStats(),
        getAlertStats(),
      ]);
      setEvents(ev);
      setAlerts(al.slice(0, 10));
      setDeviceStats(ds);
      setAlertStats(as_);
    } catch (err) {
      console.error("Failed to load dashboard data", err);
    }
  }, []);

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 30000);
    return () => clearInterval(interval);
  }, [loadData]);

  const handleWsMessage = useCallback((msg: WsMessage) => {
    if (msg.type === "event") {
      const ev = msg.data as Event;
      setEvents((prev) => [ev, ...prev].slice(0, MAX_EVENTS));
    } else if (msg.type === "alert") {
      const al = msg.data as Alert;
      setAlerts((prev) => [al, ...prev].slice(0, 10));
      setAlertStats((prev) => ({
        ...prev,
        open: prev.open + 1,
        critical: al.severity === "critical" ? prev.critical + 1 : prev.critical,
        warning: al.severity === "warning" ? prev.warning + 1 : prev.warning,
      }));
    } else if (msg.type === "ai_analysis") {
      const ai = msg.data as AIAnalysis;
      setAiInsight(ai);
      if (aiDismissTimer.current) clearTimeout(aiDismissTimer.current);
      aiDismissTimer.current = setTimeout(() => setAiInsight(null), 60000);
    } else if (msg.type === "email_sent") {
      const em = msg.data as { to: string; subject: string; body: string };
      setEmailPreview(em);
    }
  }, []);

  useWebSocket(handleWsMessage);

  const healthScore = Math.max(
    0,
    100 - alertStats.critical * 20 - alertStats.warning * 5
  );

  const stats = [
    {
      label: "Building Health",
      value: `${healthScore}%`,
      sub: healthScore >= 80 ? "Operational" : healthScore >= 50 ? "Degraded" : "Critical",
      color: healthScore >= 80 ? "text-green-600" : healthScore >= 50 ? "text-orange-500" : "text-red-600",
    },
    {
      label: "Devices Online",
      value: deviceStats.online,
      sub: `${deviceStats.total} total · ${deviceStats.offline} offline`,
      color: "text-blue-600",
    },
    {
      label: "Open Alerts",
      value: alertStats.open,
      sub: `${alertStats.critical} critical · ${alertStats.warning} warning`,
      color: alertStats.critical > 0 ? "text-red-600" : alertStats.warning > 0 ? "text-orange-500" : "text-green-600",
    },
    {
      label: "Live Events",
      value: events.length,
      sub: "last 50 events",
      color: "text-slate-700",
    },
  ];

  const handleScenario = async (id: string) => {
    setScenarioLoading(id);
    try {
      await triggerScenario(id);
    } finally {
      setScenarioLoading(null);
    }
  };

  return (
    <MainLayout>
      <div className="p-8 space-y-6">
        {/* Header */}
        <div className="flex items-end justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Building Operations</h1>
            <p className="text-sm text-slate-500 mt-1">Real-time status across all integrated systems</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => triggerRandomEvent()}
              className="text-xs px-3 py-1.5 rounded-lg border border-slate-300 text-slate-600 hover:bg-slate-50"
            >
              + Random Event
            </button>
            <button
              onClick={() => triggerBurst(15)}
              className="text-xs px-3 py-1.5 rounded-lg bg-blue-600 text-white hover:bg-blue-700"
            >
              Burst ×15
            </button>
          </div>
        </div>

        {/* Stats */}
        <StatsBar stats={stats} />

        {/* AI Insight Banner */}
        {aiInsight && (
          <div
            className={clsx(
              "rounded-xl border-l-4 border p-5 flex gap-4 items-start transition-all",
              SEVERITY_COLOR[aiInsight.severity] || "border-blue-300 bg-blue-50"
            )}
          >
            <div className="flex-shrink-0 mt-0.5">
              <div className="w-8 h-8 rounded-full bg-purple-100 flex items-center justify-center">
                <span className="text-purple-700 text-sm font-bold">AI</span>
              </div>
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-xs font-bold uppercase text-purple-700">AI Analysis</span>
                <span className="text-xs text-slate-500">{aiInsight.device_name} · {aiInsight.location}</span>
              </div>
              <p className="text-sm font-semibold text-slate-800">{aiInsight.dashboard_message || aiInsight.summary}</p>
              {aiInsight.probable_cause && (
                <p className="text-xs text-slate-600 mt-1">
                  <span className="font-medium">Cause: </span>{aiInsight.probable_cause}
                </p>
              )}
              {aiInsight.prediction && (
                <p className="text-xs text-slate-600 mt-0.5">
                  <span className="font-medium">Prediction: </span>{aiInsight.prediction}
                </p>
              )}
              {aiInsight.recommended_action && (
                <p className="text-xs text-slate-600 mt-0.5">
                  <span className="font-medium">Action: </span>{aiInsight.recommended_action}
                </p>
              )}
              {aiInsight.suggest_schedule && aiInsight.schedule_suggestion && (
                <p className="text-xs text-purple-700 mt-1 font-medium">
                  Schedule suggestion: {aiInsight.schedule_suggestion}
                </p>
              )}
            </div>
            <button
              onClick={() => setAiInsight(null)}
              className="text-slate-400 hover:text-slate-600 text-lg leading-none flex-shrink-0"
            >
              ×
            </button>
          </div>
        )}

        {/* Demo Scenarios */}
        <div className="bg-white rounded-xl border border-slate-200 p-5">
          <div className="flex items-center justify-between mb-3">
            <span className="text-sm font-semibold text-slate-700">Demo Scenarios</span>
            <span className="text-xs text-slate-400">Simulate real incidents · AI analysis triggers automatically</span>
          </div>
          <div className="flex gap-3">
            {SCENARIOS.map((s) => (
              <button
                key={s.id}
                onClick={() => handleScenario(s.id)}
                disabled={scenarioLoading !== null}
                className={clsx(
                  "text-xs px-4 py-2 rounded-lg border font-medium transition-colors disabled:opacity-50",
                  s.color
                )}
              >
                {scenarioLoading === s.id ? "Triggering…" : s.label}
              </button>
            ))}
          </div>
        </div>

        {/* Main grid */}
        <div className="grid grid-cols-5 gap-6" style={{ minHeight: "520px" }}>
          {/* Event Feed — left 3 cols */}
          <div className="col-span-3">
            <LiveEventFeed events={events} />
          </div>

          {/* Alert panel — right 2 cols */}
          <div className="col-span-2 flex flex-col gap-4">
            <div className="bg-white rounded-xl border border-slate-200 px-5 py-4">
              <h2 className="font-semibold text-slate-900 text-sm mb-0.5">Active Alerts</h2>
              <p className="text-xs text-slate-400">{alertStats.open} open</p>
            </div>
            <div className="flex-1 overflow-y-auto space-y-3">
              {alerts.length === 0 ? (
                <div className="bg-white rounded-xl border border-slate-200 flex items-center justify-center h-32 text-slate-400 text-sm">
                  No active alerts
                </div>
              ) : (
                alerts.map((al) => (
                  <AlertCard key={al.id} alert={al} onUpdated={loadData} />
                ))
              )}
            </div>
          </div>
        </div>
      </div>
      {/* Email preview modal */}
      {emailPreview && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full mx-4 overflow-hidden">
            <div className="bg-slate-800 px-6 py-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="text-lg">📧</span>
                <span className="text-white font-semibold text-sm">Email Notification Sent</span>
              </div>
              <button
                onClick={() => setEmailPreview(null)}
                className="text-slate-400 hover:text-white text-xl leading-none"
              >
                ×
              </button>
            </div>
            <div className="px-6 py-5 space-y-3">
              <div className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                <span className="text-slate-500 font-medium">To:</span>
                <span className="text-slate-800">{emailPreview.to}</span>
                <span className="text-slate-500 font-medium">Subject:</span>
                <span className="text-slate-800 font-semibold">{emailPreview.subject}</span>
              </div>
              <hr className="border-slate-100" />
              <pre className="text-xs text-slate-600 whitespace-pre-wrap leading-relaxed font-sans max-h-64 overflow-y-auto">
                {emailPreview.body}
              </pre>
            </div>
            <div className="px-6 py-4 bg-slate-50 border-t border-slate-100 flex items-center justify-between">
              <span className="text-xs text-slate-400">
                Configure SMTP in Settings to send real emails
              </span>
              <button
                onClick={() => setEmailPreview(null)}
                className="text-sm px-4 py-2 rounded-lg bg-slate-800 text-white hover:bg-slate-700"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </MainLayout>
  );
}
