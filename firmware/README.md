# ESP32 / LoRa firmware

## Amabati n'insinga

| Ikintu | Ambulance Unit | Traffic Controller |
|---|---|---|
| ESP32 | ESP32-WROOM-32 | ESP32-WROOM-32 |
| LoRa | SX1278 / RFM95 433 MHz | SX1278 / RFM95 433 MHz |
| GPS | NEO-6M (UART) | — |
| Relay | siren amplifier (optional GPIO) | 2-channel relay (RED + GREEN) |
| Backup | siren GPIO read | siren detector GPIO input |

RFM95 wiring used in the sketches: `CS=5`, `RST=14`, `INT=26`. GPS: `RX=16`, `TX=17`. Relays: `RED=26`, `GREEN=25`, siren sense `27`.

> **Iburira:** relay ikoresha voltage ya mains. Ntuyihuze n'itara ry'umuhanda utabanje kugenzura n'umuhanga wa electrique, kandi ushire all-red state muri safety logic (irimo muri code).

## Libraries

- RadioHead (RH_RF95)
- TinyGPS++ (ambulance only)
- ArduinoJson v6 (controller only)

Board: "ESP32 Dev Module". Frequency: 433.0 MHz, SF7, BW125. **Kugenzura ibyemezo bya RURA n'uburebure bwa antenna mbere yo kwirukana mu muhanda.**

## Uko byakora

1. Ambulance yohereza JSON buri 1 s: `id, lat, lon, speed, heading, emergency, siren, seq`.
2. Controller ibara intera (haversine) n'icyerekezo (bearing). Iri muri 400 m kandi igana ku cyambu → `RED → ALL-RED (2 s) → GREEN`.
3. Packet ikwirakwizwa ku matara akurikiraho (`hop` 0→4); duplicate zirahagarikwa.
4. Iyo packet zidakiriwe ariko microphone/GPIO ibona siren → green wave ya backup (5 s).
5. Iyo nta packet mu masegonda 10 → gusubira mu cyiciro gisanzwe.

## Kugerageza nta hardware

```powershell
py -3 main.py --simulate
# dashboard: http://127.0.0.1:8000
```

Kugira ngo wigere inzira ya UDP gateway (ESP32 WiFi / Raspberry Pi + LoRa):

```powershell
py -3 -c "import socket,json,time; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); d=json.dumps({'id':'AMB_01','lat':-1.9451,'lon':30.0619,'speed':65,'heading':0,'emergency':True,'seq':1}).encode(); s.sendto(d,('127.0.0.1',5005)); print('sent')"
```

Server izakira packet kuri UDP 5005, ikayerekana kuri dashboard.
