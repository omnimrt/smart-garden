# C4 Level 2 — Container Architecture

**Status:** Backend/persistence implemented; sensor firmware ingestion and dashboard planned.
**Alignment checked:** 2026-11-15 (Europe/Prague), repository revision `63cc092`.

## Container Diagram

Solid arrows describe implemented backend paths. Dotted arrows describe planned integration. The diagram records repository capabilities, not a new live deployment verification.

```mermaid
flowchart TB
    Owner["Garden Owner (Person)"]

    subgraph SG["Smart Garden"]
        subgraph Pi["GardenPi deployment target"]
            API["FastAPI Application — implemented<br/>System API + measurement GET/POST<br/>Tracked service: localhost only"]
            DB[("PostgreSQL — implemented<br/>Metadata + measurement history")]
            CSV["System monitoring CSV — implemented"]
            UI["Web Dashboard — planned"]
        end
        ESP["ESP32 MicroPython firmware<br/>Sensor acquisition + reporting — planned<br/>Local main.py: heartbeat only"]
    end

    Owner -->|"Local API access / SSH tunnel"| API
    API -->|"Transactional ingestion + history queries"| DB
    API -->|"Reads latest system metrics"| CSV
    ESP -.->|"Planned HTTP POST / JSON; reviewed LAN ingress required"| API
    Owner -.->|"Planned dashboard and thresholds"| UI
    UI -.->|"Planned measurement views"| API
```

## Implemented Backend

- Measurement POST validates one shared API key, payload fields and registered device/sensor associations. Per-device credential binding remains unresolved.
- PostgreSQL stores measurement history and enforces observation ID uniqueness. Identical retries return 200/existing; new readings return 201/created; conflicting IDs return 409.
- Measurement GET requires `sensor_id`, defaults to 10 results and permits 1–100. It currently has no API-key dependency.
- The tracked service binds to `127.0.0.1`. ESP32-to-GardenPi ingestion requires a separate network security review and deployment change.

## Target Firmware and Dashboard

- HTTP REST / JSON is selected for initial sensor ingestion ([ADR-0001](adr/0001-http-rest-for-sensor-ingestion.md)); MQTT is deferred.
- Bounded retries and limited RAM buffering are target firmware behavior, not implemented by the local heartbeat script. Readings in RAM may be lost on restart or power loss; durable store-and-forward is deferred.
- PostgreSQL is the primary relational database ([ADR-0002](adr/0002-postgresql-for-persistence.md)).
- The MVP dashboard is planned to be served by FastAPI; a separate frontend application is deferred.
- Physical sensor readings and unattended delivery without the Mac remain to be verified under [SG-19](https://martinmyhalyna.atlassian.net/browse/SG-19).

See the authoritative [sensor contract](sensor-architecture.md), [deployment guide](../deployment.md), and [ESP32 setup/evidence record](../esp32-setup.md).
