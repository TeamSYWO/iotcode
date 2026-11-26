from machine import Pin, ADC, SPI
from time import sleep_ms, ticks_ms, ticks_diff
import time
import os
import _thread
import network
import espnow
import micropython_rfm9x

VINDUE_MS = 10000      # historik: 10 sekunder
FSR_TAERSKEL = 500     # over denne værdi regnes som tryk (tilpas selv)

#---Indstillinger for LoRa ---------------------------------------------
FREQ_MHZ = 868.0
MY_ID = 20             # denne enhed - SKAL være unik for hvert sæt (må ikke være 1 = server eller 10-14 = armbånd)
                       # Sendes med i alle pakker, så serveren kan se hvor data kommer fra
SERVER_ID = 1          # serveren
FALD_PAUSE_MS = 10000  # mindste tid mellem to LoRa-triggere (ekstra "fald" ignoreres)

#---Samlested: tidspunkt for sidste hændelse (None = aldrig) ----------
sidste_bevaegelse = None
sidste_lyd = None
sidste_fsr = None
sidste_fald = None
sidste_stod = None
fsr_aktiv = False      # True mens FSR er trykket ned lige nu - blokerer alt der sendes til serveren
fald_afventer = False  # sættes af ESP-NOW-tråden, tages af LoRa-tråden
status_afventer = None # samlet status (bytes), sættes af hovedløkken, tages af LoRa-tråden

def inden_for_vindue(t):
    return t is not None and ticks_diff(ticks_ms(), t) < VINDUE_MS

#---------- Kode 1: højttaler ----------
play_e = Pin(25, Pin.OUT, value=0)

def afspil():
    """Afspiller lyden. Bruges når serveren melder at alarmen er annulleret."""
    play_e.value(1)
    sleep_ms(100)
    play_e.value(0)

#---------- Kode 2: FSR-sensor ----------
fsr = ADC(Pin(34))
fsr.atten(ADC.ATTN_11DB)

def fsr_loop():
    global sidste_fsr, fsr_aktiv
    while True:
        if fsr.read() > FSR_TAERSKEL:
            fsr_aktiv = True
            sidste_fsr = ticks_ms()
        else:
            fsr_aktiv = False
        sleep_ms(200)

#---------- Kode 3: ESP-NOW ----------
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
        host, msg = e.recv()
        if msg:
            tekst = msg.decode().strip()
            print("modtaget", tekst,)
            if tekst == "movement":
                sidste_bevaegelse = ticks_ms()
            elif tekst == "noise":
                sidste_lyd = ticks_ms()
            elif tekst == "fald":
                sidste_fald = ticks_ms()
                fald_afventer = True   # udløser LoRa-triggeren (Kode 4)
            elif tekst == "stod":
                sidste_stod = ticks_ms()

#---------- Kode 4: LoRa (trigger til serveren + besked tilbage) ----------
# Samme pins som på server og armbånd. De er ikke i brug andre steder i dette script.
spi = SPI(2, baudrate=1000000, polarity=0, phase=0,
          sck=Pin(18), mosi=Pin(23), miso=Pin(19))
cs = Pin(5, Pin.OUT, value=1)
rst = Pin(14, Pin.OUT, value=1)

radio = micropython_rfm9x.RFM9x(spi, cs, rst, FREQ_MHZ)
radio.node = MY_ID
radio.destination = SERVER_ID   # triggeren går til serveren
radio.enable_crc = True         # skal passe til serveren
radio.ack_wait = 300
radio.ack_retries = 2           # højst ca. 1,5 sek. pr. besked, så radioen hurtigt er fri til at kvittere
# Tilfældigt startnummer for pakkerne. Serveren husker det sidste nummer fra os, og efter
# en genstart ville vi ellers starte forfra på 1. Et gensendt FALD med et "gammelt" nummer
# bliver så smidt væk af serveren som en dublet (men kvitteres alligevel!).
radio.sequence_number = os.urandom(1)[0]
radio.listen()                  # lyt efter beskeder fra serveren

ALARM_TIMEOUT_MS = 3000         # serveren sender ALARM hvert sekund; hørt inden for 3 sek. = alarm aktiv

def lora_loop():
    # Kun denne tråd bruger radioen
    global fald_afventer, status_afventer
    sidste_sendt = None
    sidste_alarm = None         # hvornår vi sidst hørte serverens ALARM-broadcast
    while True:
        # Besked fra serveren (kvitteres automatisk)
        if radio.rx_done():
            pakke = radio.receive(with_ack=True, timeout=0)
            if pakke == b"ALARM":
                sidste_alarm = ticks_ms()
            elif pakke == b"CANCEL_ALL":
                sidste_alarm = None
            elif pakke == b"CANCELLED":
                sidste_alarm = None
                print("Alarm annulleret - afspiller")
                afspil()

        # Mens alarmen er aktiv sendes ingen STATUS. Ellers kan vi stå og vente på
        # vores egen ACK, netop når serveren sender CANCELLED - og så kvitterer vi ikke.
        alarm_aktiv = sidste_alarm is not None and ticks_diff(ticks_ms(), sidste_alarm) < ALARM_TIMEOUT_MS

        # Mens FSR er aktiv sendes intet til serveren. Ventende beskeder kasseres,
        # så der ikke kommer en forsinket alarm/status når trykket slippes.
        if fsr_aktiv:
            if fald_afventer or status_afventer is not None:
                print("FSR aktiv - sender ikke")
            fald_afventer = False
            status_afventer = None
        elif fald_afventer:
            fald_afventer = False
            if sidste_sendt is None or ticks_diff(ticks_ms(), sidste_sendt) >= FALD_PAUSE_MS:
                print("Sender FALD til serveren...")
                # Gentages indtil serveren kvitterer - eller FSR bliver aktiv
                leveret = False
                while not fsr_aktiv:
                    if radio.send_with_ack(("FALD:id=%d" % MY_ID).encode()):
                        leveret = True
                        break
                    print("Ingen ACK, prøver igen...")
                if leveret:
                    print("FALD leveret")
                    sidste_sendt = ticks_ms()
                else:
                    print("FSR aktiv - FALD afbrudt")
        # Øvrige hændelser: sendes som STATUS. Serveren starter IKKE alarm på dem.
        # Forsøges kun én gang (ingen uendelig gentagelse), så FALD aldrig blokeres.
        elif status_afventer is not None and alarm_aktiv:
            print("Alarm aktiv - STATUS sendes ikke")
            status_afventer = None
        elif status_afventer is not None:
            pakke = status_afventer
            status_afventer = None
            if radio.send_with_ack(pakke):
                print("STATUS leveret")
            else:
                print("Ingen ACK på STATUS")
        sleep_ms(20)

#---------- Start alle ----------
_thread.start_new_thread(fsr_loop, ())
_thread.start_new_thread(espnow_loop, ())
_thread.stack_size(8192)   # LoRa-driveren kalder dybere end de andre tråde
_thread.start_new_thread(lora_loop, ())


#---------- Den samlede message ----------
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

    # Send kun til serveren når der er sket noget (sparer sendetid på LoRa).
    # Mens FSR er aktiv sendes intet.
    if fsr_aktiv:
        print("FSR aktiv - status sendes ikke")
    elif bevaegelse or lyd or tryk or fald or stod:
        status_afventer = b"STATUS:" + message.encode()

    time.sleep(10)
