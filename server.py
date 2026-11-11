from machine import SPI, Pin
from time import sleep, ticks_ms, ticks_diff
import micropython_rfm9x

# --- Indstillinger ---
FREQ_MHZ = 868.0
MY_ID = 1             # serveren
BROADCAST = 255       # alle armbånd
ALARM_INTERVAL = 1000 # ms mellem hver ALARM

# --- Hardware ---
spi = SPI(2, baudrate=1000000, polarity=0, phase=0,
          sck=Pin(18), mosi=Pin(23), miso=Pin(19))
cs = Pin(5, Pin.OUT, value=1)
rst = Pin(14, Pin.OUT, value=1)
button = Pin(4, Pin.IN, Pin.PULL_UP)  # test-knap (erstat med din rigtige trigger)

radio = micropython_rfm9x.RFM9x(spi, cs, rst, FREQ_MHZ)
radio.node = MY_ID
radio.enable_crc = True
radio.ack_wait = 300
radio.listen()

alarm_active = False
last_alarm = 0


def send_alarm():
    radio.send(b"ALARM", keep_listening=True, destination=BROADCAST)


def stop_all_wristbands():
    # Sendes 3 gange, da broadcasts ikke bliver kvitteret
    for _ in range(3):
        radio.send(b"CANCEL_ALL", keep_listening=True, destination=BROADCAST)
        sleep(0.2)


def check_for_cancel():
    """Returnerer True, hvis et armbånd har annulleret alarmen."""
    if not radio.rx_done():
        return False
    packet = radio.receive(with_ack=True, timeout=0)
    if packet and packet.startswith(b"CANCEL"):
        print("Annulleret af:", packet.decode())
        return True
    return False


print("Server klar.")

while True:
    cancelled = check_for_cancel()   # always read + ACK, even with no alarm

    if not button.value() and not alarm_active:
        print("Alarm startet")
        alarm_active = True
        send_alarm()
        last_alarm = ticks_ms()
    elif alarm_active:
        if cancelled:
            alarm_active = False
            stop_all_wristbands()
        elif ticks_diff(ticks_ms(), last_alarm) >= ALARM_INTERVAL:
            send_alarm()
            last_alarm = ticks_ms()

    sleep(0.005)
