# INZIRA AI — Pitch & Business Plan (draft ya mbere)

> Inyandiko yo kuganira na RURA, Polisi y'u Rwanda, MININFRA n'abafatanyabikorwa ba Kigali. Imibare iri hasi ni **agereranyo yo kuganira**, si amasezerano.

## 1. Ikibazo

- Amatara menshi akoresha **igihe kidahinduka**: umuhanda wuzuye n'uwutari wuzuye bahabwa amasegonda amwe.
- Kamera zisanzwe zibara **imodoka nk'aho zingana**: moto 20 ziba "imodoka 20", kandi mu Rwanda moto zifata umwanya muto cyane.
- Sisitemu zo gufata amande ziba **nyuma y'ibyabaye**; nta buryo bwo kohereza ubutumwa kuri Polisi mu masegonda make.
- Iyo Ambulance ihuta, interineti ishobora kugwa — bityo green wave ishingiye kuri cloud ntibizwi neza.

## 2. Igisubizo: ibintu bitatu bidakorwa hamwe n'izindi sisitemu

| Filimi | Uko dukora | Icyo itanga |
|---|---|---|
| **Rwanda-Specific AI Vision** | YOLOv8 + PCU weights: moto 0.4, imodoka 1.0, bisi 2.5, ikamyo 3.0 | Igihe cy'icyatsi gishingiye ku **buremere bw'umuvundo**, si kubara ibinyabiziga |
| **Zero-Latency LoRa Emergency Corridor** | ESP32 + GPS + SX1278 yohereza packet buri 1 s; controller ifungura inzira kuri 400 m, mesh ku matara akurikiraho; audio siren AI nk'uburyo bwa kabiri | Green wave **nta interineti**, kandi ifite backup y'umajwi |
| **Instant Violation & Alert** | Red-light crossing → ANPR crop → ubutumwa bwa Polisi ya hafi | Ibyabaye bifatwa **mu gihe nyacyo**, si nyuma y'isuzuma rya manually |

## 3. Iyerekwa ry'iminota 5 (demo)

```powershell
cd "C:\Users\MUBUGA TSS\Documents\Default Project\ingabo-traffic-ai"
py -3 -m unittest discover -s tests -v
py -3 main.py --simulate
```

Fungura `http://127.0.0.1:8000`, hanyuma:

1. **🚑 Green wave** — Ambulance igaragara, itara rya Kigali CBD rihinduka `GREEN WAVE`, umurongo w'icyatsi uhuza ambulance n'itara.
2. **⚠ Ibyabaye** — pulaki ifatwa, yinjira muri "Ikibanze mu gihe nyacyo", counter ya "Ibyabaye" izamura.
3. **🔊 Siren backup** — audio siren ya browser ikora kandi itara rya Kacyiru rifunguka nta packet ya LoRa.
4. Ayobore `%`; hanyuma werekane `PCU` value n'igihe cy'icyatsi kihindura bitewe n'ubwinshi.

## 4. Ibipimo by'atsinzi (KPIs)

