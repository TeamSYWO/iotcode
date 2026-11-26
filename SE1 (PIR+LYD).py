import network, espnow
from machine import Pin, ADC
from time import sleep

# Wi-Fi-radio til ESP-NOW (ingen forbindelse til netværk)
sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.config(channel=6)   # samme kanal som modtageren

e = espnow.ESPNow()
e.active(True)

peer = b'\x68\x25\xdd\xf0\xc4\x90'
e.add_peer(peer)

# PIR-sensor og LED
led = Pin(12, Pin.OUT)
pir = Pin(14, Pin.IN)

# Lydsensor KY-038 (AO på GPIO 34)
mic = ADC(Pin(34))
mic.atten(ADC.ATTN_11DB)
TÆRSKEL = 2000          # juster denne


def send(besked):
    try:
        e.send(peer, besked)
    except OSError:
        print("ESP-NOW optaget:", besked)


while True:
    # Bevægelse (PIR-udgangen er høj i flere sekunder, så det er nok at kigge hver 0,1 sek.)
    if pir.value():
        print("movement!")
        send("movement")
        led.value(1)
        sleep(1)
        led.value(0)

    # Lyd
    værdi = mic.read()
    if værdi > TÆRSKEL:
        print("noise", værdi)
        send("noise")
        sleep(1)

    sleep(0.1)
