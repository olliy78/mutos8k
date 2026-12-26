# EM1024/MMU: Konzept 2 -- Bestückungsvarianten, Diagnose, GALs

Stand: 2026-12-23 (acht statt elf GALs, Platine fertig, noch nicht gebaut).  Offene Punkte: `offen.md`; Schaltplan: `../kicad/README.md`.  Baut auf `em1024_schaltung.md` auf und ersetzt dort die GAL-Aufteilung.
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
| Komplettsystem mit 4 MB: RAM-Platine statt der beiden AS6C4008 (`ram4m.md`), eigenes MAPCTL | K Z I | 8 | 45 + RAM-Platine | `voll4m` |
| Z8001-System ohne GIDE/RTC | K Z | 7 | **43** | `z8001` |
| EM256: Z8001 ohne MMU, 256 KB | K, Teil von Z | 6 | **33** | `em256` |
| GIDE, RTC, RAM-Disk | K I | 4 | **22** | `gide` |
| nur RAM-Disk | K | 3 | **18** | `ram` |

**Variante `em256`** (2026-12-23, ersetzt die Entscheidung vom 2026-12-22 gegen eine Variante ohne MMU): U502 bis U511 entfallen, Drähte in den Fassungen U502 und U504,
eigene Programme für SEGSEL und IODEC, RAM-Größe über Lötbrücke JP301.  Bauanleitung: **`em256.md`**.

* Block K: U855, 74ACT74 (8/16-FF, INT-FF), 3 x 74ABT245, 3 x 74HCT244, 2 x AS6C4008, schnelles SRAM, 74ACT573, 74HCT240, 74HCT244 (Rücklesen), 74HCT273 (B0H), 3 GAL.
* Block Z: Z8001, Oszillator, 3 x 74ACT74 (Teiler; RESET- und WAIT-Synchronisation; VT, SEGT), 2 x 74ABT245, 2 x 74HCT245 (Tabellenfenster), 2 x 74HCT573, 2 x 74HCT273 (A33, Mapperregister), 5 x 74HCT574, 74HCT244, 2 x schnelles SRAM, 4 GAL.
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
7. **74LS03 entfällt:** `RDY` und `/MEMDI` treiben KCTL und IODEC als offene Senke (Ausgang fest L, nur die Freigabe schaltet).  16 mA des ATF22V10C reichen (Datenblatt, `offen.md`).

## 3. Diagnose

Nur was ohne zusätzliche Gehäuse geht.

### 3.1 LEDs an der Rückseite der Karte

Abgewinkelt an der Kante gegenüber von X1 und X2 (siehe 7), wie bei den übrigen K1520-Karten.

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
| 3 | SG4P = `MA20` des U880 (nur 4 MB, `ram4m.md`); sonst 0 schreiben | `/SEGT`: 0 = Speicherschutz hat ausgelöst, **nicht** Bit 3 des Latches |
| 4 | SG5P = `MA21` des U880 (nur 4 MB); sonst 0 schreiben | offener Bus |
| 5, 6 | frei, 0 schreiben | offener Bus |
| 7 | LED TEST | offener Bus |

Im Ruhezustand liest B0H wie bisher `FCH | Latch`.

### 3.3 Baustufen

Die Stufen sind für alle Varianten dieselben, jede Variante lässt nur aus, was sie nicht hat.  Die Wege stehen in 3.4.
Das Prüfprogramm (Arbeitsname `EMTEST`, CP/A auf dem U880) hat je Stufe einen Menüpunkt und hält beim ersten Fehler mit Soll/Ist an.

