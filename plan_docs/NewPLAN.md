# AI Building Operations Platform — Project Plan

## Executive Summary

### Vision

Build an AI-powered Building Operations Platform that unifies multiple building-management systems into a single operational workspace.

Instead of building managers logging into separate vendor portals such as Shelly, YoLink, and CoolAutomation, all monitoring, scheduling, automation, reporting, analytics, alerts, and operational actions are performed from one platform.

The platform becomes:

* One Dashboard
* One Scheduling Engine
* One Automation Layer
* One Alert Center
* One AI Assistant
* One Operational Workspace

Connected systems become infrastructure providers operating behind the scenes.

The long-term goal is for users to rarely need access to vendor-specific systems except for advanced maintenance and vendor-specific configuration.

---

# Business Problem

Modern buildings are operated using multiple disconnected systems.

Examples:

* HVAC Management
* Smart Relays
* Energy Monitoring
* Environmental Sensors
* Leak Detection
* Occupancy Detection
* Security Systems

Each system has:

* Its own dashboard
* Its own schedules
* Its own users
* Its own alerts
* Its own reports

Building managers waste time switching between systems and cannot understand relationships between events occurring across different platforms.

Example:

* HVAC is running
* Room temperature continues rising
* Energy consumption increases

Three different systems know parts of the story.

No system understands the complete operational picture.

---

# Solution

The platform creates a Unified Building Operations Layer.

All systems connect into a centralized platform through standardized connectors.

The platform provides:

### Monitoring

View all building systems from a single dashboard.

### Control

Execute actions directly from the platform.

### Scheduling

Create schedules once and deploy them automatically.

### Automation

Trigger actions across multiple systems.

### Intelligence

AI understands events, explains problems, recommends actions, and generates reports.

---

# Platform Objectives

## Unified Visibility

Provide a single place to view:

* HVAC Status
* Room Temperatures
* Water Leaks
* Motion Detection
* Door Status
* Energy Consumption
* Device Health
* Active Alarms
* Building Health Score

---

## Unified Control

Allow users to perform operational actions directly from the platform.

### Shelly

* Turn relays ON/OFF
* Configure timers
* Create schedules
* Configure auto-off rules
* Reboot devices
* Retrieve diagnostics

### YoLink

* Configure notifications
* Configure thresholds
* Manage sensors
* Retrieve diagnostics

### CoolAutomation

* Turn HVAC ON/OFF
* Change temperature
* Change HVAC mode
* Configure schedules
* Retrieve alarms

---

## Unified Scheduling

Instead of creating schedules separately in every system, schedules are managed centrally.

Examples:

### HVAC Schedule

Weekdays:

* ON at 07:00
* OFF at 19:00

### Lighting Schedule

Daily:

* ON at Sunset
* OFF at Sunrise

### Occupancy Schedule

When occupancy is zero:

* HVAC OFF
* Lights OFF

Platform automatically distributes configurations to the appropriate systems.

---

# Systems Integrated

## Shelly

### Role

* Smart Relays
* Energy Monitoring
* Electrical Control

### Integration

* Local HTTP RPC
* MQTT
* WebSocket

### Confidence

High

---

## YoLink

### Role

* Temperature Sensors
* Leak Sensors
* Motion Sensors
* Door Sensors

### Integration

* YoSmart Open API V2
* MQTT

### Confidence

High

---

## CoolAutomation

### Role

* HVAC Management
* VRF Systems
* Climate Control

### Integration

* Local REST API
* Cloud API Fallback

### Confidence

Medium-High

---

# High-Level Architecture

```text
                         Web GUI
                              |
      +-----------------------+-----------------------+
      |                                               |
      v                                               v

 Unified Dashboard                            AI Assistant

      +-----------------------------------------------+
      |                                               |
      |              FastAPI Backend                  |
      |                                               |
      +----------------+------------------------------+
                       |
        +--------------+--------------+
        |                             |
        v                             v

      Event Bus                   Action Bus

        |                             |
        v                             v

 Shelly  YoLink  CoolAutomation    Commands
                                   Scheduling
                                   Automation

                 PostgreSQL
                 Redis Streams
```

---

# Core Components

## Unified Dashboard

### Screens

1. Building Overview
2. Device Inventory
3. Live Event Stream
4. AI Alerts Center
5. Automation Rules
6. Scheduling Center
7. Reports & Analytics
8. System Settings

---

## Event Bus

Purpose:

Normalize events from all connected systems.

### Streams

* raw_events
* normalized_events
* ai_analysis_requests
* alerts
* email_requests

### Flow

Connectors → Event Bus → Rules Engine → AI Analysis → Alerts → Dashboard

---

## Action Bus

Purpose:

Execute actions and schedules across connected systems.

### Streams

* action_requests
* action_results
* schedule_requests
* schedule_updates
* automation_actions

Handles:

* Device Commands
* Scheduling Updates
* Configuration Changes
* AI Recommended Actions

---

# Technology Stack

## Backend

* Python 3.11+
* FastAPI
* SQLAlchemy
* PostgreSQL
* Redis Streams
* APScheduler
* Celery / RQ
* httpx
* pydantic-settings

## Frontend

