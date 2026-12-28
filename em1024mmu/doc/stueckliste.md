# EM1024/MMU: Stückliste

Stand: 2026-12-28 (schnellere Teile fuer 4 MHz, `busstecker_alternative.md`; X11; R303, R304 mit 680 Ohm; U502 für 8 MHz), zu `konzept_v2.md` (acht GALs, 47 Gehäuse).  Schaltkreise folgen aus dem Konzept.  Widerstände, Kondensatoren und Steckverbinder sind **Planungswerte** und
werden erst mit dem Schaltplan endgültig.  Preise und Lieferanten: `bom.md`.  Blöcke: K = Kern (RAM-Disk), Z = U8001 mit MMU, I = GIDE + RTC.

## Schaltkreise

| Typ | Gehäuse | K | Z | I | Summe | Funktion |
|---|---|---|---|---|---|---|
| ATF22V10C-15 | DIP-24 schmal | 2 | 4 | | **6** | K: IODEC, RAMCTL; Z: STATUS, SEGSEL, MAPCTL, MODE |
| ATF22V10C-10 | DIP-24 schmal | 1 | | 1 | **2** | K: KCTL (U102); I: GIDE (U601) |
| Z8001 / UB8001 | DIP-48 | | 1 | | **1** | CPU |
| PIO 4 MHz: UA855D oder Z84C2006 | DIP-40 | 1 | | | **1** | Steuer-PIO |
| AS6C4008-55 | DIP-32 breit | 2 | | | **2** | Hauptspeicher 2 x 512 KB |
| SRAM 32K x 8 oder 8K x 8, <= 25 ns, 5 V (71256SA15, AS7C256C-15, Cache-SRAM) | DIP-28 schmal | 1 | 2 | | **3** | K: Attributspeicher; Z: Abbildung, Schutz |
| 74ABT245 | DIP-20 | 3 | 2 | | **5** | K: K1520-Datentreiber, 2 x U880-Speicherdaten; Z: 2 x AD-Puffer |
| 74HCT245 | DIP-20 | | 2 | | **2** | 2 x Tabellenfenster (U507, U508) |
| 74HCT244 | DIP-20 | 4 | 1 | | **5** | K: 3 x U880-Adressen, Rücklesen Attribut und B0H; Z: Durchreiche |
| 74HCT574 | DIP-20 | | 5 | | **5** | A34 Vektor, A35 Status-16, A36 Status-8, 2 x Fehlerlatch |
| 74ACT573 | DIP-20 | 1 | | | **1** | K: Seitenlatch U202; kein HCT, sonst kommt `/MEMDI` zu spät |
| 74HCT573 | DIP-20 | | 2 | | **2** | Z: Adresslatch U8001 |
| 74HCT273 | DIP-20 | 1 | 2 | | **3** | K: Latch B0H; Z: A33 Steuer-16, Mapperregister |
| 74AHCT240 | DIP-20 | 1 | | | **1** | Schreibdaten Attributspeicher, vier Inverter |
| 74ACT74 | DIP-14 | 1 | 3 | | **4** | K: 8/16-FF, INT-FF; Z: Taktteiler, RESET/WAIT-Synchronisation, VT/SEGT |
| 74HCT646 | DIP-24 schmal | | | 2 | **2** | IDE-Daten, Zwischenspeicher |
| RTC 72421 | DIP-18 | | | 1 | **1** | Uhr mit eingebautem Quarz |
| Quarzoszillator 16 MHz, 5 V | DIP-14/8 | | 1 | | **1** | Takt U8001 |
| **Summe** | | **18** | **25** | **4** | **47** | |

**Variante `em256`** (256 KB, ohne MMU, ohne Block I): 33 Schaltkreise.  Gegenüber K und Z entfallen 1 x ATF22V10C, 2 x schnelles SRAM, 2 x 74HCT245, 1 x 74HCT244, 2 x 74HCT574, 1 x 74HCT273, 1 x 74ACT74
und zehn 100 nF; Haupt-RAM wahlweise 2 x AS6C1008 (DIP-32, 128K x 8).  Dazu neun Drähte, Lötbrücke JP301: `em256.md`.

**Mit 4 MB** (`voll4m`, Entwurf): die beiden AS6C4008 entfallen.  Dafür eine RAM-Platine mit 2 x LY62W20488ML-55LLI, 2 x 100 nF (SMD 0805) und 44 Stiften, auf der Hauptplatine R303 und R304 (je 680 Ohm), dazu MAPCTL in eigener Fassung: `ram4m.md`.

## Fassungen (empfohlen: alle)

| Fassung | K | Z | I | Summe |
|---|---|---|---|---|
| DIP-48 | | 1 | | 1 |
| DIP-40 | 1 | | | 1 |
| DIP-32 breit | 2 | | | 2 |
| DIP-28 schmal | 1 | 2 | | 3 |
| DIP-24 schmal | 3 | 4 | 3 | 10 |
| DIP-20 | 10 | 14 | | 24 |
| DIP-18 | | | 1 | 1 |
| DIP-14 (mit Oszillator) | 1 | 4 | | 5 |

Mindestens GALs, CPU, PIO, SRAMs, RTC und Oszillator gehören in Fassungen (GAL MODE wird bei der Inbetriebnahme getauscht).

## Passive und mechanische Teile (Planungswerte)