| Stufe | Neu bestückt | Prüfung | LED |
|---|---|---|---|
| 0 | nichts | Kurzschluss, 5 V an allen Fassungen | +5 V |
| 1 | IODEC, KCTL, RAMCTL, 74HCT240, A11, Latch B0H, Rücklese-244 | Rechner startet noch; B0H schreiben/lesen, TEST-LED | TEST |
| 2 | PIO | Register, Port B setzen und lesen, eigener Interrupt mit Vektor und `RETI`; **Oszilloskop M-A** | RAM EIN |
| 3 | Attributspeicher mit Seitenlatch, 8/16-FF | 16 Seiten x 4 Bit, Adressmuster (`em256adr`) | 8-BIT |
| 4 | Haupt-SRAM, Adress- und Datentreiber | Datenleitungen, Adressleitungen, 16 Segmente, March-Test; **Oszilloskop M-B und M-C**.  **RAM-Disk-Variante fertig** | -- |
| 5 | Block I mit Laufwerksanschluss und Sicherungen | zuerst 5 V, 12 V und Belegung am Laufwerksanschluss messen, ohne Laufwerk; RTC läuft weiter; IDE-Register, `LH`, IDENTIFY, Sektor lesen.  **GIDE-Variante fertig** | HDD |
| 6 | Oszillator, Teiler | Takt am CPU-Sockel messen (Oszilloskop oder Logikprüfstift) | -- |
| 7 | Block Z ohne Mapper-SRAMs, mit `mode_diag` | Schrittbetrieb ab Reset, dann kleine Programme schrittweise; danach `mode` und frei laufend; **Oszilloskop M-D** | RUN |
| 8 | -- | Status 8/16, VI, INT-16, NVI, Bus abgeben und zurück, drei Segmentmodi, Byte/Wort (`em16abl`, `em256ful`) | INT |
| 9 | Abbildungs-SRAM, Tabellentreiber | Tabellenfenster als Speicher prüfen, **alle 8192 Einträge beschreiben** (nach dem Einschalten zufällig, `em1024_schaltung.md` 7.1), dann abbilden: I/D, 16 Kontexte | MMU |
| 10 | Schutz-SRAM, Fehlerlatch | V, W, X einzeln verletzen, Fehlerwort und Trap prüfen | SEGT |
| 11 | -- | MUTOS 8000 im Original, danach MUTOS-plus.  **Z8001-Variante und Komplettsystem fertig** | alle |

Stufe 5 braucht nur Stufe 1 und darf auch zuletzt kommen.  Das Prüfprogramm entsteht im Emulator, bevor die Karte existiert; für den Schrittbetrieb braucht das Modell B0H Bit 2 und die Lesebits 2, 3 (Arbeit im Projekt `a5120emu`).

**Messungen mit dem Oszilloskop** (zwei Kanäle, Masse direkt am Schaltkreis abgreifen).  Dazu läuft eine kurze Schleife, die abwechselnd 00H und FFH liest.

| | Auslösen auf | Ansehen | In Ordnung, wenn |
|---|---|---|---|
| M-A | `/RD` steigend, Lesen der PIO | `KD0` an U201 und `DB0` an X1 | `KD0` bis zu den nächsten Daten auf seinem Pegel bleibt; kein Zwischenpegel (0,8 bis 2 V) in den ersten 170 ns |
| M-B | `/RD` steigend, Lesen im Speicherfenster | `BD0` an U303, +5 V an U305 | wie M-A, erste 50 ns; Einbruch der +5 V unter 0,3 V |
| M-C | Adresswechsel ins Fenster (`AB15`) | `/MEMDI` und `/MREQ` an X1 | `/MEMDI` vor `/MREQ` auf L ist (nach Norm mindestens 30 ns, siehe 6 Nr. 4) |
| M-D | `/DS` steigend, U8001 liest Speicher, dann Status | `BD0` an U303 und `AD0` an U401 | wie M-A, erste 53 ns |

Ein Zwischenpegel bei M-A, M-B oder M-D heißt, dass zwei Sender gegeneinander arbeiten.  Dann muss die Richtungsumschaltung verzögert werden, bevor weiter bestückt wird.

### 3.4 Wege der fünf Varianten

| Variante | Stufen | Abnahme der fertigen Karte |
|---|---|---|
| nur RAM-Disk (`ram`) | 0, 1, 2, 3, 4 | RAM-Disk unter CP/A: formatieren, kopieren, vergleichen; Inhalt übersteht die Reset-Taste |
| GIDE, RTC, RAM-Disk (`gide`) | 0, 1, 2, 3, 4, 5 | wie `ram`; dazu CP/A von GIDE starten, Uhr nach Aus/Ein, je einmal mit CF-Karte, DOM und Festplatte |
| Z8001 ohne GIDE/RTC (`z8001`) | 0, 1, 2, 3, 4, 6, 7, 8, 9, 10, 11 | MUTOS 8000 von Diskette, danach MUTOS-plus |
| EM256 (`em256`) | 0, 1, 2, 3, 4, 6, 7, 8, 11 | `em256adr`, `em256ful`, `em16abl`, MUTOS 8000 von Diskette; Abweichungen in `em256.md` Abschnitt 5 |
| Komplettsystem (`voll`) | 0 bis 11 | wie `gide` und `z8001`, danach beides gleichzeitig (Plattenzugriffe, während der U8001 rechnet) |

