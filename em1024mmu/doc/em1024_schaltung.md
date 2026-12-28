# EM1024 neu: Detailplanung der Einkartenfassung mit GALs (Variante E)

> **Teilweise überholt (2026-12-21).**  Bestückungsblöcke, GAL-Aufteilung und Diagnose stehen in [`konzept_v2.md`](konzept_v2.md); verbindlich für die Logik sind
> die Quellen `em1024mmu/gal/*.pld`.  Die GAL-Gleichungen in Abschnitt 4 und 8.2 unten sind der alte Stand und enthalten die in `konzept_v2.md` Abschnitt 2 genannten Fehler.
> Weiter gültig: Datenwege (3), Zeitrechnung (6), Modellabgleich (7).

Stand: 2026-12-18.  **Entwurf ohne Schaltplan und Layout**; Pinbelegungen der GALs sind Zuteilungen auf Funktionsebene, keine Pinnummern.
Grundlagen: `em1024mmu/doc/mmu_studie.md` 4.7 (Mapper), 4.7.1 (Tabellenfenster), 4.7.2 (Option G), 4.8 (Zeitrechnung), 4.9 (Variante E);
`em1024mmu/doc/em_steuerkarte_bauteile.md` (Bauteile der Steuerkarte); Originalschaltung `doc/referenz/a5120_16.md` Abschn. 7; Emulatormodell
`k1520emu: doc/design/42_em1024.md` (EM1024) und `doc/design/52_em1024_mapper.md` (Mapper, Zweig `em1024-mapper`, Stand `85995ca8`).

**Ziel:** eine K1520-Karte mit U8001, 1 MB SRAM, Mapper mit Schutz; fuer die Software **gleich der EM256** (Ports A8H..AFH, Register A33..A36, Attributspeicher,
Segmentweiche, Einzelbefehlszaehler, Betriebsartensteuerung) plus EM1024-Segmentlatch B0H plus Mapper.  Kein DRAM, daher kein Refresh, kein Eigenrefresh, kein `RU`, keine Paritaet.
Kein Kreuztausch mit Originalkarten.

Schreibweise: `/X` = aktiv L.  Gleichungen in CUPL-Art: `!` nicht, `&` und, `#` oder.  `M8` = Betriebsart 8 Bit (A29 Q = 1, wie Original `8/16`).
Z8001-Signale: `R/W` (H = Lesen), `B/W` (H = Byte), `N/S` (H = Normalbetrieb), ST3..ST0 Status.

## 1. Blockbild

```
                 +--------------------------------------------------------------+
 U8001 AD0..15 --| 2 x 74ABT245 (AD-Puffer, DIR = !(DS & R/W), /E = M8)          |
                 +---------------------------+----------------------------------+
                                             | BD0..15 (Kartenbus)
        +-------------+----------+-----------+-----------+-----------+------------------+
        |             |          |           |           |           |                  |
   2 x 573 (LE=AS)  A33 273   A34/A35/A36  2 x AS6C4008  Tabellen-245 x2   Fehlerlatch 2 x 574
   LA0..LA15        A35 574   574           (H: BD8-15,    |       |
        |                                   L: BD0-7)    Abb.-SRAM Schutz-SRAM (AS7C256C-15)
        |  MA1..MA11 (Latch-OE = M8)            ^ MA1..19        | P12..19     | PV PW PX
        +-------------------------------------->|<---------------+ (= MA12..19)
                                                |<-- Durchreiche 244 (LA12..15, SG0..3)
                                                |<-- U880-Adressen 3 x 244 (AB1..13, A14-8, A15-8, SG0P..SG3P)
 K1520-Bus: DB0..7 --- 2 x 74ABT245 --- BD8-15 / BD0-7      (U880-Speicherzugriff)
            DB0..7 --- 74ABT245 (A11) --- KD0..7 --- PIO U855, A35/A22/B0H lesen, A34/A36/A22/B0H schreiben
            AB0..15, /MREQ /IORQ /RD /WR /M1 /RFSH, /MDI -> GAL G7/G8;  RDY, /MEMDI -> 74LS03 (offener Kollektor)
```

## 2. Stueckliste (44 Gehaeuse mit Schutz, 39 ohne)

| Nr | Typ | Anzahl | Funktion | Original |
|---|---|---|---|---|
| 1 | Z8001 / UB8001 | 1 | CPU | A37 |
| 2 | U855 / Z84C20 | 1 | Steuer-PIO | A32 |
| 3 | Oszillator 16 MHz | 1 | Takt | Quarz + A55 |
| 4 | 74ACT74 | 4 | 2 FF Teiler :4 (CPU-Takt), Resetsynchronisation, A29 (8/16), INT-FF (A34), VT (Verstoss abtasten), SEGT-FF, 1 frei | A55, A29, A34-Teil, -- |
| 5 | 74ABT245 | 2 | AD-Puffer U8001 <-> Kartenbus BD | A43, A52 |
| 6 | 74HCT573 | 2 | Adresslatch LA0..LA15 (U8001), Ausgaenge = MA1..MA11 + interne LA | A44 + Speicherkarte A13/A14 |
| 7 | 74HCT244 | 3 | U880-Adressen auf MA1..MA19 (OE = !M8) | Speicherkarte A15/A16 |
| 8 | AS6C4008-55 | 2 | Hauptspeicher 2 x 512 KB (H = gerade Bytes, L = ungerade) | 36 DRAM |
| 9 | 74ABT245 | 2 | U880-Daten K1520-DB <-> BD8-15 / BD0-7 | Speicherkarte A55..A59 |
| 10 | 74ABT245 | 1 | A11: K1520-DB <-> KD (E/A-Verkehr der Karte) | A11 |
| 11 | 74LS03 | 1 | RDY, /MEMDI auf den K1520-Bus (offener Kollektor) | A17 |
| 12 | 74HCT273 | 1 | A33 Steuer-16 (U8001 schreibt BD0-7, /MR = RESET16) | A33 |
| 13 | 74HCT574 | 3 | A34 Vektor (U880 schreibt, OE = VI-Quittung), A35 Status-16, A36 Status-8 | A34, A35, A36 |
| 14 | AS7C256C-15 | 1 | Attributspeicher (A0..A3 benutzt) | A22 (74189) |
| 15 | 74HCT573 | 1 | Seitenlatch AB12..15 fuer den Attributspeicher | A13 |
| 16 | 74HCT240 | 1 | Teil 1: Attribut-Schreibdaten invertiert (KD0..3 -> SRAM); Teil 2: Inverter `AS`, `!M8` | -- |
| 17 | 74HCT244 | 1 | Teil 1: Attribut ruecklesen; Teil 2: B0H ruecklesen | A12 |
| 18 | 74HCT273 | 1 | Segmentlatch B0H (SG2P, SG3P; /MR = K1520-RESET) | EM1024 |
| 19 | AS7C256C-15 | 1 | Abbildungs-SRAM (Index 13 Bit -> Seite P12..P19) | Mapper |
| 20 | AS7C256C-15 | 1 | Schutz-SRAM (V, W, X) -- *Option* | Mapper |
| 21 | 74HCT245 | 2 | Tabellenfenster: BD8-15 <-> Abbildungs-SRAM, BD0-7 <-> Schutz-SRAM (zweiter nur mit Schutz) | Mapper |
| 22 | 74HCT244 | 1 | Durchreiche LA12..15, SG0..3 -> MA12..19 (unabgebildet) | Mapper |
| 23 | 74HCT574 | 2 | Fehlerlatch (Seite/Segment, Art des Verstosses), OE = `SIN` -- *Option* | Mapper |
| 24 | ATF22V10C-15 | 8 | G1..G8 (Abschnitt 4) | 23 Gatter, 4 x 8205, 74253, A53, A54, A19 ... |

