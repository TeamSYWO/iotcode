# Altiden Plejecenter – dashboard (Flask + PostgreSQL)

```
ESP32 alarmcentral ──USB──► serial_to_db.py ──► PostgreSQL ◄── app.py (Flask) ◄── browsere på LAN
```

| Fil | Hvad |
|---|---|
| `schema.sql` | Tabellerne `rooms` (værelse ↔ sensorsæt-id) og `events` (alle JSON-hændelser) |
| `serial_to_db.py` | Som `Ubuntu JSON GetData.py`, men gemmer i databasen |
| `app.py` | Web-appen: `/` oversigt, `/faldlog` faldlog, `/faldlog.csv` download, `/api/rooms` og `/api/falls` JSON |
| `api_test.py` | Henter data fra API'et med `requests` fra en anden PC (accepttest) |
| `templates/` | HTML-skabeloner (Jinja). `base.html` er topbjælken, de andre sider bygger videre på den |
| `templates/style.css` | Udseendet. Sættes direkte ind i hver side med `{% include %}`. Der er ingen JavaScript |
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

## Sådan virker siderne (uden JavaScript)

1. Browseren beder om fx `/?status=alarm&floor=Stuen`.
2. Flask kører `index()` i `app.py`: henter data fra PostgreSQL, filtrerer og tæller i Python.
3. `render_template()` fylder tallene ind i `templates/index.html` og sender færdig HTML tilbage.
4. `<meta http-equiv="refresh" content="10">` får browseren til at hente siden igen hvert 10. sekund.
5. Filtrene er almindelige links, og faldloggen er en almindelig formular, der sender datoerne i adressen.
6. CSS'en hentes ikke som en separat fil. `base.html` indsætter `style.css` i et `<style>`-tag med
   `{% include "style.css" %}`, så siden aldrig vises uden styling, mens den genindlæses.

**VS Code:** Editoren kender ikke Jinja og viser fejl ved `{% ... %}` i HTML-filerne. Koden virker i Flask.
Installér udvidelsen *Better Jinja* og tilføj i `.vscode/settings.json`:

```json
{ "files.associations": { "**/templates/*.html": "jinja-html" } }
```

## Logik

- **Faldalarm**: seneste `ALARM_START`/`ALARM_STOP` for sensorsættet er en `ALARM_START`.
- **På værelset**: `STATUS` med bevægelse eller lyd inden for `PRESENCE_MINUTES` (standard 30).
- **Faldlog (CSV)**: hver `ALARM_START` parret med næste `ALARM_STOP` → tidspunkt, responstid og hvilket armbånd der annullerede. Semikolon + BOM, så den åbner korrekt i dansk Excel.
