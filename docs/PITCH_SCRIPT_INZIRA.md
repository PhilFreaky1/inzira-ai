# INZIRA AI — Pitch Script (Kigali, 3 minuti)

**Izina:** **INZIRA AI** / **INZIRA Smart Mobility**  
**Umurongo ngenderwaho:** *Inzira iba ifunguye mbere y'ambulance igerayo.*  
**Abumva:** RURA, Polisi y'u Rwanda (RNP), MININFRA, abaterankunga ba AI/5G, n'abashoramari.

---

## 0. Umurongo wo gufungura (sec 0–20)

> "Mu Kigali, ambulance itegereza itara ritukura ni umunota w'ubuzima uba wagiye.  
> **INZIRA AI** ntitegereza ko ambulance igera ku masangano — ifungura **inzira** mbere yayo, ikoresha PCU, LoRa, na ANPR; umushoferi cyangwa nesi ku telephone isanzwe abasha gutumako `*801#`, Polisi ibona ibimenyetso byemewe kuri Irembo, n'ER ya CHUK/King Faisal ibona countdown kuri 912."

*(Yerekana ecran ya `http://127.0.0.1:8000` — `GREEN DURATION`, corridor switcher, `*801#`, `LoRa RSSI`, `ER 912`, `ETA`.)*

---

## 1. Ikibazo (sec 20–50)

- Imodoka nyinshi zihagarara ku itara ritukura nta mpamvu yihutirwa → **PCU** y'akanya ikavuna mudasobwa y'amatara.
- Ambulance igera kuri junction ifite green time ishaje → igomba guhagarara, gutakaza 30–90 s.
- Nta buryo bwihuse bwo kumenya ikinyabiziga cyanze gutanga inzira (lane obstruction) no kumenyesha RNP.
- Ubutumwa bwa Polisi busaba data/smartphone — ntibugera kuri buri mu-polisi.

---

## 2. Igisubizo cya INZIRA AI (sec 50–110)

Tunyerekana **ibice bine by'ubwenge** + **urwego rw'igihugu rw'ubu** (byose biri muri demo):

1. **AI PCU Vision** — moto (0.4), imodoka (1.0), Tap&Go bus (2.5), camion (3.0) → `green_duration = clamp(15 + PCU×1.4, 15, 90)`.
2. **Offline LoRa Green Wave** — packet `0x9A` uva muri ESP32/ambulance ufungura node ziri imbere mu **corridor yatoranyijwe**; ETA `max(1, (n - 1 - idx)×3)` min.
3. **ANPR + Stolen Plate Watchlist** — plaque nka `RAG 412 B` zifotowe muri Green Wave; ziri kuri watchlist → `STOLEN PLATE` + RNP Dispatch; izindi → `ANPR ALERT`.
4. **Kinyarwanda Voice Alerts** — ubutumwa bumvikana kuri SMS/USSD (MTN 845 pattern):  
   *"Ikinyabiziga RAG 412 B cyanze gutanga inzira kuri Ambulance hafi ya Kacyiru."*

**Urwego rw'igihugu (layer 4):**

- **USSD `*801#`** — ku telephone isanzwe (kabuhariwe), nta data: `1=Kayonza→CHUK`, `2=Rwamagana→King Faisal`, `3=Musanze→CHUK`, `4=Huye→Kigali`, `9=road hazard → RTDA/RNP`. Ihitamo rya 2 rihindura corridor + hospital target + LoRa green wave + ER countdown.
- **Irembo / RNP Verify** — buri violation ibona code `IRM-#####` na snapshot y'igihe/camera/ambulance; umushoferi abaza kuri `/verify` cyangwa SMS, akabona icyaha, amafaranga n'uburyo bwo gutanga ubujurire (appeal).
- **Hospital ER / SAMU 912 sync** — green wave yose isunika webhook: *"Trauma Unit arriving in 4 min — Gate B cleared"* kugira ngo stretcher n'irembo ribe riteguriye.
- **National Corridor Switcher** — Eastern `Kayonza — Rwamagana — Kigali`, Northern `Musanze — Nyabugogo — Kigali`, Southern `Huye — Muhanga — Kigali`; nodes, ETA na hospital target bihinduka uko uhindura dropdown.
- **Companion screens** — `/hospital` itanga ER triage tablet (P1 Trauma + countdown ya arrival), `/driver` ikaba PWA y'abamotari: muri 500 m y'inzira ifunguye, ecran izaka itukura kandi ivuge mu Kinyarwanda *"Hagarika! Inzira y'ubutabazi iri hafi — tega inzira."*