**Typen: 15** -- Z8001, U855, Oszillator, 74ACT74, 74ABT245, 74HCT245, 74HCT573, 74HCT244, 74HCT273, 74HCT574, 74HCT240, 74LS03, AS6C4008, AS7C256C-15, ATF22V10C.
**Berichtigung gegen `mmu_studie.md` 4.9 (dort "etwa 39"):** die Detailplanung braucht 44 mit Schutz -- die AD-Puffer bleiben (Last am NMOS-U8001, s. 6),
der Fehlerlatch (2), der zweite Tabellen-245 und ein vierter 74ACT74 (Abtast-FF fuer SEGT, Abschnitt 6) kamen in der Schaetzung nicht vor.  Ohne Schutz-Option (Schutz-SRAM, Tabellen-245 Nr. 2, Fehlerlatch 2 x, ein 74ACT74) 39.

Widerstandsnetze: Pull-ups an PIO-B-Ausgaengen wie Original (R4), an `/MDI`, `/TRQ8`, `RESET16`; 10-kOhm-Netze an LA0..15 und BD0..15 (schwebende CMOS-Eingaenge im 8-Bit-Betrieb,
wenn Latch und Puffer hochohmig sind); `SG0P` und `SG1P` ueber je 22 kOhm (R301, R302) nach Masse.  Die ATF22V10C haben Pin-Keeper (Datenblatt 0735U Kap. 8).

## 3. Datenwege

**U8001-Speicherzyklus, unabgebildet** (nur bei `MAPEN = 0`): AD -> Puffer -> BD -> Latch (LE = AS) -> LA1..LA11 = MA1..MA11; MA12..MA19 aus der Durchreiche
(LA12..15, SG0..3 aus der Segmentweiche G4).  Byte: `LA0` und `B/W` waehlen `/CEH`/`/CEL` (gerade Adresse = oberes Byte = H, wie EM256 big-endian).  Daten direkt BD <-> SRAM.

**U8001-Speicherzyklus, abgebildet** (`MAPEN = 1`: jeder Speicherzyklus, Status 8..D, im Normal- und im Systembetrieb, ausser dem Tabellenfenster; der Systembetrieb seit 2026-12-24 ganz, `segsel_systemdaten.md`,
vorher nur das Befehlsholen in Segment 0; `SN4`/`SN5` sind nicht verdrahtet): Index an das Abbildungs-SRAM = `LA12..15` (A0..A3), `SG0..3` (A4..A7), `IDX8` (A8: I/D),
`CTX0..3` (A9..A12); seine Ausgaenge treiben MA12..MA19; Durchreiche aus.  Mit `PROTEN` liest G6 parallel V/W/X und sperrt `/WE`/`/CE` (`BLOCK`), meldet den Verstoss (`VIOLM`, abgetastet in T2, Abschnitt 6).

**Tabellenfenster** (Systembetrieb, Speicherzyklus, SN6 = 1, unabhaengig von `MAPEN`): Hauptspeicher aus; Index wie oben, aber `IDX8 = LA11` und `SG0..3 = SN0..3`;
gerades Byte = Abbildungs-SRAM ueber Tabellen-245 auf BD8-15, ungerades = Schutz-SRAM auf BD0-7; Wort = beide.

**U880-Speicherzugriff** (8-Bit-Betrieb, Seite im Attributspeicher freigegeben): AB1..AB13, A14-8, A15-8, SG0P..SG3P ueber 3 x 244 auf MA1..MA19 (Latch und Durchreiche hochohmig),
`AB0` waehlt H/L, Daten K1520-DB <-> ABT245 <-> BD8-15 bzw. BD0-7.  Zellenformel wie EM1024: `SG3P..SG0P * 64K + (A15-8, A14-8, AB13..0)`; mit 4 MB `SG5P..SG0P * 64K + ...`, `SG4P` und `SG5P` über je 680 Ohm (R303, R304) auf `MA20` und `MA21` (ram4m.md).

**U880-E/A** A8H..AFH, B0H: K1520-DB <-> A11 <-> KD; Register, PIO, Attributspeicher, B0H am KD-Bus.  AB8..15 werden wie im Original nicht dekodiert.

## 4. Die GALs (ATF22V10C: 12 Eingaenge einschliesslich Pin 1, 10 Ein-/Ausgaenge; Register an Pin 1 getaktet, gemeinsames asynchrones Ruecksetzen `AR`)

Statuscodes: `S2 = !ST3&!ST2&ST1&!ST0` (Standard-E/A), `S3` Spezial-E/A, `S4` SEGT-Quittung, `S6` NVI-Quittung, `S7` VI-Quittung, `S9` Stapel;
Speicher `MEM = ST3 & !(ST2&ST1)` (8..D: Daten, Stapel, EPU-Daten/-Stapel, Befehlsholen).  Alle U8001-Terme mit `!M8` (im 8-Bit-Betrieb schweben die Statusleitungen, BUSAK).

### G1 STATUS (kombinatorisch) -- ersetzt Statusdecoder A45/A46 (2 x 8205), Teile von A47/A48/A310

Ein: ST0..ST3, /DS, R/W, LA7, M8, WIN, LA11, RESET16 (11).  Aus (10):
```
MEMC     = !M8 & MEM                                  ! Speicherzyklus U8001
INSTR    = !M8 & ST3 & ST2 & !ST1                      ! Befehlsholen 1100/1101 (auch LDR/LDAR)
IDX8     = WIN & LA11 # !WIN & INSTR                   ! I/D-Indexbit, im Fenster aus A11
!/WRA33  = !M8 & S2 & DS & !R/W & LA7                  ! Takt A33 + A35 (wie Original: nur AD7)
!/RDA36  = !M8 & S2 & DS & R/W & LA7                   ! A36 auf BD8-15
!/VIACK  = !M8 & S7 & DS                               ! A34 auf BD0-7
!/INTCLR = !M8 & S7 & DS # RESET16                     ! INT-FF loeschen
!/SPW    = !M8 & S3 & DS & !R/W                        ! Takt Mapper-Register (G3)
!/SPR    = !M8 & S3 & DS & R/W                         ! Fehlerlatch auf BD (SIN)
!/SEGTCLR= !M8 & S4 & DS # RESET16                     ! SEGT-FF loeschen
```

### G2 EINZELSCHRITT + BETRIEBSART (Register, Takt Pin 1 = `/DS`, steigende Flanke = Ende jedes U8001-Zyklus) -- ersetzt A53 (74193), A54, A212/A310/A311-Teile

