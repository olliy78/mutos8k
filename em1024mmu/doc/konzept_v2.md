# EM1024/MMU: Konzept 2 -- Bestückungsvarianten, Diagnose, GALs

Stand: 2026-12-22 (acht statt elf GALs).  **Entwurf**; Schaltplan: `../kicad/README.md`.  Baut auf `em1024_schaltung.md` auf und ersetzt dort die GAL-Aufteilung.
*Geprüft* heißt hier: in der Logiksimulation (`tests/test_em1024mmu_gal.py`), nicht an Hardware.

## 1. Bestückungsblöcke

| Block | Inhalt | Gehäuse | GALs |
|---|---|---|---|
| **K** Kern | K1520-Anschluss, PIO, Attributspeicher, 1 MB SRAM, U880-Fenster | 18 | IODEC, KCTL, RAMCTL |
| **Z** U8001 mit MMU | CPU, Takt, Adresslatch, AD-Puffer, Register A33..A36, Segmentweiche, Mapper, Schutz, Fehlerlatch | 25 | STATUS, SEGSEL, MAPCTL, MODE |
| **I** GIDE + RTC | 2 x 74HCT646, RTC 72421, IDE-Stecker | 4 | GIDE |

| Variante | Blöcke | GALs | Gehäuse | `gal.py bauen --variante` |
|---|---|---|---|---|
| Komplettsystem | K Z I | 8 | **47** | `voll` |
| Z8001-System ohne GIDE/RTC | K Z | 7 | **43** | `z8001` |
| GIDE, RTC, RAM-Disk | K I | 4 | **22** | `gide` |
| nur RAM-Disk | K | 3 | **18** | `ram` |

Eine Variante mit U8001, aber ohne MMU, gibt es nicht (Entscheidung 2026-12-22).

* Block K: U855, 74ACT74 (8/16-FF, INT-FF), 3 x 74ABT245, 3 x 74HCT244, 2 x AS6C4008, schnelles SRAM, 74HCT573, 74HCT240, 74HCT244 (Rücklesen), 74HCT273 (B0H), 3 GAL.
* Block Z: Z8001, Oszillator, 3 x 74ACT74 (Teiler; RESET- und WAIT-Synchronisation; VT, SEGT), 4 x 74ABT245, 2 x 74HCT573, 2 x 74HCT273 (A33, Mapperregister), 5 x 74HCT574, 74HCT244, 2 x schnelles SRAM, 4 GAL.
* Die vier Inverter der zweiten Hälfte des 74HCT240 sind belegt: `AS` -> Latchfreigabe, `M8` -> `/OE` der U880-Adresstreiber, `/IEI` -> PIO, `IEO` der PIO -> Bus.
* Die drei schnellen SRAMs sitzen in schmalen DIP-28-Fassungen für 32K x 8 **und** 8K x 8 (bis 25 ns): Pin 26 fest an +5 V, Pin 1 an Masse, benutzt werden A0..A12 (Entscheidung 2026-12-22, `bom.md`).
* Die RAM-Disk benutzt dieselben Ports wie die EM256.

**GAL-Programme je Variante.**  Eine gemeinsame Quelle; beim Übersetzen werden die Signale fehlender Blöcke mit festem Pegel in die Gleichungen eingesetzt (`VARIANTEN` in `gal.py`).
Die offenen Anschlüsse haben dann keinen Einfluss (*geprüft*).  Beim Nachrüsten eines Blocks müssen KCTL und RAMCTL neu programmiert werden.

## 2. Korrekturen gegenüber dem Entwurf vom 2026-12-18

Gelesen am Scan `062-9005/Schaltung_02.jpg` bzw. in `doc/referenz/a5120_16.md` 7.3:

1. **Datentreiber A11** war nur bei E/A freigegeben.  Im Original ist er dauernd frei (`/CS` an Masse), nur die Richtung wechselt.  Sonst sieht die PIO kein `RETI`, und ihr Vektor (EAH/ECH,
   von `mutos_io` benutzt) kommt nicht auf den Bus.  Jetzt `DIR11` in KCTL, mit IEI/IEO.
