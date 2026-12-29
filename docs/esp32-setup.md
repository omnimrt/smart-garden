# ESP32 Setup and Verification

**Scope:** One MicroPython node and one soil-moisture sensor, tracked by [SG-19](https://martinmyhalyna.atlassian.net/browse/SG-19) under [SG-15](https://martinmyhalyna.atlassian.net/browse/SG-15).
**Last updated:** 2026-12-29 (Europe/Prague).

The [sensor architecture](architecture/sensor-architecture.md) is authoritative for identities, API contracts and security. [ADR-0001](architecture/adr/0001-http-rest-for-sensor-ingestion.md) selects HTTP REST; [deployment](deployment.md) defines GardenPi operations. This guide records setup, evidence and pending verification without redefining those contracts.

## Current Evidence and Unknowns

| Item | Evidence / status |
| --- | --- |
| Repository and firmware | Board source recovered, reconciled and committed on SG-19. Wi-Fi monitor and reconnect helper implemented and deployed. |
| Board identity | ESP32 running MicroPython; exact physical module revision, flash size and USB bridge remain unverified. |
| Wi-Fi | Four unit tests passed; controlled reconnection and connected state after soft reboot verified. Unattended outage recovery remains pending. |
| Private configuration | Local secrets remain excluded from Git. Original board files preserved in a private backup. |
| Simulated ingestion | Authenticated local and physical ESP32 HTTP ingestion and identical retry verified against isolated test storage. |
| Wiring and ADC | Loose connectors remain unresolved. GPIO34 is only a candidate, and physical readings and electrical compatibility are unverified. |
| Reporting and GardenPi | Automatic reporting, failure recovery, physical reference tests and independent GardenPi operation remain pending. |

## Private Configuration Policy

- Keep Wi-Fi credentials and the ingestion key in private device configuration, separate from versioned firmware. Preserve the existing private file and its naming until the actual board import contract is known.
- Do not open, print, paste into Jira, commit or include credentials in screenshots, logs or examples. Board source may contain inline credentials; treat initial recovery copies as private until reviewed and sanitized locally.
- Before committing, verify exclusion with `git check-ignore -v esp32/secrets.py` and check that it is absent from `git ls-files`. Review only explicitly selected public source files. Do not stage the ESP32 directory indiscriminately.
- Keep device backups outside the repository in an owner-only directory. A private backup may contain credentials; never attach it to an issue or commit it. Diagnostics must omit request headers, Wi-Fi passwords and credential-bearing URLs.

## Safe Firmware Alignment and Deployment Plan

Initial source recovery, alignment and Wi-Fi firmware deployment were performed. Use the procedure below for subsequent changes; full hardware identification and deployment qualification remain pending.

1. Identify the physical board, USB bridge and serial port, plus the current serial tool/version. Record MicroPython version/build, board identity, HTTP library and source-file inventory without printing secrets. Select a connection method whose behavior is understood: some tools interrupt execution or soft-reset on connection. Do not run a default auto-reset workflow during inspection.
2. Preserve the running implementation first. Agree a safe interruption/backup window if required by the selected tool. Recover existing board source and private configuration into a private backup outside Git, with no reset/reflash during the inspection batch. Do not stream unknown source into chat or terminal output; it may contain credentials.
3. Review the recovered code privately for embedded credentials. Produce a credential-free repository version that preserves the proven Wi-Fi behavior and matches the board's existing configuration interface. Compare reviewed source files and record the differences; retain the original backup.
4. Record exact tool version, board port, source manifest, configuration interface and file-copy commands in this guide once verified. A reproducible deployment recipe cannot yet be claimed because these details are unknown.
5. After the alignment batch is reviewed, deploy only the explicit reviewed public source manifest; never overwrite the private configuration. Avoid filesystem sync, erase-flash and bulk-copy operations. A reset/restart for deployment verification belongs to a separately authorized hardware step, not inspection.
6. Verify behavior and record source revision plus board/runtime versions. If it fails, restore only the backed-up known-working public firmware files using the verified tool procedure, preserving private configuration. Do not reflash or erase the board as a routine rollback.

The aligned firmware includes Wi-Fi connectivity monitoring, not autonomous measurement reporting. Authenticated simulation was performed separately through a temporary script, without installing a reporting client.

## Device / Sensor Registration and Test Isolation

The backend requires existing `devices` and `sensors` records; it does not provide a registration API. In a later ingestion batch, provision metadata through a reviewed database procedure using an appropriate provisioning role. FastAPI must retain its restricted application role.

Dedicated identities (simulation registration verified in isolated test storage; physical bench registration remains pending):

| Purpose                   | Device ID             | Sensor ID            | Pot assignment                      |
| ------------------------- | --------------------- | -------------------- | ----------------------------------- |
| Simulated contract checks | `esp32-test-sim-01`   | `soil-test-sim-01`   | None (`pot_id` NULL)                |
| Physical bench sensor     | `esp32-test-bench-01` | `soil-test-bench-01` | None until real pot use is approved |

For each identity, first check for existing metadata and observations to avoid reusing real plant identities. Register the sensor against the intended device with `metric=soil_moisture`; do not repurpose populated identities or associate simulated data with a plant pot. Use a distinct observation ID per reading and preserve the entire payload on retries. Later real plant identities must stay separate from simulation and calibration evidence.

Automated persistence tests must use the isolated `smart_garden_test` database and its test credentials/migrations, never the live garden database. Bench acceptance against GardenPi, when authorized, uses dedicated test identities; record the exact target database and IDs. Do not delete live history as cleanup.

The current POST key is shared, not bound to a device. A valid key plus a registered payload association is the implemented check; per-device credential binding remains unresolved.

## Wiring and Physical Reference Checks (Pending)

Before powering the sensor, identify its exact model and board variant. Consult their actual schematics/datasheets to verify supply voltage, analog output range, pin mapping and ADC input limits. Document the confirmed supply, common ground and signal-to-ADC connections. GPIO34 remains only a candidate until those checks and physical wiring are verified.

Resolve the reported loose/unreliable connector arrangement with a compatible, mechanically secure connection before unattended use. Record connector type and a clear wiring photo without private labels or credentials. A successful one-off reading does not establish wiring reliability.

For repeatable raw ADC evidence, record the firmware revision, confirmed ADC pin/settings, sample count/timing, sensor identity and model, supply, substrate, insertion depth and dry/wet preparation conditions. Repeat both reference conditions with the same setup and record raw ranges and variability. Keep non-waterproof electronics dry according to the actual sensor specification. Investigate intermittent connections or unstable ranges before assigning thresholds.

Store/report `soil_moisture` with `unit=adc_raw`. Dry/wet references do not establish a calibrated percentage or universal watering threshold; no percent-moisture claim is supported yet.

## Later End-to-End Verification

Initial isolated simulation checks have been exercised (see evidence below). The remaining negative tests, deployment review and physical/device recovery acceptance are still required:

1. Use a dedicated simulated identity to POST all six required fields with the shared key. Expect 201/created; GET with `sensor_id` must return the exact ID, metric, value and unit from PostgreSQL.
2. Retry the identical payload: expect 200/existing, the same response ID/timestamp and one database row. Change a value with the same ID: expect 409 and unchanged stored data. Reject missing/invalid keys, invalid payloads and invalid associations as specified in the architecture.
3. Verify observation IDs remain unique across restarts and unchanged for retries. Implement unattended configurable reporting with an initial 60-minute default, bounded retries, Wi-Fi/backend recovery and credential-free diagnostics. Specify queue capacity, overflow behavior and backoff when implemented; RAM-only pending data is lost on power failure. Durable offline storage is deferred.
4. Repeat with the physical bench sensor and documented reference conditions. Distinguish generated values from physical samples in the evidence record.
5. Verify ESP32 → GardenPi → PostgreSQL with the Mac disconnected, then separately approved device/service restart and outage recovery. Confirm stored observations survive service restart. `/health` alone proves neither database readiness nor measurement persistence.

The requirements' 60-minute sampling and 90-minute stale thresholds remain provisional. Dashboard, irrigation and rollout to nine sensors are outside this story. SG-15 also requires real sensor and Mac-independent operation; simulated acceptance alone is insufficient.

## Verification Record — 2026-11-15 (Europe/Prague)

- Current inspection: repository source and docs reviewed; no existing equivalent ESP32 story in Jira. SG-19 created under SG-15, set In Progress and linked to completed SG-16/SG-18. SG-15 remains To Do.
- Historical hardware evidence: user-reported Wi-Fi and HTTP health check against the Mac only; not independently repeated today.
- Secret exclusion: local `esp32/secrets.py` ignored and untracked; contents not inspected. Existing `.gitignore` and ESP32 source changes preserved.
- Hardware actions: none. No ESP32 USB serial port visible; board/source reconciliation, wiring, raw ADC, authenticated ingestion and GardenPi verification pending.
- Automated verification: 23 existing API/schema/system-monitoring tests passed (`tests/test_api.py`, `tests/test_schemas.py`, `tests/test_monitor.py`, `tests/test_system_monitor.py`). The run used an explicit test-only database URL with an unreachable local port; these tests did not access PostgreSQL. The persistence suite was not run. Documentation relative links, JSON examples and patch applicability were checked; no hardware test is implied.

## Verification Record — 2026-12-29 (Europe/Prague)

- ESP32 USB serial connection verified at `/dev/cu.usbserial-0001`.
- mpremote 1.29.0 verified.
- Runtime: MicroPython v1.29.0, ESP32_GENERIC build,
  dated 2026-08-24.
- The urequests HTTP client imported successfully.
- Board files boot.py, main.py and secrets.py recovered
  into a private, permission-restricted backup outside Git.
- Board main.py and secrets.py were identical to the
  standalone local firmware copies.
- Recovered boot.py and main.py consolidated into the
  project repository.
- Credential files remain excluded from version control.
- Existing firmware implements initial Wi-Fi connection
  but not automatic measurement collection or HTTP ingestion.
- No firmware files were uploaded to or overwritten on
  the ESP32.
- Physical wiring, ADC stability, authenticated ingestion,
  failure recovery and the 24-hour acceptance test remain pending.
- GardenPi remains disconnected during this verification.

## Verification Record — 2026-12-29 (Wi-Fi Reliability)

- Reusable Wi-Fi connection module implemented in esp32/wifi.py.
- Startup firmware supports periodic connectivity checks.
- Four automated Wi-Fi unit tests passed.
- Physical reconnection verified after disabling the ESP32
  Wi-Fi interface and confirming the disconnected state.
- Updated startup script deployed successfully.
- Soft reboot and connected Wi-Fi state verified on the board.
- Existing private configuration preserved.
- Unattended recovery during an actual outage remains pending.

## Verification Record — 2026-12-29 (Authenticated Simulated Ingestion)

- A dedicated simulated device and sensor were registered without a plant association in isolated test storage. The production database was not targeted.
- Local API contract checks passed: authenticated creation returned 201, identical retry returned 200 with the same record identity and timestamp, conflicting retry returned 409, missing key returned 401, and GET returned the original measurement.
- A temporary script on the actual ESP32 generated a simulated raw measurement and sent it over Wi-Fi to the API. Creation returned 201 and identical retransmission returned 200 with the same record identity and timestamp.
- Direct PostgreSQL inspection confirmed one matching row per verified observation with the expected metric, value and unit.
- The controlled LAN test used an isolated test configuration and temporary key, not production credentials. Temporary key-file removal was verified. HTTP was unencrypted; this test is not production deployment or security approval.
- The evidence is based on reported terminal results. Values were generated, not physical sensor readings. Autonomous reporting, uniqueness across restarts, bounded retries and outage recovery were not verified.
- No reporting firmware was permanently installed during this test. GardenPi remained disconnected. SG-19 remains In Progress pending physical sensor integration, autonomous firmware and independent operation.
- Local network details, specific database names, observation identifiers and exact timestamps are omitted from this public verification summary.
