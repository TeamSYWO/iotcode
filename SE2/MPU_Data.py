import _thread
from machine import Pin, SoftI2C
from time import sleep
from mpu6050 import MPU6050

i2c = SoftI2C(scl=Pin(22), sda=Pin(21))
mpu = MPU6050(i2c)
impacts = []
# Låsen deles af alle tråde, så kun én ad gangen bruger I2C
lock = _thread.allocate_lock()

IMPACT_G = 3.5   # over så mange g tæller det som et stød


def get_accel_g():
    # Sensoren er sat til +-16 g, så 2048 rå enheder er 1 g
    with lock:
        values = mpu.get_values()
    x = values["acceleration x"] / 2048
    y = values["acceleration y"] / 2048
    z = values["acceleration z"] / 2048
    return x, y, z


def mpu_loop():
    while True:
        x, y, z = get_accel_g()
        # Den samlede kraft, lige meget hvilken vej sensoren vender
        total = (x * x + y * y + z * z) ** 0.5

        if total > IMPACT_G:
            print(impacts.append(total))
            sleep(.1)

        sleep(0.01)