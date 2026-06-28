# Building AI Operations Platform — Startup Guide

## Quick Start (Docker)

```bash
# 1. Copy env file and fill in credentials
cp backend/.env.example backend/.env

# 2. Start everything
docker-compose up --build

# Dashboard → http://localhost:3000
# API docs  → http://localhost:8000/docs
```

---

## Local Development (without Docker)

### Prerequisites
- Python 3.11+
- Node.js 20+
- PostgreSQL 16
- Redis 7

### Backend

```bash
cd backend

# Create virtual env
python -m venv .venv
.venv\Scripts\activate       # Windows
# source .venv/bin/activate  # Mac/Linux

pip install -r requirements.txt

# Copy and edit env
cp .env.example .env

# Run DB migrations
alembic upgrade head

# Start API server
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
# → http://localhost:3000
```

---

## Testing the Platform (Phase 1 — Mock Data)

The API docs at `http://localhost:8000/docs` expose the `/api/demo/` endpoints:

| Endpoint | Effect |
|---|---|
| `POST /api/demo/random` | Generate one random event |
| `POST /api/demo/burst?count=15` | Generate 15 random events |
| `POST /api/demo/scenario/hvac_not_cooling` | HVAC scenario (3 linked events) |
| `POST /api/demo/scenario/water_leak` | Critical water leak alert |
| `POST /api/demo/scenario/energy_waste` | After-hours energy waste warning |

Or click buttons on the **Dashboard** page.

---

## Phase 2 — Shelly (Real Devices)

Add to `backend/.env`:

```env
SHELLY_DEVICE_1_NAME=Main Electrical Meter
SHELLY_DEVICE_1_URL=http://192.168.1.50/rpc
SHELLY_DEVICE_1_USERNAME=admin
SHELLY_DEVICE_1_PASSWORD=yourpassword
SHELLY_DEVICE_1_LOCATION=Electrical Room
```

Restart the backend. Real data starts appearing on the dashboard automatically.

---

## Phase 3 — YoLink (Real Sensors)

Get credentials: YoLink App → Local Hub → Integrations → Local API

```env
YOLINK_CLIENT_ID=ua_xxxx
YOLINK_CLIENT_SECRET=secret_xxxx
```

---

## Phase 4 — CoolAutomation (HVAC)

```env
COOLAUTOMATION_MODE=local
COOLAUTOMATION_BASE_URL=http://192.168.1.80
COOLAUTOMATION_USERNAME=admin
COOLAUTOMATION_PASSWORD=yourpassword
```

The local connector auto-discovers HVAC units from the CoolMaster/CooLinkHub REST API.

---

## Architecture Summary

```
Dashboard (Next.js) ←──WebSocket──┐
                                   │
FastAPI Backend                    │
  ├── /api/devices  0  ←─ REST      │
  ├── /api/events                  │
  ├── /api/alerts                  │
  ├── /api/demo       ← mock gen   │
  └── /ws             ─────────────┘
         │
    Redis Streams
    (normalized_events)
         │
  Event Processor Worker
  ├── Rules Engine → Alert
  └── DB save (PostgreSQL)
         ↑
  Connector Workers (every 10–20s)
  ├── ShellyConnector
  ├── YoLinkConnector
  └── CoolAutomationConnector
```
