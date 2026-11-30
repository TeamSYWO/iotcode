"""Altiden Plejecenter - værelses- og tryghedsoversigt (Flask).

Siderne bygges færdige i Python og sendes som ren HTML (ingen JavaScript).

Start (udvikling):   python app.py
Start (Ubuntu):      gunicorn -w 2 -b 0.0.0.0:5000 app:app
Start (Windows):     waitress-serve --listen=0.0.0.0:5000 app:app

Forbindelsen sættes med miljøvariablen DATABASE_URL, fx
    postgresql://dashboard:skift-mig@localhost:5432/plejecenter
"""
import csv
import io
import os
import re
from datetime import date, datetime, time, timedelta

import psycopg
from psycopg.rows import dict_row
from flask import Flask, Response, abort, jsonify, render_template, request

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://dashboard:skift-mig@localhost:5432/plejecenter"
)
# Bevægelse eller lyd inden for så mange minutter => "På værelset"
PRESENCE_MINUTES = 30
# Oversigten genindlæser sig selv så mange sekunder
REFRESH_SECONDS = 10

app = Flask(__name__)


def query(sql, params=None):
    """Kører en SQL-forespørgsel og returnerer rækkerne som en liste af dicts."""
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(sql, params).fetchall()


def time_ago(ts):
    """Gør et tidspunkt til tekst som 'For 5 min siden'."""
    if ts is None:
        return "Ingen aktivitet"
    minutes = int((datetime.now().astimezone() - ts).total_seconds() // 60)
    if minutes < 1:
        return "Lige nu"
    if minutes < 60:
        return f"For {minutes} min siden"
    hours = minutes // 60
    if hours < 24:
        return f"For {hours} time siden" if hours == 1 else f"For {hours} timer siden"
    days = hours // 24
    return f"For {days} dag siden" if days == 1 else f"For {days} dage siden"


# ---------- Oversigt over værelser ----------

# For hvert værelse: seneste bevægelse/lyd, seneste alarmstart og seneste alarmstop.
ROOMS_SQL = """
SELECT r.room_number, r.resident_name, r.floor,
       (SELECT max(e.ts) FROM events e
         WHERE e.device_id = r.device_id AND e.event = 'STATUS'
           AND (e.data->>'movement' = '1' OR e.data->>'noise' = '1')) AS last_activity,
       (SELECT max(e.ts) FROM events e
         WHERE e.device_id = r.device_id AND e.event = 'ALARM_START') AS last_alarm_start,
       (SELECT max(e.ts) FROM events e
         WHERE e.device_id = r.device_id AND e.event = 'ALARM_STOP') AS last_alarm_stop
FROM rooms r
ORDER BY r.room_number
"""


def get_rooms():
    """Henter alle værelser og regner deres status ud: 'alarm', 'inde' eller 'ude'."""
    cutoff = datetime.now().astimezone() - timedelta(minutes=PRESENCE_MINUTES)
    rooms = []
    for r in query(ROOMS_SQL):
        start = r["last_alarm_start"]
        stop = r["last_alarm_stop"]
        activity = r["last_activity"]

        # Aktiv alarm: der er startet en alarm, og den er ikke stoppet bagefter
        if start is not None and (stop is None or start > stop):
            status = "alarm"
            when = time_ago(start) + " (Fald registreret)"
        elif activity is not None and activity >= cutoff:
            status = "inde"
            when = time_ago(activity)
        else:
            status = "ude"
            when = time_ago(activity)

        rooms.append({
            "room": r["room_number"],
            "resident": r["resident_name"],
            "floor": r["floor"],
            "status": status,
            "when": when,
        })
    return rooms


@app.route("/")
def index():
    # Filtre kommer fra adressen, fx /?status=alarm&floor=Stuen
    status_filter = request.args.get("status", "")
    floor_filter = request.args.get("floor", "")

    all_rooms = get_rooms()
    floors = sorted({r["floor"] for r in all_rooms})

    # Først etage-filter, så tælles der, og til sidst status-filter
    rooms = [r for r in all_rooms if floor_filter == "" or r["floor"] == floor_filter]
    counts = {
        "total": len(rooms),
        "alarm": len([r for r in rooms if r["status"] == "alarm"]),
        "inde": len([r for r in rooms if r["status"] == "inde"]),
        "ude": len([r for r in rooms if r["status"] == "ude"]),
    }
    if status_filter != "":
        rooms = [r for r in rooms if r["status"] == status_filter]

    # Alarmer vises først
    rooms.sort(key=lambda r: r["status"] != "alarm")

    # Banneret viser alle aktive alarmer, uanset filter
    alarms = [r for r in all_rooms if r["status"] == "alarm"]

    return render_template(
        "index.html",
        rooms=rooms, alarms=alarms, counts=counts, floors=floors,
        status_filter=status_filter, floor_filter=floor_filter,
        presence_minutes=PRESENCE_MINUTES, refresh_seconds=REFRESH_SECONDS,
    )


@app.route("/api/rooms")
def api_rooms():
    """Samme data som JSON, til andre programmer (fx et Python-script med requests)."""
    return jsonify(rooms=get_rooms())


# ---------- Faldlog ----------

# Hver ALARM_START er et fald. Alarmen stoppes af den første ALARM_STOP bagefter
# fra samme enhed.
FALLS_SQL = """
SELECT r.room_number, r.resident_name, r.floor,
       s.ts AS started,
       (SELECT e.ts FROM events e
         WHERE e.event = 'ALARM_STOP' AND e.device_id = s.device_id AND e.ts >= s.ts
         ORDER BY e.ts LIMIT 1) AS stopped,
       (SELECT e.data->>'annulleret_af' FROM events e
         WHERE e.event = 'ALARM_STOP' AND e.device_id = s.device_id AND e.ts >= s.ts
         ORDER BY e.ts LIMIT 1) AS cancelled_by
FROM events s
JOIN rooms r ON r.device_id = s.device_id
WHERE s.event = 'ALARM_START' AND s.ts >= %s AND s.ts < %s
ORDER BY s.ts DESC
"""


def get_falls(first_day, last_day):
    """Henter alle fald fra og med first_day til og med last_day."""
    tz = datetime.now().astimezone().tzinfo
    start = datetime.combine(first_day, time.min, tz)
    end = datetime.combine(last_day + timedelta(days=1), time.min, tz)

    falls = []
    for f in query(FALLS_SQL, (start, end)):
        started = f["started"].astimezone(tz)
        stopped = f["stopped"]
        if stopped is None:
            stopped_text = "Stadig aktiv"
            minutes_text = ""
        else:
            stopped = stopped.astimezone(tz)
            stopped_text = stopped.strftime("%Y-%m-%d %H:%M:%S")
            minutes = (stopped - started).total_seconds() / 60
            minutes_text = f"{minutes:.1f}".replace(".", ",")  # dansk komma

        # "CANCEL:10" -> "Armbånd 10". \d+ = et eller flere cifre, ( ) gemmer dem
        cancelled_by = f["cancelled_by"] or ""
        match = re.fullmatch(r"CANCEL:(\d+)", cancelled_by)
        if match:
            cancelled_by = "Armbånd " + match.group(1)

        falls.append({
            "room": f["room_number"],
            "resident": f["resident_name"],
            "floor": f["floor"],
            "started": started.strftime("%Y-%m-%d %H:%M:%S"),
            "stopped": stopped_text,
            "minutes": minutes_text,
            "cancelled_by": cancelled_by,
        })
    return falls


def read_dates():
    """Læser ?from=...&to=... fra adressen. Standard er de sidste 30 dage."""
    today = date.today()
    try:
        first = date.fromisoformat(request.args.get("from") or str(today - timedelta(days=30)))
        last = date.fromisoformat(request.args.get("to") or str(today))
    except ValueError:
        abort(400, "Ugyldig dato - brug formatet ÅÅÅÅ-MM-DD")
    return first, last


@app.route("/faldlog")
def fall_log():
    first, last = read_dates()
    return render_template("faldlog.html", falls=get_falls(first, last), first=first, last=last)


@app.route("/faldlog.csv")
def fall_log_csv():
    first, last = read_dates()

    output = io.StringIO()
    output.write("﻿")  # BOM, så Excel viser æ/ø/å korrekt
    writer = csv.writer(output, delimiter=";")  # semikolon = dansk Excel
    writer.writerow(["Værelse", "Beboer", "Etage", "Fald registreret", "Alarm stoppet",
                     "Responstid (min)", "Annulleret af"])
    for f in get_falls(first, last):
        writer.writerow([f["room"], f["resident"], f["floor"], f["started"],
                         f["stopped"], f["minutes"], f["cancelled_by"]])

    filename = f"faldlog_{first}_{last}.csv"
    return Response(output.getvalue(), content_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@app.route("/api/falls")
def api_falls():
    """Faldloggen som JSON, til andre programmer. Samme ?from=...&to=... som /faldlog."""
    first, last = read_dates()
    return jsonify(first=str(first), last=str(last), falls=get_falls(first, last))


if __name__ == "__main__":
    # Kun til udvikling. Brug gunicorn/waitress i drift (se toppen af filen).
    app.run(host="0.0.0.0", port=5000)
