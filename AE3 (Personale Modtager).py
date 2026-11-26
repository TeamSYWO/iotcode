from machine import SPI, Pin, I2C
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
buzzer = Pin(2, Pin.OUT, value=0)   # pin 2 = onboard LED on most ESP32 boards; swap for your buzzer

radio = micropython_rfm9x.RFM9x(spi, cs, rst, RADIO_FREQ_MHZ)
radio.node = MY_ID
radio.destination = SERVER_ID   # cancel messages go to the server
radio.enable_crc = True         # must match the server
radio.ack_wait = 300
# Random start for the packet number. The server remembers the last number it got from us,
# and after a restart we would otherwise start from 1 again. A repeated send with an "old"
# number is then thrown away by the server as a duplicate (but still ACKed!).
radio.sequence_number = os.urandom(1)[0]
radio.listen()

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

    # Buzzer pattern without sleep(): on/off every 250 ms while the alarm is active
    if alarm:
        buzzer.value((ticks_ms() // 250) & 1)
    else:
        buzzer.value(0)

    # Button only does something while the alarm is active
    if alarm and not button.value():
        print("Button pressed! Cancelling alarm...")
        alarm = False        # silence immediately, then make sure the server gets it
        buzzer.value(0)
        # Tried up to 5 times (about 4 sec.). If the server never answers we do NOT
        # get stuck here: the server keeps sending ALARM, so the buzzer starts again
        # and the button can simply be pressed once more.
        if radio.send_with_ack(("CANCEL:%d" % MY_ID).encode()):
            print("Cancel delivered")
        else:
            print("No ACK - alarm will start again, press the button again")
        # Wait for button release (debounce)
        while not button.value():
            sleep(0.01)
        sleep(0.05)

    sleep(0.005)
