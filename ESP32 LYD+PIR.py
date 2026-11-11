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

motion = False

def handle_interrupt(pin):
    global motion
    motion = True

pir.irq(trigger=Pin.IRQ_RISING, handler=handle_interrupt)


while True:
    # Bevægelse
    if motion:
        print("movement!")
        try:
            e.send(peer, "movement")
        except OSError:
            print("busy")
        led.value(1)
        sleep(1)
        led.value(0)
        try:
            e.send(peer, "no movement")
        except OSError:
            print("busy2")
        motion = False

    # Lyd
    værdi = mic.read()
    if værdi > TÆRSKEL:
        print("noise", værdi)
        try:
            e.send(peer, "noise")
        except OSError:
            print("busy3")
        sleep(1)

    sleep(0.1)