Ein: /DS (Takt), ST0..ST3, M8, A33B3, MO, /TRQ8, /BUSAK, RESET16 (11).  Aus (8): Q0..Q3, ZAEHLT (Register), /NVI, /BUSRQ, A29R.
```
LOAD     = !M8 & S6                                    ! NVI-Quittung: Vorlast 11 (= X12 am Geraet, G3-Messung), fest im JEDEC
STK      = !M8 & S9                                    ! Stapelzyklus
Q[3:0].d = LOAD ? 1011b : (STK & ZAEHLT ? Q-1 : Q)    ! Abwaertszaehler
ZAEHLT.d = LOAD ? A33B3 : (ZAEHLT # A33B3)             ! Selbsthaltung A54 (Modell em.cpp: Setzen mit Bit 3, Laden bei der Quittung)
/NVI     = Q3                                          ! NVI = !QD
TREN     = !MO ;  TRQ8 = !/TRQ8 ;  BUSAK = !/BUSAK
!/BUSRQ  = TREN & TRQ8
A29R     = !( !(TREN & BUSAK & TRQ8) & !RESET16 )      ! /R von A29 (74ACT74), wie Original A310/06, A212/03
```
Kein `AR` (A53/A54 werden im Original von RESET16 nicht beruehrt).  Abweichung: Laden synchron am Ende der Quittung statt asynchron waehrend `/DS` -- *pruefen*, ob NVI
rechtzeitig zurueckgeht (die CPU tastet am Befehlsende ab, nach den Stapelzyklen der Quittung).

### G3 MAPPER-REGISTER (Register, Takt Pin 1 = `/SPW`, `AR` = RESET16)

Ein: /SPW (Takt), BD0..BD4, BD6, RESET16, N/S, SN6, MEMC (10).  Aus (8):
```
CTX[3:0].d = BD[3:0] ; MAPEN.d = BD4 ; PROTEN.d = BD6  ! Bits 5, 7 werden nicht gespeichert
AR         = RESET16
WIN        = MEMC & !N/S & SN6                         ! Tabellenfenster, unabhaengig von MAPEN, SN4/SN5 egal
MAPACT     = MEMC & N/S & MAPEN                        ! abgebildeter Zyklus
           # MEMC & !N/S & MAPEN & !SN6                 ! seit 2026-12-24: auch der ganze Systembetrieb
```
Datenhaltezeit nach `/DS` steigend gegen die GAL-Laufzeit von `/SPW` pruefen (Takt kommt ~15 ns nach `/DS`).

### G4 SEGMENTWEICHE + DURCHREICHE (kombinatorisch) -- ersetzt A42 (74253), A41 (74257)

**Seit 2026-12-24 mit Speicher:** SN gilt nur bis 20 ns nach Beginn von T2.  `WIN`, `MAPACT` und die von SN abhaengigen Teile von `SG0..3` halten sich deshalb ueber Rueckfuehrung,
durchlaessig bei `/AS` = L; Eingang `/AS` statt `M8`, Durchreiche `!/OEBYP = MEMC & !MAPEN & !WIN` (`MEMC` enthaelt `!M8`; `gal_zeitterme.md` Z8).  Massgeblich ist `gal/segsel.pld`; die Gleichungen hier zeigen nur die Auswahl.

Ein: A33B5, A33B6, A33B7, INSTR, N/S, SN0..SN3, SN6, MEMC, MAPEN, LA11, /AS.  Aus (5):
```
MODE2    = A33B7 & A33B6 ;  MODE1 = A33B7 & !A33B6 ;  MODE0 = !A33B7
SG0      = WIN & SN0 # !WIN & (MODE0 & A33B5 # MODE1 & INSTR # MODE2 & SN0)
SG1      = WIN & SN1 # !WIN & (MODE0 & A33B6 # MODE1 & N/S   # MODE2 & SN1)
SG2      = (WIN # MODE2) & SN2                          ! EM1024: Segmente 4..15 nur Modus 2
SG3      = (WIN # MODE2) & SN3
!/OEBYP  = MEMC & !MAPEN & !WIN                          ! Durchreiche treibt MA12..19
```
Das U880-Fenster nutzt die Weiche nicht (eigene 244); A41 entfaellt, weil U880- und U8001-Adressen getrennte Treiber haben.

### G5 HAUPTSPEICHER (kombinatorisch) -- ersetzt Ablaufsteuerung/RAS-Decoder der Speicherkarte

Ein: MEMC, /DS, R/W, B/W, LA0, /MREQ8, AB0, /RD, /WR8, WIN, BLOCK (11).  Aus (7):
```
SEL16    = MEMC & !WIN & !BLOCK
SEL8     = !/MREQ8
!/CEH    = SEL16 & (!B/W # !LA0) # SEL8 & !AB0          ! gerades Byte
!/CEL    = SEL16 & (!B/W #  LA0) # SEL8 &  AB0
!/OEM    = SEL16 & R/W & DS # SEL8 & !/RD
!/WEM    = SEL16 & !R/W & DS # SEL8 & !/WR8              ! ein /WE fuer beide SRAMs, Byteauswahl ueber /CE
!/OEDH   = SEL8 & !AB0 ;  !/OEDL = SEL8 & AB0            ! U880-Datentreiber (DIR = /RD); in ramctl.pld halten sie sich bis zum Ende von /WEM
DIRAD    = !(DS & R/W)                                   ! AD-Puffer: zur Karte ausser beim Lesen
```

### G6 MAPPER-STEUERUNG UND SCHUTZ (kombinatorisch)

Ein: WIN, MAPACT, PROTEN, /DS, R/W, B/W, LA0, PV, PW, PX, /MREQ, SEGTQ (12).  Aus (8):
```
!/OEMAP  = MAPACT # WIN & R/W                            ! Abbildungs-SRAM treibt P12..19
!/WEMAP  = WIN & !R/W & DS & (!B/W # !LA0)
!/OEPROT = !(WIN & !R/W)                                 ! ausser beim Beschreiben; mit 4 MB (ram4m.md) nur in abgebildeten Zyklen und im Tabellenfenster
!/WEPROT = WIN & !R/W & DS & (!B/W # LA0)
!/E245M  = WIN & DS & (!B/W # !LA0) ;  !/E245P = WIN & DS & (!B/W # LA0)   ! DIR = R/W; in mapctl.pld halten sie sich bis zum Ende von /WEMAP, /WEPROT
BAD      = !PV # !R/W & !PW
BLOCK    = MAPACT & PROTEN & BAD                         ! Zugriff unterdruecken (/CE, /WE)
VIOLM    = MAPACT & PROTEN & (BAD # PX & !SEGTQ) & !/MREQ ! D des Abtast-FF VT; ohne DS, damit auch Schreibverstoesse rechtzeitig (Abschnitt 6);
                                                         ! reine X-Warnung laedt den Fehlerlatch nicht nach, solange SEGT ansteht
```
`/CE` beider Mapper-SRAMs fest L.

### G7 E/A-DEKODER U880 (kombinatorisch) -- ersetzt A14 (8205) und Gatter