2. **`/MDO`** reichte ein ankommendes `/MDI` nicht weiter (A112/11, A311/10).  Jetzt in KCTL.
3. **Status-8 bei der VI-Quittung** fehlte: A36 liegt im Original auch dann auf AD8..15.  Jetzt in STATUS.
4. **IEI/IEO, `/IODI`, PIO-Reset** (`/M1` aus `/M1` und `/RST`) fehlten.
5. **GIDE-Byteumschalter `LH`** konnte bei einer Interruptquittung kippen (offener Punkt 8.4 Nr. 4).  Der Takt ist jetzt `NIOSTB`, der bei Quittungen ruht.
6. **Haltezeit beim Plattenlesen** (offener Punkt 8.4 Nr. 3): `/IORD` endet jetzt erst nach der Übernahmeflanke (`LH` steigend).
7. **74LS03 entfällt:** `RDY` und `/MEMDI` treiben KCTL und IODEC als offene Senke (Ausgang fest L, nur die Freigabe schaltet).  *Annahme:* 16 mA des ATF22V10C reichen wie beim 7403 -- Datenblatt prüfen.

## 3. Diagnose

Nur was ohne zusätzliche Gehäuse geht.

### 3.1 LEDs an der Kartenvorderkante

| LED | Quelle |
|---|---|
| +5 V | Versorgung |
| 8-BIT | 8/16-FF (V2 des Originals) |
| RAM EIN | `/RAMEN` (V1 des Originals) |
| RUN | `NLEDRUN` aus RAMCTL: der U8001 greift auf den Hauptspeicher zu |
| INT | INT-FF; einzelne Interrupts sind zu kurz, um sichtbar zu sein |
| MMU | `MAPEN` |
| SEGT | SEGT-FF |
| HDD | `/DASP` der Platte (IDE Pin 39) |
| TEST | Latch B0H Bit 7, für das Prüfprogramm |

### 3.2 Schrittbetrieb: zwei Programme für den GAL MODE

Der Sockel MODE nimmt wahlweise `mode.jed` (Betrieb, mit Einzelbefehlszähler) oder `mode_diag.jed` (Inbetriebnahme, mit Schrittbetrieb) auf.  Es gibt keinen eigenen Diagnosesockel.

* Mit `mode_diag` bleibt der U8001 in jedem Buszyklus per `/WAIT` stehen; Adresse, Status und Daten liegen dabei fest an.
* **Jeder Wechsel** von B0H Bit 2 (`DGO`) lässt genau einen Buszyklus zu Ende laufen (*geprüft*).
* `NWAITD` geht über das freie Flipflop der RESET-Synchronisation (Takt CLK) an `/WAIT`, weil die Freigabe nicht zum Takt des U8001 synchron ist.
* `mode` ignoriert `DGO` und hält `/WAIT` inaktiv.
* Nach jedem späteren Wechsel zurück auf `mode` die Stufen 8 bis 10 wiederholen: der Zähler ist vorher nicht geprüft.

| B0H | Schreiben | Lesen |
|---|---|---|
| 0, 1 | SG2P, SG3P | dito |
| 2 | `DGO` | `/WAIT`: 0 = steht im Schrittbetrieb |
| 3 | frei, 0 schreiben | `/SEGT`: 0 = Speicherschutz hat ausgelöst |
| 4..6 | frei, 0 schreiben | offener Bus |
| 7 | LED TEST | offener Bus |

Im Ruhezustand liest B0H wie bisher `FCH | Latch`.

### 3.3 Baustufen

Jede Stufe setzt die vorige voraus.  Das Prüfprogramm (Arbeitsname `EMTEST`, CP/A auf dem U880) hat je Stufe einen Menüpunkt und hält beim ersten Fehler mit Soll/Ist an.

