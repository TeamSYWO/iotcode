from machine import SPI, Pin, I2C, PWM
from time import sleep, ticks_ms
import os
import micropython_rfm9x
from neopixel import NeoPixel

RADIO_FREQ_MHZ = 868.0

# Give every wristband its own number (10, 11, 12, 13, 14). Everything else is identical.
MY_ID = 10
SERVER_ID = 1

spi = SPI(2, baudrate=1000000, polarity=0, phase=0,
          sck=Pin(18), mosi=Pin(23), miso=Pin(19))

cs = Pin(5, Pin.OUT, value=1)
rst = Pin(14, Pin.OUT, value=1)
button = Pin(4, Pin.IN, Pin.PULL_UP)
# The buzzer is a passive (magnetic) buzzer: with plain on/off it only clicks.
# To beep it needs a square wave, so we drive it with PWM at a fixed tone.
TONE_HZ = 2700        # pitch of the beep (most small buzzers are loudest around 2-4 kHz)
BEEP_MS = 500         # beep length and pause length
buzzer = PWM(Pin(2), freq=TONE_HZ)
buzzer.duty_u16(0)    # start silent


def buzzer_til(taendt):
    """Turns the tone on (50 % duty = loudest) or off."""
    buzzer.duty_u16(32768 if taendt else 0)

def start_radio():
    """Resets the LoRa chip and sets it up. Also used to restart it after a power dip."""
    # The driver checks the chip during setup and raises RuntimeError if the answer
    # is wrong. Right after a beep the 3.3 V rail can still be disturbed, so we wait
    # a moment and try again instead of letting the whole script crash.
    while True:
        try:
            r = micropython_rfm9x.RFM9x(spi, cs, rst, RADIO_FREQ_MHZ)
            break
        except RuntimeError as fejl:
            print("LoRa setup failed:", fejl, "- trying again")
            sleep(0.1)
    r.node = MY_ID
    r.destination = SERVER_ID   # cancel messages go to the server
    r.enable_crc = True         # must match the server
    r.ack_wait = 300
    # Random start for the packet number. The server remembers the last number it got from us,
    # and after a restart we would otherwise start from 1 again. A repeated send with an "old"
    # number is then thrown away by the server as a duplicate (but still ACKed!).
    r.sequence_number = os.urandom(1)[0]
    r.listen()
    return r

radio = start_radio()


def vis_chip(hvornaar):
    """DEBUG: prints the LoRa chip's mode register (0x01) and version register (0x42).
    OK:              mode 0x8? (top bit = LoRa mode), version 0x12
    Chip was reset:  mode 0x09, version 0x12  (chip lost its setup)
    No answer:       mode 0x00 or 0xff, version not 0x12  (wiring/SPI problem)"""
    mode = radio._read_u8(0x01)
    version = radio._read_u8(0x42)
    print("LoRa chip", hvornaar, "- mode: 0x%02x  version: 0x%02x" % (mode, version))

#INA konfiguration
INA_ADDR = 0x40        # standardadresse for INA219 (A0 og A1 ikke loddet)
V_TOM = 3.0            # spænding ved 0 % (tilpas til jeres batteri)
V_FULD = 4.2           # spænding ved 100 % (1-cellet Li-ion/LiPo)

i2c = I2C(0, sda=Pin(21), scl=Pin(22), freq=100000)

#NeoPixel konfiguration
np = NeoPixel(Pin(13),1)


#Opstart
print("Wristband", MY_ID, "ready.")

alarm = False

#Batteri funktioner
def laes_register(reg):
    """Læser et 16-bit register fra INA219 (big-endian)."""
    data = i2c.readfrom_mem(INA_ADDR, reg, 2)
    return (data[0] << 8) | data[1]


def batteri_spaending():
    # Bus-spænding (register 0x02): bit 15-3, 4 mV pr. trin
    return (laes_register(0x02) >> 3) * 0.004


def procent(v):
    p = (v - V_TOM) / (V_FULD - V_TOM) * 100
    return max(0, min(100, p))   # hold mellem 0 og 100

#NeoPixel batteri visning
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

#Main loop
while True:
    v = batteri_spaending()
    neopixel_visning()
    
    # Only read the radio when a packet is waiting.
    # The server's ALARM / CANCEL_ALL are broadcasts, so no ACK is sent back for them.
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

    # Beep pattern without sleep(): beep BEEP_MS, pause BEEP_MS, while the alarm is active
    if alarm:
        buzzer_til((ticks_ms() // BEEP_MS) & 1)
        #print("ALARMMMMMMMM")
    else:
        buzzer_til(False)

    # Button only does something while the alarm is active
    if alarm and not button.value():
        print("Button pressed! Cancelling alarm...")
        alarm = False        # silence immediately, then make sure the server gets it
        buzzer_til(False)
        sleep(0.05)          # let the 3.3 V rail settle after the beep before using the radio
        # Only the first send after a chip restart works reliably, so restart the
        # LoRa chip right before every cancel. (Debug: show the chip state first.)
        vis_chip("before cancel")
        radio = start_radio()
        # Tried up to 5 times (about 4 sec.). If the server never answers we do NOT
        # get stuck here: the server keeps sending ALARM, so the buzzer starts again
        # and the button can simply be pressed once more.
        start = ticks_ms()
        if radio.send_with_ack(("CANCEL:%d" % MY_ID).encode()):
            print("Cancel delivered after", ticks_ms() - start, "ms")
        else:
            print("No ACK after", ticks_ms() - start, "ms - press the button again")
            vis_chip("after failed cancel")
            radio = start_radio()   # make sure the next ALARM can be heard
        # Wait for button release (debounce)
        while not button.value():
            sleep(0.01)
        sleep(0.05)

    sleep(0.005)


