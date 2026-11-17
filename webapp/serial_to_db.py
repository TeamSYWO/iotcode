"""Læser JSON-hændelser fra alarmcentralen (ESP32 over USB) og gemmer dem i PostgreSQL.

Samme idé som "Ubuntu JSON GetData.py", men skriver til databasen i stedet for log.json,
så web-appen kan vise dem.

    DATABASE_URL=postgresql://logger:skift-mig-ogsaa@localhost/plejecenter python serial_to_db.py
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
PORT = os.environ.get("SERIAL_PORT")  # fx /dev/ttyUSB0 eller COM10. Tom = find selv
BAUD = 115200


def find_port():
    for p in list_ports.comports():
        if any(k in p.device for k in ("ttyUSB", "ttyACM", "COM")):
            return p.device
    return None


def device_id(data):
    # FALD/ALARM/STATUS har {"id": 20, ...}. Andre hændelser har ingen enhed.
    if isinstance(data, dict):
        try:
            return int(data.get("id"))
        except (TypeError, ValueError):
            return None
    return None


def main():
    port = PORT or find_port()
    if port is None:
        sys.exit("Fandt ingen ESP32. Sæt SERIAL_PORT=/dev/ttyUSB0 (eller COM10).")
    ser = serial.Serial(port, BAUD, timeout=1)
    conn = psycopg.connect(DATABASE_URL, autocommit=True)
    print("Lytter på", port, "-> PostgreSQL (Ctrl+C for at stoppe)")

    try:
        while True:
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
