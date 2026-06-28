"use client";

import { useEffect, useState } from "react";
import MainLayout from "@/components/layout/MainLayout";
import {
  approveSchedule,
  createSchedule,
  disableSchedule,
  enableSchedule,
  getSchedules,
} from "@/lib/api";
import { Schedule } from "@/lib/types";
import clsx from "clsx";

const SYSTEM_BADGE: Record<string, string> = {
  shelly: "bg-amber-100 text-amber-800",
  yolink: "bg-cyan-100 text-cyan-800",
  coolautomation: "bg-violet-100 text-violet-800",
};

const ACTION_LABEL: Record<string, string> = {
  hvac_on: "HVAC ON",
  hvac_off: "HVAC OFF",
  hvac_set_temperature: "Set Temperature",
  hvac_set_mode: "Set HVAC Mode",
  relay_on: "Relay ON",
  relay_off: "Relay OFF",
  relay_timer: "Relay Timer",
};

const CRON_PRESETS = [
  { label: "Weekdays 07:00 ON", cron: "0 7 * * 1-5", action: "hvac_on", system: "coolautomation" },
  { label: "Weekdays 19:00 OFF", cron: "0 19 * * 1-5", action: "hvac_off", system: "coolautomation" },
  { label: "Every night 22:00 OFF", cron: "0 22 * * *", action: "hvac_off", system: "coolautomation" },
  { label: "Weekends OFF all day", cron: "0 0 * * 6,0", action: "hvac_off", system: "coolautomation" },
];

