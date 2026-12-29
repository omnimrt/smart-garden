"""Combine the reporting scheduler, HTTP client and Wi-Fi recovery.

Hardware and private configuration are injected by the entry point.
Importing this module never starts network traffic or accesses a sensor.
"""

try:
    from .measurement_client import submit_measurement
    from .reporting import Reporter, make_observation
except ImportError:
    from measurement_client import submit_measurement
    from reporting import Reporter, make_observation


class TelemetryRuntime:
    """Poll reporting and rate-limit reconnect attempts independently."""

    def __init__(self, clock, wlan, reconnect, reporter,
                 reconnect_interval_ms=30000, log=print):
        if type(reconnect_interval_ms) is not int or reconnect_interval_ms <= 0:
            raise ValueError("Invalid reconnect interval")
        clock.ticks_add(clock.ticks_ms(), reconnect_interval_ms)
        self.clock = clock
        self.wlan = wlan
        self.reconnect = reconnect
        self.reporter = reporter
        self.reconnect_interval_ms = reconnect_interval_ms
        self.log = log
        self.next_reconnect = None

    def snapshot(self):
        r = self.reporter
        return (len(r.queue), r.accepted, r.rejected, r.exhausted,
                r.dropped_full, r.sample_errors, r.attempts)

    def step(self):
        before = self.snapshot()
        connected = self.wlan.isconnected()
        result = self.reporter.step(connected)

        if connected:
            self.next_reconnect = None
        else:
            now = self.clock.ticks_ms()
            if (self.next_reconnect is None or
                    self.clock.ticks_diff(now, self.next_reconnect) >= 0):
                self.reconnect()
                self.next_reconnect = self.clock.ticks_add(
                    self.clock.ticks_ms(), self.reconnect_interval_ms
                )

        after = self.snapshot()
        # Log outcomes and counters only: no payload, URL or credentials.
        if result is not None or before != after:
            self.log("Telemetry:", result, "queued/accepted/rejected/"
                     "exhausted/full/sample_errors/attempts:", after)
        return result


def run_reporting(clock, wlan, reconnect, http, endpoint, api_key,
                  device_id, sensor_id, metric, unit, read_value,
                  interval_ms=3600000, capacity=24, max_attempts=5,
                  retry_base_ms=30000, retry_cap_ms=300000,
                  reconnect_interval_ms=30000, http_timeout=10,
                  poll_ms=1000, duration_ms=None, log=print):
    """Run until stopped, or for a finite bench duration.

    The finite duration is checked between steps, not a hard deadline
    on a blocking connection or HTTP implementation.
    """
    if not endpoint or not api_key:
        raise ValueError("Missing telemetry configuration")
    if type(poll_ms) is not int or poll_ms <= 0:
        raise ValueError("Invalid poll interval")
    if type(http_timeout) is not int or http_timeout <= 0:
        raise ValueError("Invalid HTTP timeout")
    if duration_ms is not None:
        if type(duration_ms) is not int or duration_ms <= 0:
            raise ValueError("Invalid bench duration")
        deadline = clock.ticks_add(clock.ticks_ms(), duration_ms)

    def sample():
        return make_observation(device_id, sensor_id, metric, read_value(), unit)

    def submit(payload):
        return submit_measurement(http, endpoint, api_key, payload, http_timeout)

    reporter = Reporter(clock, sample, submit, interval_ms, capacity,
                        max_attempts, retry_base_ms, retry_cap_ms)
    runtime = TelemetryRuntime(clock, wlan, reconnect, reporter,
                               reconnect_interval_ms, log)

    log("Telemetry started")
    while (duration_ms is None or
           clock.ticks_diff(clock.ticks_ms(), deadline) < 0):
        runtime.step()
        clock.sleep_ms(poll_ms)

    log("Telemetry stopped; final counters:", runtime.snapshot())
    return reporter
