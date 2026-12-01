from machine import SPI, Pin
from time import sleep, ticks_ms, ticks_diff
import json
import micropython_rfm9x

# --- Indstillinger ---
FREQ_MHZ = 868.0
MY_ID = 1             # serverens id
BROADCAST = 255       # 255 = sendes til alle armbånd
ALARM_INTERVAL = 1000 # ms mellem hver ALARM
HOJTALER_ID = 20      # id på højttaler-enheden (AE2)

# --- Hardware ---
spi = SPI(2, baudrate=1000000, polarity=0, phase=0,
          sck=Pin(18), mosi=Pin(23), miso=Pin(19))
cs = Pin(5, Pin.OUT, value=1)
rst = Pin(14, Pin.OUT, value=1)

radio = micropython_rfm9x.RFM9x(spi, cs, rst, FREQ_MHZ)
radio.node = MY_ID
radio.enable_crc = True
radio.ack_wait = 500             # venter lidt længere, fordi AE2 læser radioen fra en tråd
radio.destination = HOJTALER_ID  # send_with_ack() går til AE2, broadcasts sætter selv 255
radio.ack_retries = 5            # giver op efter ca. 7 sek. hvis AE2 ikke svarer
radio.listen()

alarm_active = False
last_alarm = 0
alarm_kilde = HOJTALER_ID   # id på den enhed der startede alarmen


def send_alarm():
    radio.send(b"ALARM", keep_listening=True, destination=BROADCAST)


def stop_all_wristbands():
    # Vi sender 3 gange, fordi broadcasts ikke bliver kvitteret
    for _ in range(3):
        radio.send(b"CANCEL_ALL", keep_listening=True, destination=BROADCAST)
        sleep(0.2)


def notify_hojtaler(enhed_id):
    # Siger til den AE2 der startede alarmen at den er annulleret.
    # Den skal kvitteres, så vi prøver igen hvis den ikke kommer frem
    radio.destination = enhed_id
    if radio.send_with_ack(b"CANCELLED"):
        print("Højttaler underrettet")
    else:
        print("Ingen ACK fra højttaler")


def check_radio():
    # Læser og kvitterer en pakke hvis der er en. Ellers None
    if not radio.rx_done():
        return None
    return radio.receive(with_ack=True, timeout=0)


def log(event, data=""):
    # Sender en hændelse som én JSON-linje over USB til PC'en (serial_to_db.py)
    print(json.dumps({"event": event, "data": data}))


def parse_status(tekst):
    # Laver 'movement=1,noise=0,...' om til {"movement": 1, "noise": 0, ...}
    data = {}
    for del_ in tekst.split(","):
        if "=" in del_:
            navn, vaerdi = del_.split("=", 1)
            try:
                data[navn] = int(vaerdi)
            except ValueError:
                data[navn] = vaerdi
    return data



print("Server klar.")

while True:
    packet = check_radio()   # læs og kvittér altid, også når der ikke er alarm
    status = packet is not None and packet.startswith(b"STATUS:")
    fald = packet is not None and packet.startswith(b"FALD")
    cancelled = packet is not None and packet.startswith(b"CANCEL")
    if status:
        # Andre sensorhændelser fra AE2. De logges, men starter aldrig en alarm
        log("STATUS", parse_status(packet[7:].decode()))   # indeholder "id"
    elif fald:
        # "FALD:id=20" -> {"id": 20}
        fald_data = parse_status(packet[5:].decode())
        log("FALD", fald_data)
    elif packet is not None:
        log("PAKKE", packet.decode())
    if cancelled:
        print("Annulleret af:", packet.decode())

    # Alarmen starter når AE2 sender FALD
    if fald and not alarm_active:
        alarm_kilde = fald_data.get("id", HOJTALER_ID)   # hvilket rum alarmen kommer fra
        print("FALD modtaget fra enhed", alarm_kilde, "- alarm startet")
        log("ALARM_START", {"id": alarm_kilde})
        alarm_active = True
        send_alarm()
        last_alarm = ticks_ms()
    elif alarm_active:
        # Et armbånd har annulleret, så vi stopper alarmen
        if cancelled:
            alarm_active = False
            log("ALARM_STOP", {"id": alarm_kilde, "annulleret_af": packet.decode()})
            stop_all_wristbands()
            notify_hojtaler(alarm_kilde)
        # Ellers sender vi ALARM igen hvert sekund
        elif ticks_diff(ticks_ms(), last_alarm) >= ALARM_INTERVAL:
            send_alarm()
            last_alarm = ticks_ms()

    sleep(0.005)
