"use client";

import { useEffect, useState } from "react";
import clsx from "clsx";

export interface ErrorToastData {
  id: number;
  message: string;
  detail?: string;
  traceback?: string;
  location?: string;
}

let _push: ((e: ErrorToastData) => void) | null = null;
let _seq = 0;

export function pushError(message: string, detail?: string, traceback?: string, location?: string) {
  _push?.({ id: ++_seq, message, detail, traceback, location });
}

export default function ErrorToast() {
  const [errors, setErrors] = useState<ErrorToastData[]>([]);
  const [copied, setCopied] = useState<number | null>(null);
  const [expanded, setExpanded] = useState<Set<number>>(new Set());

  useEffect(() => {
    _push = (e) => setErrors((prev) => [...prev.slice(-4), e]);
    return () => { _push = null; };
  }, []);

  const dismiss = (id: number) => {
    setErrors((prev) => prev.filter((e) => e.id !== id));
    setExpanded((prev) => { const s = new Set(prev); s.delete(id); return s; });
  };

  const toggleExpand = (id: number) =>
    setExpanded((prev) => {
      const s = new Set(prev);
      s.has(id) ? s.delete(id) : s.add(id);
      return s;
    });

  const copy = (e: ErrorToastData) => {
    const parts = [e.message];
    if (e.detail) parts.push(`Detail: ${e.detail}`);
    if (e.location) parts.push(`Location: ${e.location}`);
    if (e.traceback) parts.push(`\nTraceback:\n${e.traceback}`);
    navigator.clipboard.writeText(parts.join("\n")).then(() => {
      setCopied(e.id);
      setTimeout(() => setCopied(null), 2000);
    });
  };

  if (errors.length === 0) return null;

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-md w-full">
      {errors.map((e) => {
        const isExpanded = expanded.has(e.id);
        const hasDetails = !!(e.traceback || e.location);
        return (
          <div
            key={e.id}
            className="bg-white border border-red-200 rounded-xl shadow-lg overflow-hidden"
          >
            <div className="flex items-start gap-3 px-4 py-3">
              <span className="text-red-500 text-lg leading-none mt-0.5 flex-shrink-0">⚠</span>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold text-slate-800 leading-snug">{e.message}</p>
                {e.detail && (
                  <p className="text-xs text-slate-600 mt-1 break-words leading-relaxed">{e.detail}</p>
                )}
                {e.location && (
                  <p className="text-xs text-slate-400 mt-1 font-mono">📍 {e.location}</p>
                )}
              </div>
              <button
                onClick={() => dismiss(e.id)}
                className="text-slate-400 hover:text-slate-600 text-lg leading-none flex-shrink-0"
              >
                ×
              </button>
            </div>

            {hasDetails && isExpanded && (
              <div className="px-4 pb-3">
                {e.traceback && (
                  <pre className="text-xs bg-slate-900 text-slate-100 rounded-lg p-3 overflow-x-auto whitespace-pre-wrap break-all leading-relaxed max-h-48 overflow-y-auto">
                    {e.traceback.trim()}
                  </pre>
                )}
              </div>
            )}

            <div className="flex border-t border-red-100">
              <button
                onClick={() => copy(e)}
                className={clsx(
                  "flex-1 text-xs py-2 font-medium transition-colors",
                  copied === e.id
                    ? "text-green-600 bg-green-50"
                    : "text-red-600 hover:bg-red-50"
                )}
              >
                {copied === e.id ? "✓ Copied!" : "Copy all"}
              </button>
              {hasDetails && (
                <button
                  onClick={() => toggleExpand(e.id)}
                  className="flex-1 text-xs py-2 text-slate-500 hover:bg-slate-50 border-l border-red-100"
                >
                  {isExpanded ? "Hide traceback ▲" : "Show traceback ▼"}
                </button>
              )}
              <button
                onClick={() => dismiss(e.id)}
                className={clsx(
                  "flex-1 text-xs py-2 text-slate-500 hover:bg-slate-50 border-l border-red-100",
                )}
              >
                Dismiss
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