| Stufe | Neu bestückt | Prüfung | LED |
|---|---|---|---|
| 0 | nichts | Kurzschluss, 5 V an allen Fassungen | +5 V |
| 1 | IODEC, KCTL, RAMCTL, 74HCT240, A11, Latch B0H, Rücklese-244 | Rechner startet noch; B0H schreiben/lesen, TEST-LED | TEST |
| 2 | PIO | Register, Port B setzen und lesen, eigener Interrupt mit Vektor und `RETI` | RAM EIN |
| 3 | Attributspeicher mit Seitenlatch, 8/16-FF | 16 Seiten x 4 Bit, Adressmuster (`em256adr`) | 8-BIT |
| 4 | Haupt-SRAM, Adress- und Datentreiber | Datenleitungen, Adressleitungen, 16 Segmente, March-Test.  **RAM-Disk-Variante fertig** | -- |
| 5 | Block I | RTC läuft weiter; IDE-Register, `LH`, IDENTIFY, Sektor lesen.  **GIDE-Variante fertig** | HDD |
| 6 | Oszillator, Teiler | Takt am CPU-Sockel messen (Oszilloskop oder Logikprüfstift) | -- |
| 7 | Block Z ohne Mapper-SRAMs, mit `mode_diag` | Schrittbetrieb ab Reset, dann kleine Programme schrittweise; danach `mode` und frei laufend | RUN |
| 8 | -- | Status 8/16, VI, INT-16, NVI, Bus abgeben und zurück, drei Segmentmodi, Byte/Wort (`em16abl`, `em256ful`) | INT |
| 9 | Abbildungs-SRAM, Tabellentreiber | Tabellenfenster als Speicher prüfen, dann abbilden: I/D, 16 Kontexte | MMU |
| 10 | Schutz-SRAM, Fehlerlatch | V, W, X einzeln verletzen, Fehlerwort und Trap prüfen | SEGT |
| 11 | -- | MUTOS 8000 im Original, danach MUTOS-plus | alle |

Stufe 5 darf auch zuletzt kommen.  Das Prüfprogramm entsteht im Emulator, bevor die Karte existiert; für den Schrittbetrieb braucht das Modell B0H Bit 2 und die Lesebits 2, 3 (Arbeit im Projekt `a5120emu`).

## 4. GALs

Acht ATF22V10C-15.  Quellen `em1024mmu/gal/NAME.pld` im GALasm-Format; ein vorangestelltes `N` im Namen heißt aktiv L.  **Gleiche Namen sind dieselbe Leitung**, die Quellen sind damit
zugleich der Kern der Netzliste (`python3 -I tools/em1024/gal.py netze`).  `NMREQ` ist das `/MREQ` des K1520-Busses, `NMREQ16` das des U8001.

| GAL | Aufgabe | freie Anschlüsse |
|---|---|---|
| IODEC | Portdekoder A8H..AFH, B0H; `RDY` für E/A | 0 |
| KCTL | E/A-Strobe, Richtung A11, U880-Speicherfenster, `RDY`, `/MEMDI`, `/MDO` | 0 |
| RAMCTL | Haupt-SRAM für beide Prozessoren, PIO-Reset, Takt des 8/16-FF, LED RUN | 1 |
| STATUS | Statusdekoder U8001 | 3 |
| SEGSEL | Segmentweiche, Durchreiche, Zyklusart | 0 |
| MAPCTL | Tabellenzugriff, Schutz, Freigabe des Hauptspeichers | 1 |
| MODE | 8/16-Umschaltung; Einzelbefehlszähler oder Schrittbetrieb | 0 |
| GIDE | IDE und RTC | 1 (nur Eingang) |

**Weggefallen gegenüber elf:** DIAG (Schrittbetrieb steckt in `mode_diag`), MAPREG (74HCT273 mit Takt `NSPW`, `/MR` = `NRES16`; Zyklusart in SEGSEL), KINT und KMEM zusammen in KCTL.
**Preis:** vier GALs sind voll; eine zusätzliche Funktion dort kostet einen weiteren Baustein.

