# ESP32 telemetry verification (SG-19)

**Date:** 2026-12-29  
**Status:** Controlled simulation verified; story remains in progress.

This record summarizes the autonomous telemetry development and bench tests. It complements [ESP32 setup and verification](esp32-setup.md) and the [sensor architecture](architecture/sensor-architecture.md). It intentionally contains aggregate evidence only; local infrastructure details, credentials, individual observation identifiers and exact timestamps are excluded.

## Implementation

- `esp32/wifi.py`: Wi-Fi connectivity and reconnect helper.
- `esp32/measurement_client.py`: single-attempt authenticated HTTP submission, response validation and result classification.
- `esp32/reporting.py`: configurable monotonic sampling scheduler, random observation identifiers, FIFO buffering and bounded retries.
- `esp32/telemetry.py`: runtime coordinating the scheduler, HTTP client and Wi-Fi recovery; credential-free diagnostic counters.

The reporting runtime was exercised on the physical ESP32 using a finite temporary entry point. The existing startup firmware and private configuration were preserved.

## Provisional reporting policy

| Parameter | Default |
| --- | --- |
| Sampling interval | 60 minutes; configurable |
| Queue capacity | 24 observations in RAM |
| Queue overflow | Drop new sampling opportunities, preserving queued observations |
| Observation IDs | Random 128-bit identifiers; probabilistic uniqueness |
| Maximum submission attempts | Five per observation |
| Retry backoff | Exponential, starting at 30 seconds, capped at 300 seconds |
| Wi-Fi disconnected | Do not consume submission attempts |
| Permanent rejection or retry exhaustion | Drop observation and increment the corresponding diagnostic counter |

An identical observation payload is retained for retries. The queue is FIFO and volatile: power loss and restart discard pending observations. A prolonged backend outage can cause loss through retry exhaustion, even before the queue reaches capacity.

The current data contract records server receipt time, not device sample time. Delayed observations cannot be used to reconstruct exact historical sampling times. The policy defaults above require further on-device acceptance; bench tests used shortened intervals and retry delays.

## Verification results

| Check | Result |
| --- | --- |
| Host-side ESP32 test suite | 24 tests and 26 subtests passed |
| Autonomous reporting on actual ESP32 | 3 generated observations accepted; 3 matching observations reported in PostgreSQL; zero pending or lost observations |
| Controlled backend shutdown and restart | 5 generated observations accepted; 5 distinct new observation identifiers reported in PostgreSQL |
| Transient failures during backend outage | 2 retryable submission failures observed; queue grew to 2 and later drained |
| Final outage-test counters | 0 pending, 5 accepted, 0 rejected, 0 exhausted, 0 overflow, 0 sample errors, 0 active attempts |
| Test cleanup | Temporary API processes stopped; production configuration was not targeted |

The backend was deliberately stopped during periodic reporting and restarted without restarting the ESP32. Sampling continued, transient failures were classified as retryable, queued observations were delivered, and reporting resumed. Both bench tests used generated values, not physical measurements. Evidence is based on reported terminal outputs from host unit tests, physical ESP32 runs and direct test-storage queries.

## Remaining acceptance work

- Integrate the runtime into permanent startup firmware with explicit configuration and safe rollback.
- Verify restart behavior, observation ID uniqueness across restarts, actual Wi-Fi outage recovery and power-loss behavior.
- Verify secure, mechanically reliable wiring and the sensor's electrical compatibility, then repeat dry/wet physical reference measurements. No calibrated moisture percentage or threshold is established.
- Complete persistent deployment and security review, independent GardenPi operation, and long-duration stability testing.
- Keep generated observations separate from real plant data.

SG-19 remains **In Progress**. This milestone verifies autonomous simulated reporting and recovery from a controlled backend outage, not production readiness, permanent unattended startup, physical sensing or full system acceptance.
