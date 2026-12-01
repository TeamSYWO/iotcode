"""Læser lufttrykket (BMP280).

Gemmer de sidste MAX_READINGS målinger i Pa i pressure_history, ældste først.
Bruger samme I2C og lock som MPU_Data.
"""
from time import sleep
from bmp280 import BMP280, BMP280_CASE_INDOOR
from MPU_Data import i2c, lock

bmp = BMP280(i2c)
bmp.use_case(BMP280_CASE_INDOOR)

MAX_READINGS = 15

pressure_history = []


def get_pressure():
    """Læser trykket i Pa. Kun én tråd ad gangen må bruge I2C."""
    with lock:
        return bmp.pressure


def bmp_loop():
    """Måler trykket hvert sekund og gemmer de sidste MAX_READINGS målinger."""
    while True:
        """Måler hvert sekund.

        Den nye måling lægges sidst i listen. Er der mere end MAX_READINGS, fjernes
        den ældste (pop(0)), så listen altid har de nyeste 15 sekunder.
        En OSError fra I2C printes bare, så tråden ikke stopper.
        """
        try:
            pressure = get_pressure()
            with lock:
                pressure_history.append(pressure)
                if len(pressure_history) > MAX_READINGS:
                    pressure_history.pop(0)
        except OSError as error:
            print("BMP fejl:", error)

        sleep(1)