import network, espnow
from machine import Pin
from time import sleep

# Wi-Fi-radio til ESP-NOW (ingen forbindelse til netværk)
sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.config(channel=6)   # samme kanal som modtageren

e = espnow.ESPNow()
e.active(True)

peer = b'\x68\x25\xdd\xf0\x9c\x0c'
e.add_peer(peer)

# PIR-sensor og LED
led = Pin(12, Pin.OUT)
pir = Pin(14, Pin.IN)

motion = False

def handle_interrupt(pin):
    global motion
    motion = True

pir.irq(trigger=Pin.IRQ_RISING, handler=handle_interrupt)

while True:
    if motion:
        print("Bevægelse!")
        e.send(peer, "Bevægelse registreret")
        led.value(1)
        sleep(10)
        led.value(0)
        e.send(peer, "Bevægelse stoppet")
        motion = False