"""Læser accelerometeret (MPU6050) og finder stød.

Sensoren er sat til +-16 g, så 2048 rå enheder er 1 g. Vi regner den samlede
kraft ud, lige meget hvilken vej sensoren vender, og over IMPACT_G (3,5 g)
tæller det som et stød, der lægges i listen impacts.

lock deles af alle tråde, så kun én ad gangen bruger I2C.
"""
import _thread
from machine import Pin, SoftI2C
from time import sleep
from mpu6050 import MPU6050

i2c = SoftI2C(scl=Pin(22), sda=Pin(21))
mpu = MPU6050(i2c)
impacts = []
lock = _thread.allocate_lock()

IMPACT_G = 3.5


def get_accel_g():
    """Giver accelerationen (x, y, z) i g."""
    with lock:
        values = mpu.get_values()
    x = values["acceleration x"] / 2048
    y = values["acceleration y"] / 2048
    z = values["acceleration z"] / 2048
    return x, y, z


def mpu_loop():
    """Tjekker hvert 10. ms om der har været et stød, og gemmer det i impacts."""
    while True:
        """Måler hvert 10. ms.

        total er længden af vektoren (x, y, z), altså Pythagoras i 3D, så retningen
        er ligegyldig. Står sensoren stille, er total ca. 1 g (tyngdekraften).
        Er total over IMPACT_G, gemmes stødet, og vi venter 0,1 sek., så ét stød
        ikke bliver gemt mange gange.
        """
        x, y, z = get_accel_g()
        total = (x * x + y * y + z * z) ** 0.5

        if total > IMPACT_G:
            print(impacts.append(total))
            sleep(.1)

        sleep(0.01)