"""Fylder databasen med de 12 demo-værelser fra skitsen og lidt hændelser.
Kun til test. Sletter ikke noget, men overskriver værelser med samme nummer.

    DATABASE_URL=postgresql://postgres:...@localhost/plejecenter python seed_demo.py

ROOMS: nummer, beboer, etage, device_id og minutter siden sidste aktivitet.
Vi laver også nogle gamle fald, så CSV-eksporten har noget at vise, og en
aktiv alarm i værelse 102.
"""
import os
from datetime import datetime, timedelta

import psycopg
from psycopg.types.json import Jsonb

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres@localhost:5432/plejecenter")

ROOMS = [
    ("101", "Anna Hansen", "Stuen", 20, 2),
    ("102", "Jens Jensen", "Stuen", 21, 0),
    ("103", "Erna Nielsen", "Stuen", 22, 45),
    ("104", "Poul Møller", "Stuen", 23, 12),
    ("105", "Inge Sørensen", "Stuen", 24, 5),
    ("106", "Kaj Larsen", "Stuen", 25, 60),
    ("201", "Grethe Pedersen", "1. Sal", 26, 1),
    ("202", "Svend Aage Mikkelsen", "1. Sal", 27, 120),
    ("203", "Karen Olsen", "1. Sal", 28, 3),
    ("204", "Bent Rasmussen", "1. Sal", 29, 8),
    ("205", "Lis Christensen", "1. Sal", 30, 15),
    ("206", "Ole Andersen", "1. Sal", 31, 90),
]

now = datetime.now().astimezone()
with psycopg.connect(DATABASE_URL) as conn:
    with open(os.path.join(os.path.dirname(__file__), "schema.sql"), encoding="utf-8") as f:
        conn.execute(f.read())
    for room, name, floor, dev, mins in ROOMS:
        conn.execute(
            """INSERT INTO rooms VALUES (%s, %s, %s, %s)
               ON CONFLICT (room_number) DO UPDATE
               SET resident_name = EXCLUDED.resident_name, floor = EXCLUDED.floor, device_id = EXCLUDED.device_id""",
            (room, name, floor, dev),
        )
        conn.execute(
            "INSERT INTO events (ts, event, device_id, data) VALUES (%s, 'STATUS', %s, %s)",
            (now - timedelta(minutes=mins), dev,
             Jsonb({"id": dev, "movement": 1, "noise": 0, "fsr": 0, "fald": 0, "stod": 0})),
        )

    def alarm(dev, start, stop_after=None, band=10):
        """Indsætter en ALARM_START og, hvis stop_after er sat, en ALARM_STOP stop_after minutter senere."""
        conn.execute("INSERT INTO events (ts, event, device_id, data) VALUES (%s, 'ALARM_START', %s, %s)",
                     (start, dev, Jsonb({"id": dev})))
        if stop_after is not None:
            conn.execute("INSERT INTO events (ts, event, device_id, data) VALUES (%s, 'ALARM_STOP', %s, %s)",
                         (start + timedelta(minutes=stop_after), dev,
                          Jsonb({"id": dev, "annulleret_af": f"CANCEL:{band}"})))

    alarm(22, now - timedelta(days=3, hours=2), 4.5, band=11)
    alarm(27, now - timedelta(days=10), 2.0, band=10)
    alarm(20, now - timedelta(days=40), 6.0, band=12)
    alarm(21, now - timedelta(seconds=20))

print("Demo-data indsat.")
