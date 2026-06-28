"use client";

import { useEffect, useState } from "react";
import MainLayout from "@/components/layout/MainLayout";
import { createAction, approveAction, getDevices } from "@/lib/api";
import { Device, DeviceAction } from "@/lib/types";
import clsx from "clsx";
import { formatDistanceToNow } from "date-fns";

const SYSTEM_BADGE: Record<string, string> = {
  shelly: "bg-amber-100 text-amber-800",
  yolink: "bg-cyan-100 text-cyan-800",
  coolautomation: "bg-violet-100 text-violet-800",
};

const TYPE_ICON: Record<string, string> = {
  meter: "⚡",
  sensor: "📡",
  hvac: "❄",
  relay: "🔌",
  hub: "🔗",
};

// Which action types are available per system/type
function getControlActions(device: Device): Array<{ label: string; action_type: string; params?: Record<string, unknown> }> {
  if (device.source_system === "shelly" && (device.device_type === "relay" || device.device_type === "meter")) {
    return [
      { label: "Turn ON", action_type: "relay_on", params: { device_url: device.source_device_id } },
      { label: "Turn OFF", action_type: "relay_off", params: { device_url: device.source_device_id } },
      { label: "Diagnostics", action_type: "diagnostics", params: { device_url: device.source_device_id } },
    ];
  }
  if (device.source_system === "coolautomation" && device.device_type === "hvac") {
    return [
      { label: "HVAC ON", action_type: "hvac_on", params: { unit_id: device.source_device_id } },
      { label: "HVAC OFF", action_type: "hvac_off", params: { unit_id: device.source_device_id } },
      { label: "Set 22°C", action_type: "hvac_set_temperature", params: { unit_id: device.source_device_id, temperature: 22 } },
      { label: "Set Cool", action_type: "hvac_set_mode", params: { unit_id: device.source_device_id, mode: "cool" } },
    ];
  }
  return [];
}

function ApprovalModal({
  action,
  device,
  onConfirm,
  onCancel,
}: {
  action: { label: string; action_type: string; params?: Record<string, unknown> };
  device: Device;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full mx-4 overflow-hidden">
        <div className="bg-orange-600 px-6 py-4">
          <p className="text-white font-semibold text-sm">Action Requires Approval</p>
        </div>
        <div className="p-6 space-y-3">
          <p className="text-sm text-slate-700">
            You are about to execute a physical device action. Please confirm:
          </p>
          <div className="bg-slate-50 rounded-lg p-4 space-y-1 text-sm">
            <div><span className="font-medium text-slate-600">Device: </span>{device.device_name}</div>
            <div><span className="font-medium text-slate-600">System: </span>{device.source_system}</div>
            <div><span className="font-medium text-slate-600">Action: </span>{action.label}</div>
            {action.params && (
              <div><span className="font-medium text-slate-600">Params: </span>
                <code className="text-xs">{JSON.stringify(action.params)}</code>
              </div>
            )}
          </div>
          <p className="text-xs text-slate-500">
            This action will be sent to the real device. All actions are logged in the audit trail.
          </p>
        </div>
        <div className="px-6 py-4 bg-slate-50 border-t flex justify-end gap-3">
          <button onClick={onCancel}
            className="text-sm px-4 py-2 rounded-lg border border-slate-300 text-slate-600 hover:bg-slate-100">
            Cancel
          </button>
          <button onClick={onConfirm}
            className="text-sm px-4 py-2 rounded-lg bg-orange-600 text-white hover:bg-orange-700">
            Confirm & Execute
          </button>
        </div>
      </div>
    </div>
  );
}

