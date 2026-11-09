from machine import Pin, SoftI2C
from time import sleep
from mpu6050 import MPU6050

i2c = SoftI2C(scl=Pin(22), sda=Pin(21))
mpu = MPU6050(i2c)

while True:
    data = mpu.get_values()
    print(data)
    sleep(2)