# Nachbau der Steuerkarte 062-9005 mit lieferbaren Bauteilen

Stand: 2026-12-18.  Entwurf, kein Schaltplan.  Teil der Hardwareplanung zur neuen EM1024-Platine (`em1024mmu/doc/mmu_studie.md` 4.9).

**Ziel:** die Steuerkarte **schaltungstreu** nachbauen (gleiche Logik, gleiche Ports und Bits, damit CP/A-BIOS, MON8000, MUTOS und die `em256*`-Pruefprogramme
unveraendert laufen und das Emulatormodell Referenz bleibt), aber nur mit heute lieferbaren Bausteinen.  Neue Leiterplatte, daher sind abweichende Pinbelegungen kein Hindernis.
Die drei bewussten Abweichungen (zweiter Stecker zur Speicherkarte, `SEGT`-Bruecke, Paritaet ohne Funktion) stehen in `mmu_studie.md` 4.9; **der Eigenrefresh bleibt** (Kreuztausch mit Original-DRAM-Karte).

**Quellen (gelesen):** Schaltteilliste `~/projects/A5120.16/docs/tiffe/062-9005/Bauteilliste.jpg`; Funktionen und Platzbezeichner aus
`~/projects/CPA_Workbench/tools/16bitTest/docs/Auszug_Handbuch.md` III.1 und `doc/referenz/a5120_16.md` §7 (Scan-Auswertung).
**Typgleichheit DDR -> West** ist *allgemeine Kenntnis*, nicht aus den Unterlagen; **Lieferbarkeit** ist *nicht recherchiert* (Stand Hersteller-Abkuendigungen vor Bestellung pruefen).

## 1. Umstellungstabelle (48 Schaltkreise im Original)

