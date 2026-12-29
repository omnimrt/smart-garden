import unittest
from unittest.mock import Mock

from esp32 import measurement_client as client


class MeasurementClientTests(unittest.TestCase):
    def setUp(self):
        self.http = Mock()
        self.response = self.http.post.return_value
        self.payload = {
            "measurement_id": "test-observation",
            "device_id": "test-device",
            "sensor_id": "test-sensor",
            "metric": "soil_moisture",
            "value": 1234,
            "unit": "adc_raw",
        }

    def send(self):
        return client.submit_measurement(
            self.http, "http://example.invalid/measurements",
            "test-key", self.payload, timeout=3,
        )

    def test_create_and_retry_accept_same_payload(self):
        for status, result in ((201, "created"), (200, "existing")):
            with self.subTest(status=status):
                self.response.status_code = status
                self.response.json.return_value = {
                    "id": 1, "status": result, "recorded_at": "test-time",
                }
                self.assertEqual(self.send(), (client.ACCEPTED, status))
        self.assertEqual(self.response.close.call_count, 2)
        for call in self.http.post.call_args_list:
            self.assertIs(call.kwargs["json"], self.payload)
            self.assertEqual(call.kwargs["timeout"], 3)
            self.assertEqual(call.kwargs["headers"], {"X-API-Key": "test-key"})

    def test_retryable_statuses(self):
        for status in (408, 429, 500, 503, 599):
            with self.subTest(status=status):
                self.response.status_code = status
                self.assertEqual(self.send(), (client.RETRY, status))
        self.assertEqual(self.response.close.call_count, 5)

    def test_terminal_statuses(self):
        for status in (204, 301, 400, 401, 403, 404, 409, 422):
            with self.subTest(status=status):
                self.response.status_code = status
                self.assertEqual(self.send(), (client.REJECTED, status))
        self.assertEqual(self.response.close.call_count, 8)

    def test_network_failure(self):
        self.http.post.side_effect = OSError("network unavailable")
        self.assertEqual(self.send(), (client.RETRY, None))
        self.response.close.assert_not_called()

    def test_invalid_json_after_possible_write(self):
        self.response.status_code = 201
        self.response.json.side_effect = ValueError("invalid JSON")
        self.assertEqual(self.send(), (client.RETRY, 201))
        self.response.close.assert_called_once()

    def test_invalid_success_body(self):
        self.response.status_code = 200
        for body in (None, [], {}, {"status": "created", "id": 1,
                                    "recorded_at": "test-time"}):
            with self.subTest(body=body):
                self.response.json.return_value = body
                self.assertEqual(self.send(), (client.RETRY, 200))
        self.assertEqual(self.response.close.call_count, 4)

    def test_response_close_error_does_not_override_result(self):
        self.response.status_code = 409
        self.response.close.side_effect = OSError("close failed")
        self.assertEqual(self.send(), (client.REJECTED, 409))
