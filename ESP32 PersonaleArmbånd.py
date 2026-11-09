from machine import SPI, Pin
from time import sleep
import micropython_rfm9x  # Requires a MicroPython-compatible RFM9x driver package

# Define LoRa frequency in MHz
RADIO_FREQ_MHZ = 868.0 #433.0

# Setup hardware SPI for ESP32 (VSPI bus: SCK=18, MOSI=23, MISO=19)
spi = SPI(2, baudrate=1000000, polarity=0, phase=0,
          sck=Pin(18), mosi=Pin(23), miso=Pin(19))

# Define Chip Select (CS), Reset (RST), and Pushbutton pins using machine.Pin
cs = Pin(5, Pin.OUT)
rst = Pin(14, Pin.OUT)
button = Pin(4, Pin.IN, Pin.PULL_UP)

# Initialize RFM95 LoRa radio
radio = micropython_rfm9x.RFM9x(spi, cs, rst, RADIO_FREQ_MHZ)


print("Native MicroPython LoRa initialized. Waiting for messages...")

while True:
    # Check for incoming packets with a 0.5-second timeout
    packet = radio.receive(timeout=500)
    if packet is not None:
        try:
            message = packet.decode("utf-8")
            print("Received message:", message)
        except UnicodeError:
            print("Received raw bytes:", packet)

    # Check if the pushbutton is pressed (active low due to pull-up)
    if not button.value():
        print("Button pressed! Sending LoRa message...")
        for i in range(3):
            radio.send(b"Hello from native MicroPython ESP32!")
            sleep(.5)
            i - 1
        sleep(0.5)  # Debounce delay