**Der GAL-Satz wächst mit.**  KCTL und RAMCTL rechnen in jeder Variante nur mit den bestückten Blöcken.  Mit dem Programm `voll` läsen sie während des Aufbaus offene Eingänge
und könnten falsch schalten.  Es gilt immer der Satz für das, was **gerade steckt**:

| Aufbaustand | KCTL aus | RAMCTL aus | übrige GALs |
|---|---|---|---|
| Stufen 1 bis 4 | `ram` | `ram` | IODEC (in allen Varianten gleich) |
| dazu Block I (Stufe 5) | `gide` | `gide` (gleich `ram`) | + GIDE |
| dazu Block Z ohne Block I (ab Stufe 7) | `z8001` (gleich `ram`) | `z8001` | + STATUS, SEGSEL, MAPCTL, MODE |
| K, Z und I | `voll` | `voll` | alle acht |

Die GALs sind löschbar, es braucht keine zusätzlichen Bausteine.

**Nachrüsten** heißt: Block bestücken, GALs nach der Tabelle umprogrammieren, die fehlenden Stufen durchgehen und danach die Prüfungen der Stufen 1 bis 4 wiederholen.
Von `ram` zu `gide` ist nur KCTL neu, von `ram` zu `z8001` nur RAMCTL.

**Unterschiede ohne Block Z**
* Port A der PIO liest auf Bit 4, 5, 7 = 0 und Bit 6 = 1 (8-Bit-Betrieb); Bit 0 bis 2 haben keine Quelle und sind unbestimmt.  `EMTEST` darf sie dann nicht bewerten, und ihre Interruptmaske muss sie sperren.
* Die LEDs RUN, INT, MMU, SEGT und ihre Widerstände entfallen.  Ohne Block I entfallen LED HDD, Laufwerksanschluss und Sicherungen.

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

**Terme, die nur wegen des Zeitverhaltens da sind:** `[Zn]` in den Quellen, Begründung und Messwerte in `gal_zeitterme.md`.

**Nicht geprüft:** Störimpulse; Laufzeiten siehe 6 Nr. 4.  Der Übersetzer in `gal.py` ist eine Eigenentwicklung; Übersetzer und Rückleser beruhen auf derselben Kenntnis der 22V10-Sicherungskarte.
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
  Seit 2026-12-24 endet `NIORD` außerdem erst nach `NG1`; vorher blieben davon bei Registerzugriffen bis 16 ns.
* **`SAB1` statt `LH`:** ein Task-File-Schreiben nach einer ungeraden Zahl von Datenzugriffen hätte sonst das gemerkte Byte statt des neuen Werts zur Platte geschickt.
  Seit 2026-12-24 hält sich `SAB1`, bis `NG1` weg ist; vorher konnte U602 noch bei offenem Treiber auf das falsche Byte umschalten.

Ausweichlösung ohne 646, falls keine zu bekommen sind: 74ABT245, 2 x 74HCT574, 74HCT244 (zwei Gehäuse mehr, anderes GAL-Programm; war am 2026-12-22 simuliert).

### 4.2 Laufwerke: IDE-Platte, DOM und CF-Karte

**Anforderung (2026-12-22):** Am IDE-Stecker sollen auch handelsübliche, passive CF-Adapter laufen, und die Karte versorgt sie.  Auch eine Festplatte mit 12 V soll sich anschließen lassen.  Im Schaltplan auf Blatt `ide` (X4, X5, F601, F602, C601, C602, R621).

