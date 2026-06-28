"use client";

import { Alert } from "@/lib/types";
import { acknowledgeAlert, resolveAlert } from "@/lib/api";
import clsx from "clsx";
import { formatDistanceToNow } from "date-fns";
import { useState } from "react";

const SYSTEM_ICON: Record<string, { icon: string; label: string; color: string }> = {
  shelly:          { icon: "⚡", label: "Shelly",    color: "bg-yellow-100 text-yellow-700" },
  yolink:          { icon: "📡", label: "YoLink",    color: "bg-blue-100 text-blue-700" },
  coolautomation:  { icon: "❄️",  label: "HVAC",      color: "bg-cyan-100 text-cyan-700" },
  coolremote:      { icon: "❄️",  label: "HVAC",      color: "bg-cyan-100 text-cyan-700" },
  mock:            { icon: "🔧", label: "Demo",      color: "bg-slate-100 text-slate-600" },
};

function getSystemMeta(system: string) {
  const key = system?.toLowerCase();
  return SYSTEM_ICON[key] ?? { icon: "🏢", label: system, color: "bg-slate-100 text-slate-600" };
}

const SEVERITY_STYLES: Record<string, string> = {
  critical: "border-l-red-500 bg-red-50",
  warning: "border-l-orange-400 bg-orange-50",
  info: "border-l-blue-400 bg-blue-50",
};

const SEVERITY_BADGE: Record<string, string> = {
  critical: "bg-red-100 text-red-700",
  warning: "bg-orange-100 text-orange-700",
  info: "bg-blue-100 text-blue-700",
};

interface Props {
  alert: Alert;
  onUpdated?: () => void;
  expanded?: boolean;
}

export default function AlertCard({ alert, onUpdated, expanded = false }: Props) {
  const [loading, setLoading] = useState(false);
  const [showAI, setShowAI] = useState(expanded);

  const handleAck = async () => {
    setLoading(true);
    try {
      await acknowledgeAlert(alert.id);
      onUpdated?.();
    } finally {
      setLoading(false);
    }
  };

  const handleResolve = async () => {
    setLoading(true);
    try {
      await resolveAlert(alert.id);
      onUpdated?.();
    } finally {
      setLoading(false);
    }
  };

  const aiLines = alert.ai_analysis
    ? alert.ai_analysis.split("\n").filter(Boolean)
    : [];

  return (
    <div
      className={clsx(
        "rounded-xl border border-l-4 p-4 transition-all",
        SEVERITY_STYLES[alert.severity] || "border-l-slate-300 bg-white"
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1 flex-wrap">
            <span
              className={clsx(
                "text-[10px] font-bold uppercase px-1.5 py-0.5 rounded",
                SEVERITY_BADGE[alert.severity]
              )}
            >
              {alert.severity}
            </span>
            {/* System icon badge */}
            {(() => {
              const sys = getSystemMeta(alert.source_system);
              return (
                <span className={clsx("text-[10px] font-semibold px-1.5 py-0.5 rounded flex items-center gap-1", sys.color)}>
                  <span>{sys.icon}</span>
                  <span>{sys.label}</span>
                </span>
              );
            })()}
            <span className="text-xs text-slate-400">{alert.location}</span>
            {alert.ai_analysis && (
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-purple-100 text-purple-700 font-semibold">
                AI
              </span>
            )}
          </div>
          <p className="text-sm font-semibold text-slate-800 leading-snug">{alert.summary}</p>
          {alert.recommended_action && (
            <p className="text-xs text-slate-600 mt-1.5">
              <span className="font-medium">Recommended: </span>
              {alert.recommended_action}
            </p>
          )}

          {/* AI Analysis expandable */}
          {aiLines.length > 0 && (
            <div className="mt-2">
              <button
                onClick={() => setShowAI((v) => !v)}
                className="text-[10px] text-purple-600 font-medium hover:underline"
              >
                {showAI ? "Hide AI analysis" : "Show AI analysis"}
              </button>
              {showAI && (
                <div className="mt-2 bg-white/70 rounded-lg p-3 border border-purple-100 space-y-1">
                  {aiLines.map((line, i) => (
                    <p key={i} className="text-xs text-slate-700 leading-snug">
                      {line}
                    </p>
                  ))}
                </div>
              )}
            </div>
          )}

          <p className="text-[10px] text-slate-400 mt-2">
            {formatDistanceToNow(new Date(alert.created_at), { addSuffix: true })}
            {" · "}
            {alert.device_name}
          </p>
        </div>
        {alert.status === "open" && (
          <div className="flex flex-col gap-1.5 flex-shrink-0">
            <button
              onClick={handleAck}
              disabled={loading}
              className="text-xs px-3 py-1.5 rounded-lg bg-slate-800 text-white hover:bg-slate-700 disabled:opacity-50"
            >
              Acknowledge
            </button>
            <button
              onClick={handleResolve}
              disabled={loading}
              className="text-xs px-3 py-1.5 rounded-lg border border-slate-300 text-slate-600 hover:bg-slate-100 disabled:opacity-50"
            >
              Resolve
            </button>
          </div>
        )}
        {alert.status !== "open" && (
          <span className="text-xs px-2 py-1 rounded bg-slate-100 text-slate-500 capitalize">
            {alert.status}
          </span>
        )}
      </div>
    </div>
  );
}
