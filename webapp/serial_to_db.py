"""Læser JSON-hændelser fra alarmcentralen (AE1 over USB) og gemmer dem i
PostgreSQL, så web-appen kan vise dem.

    DATABASE_URL=postgresql://logger:skift-mig-ogsaa@localhost/plejecenter python serial_to_db.py

SERIAL_PORT kan sættes til fx /dev/ttyUSB0 eller COM10. Er den tom, finder
vi selv porten. Linjer der ikke er JSON, er bare debug-tekst og printes kun.
"""
import json
import os
import sys

import psycopg
import serial
from psycopg.types.json import Jsonb
from serial.tools import list_ports

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://logger:skift-mig-ogsaa@localhost:5432/plejecenter"
)
PORT = os.environ.get("SERIAL_PORT")
BAUD = 115200


def find_port():
    """Finder den første port der ligner en ESP32."""
    for p in list_ports.comports():
        if any(k in p.device for k in ("ttyUSB", "ttyACM", "COM")):
            return p.device
    return None


def device_id(data):
    """Henter enhedens id fra data. FALD, ALARM og STATUS har {"id": 20, ...}, andre har intet."""
    if isinstance(data, dict):
        try:
            return int(data.get("id"))
        except (TypeError, ValueError):
            return None
    return None


def main():
    """Læser linjer fra USB og gemmer hver gyldig JSON-hændelse i tabellen events."""
    port = PORT or find_port()
    if port is None:
        sys.exit("Fandt ingen ESP32. Sæt SERIAL_PORT=/dev/ttyUSB0 (eller COM10).")
    ser = serial.Serial(port, BAUD, timeout=1)
    conn = psycopg.connect(DATABASE_URL, autocommit=True)
    print("Lytter på", port, "-> PostgreSQL (Ctrl+C for at stoppe)")

    try:
        while True:
            """Læser én linje ad gangen fra USB.

            Linjer der ikke starter med "{" er debug-tekst fra ESP32'en og printes kun.
            Kan linjen ikke læses som JSON, springer vi den over i stedet for at
            crashe. Ellers gemmes hændelsen i tabellen events.
            """
            line = ser.readline().decode(errors="ignore").strip()
            if not line.startswith("{"):
                if line:
                    print("ESP32:", line)
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                print("Ugyldig JSON:", line)
                continue
            data = entry.get("data")
            conn.execute(
                "INSERT INTO events (event, device_id, data) VALUES (%s, %s, %s)",
                (entry.get("event", "UKENDT"), device_id(data), Jsonb(data)),
            )
            print("Gemt:", entry)
    except KeyboardInterrupt:
        print("\nStoppet.")
    finally:
        ser.close()
        conn.close()


if __name__ == "__main__":
    main()