**Ibyongera:**

- **Multi-Ambulance Triage** — `AMB_02` (P3, critical) iyobora corridor, `AMB_01` (P2) igategereza.
- **Acoustic Siren + RSSI telemetry** — `920 Hz / 102 dB`, `-74 dBm (MESH OK)` live; nta interineti muri siren backup.
- **CO₂ / fuel / time-saved tracker** — idling yizigamiwe (est. 30 vehicles × 18 s / wave), 2.31 kg CO₂/L.
- **Rain/Steep-Hill Safety Mode** — +6 s kuri green time iyo imvura/umuhanda utebye.

---

## 3. Demo live (sec 110–170)

```powershell
cd "C:\Users\MUBUGA TSS\Documents\Default Project\ingabo-traffic-ai"
py -3 main.py --simulate
# ifungure http://127.0.0.1:8000
```

Kanda buto muri uru rukurikirane:

1. **Corridor dropdown** → hitamo `NORTH` → nodes zahindutse `Musanze → Nyabugogo → CHUK`; hitamo `EAST` kugera hafi.
2. **USSD `*801*2#`** → `Rwamagana → King Faisal`, hospital target + `Gate B` byandikirwa kuri dashboard; zero internet.
3. **Reset / Normal** → `GREEN DURATION` isubira kuri PCU (22s hafi).
4. **Green wave** → label ihinduka `LOCKED`, feed ivuga `Packet 0x9A → ...`; ER banner ivuga `Trauma Unit arriving in ... min`.
5. **ANPR Alert** → `VOICE AI` + `ANPR ALERT` → RNP Dispatch; log ivuga `Verify IRM-##### on /verify`.
6. **/verify portal** → shyira plate cyangwa `IRM-#####`, werekane evidence snapshot; file appeal.
7. **Stolen plate** → `STOLEN PLATE` tag, `watchlist_hits` izamuka.
8. **Add critical AMB** → triage yerekana `AMB_02 · P3 · critical` yatoranyijwe.
9. **Siren backup / Rain Safety** → `102 dB / 920 Hz`, `SIREN BACKUP`, `+6s` kuri green time; nta internet ikenewe.
10. **`/hospital`** → ER board yerekana `P1 TRAUMA`, countdown igabanuka, queue ya `AMB_02`, checklist y'irembo/stretcher.
11. **`/driver`** → kanda **Demo: 500 m** muri green wave: ecran izaka itukura, ubutumwa bw'ijwi mu Kinyarwanda; kanda **Koresha GPS** kugira ngo interuro ibarwe na haversine.

