from machine import SPI, Pin, I2C, PWM
from time import sleep, ticks_ms
import os
import micropython_rfm9x
from neopixel import NeoPixel

RADIO_FREQ_MHZ = 868.0

# Hvert armbånd skal have sit eget nummer (10, 11, 12, 13, 14). Resten er ens.
MY_ID = 10
SERVER_ID = 1

spi = SPI(2, baudrate=1000000, polarity=0, phase=0,
          sck=Pin(18), mosi=Pin(23), miso=Pin(19))

cs = Pin(5, Pin.OUT, value=1)
rst = Pin(14, Pin.OUT, value=1)
button = Pin(4, Pin.IN, Pin.PULL_UP)
# Buzzeren er passiv, så hvis man bare tænder og slukker den, klikker den kun.
# Den skal have et firkantsignal for at bippe, derfor bruger vi PWM med en fast tone.
TONE_HZ = 2700        # tonens frekvens (små buzzere er højest omkring 2-4 kHz)
BEEP_MS = 500         # længde på bip og pause
buzzer = PWM(Pin(2), freq=TONE_HZ)
buzzer.duty_u16(0)    # starter slukket


def buzzer_til(taendt):
    # Tænder tonen (50 % duty = højest) eller slukker den
    buzzer.duty_u16(32768 if taendt else 0)

def start_radio():
    # Nulstiller LoRa-chippen og sætter den op. Bruges også til at genstarte den.
    # Driveren tjekker chippen ved opstart og giver RuntimeError hvis svaret er forkert.
    # Lige efter et bip kan 3,3 V-forsyningen stadig være ustabil, så vi venter lidt
    # og prøver igen i stedet for at lade hele scriptet crashe.
    while True:
        try:
            r = micropython_rfm9x.RFM9x(spi, cs, rst, RADIO_FREQ_MHZ)
            break
        except RuntimeError as fejl:
            print("LoRa setup failed:", fejl, "- trying again")
            sleep(0.1)
    r.node = MY_ID
    r.destination = SERVER_ID   # annulleringer sendes til serveren
    r.enable_crc = True         # skal være det samme som på serveren
    r.ack_wait = 300
    # Pakkenummeret starter tilfældigt. Serveren husker det sidste nummer fra os, så hvis vi
    # startede på 1 efter en genstart, ville serveren tro beskeden var en dublet og smide
    # den væk (den kvitterer dog stadig).
    r.sequence_number = os.urandom(1)[0]
    r.listen()
    return r

radio = start_radio()



# INA219-opsætning (måler batteriet)
INA_ADDR = 0x40        # standardadressen for INA219 (A0 og A1 er ikke loddet)
V_TOM = 3.0            # spænding ved 0 %
V_FULD = 4.2           # spænding ved 100 % (1-cellet Li-ion/LiPo)

i2c = I2C(0, sda=Pin(21), scl=Pin(22), freq=100000)

# NeoPixel-opsætning
np = NeoPixel(Pin(13),1)


# Opstart
print("Wristband", MY_ID, "ready.")

alarm = False

# --- Batteri ---
def laes_register(reg):
    # Læser et 16-bit register fra INA219 (big-endian)
    data = i2c.readfrom_mem(INA_ADDR, reg, 2)
    return (data[0] << 8) | data[1]


def batteri_spaending():
    # Bus-spændingen ligger i register 0x02, bit 15-3, med 4 mV pr. trin
    return (laes_register(0x02) >> 3) * 0.004


def procent(v):
    p = (v - V_TOM) / (V_FULD - V_TOM) * 100
    return max(0, min(100, p))   # holder den mellem 0 og 100

# Viser batteriniveauet med farve på NeoPixel'en
def neopixel_visning():
    if procent(v) > 70:
        np[0] = (0,10,0)
        np.write()
    elif procent(v) < 70 and procent(v) > 40:
        np[0] = (5,5,0)
        np.write()
    else:
        np[0] = (10,0,0)
        np.write()

# --- Hovedløkke ---
while True:
    v = batteri_spaending()
    neopixel_visning()

    # Vi læser kun radioen når der ligger en pakke klar.
    # ALARM og CANCEL_ALL er broadcasts, så dem sender vi ikke ACK på.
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

    # Bip-mønster uden sleep(): bip i BEEP_MS, pause i BEEP_MS, så længe alarmen er aktiv
    if alarm:
        buzzer_til((ticks_ms() // BEEP_MS) & 1)
    else:
        buzzer_til(False)

    # Knappen gør kun noget når der er alarm
    if alarm and not button.value():
        print("Button pressed! Cancelling alarm...")
        alarm = False        # slukker med det samme, og sørger så for at serveren får det
        buzzer_til(False)
        sleep(0.05)          # giver 3,3 V-forsyningen tid til at falde til ro efter bippet
        # Det er kun første besked efter en genstart af chippen der virker stabilt,
        # så vi genstarter LoRa-chippen lige før hver annullering.
        radio = start_radio()
        # Prøves op til 5 gange (ca. 4 sek.). Hvis serveren ikke svarer, hænger vi ikke fast:
        # serveren bliver ved med at sende ALARM, så buzzeren starter igen og man kan
        # bare trykke en gang til.
        start = ticks_ms()
        if radio.send_with_ack(("CANCEL:%d" % MY_ID).encode()):
            print("Cancel delivered after", ticks_ms() - start, "ms")
        else:
            print("No ACK after", ticks_ms() - start, "ms - press the button again")
            radio = start_radio()   # så vi kan høre den næste ALARM
        # Venter på at knappen bliver sluppet (debounce)
        while not button.value():
            sleep(0.01)
        sleep(0.05)

    sleep(0.005)