Ein: /IORQ, /M1, /RD, /WR, AB0..AB7 (12).  Aus (10):
```
IOA      = !/IORQ & /M1 & AB[7:3] = 10101b               ! A8H..AFH
IOB0     = !/IORQ & /M1 & AB[7:0] = B0H
!/CSPIO  = IOA & !AB2                                    ! A8H..ABH (PIO nutzt AB0 = B/A, AB1 = C/D)
!/WR36   = IOA & AB[2:0]=100b & !/WR   ! ACH            !/WR34 = IOA & AB[2:0]=101b & !/WR   ! ADH
!/RD35   = IOA & AB[2:0]=110b & !/RD   ! AEH
!/WR22   = IOA & AB[2:0]=111b & !/WR   ! AFH  !/RD22 = IOA & AB[2:0]=111b & !/RD
!/WRB0   = IOB0 & !/WR ;  !/RDB0 = IOB0 & !/RD
!/OE11   = IOA # IOB0                                    ! A11 frei (DIR = /RD)
IORDY    = IOA # IOB0
```
Portaufteilung wie `a5120_16.md` 7.2 (ADH = Vektor, ACH = Status-8, AEH = Status-16 lesen, AFH = Attribut); vor dem Brennen gegen die Tabelle im Emulator (`em.cpp`) pruefen.

### G8 U880-SPEICHER UND K1520-STEUERUNG (kombinatorisch) -- ersetzt A310/A210/A26/A112/A311/A16/A23-Teile

Ein: M8, PEN, WEA, /RAMEN, /MREQ, /RFSH, /MDI, /WR, /M1, /RST (10).  Aus (7):
```
MEN      = M8 & PEN & !/RAMEN                            ! Original MEN = !(8/16 & PEN & RAMEN)
MRQ      = MEN & !/MREQ & /RFSH & /MDI
!/MREQ8  = MRQ ;   !/WR8 = MRQ & !/WR & WEA              ! Schreiben nur mit Attribut WE
MEMDIo   = MEN & /MDI   (an 74LS03 -> /MEMDI) ;   !/MDO = MEN & /MDI
MRDY     = MRQ          (an 74LS03 -> RDY, verdrahtet mit IORDY)
LE13     = /MREQ                                         ! Seitenlatch durchlaessig ausserhalb von Speicherzyklen
A29CLK   = !/M1 # !/RST                                  ! Takt A29 = M1 v RST (A16)
```
`PEN`, `WEA` kommen aus dem Attributspeicher mit **derselben Polaritaet wie die 74189-Ausgaenge**: die Schreibdaten laufen durch den invertierenden 240, das SRAM speichert also
`/D` wie der 189 ausgibt; Ruecklesen nicht invertierend (244) liefert wie das Original "negiert".  `LE13` vereinfacht die Originalfreigabe (A19/A23, "haelt nur waehrend ...",
`a5120_16.md` Z. 858) -- gegen das Emulatormodell (`last_mem_page_`) pruefen.  Polaritaet von RDY/MEMDI am K1520-Bus wie Original A17.

## 5. Diskrete Flipflops (4 x 74ACT74)

| FF | D / Takt | /S | /R | Ausgang |
|---|---|---|---|---|
| T1, T2 | Teiler :2 und :4 vom 16-MHz-Oszillator | -- | -- | ueber JP401 (4 oder 8 MHz, `takt8.md`): CLK U8001 (AC-Pegel bis VCC) und `NCLK` fuer VT, SEGT |
| RS | D = RESET16, Takt CLK | -- | -- | RESET16 synchron -> `/RES` U8001, A33 `/MR`, G1, G3 |
| A29 | D = H, Takt `A29CLK` (G8) | `!RESET16` | `A29R` (G2) | Q = M8 (8-Bit-Betrieb), LED V2 |
| INT | D = H, Takt `/WR34` (Ende Schreiben ADH) | -- | `/INTCLR` (G1) | `/VI` an U8001 und PIO A3 |
| VT | D = `VIOLM` (G6), Takt CLK fallend (`NCLK`) | -- | -- | Q taktet den Fehlerlatch (2 x 574) |
| SEGT | D = `VIOLM`, Takt CLK fallend (`NCLK`) | eigenes /Q (haelt sich) | `/SEGTCLR` (G1) | /Q -> `/SEGT` U8001 |

## 6. Zeitrechnung der kritischen Pfade (2026-12-18)

**Werte.**  U8001 4 MHz aus `k1520emu: doc/trascripted/CPU_U8001_8002.md` Tabelle der dynamischen Kennwerte (gelesen; Nummern wie dort), t_CC = 250 ns.
Bausteine: **Datenblatt-Hoechstwerte aus Kenntnis, vor dem Layout an den Datenblaettern zu bestaetigen**: ATF22V10C-15 t_PD 15, t_CO 10, t_SU 10, t_H 0;
AS7C256C-15 t_AA 15, t_OE 7; AS6C4008-55 t_AA 55, t_OE 30, t_WP 45, t_AS 0, t_DW 25, t_DH 0; 74HCT573 D->Q 38 (85 Grad C); 74ABT245 5; 74ACT74 Takt->Q 10, /S->Q 10, t_SU 3.
Zeitnullpunkt **A** = Adresse am U8001 gueltig; die Statusleitungen sind ebenso frueh gueltig (Nr. 48: >= 50 ns vor `AS` steigend, Adresse Nr. 25: >= 55 ns).

**Index des Mappers (gemeinsam fuer alle Pfade).**  LA12..15: Puffer 5 + Latch 38 = **A+43**.  Laengste Kette ueber die GALs: Status -> G1 `MEMC` (15) bzw. `INSTR` (15) -> G3 `WIN`/`MAPACT` (15)
-> G1 `IDX8` bzw. G4 `SG0..3` (15) = **A+45**.  Index stabil spaetestens **A+45**.