Kugenzura API:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/status
Invoke-RestMethod http://127.0.0.1:8000/api/corridors
Invoke-RestMethod http://127.0.0.1:8000/api/verify?plate=RAG%20412%20B
Invoke-RestMethod -Method POST http://127.0.0.1:8000/api/ussd -ContentType application/json -Body (@{ text = '*801*2#'; msisdn = '0788000000' } | ConvertTo-Json -Compress)
Invoke-RestMethod -Method POST http://127.0.0.1:8000/api/trigger -ContentType application/json -Body (@{ action = 'stolen_plate' } | ConvertTo-Json -Compress)
```

---

## 4. Kuki INZIRA AI itandukanye (sec 170–210)

| Ikindi gisanzwe | INZIRA AI |
|---|---|
| Amatara akurikiza gusa timer | Amatara akurikiza **PCU y'abantu n'ibinyabiziga** |
| Ambulance ihamagara umugenzuzi | Ambulance **yohereza LoRa** ikagura inzira yonyine (offline) |
| ANPR yandika gusa | ANPR **yohesheza RNP** mu Kinyarwanda, uko uifite phone cyangwa utayifite |
| Imodoka imwe | **Triage** y'ambulance nyinshi, iyihutirwa iyobora |
| Ubutumwa busaba smartphone | **`*801#`** kuri telephone isanzwe, nta data na rimwe |
| Amande ntizisobanurwa | **Irembo/RNP code** + evidence snapshot + appeal kuri `/verify` |
| Hospital itegereza siren kugera | **ER 912 webhook** ibona countdown mbere y'ambulance |
| Abamotari bamenyeshwa na siren gusa | **Driver PWA** ibaka itukura ivuge mu Kinyarwanda muri 500 m |
| Corridor imwe ya Kigali | **Switcher** y'igihugu: East / North / South |
| Nta kipimo cy'ingaruka | **CO₂ / fuel / time-saved** + ETA + RSSI kuri ecran imwe |

**Izina:** ntidukoresha "INGABO" kuko hari **Ingabo.AI (iai.rw)** izwi muri compliance/risk muri Kigali; abaterankunga n'abakemurampaka batavangwa. **INZIRA** bisobanura umuhanda, icyerekezo, no gufungura inzira y'ubutabazi — byumvikana kuri RNP, RURA n'abanyamahanga.

---

## 5. Ubucuruzi n'icyo dusaba (sec 210–250)

- **Model:** pilot ya junctions 5 →licence ya RURA/RNP → edge hardware (ESP32 + camera) + dashboard command centre → SMS/USSD gateway.
- **Icyo dusaba nonaha:**  
  1. Coordonnées z'amasangano (surveyed) zisimbuza izo demo.  
  2. Uburenganzira bwo gukoresha watchlist ya RNP (API/secure file).  
  3. Ikibanza kimwe (Kacyiru cyangwa Kigali CBD) kuri pilot y'ibyumweru 6.  
  4. Inzira ya MTN/Africa's Talking SMS/USSD (`MTN_SMS_ENDPOINT`, `MTN_API_TOKEN`) — ntibitangazwa muri code.
  5. Irembo/RNP: verification code format yemewe n'uburyo bwo kwakira appeals; SAMU 912: `HOSPITAL_ER_WEBHOOK` kuri CHUK / King Faisal / Rwanda Military Hospital.
- **ROI:** kugabanya igihe cy'ambulance, kugabanya idling/CO₂, no kumenyesha Polisi mu sekondi nke.

---

## 6. Gusoza (sec 250–270)

> "INZIRA AI ntivuga gusa ko inzira iriho — **iyifungura, iyigenzura, kandi iyumvisha Polisi n'umushoferi ubutumwa mu Kinyarwanda.**  
> Dutangire na Kacyiru, tugaragaze umunota w'ubuzima wizigamiwe, hanyuma tuzamure gahunda y'igihugu."

---

## Anex: Ibyo kwemeza mbere yo kubitangaza

- Hari National AI Agency (Oct 2026), National AI Policy (2023), n'icyerekezo cya 6% GDP muri 2030 (Minisitiri Paula Ingabire) — bishobora kwinjira muri slides z'ubuyobozi.
- MTN Rwanda ikoresha AI muri 5G/edge kandi yatangije Miss Baza (dial 845) — inzira yacu ya voice alert ijyanye n'iyo pattern.
- Izi ngingo zavanywe mu bushakashatsi bwa web; **zisaba kwemezwa n'inyandiko yemewe** mbere yo kuzitangaza nka facts mu nama ya RURA.
