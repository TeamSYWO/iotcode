"""Accepttest: serial_to_db.py skal kunne klare en ugyldig JSON-linje.

ESP32'en kan ikke køre et testscript mens den er alarmcentral, og
serial_to_db.py bruger USB-porten. Derfor sætter vi det her script imellem:

    ESP32 (/dev/ttyUSB0) -> ugyldig_json_test.py -> virtuel port (/dev/pts/N) -> serial_to_db.py

Alt fra ESP32'en sendes videre som det er. Når man trykker Enter, sendes
DAARLIG_LINJE, som mangler resten og derfor er ugyldig JSON.

Kør det på Linux-serveren (stop serial_to_db.py først, så USB-porten er fri):
    1) python ugyldig_json_test.py          (evt. med SERIAL_PORT=/dev/ttyUSB0 foran)
    2) I en anden terminal:
       SERIAL_PORT=/dev/pts/N python serial_to_db.py   (N står i outputtet fra trin 1)
"""
import os
import threading
import tty

import serial

from serial_to_db import BAUD, PORT, find_port

DAARLIG_LINJE = b'{"event": "FALD",\n'
laas = threading.Lock()


def videresend(esp, master):
    """Sender hver linje fra ESP32'en videre til den virtuelle port. laas sørger for at to linjer ikke blandes."""
    while True:
        """Sender hver linje fra ESP32'en videre med det samme."""
        linje = esp.readline()
        with laas:
            os.write(master, linje)
        print("ESP32 ->", linje.decode(errors="ignore").strip())


def main():
    """Laver en virtuel seriel port og sender linjer videre.

    serial_to_db.py læser fra "slave"-enden, og vi skriver til "master"-enden.
    """
    port = PORT or find_port()
    if port is None:
        raise SystemExit("Fandt ingen ESP32. Sæt SERIAL_PORT=/dev/ttyUSB0.")
    esp = serial.Serial(port, BAUD)

    master, slave = os.openpty()
    tty.setraw(slave)

    print("Læser fra ESP32 på", port)
    print("Start nu i en anden terminal:")
    print(f"    SERIAL_PORT={os.ttyname(slave)} python serial_to_db.py")
    print()
    print("Tryk Enter for at sende den ugyldige linje:", DAARLIG_LINJE.decode().strip())
    print("Eller skriv din egen linje og tryk Enter. Ctrl+C stopper.\n")

    threading.Thread(target=videresend, args=(esp, master), daemon=True).start()

    try:
        while True:
            """Venter på at man trykker Enter.

            Er linjen tom, sendes DAARLIG_LINJE. Ellers sendes det man har skrevet.
            """
            tekst = input()
            linje = tekst.encode() + b"\n" if tekst else DAARLIG_LINJE
            with laas:
                os.write(master, linje)
            print("Indsat ->", linje.decode().strip())
    except (KeyboardInterrupt, EOFError):
        print("\nStoppet.")
    finally:
        esp.close()


if __name__ == "__main__":
    main()
