from machine import SPI, Pin
from time import sleep, ticks_ms
import micropython_rfm9x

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
radio.listen()

print("Wristband", MY_ID, "ready.")

alarm = False

while True:
    # Only read the radio when a packet is waiting.
    # The server's ALARM / CANCEL_ALL are broadcasts, so no ACK is sent back for them.
    if radio.rx_done():
        packet = radio.receive(with_ack=True, timeout=0)
        if packet == b"ALARM":
            if not alarm:
                print("ALARM received")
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
        # Retried until the server ACKs. (Stops here if the server is unreachable.)
        while not radio.send_with_ack(("CANCEL:%d" % MY_ID).encode()):
            print("No ACK, retrying...")
        print("Cancel delivered")
        # Wait for button release (debounce)
        while not button.value():
            sleep(0.01)
        sleep(0.05)

    sleep(0.005)