| Platz | Original | Funktion | Ersatz | Bemerkung |
|---|---|---|---|---|
| A16, A18, A21, A39, A110, A112, A212 | 7 x DL000 (7400) | Gatter | 7 x **74HCT00** | |
| A25, A47, A54, A210 | 4 x DL002 (7402) | Gatter, A54 Einzelbefehl-Selbsthaltung | 4 x **74HCT02** | |
| A17 | DL003 (7403, offener Kollektor) | `RDY`, `/MEMDI`, `WAIT` zum K1520-Bus, LED V1 | **74LS03** | treibt den K1520-Bus (Wired-OR mit Pull-ups der anderen Karten); HCT-Ausgaenge senken zu wenig Strom.  Lieferbarkeit 74LS03 *pruefen*; Ausweich: 74HCT03 nur mit Messung der Buspegel |
| A15, A23, A27, A31, A38, A311 | 6 x DL004 (7404) | Inverter | 6 x **74HCT04** | |
| A48 | DL008 (7408) | Gatter | **74HCT08** | |
| A26, A111, A211, A310 | 4 x DL010 (7410) | Gatter | 4 x **74HCT10** | |
| A19, A29, A113 | 3 x DL074 (7474) | A29 = 8/16-FF, A19 Latchfreigabe, A113 Eigenrefresh | 3 x **74HCT74** | |
| A114 | DL123 (74123) | Monoflops Eigenrefresh/WAIT | **74HCT123** | **RC neu berechnen**: die Zeitkonstante des HCT123 weicht vom LS123 ab (Datenblattformel); Ueberwachungszeit = Refreshumlauf (128 Zeilen in 2 ms beim U2164, *Annahme*) |
| A13 | DL075 (7475, Liste: "DL175") | transparenter Latch Seitenadresse AB12..15 fuer den Attributspeicher | **74HCT373** (4 von 8 Stufen) | die Liste nennt DL175, die Scan-Auswertung belegt DL075 (`a5120_16.md` Z. 858); benutzt wurden die /Q-Ausgaenge (folgenlos) -- mit dem 373 die Q-Ausgaenge nehmen |
| A53 | D193 (74193) | Einzelbefehlszaehler | **74HCT193** | |
| A42 | DL253 (74253) | Segmentweiche | **74HCT253** | |
| A41 | DL257 (74257) | Umschalter 8/16 | **74HCT257** | |
| A22 | K155RU2 (74189, 16 x 4, invertierend) | **Attributspeicher** | **AS6C62256** (A4..A14 an Masse) + **74HCT244** (Schreibdaten) + **74HCT240** (Ruecklesen) | s. 2.1 |
| A55 | DL8127 (*Annahme*: = AMD Am8127, Taktgenerator fuer Z8000) | 16 MHz -> 4 MHz, Takttreiber, Resetsynchronisation | **16-MHz-Quarzoszillator** + **74AC74** (Teiler :4) + 1/2 **74HCT74** (Reset) | s. 2.2 |
| A14, A24, A45, A46 | 4 x DS8205 (8205 = 1-aus-8) | E/A-Dekoder, Statusdecoder | 4 x **74HCT138** | 8205 und 74138 sind *vermutlich* pinkompatibel; ohnehin neues Layout |
| A33 | DS8212 (MD = H, CLR) | Steuer-16 (Ausgaenge dauernd aktiv, RESET16 loescht) | **74HCT273** | 273 hat Loeschen; Takt aus dem bisherigen Strobe |
| A34 | DS8212 (MD = 0, INT-FF) | Vektor-8: U880 schreibt, U8001 liest im VI-ack, `INT` -> VI | **74HCT273** + **74HCT244** + 1/2 **74HCT74** (INT) | 8212 vereinigt Latch, Tri-State-Ausgang und Interrupt-FF; INT setzen beim Schreiben, loeschen beim Lesen und mit RESET16 (wie gemessen, `a5120_16.md` 7.3) |
| A12 | DS8216 (4-Bit-Bustreiber) | Ruecklesen Attributspeicher auf den K1520-Bus | entfaellt -> 74HCT240 aus A22-Ersatz | s. 2.1; treibt den K1520-Bus nur mit 4 Bit, *Pegel pruefen*, sonst 74F240 |
| A35, A36, A44 | 3 x DS8282 (8-Bit-Latch, Tri-State) | Status-16, Status-8, Adresslatch AD7 | 3 x **74HCT573** | gleiche Funktion, andere Pinbelegung |
| A43, A52 | 2 x DS8286 (8-Bit-Transceiver) | AD-Treiber zur Speicherkarte | 2 x **74HCT245** | |
| A11 | DS8286 | Datenbustreiber K1520 <-> PIO/Register | **74ABT245** (oder 74F245) | treibt den K1520-Bus, s. 3 |
| A32 | U855 (Z80-PIO) | Steuer-PIO | **U855** oder **Z84C2006/08** (CMOS-PIO) aus Restbestand | Lieferbarkeit der Z80-Familie *pruefen* (Zilog-Abkuendigungen) |
| A37 | UB8001 | CPU | **Z8001** / UB8001 aus Restbestand | laut Anwender beschaffbar |

**Summe:** 48 Original-Schaltkreise -> **etwa 54 Gehaeuse** (A22 +2, A34 +2, A55 +1, A12 -1, Rest 1:1).

Passive Teile, LEDs (V1, V2), Kondensatoren: 1:1 nach Liste; der Quarz V3 entfaellt, wenn ein fertiger Oszillator genommen wird.

## 2. Bausteine mit Umbau

### 2.1 Attributspeicher A22 (74189 -> SRAM)

Der 74189 (16 x 4, getrennte Ein-/Ausgaenge, **invertierende** Ausgaenge) ist nur aus Restbestand zu haben.  Ersatz:
* **SRAM** (z. B. AS6C62256, nur A0..A3 benutzt), Adresse = Seitenlatch A13 (AB12..15), `/CE` fest aktiv.
* Normalbetrieb: `/OE` aktiv, die vier Datenbits liefern PEN/WE/A14-8/A15-8 **direkt** an die Folgelogik.
* Schreiben (Port MODADR+7, bisher `W` des 189): `/OE` inaktiv, **74HCT244** legt DB0..3 an, `/WE`-Impuls aus dem bisherigen Schreibsignal.
* **Polaritaet:** der 189 speichert D und gibt /D aus; das SRAM gibt D aus.  Damit die Folgelogik dieselben Pegel sieht, werden die vier Ausgaenge **im SRAM-Pfad invertiert**
  (4 Stufen 74HCT04, passen in einen der vorhandenen Inverter, *zu pruefen*) -- oder die Folgelogik nimmt die Signale mit umgekehrter Polaritaet (Schaltplanarbeit).
