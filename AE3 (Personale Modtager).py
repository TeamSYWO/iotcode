"""AE3 - personalets armbånd (LoRa-id 10-14).

Hvert armbånd skal have sit eget MY_ID (10, 11, 12, 13, 14), resten er ens.
Når serveren sender ALARM, bipper buzzeren, indtil nogen trykker på knappen.
Så sender armbåndet CANCEL:<id> til serveren, som stopper alle armbånd med
CANCEL_ALL. ALARM og CANCEL_ALL er broadcasts, så dem kvitterer vi ikke.

Buzzeren er passiv, så den klikker kun hvis man bare tænder og slukker den.
Den skal have et firkantsignal, så vi bruger PWM på 2700 Hz (TONE_HZ), hvor
små buzzere er højest. Den bipper i BEEP_MS og holder pause i BEEP_MS,
uden at bruge sleep().

Lige før hver annullering genstarter vi LoRa-chippen, fordi kun den første
besked efter en genstart virker stabilt. Hvis serveren ikke svarer, hænger
vi ikke fast: serveren bliver ved med at sende ALARM, så man kan trykke igen.

Batteriet måles med en INA219 på I2C-adresse 0x40 (A0 og A1 er ikke loddet).
3,0 V er 0 % og 4,2 V er 100 % (1-cellet LiPo). NeoPixel'en viser niveauet
som grøn (over 70 %), gul (over 40 %) eller rød.
"""
from machine import SPI, Pin, I2C, PWM
from time import sleep, ticks_ms
import os
import micropython_rfm9x
from neopixel import NeoPixel

RADIO_FREQ_MHZ = 868.0

MY_ID = 10
SERVER_ID = 1

spi = SPI(2, baudrate=1000000, polarity=0, phase=0,
          sck=Pin(18), mosi=Pin(23), miso=Pin(19))

cs = Pin(5, Pin.OUT, value=1)
rst = Pin(14, Pin.OUT, value=1)
button = Pin(4, Pin.IN, Pin.PULL_UP)
TONE_HZ = 2700
BEEP_MS = 500
buzzer = PWM(Pin(2), freq=TONE_HZ)
buzzer.duty_u16(0)


def buzzer_til(taendt):
    """Tænder tonen (50 % duty = højest) eller slukker den."""
    buzzer.duty_u16(32768 if taendt else 0)

def start_radio():
    """Nulstiller LoRa-chippen og sætter den op.

    Driveren giver RuntimeError hvis chippen svarer forkert. Lige efter et bip
    kan 3,3 V-forsyningen være ustabil, så vi prøver igen i stedet for at crashe.
    Pakkenummeret starter tilfældigt, så serveren ikke tror en ny besked efter
    en genstart er en dublet.
    """
    while True:
        """Prøver at starte LoRa-chippen indtil det lykkes.

        break hopper ud af løkken når RFM9x(...) ikke giver en fejl.
        """
        try:
            r = micropython_rfm9x.RFM9x(spi, cs, rst, RADIO_FREQ_MHZ)
            break
        except RuntimeError as fejl:
            print("LoRa setup failed:", fejl, "- trying again")
            sleep(0.1)
    r.node = MY_ID
    r.destination = SERVER_ID
    r.enable_crc = True
    r.ack_wait = 300
    r.sequence_number = os.urandom(1)[0]
    r.listen()
    return r

radio = start_radio()



INA_ADDR = 0x40
V_TOM = 3.0
V_FULD = 4.2

i2c = I2C(0, sda=Pin(21), scl=Pin(22), freq=100000)

np = NeoPixel(Pin(13),1)


print("Wristband", MY_ID, "ready.")

alarm = False

def laes_register(reg):
    """Læser et 16-bit register fra INA219 (big-endian)."""
    data = i2c.readfrom_mem(INA_ADDR, reg, 2)
    return (data[0] << 8) | data[1]


def batteri_spaending():
    """Bus-spændingen i volt. Ligger i register 0x02, bit 15-3, med 4 mV pr. trin."""
    return (laes_register(0x02) >> 3) * 0.004


def procent(v):
    """Laver spændingen om til procent, holdt mellem 0 og 100."""
    p = (v - V_TOM) / (V_FULD - V_TOM) * 100
    return max(0, min(100, p))

def neopixel_visning(v):
    """Viser batteriniveauet med farve: grøn, gul eller rød."""
    p = procent(v)
    if p > 70:
        np[0] = (0,10,0)
    elif p > 40:
        np[0] = (5,5,0)
    else:
        np[0] = (10,0,0)
    np.write()

while True:
    """Hovedløkken, kører ca. hvert 5. ms.

    1. Måler batteriet og opdaterer NeoPixel'en.
    2. Ligger der en pakke: ALARM tænder alarmen, CANCEL_ALL slukker den.
       "if not alarm" gør at vi kun printer første gang ALARM kommer.
    3. Bip: ticks_ms() // BEEP_MS tæller op hvert 500. ms, og & 1 giver
       skiftevis 0 og 1, så buzzeren er tændt og slukket hver anden gang.
    4. Knappen: button.value() er 0 når den er trykket (pull-up), så
       "not button.value()" betyder trykket. Det tæller kun under en alarm.
       Så slukker vi buzzeren, genstarter radioen og sender CANCEL.
       Til sidst venter vi på at knappen bliver sluppet, så ét tryk ikke
       tæller flere gange.
    """
    v = batteri_spaending()
    neopixel_visning(v)

    if radio.rx_done():
        packet = radio.receive(with_ack=True, timeout=0)
        if packet == b"ALARM":
            if not alarm:
                print("ALARM received")
                print("Spænding: %.2f V  Batteri: %d %%" % (v, procent(v)))
            alarm = True
        elif packet == b"CANCEL_ALL":
            print("Alarm cancelled")
            alarm = False

    if alarm:
        buzzer_til((ticks_ms() // BEEP_MS) & 1)
    else:
        buzzer_til(False)

    if alarm and not button.value():
        print("Button pressed! Cancelling alarm...")
        alarm = False
        buzzer_til(False)
        sleep(0.05)
        radio = start_radio()
        if radio.send_with_ack(("CANCEL:%d" % MY_ID).encode()):
            print("Cancel delivered")
        else:
            print("No ACK - press the button again")
            radio = start_radio()
        while not button.value():
            sleep(0.01)
        sleep(0.05)

    sleep(0.005)
