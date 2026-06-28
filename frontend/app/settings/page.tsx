"use client";

import { useEffect, useState } from "react";
import MainLayout from "@/components/layout/MainLayout";
import { getPlatformSettings } from "@/lib/api";
import clsx from "clsx";

interface PlatformSettings {
  coolautomation_mode: string;
  coolautomation_configured: boolean;
  yolink_configured: boolean;
  shelly_devices: Array<{ name: string; url: string; location: string }>;
  smtp_configured: boolean;
  openai_configured: boolean;
  building_manager_email: string;
  environment: string;
}

function StatusPill({ ok, label }: { ok: boolean; label: string }) {
  return (
    <span className={clsx(
      "inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full",
      ok ? "bg-green-100 text-green-700" : "bg-slate-100 text-slate-500"
    )}>
      <span className={clsx("w-1.5 h-1.5 rounded-full", ok ? "bg-green-500" : "bg-slate-400")} />
      {label}
    </span>
  );
}

export default function SettingsPage() {
  const [settings, setSettings] = useState<PlatformSettings | null>(null);

  useEffect(() => {
    getPlatformSettings().then((s) => setSettings(s as PlatformSettings));
  }, []);

  return (
    <MainLayout>
      <div className="p-8 space-y-6 max-w-3xl">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">System Settings</h1>
          <p className="text-sm text-slate-500 mt-1">Integration status and platform configuration</p>
        </div>

        {!settings ? (
          <div className="flex items-center justify-center h-48 text-slate-400">Loading…</div>
        ) : (
          <div className="space-y-4">
            {/* Integration status */}
            <div className="bg-white rounded-xl border border-slate-200 p-6">
              <h2 className="font-semibold text-slate-800 mb-4">Integration Status</h2>
              <div className="grid grid-cols-2 gap-3">
                <div className="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                  <span className="text-sm text-slate-700">Shelly Devices</span>
                  <StatusPill ok={settings.shelly_devices.length > 0} label={`${settings.shelly_devices.length} configured`} />
                </div>
                <div className="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                  <span className="text-sm text-slate-700">YoLink</span>
                  <StatusPill ok={settings.yolink_configured} label={settings.yolink_configured ? "Configured" : "Not configured"} />
                </div>
                <div className="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                  <span className="text-sm text-slate-700">CoolAutomation</span>
                  <StatusPill ok={settings.coolautomation_configured} label={`${settings.coolautomation_mode} mode`} />
                </div>
                <div className="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                  <span className="text-sm text-slate-700">Email (SMTP)</span>
                  <StatusPill ok={settings.smtp_configured} label={settings.smtp_configured ? "Configured" : "Not configured"} />
                </div>
                <div className="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                  <span className="text-sm text-slate-700">AI Analysis (OpenAI)</span>
                  <StatusPill ok={settings.openai_configured} label={settings.openai_configured ? "Configured" : "Not configured"} />
                </div>
              </div>
            </div>

            {/* Shelly devices */}
            {settings.shelly_devices.length > 0 && (
              <div className="bg-white rounded-xl border border-slate-200 p-6">
                <h2 className="font-semibold text-slate-800 mb-4">Shelly Devices</h2>
                <div className="space-y-2">
                  {settings.shelly_devices.map((d) => (
                    <div key={d.url} className="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                      <div>
                        <div className="text-sm font-medium text-slate-700">{d.name}</div>
                        <div className="text-xs text-slate-400">{d.url}</div>
                      </div>
                      <div className="text-xs text-slate-500">{d.location}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Environment info */}
            <div className="bg-white rounded-xl border border-slate-200 p-6">
              <h2 className="font-semibold text-slate-800 mb-4">Platform</h2>
              <dl className="grid grid-cols-2 gap-4">
                {[
                  ["Environment", settings.environment],
                  ["Manager Email", settings.building_manager_email],
                ].map(([k, v]) => (
                  <div key={k}>
                    <dt className="text-xs text-slate-500 uppercase tracking-wide">{k}</dt>
                    <dd className="text-sm font-medium text-slate-800 mt-0.5">{v}</dd>
                  </div>
                ))}
              </dl>
            </div>

            {/* Configuration hint */}
            <div className="bg-blue-50 border border-blue-200 rounded-xl p-5">
              <p className="text-sm text-blue-800 font-medium mb-1">Configure via .env file</p>
              <p className="text-xs text-blue-600">
                Copy <code className="font-mono bg-blue-100 px-1 py-0.5 rounded">backend/.env.example</code> to{" "}
                <code className="font-mono bg-blue-100 px-1 py-0.5 rounded">backend/.env</code> and fill in your credentials.
                The backend will pick up changes on restart.
              </p>
            </div>
          </div>
        )}
      </div>
    </MainLayout>
  );
}
