import _thread
import espnow
import network
from time import sleep
from MPU_Data import mpu_loop, impacts, lock
from BMP_Data import bmp_loop, pressure_history
from logic import pressure_change, is_fall

FALL_PA = 6
# så mange Pa skal trykket stige for at det er et fald
BEFORE_COUNT = 3
# antal målinger før stødet vi bruger som udgangspunkt
WAIT_SECONDS = 3
# så længe venter vi efter stødet

sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.config(channel=6)

e = espnow.ESPNow()
e.active(True)
peer = b'\x68\x25\xdd\xf0\xc4\x90'
e.add_peer(peer)


def send(besked):
    try:
        e.send(peer, besked)
        print("Sendt:", besked)
    except OSError:
        print("ESP-NOW optaget:", besked)


_thread.start_new_thread(mpu_loop, ())
_thread.start_new_thread(bmp_loop, ())

while True:
    if len(impacts) > 0:
        g = impacts.pop(0)
        print("IMPACT!", g, "g")

        # trykket lige FØR stødet
        with lock:
            before = pressure_history[-BEFORE_COUNT:]

        sleep(WAIT_SECONDS)  # trådene kører videre imens

        # trykket EFTER stødet
        with lock:
            after = pressure_history[-2:]

        change = pressure_change(before, after)
        print("Pressure change:", change, "Pa")
        # lavere højde = højere tryk
        if is_fall(change, FALL_PA):
            print("FALL!")
            send("fald")
        else:
            print("Kun stød, ikke noget fald")
            send("stod")

        impacts.clear()  # glem de ekstra stød mens vi vented

    sleep(0.1)
