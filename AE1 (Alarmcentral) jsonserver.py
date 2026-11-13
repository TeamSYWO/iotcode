import json
import serial

PORT = "COM10" #ændrer på linux

ser = serial.Serial(PORT, 115200, timeout=1)
log = []

print("Lytter på", PORT, "... (Ctrl+C for at stoppe)")

while True:
    line = ser.readline().decode(errors="ignore").strip()
    if line.startswith("{"):          # kun JSON-hændelser, alt andet ignoreres
        entry = json.loads(line)
        log.append(entry)
        print("Logget:", entry)
        with open("log.json", "w") as f:
            json.dump(log, f, indent=2)
    elif line:
        print("ESP32:", line)          # debug-tekst fra ESP32, logges ikke
