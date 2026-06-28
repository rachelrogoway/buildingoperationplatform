"""AI Analysis Service — calls OpenAI to analyze building events and recommend actions."""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an AI building operations assistant. You analyze events from integrated building systems (electrical/Shelly, environmental sensors/YoLink, HVAC/CoolAutomation) and provide concise, actionable insights for building managers.

Your four core responsibilities:
1. EXPLAIN — What happened and why it matters
2. PREDICT — What may happen next if no action is taken
3. RECOMMEND — The specific action to take right now
4. SUGGEST AUTOMATION — If a recurring pattern is detected, suggest a schedule or automation rule

Always return ONLY a valid JSON object with these exact fields — no markdown, no explanation outside the JSON:
{
  "summary": "1-2 sentence explanation of what is happening and why it matters",
  "severity": "info|warning|critical",
  "probable_cause": "most likely root cause in one sentence",
  "prediction": "what may happen in the next 1-24 hours if no action is taken (one sentence)",
  "recommended_action": "specific, immediate action the building manager or technician should take",
  "suggest_schedule": true or false,
  "schedule_suggestion": "if suggest_schedule is true: describe the automation schedule to create (e.g. 'Turn HVAC-2 Office OFF at 22:00 weekdays'). Empty string otherwise.",
  "should_email_manager": true or false,
  "email_subject": "concise email subject line (empty string if should_email_manager is false)",
  "email_body": "professional HTML email body for the building manager — use inline styles, a clear heading, severity badge, bullet points for details, and a green recommended-action block. Empty string if should_email_manager is false.",
  "dashboard_message": "short 1-sentence status message for the live operations dashboard"
}"""


class AIAnalysisResult:
    def __init__(self, data: Dict[str, Any]) -> None:
        self.summary: str = data.get("summary", "")
        self.severity: str = data.get("severity", "warning")
        self.probable_cause: str = data.get("probable_cause", "")
        self.prediction: str = data.get("prediction", "")
        self.recommended_action: str = data.get("recommended_action", "")
        self.suggest_schedule: bool = bool(data.get("suggest_schedule", False))
        self.schedule_suggestion: str = data.get("schedule_suggestion", "")
        self.should_email_manager: bool = bool(data.get("should_email_manager", False))
        self.email_subject: str = data.get("email_subject", "")
        self.email_body: str = data.get("email_body", "")
        self.dashboard_message: str = data.get("dashboard_message", "")
        self.raw: Dict[str, Any] = data

    def to_dict(self) -> Dict[str, Any]:
        return {
            "summary": self.summary,
            "severity": self.severity,
            "probable_cause": self.probable_cause,
            "prediction": self.prediction,
            "recommended_action": self.recommended_action,
            "suggest_schedule": self.suggest_schedule,
            "schedule_suggestion": self.schedule_suggestion,
            "should_email_manager": self.should_email_manager,
            "email_subject": self.email_subject,
            "email_body": self.email_body,
            "dashboard_message": self.dashboard_message,
        }


class AIAnalysisService:
    async def analyze(
        self,
        event: Any,
        context_events: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[AIAnalysisResult]:
        settings = get_settings()
        api_key = settings.openai_api_key
        if not api_key:
            logger.warning("OpenAI API key not configured — AI analysis skipped")
            return None

        context_block = self._build_context(context_events or [])
        user_message = (
            f"TRIGGERING EVENT:\n"
            f"System: {event.source_system}\n"
            f"Device: {event.device_name} at {event.location}\n"
            f"Event type: {event.event_type}\n"
            f"Severity: {event.severity}\n"
            f"Message: {event.message}\n"
            f"Time: {event.timestamp.isoformat()}\n\n"
            f"{context_block}"
        )

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "gpt-4o-mini",
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": user_message},
                        ],
                        "temperature": 0.3,
                        "max_tokens": 700,
                        "response_format": {"type": "json_object"},
                    },
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                result = AIAnalysisResult(json.loads(content))
                logger.info(
                    "AI analysis complete for %s/%s — email: %s",
                    event.event_type, result.severity, result.should_email_manager,
                )
                return result
        except Exception as exc:
            logger.error("AI analysis failed: %s", exc)
            return None

    def _build_context(self, context_events: List[Dict[str, Any]]) -> str:
        if not context_events:
            return "No recent related events in context."
        lines = [f"RECENT RELATED EVENTS ({len(context_events)} in last 2 hours):"]
        for ce in context_events[:12]:
            lines.append(
                f"  [{ce.get('source_system', '?')}] {ce.get('event_type', '?')} — "
                f"{ce.get('device_name', '?')} at {ce.get('location', '?')}: "
                f"{ce.get('message', '')}"
            )
        return "\n".join(lines)

    async def generate_daily_summary(
        self,
        stats: Dict[str, Any],
        top_alerts: List[Dict[str, Any]],
    ) -> Optional[str]:
        settings = get_settings()
        api_key = settings.openai_api_key
        if not api_key:
            return None

        alert_lines = "\n".join(
            f"  - [{a.get('severity')}] {a.get('summary', '')} ({a.get('source_system', '')})"
            for a in top_alerts[:10]
        )
        prompt = (
            f"Generate a concise daily building operations summary for a manager.\n\n"
            f"24-hour stats:\n"
            f"  Total events: {stats.get('total_events', 0)}\n"
            f"  Critical alerts: {stats.get('critical_alerts', 0)}\n"
            f"  Warning alerts: {stats.get('warning_alerts', 0)}\n"
            f"  Devices online: {stats.get('devices_online', 0)}/{stats.get('devices_total', 0)}\n\n"
            f"Notable alerts:\n{alert_lines or '  None'}\n\n"
            f"Write 2-3 sentences: overall building health, notable issues, and any recommended follow-up. "
            f"Professional tone, for a non-technical building manager."
        )
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "gpt-4o-mini",
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.4,
                        "max_tokens": 300,
                    },
                )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            logger.error("AI daily summary failed: %s", exc)
            return None


ai_service = AIAnalysisService()
