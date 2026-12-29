import unittest
from unittest.mock import Mock

from esp32.measurement_client import ACCEPTED, REJECTED, RETRY
from esp32.reporting import Reporter, make_observation


class Clock:
    period = 2 ** 30

    def __init__(self, now=0):
        self.now = now

    def ticks_ms(self):
        return self.now

    def ticks_add(self, ticks, delta):
        if not -self.period // 2 <= delta < self.period // 2:
            raise ValueError("Offset out of range")
        return (ticks + delta) % self.period

    def ticks_diff(self, first, second):
        half = self.period // 2
        return (first - second + half) % self.period - half

    def advance(self, delta):
        self.now = self.ticks_add(self.now, delta)


class ReportingTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.sample = Mock(side_effect=[{"measurement_id": str(i)} for i in range(50)])
        self.submit = Mock(return_value=(ACCEPTED, 201))

    def reporter(self, **kwargs):
        config = dict(interval_ms=100, capacity=3, max_attempts=3,
                      retry_base_ms=10, retry_cap_ms=15)
        config.update(kwargs)
        return Reporter(self.clock, self.sample, self.submit, **config)

    def test_observation_random_id_and_payload(self):
        params = ("device", "sensor", "soil_moisture", 1234, "adc_raw")
        first = make_observation(*params, random_bytes=lambda n: b"a" * n)
        second = make_observation(*params, random_bytes=lambda n: b"b" * n)
        self.assertNotEqual(first["measurement_id"], second["measurement_id"])
        self.assertEqual(len(first["measurement_id"]), 36)
        self.assertEqual(first["value"], 1234)
        self.assertEqual(first["unit"], "adc_raw")
        with self.assertRaises(ValueError):
            make_observation(*params, random_bytes=lambda n: b"")

    def test_default_interval_and_capacity(self):
        reporter = Reporter(self.clock, self.sample, self.submit)
        self.assertEqual(reporter.interval_ms, 3600000)
        self.assertEqual(reporter.capacity, 24)
        self.assertEqual(reporter.max_attempts, 5)

    def test_immediate_periodic_sampling_no_catchup(self):
        reporter = self.reporter()
        reporter.step(True)
        self.clock.advance(99)
        reporter.step(True)
        self.assertEqual(self.sample.call_count, 1)
        self.clock.advance(301)
        reporter.step(True)
        self.assertEqual(self.sample.call_count, 2)
        self.assertEqual(reporter.accepted, 2)

    def test_offline_fifo_and_overflow(self):
        reporter = self.reporter(capacity=2)
        for _ in range(4):
            reporter.step(False)
            self.clock.advance(100)
        self.submit.assert_not_called()
        self.assertEqual(reporter.dropped_full, 2)
        self.assertEqual(reporter.attempts, 0)
        self.assertEqual([p["measurement_id"] for p in reporter.queue], ["0", "1"])
        reporter.step(True)
        reporter.step(True)
        self.assertEqual([c.args[0]["measurement_id"] for c in self.submit.call_args_list], ["0", "1"])

    def test_backoff_preserves_id_and_caps_delay(self):
        reporter = self.reporter(max_attempts=4)
        self.submit.side_effect = [(RETRY, None), (RETRY, 503),
                                   (RETRY, 503), (ACCEPTED, 200)]
        reporter.step(True)
        self.clock.advance(9)
        reporter.step(True)
        self.assertEqual(self.submit.call_count, 1)
        self.clock.advance(1)
        reporter.step(True)
        self.clock.advance(14)
        reporter.step(True)
        self.assertEqual(self.submit.call_count, 2)
        self.clock.advance(1)
        reporter.step(True)
        self.clock.advance(15)
        reporter.step(True)
        self.assertEqual(self.submit.call_count, 4)
        head = self.submit.call_args_list[0].args[0]
        self.assertTrue(all(c.args[0] is head for c in self.submit.call_args_list))
        self.assertEqual(reporter.accepted, 1)
        self.assertEqual(reporter.attempts, 0)
        self.assertFalse(reporter.queue)

    def test_exhausted_and_terminal_outcomes(self):
        reporter = self.reporter(max_attempts=2)
        self.submit.side_effect = [(RETRY, 503), (RETRY, 503), (REJECTED, 401)]
        reporter.step(True)
        self.clock.advance(10)
        reporter.step(True)
        self.assertEqual(reporter.exhausted, 1)
        self.clock.advance(90)
        reporter.step(True)
        self.assertEqual(reporter.rejected, 1)
        self.assertFalse(reporter.queue)

    def test_sample_failure_does_not_send(self):
        self.sample.side_effect = OSError("sensor error")
        reporter = self.reporter()
        reporter.step(True)
        reporter.step(True)
        self.assertEqual(reporter.sample_errors, 1)
        self.submit.assert_not_called()

    def test_sampling_and_retry_across_tick_wrap(self):
        self.clock.now = self.clock.period - 5
        reporter = self.reporter()
        self.submit.side_effect = [(RETRY, None), (ACCEPTED, 200), (ACCEPTED, 201)]
        reporter.step(True)
        self.clock.advance(9)
        reporter.step(True)
        self.assertEqual(self.submit.call_count, 1)
        self.clock.advance(1)
        reporter.step(True)
        self.clock.advance(90)
        reporter.step(True)
        self.assertEqual(reporter.accepted, 2)
        self.assertEqual(self.sample.call_count, 2)

    def test_invalid_configuration(self):
        for config in ({"capacity": 0}, {"max_attempts": -1},
                       {"interval_ms": self.clock.period},
                       {"retry_base_ms": 16}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                self.reporter(**config)
