import network, espnow, time

sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.config(channel=1)   # samme kanal som modtageren printer

e = espnow.ESPNow()
e.active(True)

peer = b'\x68\x25\xdd\xf0\x9c\x0c'
e.add_peer(peer)

while True:
    e.send(peer, "Hej")
    print("Besked sendt!")
    time.sleep(1)