**Prüfung** (`tests/test_em1024mmu_gal.py`, 89 Tests):
* jede Sicherungsbelegung jeder Variante gegen ihre Gleichungen, erschöpfend über die Eingänge jeder Gleichung;
* jede Variante gegen die Vollfassung mit den angenommenen Ruhepegeln;
* das verbundene Netz gegen das Verhalten aus `em.cpp`: U8001-Zyklen der Statuscodes 0..13, alle 256 Ports mit vier Adresslagen, Interruptkette, U880-Fenster, Betriebsarten, Zähler, GIDE-Bytefolge und -Datenweg, Schrittbetrieb;
* auf jedem gemeinsamen Bus höchstens ein Treiber (stationär, ohne Umschaltzeiten).

**Wirksamkeit:** zufällig verfälschte einzelne Eingänge der Quellen: in mehreren Stichproben alle gefunden; zwei dabei aufgefallene Testlücken sind geschlossen (ohne AB3..AB7, dort greift schon die Musterprüfung der Adressumsetzung).

**Nicht geprüft:** Laufzeiten und Störimpulse.  Der Übersetzer in `gal.py` ist eine Eigenentwicklung; Übersetzer und Rückleser beruhen auf derselben Kenntnis der 22V10-Sicherungskarte.
**Vor dem ersten Brennen** deshalb einmal mit `galasm` oder `galette` gegenprüfen und einen Baustein am Programmiergerät mit Testvektoren prüfen.

### 4.1 IDE-Datenweg

Zwei 74HCT646 in DIP-24 aus Restbestand (Entscheidung 2026-12-22: keine SMD-Bauteile, IDE-Platten und DOMs müssen laufen).  A-Seite = KD, `DIR` = H: KD -> IDE.

| Baustein | Freigabe | DIR | SAB | SBA | Takt |
|---|---|---|---|---|---|
| #1, IDE D0..7 | `NG1` | `NIORD` | `SAB1` | L | CAB = `LH` |
| #2, IDE D8..15 | `NG2` | `/RD` | L | H | CBA = `LH` |

Unbenutzte Takteingänge an Masse.  Gegenüber dem Entwurf vom 2026-12-18 geändert:
* **Takt = `LH` steigend** (Ende des ersten Zugriffs auf D8H), ein eigenes `CLK646` entfällt.
* **`DIR` von #1 an `NIORD` statt `/RD`:** `/RD` endet rechnerisch rund 45 ns früher, der Baustein hätte am Ende jedes Lesezugriffs kurz gegen die Platte getrieben.
* **`SAB1` statt `LH`:** ein Task-File-Schreiben nach einer ungeraden Zahl von Datenzugriffen hätte sonst das gemerkte Byte statt des neuen Werts zur Platte geschickt.

Ausweichlösung ohne 646, falls keine zu bekommen sind: 74ABT245, 2 x 74HCT574, 74HCT244 (zwei Gehäuse mehr, anderes GAL-Programm; war am 2026-12-22 simuliert).

## 5. Widerstände

GAL-Eingänge fehlender Blöcke brauchen keine Widerstände, weil das GAL-Programm der Variante sie ignoriert.  *Annahme:* die ATF22V10C halten offene Eingänge selbst auf einem Pegel (Datenblatt prüfen).
Es bleiben:

| Leitungen | Pegel | Grund |
|---|---|---|
| PIO B: `NRAMEN`, `RESET16`, `/TRQ8`, `/PE`, `/STOP` | H | PIO ist nach dem Einschalten hochohmig (wie Original R4) |
| 8/16-FF `/S`, `/R`; INT-FF `/R` | H | Varianten ohne U8001 |
| PIO A4..A7 (INT-16, N/S, `TREN`; `M8` ist getrieben) | L | Varianten ohne U8001: kein falscher Interrupt |
| Rücklesebits `/WAIT`, `/SEGT` | H | Varianten ohne U8001 |
| `NDS`, `NAS`, `NMREQ16`, `RW` | H | der U8001 gibt den Bus frei (8-Bit-Betrieb) |
| BD0..15, LA12..15 | beliebig | zeitweise von niemandem getrieben |
| `/MDI` | H | wie Original R5 |

