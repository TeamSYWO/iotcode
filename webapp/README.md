# Altiden Plejecenter – dashboard (Flask + PostgreSQL)

```
ESP32 alarmcentral ──USB──► serial_to_db.py ──► PostgreSQL ◄── app.py (Flask) ◄── browsere på LAN
```

| Fil | Hvad |
|---|---|
| `schema.sql` | Tabellerne `rooms` (værelse ↔ sensorsæt-id) og `events` (alle JSON-hændelser) |
| `serial_to_db.py` | Som `Ubuntu JSON GetData.py`, men gemmer i databasen |
| `app.py` | Web-appen: `/` dashboard, `/api/rooms` JSON, `/export/falls.csv` faldlog |
| `seed_demo.py` | Demo-data (12 værelser fra skitsen). Kun til test |

## Opsætning (Ubuntu)

```bash
sudo apt install postgresql python3-venv
sudo -u postgres createdb plejecenter
sudo -u postgres psql -d plejecenter -f schema.sql
# opret brugerne 'dashboard' (læse) og 'logger' (skrive) - se bunden af schema.sql

python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
```

Indsæt jeres værelser (device_id = `MY_ID` i højttaler-enheden):

```sql
INSERT INTO rooms VALUES ('101', 'Anna Hansen', 'Stuen', 20);
```

Start logger og web-app:

```bash
export DATABASE_URL=postgresql://logger:...@localhost/plejecenter
python serial_to_db.py

export DATABASE_URL=postgresql://dashboard:...@localhost/plejecenter
gunicorn -w 2 -b 0.0.0.0:5000 app:app
sudo ufw allow from 192.168.0.0/16 to any port 5000   # kun LAN
```

Åbn `http://<serverens-ip>:5000` fra en anden maskine på netværket.
På Windows: `waitress-serve --listen=0.0.0.0:5000 app:app`.

## Logik

- **Faldalarm**: seneste `ALARM_START`/`ALARM_STOP` for sensorsættet er en `ALARM_START`.
- **På værelset**: `STATUS` med bevægelse eller lyd inden for `PRESENCE_MINUTES` (standard 30).
- **Faldlog (CSV)**: hver `ALARM_START` parret med næste `ALARM_STOP` → tidspunkt, responstid og hvilket armbånd der annullerede. Semikolon + BOM, så den åbner korrekt i dansk Excel.
- **Simulér Faldalarm** er kun visuel i browseren og skriver intet i databasen.
