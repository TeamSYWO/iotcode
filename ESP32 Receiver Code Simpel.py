import network
import espnow

# Wi-Fi skal være tændt (men ikke forbundet) for at ESP-NOW virker
sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.config(channel=6) #routerens kanal
sta.disconnect()

# Start ESP-NOW
e = espnow.ESPNow()
e.active(True)

print("Lytter efter beskeder...")
while True:
    host, msg = e.recv()   # venter, indtil der kommer en besked
    if msg:
        print("Fra", host.hex(), ":", msg.decode())