import _thread
from machine import Pin, SoftI2C
from time import sleep
from mpu6050 import MPU6050

i2c = SoftI2C(scl=Pin(22), sda=Pin(21))
mpu = MPU6050(i2c)
impacts = []
# låsen deles af alle tråde, så kun én ad gangen bruger I2C
lock = _thread.allocate_lock()

IMPACT_G = 3.5


def get_accel_g():
    # den er sat til +-16g så 2048 rå units er 1g
    with lock:
        values = mpu.get_values()
    x = values["acceleration x"] / 2048
    y = values["acceleration y"] / 2048
    z = values["acceleration z"] / 2048
    return x, y, z


def mpu_loop():
    while True:
        x, y, z = get_accel_g()
        # totale kræft lige meget hvilken vej den vender rudnt.
        total = (x * x + y * y + z * z) ** 0.5

        if total > IMPACT_G:
            print(impacts.append(total))
            sleep(.1)

        sleep(0.01)