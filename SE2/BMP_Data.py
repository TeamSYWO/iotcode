from time import sleep
from bmp280 import BMP280, BMP280_CASE_INDOOR
from MPU_Data import i2c, lock

bmp = BMP280(i2c)
bmp.use_case(BMP280_CASE_INDOOR)

MAX_READINGS = 15

# De seneste trykmålinger i Pa, ældste først
pressure_history = []


def get_pressure():
    with lock:  # kun én tråd ad gangen må bruge I2C
        return bmp.pressure


def bmp_loop():
    # Måler trykket hvert sekund og gemmer de sidste MAX_READINGS målinger
    while True:
        try:
            pressure = get_pressure()
            with lock:
                pressure_history.append(pressure)
                if len(pressure_history) > MAX_READINGS:
                    pressure_history.pop(0)
        except OSError as error:
            print("BMP fejl:", error)

        sleep(1)