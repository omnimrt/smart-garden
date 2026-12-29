# Smart Garden

## Project Overview

Smart Garden is a personal IoT engineering and learning project combining indoor gardening with practical software development.

The garden currently consists of nine crops: chives, dill, parsley, coriander (cilantro), romaine lettuce, thyme, cress, basil, and mint.

The long-term goal is to build an automated indoor garden using ESP32 microcontrollers, environmental sensors, and a Raspberry Pi 4 as the main computing platform.

Beyond gardening, Smart Garden serves as a production-style engineering laboratory and GitHub portfolio. The project follows practical software development principles, including requirements engineering, version control, system architecture, testing, deployment, documentation, and security.

**Core principle:** Learn by designing, implementing, testing, and operating the system.

## Current Functionality (v0.3 engineering in progress)

- Raspberry Pi 4 running Raspberry Pi OS (64-bit).
- Secure remote access using SSH key-based authentication.
- Python script (`monitor.py`) measuring Raspberry Pi CPU temperature.
- Automatic execution every five minutes using a systemd timer.
- Timestamped measurements stored in a local CSV file.
- Automatic timer recovery successfully verified after reboot.
- Git repositories established on Raspberry Pi and Mac, with source code published to GitHub.

The v0.2 FastAPI backend foundation is complete ([SG-12](https://martinmyhalyna.atlassian.net/browse/SG-12)). The repository also implements PostgreSQL persistence, migrations, and measurement ingestion/retrieval from the v0.3 database foundation ([SG-18](https://martinmyhalyna.atlassian.net/browse/SG-18)).

Physical sensor integration and unattended ESP32 reporting remain pending. Earlier user-reported ESP32 Wi-Fi and HTTP `/health` success was against the Mac, not proof of GardenPi measurement ingestion. See the [ESP32 setup and verification guide](docs/esp32-setup.md).

v0.3 engineering is underway, while its Jira epic [SG-15](https://martinmyhalyna.atlassian.net/browse/SG-15) remains **To Do** as checked on 2026-11-15 (Europe/Prague). [SG-19](https://martinmyhalyna.atlassian.net/browse/SG-19), the first ESP32 integration story, is **In Progress**. Simulated ingestion alone will not complete the epic.

## Technology Stack

**Currently implemented:**

- Hardware: Raspberry Pi 4 Model B (2 GB)
- Operating system: Raspberry Pi OS (Linux)
- Programming: Python 3
- Automation: systemd
- Remote access: SSH
- Version control: Git and GitHub
- Data storage: CSV for system monitoring; PostgreSQL for sensor metadata and measurements
- Backend: FastAPI
- API server: Uvicorn
- Persistence: SQLAlchemy and Alembic migrations
- Sensor ingestion protocol: HTTP REST / JSON (ADR-0001)
- Automated testing: pytest and FastAPI TestClient
- Continuous integration: GitHub Actions

**Planned technologies:**

- Microcontrollers: ESP32
- Sensors: Capacitive soil moisture sensors, BH1750, BME280
- Hardware interfaces: I²C, SPI, ADC (MCP3008), CD74HC4067 multiplexer
- IoT communication: MQTT deferred; HTTP REST is selected for initial ingestion
- Firmware integration: authenticated ESP32 ingestion, retries and recovery
- Frontend: Web dashboard (framework TBD)
- Data visualization: Sensor readings, historical trends and alerts
- Containerization: Docker
- Deployment: systemd services, automated deployment and rollback procedures
- Security: OWASP Threat Dragon, STRIDE threat modeling and security testing
- Infrastructure: Network segmentation, access controls and monitoring
- Testing: Integration, API and end-to-end testing
- Observability: Structured logging, metrics and health monitoring
- Automation: Sensor-based irrigation and lighting control
- Analytics: Historical data analysis and anomaly detection
- AI/ML: Predictive analytics and intelligent garden management (future scope)

## FastAPI Backend

Smart Garden includes a Python-based REST API built with FastAPI.

### Current Endpoints

| Method | Endpoint      | Description                                             |
| ------ | ------------- | ------------------------------------------------------- |
| GET    | `/health`     | Checks API responsiveness, not database availability     |
| GET    | `/api/system` | Returns the latest recorded Raspberry Pi system metrics |
| GET    | `/api/garden/measurements` | Retrieves stored measurements for a required `sensor_id` |
| POST   | `/api/garden/measurements` | Validates and persists a measurement using `X-API-Key` |

Example response:

```json
{
  "status": "ok"
}
```

### System Monitoring API

`GET /api/system` retrieves the latest CPU temperature
measurement from the existing `readings.csv` file.

Example response (HTTP 200):

```json
{
  "timestamp": "2026-11-02T19:05:00+01:00",
  "cpu": {
    "temperature_c": 31.2
  }
}
```

Error responses:

- HTTP 404: Monitoring data is missing or empty.
- HTTP 500: Stored monitoring data is invalid.

The API reads existing measurements without triggering
new hardware measurements. Data collection remains
the responsibility of the systemd-managed monitoring script.

Measurements are assumed to be appended chronologically.
The API returns the final recorded row.

### Sensor Measurement API

POST requires `measurement_id`, `device_id`, `sensor_id`, `metric`, `value`, and `unit`. New readings support `soil_moisture` / `adc_raw` for a registered device/sensor association. A new measurement returns HTTP 201 with `status: created`; an identical retry returns HTTP 200 with `status: existing`; a conflicting reuse of the ID returns HTTP 409.

The current API checks one shared `SENSOR_API_KEY`; credential-to-device binding remains unresolved. GET requires `sensor_id`, defaults to `limit=10`, accepts limits 1–100, and currently has no API-key dependency. The [sensor architecture](docs/architecture/sensor-architecture.md) defines the full contract and security limitations.

### Local Development

Create and activate a Python virtual environment, then install dependencies:

```bash
python -m pip install -r requirements.txt
```

Configure the private environment using the [deployment guide](docs/deployment.md): `DATABASE_URL` is required at application import, and `SENSOR_API_KEY` is required for ingestion. Use a separate development database; keep credentials out of Git.

Start the development server:

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1
```

The API is available at:

- Health endpoint: http://127.0.0.1:8000/health
- Swagger UI: http://127.0.0.1:8000/docs

### Automated Tests

The complete suite requires a provisioned, migrated **`smart_garden_test`** database with application permissions, plus `DATABASE_URL`, `TEST_DATABASE_URL`, `TEST_MIGRATION_DATABASE_URL`, and a test-only `SENSOR_API_KEY`. See [CI provisioning](.github/workflows/python-tests.yml); set `DB_TARGET=test` when applying test migrations. Never point database tests at live garden data.

With that isolated test environment configured, run:

```bash
python -m pytest -v
```

Tests are also executed automatically through GitHub Actions
when changes are pushed to the main branch or submitted
through a pull request.

## Process Models

### Soil Moisture Monitoring — BPMN 2.0

![Soil Moisture Monitoring Process](docs/processes/soil-moisture-monitoring.svg)

## UML Models

### UC-001 — Soil Moisture Monitoring

![UML Use Case Diagram](docs/uml/UC-001-soil-moisture-monitoring.jpg)

The diagram documents the Garden Owner's interactions with
Smart Garden and traces the use cases to requirement FR-001.

The editable Enterprise Architect model is available at
[SmartGarden.qea](docs/uml/SmartGarden.qea).

## Development Roadmap

| Version | Objective                                                                   | Status      |
| ------- | --------------------------------------------------------------------------- | ----------- |
| v0.0    | Raspberry Pi setup, SSH access, CPU monitoring and systemd automation       | Complete    |
| v0.1    | Git, GitHub, requirements, architecture, BPMN/UML, Jira, pytest and CI      | Complete    |
| v0.2    | FastAPI backend, REST endpoints, CPU monitoring integration and API testing | Complete (SG-12 Done) |
| v0.3    | Database integration, ESP32 connectivity and environmental sensors          | Engineering ongoing; SG-15 To Do |
| v0.4    | Web dashboard, visualization and garden automation                          | Planned     |
| v0.5    | Security hardening, threat modeling, deployment and operational reliability | Future      |
| v0.6+   | Advanced analytics, AI/ML and intelligent garden management                 | Future      |

Project tasks and acceptance criteria are managed through Jira; technical documentation and source code are maintained in GitHub.

## Engineering Documentation

- [Requirements and provisional measurement policy](docs/requirements.md)
- [System context](docs/architecture/system-context.md)
- [Container architecture: implemented and planned components](docs/architecture/container-diagram.md)
- [Sensor architecture and API contract](docs/architecture/sensor-architecture.md)
- [HTTP REST decision](docs/architecture/adr/0001-http-rest-for-sensor-ingestion.md)
- [PostgreSQL decision](docs/architecture/adr/0002-postgresql-for-persistence.md)
- [GardenPi deployment and recovery](docs/deployment.md)
- [ESP32 setup and verification](docs/esp32-setup.md)

The project evolves incrementally, prioritizing engineering understanding, reproducibility, and verified functionality over unnecessary complexity.