| Teil | Ausführung |
|---|---|
| Laufwerksanschluss | 4-poliger Stecker wie am 3,5"-Diskettenlaufwerk, RM 2,5 mm, neben dem IDE-Stecker, **abgewinkelt**: TE 171826-4 |
| IDE-Stecker | Wannenstecker 40-polig, **abgewinkelt** (`IDC-Header_2x20_P2.54mm_Horizontal`) |
| Belegung des Laufwerksanschlusses | 1 = +5 V über F601, 2 und 3 = Masse, 4 = +12 V über F602; die 12 V kommen von X1 A28/C28 (`12 P`, TGL 37271/01 Tabelle 11) |
| Sicherung F601, +5 V | Feinsicherung 5 x 20 mm, T 2 A, liegend im offenen Halter mit Abdeckung (Schurter OGN); speist auch Pin 20 des IDE-Steckers (DOM), der Elko am IDE-Stecker sitzt dahinter |
| Sicherung F602, +12 V | ebenso, T 2 A; dahinter ein Elko 47 uF / 25 V.  **Nur einsetzen, wenn ein Laufwerk 12 V braucht**, dann liegen an CF-Adaptern keine 12 V an |
| Gehäuse-LED | Stiftleiste 1 x 2, RM 2,54, abgewinkelt, neben dem Laufwerksanschluss: 1 = +5 V über 470 Ohm (Anode), 2 = `/DASP`; parallel zur LED auf der Karte, rund 6 mA |

* **Kabel:** Karte und Adapter haben beide Stifte.  Das Kabel braucht zwei Buchsen (TE 171822-4) und verbindet 1:1; für CF-Adapter genügen 1 bis 3.  Eine 3,5"-Festplatte hat den großen vierpoligen Stecker und braucht ein Zwischenkabel; dort liegen **+12 V an Pin 1** und +5 V an Pin 4.
* **CF-Karten am vorhandenen Datenweg** (*aus der Schaltung abgeleitet, nicht erprobt*): im True-IDE-Betrieb verhält sich die Karte wie eine Platte mit 16-Bit-Daten.  `/DMACK` liegt fest auf H, `/IOCS16` und
  `INTRQ` werden nicht gebraucht, `CSEL` (Pin 28) liegt auf Masse.  Der Adapter muss auf **5 V** und auf **Master** stehen: die Datenleitungen führen 5-V-Pegel.
* **Pin 20 oder Anschluss, nicht beides:** wird der Adapter über den Laufwerksanschluss versorgt, bleibt JP601 offen.
* **LED:** sie leuchtet nur, wenn Karte und Adapter `/DASP` treiben.  Ein eigenes Zugriffssignal der EM1024 brauchte einen freien GAL-Ausgang und eine Impulsverlängerung, also ein Gehäuse mehr.
* **Strombedarf:** CF-Karten höchstens 500 mA (*aus Kenntnis der CF-Spezifikation, nicht nachgelesen*).  2,5"-Platten brauchen nur 5 V.  3,5"-Platten ziehen beim
  Anlauf an 12 V kurzzeitig bis etwa 2 A (*Erfahrungswert, Typenschild beachten*); K1520-Karten sind in den vorliegenden Unterlagen mit höchstens 0,9 A an 12 P angegeben.
  **Vor dem Anschluss einer 3,5"-Platte** deshalb prüfen, was Netzteil und Rückverdrahtung an 12 P übrig haben, und die Spannung beim Anlauf messen.
  Aktive CF-Adapter können ebenfalls 12 V verlangen (Beispiel TrueIDE von iComp).

## 5. Widerstände

GAL-Eingänge fehlender Blöcke brauchen keine Widerstände, weil das GAL-Programm der Variante sie ignoriert.  Die ATF22V10C halten offene Eingänge selbst auf einem (beliebigen) Pegel (Pin-Keeper, `offen.md`).
Es bleiben:

| Leitungen | Pegel | Grund |
|---|---|---|
| PIO B: `NRAMEN`, `RESET16`, `/TRQ8`, `/PE`, `/STOP` | H | PIO ist nach dem Einschalten hochohmig (wie Original R4) |
| PIO B: `SG0P`, `SG1P` | L | R301, R302 nach Masse, 22 kOhm: die U855D liefert bei H nur 0,25 mA (2,4 V), 10 kOhm nähmen fast alles davon |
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

**Aktuelle Liste: [`offen.md`](offen.md).**  Hier stehen die Einzelheiten zu den Punkten; Nr. 1 ist erledigt.

1. **Platz** (*erledigt:* die Platine 215 x 170 mm ist verlegt): 47 Gehäuse; `em1024_schaltung.md` 8.3 schätzt für 48 rund 260 bis 300 von 320 cm2.  Vor dem Schaltplan eine Platzierungsprobe machen.
   **Zweilagig** (Entscheidung 2026-12-22), Drahtbrücken sind erlaubt.  Ohne Masselage gilt deshalb für das Layout: Masse und +5 V als breites, engmaschiges Gitter auf beiden Seiten,
   100 nF direkt an jedem Schaltkreis, CLK und die Schreibimpulse kurz und neben Masse.  Drahtbrücken nur für langsame Signale und Versorgung, nicht für CLK, `/DS`, `/WE`.
   Die schnellen 74ABT245 und 74ACT74 sind zweilagig das größte Störrisiko; U507 und U508 sind deshalb 74HCT245 (2026-12-23, `offen.md`).
