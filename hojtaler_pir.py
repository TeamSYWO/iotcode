from machine import Pin, ADC
from time import sleep_ms, ticks_ms, ticks_diff
import time
import _thread
import network
import espnow

VINDUE_MS = 10000      # historik: 10 sekunder
FSR_TAERSKEL = 500     # over denne værdi regnes som tryk (tilpas selv)

#---Samlested: tidspunkt for sidste hændelse (None = aldrig) ----------
sidste_bevaegelse = None
sidste_lyd = None
sidste_fsr = None
knap_trykket = False
sidste_fald = Non
sidste_stod = None

def inden_for_vindue(t):
    return t is not None and ticks_diff(ticks_ms(), t) < VINDUE_MS

#---------- Kode 1: knap ----------
play_e = Pin(26, Pin.OUT, value=0)
knap = Pin(33, Pin.IN, Pin.PULL_UP)

def knap_loop():
    global knap_trykket
    while True:
        if knap.value() == 0:
            knap_trykket = True
            play_e.value(1)
            sleep_ms(100)
            play_e.value(0)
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
    global sidste_bevaegelse, sidste_lyd, sidste_fald, sidste_stod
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
            elif tekst == "stod":
                sidste_stod = ticks_ms()

#---------- Start alle ----------
_thread.start_new_thread(knap_loop, ())
_thread.start_new_thread(fsr_loop, ())
_thread.start_new_thread(espnow_loop, ())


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
