import json
import serial
from datetime import datetime

PORT = "COM10" #ændrer på linux

ser = serial.Serial(PORT, 115200, timeout=1)
log = []

print("Lytter på", PORT, "... (Ctrl+C for at stoppe)")

while True:
    line = ser.readline().decode(errors="ignore").strip()
    if line.startswith("{"):          # kun JSON-hændelser, alt andet ignoreres
        try:
            entry = json.loads(line)
        except ValueError:
            print("Ugyldig JSON:", line)
            continue
        entry["timestamp"] = datetime.now().isoformat(timespec="seconds")
        log.append(entry)
        print("Logget:", entry)
        with open("log.json", "w") as f:
            json.dump(log, f, indent=2)
    elif line:
        print("ESP32:", line)          # debug-tekst fra ESP32, logges ikke