2. **IORQ-Verlängerung A19** (*erledigt:* nicht nötig, `offen.md`, „Geklärt“).
3. **`RDY` bei GIDE-Zugriffen** (wie 8.4 Nr. 5): geklärt 2026-12-23, nicht nötig (`offen.md`, „Geklärt“).
4. **Laufzeiten**, *gerechnet* mit `tools/em1024/laufzeit.py` (`schaltung/laufzeiten.json`): 65 Prüfungen, alle mit Reserve; schnellerer U8001: `takt8.md`.  U880-Seite nach TGL 37271/01 Tabelle 10, gültig am Stecker X1;
   U8001, PIO und Logik nach Datenblatt; 7 Werte sind Annahmen (Adressvorlauf der Uhr beim Lesen, Leitungslast), Uhr und IDE seit 2026-12-24 nach Datenblatt bzw. ATA-3.  Pfadregeln noch nicht gegengelesen.
   * **`/MEMDI`** muss nach der Norm 65 ns nach der Adresse anliegen (gefordert nur, „falls es vom Speichertyp oder der RDY-Auswerteschaltung gefordert wird").  Mit einem 74HCT573 als Seitenlatch U202 wären es 74 ns;
     U202 ist deshalb ein **74ACT573** (42 ns, Reserve 23 ns).  Kein HCT-Typ als Ersatz.
   * **Knapp:** Vektor bei der Interruptquittung 5,4 ns mit den Leitungslängen der 170-mm-Platine (die Norm lässt der Karte 365 ns, die PIO braucht allein 350; betrifft jede K1520-Karte mit U855), Schutzverletzung bis zur Abtastung 18 ns (seit 2026-12-25 mit ungleichen Taktflanken des Teilers gerechnet, vorher 26).
   * **Interruptkette:** eine Anforderung der Karte davor braucht 284 ns durch diese Karte; danach bleiben 63 ns, nach der Norm (20 ns je Karte) Platz für drei weitere.
   * **Busüberlappung beim Richtungswechsel:** nach jedem Lesezugriff dreht der Bustreiber um, bevor der alte Sender aus ist.  Bis neue Daten kommen, steht auf der anderen Seite noch derselbe Wert, beide treiben also denselben Pegel.
     Geprüft wird deshalb, dass der alte Sender **vor den nächsten Daten** aus ist: Reserve 28 bis 178 ns.  *Annahme:* die Leitung hält den Wert so lange (kräftige Pull-ups im Rechner könnten ein L vorher kippen).
     Kontrolle mit dem Oszilloskop in den Stufen 2, 4 und 7.
5. **`/WAIT`-Setzzeit** (*erledigt:* `Z-WAIT`, Reserve 66 ns).
6. **Laufwerksanschluss TE 171826-4:** Bohrbild nach der Kundenzeichnung C-171826 Rev. R3 (4 Bohrungen 0,9 +0,1 im Raster 2,5; Körper 3,8 mm vor und 2,2 mm hinter den Stiften, Steckbereich weitere 7,5 mm).
   **Offen:** die Zeichnung nummeriert die Stifte nicht.  Vor dem ersten Laufwerk mit einem Diskettenkabel prüfen, dass die rote Ader (+5 V) an Stift 1 liegt; F602 so lange nicht einsetzen.  Leiterzüge für 5 V, 12 V und Masse bis zum Anschluss für 2 A auslegen, 12 V mit Abstand zu den Signalen.
7. Die offenen Punkte 8.4 Nr. 1 und 2 gelten weiter: RTC 72421 und 74HCT646 (DIP) aus Restbestand beschaffen, vor der Bestellung der Platine.

## 7. Schaltplan und Platine

Der Schaltplan liegt in `../kicad/` (KiCad 10).  `tools/em1024/schaltplan.py` erzeugt ihn aus der Netzliste `../schaltung/em1024mmu.net`, deren GAL-Anschlüsse gegen die GAL-Quellen geprüft werden; ERC ohne Verstoß, die ganze Karte ist simuliert.  So können Schaltplan und GALs nicht auseinanderlaufen.

**Lage der Stecker (Vorgabe 2026-12-22):** X1 und X2 an der Steckkante.  An der **gegenüberliegenden Kante, der Rückseite der Karte**, sitzen abgewinkelt und von außen zugänglich: IDE-Stecker X3,
Laufwerksanschluss, Stiftleiste für die Gehäuse-LED und alle neun LEDs.  Keine anderen Kanten benutzen.  Sicherungen, Elkos und Block I liegen direkt dahinter, damit die Wege kurz bleiben;
+12 V kommen von X1 und müssen deshalb einmal quer über die Karte.

* **Ausziehlöcher:** K1520-Karten haben an der Rückseite quadratische Löcher für das Ausziehwerkzeug.  Die neue Karte bekommt sie auch; Maße M9 und M10 unten.
* **An beiden Enden der Rückkante mindestens 30 mm frei** von Steckern, LEDs und hohen Bauteilen.  Von 215 mm bleiben 155 mm; gebraucht werden rund 125 mm
  (*geschätzt:* IDE-Stecker 58, Laufwerksanschluss 14, LED-Stiftleiste 6, neun LEDs im Raster 5,08 etwa 46).
* **Überstand** über die Rückkante ist unkritisch, hinter den Karten ist genug Platz.  Die Gehäuse von X3, X4, X5 und der LEDs dürfen deshalb überstehen (Vorgabe 2026-12-22);
  auf der Karte brauchen nur ihre Anschlüsse Platz: Stift 1 von X3 liegt 4,9 mm vor der Kante, der von X4 4,0 (der Körper sitzt damit ganz auf der Karte, nur der Steckbereich steht über), die LEDs 2,2.

**Mechanische Maße** in mm, *vom Inhaber an einer Originalkarte nachgemessen (2026-12-22)*.  Blick auf die Bestückungsseite, Rückseite oben: X1 links, X2 rechts.

| | Maß | Wert |
|---|---|---|
| M1 | Breite der Leiterplatte | 215 |
| M2 | Tiefe der Leiterplatte ohne Stecker | 170 |
| M3 | Befestigungslöcher eines Steckers, Mitte zu Mitte | 82,5 |
| M4 | rechtes Loch von X1 bis linkes Loch von X2 | 37,5 (Steckermitten 120) |
| M5 | äußeres Loch bis Seitenkante | 6,25 (aus M1, M3, M4 gerechnet; gemessen "etwa 6") |
| M6 | Befestigungsloch bis Steckkante | 5 |
| M7 | Befestigungsloch bis zum nächsten Lötstift, beide Enden | 6,25 |
| M8 | Aussparung zwischen X1 und X2, Breite x Tiefe | 20 x 10,5 |
| M9 | Ausziehloch, quadratisch, Kantenlänge | 3,5 |
| M10 | Mitte des Ausziehlochs bis Seitenkante und Rückkante | 5 |
| M11 | Streifen an beiden Seitenkanten ohne Leiterbahnen, Masseflächen und Bauteile, beide Lagen (Metall-Führungsschiene greift etwa 3 mm) | 4 |

M2 ist unkritisch: bei Platzmangel darf die Karte länger werden (überlange Karten sind im K1520 nicht unüblich), kürzer ginge auch, erschwert aber das Herausziehen.
Stecker X1, X2, ebenfalls gemessen: Kartenkante bis zur ersten Stiftreihe 12,5, Befestigungsloch bis zur ersten Reihe 7,5, Reihenabstand 5, Stiftdicke 0,7 (Bohrung 1,0).

**Reihen A und C.**  TGL 37271/01 Bild 12: Reihe A liegt näher an der Leiterplatte, C darüber.  Beim abgewinkelten Stecker enden die oberen Stifte in der hinteren Lötreihe
(auf dem Foto der 062-9005 zu sehen), also ist die **vordere Lötreihe, näher am Steckergesicht, Reihe A**.  So ist das Footprint gezeichnet.  *Vom Inhaber bestätigt, geklärt (2026-12-23).*

Platzierung nach Blöcken ebenfalls per Skript, zweilagig mit Masse- und 5-V-Gitter; Verdrahtung mit Autorouter und Nacharbeit von Hand, danach DRC.