| Pfad | Rechnung | Grenze (U8001 bzw. Baustein) | Reserve |
|---|---|---|---|
| Abgebildetes Lesen, Adresse | Index 45 + `/OEMAP` (G6 nach `MAPACT` 45+15=60, SRAM t_OE 7) = 67 -> Haupt-SRAM t_AA 55 -> BD 122 -> Puffer **127** | Nr. 11 t_dA(DR) 475 | **348** |
| Abgebildetes Lesen, `/OE` | `/DS` fallend -> G5 15 -> t_OE 30 -> Puffer 5 = **50** | Nr. 33 t_dDSR(DR) 205 | **155** |
| Puffer kehrt beim Lesen um | `DIRAD` 15 ns nach `/DS`; zurueck 15 ns nach `/DS` steigend | CPU treibt wieder ab Nr. 13 t_dDS(A) >= 80 | **65**, kein Buskonflikt |
| **Schutz vor `/WE`** (vorher offen) | Index 45 -> Schutz-SRAM 15 -> G6 `BLOCK` 15 = **A+75** | `/DS` faellt (Schreiben) fruehestens A+180 (Nr. 36, Lesen; Schreiben faellt spaeter) | **>= 105** |
| Schreiben, Adresse vor `/WE` | MA stabil A+67, `/WEM` = `/DS` + 15 >= A+195; t_AS 0 | AS6C4008 | **>= 128** (Studie 4.8 hatte 60 ns ohne GALs, mit 573 ohne Puffer -- jetzt groesser, weil `/WE` erst aus `/DS` kommt) |
| Schreiben, Impuls und Daten | `/WEM` so breit wie `/DS` (>= 185, Nr. 40); Daten >= 55 vor `/DS` (Nr. 21), Haltezeit nach `/DS` >= 75 (Nr. 35) | t_WP 45, t_DW 25, t_DH 0 | **140 / >= 55 / >= 60** |
| G3 `/SPW` als Takt | Takt = `/DS` steigend + G1 (<= 15); Daten auf BD bis >= 75 nach `/DS` (Nr. 35, Puffer-Richtung beim Schreiben fest) | t_H 0, t_SU 10 | Halten **>= 60** |
| G2 an `/DS` | Status gueltig bis >= 80 nach `/DS` steigend (Nr. 69) | t_H 0 | **80** |
| Fehlerlatch-Takt | Q von VT in T2/T3 steigend + 10; Eingaenge (LA, SG, PV/PW/PX, R/W) stabil seit A+75 bis Zyklusende | 74HCT574 t_SU ~12 | reichlich |
| NVI (G2 laedt synchron) | NVI geht <= 10 ns nach Ende der Quittung zurueck; abgetastet wird erst am Ende des naechsten Befehls (Handbuch: "zu Beginn des letzten Taktzyklus im letzten Maschinenzyklus") | Nr. 53 t_sVI 110 | **unkritisch**; Zaehlen am Ende jedes Stapelzyklus wie im Original |

**SEGT -- Befund und Aenderung.**  Der U8001 fragt SEGT "zu Beginn des letzten Taktzyklus im letzten Maschinenzyklus eines jeden Befehls" ab (Handbuch, gelesen), also bei T3 steigend
mit 70 ns Setzzeit (Nr. 55).  Der erste Entwurf setzte SEGT mit `DS` (`/VIOLDS`).  Beim **Schreiben** faellt `/DS` erst um T2 fallend (Daten >= 55 ns vorher gueltig, Nr. 14/21):
T2 fallend = 375 ns nach T1 steigend, + bis 70 (Nr. 34) + G6 15 + FF 10 = **470 ns**, gefordert **<= 430** (T3 steigend 500 - 70).  **Zu spaet**: ein Schreibverstoss im letzten
Zyklus eines Befehls (haeufig, z. B. `LD @R1,R0`) loeste den Trap erst nach dem **folgenden** Befehl aus.  Der Z8010 zieht SEGT deshalb in T2 (`z8010_mmu.md` Abschn. 6.3).
**Loesung:** Abtast-FF **VT** (74ACT74) mit `D = VIOLM` (G6, ohne DS, nur bei `/MREQ` aktiv), getaktet mit CLK steigend.  `/MREQ` faellt in T1 (Nr. 18: <= 80 nach T1 fallend = 205)
und steigt erst nach T3 fallend (Nr. 23), ist also nur bei **T2 und T3 steigend** aktiv; bei T2 steigend (250) ist `VIOLM` laengst stabil (Adresse <= 100 nach T1 steigend, Nr. 9,
+ 75 = 175; Reserve 75 gegen t_SU 3).  Kein Abtasten in der Einschwingzeit, daher kein falscher Trap.  VT setzt das SEGT-FF bei **T2 + 20 = 270**, gefordert <= 430: **Reserve 160 ns**
-- fuer Lesen und Schreiben.  Kosten: ein 74ACT74 mehr (VT, ein FF frei), G6 einen Eingang mehr (`/MREQ`).  `BLOCK` bleibt ohne Takt (sperrt `/CE`/`/WE`, beides erst mit DS wirksam).

**AD-Last.**  Mit Puffer sieht der U8001 nur 2 x 74ABT245; ohne Puffer ~15 CMOS-Eingaenge je Leitung (die Zilog-Kennwerte gelten fuer begrenzte Last) -- die Puffer bleiben (wie Original A43/A52).

*Nachtrag 2026-12-23:* `MAPACT` haengt jetzt auch von `INSTR` und `SN` ab.  Die Kette wird dadurch nicht laenger (`INSTR` kommt aus demselben GAL wie `MEMC`, `SN` geht direkt an SEGSEL).
*Gerechnet* mit `tools/em1024/laufzeit.py`: 59 Pruefungen, keine negativ, die kleinste Reserve unveraendert (`K-INTA`: 10,0 ns ohne, 5,4 ns mit den Leitungslaengen aus
`kicad/layout170`); nur `Z-RD-MAP` mit Leitungslaengen 295,6 -> 295,5 ns (Pfad ueber `INSTR`).  `Z-RD-MAP` schliesst das Befehlsholen im Systembetrieb ein (`N/S` ist dort frei).
*Nachtrag 2026-12-24 (`MAPACT` ohne `INSTR` und `SN0..3`, `/OEBYP` aus `MAPEN`):* `Z-RD-MAP` 301,5 ns, `Z-WR-ADR` 174,8 ns (vorher 165,1), alle anderen der 59 Pruefungen unveraendert, keine negativ.
*Nachtrag 2026-12-25:* `WIN` und `SG0..3` ohne `MEMC` (`gal_zeitterme.md` Z9): `Z-SN-SU` 2,7 -> 17,0 ns.  Jetzt 65 Pruefungen, darunter der Taktteiler; keine negativ.  U8001 mit 7,37 oder 8 MHz: `takt8.md`.
*Nachtrag 2026-12-25, zweiter (ersetzt die Loesung oben):* VT und SEGT-FF tasten `VIOLM` beide mit dem **fallenden** CLK ab, in T2 also bei 375 statt 250 ns; SEGT haelt sich ueber `/S`.  Grund und Fehlalarmschutz: `gal_zeitterme.md` Z10.
`Z-VIOL` 18 -> 121 ns, `Z-SEGT` 160 -> 36 ns (4 MHz, mit Leitungslaengen).  66 Pruefungen, keine negativ.

**Ergebnis:** alle Pfade ohne Wartetakt mit mindestens 55 ns Reserve, sobald die Bausteinwerte an den Datenblaettern bestaetigt sind; einzige Aenderung: SEGT ueber das Abtast-FF VT.

## 7. Abgleich mit dem Emulatormodell (Entwurf 52, Stand `85995ca8`)

