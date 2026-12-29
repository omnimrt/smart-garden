from unittest.mock import Mock

from esp32 import wifi


def test_already_connected():
    wlan = Mock()
    wlan.isconnected.return_value = True

    assert wifi.connect_wifi(wlan, "test-ssid", "test-password")
    wlan.connect.assert_not_called()


def test_successful_connection(monkeypatch):
    monkeypatch.setattr(wifi.time, "sleep", lambda _: None)

    wlan = Mock()
    wlan.isconnected.side_effect = [False, False, True]

    assert wifi.connect_wifi(wlan, "test-ssid", "test-password")
    wlan.connect.assert_called_once_with("test-ssid", "test-password")


def test_connection_timeout(monkeypatch):
    monkeypatch.setattr(wifi.time, "sleep", lambda _: None)

    wlan = Mock()
    wlan.isconnected.return_value = False

    assert not wifi.connect_wifi(
        wlan, "test-ssid", "test-password", timeout=3
    )
    assert wlan.disconnect.call_count == 2


def test_connection_error():
    wlan = Mock()
    wlan.isconnected.return_value = False
    wlan.connect.side_effect = OSError("Connection failed")

    assert not wifi.connect_wifi(wlan, "test-ssid", "test-password")