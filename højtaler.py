from machine import Pin
from time import sleep_ms

play_e = Pin(26, Pin.OUT, value=0)
knap = Pin(33, Pin.IN, Pin.PULL_UP)

print("Klar. Tryk på knappen for at afspille.")

while True:
    if knap.value() == 0:
        print("Hjælp er på vej")
        play_e.value(1)
        sleep_ms(100)
        play_e.value(0)
        while knap.value() == 0:
            sleep_ms(10)
        sleep_ms(300)
    sleep_ms(10)
