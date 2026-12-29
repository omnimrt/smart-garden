import network
import time

from secrets import WIFI_SSID, WIFI_PASSWORD
from wifi import connect_wifi

wlan = network.WLAN(network.STA_IF)

print("Smart Garden Wi-Fi monitor started")

while True:
    if not wlan.isconnected():
        connect_wifi(wlan, WIFI_SSID, WIFI_PASSWORD)

    time.sleep(5)