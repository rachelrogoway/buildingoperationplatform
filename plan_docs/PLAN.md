# AI Building Operations Integration Platform — Project Plan

## Goal

Build a founder demo that connects three building-management systems into one AI-powered platform. The demo must show multi-system integration, real-time event processing, and AI-driven insights — compelling enough for investors without requiring production-grade infrastructure.
The ultimate goal of the platform is to provide a single operational workspace for building management.

## Unified Operations Vision
Unified Operations Vision

The ultimate goal of the platform is to provide a single operational workspace for building management.

Instead of facility managers and operators logging into multiple systems (Shelly, YoLink, CoolAutomation, and future integrations), all information, devices, alerts, schedules, and operational plans will be available from one centralized dashboard.

The platform becomes the single source of truth for the building.

Users should be able to:

View all devices, sensors, HVAC systems, energy consumption, alerts, and operational status in one place.
Create schedules and automation plans from a single interface.
Manage building operations without switching between vendor portals.
Receive AI-driven recommendations based on data collected across all connected systems.
Correlate events between multiple systems to gain operational insights that individual platforms cannot provide.

The long-term vision is to transform disconnected building-management products into a unified operational platform where monitoring, planning, scheduling, automation, and decision-making are performed from a single dashboard.

---

## Systems Integrated

| System | Role | Integration | Confidence |
|---|---|---|---|
| **Shelly** | Smart electrical devices, meters, relays, energy monitoring | Local HTTP RPC / WebSocket / MQTT | High |
| **YoLink** | LoRa sensors — temperature, leak, motion, door, battery | YoSmart Open API V2 + MQTT | High |
| **CoolAutomation** | HVAC / VRF control and alarms | Local CoolMaster REST API (cloud fallback) | Medium-High |

**Rule:** If CoolAutomation cloud API is inaccessible, use the local gateway REST API first. Physical CoolMaster/CoolMasterPRO/CoolMasterNET/CooLinkHub devices all expose a documented local REST interface.

---

## Architecture

```
                 +--------------------+
                 |     Web GUI        |
                 |  Dashboard + AI    |
                 +---------+----------+
                           |  WebSocket / REST
                           |
+--------------------------v---------------------------+
|                     Backend (FastAPI)                 |
|                                                       |
|  Device API  |  Alerts API  |  Reports API            |
|  AI Automation Engine (Rules + GPT Analysis)          |
|                                                       |
|              Event Bus (Redis Streams)                |
|                                                       |
|  Shelly Connector | YoLink Connector | CoolAuto Conn  |
+--------------------------+----------------------------+
                           |
                    PostgreSQL DB
             (Devices, Events, Alerts, Reports)
```

---

## Technology Stack

### Backend
- Python 3.11+, FastAPI, SQLAlchemy
- PostgreSQL (primary store)
- Redis Streams (event bus)
- Celery or RQ (background workers)
- httpx (async HTTP), pydantic-settings, APScheduler

### Frontend
- Next.js / React, TypeScript
- Tailwind CSS, shadcn/ui
- Recharts for charts
- WebSocket for real-time updates

### AI Layer
- OpenAI API (abstracted behind `AIAnalysisService` — model is swappable)
- Responsibilities: explain events, estimate severity, recommend actions, draft manager emails, generate daily reports

---

## Brand & UI

**Palette:** White `#FFFFFF` / `#F8FAFC` backgrounds · Dark cards `#1E293B` · Electric blue `#3B82F6` · Cyan `#06B6D4` · Green `#10B981` · Orange `#F97316` · Gold `#EAB308`

**Design language:** Apple + Stripe + Palantir executive feel. Large whitespace, light backgrounds, dark objects only for contrast. No neon, no cyberpunk.

**Screens:**
1. Real-time building status dashboard
2. Device inventory
3. Live event stream
4. AI alerts center
5. Automation rules
6. Analytics & reports
7. System settings / credentials

---

## Folder Structure

```
building-ai-demo/
  backend/
    app/
      main.py
      config.py
      database.py
      models/
        device.py  |  event.py  |  alert.py  |  report.py
      connectors/
        base.py
        shelly_connector.py
        yolink_connector.py
        coolautomation_connector.py
        coolautomation_local_connector.py
        coolautomation_cloud_connector.py
      services/
        event_bus.py  |  rules_engine.py  |  ai_automation_engine.py
        action_service.py  |  email_service.py  |  report_service.py
      api/
        devices.py  |  events.py  |  alerts.py  |  reports.py  |  settings.py
      workers/
        connector_worker.py  |  event_processor_worker.py  |  ai_worker.py
    tests/
    requirements.txt
    .env.example
  frontend/
    app/
      dashboard/  |  devices/  |  alerts/  |  reports/  |  settings/
    components/
      dashboard/  |  alerts/  |  charts/  |  layout/
    lib/
      api.ts  |  websocket.ts
    package.json
  docker-compose.yml
  PLAN.md
```

---

## Unified Event Model

