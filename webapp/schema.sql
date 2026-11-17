-- Database-skema til Altiden Plejecenter dashboard
-- Kør:  psql -U postgres -d plejecenter -f schema.sql

-- Et værelse pr. sensorsæt. device_id = MY_ID i "AE2 (Højtaler+Reciever).py"
CREATE TABLE IF NOT EXISTS rooms (
    room_number   TEXT PRIMARY KEY,          -- fx '101'
    resident_name TEXT NOT NULL,
    floor         TEXT NOT NULL,             -- fx 'Stuen', '1. Sal'
    device_id     INTEGER UNIQUE             -- sensorsættets LoRa-id (20, 21, ...)
);

-- Alle hændelser fra alarmcentralen (samme JSON som log.json)
CREATE TABLE IF NOT EXISTS events (
    id         BIGSERIAL PRIMARY KEY,
    ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
    event      TEXT NOT NULL,                -- STATUS, FALD, ALARM_START, ALARM_STOP, PAKKE ...
    device_id  INTEGER,                      -- trukket ud af data->'id' ved indsættelse
    data       JSONB
);

CREATE INDEX IF NOT EXISTS events_device_ts ON events (device_id, ts DESC);
CREATE INDEX IF NOT EXISTS events_event_ts  ON events (event, ts);

-- Skrivebeskyttet bruger til web-appen (anbefalet). Skift adgangskoden!
-- CREATE ROLE dashboard LOGIN PASSWORD 'skift-mig';
-- GRANT SELECT ON rooms, events TO dashboard;
--
-- Bruger til loggeren, som skriver hændelser:
-- CREATE ROLE logger LOGIN PASSWORD 'skift-mig-ogsaa';
-- GRANT SELECT ON rooms TO logger;
-- GRANT INSERT ON events TO logger;
-- GRANT USAGE ON SEQUENCE events_id_seq TO logger;
