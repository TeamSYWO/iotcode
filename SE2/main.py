"""SE2 - faldsensoren som beboeren har på.

To tråde måler hele tiden: mpu_loop (accelerometer) og bmp_loop (lufttryk).
Når der kommer et stød over 3,5 g, sammenligner vi trykket fra før stødet
(de sidste BEFORE_COUNT målinger) med trykket WAIT_SECONDS efter.
Lavere højde giver højere tryk, så hvis trykket er steget mere end FALL_PA
(6 Pa, ca. en halv meter), er det et fald, og vi sender "fald" til AE2.
Ellers sender vi "stod" (kun et stød). Stød der kommer mens vi venter,
bliver glemt.

is_fall() klarer også None, hvis der ikke er nogen trykmålinger endnu.
peer er MAC-adressen på AE2, og ESP-NOW kører på kanal 6.
"""
import _thread
import espnow
import network
from time import sleep
from MPU_Data import mpu_loop, impacts, lock
from BMP_Data import bmp_loop, pressure_history
from logic import pressure_change, is_fall

FALL_PA = 6
BEFORE_COUNT = 3
WAIT_SECONDS = 3

sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.config(channel=6)

e = espnow.ESPNow()
e.active(True)
peer = b'\x68\x25\xdd\xf0\xc4\x90'
e.add_peer(peer)


_thread.start_new_thread(mpu_loop, ())
_thread.start_new_thread(bmp_loop, ())

while True:
    """Hovedløkken, tjekker hvert 0,1 sek. om der er kommet et stød.

    Er listen impacts ikke tom, tager vi det første stød og:
    1. Gemmer de sidste BEFORE_COUNT trykmålinger (før stødet).
       pressure_history[-3:] er de 3 nyeste målinger.
    2. Venter WAIT_SECONDS, mens trådene måler videre.
    3. Gemmer de 2 nyeste målinger (efter stødet).
    4. Er trykket steget mere end FALL_PA, er det et fald ("fald"),
       ellers bare et stød ("stod").
    Til sidst tømmes impacts, så stød fra ventetiden ikke tæller som et nyt fald.
    with lock gør at vi ikke læser listen mens bmp_loop skriver i den.
    """
    if len(impacts) > 0:
        g = impacts.pop(0)
        print("IMPACT!", g, "g")

        with lock:
            before = pressure_history[-BEFORE_COUNT:]

        sleep(WAIT_SECONDS)

        with lock:
            after = pressure_history[-2:]

        change = pressure_change(before, after)
        print("Pressure change:", change, "Pa")
        if is_fall(change, FALL_PA):
            print("FALL!")
            besked = "fald"
        else:
            print("Kun stød, ikke noget fald")
            besked = "stod"
        try:
            e.send(peer, besked)
        except OSError:
            print("Fejl! kunne ikke sende", besked)

        impacts.clear()

    sleep(0.1)