export default function DevicesPage() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<string>("all");
  const [pendingAction, setPendingAction] = useState<{
    device: Device;
    action: { label: string; action_type: string; params?: Record<string, unknown> };
  } | null>(null);
  const [actionResult, setActionResult] = useState<{ message: string; ok: boolean } | null>(null);
  const [executing, setExecuting] = useState(false);

  useEffect(() => {
    getDevices()
      .then(setDevices)
      .finally(() => setLoading(false));
  }, []);

  const filtered = filter === "all" ? devices : devices.filter((d) => d.source_system === filter);

  const handleActionClick = (device: Device, action: ReturnType<typeof getControlActions>[0]) => {
    setActionResult(null);
    setPendingAction({ device, action });
  };

  const handleConfirm = async () => {
    if (!pendingAction) return;
    setExecuting(true);
    try {
      const { device, action } = pendingAction;
      // Create + immediately approve (single-operator flow)
      const created: DeviceAction = await createAction({
        target_system: device.source_system,
        target_device_id: device.source_device_id,
        target_device_name: device.device_name,
        action_type: action.action_type,
        parameters: action.params,
        initiated_by: "user",
      });
      const result = await approveAction(created.id);
      setActionResult({
        ok: result.status === "success",
        message: result.status === "success"
          ? `${action.label} executed successfully on ${device.device_name}`
          : `Failed: ${result.error_message || "Unknown error"}`,
      });
    } catch (err) {
      setActionResult({ ok: false, message: String(err) });
    } finally {
      setExecuting(false);
      setPendingAction(null);
    }
  };

  return (
    <MainLayout>
      <div className="p-8 space-y-6">
        <div className="flex items-end justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Device Inventory</h1>
            <p className="text-sm text-slate-500 mt-1">{devices.length} devices across all systems</p>
          </div>
        </div>

        {/* Action result toast */}
        {actionResult && (
          <div className={clsx(
            "rounded-xl border px-5 py-3 flex items-center justify-between text-sm",
            actionResult.ok ? "border-green-200 bg-green-50 text-green-800" : "border-red-200 bg-red-50 text-red-800"
          )}>
            <span>{actionResult.message}</span>
            <button onClick={() => setActionResult(null)} className="text-lg leading-none opacity-60 hover:opacity-100">×</button>
          </div>
        )}

        {/* Filter tabs */}
        <div className="flex gap-2">
          {["all", "shelly", "yolink", "coolautomation"].map((s) => (
            <button
              key={s}
              onClick={() => setFilter(s)}
              className={clsx(
                "px-3 py-1.5 rounded-lg text-xs font-medium border capitalize",
                filter === s
                  ? "bg-slate-800 text-white border-slate-800"
                  : "border-slate-300 text-slate-600 hover:bg-slate-50"
              )}
            >
              {s}
            </button>
          ))}
        </div>

        {loading ? (
          <div className="flex items-center justify-center h-64 text-slate-400">Loading devices…</div>
        ) : filtered.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 flex flex-col items-center justify-center h-64 gap-2">
            <p className="text-slate-400 text-sm">No devices found</p>
            <p className="text-slate-300 text-xs">Trigger demo events to register devices</p>
          </div>
        ) : (
          <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr>
                  {["Device", "System", "Type", "Location", "Status", "Last Value", "Last Seen", "Actions"].map((h) => (
                    <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wide">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map((device) => {
                  const controls = getControlActions(device);
                  return (
                    <tr key={device.id} className="hover:bg-slate-50 transition-colors">
                      <td className="px-4 py-3">
                        <span className="font-medium text-slate-800">{device.device_name}</span>
                      </td>
                      <td className="px-4 py-3">
                        <span className={clsx("text-[10px] font-bold uppercase px-1.5 py-0.5 rounded", SYSTEM_BADGE[device.source_system] || "bg-slate-100 text-slate-600")}>
                          {device.source_system}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-500">
                        {TYPE_ICON[device.device_type] || "○"} {device.device_type}
                      </td>
                      <td className="px-4 py-3 text-slate-600">{device.location_name}</td>
                      <td className="px-4 py-3">
                        <span className={clsx(
                          "inline-flex items-center gap-1 text-xs font-medium",
                          device.status === "online" ? "text-green-600" : device.status === "offline" ? "text-red-500" : "text-slate-400"
                        )}>
                          <span className={clsx("w-1.5 h-1.5 rounded-full", device.status === "online" ? "bg-green-500" : device.status === "offline" ? "bg-red-500" : "bg-slate-300")} />
                          {device.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-600">
                        {device.last_value != null ? `${device.last_value} ${device.last_unit || ""}` : "—"}
                      </td>
                      <td className="px-4 py-3 text-slate-400 text-xs">
                        {device.last_seen_at
                          ? formatDistanceToNow(new Date(device.last_seen_at), { addSuffix: true })
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {controls.length > 0 ? (
                          <div className="flex gap-1.5 flex-wrap">
                            {controls.map(ctrl => (
                              <button
                                key={ctrl.action_type}
                                onClick={() => handleActionClick(device, ctrl)}
                                className="text-[10px] font-medium px-2 py-1 rounded border border-slate-200 text-slate-600 hover:bg-slate-50 hover:border-slate-300 whitespace-nowrap"
                              >
                                {ctrl.label}
                              </button>
                            ))}
                          </div>
                        ) : (
                          <span className="text-slate-300 text-xs">Read-only</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Approval modal */}
      {pendingAction && (
        <ApprovalModal
          action={pendingAction.action}
          device={pendingAction.device}
          onConfirm={handleConfirm}
          onCancel={() => setPendingAction(null)}
        />
      )}

      {/* Executing overlay */}
      {executing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30">
          <div className="bg-white rounded-xl px-8 py-6 shadow-2xl text-slate-700 text-sm font-medium">
            Executing command…
          </div>
        </div>
      )}
    </MainLayout>
  );
}