| Punkt | Emulator | Schaltung | Bewertung |
|---|---|---|---|
| Register schreiben | `SOUT`/`SOUTB`, Status 3, jede Adresse, AD0..7 | G3 an `/SPW`, BD0..4, BD6 | **gleich** |
| Registerbits 0..3 CTX, 4 MAPEN, 6 PROTEN, 5/7 reserviert | ja | ja | **gleich** |
| RESET16 loescht Register und SEGT | ja | `AR` G3, `/SEGTCLR` | **gleich** |
| Index CTX(4) / I/D / Segment(4) / A15..A12 | ja | SRAM-Adresse A12..A0 | **gleich** |
| Abbildung im Normalbetrieb, MAPEN, Status 8..D | ja | `MAPACT` | **gleich** |
| Abbildung im Systembetrieb, alles ausser SN6 = 1 (seit 2026-12-24) | ja | `MAPACT` | **gleich** |
| Fenster: System, SN6, unabhaengig von MAPEN, SN4/SN5 ignoriert | ja | `WIN` | **gleich** |
| Fenster: Segment aus SN0..3 unabhaengig vom Weichenmodus | ja | G4 waehlt bei `WIN` SN0..3 | **gleich** (deshalb in G4 aufgenommen) |
| I/D im Fenster aus A11 | ja | `IDX8` | **gleich** |
| Gerades Byte Seite, ungerades Schutz, Wort beide | ja | G6 | **gleich** |
| Schutz V/W/X, Reihenfolge, X fuehrt aus | ja | `BAD`, `BLOCK`, `VIOLM` | **gleich** |
| SEGT bis Quittung (Status 0100) | ja | SEGT-FF, `/SEGTCLR` | **gleich** |
| **Lesen per `SIN`** | Lesewahl AD2..1: Register + Status, Fehleroffset, Fehlerindex, FFFFH | **nur ein Wort, jede Adresse:** Fehlerlatch | **Abweichung** -- Register-Ruecklesen, Offset-Latch und Lesewahl kosten 3..4 Gehaeuse (Multiplexer, 2 x 574 Offset); der Kernel haelt eine Schattenkopie des Registers, die Seite genuegt fuer Fehlermeldung und Stapelwachstum.  **Empfehlung: Modell vereinfachen.** |
| **Fehlerwort** | Bit 0 VALID, 1 WRITE, 2 I, 3 NOV, 4 NOW, 5 WARN, 6 SEGT ansteht; Index mit Kontext | Rohbits: unteres Byte `SG3..0 | A15..A12`, oberes Byte `1, R/W, I, PV, PW, PX, 0, 0` | **Abweichung** -- Kodierung im Kernel statt in Gattern; Kontext kennt der Kernel |
| **Welcher Verstoss bleibt** | der erste bis zur Quittung | der **letzte** vor der Quittung (574 taktet bei jedem Verstoss), **aber** eine reine X-Warnung ueberschreibt nicht, solange SEGT ansteht (`SEGTQ` an G6, kein Zusatzbaustein; Befund aus dem Modellabgleich: sonst koennte eine Warnung einen unterdrueckten Zugriff verdecken und der Kernel faelschlich nur den Stapel vergroessern) | **Abweichung** -- "erster gewinnt" braucht ein Sperrgatter mit SEGT-Rueckfuehrung (G6 hat keinen Eingang frei).  Fuer die Kernelzwecke gleichwertig; Modell anpassen oder ein Gatter mehr |
| Unterdruecktes Lesen | liefert FFFFH | Bus schwebt (BD-Netze ziehen auf H, *wahrscheinlich* FFFFH) | **gleichwertig**, Software darf sich nicht darauf verlassen (steht so im Entwurf 52) |
| Mapper-SRAMs nach Netz-Ein | Muster FF/00 | **Zufallswerte** | **Abweichung, die Software trifft** -- siehe 7.1 |
| A34-Inhalt bei RESET16 | geloescht | 574 ohne Loeschen, nur INT-FF geloescht | **nicht beobachtbar** (VI-Quittung nur nach neuem Schreiben) |
| Einzelbefehlszaehler | Vorlast bei Quittung, Zaehlen bei Stapelzyklen | G2 synchron | **gleich** im Ergebnis; Zeitpunkt des Ladens s. G2 |
| Refresh / `RU` | nicht modelliert (offener Punkt) | entfaellt in Variante E | **erledigt** fuer diese Fassung; offen nur fuer die Zweikartenfassung |
| B0H lesen `FCH | Latch` | ja | 244 Teil 2: Bits 0,1 Latch, Bit 2 `/WAIT`, Bit 3 `/SEGT` (seit Konzept v2); 4..7 offener Bus (FFH) | **gleich in Bit 0,1**; Bit 2 und 3 liest der Emulator immer als 1, Software maskiert sie |

**Ergebnis:** die Registerschnittstelle, das Tabellenfenster, die Abbildung und der Schutz des Modells sind **mit acht GALs ohne Zusatzaufwand baubar**.  Drei Modellannahmen
sind fuer die Platine zu teuer und sollten im Modell auf die Schaltung zurueckgenommen werden, bevor der Kernel (Stufe M1) darauf aufbaut:
1. `SIN` liefert nur das Fehlerwort (jede Adresse), kein Register-Ruecklesen, kein Offset;
2. Fehlerwort als Rohbits wie oben (Index ohne Kontext);
3. der letzte Verstoss vor der Quittung bleibt im Latch.

**Erledigt (2026-12-18):** das Modell ist angepasst (`k1520emu` `3e672d08`, `664b916d`, gemergt `d404d222`); dazu die Regel "reine X-Warnung laedt den Latch nicht, solange SEGT ansteht" (G6).

### 7.1 Zustand nach dem Einschalten und nach einem Reset (*aus der Schaltung abgelesen, 2026-12-23*)

**Die Speicher der Karte enthalten nach dem Einschalten Zufallswerte, und ein Reset loescht sie nicht.**  Der Emulator ist hier gutmuetiger: er fuellt sie bei Netz-Ein mit festen Werten, ausser mit `--em-zufall SAAT` (a5120emu `main` ab `98299c4f`; gleiche Zahl = gleiche Werte).
Ein vergessener Eintrag faellt deshalb im Emulator ohne diesen Schalter nicht auf und fuehrt auf der Karte zu Fehlern, die bei jedem Einschalten anders aussehen.

| Baustein | nach Netz-Ein | nach Reset | Emulator bei Netz-Ein |
|---|---|---|---|
| **U505 Abbildung, U506 Schutz** (Mapper) | **zufaellig** | **bleibt** | Seite `FFH`, Schutz `00H` |
| U302, U303 Hauptspeicher | zufaellig | bleibt | `FFH` |
| U203 Attributspeicher A22 | zufaellig | bleibt | alle Seiten gesperrt |
| U510, U511 Fehlerlatch (`SIN`) | zufaellig bis zum ersten Verstoss | bleibt | `0000H` |
| U412 Vektor A34, U413 Status-16 A35, U414 Status-8 A36 | zufaellig bis zum ersten Schreiben | bleibt | nicht verlassen (A35: 0) |
| U503 Mapperregister, U411 Steuerregister A33 | 0 (RESET16) | 0, sobald RESET16 aktiv ist | gleich |
| U206 Segmentlatch B0H | 0, wenn beim Einschalten `/RESET` kommt | 0 (`/RESET`) | gleich |
| U509 SEGT, U207 INT, 8/16-Betrieb | kein Trap, keine Anforderung, 8-Bit-Betrieb (RESET16) | ebenso | gleich |

"Reset" ist `/RESET` am K1520-Bus.  Er setzt die PIO zurueck, ihr Port B wird hochohmig, und RN702 zieht RESET16 auf aktiv; so entsteht RESET16 auch nach Netz-Ein.
Schreibt nur die Software RESET16 (Port A9H Bit 4), bleibt B0H stehen.

**Pflichten der Software**

