"""AE1 - alarmcentralen (server, LoRa-id 1).

Modtager pakker fra AE2 over LoRa og sender hver hændelse som én JSON-linje
over USB til PC'en, hvor serial_to_db.py gemmer dem i databasen.

Når AE2 sender FALD, starter alarmen: vi sender ALARM til alle armbånd
(broadcast til id 255) hvert sekund (ALARM_INTERVAL), indtil et armbånd
sender CANCEL. Så stopper vi armbåndene med CANCEL_ALL og siger til den
AE2 der startede alarmen, at den er annulleret (CANCELLED).
STATUS-pakker bliver kun logget og starter aldrig en alarm.

Radio: 868 MHz med CRC. ack_wait er 500 ms, fordi AE2 læser radioen fra
en tråd, og ack_retries er 5, så vi giver op efter ca. 7 sek.
HOJTALER_ID (20) er AE2's id, som bruges hvis en pakke ikke har et id.
"""
from machine import SPI, Pin
from time import sleep, ticks_ms, ticks_diff
import json
import micropython_rfm9x

FREQ_MHZ = 868.0
MY_ID = 1
BROADCAST = 255
ALARM_INTERVAL = 1000
HOJTALER_ID = 20

spi = SPI(2, baudrate=1000000, polarity=0, phase=0,
          sck=Pin(18), mosi=Pin(23), miso=Pin(19))
cs = Pin(5, Pin.OUT, value=1)
rst = Pin(14, Pin.OUT, value=1)

radio = micropython_rfm9x.RFM9x(spi, cs, rst, FREQ_MHZ)
radio.node = MY_ID
radio.enable_crc = True
radio.ack_wait = 500
radio.destination = HOJTALER_ID
radio.ack_retries = 5
radio.listen()

alarm_active = False
last_alarm = 0
alarm_kilde = HOJTALER_ID


def send_alarm():
    """Sender ALARM til alle armbånd."""
    radio.send(b"ALARM", keep_listening=True, destination=BROADCAST)


def stop_all_wristbands():
    """Sender CANCEL_ALL 3 gange, fordi broadcasts ikke bliver kvitteret."""
    for _ in range(3):
        radio.send(b"CANCEL_ALL", keep_listening=True, destination=BROADCAST)
        sleep(0.2)


def notify_hojtaler(enhed_id):
    """Siger til den AE2 der startede alarmen, at den er annulleret.

    Beskeden skal kvitteres, så radioen prøver igen hvis den ikke kommer frem.
    """
    radio.destination = enhed_id
    if radio.send_with_ack(b"CANCELLED"):
        print("Højttaler underrettet")
    else:
        print("Ingen ACK fra højttaler")


def check_radio():
    """Læser og kvitterer en pakke hvis der er en, ellers None.

    Vi læser og kvitterer altid, også når der ikke er en alarm i gang.
    """
    if not radio.rx_done():
        return None
    return radio.receive(with_ack=True, timeout=0)


def log(event, data=""):
    """Sender en hændelse som én JSON-linje over USB til PC'en (serial_to_db.py)."""
    print(json.dumps({"event": event, "data": data}))


def parse_status(tekst):
    """Laver 'id=20,movement=1,...' om til {"id": 20, "movement": 1, ...}.

    Bruges både til STATUS og til FALD ("FALD:id=20" -> {"id": 20}).
    Alle værdier fra AE2 er tal.
    """
    data = {}
    for del_ in tekst.split(","):
        if "=" in del_:
            navn, vaerdi = del_.split("=", 1)
            data[navn] = int(vaerdi)
    return data



print("Server klar.")

while True:
    """Hovedløkken: læser radioen og styrer alarmen.

    Først finder vi ud af hvad pakken er ud fra hvordan den starter:
    - "STATUS:" logges bare (packet[7:] er teksten efter "STATUS:").
    - "FALD" logges (packet[5:] er teksten efter "FALD:", fx "id=20").
    - "CANCEL" betyder at et armbånd har trykket på knappen.
    "packet is not None" er med, fordi check_radio() giver None når der ikke
    er nogen pakke.

    Derefter:
    - Kommer der FALD og er der ingen alarm, starter vi alarmen og husker
      hvilken AE2 den kom fra (alarm_kilde).
    - Er alarmen i gang og kommer der CANCEL, stopper vi den, siger det til
      alle armbånd og til AE2.
    - Er alarmen i gang uden CANCEL, sender vi ALARM igen, hvis der er gået
      mindst ALARM_INTERVAL ms siden sidst. ticks_diff bruges fordi ticks_ms
      løber rundt og starter forfra.
    """
    packet = check_radio()
    status = packet is not None and packet.startswith(b"STATUS:")
    fald = packet is not None and packet.startswith(b"FALD")
    cancelled = packet is not None and packet.startswith(b"CANCEL")
    if status:
        log("STATUS", parse_status(packet[7:].decode()))
    elif fald:
        fald_data = parse_status(packet[5:].decode())
        log("FALD", fald_data)
    elif packet is not None:
        log("PAKKE", packet.decode())
    if cancelled:
        print("Annulleret af:", packet.decode())

    if fald and not alarm_active:
        alarm_kilde = fald_data.get("id", HOJTALER_ID)
        print("FALD modtaget fra enhed", alarm_kilde, "- alarm startet")
        log("ALARM_START", {"id": alarm_kilde})
        alarm_active = True
        send_alarm()
        last_alarm = ticks_ms()
    elif alarm_active:
        if cancelled:
            alarm_active = False
            log("ALARM_STOP", {"id": alarm_kilde, "annulleret_af": packet.decode()})
            stop_all_wristbands()
            notify_hojtaler(alarm_kilde)
        elif ticks_diff(ticks_ms(), last_alarm) >= ALARM_INTERVAL:
            send_alarm()
            last_alarm = ticks_ms()

    sleep(0.005)
