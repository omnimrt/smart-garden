import network
import time
from secrets import WIFI_SSID, WIFI_PASSWORD

wlan = network.WLAN(network.STA_IF)
wlan.active(True)

print("Connecting to Wi-Fi:", WIFI_SSID)
wlan.connect(WIFI_SSID, WIFI_PASSWORD)

for attempt in range(15):
    if wlan.isconnected():
        break
    print("Waiting for Wi-Fi...", attempt + 1)
    time.sleep(1)

if wlan.isconnected():
    print("Wi-Fi connected!")
    print("Network configuration:", wlan.ifconfig())
else:
    print("Wi-Fi connection failed")