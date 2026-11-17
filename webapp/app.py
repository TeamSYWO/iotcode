"""Altiden Plejecenter - værelses- og tryghedsoversigt (Flask).

Start (udvikling):   python app.py
Start (Ubuntu):      gunicorn -w 2 -b 0.0.0.0:5000 app:app
Start (Windows):     waitress-serve --listen=0.0.0.0:5000 app:app

Forbindelsen sættes med miljøvariablen DATABASE_URL, fx
    postgresql://dashboard:skift-mig@localhost:5432/plejecenter
"""
import csv
import io
import os
from datetime import date, datetime, time, timedelta

import psycopg
from psycopg.rows import dict_row
from flask import Flask, Response, abort, jsonify, render_template, request

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://dashboard:skift-mig@localhost:5432/plejecenter"
)
# Bevægelse/lyd inden for så mange minutter => "På værelset"
PRESENCE_MINUTES = int(os.environ.get("PRESENCE_MINUTES", "30"))

app = Flask(__name__)


def query(sql, params=None):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(sql, params).fetchall()


# ---------- Værelsesstatus ----------
ROOMS_SQL = """
SELECT r.room_number, r.resident_name, r.floor, r.device_id,
       -- seneste hændelse af enhver art
       (SELECT max(ts) FROM events e WHERE e.device_id = r.device_id) AS last_seen,
       -- seneste bevægelse eller lyd
       (SELECT max(ts) FROM events e
         WHERE e.device_id = r.device_id AND e.event = 'STATUS'
           AND ((e.data->>'movement') = '1' OR (e.data->>'noise') = '1')) AS last_activity,
       -- aktiv alarm = seneste ALARM_START/ALARM_STOP er en START
       a.event = 'ALARM_START' AS alarm_active,
       CASE WHEN a.event = 'ALARM_START' THEN a.ts END AS alarm_since
FROM rooms r
LEFT JOIN LATERAL (
    SELECT event, ts FROM events e
    WHERE e.device_id = r.device_id AND e.event IN ('ALARM_START', 'ALARM_STOP')
    ORDER BY ts DESC LIMIT 1
) a ON true
ORDER BY r.room_number
"""


def room_status():
    now = datetime.now().astimezone()
    cutoff = now - timedelta(minutes=PRESENCE_MINUTES)
    rooms = []
    for r in query(ROOMS_SQL):
        if r["alarm_active"]:
            status = "alarm"
        elif r["last_activity"] and r["last_activity"] >= cutoff:
            status = "inde"
        else:
            status = "ude"
        stamp = r["alarm_since"] if status == "alarm" else (r["last_activity"] or r["last_seen"])
        rooms.append({
            "room": r["room_number"],
            "resident": r["resident_name"],
            "floor": r["floor"],
            "status": status,
            "since": stamp.isoformat() if stamp else None,
        })
    return rooms


@app.route("/")
def index():
    return render_template("index.html", presence_minutes=PRESENCE_MINUTES)


@app.route("/api/rooms")
def api_rooms():
    return jsonify(rooms=room_status(), server_time=datetime.now().astimezone().isoformat())


# ---------- Faldlog som CSV ----------
FALLS_SQL = """
SELECT r.room_number, r.resident_name, r.floor,
       s.ts AS started, stop.ts AS stopped,
       stop.data->>'annulleret_af' AS cancelled_by
FROM events s
JOIN rooms r ON r.device_id = s.device_id
LEFT JOIN LATERAL (
    SELECT ts, data FROM events e
    WHERE e.event = 'ALARM_STOP' AND e.device_id = s.device_id AND e.ts >= s.ts
    ORDER BY ts LIMIT 1
) stop ON true
WHERE s.event = 'ALARM_START' AND s.ts >= %s AND s.ts < %s
ORDER BY s.ts
"""


def parse_day(value, default):
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except ValueError:
        abort(400, "Ugyldig dato - brug formatet ÅÅÅÅ-MM-DD")


def wristband(cancelled_by):
    # "CANCEL:10" -> "Armbånd 10"
    if cancelled_by and ":" in cancelled_by:
        return "Armbånd " + cancelled_by.split(":", 1)[1]
    return cancelled_by or ""


@app.route("/export/falls.csv")
def export_falls():
    today = date.today()
    first = parse_day(request.args.get("from"), today - timedelta(days=30))
    last = parse_day(request.args.get("to"), today)
    tz = datetime.now().astimezone().tzinfo
    start = datetime.combine(first, time.min, tz)
    end = datetime.combine(last + timedelta(days=1), time.min, tz)  # "til" er inklusiv

    buf = io.StringIO()
    buf.write("﻿")  # BOM, så Excel viser æ/ø/å korrekt
    w = csv.writer(buf, delimiter=";")  # semikolon = dansk Excel
    w.writerow(["Værelse", "Beboer", "Etage", "Fald registreret", "Alarm stoppet",
                "Responstid (min)", "Annulleret af"])
    for f in query(FALLS_SQL, (start, end)):
        started, stopped = f["started"].astimezone(tz), f["stopped"]
        if stopped:
            stopped = stopped.astimezone(tz)
            minutes = f"{(stopped - started).total_seconds() / 60:.1f}".replace(".", ",")
        w.writerow([
            f["room_number"], f["resident_name"], f["floor"],
            started.strftime("%Y-%m-%d %H:%M:%S"),
            stopped.strftime("%Y-%m-%d %H:%M:%S") if stopped else "Stadig aktiv",
            minutes if stopped else "",
            wristband(f["cancelled_by"]),
        ])

    filename = f"faldlog_{first}_{last}.csv"
    return Response(buf.getvalue(), content_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


if __name__ == "__main__":
    # Kun til udvikling. Brug gunicorn/waitress i drift (se toppen af filen).
    app.run(host="0.0.0.0", port=5000, debug=False)
