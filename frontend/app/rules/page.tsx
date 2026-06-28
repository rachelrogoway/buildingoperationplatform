"use client";

import MainLayout from "@/components/layout/MainLayout";
import clsx from "clsx";

const CRITICAL_RULES = [
  {
    name: "Water Leak Detected",
    trigger: "Any water/moisture sensor triggers",
    action: "Immediate alert + AI analysis + email to manager",
    systems: ["YoLink"],
  },
  {
    name: "HVAC Active Alarm",
    trigger: "CoolAutomation reports active fault code",
    action: "Critical alert + AI analysis + email to manager",
    systems: ["CoolAutomation"],
  },
  {
    name: "Server Room Over Temperature",
    trigger: "Room temperature > 30°C",
    action: "Critical alert + AI analysis + email to manager",
    systems: ["YoLink"],
  },
  {
    name: "Motion After Hours",
    trigger: "Motion detected 22:00–06:00 in restricted area",
    action: "Critical alert + AI analysis",
    systems: ["YoLink"],
  },
  {
    name: "Device Offline",
    trigger: "Sensor or meter stops reporting",
    action: "Critical alert",
    systems: ["Shelly", "YoLink", "CoolAutomation"],
  },
];

const WARNING_RULES = [
  {
    name: "Room Too Hot",
    trigger: "Temperature > 27°C for 20+ minutes",
    action: "Warning alert — repeated 3× triggers AI analysis",
    systems: ["YoLink"],
  },
  {
    name: "HVAC Not Cooling",
    trigger: "HVAC on in cooling mode but room is 3°C+ above setpoint",
    action: "Warning alert — repeated 3× triggers AI analysis",
    systems: ["CoolAutomation"],
  },
  {
    name: "High Power Draw",
    trigger: "Circuit power > 3,000W",
    action: "Warning alert",
    systems: ["Shelly"],
  },
  {
    name: "Energy Waste After Hours",
    trigger: "HVAC running 22:00–06:00",
    action: "Warning alert — repeated 3× triggers AI analysis + email",
    systems: ["CoolAutomation"],
  },
  {
    name: "Door Left Open",
    trigger: "Door sensor open > 10 minutes",
    action: "Warning alert",
    systems: ["YoLink"],
  },
  {
    name: "Low Battery",
    trigger: "Sensor battery below 20%",
    action: "Warning alert",
    systems: ["YoLink"],
  },
];

const AUTOMATED_ACTIONS = [
  { action: "Create platform alert", mode: "Automatic", description: "All rule matches create an alert immediately" },
  { action: "Update live dashboard", mode: "Automatic", description: "Real-time WebSocket push to all connected clients" },
  { action: "Run AI analysis", mode: "Automatic", description: "Critical events and repeated warnings (3× in 30 min)" },
  { action: "Send email to manager", mode: "Automatic (AI decides)", description: "AI determines if the situation warrants manager notification" },
  { action: "Send acknowledgement email", mode: "Automatic on acknowledge", description: "Confirmation email sent when team acknowledges an alert" },
  { action: "Save recommendation report", mode: "Automatic", description: "AI recommendations stored and shown in Reports" },
  { action: "Turn Shelly relay on/off", mode: "Manual approval required", description: "Operator must confirm before any physical device action" },
  { action: "Change HVAC setpoint", mode: "Manual approval required", description: "Operator must confirm before any HVAC control change" },
  { action: "Turn HVAC on/off", mode: "Manual approval required", description: "Operator must confirm before any HVAC control change" },
];

const SYSTEM_BADGE: Record<string, string> = {
  Shelly: "bg-yellow-100 text-yellow-800",
  YoLink: "bg-green-100 text-green-700",
  CoolAutomation: "bg-blue-100 text-blue-700",
};

const MODE_BADGE: Record<string, string> = {
  "Automatic": "bg-green-100 text-green-700",
  "Automatic (AI decides)": "bg-purple-100 text-purple-700",
  "Automatic on acknowledge": "bg-blue-100 text-blue-700",
  "Manual approval required": "bg-orange-100 text-orange-700",
};

export default function RulesPage() {
  return (
    <MainLayout>
      <div className="p-8 space-y-8 max-w-4xl">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Automation Rules</h1>
          <p className="text-sm text-slate-500 mt-1">
            Rules that evaluate every incoming event and trigger alerts, AI analysis, and actions
          </p>
        </div>

        {/* Critical rules */}
        <section>
          <div className="flex items-center gap-3 mb-4">
            <div className="w-2.5 h-2.5 rounded-full bg-red-500" />
            <h2 className="font-semibold text-slate-800">Critical Rules</h2>
            <span className="text-xs text-slate-400">— immediate AI analysis + manager email</span>
          </div>
          <div className="space-y-3">
            {CRITICAL_RULES.map((rule) => (
              <RuleRow key={rule.name} rule={rule} severity="critical" />
            ))}
          </div>
        </section>

        {/* Warning rules */}
        <section>
          <div className="flex items-center gap-3 mb-4">
            <div className="w-2.5 h-2.5 rounded-full bg-orange-400" />
            <h2 className="font-semibold text-slate-800">Warning Rules</h2>
            <span className="text-xs text-slate-400">— monitor, escalate to AI on repetition</span>
          </div>
          <div className="space-y-3">
            {WARNING_RULES.map((rule) => (
              <RuleRow key={rule.name} rule={rule} severity="warning" />
            ))}
          </div>
        </section>

        {/* Automated actions table */}
        <section>
          <h2 className="font-semibold text-slate-800 mb-4">Automated Actions</h2>
          <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50">
                  <th className="text-left px-5 py-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">Action</th>
                  <th className="text-left px-5 py-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">Mode</th>
                  <th className="text-left px-5 py-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">Description</th>
                </tr>
              </thead>
              <tbody>
                {AUTOMATED_ACTIONS.map((a, i) => (
                  <tr key={i} className="border-b border-slate-50 last:border-0">
                    <td className="px-5 py-3 font-medium text-slate-800">{a.action}</td>
                    <td className="px-5 py-3">
                      <span className={clsx("text-xs font-semibold px-2 py-0.5 rounded-full", MODE_BADGE[a.mode] || "bg-slate-100 text-slate-600")}>
                        {a.mode}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-slate-500 text-xs">{a.description}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </MainLayout>
  );
}

function RuleRow({ rule, severity }: { rule: typeof CRITICAL_RULES[0]; severity: string }) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 flex items-start gap-4">
      <div className={clsx(
        "mt-0.5 w-2 h-2 rounded-full flex-shrink-0",
        severity === "critical" ? "bg-red-500" : "bg-orange-400"
      )} />
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 mb-1">
          <span className="font-semibold text-slate-800 text-sm">{rule.name}</span>
          {rule.systems.map((s) => (
            <span key={s} className={clsx("text-[10px] font-semibold px-1.5 py-0.5 rounded", SYSTEM_BADGE[s])}>
              {s}
            </span>
          ))}
        </div>
        <p className="text-xs text-slate-500">
          <span className="font-medium text-slate-600">Trigger: </span>{rule.trigger}
        </p>
        <p className="text-xs text-slate-500 mt-0.5">
          <span className="font-medium text-slate-600">Action: </span>{rule.action}
        </p>
      </div>
    </div>
  );
}
