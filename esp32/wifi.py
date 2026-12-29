import time


def connect_wifi(wlan, ssid, password, timeout=15):
    try:
        wlan.active(True)

        if wlan.isconnected():
            return True

        # Cancel any previous unfinished connection attempt.
        try:
            wlan.disconnect()
        except OSError:
            pass

        print("Connecting to Wi-Fi...")
        wlan.connect(ssid, password)

        for _ in range(timeout):
            if wlan.isconnected():
                print("Wi-Fi connected")
                return True

            time.sleep(1)

        if wlan.isconnected():
            return True

        wlan.disconnect()
        print("Wi-Fi connection timed out")

    except OSError:
        print("Wi-Fi connection error")

    return False