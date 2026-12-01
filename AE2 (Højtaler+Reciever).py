from machine import Pin, ADC, SPI
from time import sleep_ms, ticks_ms, ticks_diff
import os
import _thread
import network
import espnow
import micropython_rfm9x

VINDUE_MS = 10000      # hvor længe en hændelse tæller med (10 sek.)
FSR_TAERSKEL = 500     # over denne værdi tæller det som et tryk

# --- LoRa-indstillinger ---
FREQ_MHZ = 868.0
MY_ID = 20             # skal være unikt for hvert rum (1 = server, 10-14 = armbånd)
                       # sendes med i alle pakker, så serveren ved hvor de kommer fra
SERVER_ID = 1          # serverens id

# --- Hvornår skete hver hændelse sidst (None = aldrig) ---
sidste_bevaegelse = None
sidste_lyd = None
sidste_fsr = None
sidste_fald = None
sidste_stod = None
fsr_aktiv = False      # True mens FSR'en er trykket ned. Så sendes der intet til serveren
fald_afventer = False  # sættes af ESP-NOW-tråden, LoRa-tråden sender det
status_afventer = None # status-beskeden fra hovedløkken, LoRa-tråden sender den

def inden_for_vindue(t):
    # True hvis hændelsen skete inden for de sidste VINDUE_MS
    return t is not None and ticks_diff(ticks_ms(), t) < VINDUE_MS

# --- Del 1: højttaler ---
play_e = Pin(25, Pin.OUT, value=0)

def afspil():
    # Afspiller lyden når serveren siger at alarmen er annulleret
    play_e.value(1)
    sleep_ms(100)
    play_e.value(0)

# --- Del 2: FSR-sensor (læses i LoRa-tråden) ---
fsr = ADC(Pin(34))
fsr.atten(ADC.ATTN_11DB)

# --- Del 3: ESP-NOW (modtager fra SE1 og SE2) ---
sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.disconnect()
sta.config(channel=6)
sta.config(pm=sta.PM_NONE)

e = espnow.ESPNow()
e.active(True)

def espnow_loop():
    global sidste_bevaegelse, sidste_lyd, sidste_fald, sidste_stod, fald_afventer
    while True:
        _, msg = e.recv()   # recv() giver (afsender, besked), vi skal kun bruge beskeden
        if msg:
            tekst = msg.decode().strip()
            print("modtaget", tekst)
            if tekst == "movement":
                sidste_bevaegelse = ticks_ms()
            elif tekst == "noise":
                sidste_lyd = ticks_ms()
            elif tekst == "fald":
                sidste_fald = ticks_ms()
                fald_afventer = True   # LoRa-tråden (del 4) sender det til serveren
            elif tekst == "stod":
                sidste_stod = ticks_ms()

# --- Del 4: LoRa (sender til serveren og modtager svar) ---
# Samme pins som på server og armbånd. De bruges ikke andre steder i filen.
spi = SPI(2, baudrate=1000000, polarity=0, phase=0,
          sck=Pin(18), mosi=Pin(23), miso=Pin(19))
cs = Pin(5, Pin.OUT, value=1)
rst = Pin(14, Pin.OUT, value=1)

radio = micropython_rfm9x.RFM9x(spi, cs, rst, FREQ_MHZ)
radio.node = MY_ID
radio.destination = SERVER_ID   # alt vi sender går til serveren
radio.enable_crc = True         # skal være det samme som på serveren
radio.ack_wait = 300
radio.ack_retries = 2           # max ca. 1,5 sek. pr. besked, så radioen hurtigt er klar igen
# Pakkenummeret starter tilfældigt. Serveren husker det sidste nummer fra os, så hvis vi
# startede på 1 efter en genstart, ville serveren tro et nyt FALD var en dublet og smide
# det væk (den kvitterer dog stadig).
radio.sequence_number = os.urandom(1)[0]
radio.listen()                  # lyt efter beskeder fra serveren

def lora_loop():
    # Det er kun denne tråd der bruger radioen
    global fald_afventer, status_afventer, fsr_aktiv, sidste_fsr
    while True:
        # Er FSR'en trykket ned?
        fsr_aktiv = fsr.read() > FSR_TAERSKEL
        if fsr_aktiv:
            sidste_fsr = ticks_ms()

        # Besked fra serveren (kvitteres automatisk)
        if radio.rx_done():
            pakke = radio.receive(with_ack=True, timeout=0)
            if pakke == b"CANCELLED":
                print("Alarm annulleret - afspiller")
                afspil()

        # Mens FSR'en er trykket sender vi ikke noget. Ventende beskeder smides væk,
        # så der ikke kommer en forsinket alarm eller status når man slipper.
        if fsr_aktiv:
            fald_afventer = False
            status_afventer = None
        elif fald_afventer:
            fald_afventer = False
            print("Sender FALD til serveren...")
            # Prøver igen indtil serveren kvitterer
            while not radio.send_with_ack(("FALD:id=%d" % MY_ID).encode()):
                print("Ingen ACK, prøver igen...")
            print("FALD leveret")
        # Andre hændelser sendes som STATUS, og dem starter serveren ikke alarm på.
        # Vi prøver kun én gang, så et FALD aldrig bliver blokeret.
        elif status_afventer is not None:
            pakke = status_afventer
            status_afventer = None
            if radio.send_with_ack(pakke):
                print("STATUS leveret")
            else:
                print("Ingen ACK på STATUS")
        sleep_ms(20)

# --- Start trådene ---
_thread.start_new_thread(espnow_loop, ())
_thread.stack_size(8192)   # LoRa-driveren skal bruge mere stack end den anden tråd
_thread.start_new_thread(lora_loop, ())


# --- Hovedløkke: samler alle hændelser i én status-besked ---
while True:
    bevaegelse = inden_for_vindue(sidste_bevaegelse)
    lyd = inden_for_vindue(sidste_lyd)
    tryk = inden_for_vindue(sidste_fsr)
    fald = inden_for_vindue(sidste_fald)
    stod = inden_for_vindue(sidste_stod)

    message = "id=%d,movement=%d,noise=%d,fsr=%d,fald=%d,stod=%d" % (MY_ID, bevaegelse, lyd, tryk, fald, stod)
    sidste_fald = None
    sidste_stod = None
    print(message)

    # Vi sender kun når der er sket noget, så LoRa ikke bruger tid på tomme beskeder.
    # Mens FSR'en er trykket sendes intet.
    if fsr_aktiv:
        print("FSR aktiv - status sendes ikke")
    elif bevaegelse or lyd or tryk or fald or stod:
        status_afventer = b"STATUS:" + message.encode()

    sleep_ms(7000)