* Ruecklesen (bisher ueber A12, "negiert ruecklesbar", Handbuch III.1.5): **74HCT240** (invertierend) vom SRAM-Ausgang auf DB0..3 -> die Software liest **dasselbe** wie beim Original.
  `em256adr` prueft genau das (G1).
* Timing: das SRAM ist mit 55 ns wesentlich schneller als der 189; das Seitenlatch A13 bleibt.  *Nicht nachgerechnet.*

### 2.2 Takt A55 (DL8127)

Der U8001 verlangt am Takteingang **MOS-Pegel** (High nahe VCC) und steile Flanken (Datenblatt `doc/trascripted/CPU_U8001_8002.md`, *Werte vor dem Entwurf nachlesen*);
das leistete der Spezialtreiber.  Ersatz: 16-MHz-Oszillator -> **74AC74** als Teiler durch 4 (AC-Ausgaenge schalten bis VCC, steile Flanken) -> direkt an CLK des U8001,
dazu eine Stufe 74HCT74 zum Synchronisieren von RESET (bisher RESET OUT A55/14, an `CLR` von A33/A34 ueber X15).  Tastverhaeltnis 50 % durch den Teiler.
Die genaue Funktion des DL8127 ist *Annahme* (Am8127-Gegenstueck); vor dem Entwurf am Scan 9005/1 die benutzten Anschluesse pruefen.

## 3. Regeln fuer den ganzen Nachbau

1. **Offene Eingaenge:** TTL wertet offene Eingaenge als H, **HCT nicht**.  Jeder im Original offene oder nur ueber Pull-up gefuehrte Eingang braucht einen Pull-up
   (bekannt: `/TRQ8` am PIO, `a5120_16.md` 7.2: "ohne Pull-up; offener TTL-Eingang gilt als H"; ebenso `/MDI`, X12/X15-Bruecken).  Beim Schaltplan Eingang fuer Eingang pruefen.
2. **K1520-Bus:** alles, was den Systembus treibt (A11, A12-Ersatz, A17), in 74ABT/74F bzw. 74LS-Offenkollektor; HCT nur fuer kartinterne Leitungen.  *Annahme*, am Bus nachmessen.
3. **U8001-Pegel:** der U8001 ist NMOS mit TTL-Pegeln an AD/Status; HCT-Eingaenge passen, HCT-Ausgaenge treiben ihn sicher.
4. **Monoflop/Zeiten:** alles Zeitabhaengige (A114, Verzoegerungen) neu dimensionieren -- HCT ist schneller als LS, Laufzeitketten der Originalschaltung koennen kuerzer werden.
5. **Kreuztausch:** die neue Steuerkarte muss mit einer **Original-Speicherkarte** (DRAM, Paritaet) laufen: Eigenrefresh, `RU`, `PER`/`PR`, alle Signale von X3/X4 wie im Original.

## 3a. Option: Gatter in GALs (2026-12-18, *Entwurf*)

Die 23 Gatter, 4 Dekoder, Segmentweiche, Umschalter und die Flipflops A19/A29/INT (zusammen etwa 32 Gehaeuse) passen *geschaetzt* in **6..8 ATF22V10C/ATF16V8B**
(TL866II Plus, `minipro` unter Linux; Uebersetzung `galette`).  Steuerkarte dann **etwa 30 statt 54** Gehaeuse.  Diskret bleiben Register mit Tri-State, Bustreiber, Attributspeicher,
Takt, Monoflop, Zaehler, PIO, CPU.  Nachweis: Netzliste der Originalschaltung (aus den Scans vollstaendig zu uebertragen) in Python, die `.jed`-Dateien simulieren und erschoepfend
vergleichen.  Fassung auf einer Karte ohne Refresh: `mmu_studie.md` 4.9, Variante E (etwa 39 Gehaeuse fuer Steuerung + 1 MB + Mapper).

## 4. Offen

* Lieferbarkeit 74LS03, 74HCT123, 74HCT253, Z84C20 und Am8127-Ersatz am Markt pruefen.
* Funktion DL8127 am Scan bestaetigen.
* Pegel der K1520-Bustreiber am Geraet messen.
* Entscheidung Kontextregister des Mappers auf **Spezial-E/A** (mmu_studie.md 4.9, 2026-12-18 an das Emulatormodell gegeben).
