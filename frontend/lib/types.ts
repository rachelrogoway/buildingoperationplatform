export type Severity = "info" | "warning" | "critical";
export type SourceSystem = "shelly" | "yolink" | "coolautomation" | "mock";
export type DeviceType = "sensor" | "relay" | "meter" | "hvac" | "hub";
export type AlertStatus = "open" | "acknowledged" | "resolved";

export interface Device {
  id: string;
  source_system: SourceSystem;
  source_device_id: string;
  device_name: string;
  device_type: DeviceType;
  location_name: string;
  status: "online" | "offline" | "unknown";
  last_seen_at: string | null;
  last_value: number | null;
  last_unit: string | null;
  created_at: string;
}

export interface DeviceStats {
  total: number;
  online: number;
  offline: number;
}

export interface Event {
  id: string;
  timestamp: string;
  source_system: SourceSystem;
  source_device_id: string;
  device_name: string;
  device_type: DeviceType;
  location: string;
  event_type: string;
  severity: Severity;
  value: number | null;
  unit: string | null;
  message: string;
  created_at: string;
}

export interface Alert {
  id: string;
  event_id: string | null;
  source_system: SourceSystem;
  device_name: string;
  location: string;
  severity: Severity;
  status: AlertStatus;
  event_type: string;
  summary: string;
  recommended_action: string | null;
  ai_analysis: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface AlertStats {
  open: number;
  critical: number;
  warning: number;
}

export interface AIAnalysis {
  alert_id: string;
  event_type: string;
  device_name: string;
  location: string;
  source_system: string;
  summary: string;
  severity: Severity;
  probable_cause: string;
  prediction?: string;
  recommended_action: string;
  suggest_schedule?: boolean;
  schedule_suggestion?: string;
  should_email_manager: boolean;
  dashboard_message: string;
}

export type ActionStatus =
  | "pending_approval"
  | "approved"
  | "executing"
  | "success"
  | "failed"
  | "rejected";

export interface DeviceAction {
  id: string;
  target_system: string;
  target_device_id: string;
  target_device_name: string;
  action_type: string;
  parameters: Record<string, unknown> | null;
  status: ActionStatus;
  initiated_by: string;
  approved_by: string | null;
  alert_id: string | null;
  result: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
  executed_at: string | null;
}

export type ScheduleType = "cron" | "one_time" | "occupancy";

export interface Schedule {
  id: string;
  name: string;
  description: string | null;
  target_system: string;
  target_device_id: string | null;
  target_device_name: string | null;
  action_type: string;
  parameters: Record<string, unknown> | null;
  schedule_type: ScheduleType;
  cron_expression: string | null;
  run_at: string | null;
  enabled: boolean;
  approved: boolean;
  approved_by: string | null;
  ai_suggested: boolean;
  last_run_at: string | null;
  next_run_at: string | null;
  created_at: string;
}

export interface ReportContent {
  stats: {
    total_events: number;
    critical_alerts: number;
    warning_alerts: number;
    devices_online: number;
    devices_total: number;
  };
  health_score: number;
  alert_breakdown: Record<string, number>;
  event_breakdown: Record<string, number>;
  top_alerts: Array<{
    severity: string;
    summary: string;
    source_system: string;
    device_name: string;
    location: string;
  }>;
}

export interface Report {
  id: string;
  report_type: string;
  title: string;
  summary: string;
  content: ReportContent;
  period_start: string | null;
  period_end: string | null;
  created_at: string;
}

export interface DashboardStats {
  devices: DeviceStats;
  alerts: AlertStats;
  events_last_hour?: number;
  health_score?: number;
}

export interface EmailPreview {
  to: string;
  subject: string;
  body: string;
}

export interface WsMessage {
  type: "event" | "alert" | "stats" | "ai_analysis" | "email_sent";
  data: Event | Alert | DashboardStats | AIAnalysis | EmailPreview;
}