Every connector normalizes its data into this schema before publishing to the event bus:

```json
{
  "id": "uuid",
  "timestamp": "2026-06-23T12:00:00Z",
  "source_system": "shelly | yolink | coolautomation",
  "source_device_id": "external-device-id",
  "device_name": "Lobby Sensor",
  "device_type": "sensor | relay | meter | hvac | hub",
  "location": "Lobby",
  "event_type": "TEMPERATURE_READING",
  "severity": "info | warning | critical",
  "value": 28.5,
  "unit": "C",
  "status": {},
  "message": "Human-readable description",
  "raw": {}
}
```

**Supported event types:** `DEVICE_ONLINE`, `DEVICE_OFFLINE`, `TEMPERATURE_READING`, `TEMPERATURE_TOO_HIGH`, `TEMPERATURE_TOO_LOW`, `WATER_LEAK_DETECTED`, `MOTION_AFTER_HOURS`, `DOOR_OPEN_TOO_LONG`, `POWER_READING`, `POWER_TOO_HIGH`, `ENERGY_WASTE_DETECTED`, `HVAC_STATUS`, `HVAC_ALARM`, `HVAC_NOT_REACHING_SETPOINT`, `BATTERY_LOW`, `NETWORK_ISSUE`, `UNKNOWN_ANOMALY`

---

## Event Bus (Redis Streams)

```
stream:raw_events
stream:normalized_events
stream:ai_analysis_requests
stream:alerts
stream:email_requests
```

**Flow:** Connector polls/receives → publishes raw event → Normalizer unifies → Rules Engine evaluates → AI Engine analyzes (when triggered) → Alert created → Dashboard update + email + PostgreSQL save

---

## Rules Engine

**Critical (immediate AI + alert):**
- Water leak detected
- HVAC active alarm
- Device offline > 5 minutes
- Server/electrical room temperature > 30°C
- Motion after hours in restricted area

**Warning (monitor):**
- Room temperature > 27°C for 20+ minutes
- HVAC on but room not cooling for 30 minutes
- Power consumption 30% above average
- Door open > 10 minutes
- Battery below 20%

**Send to AI when:**
- Severity is critical
- Same warning repeats 3× in 30 minutes
- Multiple systems show related issues
- Anomaly detected with unclear root cause

---

## AI Automation Engine

**Input to AI:** Current event + device metadata + related events (last 30–120 min) + building context + matched rules + available actions

**AI returns JSON:**
```json
{
  "summary": "short explanation",
  "severity": "info | warning | critical",
  "probable_cause": "...",
  "recommended_action": "...",
  "should_email_manager": true,
  "email_subject": "...",
  "email_body": "...",
  "dashboard_message": "..."
}
```

---

## Automated Actions

| Action | Mode |
|---|---|
| Create platform alert | Automatic |
| Update dashboard | Automatic |
| Send email to building manager | Automatic (AI decides) |
| Save recommendation report | Automatic |
| Turn Shelly relay on/off | Requires human approval |
| Change HVAC setpoint | Requires human approval |
| Turn HVAC on/off | Requires human approval |

---

## Database Schema

**Tables:** `tenants`, `buildings`, `locations`, `devices`, `device_credentials`, `events`, `alerts`, `automation_rules`, `ai_analysis_results`, `reports`, `action_logs`, `email_logs`

**Key columns — `devices`:** `id uuid`, `source_system`, `source_device_id`, `device_name`, `device_type`, `location_id`, `status`, `last_seen_at`, `metadata jsonb`

**Key columns — `events`:** `id uuid`, `timestamp`, `source_system`, `source_device_id`, `event_type`, `severity`, `value numeric`, `unit`, `message`, `raw jsonb`

**Key columns — `alerts`:** `id uuid`, `event_id`, `severity`, `status`, `summary`, `recommended_action`, `assigned_to`, `created_at`, `resolved_at`

---

## Implementation Phases

### Phase 1 — Foundation
- FastAPI backend skeleton
- PostgreSQL schema + migrations
- Redis event bus service
- Frontend dashboard shell (Next.js)
- Mock event generator to test the UI

**Done when:** Dashboard displays mock real-time events.

---

### Phase 2 — Shelly Connector
- Load Shelly device IPs/credentials from config
- `Shelly.GetDeviceInfo` for inventory discovery
- `Shelly.GetStatus` polling every 5–15 seconds
- Normalize Shelly events → event bus
- Rules: device offline, high power, high temperature

**Done when:** Real Shelly data appears in dashboard.

**Shelly API notes:**
- Local HTTP RPC: `GET http://{IP}/rpc/Shelly.GetStatus`
- Auth: HTTP Digest when protection is enabled (`httpx.DigestAuth`)
- Switch control: `GET /rpc/Switch.Set?id=0&on=true` (behind manual approval)
- MQTT/WebSocket for real-time events in Phase 2+

---

