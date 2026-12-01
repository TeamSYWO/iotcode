"""AE2 - rummets samleenhed med højttaler og FSR (LoRa-id 20).

Modtager "movement", "noise", "fald" og "stod" fra SE1 og SE2 over ESP-NOW
(kanal 6) og sender dem videre til serveren (AE1) over LoRa.
MY_ID skal være unikt for hvert rum (1 = server, 10-14 = armbånd), og det
sendes med i alle pakker, så serveren ved hvor de kommer fra.

Programmet kører i tre dele:
- espnow_loop (tråd): gemmer hvornår hver hændelse sidst skete.
- lora_loop (tråd): læser FSR'en, sender FALD og STATUS og lytter efter
  CANCELLED. Det er kun denne tråd der bruger radioen.
- hovedløkken: samler alle hændelser fra de sidste 10 sek. (VINDUE_MS) til
  én STATUS-besked hvert 7. sek., men kun hvis der er sket noget.

Mens FSR'en er trykket ned (over FSR_TAERSKEL) sendes der intet til serveren.
LoRa-tråden starter med stack_size(8192), fordi driveren skal bruge mere stack.

Pakkenummeret (sequence_number) starter tilfældigt. Serveren husker det sidste
nummer fra os, så hvis vi startede på 1 efter en genstart, ville serveren tro
at et nyt FALD var en dublet og smide det væk.
"""
from machine import Pin, ADC, SPI
from time import sleep_ms, ticks_ms, ticks_diff
import os
import _thread
import network
import espnow
import micropython_rfm9x

VINDUE_MS = 10000
FSR_TAERSKEL = 500

FREQ_MHZ = 868.0
MY_ID = 20
SERVER_ID = 1

sidste_bevaegelse = None
sidste_lyd = None
sidste_fsr = None
sidste_fald = None
sidste_stod = None
fsr_aktiv = False
fald_afventer = False
status_afventer = None

def inden_for_vindue(t):
    """True hvis tidspunktet t ligger inden for de sidste VINDUE_MS."""
    return t is not None and ticks_diff(ticks_ms(), t) < VINDUE_MS

play_e = Pin(25, Pin.OUT, value=0)

def afspil():
    """Afspiller lyden når serveren siger at alarmen er annulleret."""
    play_e.value(1)
    sleep_ms(100)
    play_e.value(0)

fsr = ADC(Pin(34))
fsr.atten(ADC.ATTN_11DB)

sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.disconnect()
sta.config(channel=6)
sta.config(pm=sta.PM_NONE)

e = espnow.ESPNow()
e.active(True)

def espnow_loop():
    """Tager imod beskeder fra SE1 og SE2 og gemmer hvornår de kom.

    recv() giver (afsender, besked), og vi skal kun bruge beskeden.
    Ved "fald" sættes fald_afventer, så lora_loop sender det til serveren.
    """
    global sidste_bevaegelse, sidste_lyd, sidste_fald, sidste_stod, fald_afventer
    while True:
        """Venter på en besked og gemmer tidspunktet for den slags hændelse.

        e.recv() venter til der kommer noget. "fald" sætter også fald_afventer,
        så lora_loop ved at den skal sende FALD til serveren.
        """
        _, msg = e.recv()
        if msg:
            tekst = msg.decode().strip()
            print("modtaget", tekst)
            if tekst == "movement":
                sidste_bevaegelse = ticks_ms()
            elif tekst == "noise":
                sidste_lyd = ticks_ms()
            elif tekst == "fald":
                sidste_fald = ticks_ms()
                fald_afventer = True
            elif tekst == "stod":
                sidste_stod = ticks_ms()

spi = SPI(2, baudrate=1000000, polarity=0, phase=0,
          sck=Pin(18), mosi=Pin(23), miso=Pin(19))
cs = Pin(5, Pin.OUT, value=1)
rst = Pin(14, Pin.OUT, value=1)

radio = micropython_rfm9x.RFM9x(spi, cs, rst, FREQ_MHZ)
radio.node = MY_ID
radio.destination = SERVER_ID
radio.enable_crc = True
radio.ack_wait = 300
radio.ack_retries = 2
radio.sequence_number = os.urandom(1)[0]
radio.listen()

def lora_loop():
    """Den eneste tråd der bruger radioen.

    Læser FSR'en, afspiller lyden når serveren sender CANCELLED, og sender
    ventende beskeder til serveren:
    - Mens FSR'en er trykket, smides ventende beskeder væk, så der ikke
      kommer en forsinket alarm eller status når man slipper.
    - FALD sendes igen og igen, indtil serveren kvitterer.
    - STATUS prøves kun én gang, så et FALD aldrig bliver blokeret.
    """
    global fald_afventer, status_afventer, fsr_aktiv, sidste_fsr
    while True:
        """Kører hvert 20. ms.

        1. FSR'en tæller som trykket når værdien er over FSR_TAERSKEL.
        2. Ligger der en pakke fra serveren, og er det CANCELLED, afspilles lyden.
        3. Så vælges højst én ting at gøre, i den her rækkefølge:
           - FSR trykket: smid ventende FALD og STATUS væk.
           - Ventende FALD: send det igen og igen indtil serveren kvitterer.
           - Ventende STATUS: send den én gang.
        Rækkefølgen betyder at FSR'en altid vinder, og at FALD kommer før STATUS.
        """
        fsr_aktiv = fsr.read() > FSR_TAERSKEL
        if fsr_aktiv:
            sidste_fsr = ticks_ms()

        if radio.rx_done():
            pakke = radio.receive(with_ack=True, timeout=0)
            if pakke == b"CANCELLED":
                print("Alarm annulleret - afspiller")
                afspil()

        if fsr_aktiv:
            fald_afventer = False
            status_afventer = None
        elif fald_afventer:
            fald_afventer = False
            print("Sender FALD til serveren...")
            while not radio.send_with_ack(("FALD:id=%d" % MY_ID).encode()):
                print("Ingen ACK, prøver igen...")
            print("FALD leveret")
        elif status_afventer is not None:
            pakke = status_afventer
            status_afventer = None
            if radio.send_with_ack(pakke):
                print("STATUS leveret")
            else:
                print("Ingen ACK på STATUS")
        sleep_ms(20)

_thread.start_new_thread(espnow_loop, ())
_thread.stack_size(8192)
_thread.start_new_thread(lora_loop, ())


while True:
    """Laver en STATUS-besked hvert 7. sekund.

    For hver hændelse tjekker inden_for_vindue() om den skete inden for de
    sidste 10 sek. True/False bliver til 1/0 i beskeden med %d.
    fald og stod nulstilles bagefter, så de kun kommer med i én besked.
    Beskeden sendes kun hvis mindst én værdi er 1, og FSR'en ikke er trykket.
    """
    bevaegelse = inden_for_vindue(sidste_bevaegelse)
    lyd = inden_for_vindue(sidste_lyd)
    tryk = inden_for_vindue(sidste_fsr)
    fald = inden_for_vindue(sidste_fald)
    stod = inden_for_vindue(sidste_stod)

    message = "id=%d,movement=%d,noise=%d,fsr=%d,fald=%d,stod=%d" % (MY_ID, bevaegelse, lyd, tryk, fald, stod)
    sidste_fald = None
    sidste_stod = None
    print(message)

    if fsr_aktiv:
        print("FSR aktiv - status sendes ikke")
    elif bevaegelse or lyd or tryk or fald or stod:
        status_afventer = b"STATUS:" + message.encode()

    sleep_ms(7000)
