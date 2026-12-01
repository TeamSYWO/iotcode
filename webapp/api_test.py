"""Henter data fra plejecentrets API og printer det.

Køres fra en anden PC på samme LAN:
    pip install requests
    python api_test.py 192.168.10.5

Tester 3 ting: status for alle værelser, dagens fald, og at en ugyldig
dato giver fejl 400 i stedet for at få serveren til at gå ned.
"""
import sys
from datetime import date

import requests

server = sys.argv[1] if len(sys.argv) > 1 else "localhost"
base = f"http://{server}:5000"

svar = requests.get(base + "/api/rooms", timeout=5)
print("GET /api/rooms ->", svar.status_code)
for room in svar.json()["rooms"]:
    print(f"  {room['room']:>4}  {room['resident']:<20} {room['status']:<6} {room['when']}")

i_dag = str(date.today())
svar = requests.get(base + "/api/falls", params={"from": i_dag, "to": i_dag}, timeout=5)
print("\nGET /api/falls ->", svar.status_code)
for fald in svar.json()["falls"]:
    print(f"  Værelse {fald['room']}: {fald['started']} -> {fald['stopped']}"
          f"  ({fald['minutes']} min, {fald['cancelled_by']})")

svar = requests.get(base + "/api/falls", params={"from": "hej"}, timeout=5)
print("\nGET /api/falls?from=hej ->", svar.status_code)