### Phase 3 — YoLink Connector
- Add `YOLINK_CLIENT_ID` / `YOLINK_CLIENT_SECRET` config
- `YoLinkAuthService` — token retrieval, caching, refresh
- `Home.getDeviceList` → store device inventory
- Poll device states every 15–30 seconds
- MQTT/WebSocket subscription (port 8003/8004) if stable
- Rules: water leak, motion after hours, temperature threshold, battery low

**Done when:** YoLink sensors trigger platform alerts.

**Credentials location in app:** YoLink App → Local Hub → Integrations → Local API

---

### Phase 4 — CoolAutomation Connector
- Confirm local vs. cloud mode (`COOLAUTOMATION_MODE` env var)
- Implement local connector first if gateway is on LAN
- Discover HVAC units, poll status every 15–30 seconds, poll alarms every 30–60 seconds
- Normalize HVAC events
- Rules: active alarm, not reaching setpoint, running after hours

**Done when:** HVAC status and alarms appear in dashboard.

**Local API:** CoolMaster/CoolMasterPRO/CoolMasterNET/CooLinkHub — local REST over built-in ASCII interface. Build a small adapter layer so endpoint paths can be adjusted after testing on the real device.

---

### Phase 5 — AI Automation
- `AIAnalysisService` abstraction (OpenAI backend)
- Send critical/repeated events to AI
- Store AI results in `ai_analysis_results`
- AI-generated alert summaries on dashboard
- Email draft or direct send to building manager
- AI recommendation card in dashboard

**Done when:** AI explains a cross-system issue and recommends action.

---

### Phase 6 — Reports & Demo Polish
- Daily report generation (`ReportService`)
- Energy charts, building health score, floor/room status cards
- Branded UI polish matching the executive theme
- Demo seed data for all three systems
- One-click demo scenario trigger button

**Done when:** Founder demo runs end-to-end: live integration → AI analysis → report.

---

## Demo Scenarios

### Scenario 1 — HVAC Not Cooling
- YoLink: Conference Room at 29°C
- CoolAutomation: HVAC ON, cooling mode, setpoint 22°C
- Shelly: high power draw on HVAC circuit

**AI output:** "HVAC consuming energy but failing to cool. Probable cause: blocked airflow, dirty filter, or refrigerant fault. Inspect room and unit."
**Actions:** Critical alert + manager email + dashboard recommendation.

---

### Scenario 2 — Water Leak
- YoLink: basement leak sensor triggered

**AI output:** "Water leak detected in basement. Immediate inspection required to prevent property damage."
**Actions:** Critical alert + immediate email + dashboard critical banner.

---

### Scenario 3 — Energy Waste After Hours
- Shelly: high power after 22:00
- CoolAutomation: HVAC still running
- YoLink: motion sensors show no occupancy

**AI output:** "HVAC running in unoccupied building. Likely unnecessary energy consumption."
**Actions:** Warning alert + recommendation to create shutdown schedule + optional manual HVAC-off approval.

---

## Security Rules

- Never commit credentials. Use `.env` locally only.
- Encrypt credentials if stored in DB (`device_credentials` table).
- Mask secrets in all logs.
- Read-only mode by default for all connectors.
- Device control (HVAC, relays) always requires manual approval.

### `.env.example`
```env
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/building_ai_demo
REDIS_URL=redis://localhost:6379/0
OPENAI_API_KEY=

SHELLY_DEVICE_1_NAME=Main Electrical Meter
SHELLY_DEVICE_1_URL=http://192.168.1.50/rpc
SHELLY_DEVICE_1_USERNAME=admin
SHELLY_DEVICE_1_PASSWORD=

YOLINK_SERVER_URL=https://api.yosmart.com
YOLINK_CLIENT_ID=
YOLINK_CLIENT_SECRET=

COOLAUTOMATION_MODE=local
COOLAUTOMATION_BASE_URL=http://192.168.1.80
COOLAUTOMATION_USERNAME=
COOLAUTOMATION_PASSWORD=

BUILDING_MANAGER_EMAIL=manager@example.com
SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
```

---

## Build Order (Start Here)

1. FastAPI project + database models
2. Redis event bus
3. Frontend dashboard skeleton + mock event generator
4. Shelly connector (first real data)
5. YoLink connector
6. CoolAutomation connector
7. Rules engine
8. AI analysis engine
9. Email alert service
10. Reports service
11. UI polish + demo scenarios

**Do not start with AI.** Prove the event bus and real integrations work first.

---

## The Story This Demo Tells

>Tooday, building systems are disconnected. Shelly manages electrical devices, YoLink manages sensors, and CoolAutomation manages HVAC systems. Building managers must switch between multiple portals to understand what is happening.

>This platform unifies all systems into a single operational dashboard. The Event Bus collects data from every connected system, while the AI layer understands relationships between events, detects issues, explains root causes, recommends actions, and helps manage schedules and operations from one place.

>The vision is simple:

>One Dashboard. One Plan. One Schedule. One Building Intelligence Platform.

>This is the foundation for a generic AI Building Operations Platform and, eventually, a broader AI Business Operating Platform.