| KPI | Ugereranyo wa pilot |
|---|---|
| Igihe packet ya LoRa igeraho → itara ryicyatsi | < 1 s (SF7, 433 MHz) |
| PCU score vs kubara imodoka | itandukanye byibuze 20% ku muhanda wa moto nyinshi |
| Green wave ikora nta 4G/Wi-Fi | 100% muri test ya "network off" |
| ANPR plate read rate (ku masaha y'umunsi) | ≥ 80% (iterating with local plate dataset) |
| False green-wave triggers | 0 mu gihe cy'ukwezi ( GPS + heading + 400 m + duplicate filter ) |
| Uptime ya controller | ≥ 99% (watchdog + local timed fallback) |

## 5. Uko tujya ku masoko

**Phase 0 — Lab (ubu):** code, simulator, dashboard, firmware interface. Byarangiye kuri prototype.

**Phase 1 — Kigali CBD (ameza 2–3):** amatara 3–5, Ambulance 2, Polisi 1. Twigera kuri: gutambuka kwa Ambulance, kugabanya gutegereza, ANPR accuracy.

**Phase 2 — Kayonza corridor:** mesh ya 8–12 junctions, gutambuka kwa bisi za Tap&Go no kumenya PCU yazo.

**Phase 3 — National:** gateway ya RURA/MININFRA, API yo guhuza na center ya Polisi, reporting.

### Ubutumwa kuri buri wese

- **RURA:** "RADIO + AI: igihugu cya mbere muri Africa cyakoresheje LoRa kugira ngo amatara y'umuhanda afungurwe nta interineti." → tuzaganira ku byemezo bya radio, spectrum, na type-approval.
- **Polisi y'u Rwanda:** "Ibyabaye bifatwa na ANPR, ubutumwa bukagera kuri station ya hafi mu masegonda make." → tuzaganira ku authentication y'amakuru, chain-of-custody, n'uburyo bwo kwakira alerts.
- **MININFRA / Kigali:** "PCU, si kubara imodoka: imihanda yacu izaba ifite amatara yumva umuvundo w'Abanyarwanda." → tuzaganira ku junction data, power, na maintenance.

## 6. Modeli y'ubucuruzi (agereranyo yo kuganira)

1. **Lease per junction** — controller + kamera + software + maintenance, bishyurwa buri kwezi.
2. **Setup fee** — installation, survey, integration na radio gateway.
3. **Analytics license** — dashboard ya Polisi, reports za MININFRA, PCU heatmap.
4. **Emergency-as-a-service** — kwagura kuri Ambulance za deregister, Polisi, n'izindi service z'ubutabazi.

Inyungu nyamukuru: nta fiber/4G ikenewe kuri green wave → ikiguzi cy'itumanaho kiri hasi cyane.

## 7. Ingozi n'uburyo zo kuzikumira

| Ingozi | Uburyo |
|---|---|
| Imvura / igihu bigabanya kamera | LoRa + audio siren backup; confidence threshold; maintenance schedule |
| GPS spoof / packet y'ikinyoma | seq + id allowlist, heading check, 400 m radius, hop limit |
| ANPR ibeshya | crop quality check, confidence threshold, human review kuri evidence |
| Red+Green icyarimwe (danger) | ALL-RED 2 s state machine, relay interlock, hardware watchdog |
| Privacy ya pulaki | retention policy, access control, audit log — byemezwa na Polisi/RURA |
| Kubyara impaka ku biciro | KPIs zipalwe na pilot, hanyuma igiciro kiganirwa |

## 7b. Kuyizamura muri contexte y'u Rwanda (2026)

Ibyo nasanze mu bushakashatsi bwa web (Google yanze kuratangwa, nkoresha websearch):

1. **Izina ryahinduwe kugira ngo ntirivangwe:** hari `Ingabo.AI` (iai.rw) i Kimihurura, Kigali — yashinzwe na Fiston Habimana, ikora **compliance/risk management**, email `ingabo@iai.rw`. Gukomeza izina ryabanje byari kuzana urujijo ku bakemurampaka, abaterankunga no ku by'ubwenge (IP/trademark).
   **Icyemezo cyafashwe:** umushinga ubu witwa **INZIRA AI** (cyangwa **INZIRA Smart Mobility**). *Inzira* bisobanura umuhanda, icyerekezo, no gufungura inzira ku mbangukiragutabara — ijambo ryumvikana kuri RNP, RURA n'abanyamahanga. Iri zina ryashyizwe muri `main.py`, `server/brand.py`, dashboard, firmware na raporo.

2. **MTN Rwanda iri mu AI ya 5G/edge:** yashyize AI mu mbuga zayo, yatangije 5G i Kigali na Musanze, kandi irateganya kwakira AI workloads muri data centre yayo. Amahirwe kuri INZIRA AI:
   - **Edge inference** ya YOLO kuri 5G (nta cloud),
   - **SMS/USSD alert** kuri Polisi — nta smartphone cyangwa data bisabwa,
   - **Voice-first Kinyarwanda** nka `Miss Baza` (dial 845, MTN + Viamo): umupolisi cyangwa umushoferi abaza/akiriye ubutumwa mu Kinyarwanda.

3. **National AI Agency** yashyizweho muri Oct 2026, ishingiye kuri National AI Policy ya 2023; Minisitiri Paula Ingabire yavuze ko AI ishobora gutanga **6% bya GDP y'u Rwanda muri 2030**. Amahirwe: etika/umutekano wa AI, ubumenyi bw'Abanyarwanda, na commercialisation.

4. **Ibyo twashyize mu bikorwa ubu:** `integrations/mtn_voice.py` ikora Kinyarwanda alert formatter + webhook placeholder; `/api/trigger` ya `event` yongera `VOICE AI` log. Byongeyeho: `integrations/ussd.py` (`*801#` kuri telephone isanzwe), `server/ledger.py` (Irembo/RNP-style verification + appeals + CSV), `integrations/hospital_sync.py` (ER/SAMU 912 countdown), na `ai/corridors.py` (East/North/South switcher). Nta credentials ziri muri code — gusa `MTN_SMS_ENDPOINT`, `MTN_API_TOKEN`, `HOSPITAL_ER_WEBHOOK` na `INZIRA_DB_FILE` byashyirwa muri environment.

**Sources (kwemeza mbere yo kubitangaza):**
- ITWeb Africa, *MTN Rwanda leans on AI to run its network* (30 Sep 2026)
- MTN Rwanda, *AI for Everyone: MTN Rwanda Launches Miss Baza* (2 Nov 2026)
- IGIHE, *Kagame, MTN Group chief discuss AI opportunities...* (20 Nov 2026)
- Ingabo.AI — http://www.iai.rw/

## 8. Ibyo dusaba kugira ngo pilot itangire

- Imvugo y'ibyemezo: izina ry'umuntu uhuza RURA / Polisi / Kigali.
- Coordinates n'umurongo w'inzira (approach bearing) ku matara 3–5 ya mbere.
- Urushusho rw'ibinyabiziga byo mu Rwanda (moto, Tap&Go bus, amakamyo) kugira ngo tunoze YOLO.
- Uburyo bwo kwakira ANPR alerts muri station ya Polisi.
- Ahantu ho gushyira antenna/relay n'amashanyarazi.

## 9. Icyo twavuga mu gusoza

> "Za kamera zandika amande nyuma y'ibyabaye. INZIRA AI ibona umuvundo, yumva siren, ikagurura inzira mbere y'ambulance — nta interineti, nta gutegereza."