## 5a. Andere K1520-Rechner

* **Adressen** ohne Brücken: `gal.py bauen --em A8 --latch B0 --gide D0` (Vorgaben; *geprüft* mit vier Lagen).  EM-Basis und Latch in Achterschritten, GIDE in Sechzehnerschritten.
  Die Software muss dazu passen; MUTOS, CP/A-BIOS und die Prüfprogramme erwarten die Vorgaben.  RTC liegt immer auf GIDE-Basis + 5.
* **Wickelbrücken** auf der Platine: `/INT`, Interruptkette (`/IEI`, `/IEO`, zweite Kette durchschleifen), `/MDI`, `/MDO`, `/MEMDI`, `/BAI`-`/BAO` durchschleifen, `/IODI`.
* Der Interruptvektor kommt aus der Software (PIO-Register).
* **Grenze:** das Speicherfenster braucht einen Rechner, dessen RAM auf `/MEMDI` abschaltet; sonst nur in freien Adressbereichen nutzbar.  Belegung anderer Rechner nicht geprüft.

## 6. Offen

1. **Platz:** 47 Gehäuse; `em1024_schaltung.md` 8.3 schätzt für 48 rund 260 bis 300 von 320 cm2.  Vor dem Schaltplan eine Platzierungsprobe machen.
   **Zweilagig** (Entscheidung 2026-12-22), Drahtbrücken sind erlaubt.  Ohne Masselage gilt deshalb für das Layout: Masse und +5 V als breites, engmaschiges Gitter auf beiden Seiten,
   100 nF direkt an jedem Schaltkreis, CLK und die Schreibimpulse kurz und neben Masse.  Drahtbrücken nur für langsame Signale und Versorgung, nicht für CLK, `/DS`, `/WE`.
   Die schnellen 74ABT245 und 74ACT74 sind zweilagig das größte Störrisiko; beim Nachrechnen der Laufzeiten prüfen, wo 74HCT245 und 74HCT74 reichen (gleiche Anschlüsse).
2. **IORQ-Verlängerung A19:** das Original verlängert `/IORQ` für die PIO bis zur nächsten Taktflanke.  Zweck und Notwendigkeit am U855-Datenblatt klären.
3. **`RDY` bei GIDE-Zugriffen** (wie 8.4 Nr. 5): IODEC und KCTL sind voll, GIDE hat keinen Ausgang frei.  Wird es gebraucht, muss GIDE umgebaut werden -- vor dem Schaltplan klären.
4. **Laufzeiten** der neuen Aufteilung nachrechnen.  Bei der SEGT-Abtastung zählt auch `NMREQ16` (spätestens 205 ns nach T1) + MAPCTL 15 = 220 von 247 ns: Reserve 27 ns, nicht 75 wie in `em1024_schaltung.md` 6.  Kürzer oder gleich bleiben die Mapperpfade; länger ist der E/A-Weg des U880 (`NIOSTB` -> IODEC -> KCTL, drei GAL-Laufzeiten bis `DIR11`).
5. **`/WAIT`-Setzzeit** des U8001 am Datenblatt nachrechnen (das WAIT-FF wechselt mit CLK steigend, Abtastung T2 fallend).
6. Die offenen Punkte 8.4 Nr. 1 und 2 gelten weiter: RTC 72421 und 74HCT646 (DIP) aus Restbestand beschaffen, vor dem Layout.

## 7. Schaltplan und Platine

Der Schaltplan liegt in `../kicad/` (KiCad 9).  `tools/em1024/schaltplan.py` erzeugt ihn aus der Netzliste `../schaltung/em1024mmu.net`, deren GAL-Anschlüsse gegen die GAL-Quellen geprüft werden; ERC ohne Verstoß, die ganze Karte ist simuliert.  So können Schaltplan und GALs nicht auseinanderlaufen.
Platzierung nach Blöcken ebenfalls per Skript, zweilagig mit Masse- und 5-V-Gitter; Verdrahtung mit Autorouter und Nacharbeit von Hand, danach DRC.
