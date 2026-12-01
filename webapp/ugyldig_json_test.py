"""Accepttest: serial_to_db.py skal overleve en ugyldig JSON-linje.

ESP32'en kan ikke køre et testscript, mens den er alarmcentral, og
serial_to_db.py optager USB-porten. Derfor sætter dette script sig imellem:

    ESP32 (/dev/ttyUSB0) -> ugyldig_json_test.py -> virtuel port (/dev/pts/N) -> serial_to_db.py

Alt fra ESP32'en sendes uændret videre. Når du trykker Enter, indsættes en
ødelagt linje, præcis som hvis den kom fra ESP32'en.

Kør på Linux-serveren (stop serial_to_db.py først, så USB-porten er fri):
    1) python ugyldig_json_test.py          (evt. SERIAL_PORT=/dev/ttyUSB0 foran)
    2) I en anden terminal:
       SERIAL_PORT=/dev/pts/N python serial_to_db.py   (N står i output fra trin 1)
"""
import os
import threading
import tty

import serial

from serial_to_db import BAUD, PORT, find_port

DAARLIG_LINJE = b'{"event": "FALD",\n'  # mangler resten -> ugyldig JSON
laas = threading.Lock()  # så to linjer ikke bliver blandet sammen


def videresend(esp, master):
    """Send hver linje fra ESP32'en videre til den virtuelle port."""
    while True:
        linje = esp.readline()
        with laas:
            os.write(master, linje)
        print("ESP32 ->", linje.decode(errors="ignore").strip())


def main():
    port = PORT or find_port()
    if port is None:
        raise SystemExit("Fandt ingen ESP32. Sæt SERIAL_PORT=/dev/ttyUSB0.")
    esp = serial.Serial(port, BAUD)  # ingen timeout: readline venter på en hel linje

    # Lav en virtuel seriel port. serial_to_db.py læser fra "slave"-enden,
    # vi skriver til "master"-enden.
    master, slave = os.openpty()
    tty.setraw(slave)  # ingen ekko eller linjeomskrivning, som en rigtig seriel port

    print("Læser fra ESP32 på", port)
    print("Start nu i en anden terminal:")
    print(f"    SERIAL_PORT={os.ttyname(slave)} python serial_to_db.py")
    print()
    print("Tryk Enter for at sende den ugyldige linje:", DAARLIG_LINJE.decode().strip())
    print("Eller skriv din egen linje og tryk Enter. Ctrl+C stopper.\n")

    threading.Thread(target=videresend, args=(esp, master), daemon=True).start()

    try:
        while True:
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
