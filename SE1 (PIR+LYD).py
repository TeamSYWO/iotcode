"""SE1 - rumsensor med PIR og lydsensor.

Sender "movement" og "noise" til AE2 over ESP-NOW (kanal 6). peer er
MAC-adressen på AE2. PIR-sensoren giver 1 i nogle sekunder når den ser
bevægelse. TÆRSKEL kan justeres sammen med potentiometeret på lydsensoren,
hvis den er for følsom eller ikke følsom nok.

Hvis ESP-NOW ikke kan sende, får vi en OSError. Det sker typisk når
modtageren selv er i gang med at sende.
"""


import network, espnow
from machine import Pin, ADC
from time import sleep, ticks_ms, ticks_diff


sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.config(channel=6)

e = espnow.ESPNow()
e.active(True)

peer = b'\x68\x25\xdd\xf0\xc4\x90'
e.add_peer(peer)


pir = Pin(14, Pin.IN)
mic = ADC(Pin(34))
mic.atten(ADC.ATTN_6DB)
TÆRSKEL = 2000


def lydstyrke(ms=100):
    """Måler mikrofonen i ms millisekunder.

    Returnerer forskellen mellem den højeste og laveste måling.
    Jo større tal, jo mere larm.
    """

    lo, hi = 4095, 0
    t0 = ticks_ms()
    while ticks_diff(ticks_ms(), t0) < ms:
        v = mic.read()
        if v < lo: lo = v
        if v > hi: hi = v
    return hi - lo


while True:
    """Hovedløkken.

    Er PIR-sensoren 1, sender vi "movement" og venter et halvt sekund.
    Derefter måler vi lyden i 100 ms, og er niveauet over TÆRSKEL, sender vi
    "noise" og venter 1 sek., så vi ikke sender den samme larm mange gange.
    """

    if pir.value() == 1:
        print("movement!")
        try:
            e.send(peer, "movement")
        except OSError:
            print("Fejl! kunne ikke sende movement data")
        sleep(.5)


    niveau = lydstyrke()
    print(niveau)
    if niveau > TÆRSKEL:
        print("noise", niveau)
        try:
            e.send(peer, "noise")
        except OSError:
            print("Fejl! kunne ikke sende noise data")
        sleep(1)
