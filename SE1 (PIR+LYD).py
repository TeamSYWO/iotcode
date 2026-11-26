import network, espnow
from machine import Pin, ADC
from time import sleep, ticks_ms, ticks_diff

# Wi-Fi-radio til ESP-NOW (ingen forbindelse til netværk)
sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.config(channel=6)   # samme kanal som modtageren

e = espnow.ESPNow()
e.active(True)

peer = b'\x68\x25\xdd\xf0\xc4\x90'
e.add_peer(peer)

#fejl
busy1 = "Fejl! kunne ikke sende movement data"
busy2 = "Fejl! kunne ikke sende no movement data"
busy3 = "Fejl! kunne ikke sende noise data"
# PIR-sensor og LED
#led = Pin(12, Pin.OUT)
pir = Pin(14, Pin.IN)

# Lydsensor: LM324 ben 1 (eller KY AO) -> GPIO34
mic = ADC(Pin(34))
mic.atten(ADC.ATTN_6DB)     # ca. 0-2 V
TÆRSKEL = 2000               # peak-to-peak - juster efter det printede tal

motion = False

def handle_interrupt(pin):
    global motion
    motion = True

pir.irq(trigger=Pin.IRQ_RISING, handler=handle_interrupt)


def lydstyrke(ms=100):
    """Mål uafbrudt i 'ms' millisekunder og returnér hi - lo."""
    lo, hi = 4095, 0
    t0 = ticks_ms()
    while ticks_diff(ticks_ms(), t0) < ms:
        v = mic.read()
        if v < lo: lo = v
        if v > hi: hi = v
    return hi - lo


while True:
    # Bevægelse
    if motion:
        print("movement!")
        try:
            e.send(peer, "movement")
        except OSError:
            print(busy1)
#        led.value(1)
        sleep(1)
#        led.value(0)
        try:
            e.send(peer, "no movement")
        except OSError:
            print(busy2)
        motion = False

    # Lyd (målingen tager selv 100 ms, så der er ingen ekstra sleep)
    niveau = lydstyrke()
    print(niveau)                 # ét tal: lydstyrken
    if niveau > TÆRSKEL:
        print("noise", niveau)
        try:
            e.send(peer, "noise")
        except OSError:
            print(busy3)
        sleep(1)


