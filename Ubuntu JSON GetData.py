import json
import sys
import serial
from serial.tools import list_ports
from datetime import datetime

# På Linux hedder porten typisk /dev/ttyUSB0 (CP2102/CH340-chip) eller /dev/ttyACM0.
# Sæt PORT = None for automatisk at finde ESP32'en.
PORT = None
BAUD = 115200


def find_port():
    for p in list_ports.comports():
        if "ttyUSB" in p.device or "ttyACM" in p.device:
            return p.device
    return None


port = PORT or find_port()
if port is None:
    sys.exit("Fandt ingen ESP32. Tjek kablet og kør: ls /dev/ttyUSB* /dev/ttyACM*")

try:
    ser = serial.Serial(port, BAUD, timeout=1)
except serial.SerialException as e:
    sys.exit(f"Kunne ikke åbne {port}: {e}\n"
             "Hvis det er 'Permission denied': sudo usermod -aG dialout $USER  (log derefter ud og ind)")

log = []
print("Lytter på", port, "... (Ctrl+C for at stoppe)")

try:
    while True:
        line = ser.readline().decode(errors="ignore").strip()
        if line.startswith("{"):          # kun JSON-hændelser, alt andet ignoreres
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                print("Ugyldig JSON:", line)
                continue
            entry["timestamp"] = datetime.now().isoformat(timespec="seconds")
            log.append(entry)
            print("Logget:", entry)
            with open("log.json", "w") as f:
                json.dump(log, f, indent=2)
        elif line:
            print("ESP32:", line)          # debug-tekst fra ESP32, logges ikke
except KeyboardInterrupt:
    print("\nStoppet.")
finally:
    ser.close()
