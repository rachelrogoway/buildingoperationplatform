import { Alert, AlertStats, Device, DeviceStats, DeviceAction, Event, Report, Schedule } from "./types";
import { pushError } from "@/components/ui/ErrorToast";

// Relative URLs so all requests proxy through Next.js → backend regardless of visitor's host.
// Next.js rewrites /api/* → http://backend:8000/api/* (see next.config.mjs).
const BASE = "";

async function parseErrorResponse(res: Response): Promise<{ detail: string; traceback?: string; location?: string; errorType?: string }> {
  try {
    const data = await res.json();
    return {
      detail: typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail),
      traceback: data.traceback,
      location: data.location,
      errorType: data.error_type,
    };
  } catch {
    const text = await res.text().catch(() => "");
    return { detail: text };
  }
}

async function get<T>(path: string): Promise<T> {
  try {
    const res = await fetch(`${BASE}${path}`, { cache: "no-store" });
    if (!res.ok) {
      const { detail, traceback, location, errorType } = await parseErrorResponse(res);
      const msg = `${res.status} ${errorType ?? "Error"} — GET ${path}`;
      pushError(msg, detail || undefined, traceback, location);
      throw new Error(msg);
    }
    return res.json();
  } catch (err) {
    if (err instanceof TypeError) {
      pushError(`Network error on GET ${path}`, String(err));
    }
    throw err;
  }
}

async function post<T>(path: string, body?: unknown): Promise<T> {
  try {
    const res = await fetch(`${BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) {
      const { detail, traceback, location, errorType } = await parseErrorResponse(res);
      const msg = `${res.status} ${errorType ?? "Error"} — POST ${path}`;
      pushError(msg, detail || undefined, traceback, location);
      throw new Error(msg);
    }
    return res.json();
  } catch (err) {
    if (err instanceof TypeError) {
      pushError(`Network error on POST ${path}`, String(err));
    }
    throw err;
  }
}

// Devices
export const getDevices = () => get<Device[]>("/api/devices");
export const getDeviceStats = () => get<DeviceStats>("/api/devices/stats");

// Events
export const getRecentEvents = (count = 30) =>
  get<Event[]>(`/api/events/recent?count=${count}`);
export const getEvents = (params?: {
  limit?: number;
  severity?: string;
  source_system?: string;
}) => {
  const q = new URLSearchParams();
  if (params?.limit) q.set("limit", String(params.limit));
  if (params?.severity) q.set("severity", params.severity);
  if (params?.source_system) q.set("source_system", params.source_system);
  return get<Event[]>(`/api/events?${q}`);
};

// Alerts
export const getOpenAlerts = () => get<Alert[]>("/api/alerts/open");
export const getAlerts = (params?: { status?: string; severity?: string }) => {
  const q = new URLSearchParams();
  if (params?.status) q.set("status", params.status);
  if (params?.severity) q.set("severity", params.severity);
  return get<Alert[]>(`/api/alerts?${q}`);
};
export const getAlertStats = () => get<AlertStats>("/api/alerts/stats");
export const acknowledgeAlert = (id: string, assignedTo?: string) =>
  post<Alert>(`/api/alerts/${id}/acknowledge`, { assigned_to: assignedTo });
export const resolveAlert = (id: string) =>
  post<Alert>(`/api/alerts/${id}/resolve`);

// Reports
export const getReports = () => get<Report[]>("/api/reports");
export const getReport = (id: string) => get<Report>(`/api/reports/${id}`);
export const generateReport = () => post<Report>("/api/reports/generate");

// Demo
export const triggerRandomEvent = () =>
  post<{ status: string; event_type: string; device: string }>("/api/demo/random");
export const triggerBurst = (count = 10) =>
  post<{ status: string; count: number }>("/api/demo/burst", { count });
export const triggerScenario = (name: string) =>
  post<{ status: string; scenario: string; events: number }>(
    `/api/demo/scenario/${name}`
  );
export const getScenarios = () =>
  get<{ scenarios: string[] }>("/api/demo/scenarios");

// Settings
export const getPlatformSettings = () => get<Record<string, unknown>>("/api/settings");

// Device Actions
export const createAction = (body: {
  target_system: string;
  target_device_id: string;
  target_device_name: string;
  action_type: string;
  parameters?: Record<string, unknown>;
  initiated_by?: string;
  alert_id?: string;
}) => post<DeviceAction>("/api/actions", body);

export const approveAction = (id: string, approvedBy = "operator") =>
  post<DeviceAction>(`/api/actions/${id}/approve?approved_by=${approvedBy}`);

export const rejectAction = (id: string, reason = "") =>
  post<DeviceAction>(`/api/actions/${id}/reject?reason=${encodeURIComponent(reason)}`);

export const getActions = (status?: string) => {
  const q = status ? `?status=${status}` : "";
  return get<DeviceAction[]>(`/api/actions${q}`);
};

export const getPendingActions = () => get<DeviceAction[]>("/api/actions/pending");

// Schedules
export const getSchedules = () => get<Schedule[]>("/api/schedules");

export const createSchedule = (body: {
  name: string;
  description?: string;
  target_system: string;
  target_device_id?: string;
  target_device_name?: string;
  action_type: string;
  parameters?: Record<string, unknown>;
  schedule_type: string;
  cron_expression?: string;
  run_at?: string;
  ai_suggested?: boolean;
}) => post<Schedule>("/api/schedules/", body);

export const approveSchedule = (id: string, approvedBy = "operator") =>
  post<Schedule>(`/api/schedules/${id}/approve?approved_by=${approvedBy}`);

export const disableSchedule = (id: string) =>
  post<Schedule>(`/api/schedules/${id}/disable`);

export const enableSchedule = (id: string) =>
  post<Schedule>(`/api/schedules/${id}/enable`);
