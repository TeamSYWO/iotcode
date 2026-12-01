# SE1 er en ESP32 med en PIR-sensor og en lydsensor.
# Den sender "movement" og "noise" til AE2 over ESP-NOW.


import network, espnow
from machine import Pin, ADC
from time import sleep, ticks_ms, ticks_diff

# --- ESP-NOW ---

sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.config(channel=6)

e = espnow.ESPNow()
e.active(True)

peer = b'\x68\x25\xdd\xf0\xc4\x90'   # MAC-adressen på AE2
e.add_peer(peer)

# Hvis ESP-NOW ikke kan sende, får vi en OSError. Det sker typisk
# når modtageren selv er i gang med at sende.

# --- Sensorer ---
# TÆRSKEL kan justeres sammen med potentiometeret på lydsensoren,
# hvis den er for følsom eller ikke følsom nok.
pir = Pin(14, Pin.IN)
mic = ADC(Pin(34))
mic.atten(ADC.ATTN_6DB)
TÆRSKEL = 2000
motion = False

def handle_interrupt(pin):
    # Kaldes når PIR-sensoren ser bevægelse
    global motion
    motion = True

pir.irq(trigger=Pin.IRQ_RISING, handler=handle_interrupt)


def lydstyrke(ms=100):
    # Måler mikrofonen i ms millisekunder og returnerer forskellen
    # mellem den højeste og laveste måling (jo større, jo mere larm)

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
            print("Fejl! kunne ikke sende movement data")
        sleep(.5)
        motion = False


    niveau = lydstyrke()
    print(niveau)
    if niveau > TÆRSKEL:
        print("noise", niveau)
        try:
            e.send(peer, "noise")
        except OSError:
            print("Fejl! kunne ikke sende noise data")
        sleep(1)
