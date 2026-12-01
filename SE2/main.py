import _thread
import espnow
import network
from time import sleep
from MPU_Data import mpu_loop, impacts, lock
from BMP_Data import bmp_loop, pressure_history
from logic import pressure_change

FALL_PA = 6         # så mange Pa skal trykket stige før det tæller som et fald
BEFORE_COUNT = 3    # antal målinger fra før stødet vi sammenligner med
WAIT_SECONDS = 3    # så længe venter vi efter stødet før vi måler igen

sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.config(channel=6)

e = espnow.ESPNow()
e.active(True)
peer = b'\x68\x25\xdd\xf0\xc4\x90'   # MAC-adressen på AE2
e.add_peer(peer)


_thread.start_new_thread(mpu_loop, ())
_thread.start_new_thread(bmp_loop, ())

while True:
    if len(impacts) > 0:
        g = impacts.pop(0)
        print("IMPACT!", g, "g")

        # Trykket lige før stødet
        with lock:
            before = pressure_history[-BEFORE_COUNT:]

        sleep(WAIT_SECONDS)  # trådene måler videre imens

        # Trykket efter stødet
        with lock:
            after = pressure_history[-2:]

        change = pressure_change(before, after)
        print("Pressure change:", change, "Pa")
        # Lavere højde giver højere tryk
        if change > FALL_PA:
            print("FALL!")
            try:
                print("Sendt:", e.send(peer, "fald"))
            except OSError:
                print("busy4")
        else:
            print("Kun stød, ikke noget fald")
            try:
                print("Sendt:", e.send(peer, "stod"))
            except OSError:
                print("busy5")

        impacts.clear()  # glemmer de stød der kom mens vi ventede

    sleep(0.1)