1. **Tabelle vor `MAPEN` fuellen**, fuer jeden Kontext, bevor er benutzt wird: alle 256 Eintraege (16 Segmente x 16 Seiten) **fuer I und fuer D**, nicht benutzte ausdruecklich als ungueltig (V = 0).
   Alle 16 Kontexte sind 8192 Eintraege.  Wortzugriffe schreiben Seite und Schutz zusammen; ein Bytezugriff laesst die andere Haelfte zufaellig.
2. **Nach jedem Start fuellen, auch nach einem Warmstart:** dann stehen dort die Eintraege des vorigen Kernels.  Sie sehen gueltig aus und zeigen auf falsche Seiten.
3. **`PROTEN` = 0 schuetzt nicht vor Zufallswerten:** abgebildet wird trotzdem, dann sind auch Zugriffe ueber ungueltige Eintraege wirksam und koennen den Kernel ueberschreiben.
4. **Der Systembetrieb laeuft bei `MAPEN` = 1 ganz durch den Mapper (seit 2026-12-24): vor `MAPEN` muessen in jedem benutzten Kontext (D, Segment 0) und alle Segmente eingetragen sein,
   die der Kernel als Daten anspricht**, mit V und W.  Fehlt (D, 0), scheitert der erste Stapelzugriff; mit `PROTEN` loest er `SEGT` aus, dessen Rahmen auf denselben Stapel geht.
   Der u-Bereich laesst sich ueber den Eintrag (D, 0, F) wechseln, der neue Eintrag gilt ab dem naechsten Zyklus.
   **Ebenso (I, Segment 0), der auf den Kerneltext zeigen muss**, alle 16 Seiten
   (ausserhalb des Textes ungueltig).  Mit `MAPEN` holt der Kernel seine Befehle ueber diese Eintraege, auch den naechsten Befehl nach dem Setzen, die PSA und `LDR`-Daten
   (Programmraum); die Kopie liegt deshalb am selben Offset wie in Segment 0.  Mit `PROTEN` brauchen diese Eintraege ausserdem gueltige Schutzbits (V = 1, ohne Warnzone),
   sonst loest der Kernel selbst `SEGT` aus.  Fuer den Index zaehlt die Segmentnummer der Segmentweiche (`SG`),
   fuer das Tabellenfenster `SN6` der CPU; der Kernel laeuft in Modus 2 (`A33` = `C0H`), dort ist `SG` = `SN`.
5. **Fehlerwort nur nach einem SEGT-Trap auswerten.**  Vorher ist auch das feste Bit 15 kein Kennzeichen fuer einen Verstoss.
6. **A22 vor `/RAMEN` beschreiben**, alle 16 Seiten, sonst blendet der U880 zufaellige Seiten ein.  Bis dahin haelt RN701 `/RAMEN` auf H.
7. **Gesperrtes Lesen** liefert einen unbestimmten Wert, vermutlich `FFFFH`; B0H nur in Bit 0 und 1 auswerten.
8. Die Uhr (U604) hat ohne Batterie ebenfalls keinen gueltigen Inhalt.

**Pruefen:** Der Emulator mit festem Muster kann diese Fehler nicht zeigen.  Dafuer `--em-zufall SAAT` benutzen
(`k1520dbg`, `boot_trace`; Python und Konfigurationstext `em_zufall`) und jeden Kernel mit mehreren Startzahlen starten.

## 8. Erweiterung: GIDE und RTC auf derselben Karte (Planung 2026-12-18, *Entwurf*)

**Wunsch des Anwenders:** GIDE (IDE-Platte/DOM/CF) und Echtzeituhr RTC 72421 mit auf die Karte, dafuer **ein weiterer GAL (G9)**, Synergien mit den vorhandenen GALs.
**Vorbild und Vertraeglichkeit:** GIDE nach Tilmann Reh, Verhalten wie im Emulator (`k1520emu: doc/design/50_gun_gide.md` Abschn. 3, 4): Ports **Basis+4..+F, Basis D0H**,
RTC an **D5H** mit Registernummer auf **AB8..AB11**, 16-Bit-Datenregister an +8 ueber das Wechsel-FF `LH` (Low-Byte zuerst), Task-File +9..+F setzt `LH` zurueck, +6/+7 = `/CS1`.
Damit laufen die vorhandenen Treiber unveraendert (Poppe `GIDEHPD0`, Kingstener `gidn`, CP/A-BIOS) und die Plaene 50 (RTC) und 51 (Festplatte) **ohne Aenderung**:
GIDE und RTC bleiben **K1520-E/A des U880** (Plan 48: nur die U880-Seite erreicht die K1520-Ports).  Kein Konflikt mit den EM-Ports A8H..AFH, B0H.
Im Emulator ist nichts zu aendern: dort ist es die vorhandene GIDE-Karte an D0H (Konfiguration `em1024+mapper` plus GIDE).

> **Überholt (2026-12-22):** Takt, `DIR` und `SAB` der 74HCT646 sind geändert, siehe `konzept_v2.md` 4.1; `gal/gide.pld` gilt.

### 8.1 Zusatzbausteine (+4 Gehaeuse)

| Typ | Anzahl | Funktion |
|---|---|---|
| ATF22V10C-15 (G9) | 1 | gesamte GIDE-/RTC-Logik (Reh brauchte 16V8 + 20V8) |
| 74HCT646 | 2 | IDE-Datenbus: #1 KD <-> IDE D0..7 (mit A-Register fuer das gemerkte Low-Byte beim Schreiben), #2 KD <-> IDE D8..15 (mit B-Register fuer das gemerkte High-Byte beim Lesen) |
| RTC 72421 (Epson, DIP-18, Quarz eingebaut) | 1 | Uhr; D0..3 an KD0..3, A0..3 = AB8..AB11, `/RD`, `/WR` vom K1520-Bus, `/CS0` aus G9 |
| Kleinteile | -- | 40-pol. IDE-Wanne, Reihenwiderstaende 33 Ohm in den IDE-Datenleitungen (*Empfehlung*), Pull-up IORDY / Pull-down DMARQ nach ATA, Bruecke IDE-Pin 20 (+5 V fuer DOM), CR2032 + Halter + 2 Schottky-Dioden fuer die RTC-Versorgung |

**Synergien (gegen die Einzelkarte nach Reh):** (1) die 646 haengen am **Kartenbus KD hinter A11** (74ABT245) statt direkt am K1520-Bus -- kein eigener Bustreiber, und die
HCT-646 muessen den Bus nicht treiben; (2) Adress-/Steuerleitungen (`/IORQ`, `/M1`, `/RD`, `/WR`, AB0..AB7) liegen ohnehin an G7 und werden zu G9 nur weiterverzweigt;
(3) die Freigabe von A11 entsteht **verdrahtet-ODER** aus G7 und G9 (beide `/OE11`-Ausgaenge als Tri-State-Ausgang, der nur aktiv L treibt, + 1 Pull-up) -- kein Gatter;
(4) eine GAL statt zwei, Basis D0H fest im JEDEC (andere Basis = anderes JEDEC statt Jumper).  `RU`/Refresh, Takt, Reset: IDE-`/RESET` = K1520-`/RESET`.