| Teil | Block | Anzahl |
|---|---|---|
| Kondensator 100 nF keramisch, je Schaltkreis einer, CPU und Haupt-SRAM je ein zweiter | alle | 50 |
| Elko 47 uF / 16 V (Einspeisung X1, X2, IDE) | K, I | 3 |
| Widerstandsnetz SIP-9 10 kOhm: BD0..15 (2), Pull-up (2), Pull-down und LA12..15 (1) | K | 5 |
| Widerstandsnetz SIP-9 4,7 kOhm: KD0..7 | K | 1 |
| LED 3 mm, 2 mA, abgewinkelt an der Rückseite der Karte: +5 V, 8-BIT, RAM EIN, TEST (K); RUN, INT, MMU, SEGT (Z); HDD (I) | alle | 9 |
| Vorwiderstand für LEDs: 1,5 kOhm (8), 2,7 kOhm für RAM EIN (1) | alle | 9 |
| Widerstand 33 Ohm, IDE-Datenleitungen (oder zwei DIP-16-Netze) | I | 16 |
| Widerstand 1 kOhm (IORDY nach 5 V), 5,6 kOhm (DMARQ nach Masse) | I | je 1 |
| Widerstand 10 kOhm (IDE D7 nach Masse, `/DMACK` nach 5 V) | I | 2 |
| Widerstand 22 kOhm (`SG0P`, `SG1P` nach Masse), RM 7,62 mm | K | 2 |
| Widerstand 680 Ohm (R303, R304: `MA20`, `MA21` für den U880), RM 7,62 mm; nur mit 4 MB nötig, schadet sonst nicht | Z | 2 |
| Widerstand 33 Ohm, Taktleitung | Z | 1 |
| Schottky-Diode BAT43 o. ä., Umschaltung RTC-Versorgung | I | 2 |
| Batterie CR2032 mit Halter, bedrahtet, **liegend** (Kartenhöhe) | I | je 1 |
| Wannenstecker 40-polig (IDE), **abgewinkelt**, Pin 20 über Brücke an 5 V für DOM | I | 1 |
| Laufwerksanschluss 4-polig, RM 2,5 mm, **abgewinkelt** (TE 171826-4), +5 V und +12 V für CF-Adapter oder Festplatte | I | 1 |
| Feinsicherung 5 x 20 mm, T 2 A, mit offenem Halter und Abdeckung (+5 V, +12 V) | I | 2 |
| Elko 47 uF / 25 V (+12 V am Laufwerksanschluss) | I | 1 |
| Stiftleiste 1 x 2, abgewinkelt, und Widerstand 470 Ohm für die HDD-LED am Gehäuse | I | je 1 |
| K1520-Steckverbinder 58-polig, X1 Rechnerbus | K | 1 |
| **Statt X1/X2:** X11, Messerleiste DIN 41612 C 64-polig (a+c), abgewinkelt, Bestueckungsseite; Stifte a1 und a32 kappen (`busstecker_alternative.md`) | K | 1 |
| K1520-Steckverbinder 58-polig, X2 Koppelbus (ohne ihn ist die zweite Interruptkette am Steckplatz unterbrochen) | K | 1 |
| JP401: Stiftleiste 2 x 3, RM 2,54, und zwei Kurzschlussbrücken (Takt 4 oder 8 MHz) | Z | 1 |
| Stiftleisten 2,54 mm für Wickelbrücken: `/INT`, Interruptketten, `/MDI`-`/MDO`, `/MEMDI`, `/BAI`-`/BAO`, `/IODI` | K | etwa 30 Stifte |
| Messstifte: Masse (2), 5 V, CLK, `/RESET` | K, Z | 5 |
| Leiterplatte 215 x 170 mm, zweilagig | K | 1 |
| Drahtbrücke W401 auf der Lötseite: Schaltlitze oder Draht 0,5 mm², isoliert, 19 mm (+5 V, U401 Pin 11 nach C721/C746) | Z | 1 |

**Für 7,37 oder 8 MHz** kommen andere Teile in sieben Fassungen, dazu die CPU; JP401 schaltet um (`takt8.md`):

| Teil für 7,37 oder 8 MHz | Plätze | Anzahl | ersetzt |
|---|---|---|---|
| ATF22V10C-7 | U301, U409, U501, U502 | 4 (`em256`: 3, ohne U502) | ATF22V10C-15; es bleiben 2 (U101, U410) |
| 74ACT574 | U414 | 1 | 74HCT574 |
| 74ACT245 | U507, U508 | 2 (`em256`: 0) | 74HCT245 |
| Z8001, 10-MHz-Sorte | U401 | 1 | Z8001 (4 MHz) |
| Oszillator 14,7456 MHz, nur für 7,37 MHz | U402 | 1 | Oszillator 16 MHz |

## Beim Beschaffen beachten

1. **RTC 72421** ist abgekündigt, nur Restbestand.  Zuerst besorgen oder früh über Ersatz entscheiden.
2. **Keine SMD-Bauteile** (Vorgabe 2026-12-22).  74HCT646 in DIP ist abgekündigt: **vor dem Layout** drei Stück aus Restbestand kaufen (einer Reserve).
3. **Schaltkreisfamilien nicht mischen:** HCT, ABT und ACT wie angegeben; HC statt HCT passt nicht zu den TTL-Pegeln des U8001.
4. **Schnelle SRAMs** nur in schmaler Bauform (300 mil); Pin 26 liegt auf +5 V, Pin 1 auf Masse (`bom.md`).
5. Die originalen K1520-Steckverbinder genau bestimmen (Typ, Rastermaß, Bohrbild), am besten an einer vorhandenen Karte.  EFS-Stecker haben 2,5 mm Raster, nicht 2,54 mm; neu kaum erhältlich.

Nicht enthalten: Programmiergerät für die GALs, IDE-Kabel und Platte/DOM.
