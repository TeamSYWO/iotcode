"""
SE1 Er en ESP32 med to sensorer tilkoblet: PIR og lydsensor. Den sender data til SE2 via ESP-NOW. til en peer som er AE2
"""


import network, espnow
from machine import Pin, ADC
from time import sleep, ticks_ms, ticks_diff

"""
ESP-Now indstillinger:
"""

sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.config(channel=6)

e = espnow.ESPNow()
e.active(True)

peer = b'\x68\x25\xdd\xf0\xc4\x90'
e.add_peer(peer)

"""
Fejlmeddelser: hvis ESP-NOW ikke kan sende data. Det sker, hvis modtageren er optaget med at sende data.
"""
busy1 = "Fejl! kunne ikke sende movement data"
busy2 = "Fejl! kunne ikke sende no movement data"
busy3 = "Fejl! kunne ikke sende noise data"

"""
Sensorer:
Variablen TÆRSKEL kan justeres manuelt sammen med et potentiometer på lydsensoren, hvis lydsensoren er for følsom eller ikke følsom nok.
"""
pir = Pin(14, Pin.IN)
mic = ADC(Pin(34))
mic.atten(ADC.ATTN_6DB)
TÆRSKEL = 2000
motion = False

def handle_interrupt(pin):
    """Markér, at PIR-sensoren har registreret bevægelse."""
    global motion
    motion = True

pir.irq(trigger=Pin.IRQ_RISING, handler=handle_interrupt)


def lydstyrke(ms=100):
    """Mål mikrofonens signaludsving i en bestemt periode.

    Args:
        ms: Måleperioden i millisekunder.

    Returns:
        Forskellen mellem den højeste og laveste måling.
    """

    lo, hi = 4095, 0
    t0 = ticks_ms()
    while ticks_diff(ticks_ms(), t0) < ms:
        v = mic.read()
        if v < lo: lo = v
        if v > hi: hi = v
    return hi - lo


while True:

    if motion:
        print("movement!")
        try:
            e.send(peer, "movement")
        except OSError:
            print(busy1)
        sleep(1)
        try:
            e.send(peer, "no movement")
        except OSError:
            print(busy2)
        motion = False


    niveau = lydstyrke()
    print(niveau)
    if niveau > TÆRSKEL:
        print("noise", niveau)
        try:
            e.send(peer, "noise")
        except OSError:
            print(busy3)
        sleep(1)

