import unittest
from unittest.mock import Mock

from esp32.measurement_client import ACCEPTED
from esp32.reporting import Reporter
from esp32.telemetry import TelemetryRuntime, run_reporting


class Clock:
    def __init__(self):
        self.now = 0

    def ticks_ms(self):
        return self.now

    def ticks_add(self, ticks, delta):
        return ticks + delta

    def ticks_diff(self, first, second):
        return first - second

    def sleep_ms(self, delay):
        self.now += delay


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.wlan = Mock()
        self.wlan.isconnected.return_value = True
        self.reconnect = Mock()
        self.http = Mock()
        response = self.http.post.return_value
        response.status_code = 201
        response.json.return_value = {
            "id": 1, "status": "created", "recorded_at": "test-time",
        }
        self.read_value = Mock(return_value=1234)
        self.log = Mock()

    def run_bench(self, **overrides):
        config = dict(interval_ms=100, poll_ms=10, duration_ms=250,
                      retry_base_ms=20, retry_cap_ms=40, log=self.log)
        config.update(overrides)
        return run_reporting(
            self.clock, self.wlan, self.reconnect, self.http,
            "http://example.invalid/measurements", "test-only-key",
            "device", "sensor", "soil_moisture", "adc_raw",
            self.read_value, **config
        )

    def test_autonomous_periodic_submission(self):
        r = self.run_bench()
        self.assertEqual(r.accepted, 3)
        self.assertEqual(self.read_value.call_count, 3)
        payloads = [call.kwargs["json"] for call in self.http.post.call_args_list]
        self.assertEqual(len({p["measurement_id"] for p in payloads}), 3)
        self.assertTrue(all(p["value"] == 1234 for p in payloads))
        self.reconnect.assert_not_called()
        self.assertNotIn("test-only-key", str(self.log.call_args_list))
        self.assertNotIn("example.invalid", str(self.log.call_args_list))

    def test_backend_recovery_reuses_payload(self):
        failure = Mock(status_code=503)
        self.http.post.side_effect = [failure, self.http.post.return_value,
                                      self.http.post.return_value,
                                      self.http.post.return_value]
        r = self.run_bench()
        self.assertEqual(r.accepted, 3)
        first, retry = self.http.post.call_args_list[:2]
        self.assertIs(first.kwargs["json"], retry.kwargs["json"])
        failure.close.assert_called_once()

    def test_disconnected_reconnect_is_rate_limited(self):
        self.wlan.isconnected.return_value = False
        sample = Mock(return_value={"measurement_id": "one"})
        submit = Mock(return_value=(ACCEPTED, 201))
        reporter = Reporter(self.clock, sample, submit, interval_ms=100)
        runtime = TelemetryRuntime(self.clock, self.wlan, self.reconnect,
                                   reporter, reconnect_interval_ms=50, log=self.log)
        runtime.step()
        self.clock.sleep_ms(49)
        runtime.step()
        self.assertEqual(self.reconnect.call_count, 1)
        self.clock.sleep_ms(1)
        runtime.step()
        self.assertEqual(self.reconnect.call_count, 2)
        submit.assert_not_called()
        self.assertEqual(reporter.attempts, 0)
        self.wlan.isconnected.return_value = True
        runtime.step()
        submit.assert_called_once_with({"measurement_id": "one"})
        self.assertEqual(reporter.accepted, 1)

    def test_bad_configuration_does_not_send(self):
        for config in ({"duration_ms": 0}, {"poll_ms": 0}, {"http_timeout": 0}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                self.run_bench(**config)
        self.http.post.assert_not_called()