### 8.2 G9 GIDE + RTC (Register, Takt Pin 1 = `/IORQ`, steigende Flanke = Ende jedes E/A-Zyklus)

Ein: /IORQ (Takt), /M1, /RD, /WR, AB0..AB7 (12).  Aus (10): /IDECS0, /IDECS1, LH (Register), CLK646, /IORD, /IOWR, /G1, /G2, /RTCCS, /OE11b.
```
GSEL     = AB[7:4] = 1101b                               ! Basis D0H
IOC      = !/IORQ & /M1                                  ! E/A-Zyklus, keine Interruptquittung
P8       = AB[3:0] = 1000b ;  TF = AB3 & !P8             ! +8 Daten, +9..+F Task-File
C1       = AB[3:1] = 011b  ;  RT = AB[3:0] = 0101b       ! +6/+7 (/CS1), +5 RTC
!/IDECS0 = GSEL & AB3                                    ! nur aus der Adresse: steht vor /IORD//IOWR (ATA-Setzzeit)
!/IDECS1 = GSEL & C1
LH.d     = GSEL & P8 & /M1 ? !LH : (GSEL & TF & /M1 ? 0 : LH)   ! kippt bei jedem +8-Zugriff, Task-File setzt 0 (wie Reh, Abschn. 3.2)
!CLK646  = GSEL & P8 & !LH & IOC                          ! steigende Flanke am Ende des 1. Zugriffs: #1 merkt Low-Byte (Schreiben), #2 merkt High-Byte (Lesen)
!/IORD   = GSEL & (AB3 # C1) & IOC & !/RD & !(P8 & LH)     ! 2. Lesezugriff auf +8 ohne Plattenzugriff
!/IOWR   = GSEL & (AB3 # C1) & IOC & !/WR & !(P8 & !LH)    ! 1. Schreibzugriff auf +8 nur ins Register
!/G1     = GSEL & (AB3 # C1) & IOC & !(P8 & LH & !/RD)     ! beim 2. Lesen liefert #2 das High-Byte
!/G2     = GSEL & P8 & LH & IOC
!/RTCCS  = GSEL & RT & IOC
!/OE11b  = GSEL & (AB3 # C1 # RT) & IOC                  ! Tri-State-Ausgang, nur L; mit G7 /OE11 verdrahtet
```
Feste Verdrahtung: `SAB1 = SBA2 = LH` (Registerausgang direkt), `SBA1 = SAB2 = L`, `DIR` beider 646 = `/RD` (H = KD -> IDE), DA0..2 = AB0..2, IDE-`/RESET` = K1520-`/RESET`.
Ein Takt fuer beide Register (`CLK646`): beim Lesen faengt #1 nebenbei den KD-Bus ein, beim Schreiben #2 den schwebenden IDE-Bus -- beides wird nie ausgegeben.
G7 aendert sich nur im JEDEC: `/OE11` wird ebenfalls Tri-State-Ausgang, der nur L treibt.

### 8.3 Platz

> **Entscheidung 2026-12-22:** zweilagig wie alle K1520-Karten, notfalls mit Drahtbrücken; die Empfehlung "vierlagig" unten gilt nicht mehr.  Folgen: `konzept_v2.md`, offene Punkte Nr. 1.

Rohflaeche der Gehaeuse (DIP, mit Lotaugenrand): 48 Gehaeuse = **etwa 164 cm2**; mit Verdrahtungszuschlag 1,6 bis 1,8 (Erfahrungswert, *Annahme*) **260 bis 300 cm2**.
Karte 215 x 170 mm = 365 cm2, abzueglich Steckerleiste und IDE-Wanne/Batterie nutzbar **etwa 320 cm2**.  **Passt**, aber zweilagig eng; **Empfehlung vierlagig**
(Innenlagen Masse/VCC) -- bei 74ABT/74ACT-Flanken ohnehin sinnvoll.  Vergleich: die originale Speicherkarte trug 64 Gehaeuse auf derselben Flaeche zweilagig.

| Stand | Gehaeuse | Typen |
|---|---|---|
| Variante E mit Schutz (Abschn. 2) | 44 | 14 |
| **+ GIDE + RTC** | **48** | **16** (+ 74HCT646, RTC 72421) |
| ohne Schutz-Option | 43 | 16 |

### 8.4 Offen (vor dem Schaltplan)

*Stand 2026-12-23:* Nr. 3 und 4 sind gelöst (`konzept_v2.md`), Nr. 1, 2 und 5 stehen in `offen.md`.

1. **RTC 72421 ist abgekuendigt** (nur Restbestand); `CS1` des 72421 erwartet eine Netzausfall-Erkennung -- Datenblatt beschaffen (`50_gun_gide.md` Abschn. 2: bisher nicht greifbar) und entscheiden: an VCC-Teiler/Spannungswaechter oder wie in Rehs GIDE.
2. **Lieferbarkeit 74HCT646** pruefen; Ausweich 74ABT646/74F646 (gleiche Pinbelegung, *pruefen*).
3. **Haltezeit beim Lesen:** `/IORD` und `CLK646` enden im selben GAL-Durchlauf; die Platte haelt die Daten nach `/IORD` nur wenige ns (ATA t_DH >= 5 ns).  Im Schaltplan sicherstellen,
   dass der Takt **vor** `/IORD` steigt (z. B. `/IORD` zusaetzlich ueber das `/RD`-Ende verlaengern oder `CLK646` aus einem frueheren Signal) -- gegen Rehs `gide1.pds` pruefen.
4. **Interruptquittung:** `LH` darf bei INTA (`/M1` und `/IORQ` aktiv, Adressbus = PC) nicht kippen; die Setzzeit von `/M1` vor `/IORQ` steigend am Z80-Datenblatt pruefen (wie bei Reh).
5. **RDY bei GIDE-Zugriffen:** geklaert 2026-12-23, nicht noetig (`offen.md`, "Geklaert").
6. **Spaetere Option (nicht geplant):** direkter IDE-Zugriff des U8001 im 16-Bit-Weg (kein Umweg ueber `mutos_io`, kein Bytewechsel) -- kostet 2 Transceiver und Dekodierung, bricht
   das Modell "E/A nur ueber den U880" (Plan 48); erst bewerten, wenn Plan 51 laeuft und die Plattenleistung gemessen ist.

### 8.5 GAL-Typ (2026-12-18)

Alle neun GALs sind **ATF22V10C-15** (ein Typ, austauschbar bis auf das JEDEC; G2, G3, G9 brauchen Register, G3 das gemeinsame asynchrone Ruecksetzen, das der 16V8 nicht hat).
Groessere DIP-Alternative: **ATF2500C** (PDIP-40, 20 ns, laut Microchip in Produktion) -- koennte grob 2 bis 3 Stueck die neun ersetzen (etwa 6 Gehaeuse weniger); nicht gewaehlt:
TL866II-Unterstuetzung nicht belegt, Taktaufteilung (`/DS`, `/SPW`, `/IORQ`) nicht geprueft, Funktionen schlechter getrennt.  Nur bei Platzmangel im Layout erneut bewerten.

