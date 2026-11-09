from machine import ADC, Pin
import time

fsr = ADC(Pin(34))
fsr.atten(ADC.ATTN_11DB)

while True:
    værdi = fsr.read()      # 0 = intet tryk, 4095 = max
    if værdi >= 4095:
        print("Jeg sover")
    else:
        print(værdi)
    time.sleep(0.2)