function ScheduleCard({ schedule, onUpdate }: { schedule: Schedule; onUpdate: () => void }) {
  const [loading, setLoading] = useState(false);

  const handleApprove = async () => {
    setLoading(true);
    try { await approveSchedule(schedule.id); onUpdate(); } finally { setLoading(false); }
  };
  const handleToggle = async () => {
    setLoading(true);
    try {
      if (schedule.enabled) await disableSchedule(schedule.id);
      else await enableSchedule(schedule.id);
      onUpdate();
    } finally { setLoading(false); }
  };

  return (
    <div className={clsx(
      "bg-white rounded-xl border p-5 transition-all",
      schedule.approved ? "border-slate-200" : "border-orange-200 bg-orange-50"
    )}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span className="font-semibold text-slate-800 text-sm">{schedule.name}</span>
            {schedule.ai_suggested && (
              <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-purple-100 text-purple-700">AI</span>
            )}
            <span className={clsx("text-[10px] font-bold uppercase px-1.5 py-0.5 rounded", SYSTEM_BADGE[schedule.target_system] || "bg-slate-100 text-slate-600")}>
              {schedule.target_system}
            </span>
          </div>
          {schedule.description && (
            <p className="text-xs text-slate-500 mb-2">{schedule.description}</p>
          )}
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
            <span><span className="font-medium">Action: </span>{ACTION_LABEL[schedule.action_type] || schedule.action_type}</span>
            {schedule.target_device_name && <span><span className="font-medium">Device: </span>{schedule.target_device_name}</span>}
            {schedule.cron_expression && <span><span className="font-medium">Schedule: </span><code className="bg-slate-100 px-1 rounded">{schedule.cron_expression}</code></span>}
            {schedule.parameters && Object.keys(schedule.parameters).length > 0 && (
              <span><span className="font-medium">Params: </span>{JSON.stringify(schedule.parameters)}</span>
            )}
          </div>
          <div className="flex gap-3 mt-2 text-xs text-slate-400">
            {schedule.last_run_at && <span>Last run: {new Date(schedule.last_run_at).toLocaleString()}</span>}
            {!schedule.approved && <span className="text-orange-600 font-medium">Awaiting approval</span>}
          </div>
        </div>

        <div className="flex flex-col gap-2 items-end flex-shrink-0">
          {/* Status dot */}
          <div className={clsx("flex items-center gap-1.5 text-xs font-medium",
            !schedule.approved ? "text-orange-500" :
            schedule.enabled ? "text-green-600" : "text-slate-400"
          )}>
            <span className={clsx("w-2 h-2 rounded-full",
              !schedule.approved ? "bg-orange-400" :
              schedule.enabled ? "bg-green-500" : "bg-slate-300"
            )} />
            {!schedule.approved ? "Pending" : schedule.enabled ? "Active" : "Disabled"}
          </div>

          {/* Actions */}
          {!schedule.approved ? (
            <button
              onClick={handleApprove}
              disabled={loading}
              className="text-xs px-3 py-1.5 rounded-lg bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? "…" : "Approve & Activate"}
            </button>
          ) : (
            <button
              onClick={handleToggle}
              disabled={loading}
              className={clsx(
                "text-xs px-3 py-1.5 rounded-lg border disabled:opacity-50",
                schedule.enabled
                  ? "border-slate-300 text-slate-600 hover:bg-slate-50"
                  : "border-green-300 text-green-700 hover:bg-green-50"
              )}
            >
              {loading ? "…" : schedule.enabled ? "Disable" : "Enable"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function CreateScheduleModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({
    name: "",
    description: "",
    target_system: "coolautomation",
    target_device_name: "",
    action_type: "hvac_off",
    schedule_type: "cron",
    cron_expression: "0 22 * * *",
    temperature: "",
    mode: "cool",
  });
  const [loading, setLoading] = useState(false);

  const applyPreset = (p: typeof CRON_PRESETS[0]) => {
    setForm(f => ({ ...f, cron_expression: p.cron, action_type: p.action, target_system: p.system }));
  };

  const handleSubmit = async () => {
    setLoading(true);
    try {
      const params: Record<string, unknown> = {};
      if (form.action_type === "hvac_set_temperature" && form.temperature) params.temperature = parseFloat(form.temperature);
      if (form.action_type === "hvac_set_mode") params.mode = form.mode;
      await createSchedule({
        name: form.name || `${form.action_type} schedule`,
        description: form.description || undefined,
        target_system: form.target_system,
        target_device_name: form.target_device_name || undefined,
        action_type: form.action_type,
        parameters: Object.keys(params).length > 0 ? params : undefined,
        schedule_type: form.schedule_type,
        cron_expression: form.schedule_type === "cron" ? form.cron_expression : undefined,
      });
      onCreated();
      onClose();
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full mx-4 overflow-hidden">
        <div className="bg-slate-800 px-6 py-4 flex items-center justify-between">
          <span className="text-white font-semibold text-sm">New Schedule</span>
          <button onClick={onClose} className="text-slate-400 hover:text-white text-xl">×</button>
        </div>
        <div className="p-6 space-y-4">
          {/* Quick presets */}
          <div>
            <p className="text-xs font-medium text-slate-600 mb-2">Quick Presets</p>
            <div className="flex flex-wrap gap-2">
              {CRON_PRESETS.map(p => (
                <button key={p.cron + p.action} onClick={() => applyPreset(p)}
                  className="text-xs px-2.5 py-1 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50">
                  {p.label}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="col-span-2">
              <label className="block text-xs font-medium text-slate-600 mb-1">Schedule Name</label>
              <input value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
                placeholder="HVAC Weekday Schedule"
                className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">System</label>
              <select value={form.target_system} onChange={e => setForm(f => ({ ...f, target_system: e.target.value }))}
                className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
                <option value="coolautomation">CoolAutomation</option>
                <option value="shelly">Shelly</option>
                <option value="yolink">YoLink</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Action</label>
              <select value={form.action_type} onChange={e => setForm(f => ({ ...f, action_type: e.target.value }))}
                className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
                <option value="hvac_on">HVAC ON</option>
                <option value="hvac_off">HVAC OFF</option>
                <option value="hvac_set_temperature">Set Temperature</option>
                <option value="hvac_set_mode">Set Mode</option>
                <option value="relay_on">Relay ON</option>
                <option value="relay_off">Relay OFF</option>
              </select>
            </div>
            {form.action_type === "hvac_set_temperature" && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Temperature (°C)</label>
                <input type="number" value={form.temperature} onChange={e => setForm(f => ({ ...f, temperature: e.target.value }))}
                  placeholder="22"
                  className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
              </div>
            )}
            {form.action_type === "hvac_set_mode" && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Mode</label>
                <select value={form.mode} onChange={e => setForm(f => ({ ...f, mode: e.target.value }))}
                  className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
                  <option value="cool">Cool</option>
                  <option value="heat">Heat</option>
                  <option value="auto">Auto</option>
                  <option value="fan">Fan Only</option>
                  <option value="dry">Dry</option>
                </select>
              </div>
            )}
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Device (optional)</label>
              <input value={form.target_device_name} onChange={e => setForm(f => ({ ...f, target_device_name: e.target.value }))}
                placeholder="HVAC-2 Office"
                className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" />
            </div>
            <div className="col-span-2">
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Cron Expression <span className="text-slate-400 font-normal">(min hour day month weekday)</span>
              </label>
              <input value={form.cron_expression} onChange={e => setForm(f => ({ ...f, cron_expression: e.target.value }))}
                placeholder="0 22 * * *"
                className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-blue-500" />
              <p className="text-xs text-slate-400 mt-1">Examples: <code>0 7 * * 1-5</code> = weekdays 07:00 · <code>0 22 * * *</code> = every night 22:00</p>
            </div>
          </div>
        </div>
        <div className="px-6 py-4 bg-slate-50 border-t flex justify-end gap-3">
          <button onClick={onClose} className="text-sm px-4 py-2 rounded-lg border border-slate-300 text-slate-600 hover:bg-slate-100">Cancel</button>
          <button onClick={handleSubmit} disabled={loading}
            className="text-sm px-4 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50">
            {loading ? "Creating…" : "Create Schedule"}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function SchedulesPage() {
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);

  const load = async () => {
    setLoading(true);
    try { setSchedules(await getSchedules()); } finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []);

  const pending = schedules.filter(s => !s.approved);
  const active = schedules.filter(s => s.approved && s.enabled);
  const inactive = schedules.filter(s => s.approved && !s.enabled);

  return (
    <MainLayout>
      <div className="p-8 space-y-6">
        <div className="flex items-end justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Scheduling Center</h1>
            <p className="text-sm text-slate-500 mt-1">
              Manage recurring and one-time actions across all integrated systems
            </p>
          </div>
          <button
            onClick={() => setShowCreate(true)}
            className="text-sm px-4 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700"
          >
            + New Schedule
          </button>
        </div>

        {/* Stats bar */}
        <div className="grid grid-cols-3 gap-4">
          {[
            { label: "Active", value: active.length, color: "text-green-600" },
            { label: "Pending Approval", value: pending.length, color: "text-orange-500" },
            { label: "Disabled", value: inactive.length, color: "text-slate-400" },
          ].map(s => (
            <div key={s.label} className="bg-white rounded-xl border border-slate-200 p-4">
              <p className="text-xs text-slate-500 uppercase tracking-wide font-medium">{s.label}</p>
              <p className={clsx("text-2xl font-bold mt-1", s.color)}>{s.value}</p>
            </div>
          ))}
        </div>

        {loading ? (
          <div className="flex items-center justify-center h-48 text-slate-400">Loading schedules…</div>
        ) : schedules.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 flex flex-col items-center justify-center h-64 gap-4">
            <p className="text-slate-400 text-sm">No schedules yet</p>
            <p className="text-slate-300 text-xs">Create a schedule or trigger the "Auto HVAC Schedule" demo scenario</p>
            <button onClick={() => setShowCreate(true)}
              className="text-sm px-4 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700">
              Create First Schedule
            </button>
          </div>
        ) : (
          <div className="space-y-6">
            {pending.length > 0 && (
              <section>
                <h2 className="text-sm font-semibold text-orange-600 mb-3">Awaiting Approval ({pending.length})</h2>
                <div className="space-y-3">
                  {pending.map(s => <ScheduleCard key={s.id} schedule={s} onUpdate={load} />)}
                </div>
              </section>
            )}
            {active.length > 0 && (
              <section>
                <h2 className="text-sm font-semibold text-green-700 mb-3">Active ({active.length})</h2>
                <div className="space-y-3">
                  {active.map(s => <ScheduleCard key={s.id} schedule={s} onUpdate={load} />)}
                </div>
              </section>
            )}
            {inactive.length > 0 && (
              <section>
                <h2 className="text-sm font-semibold text-slate-400 mb-3">Disabled ({inactive.length})</h2>
                <div className="space-y-3">
                  {inactive.map(s => <ScheduleCard key={s.id} schedule={s} onUpdate={load} />)}
                </div>
              </section>
            )}
          </div>
        )}
      </div>

      {showCreate && (
        <CreateScheduleModal onClose={() => setShowCreate(false)} onCreated={load} />
      )}
    </MainLayout>
  );
}
