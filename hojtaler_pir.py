from machine import Pin, ADC, SPI
from time import sleep_ms, ticks_ms, ticks_diff
import time
import _thread
import network
import espnow
import micropython_rfm9x

VINDUE_MS = 10000      # historik: 10 sekunder
FSR_TAERSKEL = 500     # over denne værdi regnes som tryk (tilpas selv)

#---Indstillinger for LoRa ---------------------------------------------
FREQ_MHZ = 868.0
MY_ID = 20             # denne enhed (må ikke være 1 = server eller 10-14 = armbånd)
SERVER_ID = 1          # serveren
FALD_PAUSE_MS = 10000  # mindste tid mellem to LoRa-triggere (ekstra "fald" ignoreres)

#---Samlested: tidspunkt for sidste hændelse (None = aldrig) ----------
sidste_bevaegelse = None
sidste_lyd = None
sidste_fsr = None
knap_trykket = False
sidste_fald = None
sidste_stod = None
fald_afventer = False  # sættes af ESP-NOW-tråden, tages af LoRa-tråden

def inden_for_vindue(t):
    return t is not None and ticks_diff(ticks_ms(), t) < VINDUE_MS

#---------- Kode 1: knap ----------
play_e = Pin(26, Pin.OUT, value=0)
knap = Pin(33, Pin.IN, Pin.PULL_UP)

afspil_laas = _thread.allocate_lock()   # så knap og LoRa ikke afspiller samtidig

def afspil():
    """Selve knap-handlingen. Bruges både af knappen og af LoRa-beskeden."""
    global knap_trykket
    with afspil_laas:
        knap_trykket = True
        play_e.value(1)
        sleep_ms(100)
        play_e.value(0)

def knap_loop():
    while True:
        if knap.value() == 0:
            afspil()
            while knap.value() == 0:
                sleep_ms(10)
            sleep_ms(300)
        sleep_ms(10)

#---------- Kode 2: FSR-sensor ----------
fsr = ADC(Pin(34))
fsr.atten(ADC.ATTN_11DB)

def fsr_loop():
    global sidste_fsr
    while True:
        if fsr.read() > FSR_TAERSKEL:
            sidste_fsr = ticks_ms()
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
radio.listen()                  # lyt efter beskeder fra serveren

def lora_loop():
    # Kun denne tråd bruger radioen
    global fald_afventer
    sidste_sendt = None
    while True:
        # Besked fra serveren (kvitteres automatisk). Broadcasts (ALARM osv.) ignoreres.
        if radio.rx_done():
            pakke = radio.receive(with_ack=True, timeout=0)
            if pakke == b"CANCELLED":
                print("Alarm annulleret - afspiller")
                afspil()
        if fald_afventer:
            fald_afventer = False
            if sidste_sendt is None or ticks_diff(ticks_ms(), sidste_sendt) >= FALD_PAUSE_MS:
                print("Sender FALD til serveren...")
                # Gentages indtil serveren kvitterer (som annullering fra armbåndet)
                while not radio.send_with_ack(b"FALD"):
                    print("Ingen ACK, prøver igen...")
                print("FALD leveret")
                sidste_sendt = ticks_ms()
        sleep_ms(20)

#---------- Start alle ----------
_thread.start_new_thread(knap_loop, ())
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

    message = "movement=%d,noise=%d,fsr=%d,fald=%d,stod=%d" % (bevaegelse, lyd, tryk, fald, stod)
    sidste_fald = None
    sidste_stod = None
    print(message)

    time.sleep(10)