* Next.js
* React
* TypeScript
* Tailwind CSS
* shadcn/ui
* Recharts
* WebSocket

## AI Layer

* OpenAI API
* Provider abstraction layer
* Swappable AI models

Responsibilities:

* Explain events
* Determine severity
* Recommend actions
* Draft emails
* Generate reports

---

# Unified Event Model

All connectors normalize data into a common schema before publishing to the Event Bus.

Supported event types:

* DEVICE_ONLINE
* DEVICE_OFFLINE
* TEMPERATURE_READING
* TEMPERATURE_TOO_HIGH
* TEMPERATURE_TOO_LOW
* WATER_LEAK_DETECTED
* MOTION_AFTER_HOURS
* DOOR_OPEN_TOO_LONG
* POWER_READING
* POWER_TOO_HIGH
* ENERGY_WASTE_DETECTED
* HVAC_STATUS
* HVAC_ALARM
* HVAC_NOT_REACHING_SETPOINT
* BATTERY_LOW
* NETWORK_ISSUE
* UNKNOWN_ANOMALY

---

# Unified Action Model

```json
{
  "action_id": "uuid",
  "source": "platform",
  "target_system": "shelly",
  "target_device": "relay-1",
  "action_type": "set_timer",
  "parameters": {
    "minutes": 30
  }
}
```

---

# Rules Engine

## Critical

* Water leak detected
* HVAC alarm
* Device offline > 5 minutes
* Electrical room > 30°C
* Motion after hours

## Warning

* Temperature > 27°C for 20 minutes
* HVAC not reaching setpoint
* Power consumption 30% above average
* Door open > 10 minutes
* Battery below 20%

---

# AI Operations Assistant

Responsibilities:

## Explain

What happened.

## Predict

What may happen.

## Recommend

What should happen.

## Execute

Approved actions.

### Example

AI detects:

* HVAC running
* Building unoccupied
* High energy consumption

Recommendation:

"Create automatic HVAC shutdown schedule."

User approves.

Platform configures CoolAutomation automatically.

---

# Database Schema

Tables:

* tenants
* buildings
* locations
* devices
* device_credentials
* events
* alerts
* automation_rules
* ai_analysis_results
* reports
* action_logs
* email_logs
* scheduled_actions
* device_actions

---

# Implementation Phases

## Phase 1 — Foundation

* FastAPI Backend
* PostgreSQL Schema
* Redis Event Bus
* Dashboard Shell
* Mock Events

Success:

Dashboard displays real-time events.

---

## Phase 2 — Shelly Integration

* Device Discovery
* Status Polling
* Event Normalization
* Rules Processing

Success:

Shelly data appears in dashboard.

---

## Phase 3 — YoLink Integration

* Authentication
* Device Discovery
* State Polling
* Event Normalization

Success:

YoLink sensors trigger alerts.

---

## Phase 4 — CoolAutomation Integration

* Device Discovery
* HVAC Status
* Alarm Monitoring
* Event Processing

Success:

HVAC data visible in dashboard.

---

## Phase 5 — Unified Control Layer

* Action Bus
* Device Actions
* Command Dispatching
* Scheduling Engine

Success:

Users can control systems directly from the platform.

---

## Phase 6 — AI Operations Assistant

* AI Analysis
* AI Recommendations
* AI Alert Generation
* AI Emails

Success:

AI explains issues and recommends actions.

---

## Phase 7 — Reports & Demo Polish

* Daily Reports
* Building Health Score
* Executive Dashboard
* Demo Scenarios
* UI Polish

Success:

Complete investor-ready demo.

---

# Demo Scenarios

## Scenario 1 — HVAC Not Cooling

Inputs:

* YoLink temperature = 29°C
* CoolAutomation HVAC ON
* Shelly high power consumption

AI Conclusion:

HVAC consuming energy but failing to cool.

Action:

Critical alert + recommendation.

---

## Scenario 2 — Water Leak

Input:

* YoLink leak sensor triggered

Action:

Critical alert + email notification.

---

## Scenario 3 — Energy Waste

Inputs:

* HVAC running after hours
* High power consumption
* No occupancy detected

AI Conclusion:

Energy waste detected.

Action:

Warning alert + recommendation.

---

## Scenario 4 — Automatic HVAC Schedule

AI detects repeated after-hours HVAC operation.

Recommendation:

Create shutdown schedule.

User approves.

Platform configures schedule directly in CoolAutomation.

---

# Security

* Credentials stored in .env or encrypted database storage
* Read-only integrations by default
* Action approval required for device control
* Secrets masked in logs
* Audit trail for all actions
* Role-based permissions

---

# Future Roadmap

Future integrations:

* BACnet
* KNX
* Modbus
* NetX
* Siemens
* Schneider Electric
* Honeywell

Goal:

Create a vendor-agnostic Building Operations Platform capable of integrating any building-management technology.

---

# Long-Term Vision

Today:

Building managers operate multiple disconnected systems.

Tomorrow:

Building managers operate a single intelligent platform.

The platform becomes the operational layer above all building technologies.

Monitoring, scheduling, automation, reporting, analytics, and AI-driven decision making happen from a single interface.

One Dashboard.

One Scheduling Engine.

One Automation Layer.

One AI Assistant.

One Building Operations Platform.
