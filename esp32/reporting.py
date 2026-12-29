"""Portable measurement generation and bounded RAM-only reporting policy."""

import binascii
import os

try:
    from .measurement_client import ACCEPTED, RETRY, REJECTED
except ImportError:
    from measurement_client import ACCEPTED, RETRY, REJECTED


def make_observation(device_id, sensor_id, metric, value, unit, random_bytes=None):
    """Create one observation; keep this exact payload for every retry.

    128 bits of random entropy avoid relying on wall-clock time or a
    boot-local counter. Uniqueness is probabilistic, not guaranteed.
    """
    if random_bytes is None:
        random_bytes = os.urandom
    entropy = random_bytes(16)
    if len(entropy) != 16:
        raise ValueError("Invalid entropy length")
    return {
        "measurement_id": "obs-" + binascii.hexlify(entropy).decode(),
        "device_id": device_id,
        "sensor_id": sensor_id,
        "metric": metric,
        "value": value,
        "unit": unit,
    }


class Reporter:
    """FIFO scheduler; caller polls step() and owns Wi-Fi and diagnostics.

    The clock must implement MicroPython ticks_ms, ticks_add and ticks_diff.
    Sample immediately, then once per interval, without catch-up bursts.
    A full queue drops the newest sampling opportunity. Offline Wi-Fi
    consumes no attempts. Rejected/exhausted observations are dropped
    and counted. All pending data is lost on restart or power failure.
    """

    def __init__(
        self, clock, sample, submit, interval_ms=3600000, capacity=24,
        max_attempts=5, retry_base_ms=30000, retry_cap_ms=300000,
    ):
        for value in (interval_ms, capacity, max_attempts,
                      retry_base_ms, retry_cap_ms):
            if type(value) is not int or value <= 0:
                raise ValueError("Reporting limits must be positive integers")
        if retry_base_ms > retry_cap_ms:
            raise ValueError("Retry base exceeds cap")
        # Validate offsets against the injected clock's supported range.
        clock.ticks_add(clock.ticks_ms(), interval_ms)
        clock.ticks_add(clock.ticks_ms(), retry_cap_ms)
        self.clock = clock
        self.sample = sample
        self.submit = submit
        self.interval_ms = interval_ms
        self.capacity = capacity
        self.max_attempts = max_attempts
        self.retry_base_ms = retry_base_ms
        self.retry_cap_ms = retry_cap_ms
        self.queue = []
        self.next_sample = clock.ticks_ms()
        self.next_attempt = self.next_sample
        self.attempts = 0
        self.delay = retry_base_ms
        self.accepted = 0
        self.rejected = 0
        self.exhausted = 0
        self.dropped_full = 0
        self.sample_errors = 0

    def _finish_head(self, now):
        self.queue.pop(0)
        self.attempts = 0
        self.delay = self.retry_base_ms
        self.next_attempt = now

    def step(self, connected):
        """Generate if due and attempt at most one HTTP submission."""
        now = self.clock.ticks_ms()
        if self.clock.ticks_diff(now, self.next_sample) >= 0:
            self.next_sample = self.clock.ticks_add(now, self.interval_ms)
            if len(self.queue) >= self.capacity:
                self.dropped_full += 1
            else:
                try:
                    payload = self.sample()
                except (OSError, ValueError):
                    self.sample_errors += 1
                else:
                    if not self.queue:
                        self.next_attempt = self.clock.ticks_ms()
                    self.queue.append(payload)

        now = self.clock.ticks_ms()
        if (not connected or not self.queue
                or self.clock.ticks_diff(now, self.next_attempt) < 0):
            return None

        outcome, status = self.submit(self.queue[0])
        now = self.clock.ticks_ms()

        if outcome == ACCEPTED:
            self.accepted += 1
            self._finish_head(now)
        elif outcome == REJECTED:
            self.rejected += 1
            self._finish_head(now)
        elif outcome == RETRY:
            self.attempts += 1
            if self.attempts >= self.max_attempts:
                self.exhausted += 1
                self._finish_head(now)
            else:
                self.next_attempt = self.clock.ticks_add(now, self.delay)
                self.delay = min(self.delay * 2, self.retry_cap_ms)
        else:
            raise ValueError("Unexpected submission outcome")

        return outcome, status
