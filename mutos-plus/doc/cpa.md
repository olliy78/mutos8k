# MUTOS unter CP/A (Plan 48): Uebersicht

Stand 2026-11-18, Branch `mutos-plus`.  Kennzeichnung wie sonst: *gemessen* (Befund in `mutos-plus/doc/cpa/`), *abgeleitet*, *Annahme*.
MUTOS 8000 laeuft hier mit der U880-Seite `mutoscpa` auf einem CP/A-System (BIOS statt UDOS-Nukleus); der Kernel ist unveraendert (Original `mutos_1216` und P3.4-Kernel laufen beide).

## 1. Startkette

1. Lade-ROM UL4 bootet die **4-Floppy-CP/A-Systemdiskette** (`@OS.COM` aus der Workbench-Variante `gide_a5120` mit `anzdisk = 4`, Konfiguration `mutos-plus/mutos_io/system/konfig.txt`): Laufwerke A:-D:, GIDE E: bis L:, RTC D5H, `A>`.
2. Am Prompt `M8KBOOT` tippen (**kein Autostart**).  `M8KBOOT.COM` (`mutos-plus/mutos_io/src/m8kboot.mac`) liest `MUTOS.SYS` per BDOS in 4-KB-Stuecken ueber das Fenster 4000H-7FFFH in EM-Segment 0,
   schreibt die Konfigurationstabelle nach EM `EB80H` (§8),
   prueft die Lage des **eingebetteten** `mutoscpa`-Abbilds gegen den BIOS-Anfang, schiebt es mit `LDIR` nach 9000H und springt dorthin (§9, seit Plan 54 K7; keine Datei `MUTOSIO.IMG` mehr); der U8001 bleibt im Reset.  `M8KBOOT K` laedt nur den Kernel und startet den U8001 (Abnahmebetrieb).
3. `mutoscpa` (`mutos-plus/mutos_io/src/mutoscpa.mac`): Bedienmaske ueber BIOS `CONOUT` (Disketten waehlen, `r`), dann Start des U8001; Platte ueber die BIOS-Einspruenge `SELDSK`/`SETTRK`/`SETSEC`/`SETDMA`/`READ`/`WRITE` (synchron),
   Tastatur ueber `CONST`/`CONIN` im 50-Hz-ISR, Drucker als Treiberkern `PRN_*` (aus `IFSSPR`, E7 (b), Standard 7 Bit / ungerade Paritaet / 2 Stoppbits, einstellbar §7), Vektoren in der CP/A-Tabelle F700H.
4. Kernel bootet bis `login:` bzw. `#`.  **Rueckweg nach CP/A:** nur bei Ladefehlern, solange das BDOS noch steht (Entscheidung des Projektinhabers 2026-12-07): `M8KBOOT` meldet den Fehler (`NOEM`, `NOSYS`, `BIGSYS`, `OVERBI`, `RERR`, `BADI`, `BADCFG`, `BADFMT`, seit K6.6 `NOMARK`) und kehrt mit Warmstart nach `A>` zurueck.  Auch die Pruefung `I = F7H` liegt im Lader vor dem Ueberschreiben des BDOS (gemessen 2026-12-07: `I` auf 0 gesetzt -> Meldung `M8KBOOT: I REGISTER IS NOT F7H`, `A>`, kein Sprung nach 9000H; `mutos-plus/versuche/dbg/cpa_cpa_badi_voll.dbg`).  Nach dem Start von `mutoscpa` gibt es keinen Rueckweg (BDOS ueberschrieben); Fehler dort (`FEHLERHALT`) und das Herunterfahren von MUTOS enden in `HALT`, der Rechner wird ausgeschaltet -- kein Rueckweg gewollt.

## 2. Aufrufe (alle ohne Argument-Kenntnis des Emulators; Exit 77 ohne Emulator/Workbench/Werkzeugkette)

* `python3 -I tools/plus/cpa_system.py bauen|pruefen --arbeit DIR` -- 4-Floppy-`@OS.COM` in frischer Workbench-Kopie bauen (`CPA_WORKBENCH`, Vorgabe `~/projects/CPA_Workbench`; SHA-1 `97bbdca9...`) bzw. booten und Kopfzeile/`DIR E:`/Uhr pruefen.
* `python3 -I tools/plus/cpa_disk.py diskette --arbeit DIR [--kernel DATEI]` -- Bootdiskette `boot4.hfe` (Systemdiskette + `M8KBOOT.COM`, `M8KCFG.COM`, `MUTOS.SYS`); `kstart --arbeit DIR` -- Abnahmelauf `M8KBOOT K`.
* `python3 -I tools/plus/cpa_export.py archiv --arbeit DIR --out a5120_mutos8000_boot_cpa.zip` -- baut `@OS.COM`, `M8KBOOT.COM`, `M8KCFG.COM`, `MUTOSIO.IMG` frisch und schreibt sie samt Bauangaben/Herkunft als Archiv fuer das Emulatorprojekt (`MUTOSIO.IMG` liest seit K7 niemand mehr, es bleibt nur wegen des Archivformats; dort `tools/mutos8000/bau_cpa.py` baut die Diskette; `MUTOS.SYS` = `mutos_1216` aus dessen `boot_udos.zip`, nicht im Archiv).  Waechter `tests/test_plus_cpa_export.py`.
* `python3 -I tools/plus/cpa_lauf.py probe|boot --arbeit DIR [--kernel DATEI]` -- Gastlauf-Werkzeug (wie `gastlauf`/`gastbau.boot` ueber UDOS): `probe` zwei Disketten mit Wechsel, `boot` die Arbeitstests b1..b11, pp, pi, pf mit `bewerten`.
* `python3 -I mutos-plus/mutos_io/build.py [--check | abbild]` -- `mutoscpa.bin`, `m8kboot.com` bauen/pruefen (Bau ueber `tools/emu.py` -> M80/LINKMT im Emulator).
* Langtest: `K1520_PLUS=1 python3 -m pytest -q tests/test_plus_cpa_lang.py` (Hintergrund).

## 3. Speicherkarte des U880 (gemessen: `c2_3`, `c2_4`, `c3_2`, `c3_4`, `c1_8`)

| Bereich | Inhalt |
|---|---|
| 0100H-3FFFH, 8000H-91FFH | nur `M8KBOOT` (Code, eingebettetes Abbild, Arbeitsbereich, Puffer; Aufteilung §9) |
| 4000H-7FFFH | EM-Fenster (nur waehrend des Ladens, `OUT 38H`..`3CH`) |
| 9000H-C967H | Abbild `mutoscpa` (14 696 B; Segmente 9000H, 9400H, A400H, C8B6H); Postfach/Tabellen A5A8H.. wie unter UDOS |
| B936H-BED2H | Formatcode (Plan 57, Segment `B936H`, `mutos-plus/doc/formatieren.md` F2) |
| BF00H-C8B5H | Stapel (2486 B, mit E5H gefuellt, `STKBOT` = BF00H); `SP` = C8B6H; tiefste benutzte Stelle C87CH nach allen Arbeitstests (vor Plan 57: 3910 B frei) |
| BC06H-C9FFH | CP/A-BDOS bis BIOS-Anfang **CA00H** (4 Floppys; 2 Floppys: CB00H); TPA 100H-BC05H |
| F700H-F7FFH | Interrupttabelle (`I` = F7H): `F7EAH` Anforderung, `F7ECH` Paritaet, `F7FAH` 50-Hz-Takt, `F7F0H`-`F7F6H` Drucker |

## 4. Laufzeiten (gemessen)

* Workbench-Bau `@OS.COM` ~10 s; Bootdiskette ~33 s; `kstart` ~45 s; `cpa_lauf probe` 19 s Gastlauf (~50 s gesamt).
* Boot bis `login:` 76 Mio. Takte (`A>` 25, `M8KBOOT` bis `ready (r)` 24, bis `login:` 27).  Arbeitstests: Gastlauf 78-125 s Wanduhr, 2984 Mio. Takte gesamt gegen 2670 Mio. ueber UDOS (**+12 %**; in den Tests +31 %,
  plattenlastige b4/b8/b9 +28..39 %; Ursache **nicht gemessen**, Annahme: BIOS-`READ`/`WRITE` je Block teurer als der UDOS-Lader), Ergebnis `bewerten: no failure` mit beiden Kerneln, `c4_2`.
* Langtest `tests/test_plus_cpa_lang.py` (Arbeitstests ueber CP/A, Original-Kernel, gesamt inkl. Bootdiskette): 156,9 s Wanduhr, bestanden (2026-11-18, `c5_2_abschluss.md`).

## 5. Grenzen und offene Punkte

* **Patch-Block (Plan 54 K1, `M8KBOOT.COM` ab Dateioffset 128 = Adresse 0180H, genau ein 128-B-Record):** Kennung `M8KCFG`, Version 1, belegte Laenge 31 (K1), 40 (K3) bzw. 47 (seit K4, Tabelle in §6), Kernelname (11 B, FCB-Form), 11 B reserviert (bis K6 Abbildname), Ladelaufwerk (0 = aktuelles, 1 = A: ...), ab K3 Einheitenlaufwerke, Autostart, Format-IDs, Rest 0, letztes Byte = Pruefsumme (Summe aller 128 B mod 256 = 0).  Standard = bisheriges Verhalten (`MUTOS   SYS`, `MUTOSIO IMG`, 0).  Die Ausrichtung folgt aus dem Quelltext (`JP INIT` + 125 B `DEFS` vor dem Block), die Pruefsumme rechnet M80 selbst (Makro `CB` mit `DEFL`; in `.Z80`-Modus ist `SET` der Bitbefehl) -- robuster als Nachpatchen der `.COM`, weil `build.py --check` das reine M80/LINKMT-Ergebnis vergleicht.  `build.py --check` prueft zusaetzlich: Kennung genau einmal (die Vergleichskennung im Code ist invertiert abgelegt), Offset mod 128 = 0, Summe 0, Standardwerte.  `M8KBOOT` prueft den Block vor `EMINIT` und dem ersten Dateizugriff (Kennung, Version = 1, Laenge 31..127, Summe; ein K1-Block mit Laenge 31 bleibt gueltig); ungueltig -> `M8KBOOT: PATCH BLOCK INVALID (REBUILD OR RECONFIGURE)` und Warmstart nach `A>`.  *Gemessen* (2026-12-07): `kstart` OK mit Standardblock; Summe um 1 verfaelscht -> Meldung und `A>`; Kernelname im Block `KERN2   SYS` und nur `KERN2.SYS` auf der Diskette -> EM-Segment 0 gleich Kernel, `KERNEL LOADED` (`tests/test_plus_cpa_lader.py::test_patchblock_*`).  Das Ladelaufwerk ist mit `M8KCFG` gemessen (K2, unten).
* **`M8KCFG.COM` (Plan 54 K2, `mutos-plus/mutos_io/src/m8kcfg.mac`; bei K2 1536 B, heute 2944 B):** aendert den Patch-Block von `M8KBOOT.COM` im Dialog.  Aufruf `M8KCFG` (`M8KBOOT.COM` im aktuellen Laufwerk) oder `M8KCFG B:` (Laufwerk der Kommandozeile).  Er oeffnet die Datei ueber BDOS (15), liest **nur Record 1** (Random Read 33) und prueft Kennung, Version = 1, Laenge 31..127 und Summe 0; sonst Meldung `PATCH BLOCK INVALID, NOTHING WRITTEN`, nichts geschrieben, Warmstart.  Dann fragt er je Wert (`Kernel file name [MUTOS.SYS]: `, `Load drive (A-P, * = current) [*]: `); **Return allein behaelt den Wert** (auch beim Ladelaufwerk -- `*` setzt ausdruecklich das aktuelle Laufwerk).  Namen: `NAME.EXT` (8.3, Kleinbuchstaben werden gross, `*`, `?` und die CP/M-Trennzeichen `<>,;:=[]|/\` sowie leerer Name, zwei Punkte, zu lange Teile sind ungueltig -> `Invalid name`, es wird erneut gefragt); Ladelaufwerk `A`..`P` (optional mit `:`) oder `*`.  Es folgt die Zusammenfassung und `Save? (Y/N)`; nur `Y` (oder `y`) schreibt: Pruefsumme neu, Random Write 34 auf Record 1, Close 16, Meldung `M8KCFG: SAVED`; sonst `M8KCFG: NOT SAVED`.  Seit Plan 54a K6.6 fragt er nach den Einheitenlaufwerken auch das Format je Einheit (§11).  Die Namen werden nicht gegen vorhandene Dateien geprueft (Plan 54 §6 Nr. 2: nur Namensform).  `M8KCFG.COM` liegt auf der Bootdiskette (`cpa_disk.py diskette`) und im Archiv fuer das Emulatorprojekt (`cpa_export.py`).
* *Gemessen* (2026-12-07, Gastlaeufe `tests/test_plus_cpa_lader.py::test_m8kcfg_*`, Debugger-Skript `mutos-plus/versuche/dbg/cpa_k2_cfg.dbg`): (a) Kernelname `kern2.sys` eingegeben, Diskette nur mit `KERN2.SYS` -> danach `M8KBOOT K`: EM-Segment 0 == Kernel, `KERNEL LOADED`; (b) alle Antworten leer + `Y` -> `M8KBOOT.COM` auf dem Abbild Byte fuer Byte unveraendert; (c) `A*B` -> `Invalid name`, erneut gefragt, danach Werte uebernommen und mit `N` beendet -> `M8KBOOT.COM` unveraendert; (d) Block mit um 1 verfaelschter Summe -> `PATCH BLOCK INVALID, NOTHING WRITTEN`, `A>`, Datei unveraendert; (e) Ladelaufwerk `b`, `MUTOS.SYS` nur auf B: -> `M8KBOOT K` laedt von B:, EM-Segment 0 == Kernel (schliesst die bei K1 offene Messung).  `build.py --check` prueft `m8kcfg.com` wie `m8kboot.com`; `m8kboot.com` und `mutoscpa.bin` blieben unveraendert.  *Nicht gemessen:* `M8KCFG B:` mit `M8KBOOT.COM` auf einem anderen Laufwerk als dem aktuellen; Eingabe von Kleinbuchstaben ueber die Namenspruefung hinaus (nur `kern2.sys`, `b`, `x.img`, `neu.sys` getestet); Verhalten bei schreibgeschuetzter Datei oder Diskette.
* Autostart nur ueber den Patch-Block (§6, Standard aus); `M8KBOOT` selbst muss von Hand getippt werden.  Rueckweg nach CP/A nur bei Ladefehlern (siehe §1); der Start verlangt die Diskette mit `M8KBOOT` in A: (Start von der Platte: Plan 51 P6).
* Unter Plattenlast liegt die Tastenlatenz bis zu einem Tick (20 ms) ueber dem UDOS-Weg; Tastenpuffer verwirft bei Ueberlauf (`V_VERLUST`, gemessen 0).  DEL-Eingabe ungeprueft (Emulator-`keys` kann 7FH nicht senden).
* Selbstbau-Fixpunkt ueber CP/A: **nicht ausgefuehrt** (O6 optional), siehe `c5_2_abschluss.md` §3.
* Drucker und tty1 sind seit Plan 54 K4 einstellbar (§7); Standard wie `IFSSPR` (7O2).
* Die 4-Floppy-Variante braucht die Workbench `CPA_Workbench` (fremdes Projekt, nur als Kopie gelesen); GIDE-Laufwerke heissen E: bis L: (Plan 51).
* Abweichungen vom Original: `mutos-plus/doc/abweichungen.md` (Zeilen C2.4a, C2.4b, C3.4, C4.1, C5.2).  Befunde: `mutos-plus/doc/cpa/c*.md`, Analyse `mutos-plus/doc/cpa_analyse.md`.

## 6. Patch-Block und Konfigurationsflaeche (Plan 54 K1, K3)

Block = 128 Byte bei Dateioffset 128 von `M8KBOOT.COM` (Adresse 0180H im Speicher).  Spaetere AP erweitern **hinten** und erhoehen die belegte Laenge (Byte 7); Version bleibt 1.

| Offset | Bytes | Inhalt | Standard | seit |
|---|---|---|---|---|
| 0..5 | 6 | Kennung `M8KCFG` | | K1 |
| 6 | 1 | Version | 1 | K1 |
| 7 | 1 | belegte Laenge (31..127) | 51 | K1 (31), K3 (40), K4 (47), Plan 65 L2 (51) |
| 8..18 | 11 | Kernelname (FCB-Form) | `MUTOS   SYS` | K1 |
| 19..29 | 11 | **reserviert** (bis K6 Abbildname in FCB-Form; seit K7 liest ihn niemand, `M8KCFG` laesst ihn unveraendert) | `MUTOSIO IMG` | K1 |
| 30 | 1 | Ladelaufwerk (0 = aktuelles, 1 = A: ...) | 0 | K1 |
| 31..34 | 4 | CP/A-Laufwerk je MUTOS-Einheit 0..3: 0..3 = A:..D:, 0FFH = nicht festgelegt (die Bedienmaske fragt) | 0FFH x4 | K3 |
| 35 | 1 | Autostart: 0 = Bedienmaske wie bisher, 1 = ohne Maske starten | 0 | K3 |
| 36..39 | 4 | **Diskettentyp** je Einheit (seit Plan 54c K9.2, §16: 1 = 26x128, 2 = 8x512 einseitig, 3 = WEGA 9x512 doppelseitig; alles andere, auch 0, lehnt `M8KBOOT` ab; geht in `CFGTAB` und in die EM-Tabelle §8; `M8KCFG` fragt ihn, §11).  Vor K9.2 war es die Format-ID 0/1 (nie ausgeliefert, Version blieb 1) | 1 x4 | K3, K9.2 |
| 40..42 | 3 | Drucker (SIO A32 Kanal B): Werte fuer WR3, WR4, WR5 | 41H, 4DH, 28H (7O2) | K4 |
| 43 | 1 | tty1: Zeitkonstante CTC 5AH Kanal 2 (Baud = 9600 / TC) | 1 | K4 |
| 44..46 | 3 | tty1 (SIO A33 Kanal A): Werte fuer WR3, WR4, WR5 | 41H, 45H, 28H (7O1) | K4 |
| 47 | 1 | tty2 (SIO A33 Kanal B, IFSS, X5): Zeitkonstante von CTC A34 Kanal 1 (Port 59H; Baud = 9600 / TC, nur mit X8-X9) | 01H (9600) | Plan 65 L2 |
| 48..50 | 3 | tty2: Werte fuer WR3, WR4, WR5 | 41H, 45H, 28H (7O1) | Plan 65 L2 |
| 51 | 1 | Bit 0: Echtzeituhr verwenden | 0 | Plan 50 |
| 52..55 | 4 | CP/A-Laufwerk der Platteneinheiten 4..7 | (keins) | Plan 51 P2 |
| 56..59 | 4 | Typ der Einheiten 4..7 (0 oder 4) | 0 | Plan 51 P2 |
| 60 | 1 | Einheit mit Wurzel und Swap | | Plan 51 P5 |
| 61..126 | 66 | frei (51..60 zaehlen nicht zur belegten Laenge) | 0 | |
| 127 | 1 | Pruefsumme (Summe aller 128 Byte = 0 mod 256) | | K1 |

**Alte Bloecke (Laenge 31 bzw. 40):** bleiben gueltig; die fehlenden Felder gelten als Standardwerte.  `M8KBOOT` kopiert sie dann nicht (im Abbild stehen dieselben Standardwerte), `M8KCFG` fuellt sie beim Lesen ein und schreibt beim Speichern Laenge 51 (Plan 65 L2; bis dahin 47).

**Konfigurationsflaeche `CFGTAB`** (32 Byte, Marke in `mutoscpa.mac`, Segment 9400H, am Ende hinter `PRN_CONTIN`; Adresse **A286H**..A2A5H seit K6.2b): `M8KBOOT` kopiert nach dem Verschieben des Abbilds (`LDIR`) und vor `JP 9000H` die Blockbytes 31..46 nach `CFGTAB`+0..15 (der Block liegt bei 0180H und bleibt erhalten; ueberschrieben werden nur 9000H-C967H).  Die Adresse steht als `CFGTAB EQU` in `m8kboot.mac`; `build.py --check` liest die Adresse der Marke aus dem M80-Listing von `mutoscpa.mac` und scheitert, wenn beide verschieden sind.

| CFGTAB | Inhalt |
|---|---|
| +0..3 | Laufwerk je Einheit (0..3 oder 0FFH) |
| +4 | Autostart |
| +5..8 | Diskettentyp je MUTOS-Einheit (1..3, seit K6.2 ausgewertet, §10, §16; Standard 1) |
| +9..11 | Drucker WR3, WR4, WR5 (K4) |
| +12 | tty1 CTC-Zeitkonstante (K4) |
| +13..15 | tty1 WR3, WR4, WR5 (K4) |
| +16, +17 | Zellen, die `M8KBOOT` selbst setzt (Faehigkeit des Kernels, Swap-Kennzeichen) |
| +18..21 | tty2: Zeitkonstante, WR3, WR4, WR5 (Plan 65 L2) |
| +22..25 | CP/A-Laufwerk der Einheiten 4..7 (Plan 51 P2) |
| +26..29 | Typ der Einheiten 4..7, nicht ausgewertet |
| +30 | Einheit mit Wurzel und Swap: 0 = Einheit 2, 4..7 = Platte (Plan 51 P5) |
| +31 | frei |

**Wirkung in `mutoscpa`** (vor der Bedienmaske, `CFG_START`): eine Einheit mit Laufwerk 0..3 bekommt dieses Laufwerk fest (`TAB_RK_LAUFWERK[Einheit]`, `TAB_RK_CPA` bleibt die Identitaet A..D); ein Laufwerk, das schon eine niedrigere Einheit belegt, gilt fuer die spaetere Einheit als nicht festgelegt.  Die uebrigen Einheiten bekommen aufsteigend die uebrigen Laufwerke als Vorschlag (nichts festgelegt = Einheit n auf Laufwerk n, wie bisher).  Die Maske zeigt den Vorschlag, fragt nur die Spalten der freien Einheiten und liest fuer feste Spalten nichts ein (Tipp einer festen Einheit in einer freien Spalte -> `rk - duplikate`).  Alle vier fest und Autostart aus: die Maske zeigt nur die Zeile `change / ready (r)` (die Disketten muessen noch gewechselt werden) und wartet auf `r`.  Autostart = 1: keine Maske, kein Signalton, sofort Start des U8001 (der Vorschlag gilt; Laufwerk A: bleibt dann die Bootdiskette, also ist Einheit 0 `/tmp` nur mit festgelegtem anderen Laufwerk brauchbar).

**Platz** (*gemessen* im M80-Listing, 2026-12-07, nach K4): Segment 9400H endet vor A389H (Laenge 0F89H); bis zum Segment A400H bleiben **119 Byte** (fuer K6.2, geschaetzt 40-80 B).  Segment 9000H endet vor 91B5H; bis 9400H bleiben **587 Byte** (*gemessen*: nach einem Arbeitslauf mit Drucker und tty1 noch 00H, `tests/test_plus_cpa_k4.py::test_drucker_tty1_geaendert`).  `mutoscpa.bin` 5376 B, Abbild `MUTOSIO.IMG` 14 696 B.

## 7. Leitungsparameter von Drucker und tty1 (Plan 54 K4)

**Entscheidung zum Format:** Der Block enthaelt die **fertigen Registerbytes** und die Zeitkonstante; `M8KCFG` kodiert, `mutoscpa` kopiert nur (`CFG_SERIAL`, 45 B in Segment 9000H, aufgerufen von `INIT` anstelle von `WARTESCHL0_INIT`, das es am Ende anspringt).

| Einstellung | Auswahl | Registerbits | Standard Drucker / tty1 |
|---|---|---|---|
| Datenbits | 7, 8 | WR3 D7-6 = 01 / 11 (Empfang), WR5 D6-5 = 01 / 11 (Senden) | 7 / 7 |
| Paritaet | N, O, E | WR4 D1-0 = 00 / 01 / 11 | O / O |
| Stoppbits | 1, 2 (nur Drucker) | WR4 D3-2 = 01 / 11 | 2 / fest 1 |
| Baudrate | 9600, 4800, 2400, 1200, 600, 300, 150, 75 (nur tty1) | CTC 5AH Kanal 2: Steuerwort 07H, TC = 1, 2, 4, 8, 16, 32, 64, 128 | Drucker fest 9600 / 9600 |

WR4 D7-6 = 01 (Takt x16) bleibt fest; WR3 D0 (Empfaenger ein) und WR5 D3 (Sender ein) bleiben gesetzt.

**Herleitung der Baudraten:** Systemtakt 2 457 600 Hz (*abgeleitet*: Zeitgeber CTC 0DH Kanal 1 mit Vorteiler 256 und Konstante 192 = 49 152 Takte je Tick bei 50 Hz; ebenso `PHI_NENN` im Emulator).  CTC 5AH Kanal 2 laeuft mit Steuerwort 07H als Zeitgeber mit Vorteiler 16, die SIO teilt durch 16: Baud = 2 457 600 / (16 * TC * 16) = 9600 / TC, fuer die angebotenen Werte ganzzahlig.  19 200 geht so nicht (TC < 1); 110 und andere nicht ganzzahlig teilbare Raten werden nicht angeboten, ebenso 5 und 6 Datenbits und 1,5 Stoppbits.  Eine Baudrate fuer den Drucker ist nicht vorgesehen (Takt CTC 58H Kanal 0, gemeinsam mit der Tastatur-SIO).

**Grenzen:**
* *Annahme:* Die Baudrate wirkt an echter Hardware nur, wenn die Bruecke W1:7 der K8025 den Kanal A der SIO A33 auf CTC A34 Kanal 2 legt (gezeichnet ist laut Emulatorquelle `core/cards/k8025/k8025.cpp` die ZRE-CTC Kanal 0).  `mutos_io` programmiert seit jeher 5AH.  Gemessen sind nur die Portausgaben.
* **Plan 65 L2:** Kanal B der SIO A33 ist tty2 (IFSS, X5): Senden ueber 52H/53H mit eigenem Auftragszustand (`SIOB_SENDEN`, `SIOB_BYTE`, `ISR_SIO_B_TX`, `V_SIOB_*`; tty1 und tty2 koennen gleichzeitig senden), Empfang wie bisher (`ISR_SIO_B_RX`, Ring `QUEUE_TTY2`); `INIT_SIO` programmiert zusaetzlich CTC A34 Kanal 1 (Port 59H, `SIO_TC2`).  Die Einstellungen (Block-Bytes 47..50) kopiert `M8KBOOT` nach `CFGTAB+18..21` (`+16`/`+17` sind die Zellen von `M8KBOOT`), `CFG_SERIAL` in `TAB_SIO_B` (WR4 +4, WR5 +6, WR3 +8) und `SIO_TC2+1`.  *Bis Plan 65 L2:* Kanal B fest 7O1, `mutos_io`/`mutoscpa` sendeten tty2/tty3 ueber Kanal A.  tty3 (`TTY3_AUS`) sendet weiter ueber Kanal A (der Kernel spricht tty3 im Plus-Bau nicht mehr an).
* **Platz (*gemessen* 2026-12-18, M80-Listing):** das Abbild ist unveraendert gross (7424 B Datei, 14 696 B Speicherabbild); der Code fuer Kanal B steht in der Luecke hinter `V_SIO_RUECK` (Fuellbytes 200 -> 36 B).  Segment 9000H endet vor 93EBH (frei **21 B**, davon `CFG_SERIAL` +16 B), Segment 9400H vor A3C1H (frei **63 B** wie vorher, zusaetzlich 36 B Fuellbytes hinter dem Kanal-B-Code), `M8KBOOT`-Code 057EH von 0580H (2 B Luft: `CFGLEN` 51 und ein zweites `LDIR`).
* Der Empfang von tty1 und tty2 wird seit Plan 65 L4 nach der Einstellung maskiert (7 Datenbits: 7FH, 8 Datenbits: gar nicht); mit 8 Datenbits und `stty raw` ist die Leitung 8-Bit-transparent (bis L4 immer 7FH).
* `PRN_RXISR` maskiert das empfangene Zeichen mit 7FH vor dem Vergleich mit XOFF (13H), weil die SIO bei 7 Datenbits ohne bzw. mit gerader Paritaet Bit 7 = 1 liefert (*abgeleitet*; XON/XOFF nicht gemessen, im Emulator sendet keine Gegenseite).

**`M8KCFG`:** nach der Autostart-Frage `Printer data bits (7/8)`, `Printer parity (N/O/E)`, `Printer stop bits (1/2)`, `tty1 baud rate (...)`, `tty1 data bits (7/8)`, `tty1 parity (N/O/E)`, `tty1 handshake (N/R=RTS+CTS)` (Plan 65 L4: WR3 Bit 5, WR5 Bits 7 und 1), `tty2 baud rate (...)`, `tty2 data bits (7/8)`, `tty2 parity (N/O/E)` (Plan 65 L2); Return behaelt, Gross-/Kleinschreibung egal, eine Antwort ausserhalb der Auswahl -> `Invalid answer` und erneute Frage.  Passt ein Registerbyte zu keiner Auswahl, zeigt die Frage `?`.  `M8KCFG.COM` 2944 B (Stand K4; seit K6.6 3200 B).

**Messwerte** (*gemessen* 2026-12-07, `tests/test_plus_cpa_k4.py`):
* Standardblock: die 36 `OUT` der seriellen Initialisierung (Ports 50H-5BH, 5EH, 5FH) sind in Folge und Wert gleich dem Stand vor K4 (Commit `00a8564`); ebenso mit Bloecken der Laenge 31 und 40.
* Drucker 8N1, tty1 4800 8N1: `5AH` = 07 02; `51H` = 18 04 44 05 68 03 C1 01 1E; `5FH` = 18 18 04 44 03 C1 05 68 02 F0; gleich nach getippter Eingabe in `M8KCFG`.  Druckauftraege enden normal, an 5EH dieselben 63 Byte wie in C4.1, an 50H 44 Zeichen.

## 8. Konfigurationstabelle im EM (Plan 54 K5)

`M8KBOOT` schreibt in **beiden** Betriebsarten nach dem Kernel und bevor irgendetwas den U8001 freigibt einen 128-B-Record nach EM-Segment 0, `EB80H`..`EBFFH` (Routine `WRTAB`, Aufbau im Lesepuffer `8200H`, Kopie mit `COPYEM`): 24 Byte Tabelle im Layout `doc/plan/54a_k6_detail.md` §2.1, der Rest 0.

| Offset | Inhalt |
|---|---|
| 0..3 | `M8KC` |
| 4, 5, 6..7 | Version 1, Anzahl Einheiten 4, 0 |
| 8 + 4*i | Diskettentyp der Einheit i (Patch-Block 36+i; 1..3) |
| 9 + 4*i | CP/A-Laufwerk (Patch-Block 31+i, **roh**: `0FFH` = die Maske fragt; die Wahl in der Maske geht nicht in die Tabelle ein) |
| 10 + 4*i | Blockzahl, Wort, grossendig: Typ 1 und 2 -> 608, Typ 3 -> 1440, nie 0 (K9.2: Typ 1 bleibt 608, nicht 494 -- Kernelgrenze wie bisher) |

* Alter Block (belegte Laenge < 40): Typ 1, Laufwerk `0FFH`.
* **Unbekannter Typ (0 oder >= 4): Abbruch** `M8KBOOT: UNKNOWN DISK TYPE IN PATCH BLOCK` (bis K9.2 `... FORMAT ...`), Warmstart nach `A>`, vor dem ersten Dateizugriff.  Grund: ein stilles Ersetzen durch Typ 1 liesse `CFGTAB` (`mutoscpa`) und die EM-Tabelle (Kernel) auseinanderlaufen.
* **Kernelgrenze:** `MUTOS.SYS` darf hoechstens 471 Records (60 288 B, Ende `EB80H`) haben, sonst `MUTOS.SYS EMPTY OR OVER 58 KB` (vorher 64 KB).  (M80 rechnet `0EB80H/128` vorzeichenbehaftet, daher steht 428 als Zahl in der Quelle.)
* **Lage seit 2026-12-07:** `EB80H` (Entscheidung des Projektinhabers), vorher `D600H` (K5).  Grund: unter der Tabelle bleibt der freie Bereich `D586H`..`EB7FH` (5626 B) am Stueck fuer groessere Kerneltabellen (`doc/system/befund.md`).  Die Messungen unten wurden an der neuen Adresse mit dem Original-Kernel wiederholt (`tests/test_plus_cpa_k5.py`); mit dem `mutos-plus`-Kernel an der neuen Adresse mit K6.1 nachgeholt (unten).
* **Seit K6.1** liest der neu gebaute `mutos-plus`-Kernel die Tabelle (Blockgrenze je Einheit, `mutos-plus/doc/gastbau.md` §9); `mutoscpa` wertet die Format-ID seit K6.2 aus (§10).  Der Original-Kernel liest die Tabelle nicht.

**Messwerte** (*gemessen* 2026-12-07, `tests/test_plus_cpa_k5.py`):
* EM-Segment 0 vorher mit einem Muster gefuellt; `M8KBOOT K` (Halt vor der Freigabe des U8001) und `M8KBOOT` (Halt bei 9000H), je mit Standardblock, mit Block `Format 0 0 0 1, Laufwerke FF 2 0 3` und mit Block der Laenge 31: Kernel `0000H..8DFFH` == Datei, `EB80H..D67FH` == Soll, **alle uebrigen Byte des Segments unveraendert**.
* Boot und Arbeitstests ueber CP/A (`cpa_lauf.boot`, `bewerten: no failure`) mit rohem Watchpoint `wpa em:EB80..EBFF` (U880 und U8001, Lesen und Schreiben) ab `A>`: 128 Schreibzugriffe des U880 (`M8KBOOT`), danach **kein Schreibzugriff**; der Auszug an der Bedienmaske und am Ende ist gleich dem Soll.
* Befund: der U8001 **liest** den Record genau einmal (128 Byte, `copyseg`, PC `<<0>>%05BE` im Original): `newproc` von Prozess 0 kopiert das ganze Kernelsegment (`proc[0].p_addr = 0`, 256 Klicks) fuer den ersten Prozess.  Das ergaenzt die Aussage "kein Kernelbefehl adressiert ihn" in `doc/system/befund.md`; der Inhalt von Segment 0 bleibt davon unberuehrt.
* Dasselbe mit dem natuerlich gebauten `mutos-plus`-Kernel (P3.4, `gastbau.py bauen`, 36 352 B, sha256 `a0e2a9c5...97e25`; `K1520_PLUS_KERNEL=<datei>`): `bewerten: no failure`, 128 Schreib- (nur `M8KBOOT`) und 128 Lesezugriffe (PC `<<0>>%05BE`).
* **K6.1-Kernel an `EB80H`** (*gemessen* 2026-12-07, 36 864 B, sha256 `537b2648...`): `bewerten: no failure`, 128 Schreibzugriffe (nur `M8KBOOT`), kein Schreibzugriff des U8001; Lesezugriffe: 128 durch `copyseg` (PC `<<0>>%05BE`), dazu 31 860 durch `rkblks`, alle in `EB80H..EB97H`.  Original-Kernel im selben Lauf unveraendert 128 / 128.

## 9. Speicherplan von `M8KBOOT` und eingebettetes Abbild (Plan 54 K7)

`M8KBOOT.COM` enthaelt das Speicherabbild von `mutoscpa` (14 696 B = 3968H); `MUTOSIO.IMG` wird nicht mehr gelesen.  Der Kernel `MUTOS.SYS` bleibt eine eigene Datei.

| Z80 | Inhalt | Dateioffset |
|---|---|---|
| 0100H-067FH | Code; Patch-Block unveraendert bei 0180H (Offset 128).  Seit K6.6 liegen Marken-Suche und Meldung auch vor dem Block (0103H-0166H, dort **25 B frei**); Code endet bei 0647H (*gemessen*, 1352 B), **56 B frei** | 0000H-057FH |
| 0680H-3FE7H | eingebettetes Abbild (`IMGSRC`, 128-B-Grenze, Laenge `IMGLEN`) | 0580H-3EE7H |
| 3FE8H-3FFFH | 00H (Datei auf 128 B aufgefuellt: 16 128 B = 126 Records, vorher 1536 B) | 3EE8H-3EFFH |
| 4000H-7FFFH | EM-Fenster | |
| 8000H-81FFH | Arbeitsbereich: `ICOUNT` 8000H, `BIOSLO` 8002H, `EMADR` 8004H, `KRTOT` 8006H, `MODEK` 8008H, `NEEDM` 8009H, `MPTR` 800AH, FCB 8010H-8033H, Stapel ab 8200H abwaerts (tiefste Stelle 81F4H bis `JP 9000H`, *gemessen*; das BDOS nimmt einen eigenen) | |
| 8200H-91FFH | 4-KB-Puffer: Kernelstuecke, danach der Record der EM-Tabelle (§8) | |
| 9000H-C967H | Ziel des Abbilds (`IMGDST`) | |
| BC06H.. / CA00H | BDOS / BIOS (4 Floppys; 2 Floppys CB00H) | |

* **Verschieben:** `DI`, `LD HL,0680H`, `LD DE,9000H`, `LD BC,3968H`, `LDIR`.  Quelle (bis 3FE7H) und Ziel (ab 9000H) ueberlappen nicht, daher kein `LDDR` mehr.  Das Ziel ueberschreibt das Pufferende (9000H-91FFH, nach der EM-Tabelle tot) und das BDOS.
* **Danach noch gebraucht:** nur der Patch-Block (0180H, Kopie der Bytes 31..46 nach `CFGTAB`) und der Code unter 0680H; weder Stapel noch Arbeitsbereich.
* **Vor dem Ueberschreiben, unveraendert:** `OVERBI` (`9000H+3968H` > BIOS-Anfang; Meldung jetzt `M8KBOOT: IMAGE REACHES INTO THE BIOS`) und `I = F7H`.  Die EM-Tabelle bei `EB80H` (§8) ist unveraendert.
* **Grenze:** das Abbild darf hoechstens um **24 B** wachsen (3FE8H -> 4000H); der Code hat nach K6.6 56 B Luft (dazu 25 B vor dem Patch-Block).  `IMGSRC` kann nicht weiter nach oben: die naechste 128-B-Grenze 0700H liesse das Abbild bei 4068H enden.  Waechst das letzte Segment von `mutoscpa` (C8B6H) darueber hinaus, muss der Plan geaendert werden (`build.py` bricht ab).

**Bau** (`mutos-plus/mutos_io/build.py`): M80/LINKMT bauen nur den Code; `build.py` fuellt ihn mit 00H bis `IMGSRC` auf, haengt `abbild()` an und fuellt auf 128 B.  `IMGSRC`, `IMGLEN`, `IMGDST` stehen nur als `EQU` in `m8kboot.mac`; `build.py` liest sie dort.  Abbruch: Code laenger als `IMGSRC`-100H, `len(abbild()) != IMGLEN`, Abbild ueber 4000H.  Der Schritt haengt an `cpm_bau.baue` und gilt damit fuer Bau, `--out` und `--check`.  `--check` prueft zusaetzlich (`pruefe_einbettung`): Abbild an Offset 0580H byteweise == `abbild()`, nur 00H dahinter, die Befehlsfolge `LD HL / LD DE / LD BC / LDIR` mit genau diesen drei Werten und `LD HL,C968H` der BIOS-Pruefung.  `cpa_disk.bootdiskette` ersetzt das Abbild in der `.COM` durch ein frisches `abbild()` (wie frueher die frisch gebaute `MUTOSIO.IMG`).

**Messwerte** (*gemessen* 2026-12-07, 4-Floppy-Bootdiskette, `mark` vor dem Tippen von `M8KBOOT`+Return bis Haltepunkt 9000H, Maschinentakte, Tippen in beiden Laeufen gleich enthalten):
vorher (8079b56, `MUTOSIO.IMG` als Datei) **28 033 221**, nachher **26 212 360** (-1 820 861, -6,5 %).  Die Zeit haengt an der Plattenlage; andere Disketten wurden nicht gemessen.
Abnahmelaeufe: `tests/test_plus_cpa*.py` **88 bestanden, 2 uebersprungen** (35:50 min; uebersprungen: `plus`-Kernel ohne `K1520_PLUS_KERNEL`, Langtest ohne `K1520_PLUS=1`).  Darin `kstart`, `cpa_lauf probe` und `boot` (Original-Kernel, `test_a_standardwerte`), Bootdiskette ohne `MUTOSIO.IMG`, `OVERBI` (Vergleichswert im Code gepatcht: CB00H passt, CB01H -> Meldung und `A>`, 2-Floppy-CP/A), `BADI`, reserviertes Feld mit anderem Namen.

## 10. Format 1 in `mutoscpa` (Plan 54a K6.2)

`PLATTE` nimmt die Format-ID aus `CFGTAB`+5+Einheit.  Index ist die **MUTOS-Einheit** (`V_UNIT`), nicht das Laufwerk: die Maske ordnet nur `TAB_RK_LAUFWERK[Einheit] = Laufwerk` um.
Die Tabelle des Kernels bei `EB80H` (§8) ist ebenso je Einheit aus denselben Blockbytes (36+i) gebildet.  Einheiten 4..7 haben kein Formatbyte (= 0).

| Format | SPT im BIOS-DPB | BIOS-Spur | Satz (`SETSEC`) | Bloecke |
|---|---|---|---|---|
| 0, 26 x 128 | 26 | `q + 1` | wie bisher (Verschraenkung, Spurversatz 6, `INVT`) | wie bisher |
| 0, 8 x 512 | 32 oder 36 | `l div 32 + 1` | `l mod 32 + 1` | wie bisher |
| 1, WEGA 9 x 512 doppelseitig | **muss 36 sein**, dazu DPB-Pruefung (unten) | `l div 36` (Basis 0) | `l mod 36 + 1` | 0..1439 |

(`l = 4*bn + j`.)  `EIO` (`PL_FEHLER`, kein `SETTRK`/`READ`/`WRITE`) bei Format 1: SPT nicht 36, DPB nicht doppelseitig mit 160 Spuren, `bn >= 1440`, oder der Auftrag reicht ueber Block 1439 hinaus.  Unbekannte Format-ID ebenso (`M8KBOOT` laesst sie nicht durch).
Format 0 ist in den BIOS-Aufrufen unveraendert (*abgeleitet* aus der Quelle: Spurbasis `V_BASE` = 1 statt `INC A`, `PL_RECORD` prueft "26" statt "32", `JR` -> `JP` am Schleifenende).
**Platz** (*gemessen*, M80-Listing): Die Format-1-Pruefung (`PL_FMT1`) und die Abmeldung (`PL_ABMELDEN`) liegen in Segment 9000H (endet vor 9237H, frei bis 9400H **457 B**); Segment 9400H endet vor A3C7H, frei bis A400H **57 B**.
Abbild gleich gross (14 696 B); `mutoscpa.bin` 5376 -> 5632 B (Segment 9000H braucht eine dritte 100H-Seite); `CFGTAB` A258H -> A28CH.

**Messwerte** (*gemessen* 2026-12-07 im Emulator, `tests/test_plus_cpa_k62.py`; Kernel K6.1, sha256 `537b2648...`; Format 1 auf Einheit 3 direkt im Patch-Block gesetzt; Abbild als rohe Sektorfolge `ds80_9x512`, je Block ein anderes Muster):

* Einheit 3 ueber die Maske auf Laufwerk B:, Einheit 1 auf D:.  `/dev/rrk3`: alle Bloecke 0..1439 einzeln (512 B) und in 180 Auftraegen zu 4096 B gelesen, 0 abweichend, 0 Fehler.
* Geschrieben 73 Bloecke (0, 8, 9, 17-18 ueber eine Spurgrenze, 100-102, 700-763 am Stueck, 1439): das Abbild gleicht danach dem Soll in allen 1440 Bloecken (0 fremde Aenderungen).
* Block 1440: `ENXIO` (Kernel); 8 Bloecke ab 1432: gut; 8 Bloecke ab 1436 und Schreiben von 2 Bloecken ab 1439: `EIO` (`mutoscpa`).
* Format 0: `cpa_lauf probe` und `boot` (Original-Kernel, 26 x 128) ohne Fehlschlag; Maschinentakte gesamt gegen `a4c62fa`: probe 782 725 523 -> 782 724 556, boot 2 982 429 665 -> 2 983 229 210 (+0,03 %; die Skripte enthalten feste Laufzeiten).
  Einseitige 8 x 512-Diskette als `/mnt`: Datei von 100 000 B im Gast kopiert, auf dem Host gleich.

### 10.1 DPB-Pruefung und Abmeldung nach Fehlern

SPT 36 meldet das BIOS fuer jede Diskette mit 512-B-Sektoren.  DPB nach `SELDSK` mit E Bit 0 = 0 (*gemessen*, `mutos-plus/versuche/cpa/dpbtest.mac` auf dem 4-Floppy-CP/A, Laufwerk B:; `+15` Flags, `+20` logische Spuren):

| Diskette | SPT | DSM (`+5`) | `+15` | `+18` Schritte | `+20` | Format 1 |
|---|---|---|---|---|---|---|
| einseitig 1 x 26x128 + 8x512 (MUTOS 77 und 80 Zyl.) | 36 | 00B3H | 01H | 1 | 80 | nein |
| einseitig 80 x 8x512 bzw. 9x512 | 36 | 00B3H | 00H | 1 | 80 | nein |
| doppelseitig 40 Zyl. 9x512 | 36 | 00B3H | 20H | 2 | 80 | nein |
| doppelseitig 80 x 9x512 | 36 | 0167H | 20H | 1 | 160 | ja |
| doppelseitig 80 x 8x512; 77 Zyl. 9x512 | 36 | 0167H | 20H | 1 | 160 | **ja, nicht unterscheidbar** |
| doppelseitig 9x512, Spur 0 als 26x128 | 36 | 0167H | 21H | 1 | 160 | nein |
| MUTOS 26x128 | 26 | 007DH | 00H | 1 | 80 | nein |

Regel (`PL_FMT1`): SPT = 36, `(+15) AND BFH` = 20H (Bit 5 doppelseitig, ungerade Spuren auf Seite 1, keine 26x128-Spur; Bit 6 "keine Erkennung" ohne Bedeutung), `+20` >= 160.
**Abmeldung:** jedes `PL_FEHLER` (alle Formate, auch BIOS-Fehler) setzt `V_ANGEM[Einheit]` = 0; der naechste Zugriff -- auch die Wiederholung des Kernels -- ruft `SELDSK` mit E Bit 0 = 0, das BIOS erkennt das Format neu.  Gueltige Zugriffe sind unveraendert.

### 10.2 Diskettenwechsel im Laufwerk (*gemessen*, `tests/test_plus_cpa_k62.py`, `tests/test_plus_cpa_k62b.py`)

Das BIOS erkennt das Format nur bei `SELDSK` mit E Bit 0 = 0.  `mutoscpa` ruft so beim ersten Zugriff nach der Maske, nach einem Fehler und seit K6.2b vor **jedem Lesen, das Block 1 (Superblock) einschliesst** (§10.4).

| Lage | Ergebnis |
|---|---|
| Format 1, einseitige 8x512 beim ersten Zugriff bzw. beim `mount` | Lesen und Schreiben `EIO`, kein `SETTRK`, Diskette byteweise unveraendert; 9x512 danach ohne Neustart richtig |
| Format 0, doppelseitige 9x512 (seit K6.2b abgelehnt) | `mount`, Lesen und Schreiben `EIO`, Diskette unveraendert.  Vorher (f33d777): `mount` gelang, Lesen lieferte ohne Fehler falsche Daten |
| Format 0, `mount`/`umount` 26x128 -> 8x512 -> 26x128 | jede Diskette richtig erkannt (Name und 20 000 B Datei) |
| Format 1, 9x512 angemeldet, dann einseitige 8x512, **Rohzugriff ohne Block 1** | **nicht bemerkt**: bis zum ersten Fehler liefert Lesen Erfolg (Block 20 aus dem BIOS-Puffer) und **Schreiben trifft still die falsche Diskette** (2 Sektoren eines Blocks); danach alles `EIO` |

### 10.3 Grenzen

* **Puffercache des Kernels:** bis K6.2c verwarf niemand die Puffer eines Geraets, `mount` konnte den Superblock der alten Diskette aus dem Cache nehmen.  Seit K6.2c behoben (§10.6).
  Es bleibt: Zugriffe auf das Blockgeraet `/dev/rkN` **ohne** `mount` koennen weiter Bloecke der alten Diskette aus dem Cache liefern (`/dev/rrkN` geht am Cache vorbei).
* Rohzugriffe und Schreibzugriffe ohne Block 1 sind ungeschuetzt (Tabelle §10.2), ebenso ein Wechsel unter eingehaengter Diskette (`sync` schreibt auf die neue) und `mkfs`/`dd` nach einem Wechsel ohne vorheriges Lesen von Block 1.
* Zwei Disketten desselben Formats werden vom Format her nicht unterschieden (belanglos: `mount` liest alles neu, §10.6).
* Eine doppelseitige 8x512 oder 77-Zylinder-Diskette in einer Format-1-Einheit besteht die Pruefung (Fehler erst an den fehlenden Sektoren).  Eine einseitige 80 x 9x512 in Format 0 wird nicht abgelehnt.  Nicht an echter Hardware gemessen.

### 10.4 Neuanmeldung beim Lesen des Superblocks (K6.2b, Entscheidung 2026-12-08)

**Regel** (`PL_SUPER`): Lesen mit erstem Block 1, oder erstem Block 0 und mehr als 4 Saetzen, setzt `V_ANGEM[Einheit]` = 0.  "Schliesst Block 1 ein" statt "beginnt bei Block 1": `bread` verlangt genau einen Block (512 B, also Block 1 selbst), `physio` (`/dev/rrkN`) reicht Blocknummer und Laenge (bis 4096 B) unzerlegt weiter, so dass `dd bs=4k` von Block 0 sonst durchrutschte.  Schreiben meldet nicht ab.
*Gemessen* an `/dev/rrk3`: Neuanmeldung bei (0, 8 Bloecke), (1, 1), (1, 8); keine bei (2, 1), (0, 1), Schreiben (400, 1).

**Format 0 lehnt doppelseitige 512-B-Disketten ab** (`PL_FMTID`: SPT nicht 26 und DPB+15 Bit 5).  Ohne das erkennt das BIOS die 9x512 zwar neu, meldet aber wie fuer 8x512 SPT 36, und `mutoscpa` laese still falsche Bloecke.

**Verzoegertes Schreiben des BIOS** (*abgeleitet* aus `biosdsk.mac` `seldsk`, `drw`, `dbtrw`; Wirkung *gemessen*): `SELDSK` mit E Bit 0 = 0 **verwirft** einen veraenderten Puffer des angemeldeten Laufwerks (er geht verloren, er kommt nicht auf die neue Diskette); den eines anderen Laufwerks schreibt die Formaterkennung vorher aus.
Nach einem gelungenen Auftrag ist nichts offen: der letzte Satz hat Schreibtyp 1, ebenso das Blockende.  **Nach einem Fehler war etwas offen:** scheitert bei Schreibtyp 0 das Vorlesen, markiert das BIOS den Puffer trotzdem als veraendert; die letzte Wiederholung des Kernels liess ihn stehen, und der naechste gepufferte Zugriff oder die naechste Formaterkennung eines anderen Laufwerks haette ihn geschrieben, gegebenenfalls auf eine inzwischen gewechselte Diskette.
`PL_IOFEHL` ruft deshalb nach einem fehlgeschlagenen Schreiben sofort `SELDSK` mit E Bit 0 = 0 desselben Laufwerks.  *Gemessen* (Sektor 2 des Puffers fehlt): ohne den Aufruf wird Sektor 1 trotz `EIO` beschrieben, sobald ein anderes Laufwerk angemeldet wird; mit ihm bleibt er unveraendert.

**Kosten** (*gemessen*, `logpoint` um `CALL B_SELDSK`): mit Formaterkennung 1,8 bis 3,5 Mio. Takte (0,7 bis 1,4 s bei 2,4576 MHz; 26x128 bis 3,5, 8x512 1,8 bis 3,2, 9x512 2,15; abgelehnte Wiederholungen 0,67), ohne 451 bis 1751 Takte.  Anfall: je `mount`, beim Start (`iinit`) und je `df`/`icheck` auf dem Rohgeraet; `sync` liest Block 1 nicht.
Gesamttakte gegen f33d777: `cpa_lauf probe` 782 724 556 -> 785 111 699 (+0,30 %), `boot` 2 983 229 210 -> 2 983 629 723 (+0,01 %); die Skripte enthalten feste Laufzeiten.
Wurzel und Swap lesen nach der Neuerkennung richtig (`boot` ohne Fehlschlag).

**Platz** (*gemessen*, M80-Listing): Segment 9000H endet vor 927EH (frei **386 B**), Segment 9400H **63 B** frei; `mutoscpa.bin` 5632 B und Abbild unveraendert gross; `CFGTAB` A28CH -> A286H (`m8kboot.mac` nachgezogen).

### 10.5 Format-1-Datendiskette anlegen und benutzen (Plan 54a K6.3)

1. Voraussetzungen: Kernel mit Marke `M8KCFG1` (K6.1, fuer den Diskettenwechsel K6.2c) und Format 1 fuer die Einheit, einzustellen mit `M8KCFG` (§11).
2. Diskette auf dem Host anlegen (Medium 80 Zylinder doppelseitig 9 x 512, Dateisystem ab Zylinder 0, Block n = Byte n*512 im `.img`):

       K1520_FS_UHR=536457600 ../a5120emu/tools/dev.sh tool k1520disktool create "$PWD/daten.img" --fs wega_ds80_9x512 --blocks 1440 --label daten

   Ohne `--inodes` entstehen 456 Inodes (`s_isize` 59), wie bei `mkfs`; Nutzlast 1380 Bloecke (706 560 B einschliesslich indirekter Bloecke).
   `K1520_FS_UHR` setzt die Zeitstempel auf 1987.  Im Emulator: `mount D daten.img ds80_9x512`.
   Oder im Gast auf einer formatierten Diskette: `mkfs /dev/rrk3 1440` (`mkfs` liegt auf der CMD-Diskette unter `etc/`).
3. Im Gast: `/etc/mount /dev/rk3 /mnt` ... `/etc/umount /dev/rk3`; `sync`.  Pruefen nur ausgehaengt auf dem Rohgeraet: `icheck`/`dcheck`/`ncheck`/`df /dev/rrk3`.
   Wechsel der Diskette: §10.2, Grenzen §10.3.

**Passung DiskTool <-> Kernel** (*gelesen* `mutos-plus/kernel/h/filsys.h`, `core/filesystem/wega/wega_fs.cpp` im Emulatorprojekt; *gemessen* durch die Laeufe unten): Superblock in Block 1, gleiche Feldlagen
(`s_isize` 0, `s_fsize` 2, `s_free` 8, `s_inode` 210, `s_time` 414, `s_tfree` 418, `s_tinode` 422, `s_m` 424, `s_n` 426), big-endian, 3-Byte-Adressen in 64-B-Inodes, Freiliste mit 50er-Ketten.
Unterschiede zu `mkfs` ohne Wirkung auf den Kernel: `s_m`/`s_n` = 1/72 statt 3/500 (also andere Reihenfolge der Freiliste; gelesen wird beides nur von `icheck -s`), `s_ninode` = 0 (der Kernel sucht die Inode-Liste beim ersten `ialloc` ab).

**Messwerte** (*gemessen* 2026-12-08, `K1520_PLUS_KERNEL=<mutos_1216, sha256 537b2648...> python3 -m pytest tests/test_plus_cpa_k63.py -s`: 2 bestanden, 433 s; Gastlaeufe 141 s, 87 s, 85 s):

| Schritt | Ergebnis |
|---|---|
| leere Diskette (DiskTool) | `df` 1380 |
| 12 Dateien (0 B .. 204 800 B) in 3 Unterverzeichnissen, dann `fill1` | `fill1` 265 728 B, dann `ENOSPC` (28), Konsole `no space on dev 4/3`; neue Datei: 0 B, `ENOSPC`; alle 13 Dateien im Gast gleich |
| `rm` von 5 Dateien (darunter `fill1` und 204 800 B), 3 neue, dann `fill2` | `df` 1082 nach `rm`; `fill2` 353 280 B bis `ENOSPC` |
| Host (eigener Parser und `k1520disktool get`) | 12 Dateien, 692 427 B byteweise gleich; 1381 von 1381 Datenbloecken belegt, keiner doppelt; Block 1439 = Block 137 von `fill2`; 4 Dateien mit doppelt indirektem Block; `check --full` ohne Befund |
| `icheck` (ausgehaengt) | `files 17 (r=13,d=4)`, `used 1381 (i=11,ii=8,iii=0,d=1362)`, `free 0`, `missing 0` |
| `dcheck`, `ncheck` | keine Meldung; 15 Namen = die 12 Dateien und 3 Verzeichnisse |
| `df` | `bad free count, b=1` / `/dev/rrk3 0` (siehe unten) |
| neuer Start, dieselbe Diskette | alle 12 Dateien gleich; `icheck`/`dcheck`/`ncheck`/`df` wie oben |
| danach alles geloescht | `icheck` `files 2`, `used 1`, `free 1380`, `missing 0`; `df` 1380 |
| `mkfs /dev/rrk3 1440` auf mit E5H beschriebenem Abbild | `isize = 456`, `m/n = 3 500`; `free 1380`; gefuellt bis `ENOSPC` (3 Dateien, 698 556 B, Host gleich, Block 1439 = Block 1062 von `fill`); `used 1381 (i=4,ii=10,iii=0,d=1367)`, `free 0`, `missing 0`; `check --full` ohne Befund |

`bad free count, b=1` bei **voller** Diskette ist kein Datenfehler: `alloc` laesst `s_nfree` = 0 zurueck (`mutos-plus/kernel/c/alloc.c`, `nospace`), `df` zieht davon 1 ab und meldet das vor der 0 (`mutos8000/userspace/df/df.c`, `alloc`; V7-Verhalten, formatunabhaengig nach Quelle).
Nicht gemessen: `.hfe`-Abbild und echte Hardware (`icheck -s`: §12).

### 10.6 Puffer beim `mount` verwerfen (K6.2c, Entscheidung 2026-12-08)

`binval(dev)` (`mutos-plus/kernel/c/bio.c`, nur mit `-DPLUSCFG`), aufgerufen von `smount` (`mutos-plus/kernel/c/sys3.c`):

1. `bflush(dev)` schreibt die verzoegerten Bloecke (`B_DELWRI`) des Geraets aus.  `bflush` **startet** die Schreibzugriffe nur (`B_ASYNC`) und sieht nur die freie Liste (*gelesen*).
2. Danach Durchlauf der Geraetekette (`d_tab->b_forw`) unter `spl6`: ist ein Puffer von `dev` belegt (laufende E/A), `B_WANTED`, `sleep` wie in `getblk`, von vorn bei 1.
3. Freie Puffer von `dev`: `b_dev = NODEV`.  Sie bleiben in der Kette, bis `getblk` sie neu vergibt (umgehaengt wird dort); `incore`/`getblk` vergleichen `b_dev`.  So loest auch `brelse` einen fehlerhaften Puffer.

**Ort:** in `smount` nach der Pruefung "schon eingehaengt" (`EBUSY` ohne Verwerfen; Wurzel, Swap und Pipe sind dasselbe Geraet 0402 und stehen in `mount[0]`) und nach `d_open`, vor dem `bread`.
Swap- und Rohzugriffe benutzen eigene Kopfpuffer, die nicht in der Kette stehen.  Ein fehlgeschlagenes `mount` laesst nichts zurueck (Lesefehler: `brelse` loest den Puffer).
**Nicht in `sumount`:** das deckte Zugriffe auf das Blockgeraet zwischen `umount` und `mount` nicht ab; die eine Stelle vor dem Lesen des Superblocks genuegt.
Verzoegerte Daten, die beim `mount` noch anstehen (Blockgeraet beschrieben, ohne `sync`), werden auf die **jetzt** eingelegte Diskette geschrieben -- wie bisher beim naechsten `sync`.

*Gemessen* (`tests/test_plus_cpa_k62c.py`; alle Schritte in **einem** Prozess, der zum Wechsel auf eine Konsolzeile wartet, also kein Programmstart und kein anderer Block dazwischen):

| Lauf | Kernel K6.1 (`537b2648...`) | Kernel K6.2c (`27aa2838...`) |
|---|---|---|
| 26x128 a -> 26x128 b -> 8x512, je `mount`, `/mnt/wer` | dreimal `a26`; nur 2 statt 3 Neuanmeldungen der Einheit (das zweite und dritte `mount` lesen Block 1 nicht) | `a26`, `b26` (mit Datei `neu`), `s8` |
| Format 1: 9x512 -> 8x512 -> andere 9x512 | `mount` der falschen Diskette **gelingt**; danach `EBUSY`; die dritte, **nie eingehaengte** Diskette ist hinterher veraendert (der alte Stand wurde auf sie geschrieben) | falsche Diskette: `EIO`, byteweise unveraendert; dritte richtig |
| Datei 3300 B, `umount`, `mount` | gleich | gleich; Host: `get` gleich, `check --full` ohne Befund |
| 32 B ueber `/dev/rk3` (verzoegert), `mount`, sofort roh lesen | noch nicht auf der Diskette | auf der Diskette |

Abnahmelauf `K1520_PLUS_KERNEL=<mutos_1216, 27aa2838...> python3 -m pytest tests/test_plus_cpa*.py`: **107 bestanden, 1 uebersprungen** (Langtest ohne `K1520_PLUS=1`), 59:58 min; darin die Arbeitstests ueber CP/A mit `bewerten: no failure`.
`test_plus_cpa_k62b.py::test_format1_mount_wechsel` erwartet jetzt zwei Lesezugriffe auf Block 1 (vorher einen) und braucht damit einen K6.2c-Kernel.  Abbilder, die nur gelesen wurden, aendern sich weiterhin (Zugriffszeit der Inodes, V7).

## 11. WEGA-Format benutzen; Formatwahl und Kernelpruefung (Plan 54a K6.6)

**Anleitung** (720K-Datendiskette, z. B. an Einheit 3 = `/mnt`; die Wurzel im WEGA-Format: §13):

1. **Kernel:** ein `mutos-plus`-Kernel mit Marke `M8KCFG1` (K6.2c) als `MUTOS.SYS` auf der Bootdiskette (oder ein anderer Name, den `M8KCFG` eingetragen bekommt).  Der Original-Kernel kann nur Format 0.
2. **Diskette** (80 Zylinder, doppelseitig, 9 x 512): auf dem Host `k1520disktool create daten.img --fs wega_ds80_9x512 --blocks 1440` (§10.5), oder im Gast auf einer formatierten Diskette nach Schritt 4 `mkfs /dev/rrk3 1440` (`etc/mkfs` der CMD-Diskette).
3. **`M8KCFG`** unter CP/A: bei `Unit 3 format (0 = MUTOS, 1 = WEGA 9x512 720K) [0]:` eine `1` tippen, uebrige Fragen mit Return, `Save? (Y/N)` mit `Y`.
4. **`M8KBOOT`**, Diskette in das Laufwerk der Einheit (Bedienmaske), `r`; in MUTOS `/etc/mount /dev/rk3 /mnt`, am Ende `/etc/umount /dev/rk3` und `sync`.

**`M8KCFG`:** nach den vier Laufwerksfragen (und der Duplikatpruefung) vier Formatfragen; Return behaelt.  Der Wert wird auch beim Behalten geprueft: nur `0` und `1` (`Invalid format (use 0 or 1)`); die Sperre fuer Einheit 2 (nur Format 0) galt bis K6.5 (§13).  Ist danach ein Format != 0 gesetzt, erscheint nach den Fragen und in der Zusammenfassung der Hinweis `Note: format 1 needs a kernel that supports it (marker M8KCFG1), otherwise M8KBOOT returns to CP/A.`; die Zusammenfassung zeigt je Einheit `Unit n drive  : X  format: f`.  Alte kurze Bloecke bleiben gueltig (Format 0).  `M8KCFG.COM` 2816 -> 3200 B.  Ist Einheit 2 (Wurzel) nicht Format 0, folgt ein zweiter Hinweis (Marke `M8KCFG2`, Dateisystem hoechstens 1026 Bloecke); `m8kcfg.com` seit K6.5 3328 B.

**`M8KBOOT`:** ist mindestens eine Einheit nicht Format 0, sucht er die 8 Bytes `M8KCFG1`,0 im Lesestrom der Kerneldatei (`SCAN`, Zustand `MPTR` ueber die 4-KB-Stuecke hinweg; `M` kommt nur am Anfang der Marke vor, nach einer Abweichung beginnt die Suche daher bei `M` an Stelle 1, sonst an Stelle 0).  Fehlt die Marke: `M8KBOOT: KERNEL CANNOT USE THIS FORMAT` (bis K6.5 `KERNEL SUPPORTS FORMAT 0 ONLY`), Warmstart nach `A>` -- nach dem Kernel, vor EM-Tabelle, Verschieben des Abbilds und Freigabe des U8001, also auch bei `M8KBOOT K`.  Das Suchmuster liegt invertiert im Lader (die Kennung `M8KCFG` darf in der `.COM` nur einmal vorkommen, `build.py`).  Bei nur Format 0 wird nicht gesucht.  Nicht geprueft wird, **welche** Marken-Version der Kernel hat (K6.1 ohne `binval` besteht die Pruefung, §10.6).

**Messwerte** (*gemessen*, `tests/test_plus_cpa_k66.py`):

| Lauf | Ergebnis |
|---|---|
| (a) Format 1 auf Einheit 3, Original-`mutos_1216`, `M8KBOOT` und `M8KBOOT K` | Meldung, `A>`, weder 9000H noch die Freigabe erreicht, kein `OUT (0A9H),2CH`; einziges `RESET16 0` ist der Augenblick in `EMINIT` beim Umschalten der PIO (mit `STOP16`, seit C2.3 unveraendert) |
| (b)+(e) Kernel K6.2c (`27aa2838...`), Format 1 in `M8KCFG` getippt (Einheit 2 abgelehnt), `M8KBOOT`, `mount` | Block-Bytes 36..39 = 0 0 0 1; 720K-Diskette eingehaengt, Datei von 3150 B in den Bloecken 727..733 gleich |
| (c) Format 0, Original und K6.2c | EM-Segment 0 == Kerneldatei, Sprung nach 9000H (voller Boot mit Arbeitstests: `tests/test_plus_cpa_k5.py`) |
| (d) Marke ueber der 4-KB-Grenze (nach 1, 4, 7 Byte), `MM8KCFG1`, Teiltreffer davor, Dateiende | gefunden (Freigabe erreicht) |
| (d) ohne NUL, `M8KCFG2`, ohne `1`, Fremdbyte, `M88KCFG1`, ohne `M`, Datei endet vor dem NUL | alle sieben abgelehnt |

Zeit (erster bis letzter EM-Zugriff des Laders, Kernel 36 864 B): Format 0 vorher 15 441 826 Takte, jetzt 15 442 284 (+458); Format 1 18 990 059 (**+3,55 Mio. Takte**, rund 1,4 s fuer die Suche).

Abnahmelauf `K1520_PLUS_KERNEL=<mutos_1216, 27aa2838...> python3 -m pytest tests/test_plus_cpa*.py` (2026-12-08): **118 bestanden, 2 gescheitert, 1 uebersprungen** (Langtest), 58:06 min.
Die zwei waren `test_plus_cpa_k5.py::test_tabelle_im_em[format1-*]`: sie stellten Format 1 mit dem Original-Kernel ein, den der Lader jetzt abweist (beabsichtigt).  Der Test haengt dort nun die Marke an die Kerneldatei; danach nur diese Testgruppe wiederholt (8 bestanden), nicht die ganze Suite.

## 12. Dateisystemwerkzeuge auf Format 1 (Plan 54a K6.4)

`icheck`, `dcheck`, `ncheck`, `df`, `mkfs`, `clri` sind die Originalprogramme der CMD-Diskette (`etc/`, `bin/df`), `fsck` ist `mutos-plus/userspace/ergaenzung/fsck/fertig/fsck.bin` (V7-Addenda, Plan 56, abgenommen).
**Kein Werkzeug wurde geaendert.**  *Gemessen* 2026-12-08 mit `tests/test_plus_cpa_k64.py` (Kernel `27aa2838...`, Einheit 3, 1440 Bloecke; Host-Gegenprobe mit eigenem Parser und `k1520disktool check --full`).

### 12.1 Bedienung

* Immer **ausgehaengt** auf dem Rohgeraet `/dev/rrk3`.
* Freiliste kaputt oder Bloecke "missing": `icheck -s /dev/rrk3`, danach `icheck`, `dcheck`.
* Kaputte Datei: `ncheck` (Name <-> Inode), `clri /dev/rrk3 N`, `icheck -s`, dann einhaengen und den Verzeichniseintrag mit `rm -f` loeschen (**vor** jedem Anlegen einer Datei, sonst zeigt der Eintrag auf die neu vergebene Inode; *aus der Quelle*).
* Oder `fsck /dev/rrk3` (Programm auf eine Diskette kopieren; Fragen mit `y`/`n`, `-y`, `-n`).  Eine Scratch-Datei braucht es auf 1440 Bloecken nicht.

### 12.2 Messwerte

| Pruefung | Ergebnis |
|---|---|
| `icheck -s`, teilbelegt (329 belegt), Freiliste mit doppeltem Block, Dateiblock und Nummer 5000 | vorher `dup`, `dup`, `bad`, `missing 1051`; danach `free 1052`, `missing 0`; Inode-Liste und belegte Bloecke byteweise unveraendert; danach bis `ENOSPC` gefuellt, ohne `bad block`/`dup`, Block 1439 belegt, Dateien gleich |
| `icheck -s`, volle Diskette, Freiliste nennt indirekten, Verzeichnis- und Datenblock | vorher 3 x `dup`; danach `free 0`, `df` 0 (ohne `bad free count`), Schreiben `ENOSPC`; nach `rm` neu bis `ENOSPC` gefuellt, `icheck`/`dcheck` sauber, Dateien gleich |
| alle 456 Inodes (`mkfs /dev/rrk3 1440`; Verzeichnis mit 340 Dateien = 11 Bloecke + indirekter Block; 40 Unterverzeichnisse; 12 Ebenen) | naechstes Anlegen (`creat`, `mknod`): `ENOSPC` (28), Konsole `Out of inodes on dev 4/3`, `mkdir: cannot make directory`; vorhandene Dateien bleiben beschreibbar; nach `rm` einer Datei genau wieder eine.  `icheck` `files 456`, `missing 0`; `dcheck` ohne Meldung; `ncheck` nennt genau die Namen des Hosts |
| `mkfs /dev/rrk3 proto` (600 Inodes; Dateien 0, 1, 5120, 5121, 65 024 B, Geraetedatei, Verzeichnis mit 330 Eintraegen) | Inhalte im Gast und am Host gleich; weiter beschrieben bis `ENOSPC`; `icheck`/`dcheck` sauber |
| `mkfs` mit Protodatei, Datei von 128 Bloecken | `indirect block full`, Rueckgabe 1, Dateisystem trotzdem geschrieben: alle 128 Bloecke `missing` |
| `clri` auf eine Datei mit 127 + 1 Bloecken | `icheck` `missing 128`; `dcheck` `N 1 0`; nach `icheck -s` frei 128, der `dcheck`-Befund bleibt; nach `rm -f` sauber |
| `fsck -y` nach vom Host gesetzten Schaeden (Verzeichnis-Inode genullt, ein Block in zwei Dateien, Blocknummer 5000, falsche Linkzahl, kaputte Freiliste) | meldet `BAD`, `DUP`, `UNALLOCATED`, `UNREF DIR`, `LINK COUNT`, `FREE INODE COUNT`, `BAD FREE LIST`; Teilbaum nach `lost+found/000314`; **beide** Dateien mit dem doppelten Block und die mit der falschen Nummer werden geloescht; danach `fsck -n`, `icheck`, `dcheck`, `check --full` ohne Befund, alle uebrigen Dateien gleich.  `fsck -n` aendert nichts und wiederholt `UNREF DIR` je verwaister Ebene |

### 12.3 Grenzen

| Programm | Grenze | Beleg |
|---|---|---|
| `ncheck` | `HSIZE` 1103: hoechstens **1102 Verzeichnisse** (mit Wurzel), beim 1103. `ncheck: out of core-- increase HSIZE`, Rueckgabe 1, keine Ausgabe.  Dateien zaehlen nicht.  Auf 1440 Bloecken nur mit mehr als 456 Inodes erreichbar | *gemessen* (1200 Inodes) |
| `dcheck` | Verweiszaehler ist ein Byte: Linkzahl > 255 (254 Unterverzeichnisse in einem Verzeichnis, schon mit 456 Inodes moeglich) ergibt die **falsche** Meldung `N 255 262`; `fsck` meldet dort nichts | *gemessen* |
| `dcheck`, `ncheck` | Verzeichnisse nur direkt + einfach indirekt (138 Bloecke = 4416 Eintraege); `dcheck` begrenzt auf 40 000 Inodes | *aus der Quelle* |
| `icheck` | keine Inode-Tabelle; Bitmap nach `s_fsize` (173..180 B); `-s` verwendet `s_n` <= 500 | *aus der Quelle*; bis 11 408 Inodes *gemessen* |
| `icheck`, `dcheck` | Listen `-b`/`-i` fassen 10 Eintraege, der 10. schreibt dahinter | *aus der Quelle* |
| `mkfs` | Groessenform: `s_fsize/25*8` Inodes (456); Protodatei: waehlbar, `s_isize` = n/8 + 3 (11 400 -> 11 408 Inodes, 12 Datenbloecke, *gemessen*).  Dateien und Verzeichnisse aus der Protodatei hoechstens **127 Bloecke** (65 024 B) | *gemessen*; Verzeichnisfall *aus der Quelle* |
| `clri` | prueft die Inode-Nummer nicht gegen `s_isize`: zu grosse Nummern nullen 64 B im Datenbereich | *aus der Quelle* |
| `fsck` | 1,2 KB Tabellen bei 456 Inodes; ohne Scratch-Datei auch bei 11 408 Inodes (*gemessen*).  Grenze nach Kopf der Binaerdatei und `MAXDATA` rund 12 700 Inodes (*hergeleitet*), mehr passt nicht auf 1440 Bloecke.  Feste Listen: 100 doppelte Bloecke, 20 Inodes mit Linkzahl 0, je Inode 10 `BAD`/`DUP` | *gemessen* / *aus der Quelle* |

### 12.4 Superblockzaehler (V7-Verhalten)

`icheck -s` schreibt `s_tinode` = 0 und `s_tfree` = freie Bloecke + 1 (`makefree` zaehlt `bfree(0)` mit; *gemessen*), `mkfs` ebenfalls `s_tfree` um 1 zu hoch.
Folgen: `k1520disktool check` warnt `wega.inode.zaehler` (auch spaeter, der Kernel zaehlt nicht neu), `fsck` fragt `FREE BLK COUNT WRONG` / `FREE INODE COUNT WRONG` und berichtigt mit `y`.
Auf Daten und Belegung ohne Wirkung (`df`, `icheck` zaehlen die Liste selbst).


## 13. Wurzel auf dem WEGA-Format (Plan 54a K6.5)

Aufteilung der 1440 Bloecke: **Dateisystem 0..1025** (57 Zylinder), **Swap 1026..1439** (414 Bloecke, 23 Zylinder).  Ein Kernel fuer beide Wurzelformate; auf einer Format-0-Wurzel bleiben `swplo` 250 und `nswap` 244.

### 13.1 Anleitung

1. **Kernel:** `mutos-plus`-Kernel ab K6.5 (Marken `M8KCFG1` und `M8KCFG2`; `tools/plus/gastbau.py`) als `MUTOS.SYS` auf die Bootdiskette.
2. **Wurzeldiskette** (80 Zylinder, doppelseitig, 9 x 512) auf dem Host aus der vorhandenen 26x128-Wurzel bauen:

       python3 -I tools/disks/bau_wurzel_wega.py [--quelle <wurzel.hfe>] [--ziel root_wega.img] [--ueberschreiben]

   Uebernimmt Dateien, Verzeichnisse, Geraetedateien, Rechte, Eigentuemer und Aenderungszeiten (`k1520disktool get`/`put`), legt das Dateisystem mit `s_fsize` 1026 an (328 Inodes) und liest es zum Vergleich zurueck.
   Harte Links (Nicht-Verzeichnis mit mehr als einem Namen) bricht das Werkzeug ab (die Wurzel hat keine).  Ziel ist ein rohes Sektorabbild (`.img`, Block n = Byte n*512); im Emulator `mount C root_wega.img ds80_9x512`.
   `/etc` braucht keine Aenderung: kein `rc`, `.profile` nennt keine Groessen, `/dev/swap` ist weiter `4,2`; `mtab` schreibt `mount` selbst.
3. **`M8KCFG`:** bei `Unit 2 format` eine `1`, `Save? (Y/N)` mit `Y`.
4. **`M8KBOOT`**, die neue Wurzel in das Laufwerk der Einheit 2 (Bedienmaske, Standard C:), `r`.

**Wurzeldiskette:** `M8KBOOT` prueft nur den Kernel.  Eine Wurzel mit einem Dateisystem ueber 1026 Bloecke (z. B. `mkfs /dev/rrk2 1440` oder `create --blocks 1440`) wird seit K8 vor dem Kernelstart abgewiesen (§14).
Nach dem UDOS-Start gilt weiter nur Format 0; steht dann noch eine alte Tabelle mit Format 1 im EM (Restrisiko, Plan 54a §2.1), fuehrt der Kernel den Swap hinter dem Ende der kleinen Diskette (*abgeleitet*: Plattenfehler, `IO err in swap`).

### 13.2 Kernel und Lader

* `startup()` (`mutos-plus/kernel/c/machdep.c`) ruft vor `mfree(swapmap, nswap, 1)` / `swplo--` die Routine `swapcfg()` (`mutos-plus/kernel/c/rk.c`, beides nur mit `-DPLUSCFG`): `swapdev == rootdev`, `rkblks(minor(rootdev)) == 1440` (nur bei gueltiger Tabelle) und Format-ID 1 -> `swplo` 1026, `nswap` 414.
* Rechenwege (*gelesen*): `swplo` ist `daddr_t` (32 Bit); `swap()` und `exec` (`sys1.c`) addieren darauf.  Die Eintraege der `swapmap` sind 16 Bit (Adressen 1..414).  `ps` liest `swplo` aus dem Kernel und rechnet in `long`; `pstat` benutzt weder `swplo` noch `nswap`.
  Hoechster erreichbarer Block 1025 + 414 = 1439 = letzter Block unter der Grenze von `rkblks`.
* Marke `M8KCFG2`: `M8KBOOT` (`CHKFMT`, +11 B) sucht sie statt `M8KCFG1`, wenn das Format der **Einheit 2** nicht 0 ist (`rootdev` 0402 ist im Lader fest angenommen).  Ein K6.2c-Kernel (nur `M8KCFG1`) und der Original-Kernel werden dann abgewiesen.

### 13.3 Messwerte

*Gemessen* 2026-12-08, `tests/test_plus_cpa_k65.py`, Kernel K6.5 (36 864 B, `81b9619f...`); Plattenauftraege am Postfach `D532H..D53FH` mitgeschrieben (alles ausser den 512-B-Auftraegen des Puffercaches in Segment 0 gilt als Swap).
Last: ein Programm mit 8 (Format 0: 4) Kindern zu je 12 KB Daten, die alle gleichzeitig existieren und danach ihre Daten pruefen, dazu `ps`, `pstat -p`, eine Pipe aus fuenf Prozessen und die Arbeitstests (`cc`).

| Lauf | Ergebnis |
|---|---|
| Original- und K6.2c-Kernel, Format 1 fuer Einheit 2 | `M8KBOOT: KERNEL CANNOT USE THIS FORMAT`, `A>`, U8001 nie freigegeben |
| `M8KBOOT K` mit Format 1 fuer Einheit 2, synthetische Kerneldatei | nur `M8KCFG2` und beide Marken: angenommen; nur `M8KCFG1`: abgewiesen |
| (a) Format 1 in `M8KCFG` fuer Einheit 2 getippt, Boot ueber CP/A | `login:`/Shell, `bewerten: no failure` (mit `ps`, `pstat -p`, `/dev/lp`); Kernel: `swplo` 1025 (nach `swplo--`), `nswap` 414 |
| (a) `ps` / `pstat -p` unter Last | `ps` nennt die ausgelagerten Kinder mit Kommandozeile `/tmp/swl 8` (gelesen aus `/dev/swap`); `pstat -p` 13 Prozesse, Swapadressen bis 12FH (303 > 244) |
| (b) Swap in diesem Lauf | 253 Schreib- und 253 Leseauftraege auf Bloecke 1026..1407 (Ende 1408), kein Swapauftrag unter 1026, kein Auftrag ab 1440; 8 Kinder, Daten alle richtig; auf der Diskette 382 Bloecke ab 1026 geaendert |
| (b) Dateisystem danach | `check --full` ohne Befund, `s_fsize` 1026, alle Dateien der Quelle gleich (ausser `etc/utmp`, `etc/mtab`), im Gast angelegte Datei gleich |
| (c) zweiter Start von derselben Diskette | Datei aus Lauf 1 gleich, Wurzel wieder `check --full` ohne Befund |
| (d) 26x128-Wurzel, mit Tabelle und mit vor dem Start geloeschter Kennung | beide: `swplo` 249, `nswap` 244; 197 Schreib- und 197 Leseauftraege auf Bloecke 250..492 (Ende 493), `bewerten: no failure`, `check --full` ohne Befund |

(e) Ganze Suite in einem Durchgang, `K1520_PLUS_KERNEL=<81b9619f...> python3 -m pytest tests/test_plus_cpa*.py`: **133 bestanden, 1 uebersprungen** (Langtest ohne `K1520_PLUS=1`), 89:34 min.
(f) Fixpunkt des Selbstbaus: `mutos-plus/doc/gastbau.md` §11.

*Nicht gemessen:* echte Hardware, `.hfe`-Abbild der WEGA-Wurzel, `out of swap space` an der Grenze von 414 Bloecken.
Die Pruefung, ob die eingelegte Wurzel zur Aufteilung passt, folgte mit K8 (§14).

## 14. Pruefung der Wurzeldiskette vor dem Kernelstart (Plan 54b K8)

### 14.1 Verhalten

Nach `r` (bzw. beim Autostart sofort) liest `mutoscpa` Block 1 der Wurzeleinheit 2, solange der U8001 im Reset ist.  Gueltig ist die Diskette, wenn

* der Block im Format der Einheit (`CFGTAB`+7) lesbar ist,
* `2 <= s_isize < s_fsize` und `s_nfree <= 50` (Feldlagen 0, 2, 6, grossendig; `mutos-plus/kernel/h/filsys.h`),
* `s_fsize <= swplo`: Typ 1 **250**, Typ 2 **352**, Typ 3 **1026** (die Grenze selbst ist erlaubt; seit K9.2, §16; vorher Format 0 = 250, Format 1 = 1026).

Sonst erscheint der Grund (`root disk: cannot be read` / `no file system` / `file system reaches into the swap area`), danach `Insert the MUTOS root disk in drive C:, then press a key.` (Laufwerk der Einheit 2) mit Signalton; nach der Taste wird neu geprueft.
Es gibt kein Weiter und keinen Rueckweg nach CP/A (Ausschalten/Reset).  Nach bestandener Pruefung, auch beim Autostart ohne Tastendruck:

    Do not remove the root disk while MUTOS runs:
    swapping would destroy the file system of another disk.

Die Wurzeldiskette darf ins Laufwerk der Bootdiskette: mit Maske wechselt man vor `r`, beim Autostart fordert die Pruefung dazu auf.

### 14.2 Vorhandene Wurzeln (*gemessen*, Superblock der Abbilder)

| Wurzel | `s_fsize` | Pruefung |
|---|---|---|
| `root_mfm`, `root_fm`, `m8k2_root.td0`, Archiv `m8k_root.zip` (`bloecke: 250`) | 250 | besteht |
| WEGA-Wurzel (`bau_wurzel_wega.py`) | 1026 | besteht (Format 1) |
| DISK-ROOT: `mutos8000/disks/original/a5120_mutos8000_root.td0`, `..._root_8x512.hfe` | **352** | **abgewiesen** |

**Seit K9.2 (Typ 2, §16) wird DISK-ROOT mit Typ 2 an Einheit 2 und einem `mutos-plus`-Kernel angenommen; die Tabelle gilt fuer Typ 1.**  DISK-ROOT gehoert zu einem Kernel mit `swplo` 352 / `nswap` 256 (UDOS-Ladediskette `k5601_8x512`, `mutos_patch.py`).  Ueber CP/A laeuft der Kernel mit 250: der Swap haette die Bloecke 250..351 ueberschrieben.  Ein auf 352 gepatchter Kernel wird von der Pruefung nicht erkannt (Plan 54b §5 Nr. 3).
`disk_root_26x128.td0` wurde nicht ausgelesen (Daten hinter dem Format).

### 14.3 Technik

* `WURZEL_PRUEFEN` (Segment 9000H) baut in `DCB0` einen Auftrag wie der Kernel (Einheit 2, Block 1, 512 B) und ruft `PLATTE`; deren Ende `PL_ENDE` ist solange ein `RET`.  `PL_SUPER` erzwingt jedes Mal die Formaterkennung; nach bestandener Pruefung meldet `PL_ABMELDEN` die Einheit wieder ab.
* Die Taste kommt ueber `GETC` (BIOS `CONST`/`CONIN`) wie in der Maske; vorher `KBD_FLUSH`.  Vor `INIT` laeuft keine eigene Interruptroutine, die Tastatursperre (`V_KBLOCK`, nur im 50-Hz-ISR noetig) spielt hier keine Rolle.
* Platz (*gemessen*, M80-Listing): Segment 9000H endet vor 93BCH (**68 B** frei); der Hinweistext (105 B) liegt im frueheren Fueller (139 B) vor `PLATTE`.  `CFGTAB` A286H und Abbild (14 696 B) unveraendert, `mutoscpa.bin` 5632 -> 5888 B.  Der Umbau des Speicherplans (Plan 57 F2) war nicht noetig.
* Zweite Sicherung im Kernel: `iinit` (`mutos-plus/kernel/c/main.c`, `-DPLUSCFG`), siehe `mutos-plus/kernel/asm/README.md`; sie greift auch ueber UDOS.

### 14.4 Messwerte

*Gemessen* mit `tests/test_plus_cpa_k8.py`:

| Lauf | Ergebnis |
|---|---|
| 13 Superbloecke in den Lesepuffer gesetzt (Grenzen jeder Regel, `s_fsize` 251, 65 536; zuletzt `2/250/50`) | Gruende wie oben, die letzte besteht |
| leeres Laufwerk, UDOS-Diskette, CP/A-Diskette, 251 Bloecke, WEGA-Wurzel in Format 0, DISK-ROOT 8x512; danach die Originalwurzel | lesbar nein / kein Dateisystem / nein / Swap / nein / Swap; `RESET16` bleibt 1, Abbilder byteweise unveraendert; `login:` |
| Format 1: 1027 Bloecke, Format-0-Wurzel, danach WEGA-Wurzel | Swap / nicht lesbar; `login:` |
| Autostart mit richtiger Wurzel | Hinweis, `login:`, keine Taste |
| Autostart, Einheit 2 auf A: (Bootdiskette) | Aufforderung `drive A:`, Wechsel, `login:` |
| Kernel, `mutoscpa` ohne Pruefung: `s_fsize` 250 / 1026 | `login:` |
| ebenso 251 / 1027 | `panic: root fs reaches into swap`; einziger Plattenauftrag = Lesen von Block 1, Abbild unveraendert |

Angepasste Tests, weil sie bisher ohne gueltige Wurzel den Kernel starteten: `test_plus_cpa_io.py::test_start_maske_kernel` und `test_plus_cpa_k4.py::test_init_outs` (in C: lag eine CP/A-Diskette), `test_plus_cpa_io.py::test_boot_bis_login_c3_3[8x512]` (DISK-ROOT; jetzt der Baum der 26x128-Wurzel in 250 Bloecken auf 8 x 512).

Ganze Suite in einem Durchgang, `K1520_PLUS_KERNEL=<mutos_1216, 68ce2816...> python3 -m pytest tests/test_plus_cpa*.py` (2026-12-09): **143 bestanden, 1 uebersprungen** (Langtest ohne `K1520_PLUS=1`), 91:09 min.  Fixpunkt des Selbstbaus: `mutos-plus/doc/gastbau.md` §12.
`build.py --check` gruen.  *Nicht gemessen:* echte Hardware; ein auf `swplo` 352 gepatchter Kernel (die Pruefung nimmt 250 / 1026 fest an).

## 15. 8-Zoll-Variante: A: MF3200, B:/C: K5601 (Plan 58)

Stand 2026-12-09, Branch `mutos-plus`.  Zielbestueckung des Projektinhabers: **A: 8" (MF3200, nur FM, eingebaut), B: und C: K5601 (extern)**, dazu GIDE (D: bis K:) und RTC wie bei der 4-Floppy-Fassung.
Alles *gemessen* im Emulator (k1520dbg mit `--laufwerke MF3200,K5601,K5601`, Lade-ROM `ul4`); **das Lade-ROM der echten Maschine ist unbekannt** (Annahme `ul4` wie bisher), die Hardware wurde nicht erprobt.
Tests: `tests/test_plus_cpa_acht.py` (10 Tests, 3 schnell, 7 im Gast), Werkzeuge `tools/plus/cpa_system.py` (`systemdiskette_8z`), `tools/plus/cpa_disk.py` (`bootdiskette(variante="acht")`), `tools/plus/cpa_acht.py` (Gastlauf), `tools/plus/cpa_export.py --variante acht`.

### 15.1 Die System- und Bootdiskette (Z1)

* **BIOS:** gleiche Workbench-Variante `gide_a5120` (`0045dc6`), `anzdisk = 3` (`mutos-plus/mutos_io/system/konfig_8z.txt`), Laufwerkstyp A: `diskA equ 877` (= `00877`: SD, einseitig, 8", 77 Spuren, Typcodes `k1520emu: doc/format.md` §10.1).
  Die Typen sind **Literale in `bios.mac`**, keine Workbench-Optionen: `cpa_system._typen` ersetzt in der frischen Kopie `diskA equ 11580` (CRLF bleibt, genau eine Aenderung je Buchstabe, sonst Abbruch).  B:/C: bleiben 11580 (K5601).
  `@OS.COM` **16 896 B**, SHA-1 `30f29b0ecfecd9a79a21d9914b3c01805ddaf0ec` (zwei Bauten gleich; 4 Floppys: 16 768 B).
* **Kopfzeile (gemessen):** `Disketten: A:8"(77,SD,SS)/B:5"(80,DD,DS)/C:5"(80,DD,DS)`, `GIDE-Laufwerke D: bis K:` (nicht E: bis L:), `RTC 72421 auf Adresse 0D5H`, `TPA 100H - 0BD05H`.
* **Speicherlage (offene Frage 1 des Plans, beantwortet):** BIOS-Anfang **CB00H** (Warmstart CB03H, BDOS BD06H; mit vier K5601 CA00H, mit zwei CB00H), `I = F7H`, IM 2 -- die Interrupttabelle bleibt bei F700H.
  `M8KBOOT` rechnet den BIOS-Anfang aus `(0001H)` und kennt keine feste Adresse: die Pruefungen (`OVERBI`, `I = F7H`) bestehen ohne Aenderung, `M8KBOOT` laeuft bis `ready (r)`.  Das Abbild (`9000H`..`C967H`) hat bis zum BIOS 408 B Luft (4 Floppys: 152 B).
* **Systemspuren (der eigentliche Befund):** die Systemspuren der MFM-Diskette (GIDE-Systemdiskette) lassen den Lader auf einer FM-Diskette stehen: `BOOT > X` (kein GIDE-Boot-Laufwerk) bzw. Start von der GIDE-Platte; im RAM liegt danach bei `0400H` der Fuellwert `S` der Spur 1.
  `CPABCGEN B:` (Programm der CP/A-Systemdiskette des Emulatorprojekts, BIOS `OSCOMB8` mit B: = MF3200) schreibt auf eine FM-Diskette (`mk_disk_template fm 77 3 26 128 4 1024`, Format `fm_ss77_3t26x128-4x1024`) Systemspuren, die sich von den MFM-Spuren **nur auf Spur 1 und in Kleinigkeiten auf Spur 2** unterscheiden:
  Spur 0 ist gleich; Spur 1 traegt eine Kopie von Stufe 2 mit den DPB-Werten des FM-Formats (25 Byte Unterschied zu Spur 2: Sektorzahl, Blockgroesse, Spurzahl 77) statt des Fuellwerts.  Mit diesen Spuren bootet das Lade-ROM `ul4` die FM-Diskette (UL4 probiert FM und MFM, `laderom.md` des Emulatorprojekts).
  Darum baut `systemdiskette_8z` die Diskette so: `@OS.COM` der Variante `acht` als `OS8Z.COM` auf eine Kopie der CP/A-Diskette, `OSCOMB8`, `CPABCGEN B: OS8Z.COM` auf der leeren FM-Vorlage in B: (Emulatorlauf, unter 1 min) -> `<arbeit>/sys8.hfe`; `bootdiskette(variante="acht")` legt `M8KBOOT.COM`, `M8KCFG.COM`, `MUTOS.SYS` dazu (`boot8.hfe`, 220 KB frei).
  Die 9984 B der Systemspuren stehen als `SYSTEMSPUREN.BIN` im Archiv (§15.5), damit das Emulatorprojekt die Diskette ohne diesen Lauf bauen kann.
* **Boot:** `M8KBOOT` bis `ready (r)` nach 24,65 Mio. Takten (4 Floppys: 24 Mio.); `DIR A:`/`B:`/`C:` zeigen die Dateien, `D:` ist die erste GIDE-Platte (`tests/test_plus_cpa_acht.py::test_system_acht`, `test_m8kboot_acht`).

### 15.2 BIOS-Angaben der FM-Disketten (Z2, *gemessen* mit `mutos-plus/versuche/cpa/dpbtest.mac` im Laufwerk A:)

| Diskette in A: (MF3200) | SPT | BSH | DSM (`+5`) | OFF (`+13`) | `+15` | Satzlaenge (`+16`) | log. Spuren (`+20`) |
|---|---|---|---|---|---|---|---|
| CP/A-Boot (3 x 26x128 + 4x1024) | 32 | 4 | 0093H | 3 | 03H | 3 (1024) | 77 |
| MUTOS 26x128 (`cmd_fm`, `root_fm`) | 26 | 3 | 00F2H | 2 | 00H | 0 (128) | 77 |

(B:/C: K5601 unveraendert: SPT 40, 80 Spuren.)  Der MUTOS-FM-Eintrag ist dem der MFM-Disketten gleich bis auf Spurzahl und DSM (Tabelle §10.1: SPT 26, `+15` = 00H); `mutoscpa` braucht keine neue Regel:
Spurbasis `q + 1`, Verschraenkung/Spurversatz und die Umrechnung `INVT` (Satz `INV[ID]` ab OFF) tragen auch im 8"-Laufwerk (die Satztabelle des BIOS ist fuer 8" FM dieselbe wie fuer 5,25").
Die Annahmen in `mutoscpa` (`PL_*`, Skew-Regel, DPB-Pruefungen, Superblock-Neuerkennung) wurden **nicht geaendert**.

*Gemessen* (`test_fm_lesen_schreiben`, Abbilder `cmd_fm`/`cmd_mfm` des Emulatorprojekts, Einheit 3 = FM in A:, Einheit 1 = MFM-Zwilling in C:, Wurzel `root_mfm` in B:):
* alle 36 Dateien von `bin/` und `etc/` (`cmp` im Gast): `cmp` FM gegen MFM ohne Abweichung; `icheck /dev/rrk3` und `/dev/rrk1` liefern dasselbe (`files 40 (r=37,d=3,b=0,c=0)`, `used 427`, `free 58`, `missing 0`) -- alle Bloecke und Inodes der FM-Diskette lesen sich richtig;
* geschrieben: drei Dateien (6542, 4514, 3460 B) per `cp`, `sync`, im Gast zurueckgelesen gleich; auf dem Host: `k1520disktool check --full` ohne Befund, die drei Dateien gleich den Quellen, **jede der urspruenglichen Dateien byteweise unveraendert** (keine fremde Aenderung).
* Lauf 143 s Wanduhr (ohne Bau der Diskette).

### 15.3 MUTOS mit Wurzel im 8"-Laufwerk (Z3)

Wurzel `root_fm` (FM, `s_fsize` 250) in A: als Einheit 2, `/tmp` in B:, `/usr` in C:, Einheit 3 ohne Laufwerk (D: gibt es nicht): Boot bis `login:`, dann Arbeitstests b1..b11, `pstat -p/-i/-f` mit `/tmp` als Arbeitsordner (`test_wurzel_8zoll`).
*Gemessen* mit dem Original-Kernel **und** dem `mutos-plus`-Kernel (K8-Stand, `mutos-plus/disks/gebaut/mutos_1216.plus-k8`): `gastbau.auswerten` ohne Fehlschlag; die Wurzeldiskette ist danach `check --full` ohne Befund.  Dauer des Tests 118 s Wanduhr (Plus-Kernel, einschliesslich Bau der Bootdiskette); 5,25"-Wurzel unveraendert (Rest der Suite).
Die Pruefung der Wurzeldiskette (§14) gilt auch hier (Laufwerk A: in der Aufforderung); die Wurzeldiskette darf in A: bleiben oder in B:/C: liegen (A: wird nach dem Laden frei, K8).

**Format 1 nur in B:/C:** `PL_FMT1` (§10.1) verlangt SPT 36, doppelseitig (`+15` AND BFH = 20H) und 160 logische Spuren; das 8"-Laufwerk meldet einseitig/77 Spuren, die Diskette wird abgewiesen -- **ohne Aenderung am Code**.
* *Gemessen* (`test_format1_8zoll_abgelehnt`): Format 1 fuer Einheit 2 im Patch-Block, Wurzel in A: -> `root disk: cannot be read` (K8), kein `login:`, Abbild byteweise unveraendert.  Format 1 laesst sich fuer eine Einheit im 8"-Laufwerk also zwar eintragen, die Einheit ist aber unbenutzbar (`EIO`).
* *Gemessen* (`test_format1_in_b`, `K1520_PLUS_KERNEL`): Wurzel Format 1 (1026 Bloecke) in B: bootet, `/tmp` in C:, Schreiben, `check --full` ohne Befund.
* `M8KCFG` kennt die Laufwerkstypen nicht (BIOS-Abfrage ohne eingelegte Diskette nicht belegt); er zeigt statt dessen beim Format 1 den Hinweis `Format 1 needs a double sided 5.25 inch drive, not the 8 inch drive.` (`m8kcfg.com` 3328 -> 3456 B).  Die Abweisung selbst bleibt in `mutoscpa`.

**Drei Laufwerke, vier Einheiten:** die Maske verlangt weiter vier verschiedene Laufwerke 0..3; die Einheit auf D: hat kein Laufwerk (`SELDSK` liefert HL = 0 -> `EIO`).  Vorschlag fuer die Bestueckung des Projektinhabers (*Vorschlag*, nicht voreingestellt; `M8KCFG` setzt Laufwerke fest, Standard bleibt "Maske fragt"):

| Einheit | Rolle | Laufwerk |
|---|---|---|
| 2 | Wurzel (und Swap) | B: (K5601, Format 0 oder 1 = 720K) |
| 0 | `/tmp` | C: |
| 3 | `/mnt`: FM-Disketten des Originals (`*_fm`) | A: (MF3200) |
| 1 | `/usr` | -- (nur nach Tausch gegen `/tmp` bzw. `/mnt`) |

Die Original-Bestueckung (Wurzel `root_fm` in A: im 8"-Laufwerk, `/tmp` B:, `/usr` C:) geht ebenfalls (siehe oben); dann fehlt `/mnt`.

### 15.4 Hinweistexte, Drucker, Tastatur (Z4)

* Tastatur (K7637), Drucker (`PRN_*`, Port 5EH) und tty1 laufen ueber dieselben BIOS-Quellen und `mutoscpa`: **keine Aenderung**, nicht eigens erneut gemessen.  Texte der Maske (`floppy - drive 0 1 2 3`) und des Laders unveraendert; die vierte Spalte (D:) ist ohne Laufwerk.
* Neu nur der Hinweis in `M8KCFG` (§15.3) und die Meldung der K8-Pruefung mit dem Laufwerksbuchstaben der Einheit 2.

### 15.5 Archiv fuer das Emulatorprojekt

`python3 -I tools/plus/cpa_export.py archiv --variante acht --arbeit DIR --out a5120_mutos8000_boot_cpa_mf3200.zip` schreibt (deterministisch) `bauangaben.yaml` (`art: cpa_bootdiskette_8z`, `vorlage_mk_disk_template: fm 77 3 26 128 4 1024`, `laufwerke: MF3200,K5601,K5601`),
`herkunft.txt` und `dateien/` mit `@OS.COM` (16 896 B), `M8KBOOT.COM`, `M8KCFG.COM`, `MUTOSIO.IMG` (liest niemand mehr) und `SYSTEMSPUREN.BIN` (9984 B).  Das Emulatorprojekt baut daraus die Diskette: leere FM-Vorlage, `boot-put SYSTEMSPUREN.BIN`, `put` der Dateien.
Der Kernel liegt wie beim 4-Floppy-Archiv nicht darin.  Die Anpassung von `tools/mutos8000/bau_cpa.py` ist Sache des Emulatorprojekts (hier nicht geaendert).

### 15.6 Grenzen und offen

* **Lade-ROM der echten Maschine unbekannt.**  Gemessen nur mit `ul4` im Emulator; der Emulator probiert FM/MFM wie das Lade-ROM V0.9.  Ob das ROM der Maschine eine FM-Diskette in einem 8"-Laufwerk startet, ist *ungeprueft*.  Ebenso die Wirkung der Taktbruecke (`/HF`) am echten K5122.
* Die Systemspuren stammen aus `CPABCGEN` des Emulatorprojekts (Programm der CP/A-Auslieferung); auf echter Hardware ebenso zu erzeugen (`OSCOMB8`, `CPABCGEN B: <Quellsystem>` mit der echten 8"-Bestueckung in B:).
* Nur die Einheit-zu-Laufwerk-Zuordnung kennt die Laufwerkstypen nicht: eine Einheit in A: mit einer MFM-Diskette ist im 8"-Laufwerk unlesbar (`EIO`, wie jede nicht erkannte Diskette).
* Selbstbau-Fixpunkt: der Kernel ist unveraendert (nur Lader, Werkzeuge, Tests, Doku); der Fixpunkt wurde deshalb nicht neu gebaut.

## 16. Diskettentypen 1/2/3 (Plan 54c K9.2)

Stand 2026-12-09.  Ab K9.2 heisst die "Format-ID" des Patch-Blocks **Diskettentyp**; es gibt keinen Typ 0.  Wo §8..§14 "Format 0" schreiben, ist **Typ 1 oder 2** gemeint, bei "Format 1" **Typ 3**; die Messwerte dieser Abschnitte gelten fuer das Verhalten vor K9.2 (Tests inzwischen auf Typen umgestellt).  Die Version des Patch-Blocks bleibt 1 (der Stand vor K9.2 wurde nie ausgeliefert).

| Typ | Geometrie | EM-Blockzahl | Wurzel: Dateisystem hoechstens | Swap (`swplo`/`nswap`) | Marke des Kernels |
|---|---|---|---|---|---|
| 1 | 26x128, einseitig (BIOS: SPT 26) | 608 | 250 | 250 / 244 (`conf.c`) | keine; Wurzel: keine |
| 2 | 8x512 einseitig (BIOS: SPT 32 oder 36, `+15` Bit 5 = 0) | 608 | 352 | 352 / 256 | Datenplatte: keine; **Wurzel: `M8KCFG2`** |
| 3 | WEGA 9x512 doppelseitig, 80 Zylinder (SPT 36, `+15` AND BFH = 20H, 160 log. Spuren) | 1440 | 1026 | 1026 / 414 | Datenplatte `M8KCFG1`; Wurzel `M8KCFG2` |

* **Lader (`M8KBOOT`):** `CHKFMT` lehnt Typ 0 und >= 4 ab; `NEEDM` (Markensuche) nur bei Typ 3 irgendwo oder Typ 2/3 an Einheit 2; Marke `M8KCFG2` statt `M8KCFG1`, wenn Einheit 2 nicht Typ 1 ist.  Alter Block (Laenge < 40): Typ 1.  Typ 2 an einer Datendiskette (Einheit 0, 1, 3) braucht **keine** Marke: der Original-Kernel liest 8x512 so wie bisher als "Format 0".
* **`M8KCFG`:** Frage `Unit n type (1 = 26x128, 2 = 8x512, 3 = WEGA 9x512 720K) [1]:`, Meldung `Invalid type (use 1, 2 or 3)`, Zusammenfassung `Unit n drive  : X  type: t`.  Hinweise: Typ 3 irgendwo -> Marke `M8KCFG1` und "nur 5,25-Zoll-Laufwerk"; Einheit 2 Typ 2 -> Marke `M8KCFG2`, Dateisystem hoechstens 352 Bloecke; Einheit 2 Typ 3 -> `M8KCFG2`, 1026.  Alte Bloecke bekommen Typ 1 (`DEFK3`); ein Block der Laenge 47 mit Typ 0 wird beim Behalten abgewiesen und neu gefragt.  `m8kcfg.com` 3456 -> 3584 B.
* **`mutoscpa`** (`PL_FMTID`, Segment 9000H, nach `SELDSK`): Typ 1 nur SPT 26; Typ 2 nur nicht-26 und einseitig (`+15` Bit 5 = 0); Typ 3 wie bisher (`PL_FMT1`).  Verletzung -> `PL_FEHLER` (EIO, Abmeldung), wie bisher: die Einheit bleibt benutzbar, eine falsche Diskette bricht nichts ab.  Einheiten 4..7 haben keinen Typ (keine Pruefung).  Vor K9.2 nahm "Format 0" jede 26x128- **und** 8x512-Diskette an (K6.2b).
* **K8-Pruefung der Wurzel** (`WURZEL_PRUEFEN`): Grenze je Typ aus `CFGTAB+7`: 250 / 352 / 1026 (`SWPLO1`..`SWPLO3`).  Bei falscher Diskette weiter die Wechselschleife (§14.1), kein Abbruch.
* **Kernel** (`mutos-plus/kernel/c/rk.c`, nur `-DPLUSCFG`): `swapcfg` liest den Typ der Wurzeleinheit selbst aus der Tabelle (Kennung `M`, Version 1, Einheit < `mc_n`) und setzt bei `swapdev == rootdev` Typ 3 + 1440 Bloecke -> 1026/414, **Typ 2 + 608 Bloecke -> 352/256**, sonst bleibt `conf.c` (250/244).  `rkblks` prueft die ganze Tabelle (1440 gibt es nur bei gueltiger Tabelle; 608 ist auch der Ersatzwert: bei Typ 2 schuetzt nur Kennung `M` + Version 1 vor einer ungueltigen Tabelle).  `iinit` (K8) vergleicht mit dem so gesetzten `swplo` und folgt damit den Typen (Typ 2: 352; `s_fsize` 353 -> `panic`).  Marken `M8KCFG1`/`M8KCFG2` in K9.2 unveraendert; **ab K9.3 durch die Kennzeichenkette ersetzt (§17)**.  **Grenze der Kerngroesse: siehe `mutos-plus/doc/gastbau.md` §13 (Text + Daten muessen unter 9000H bleiben) -- seit Plan 54d (§17 dort) entfallen.**
* **Typ 2 an der Wurzel mit dem Original-Kernel** (swap bleibt bei 250): in K9.2 vom Lader abgewiesen (er traegt keine Marke `M8KCFG2`); **ab K9.4 patcht der Lader `swplo`/`nswap` (§17.2)**, `DISK-ROOT` (352 Bloecke, 8x512) startet auch mit dem Original-Kernel.  Typ 2 an einer **Datendiskette** geht mit beiden Kerneln.

### 16.1 Messwerte (K9.2, *gemessen* 2026-12-09, Kernel `aade376b...`, 36 864 B)

* `build.py --check` gruen; Segment 9000H 51 B, 9400H 63 B frei (Plan 54c §6); `m8kcfg.com` 3584 B; `m8kboot.com` 16 128 B.
* Suite `tests/test_plus_cpa*.py` und `test_header_layout.py` in vier Gruppen (alle gruen, mit `K1520_PLUS_KERNEL`): k8 + k9 + k61 **28**, k62 + k62b + k62c + k63 + k64 **19**, k65 + k66 + acht **32**, Rest **46**; Original-Kernel-Gruppe (k5, k9, k66, k3, k4, lader, io) **91 bestanden, 4 uebersprungen** (Plus-Kernel-Tests).
* Neu: `tests/test_plus_cpa_k9.py` (Adresse = Dateioffset, Marke je Typ), `test_plus_cpa_k8.py::test_falsche_disketten_typ2` (Wurzel `DISK-ROOT` Typ 2 bootet mit Plus-Kernel bis `login:`; 26x128-Wurzel, WEGA-Wurzel und 353 Bloecke werden abgewiesen), `test_kernel_grenze` mit 352/353 (Typ 2: Start / `panic` in `iinit`), `test_plus_cpa_k5.py::test_unbekannter_typ` (Typ 0, 4, 255), `test_plus_cpa_k62.py::test_typ1_nur_26x128`.
* Umgestellte Aussagen: Typ 1 nimmt 8x512 nicht mehr an (`test_typ1_26x128_gegen_8x512`, `test_sofortiger_wechsel_typ1`: gescheiterter `mount` meldet `EIO`, die Diskette bleibt unveraendert; die SELDSK-Zaehlung steht dort bei 6 statt 3); 8x512-Tests laufen mit Typ 2 (`test_typ2_*`).
* Selbstbau-Fixpunkt: `mutos-plus/doc/gastbau.md` §13 (K1 == K2); Rundlauf ohne `-DPLUSCFG`: `rk` 13 von 13 bytegleich.
* *Nicht gemessen:* echte Hardware; Typ 2 im 8-Zoll-Laufwerk; die Suite wurde in Teilen (parallel) gefahren, nicht in einem Durchgang.


## 17. Kennzeichenkette, Lader ohne Suche, Typ 2 am Original-Kernel, `uname` (Plan 54c K9.3-K9.5)

Stand 2026-12-09.  *Gemessen* = Lauf angegeben (Ergebnisse in §17.4), *abgeleitet* = Rechnung.

### 17.1 Kennzeichenkette (K9.3)

* **Form und Stelle:** 24 Bytes `MUTOS-PLUS <Version> <Faehigkeit>`, NUL-aufgefuellt, an der **festen Dateiadresse `023EH`** (Adresse = Dateioffset = EM-Adresse, K9.1), im Text von `mutos-plus/kernel/asm/low.s` hinter der Vektortabelle (letztes Wort `WV _cf_x88a` bei `023CH`); `L023E` und der Rest von `low` ruecken um 24 B.  Heute `MUTOS-PLUS 1.0 2`.  Sie ersetzt die Marken `M8KCFG1`/`M8KCFG2` (aus `rk.c` entfernt, -16 B).
* **Korrektur zu K9.1 (§6 a im Plan): `low.s` enthielt fuenf Codeadressen als Zahlen** (*gemessen*: der erste Bau mit der Kette bootete bis `mem = ...` und blieb dann bei einem Sprung in Nullspeicher stehen, `PC` = 5530H): `ld r0,#%03F2` (NMI-Vektor in `start`), `WV %03F6` im Datenblock `L875A` (Rueckkehr-PSW, Ziel `iret`) und die Fehlerziele `0462H`, `0548H` (zweimal), `0594H` von `fubyte`/`fuword`/`subyte`/`suword`/`copyin`/`copyout`, die in `nofault` (`D578H`) eingetragen werden.  Sie wandern mit der Kette um 24 B und sind jetzt Marken (`L03F2`, `L03F6`, `L0462`, `L0548`, `L0594`; die Bytes des Kernels bleiben sonst unveraendert).  Wachposten: `tests/test_plus_selbstbau.py::test_low_s_keine_codeadressen_als_zahlen` (keine Zahl 0240H..8FFFH hinter der Kette ausser den FCW-Werten 4000H/8800H).
* **Faehigkeit** (eine Ziffer, *entschieden*: minimal, wie das Verhalten der beiden alten Marken): **1** = Typ 3 an einer Datendiskette (frueher `M8KCFG1`); **2** = dazu Wurzel (Einheit 2) auf Typ 2 oder 3, d. h. `swapcfg` stellt `swplo`/`nswap` nach dem Typ ein (frueher `M8KCFG2`).  Faehigkeit *n* schliesst *n*-1 ein; der heutige Kernel hat beide Verhalten, also **2**.  Weitere Ziffern sind fuer spaetere Plus-Kernel frei (der Lader nimmt jede Ziffer >= der geforderten).
* **Lader (`M8KBOOT`):** `GETID` liest die Kette aus dem **ersten** 4-KB-Stueck im Puffer (Praefix `MUTOS-PLUS ` + ein NUL in den folgenden 13 Bytes, Ziffer vor dem NUL = Faehigkeit; sonst 0 = keine Kette); die Suche `SCAN` ueber die ganze Datei und die Marke `MARK` entfallen.  Geforderte Faehigkeit `NEEDM`: 1, wenn eine Einheit Typ 3 hat; 2, wenn die Wurzel Typ 3 hat; Kette fehlt oder Ziffer kleiner: `M8KBOOT: KERNEL CANNOT USE THIS FORMAT`.  Typ 2 an der Wurzel braucht keine Faehigkeit (Original-Kernel: Patch, §17.2), aber ein Kernel mit **Faehigkeit 1** wird dafuer abgewiesen (er stellt den Swap nicht um).
* **Flags fuer `mutoscpa`:** `CFGTAB+16` = Faehigkeit (0 = Original-Kernel), `CFGTAB+17` = 1, wenn der Swap-Bereich dem Typ der Wurzel folgt (Plus-Kernel oder gepatchter Original-Kernel), sonst 0.  Der Lader setzt beide nach dem Kopieren der Konfiguration unmittelbar vor dem Sprung nach 9000H.  `WURZEL_PRUEFEN` (K8) rechnet bei `CFGTAB+17` = 0 mit **250**, sonst nach dem Typ (250/352/1026).  `+16` wertet heute niemand aus (Auskunft, Plan 57).
* **Nicht in der Datei der Plus-Kernel vor K9.3:** Kernel mit nur den alten Marken zaehlen als Original-Kernel (neu bauen, der Anwender hat sie nie ausgeliefert).
* **Pruefung:** `python3 -I mutos-plus/mutos_io/build.py --check` vergleicht `KENNAD` (m8kboot.mac), `M8KID` (`mutos-plus/kernel/h/m8kc.h`) und die Lage in `low.s` (zwei Bytes je `WV` bis zur Kette), das Format der 24 Bytes und -- mit `K1520_PLUS_KERNEL=<Datei>` -- die Bytes der Kerneldatei; `tools/plus/gastbau.py` prueft jeden Bau (Kette bei `023EH`, Text + Daten unter `9000H`).  Neu: `--check` prueft auch, dass der Code vor dem Patch-Block nicht ueber `0180H` reicht (M80 nimmt `DEFS` mit negativer Anzahl als Schritt zurueck, der Block ueberschriebe den Code ohne Fehlermeldung; beim ersten Entwurf passiert).
* **Kerngroesse und Lage der BSS (Befund aus K9.2, hier erweitert; *gemessen*; Ursache gefunden und behoben in Plan 54d, `mutos-plus/doc/gastbau.md` §17: Fehler in `wakeup`, Hash-Kollision von `runout` mit dem Pipe-Kanal):** Text + Daten des Kernels enden bei **8FD8H** (`lk` text 35 156 / data 1668; K9.2: 8FC8H), 40 B unter 9000H.  Der Swap-Lasttest (`test_plus_cpa_k65.py::test_wurzel_format0[*]`, `test_wurzel_format1`: acht Kinder mit Swap) haengt aber **nicht erst ueber 9000H**, sondern haengt von der Lage der BSS-Objekte ab:

  | Kernel | BSS-Beginn | Swap-Lasttest |
  |---|---|---|
  | K8 | 8F6EH | besteht |
  | K9.2 endgueltig (`.plus-k9-2b`) | 8FC8H | besteht (auch mit dem neuen Lader erneut gemessen) |
  | K9.2 erster Bau | 9002H | haengt |
  | K9.3 erster Bau (Kette, BSS +16 B) | 8FD8H | **haengt** |
  | Kontrolle: Quellen von K9.2 + `char pad[16] = {1}` in `daten.c` (kein Codeunterschied, nur BSS +16 B) | 8FD8H | **haengt** |
  | K9.3 mit den sieben Variablen `L8DC2`, `_runrun`, `_rootdir`, `_runq`, `_lbolt`, `_time`, `_nblkdev` (16 B) hinter `_nested` am BSS-Ende (`mutos-plus/kernel/asm/bss.s`) | 8FD8H | **besteht** (alle drei Tests) |

  Schluss (*abgeleitet*): entscheidend ist die Adresse von BSS-Objekten (nicht Zeitverhalten des Codes, nicht Text > 9000H, nicht der Lader: der K9.2-Kernel besteht mit dem neuen Lader).  Mit den 16 B am Ende liegen alle BSS-Objekte ab `_nchrdev` an denselben Adressen wie im K9.2-Kernel.  Welches Objekt (Verdacht: etwas im Zusammenhang mit der 4-KB-Seite 9000H oder dem Puffercache `A840H` gegenueber `A830H`: ein Block des Puffercache liegt immer ueber der 16-KB-Grenze C000H) ist **nicht ermittelt**; der Lasttest ist bis dahin ein Wachposten fuer jede Aenderung, die die BSS verschiebt.  `tools/plus/gastbau.py` meldet beim Bau eine Warnung, wenn der BSS-Beginn nicht 8FD8H ist, und bricht bei Text + Daten >= 9000H ab.

### 17.2 Original-Kernel, Wurzel auf Typ 2 (K9.4)

* `M8KBOOT` setzt bei Wurzel-Typ 2 und **fehlender Kette** (`CHKPAT`, nur im Stueck bei EM 8000H, das mindestens bis `888AH` reicht) `swplo`/`nswap` im **Puffer vor dem Schreiben in den EM** um: erwartet werden an `8884H`..`8889H` die Bytes `00 00 00 FA 00 F4` (250, 244; Adressen gemessen K9.1, Datei = EM), geschrieben werden `00 00 01 60 01 00` (352, 256).  Stimmen die Altwerte nicht, bleibt die Datei unberuehrt, `CFGTAB+17` bleibt 0 (K8 prueft gegen 250).  Typ 1: kein Patch; Typ 3 am Original-Kernel: abgelehnt (§17.1).  Die Datei `MUTOS.SYS` auf der Diskette wird nie veraendert.
* **Platz (K9.1 §6 (c) -> ausgefuehrt):** Segment 9000H nach K9.4 **45 B** frei (vorher 51; K8-Pruefung +6 B fuer `CFGTAB+17`), 9400H unveraendert 63 B, `M8KBOOT`-Code **14 B** frei (vorher 39 B + 25 B vor dem Patch-Block): Der Patch liegt wie geplant im Lader (*gemessen* im M80-Listing: `GETID` 39 B + Vergleichstext 11 B, `CHKPAT` 59 B, Tabellen 12 B, dazu Flags und Faehigkeitspruefung in der Hauptlinie; entfallen sind `SCAN` und `MARK`); damit der Code vor dem Patch-Block (jetzt `GETID`, `CHKPAT`, Tabellen) nicht ueberlaeuft, wurde das gemeinsame Praefix `M8KBOOT: ` aus den neun Fehlertexten in einen Text `T_PFX` gezogen (`FAIL` gibt es zuerst aus, -62 B); die Bildschirmausgabe ist unveraendert.  Das Abbild `mutoscpa.bin` (5888 B) und `m8kboot.com` (16 128 B) behalten ihre Laenge.

### 17.3 Bootmeldung und `uname` (K9.5)

* `startup` (`mutos-plus/kernel/c/machdep.c`, nur `-DPLUSCFG`) gibt die Kette **in der Zeile von `mem = ...`** aus: `mem = 196608 MUTOS-PLUS 1.0 2`.  *Gemessen:* als zweite Zeile (eigenes `printf`) bricht `mutoscpa` den Boot unter CP/A mit `fatal error B` (zweite Anforderung trifft ein belegtes DCB) ab: `putchar` (`mutos-plus/kernel/c/tty.c`) wartet je Zeichen hoechstens 10 000 Runden auf das vorige (*Annahme*: das BIOS scrollt den vollen Bildschirm laenger); eine Zeile mit einem einzigen `\n` verhaelt sich wie das Original.
* `uname` (`mutos-plus/userspace/ergaenzung/uname/uname.c`, Eigenentwurf, K&R-C, **keine** Kernel-Schnittstelle, nur `mutos-plus`; aus System III nichts uebernommen, nur der Name angelehnt): liest 24 Bytes ab `023EH` aus `/dev/kmem` (`cdevsw` 2, Minor 1; nur root hat Leserecht); `uname` -> `MUTOS-PLUS 1.0` (ohne Faehigkeit), `uname -a` -> `MUTOS-PLUS 1.0 2`, falscher Schalter: Hinweis, Exit 2; Kernel ohne Praefix `MUTOS-PLUS ` (Original-Kernel): `uname: not a mutos-plus kernel`, Exit 1.  Auf der Diskette `v7erg3` (`tools/disks/bauangaben_v7erg3.yaml`); eingecheckter Bau `mutos-plus/userspace/ergaenzung/uname/fertig/` (842 B).  Rahmentest `tests/test_erg.py` (Original-Kernel: Exit 1 / 1 / 2), Plus-Test `tests/test_plus_cpa_k9.py::test_uname`.

### 17.4 Messwerte und Tests (K9.3-K9.5, *gemessen* 2026-12-09)

* Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-k9-5b` (36 864 B, BSS ab 8FD8H, Kette `MUTOS-PLUS 1.0 2` bei `023EH`); `build.py --check` gruen (mit `K1520_PLUS_KERNEL` auch gegen die Datei); `m8kboot.com` 16 128 B, `m8kcfg.com` 3584 B, `mutoscpa.bin` 5888 B (Laenge unveraendert).
* Platz: Segment 9000H 45 B, 9400H 63 B, `M8KBOOT`-Code 14 B frei.
* Neu: `tests/test_plus_cpa_k9.py` (31 Tests: Adresse = Dateioffset, Faehigkeit je Typ (15 Faelle), `CFGTAB+16/+17` und Patch (8 Faelle: EM == Kerneldatei bis auf die sechs Bytes), Patch-Tabellen im Lader, `DISK-ROOT` mit dem Original-Kernel: Swap ab 352 / `swplo` 351 / `nswap` 256 und alle Swap-Zugriffe in 352..607, `uname`), `tests/test_plus_selbstbau.py::test_low_s_keine_codeadressen_als_zahlen`, `tests/test_erg.py` (Programm `uname`, Original-Kernel); umgestellt: `test_plus_cpa_k5`, `_k61`, `_k65`, `_k66` (Teil (d): Kette statt Marken, 14 Faelle), `_k8` (`test_falsche_disketten_typ2[plus|original]`), `_io` (`DISK-ROOT` mit dem unveraenderten Original-Kernel), `_acht`.
* **`uname` / Bootmeldung:** Plus-Kernel: Bootbild `mem = 196608 MUTOS-PLUS 1.0 2`; `uname` -> `MUTOS-PLUS 1.0`, `uname -a` -> `MUTOS-PLUS 1.0 2`, gleich der Kette in der Kerneldatei; falscher Schalter: `usage: uname [-a]`.  Original-Kernel (Rahmentest `erg.py alles uname`, 25 s): Exit 1 / 1 / 2.
* **Lauf der Suiten** (mit dem Kernel `-k9-5b`, Gruppen parallel): k9 + k8 + k61 **48 bestanden** (1216 s), k65 + k66 + acht + header_layout **54 bestanden** (1498 s), k62 + k62b + k62c + k63 + k64 **19 bestanden** (2961 s), Original-Kernel-Gruppe (k3, k4, k5, k66, lader, io, acht, cpa, quelle, lampe, lang) **98 bestanden, 5 uebersprungen** (2784 s).  Schnelle Tests (`-m "not gast"`): alle gruen bis auf `test_mutos8000_werkzeuge.py::test_bau_alle_kennt_genau_die_fertigen_disketten` (eine zusaetzliche Datei `a5120_mutos8000_boot_cpa_k5601.hfe` im Fertigordner; nicht von K9, *nicht untersucht*).
* Selbstbau-Fixpunkt (`gastbau.py fixpunkt`): `FIXPUNKT: ja`; Rundlauf ohne `-DPLUSCFG`: `rk` 13/13, `machdep` 4/4, `main` 3/3, `bio` 19/19, `sys3` 8/8 bytegleich.
* *Nicht gemessen:* echte Hardware; Typ 2 im 8-Zoll-Laufwerk; die Ursache der BSS-Lage-Abhaengigkeit (§17.1).

## 18. Formatieren unter MUTOS (Plan 57)

Neues Ladesegment `B936H` (Spurschreiber, Auftrag "formatieren", Etikett) im oberen Teil des bisherigen Stackbereichs; `STKBOT` = `BF00H`; Mailbox-Richtungsbyte 2; Kernel `rkioctl` (`ioctl(fd, 0x6D10, buf)` am Rohgeraet) mit Sperre fuer eingehaengte Einheiten und die Wurzel; Programm `format`.
Technik, Messwerte, Tests und die beiden Abweichungen von `FORMAT.COM` (keine `delsps`, `tim1of`): `mutos-plus/doc/formatieren.md`; Bedienung: `mutos-plus/doc/m8kcfg_bedienung.md` §6; Abweichungen F1-F5 in `mutos-plus/doc/abweichungen.md`.
Der Plus-Kernel hat dafuer `fdioctl` (Rohfloppy, ohne Gegenstelle in `mutoscpa`) verloren und eine Fuelldatei `fdpad` (180 B) bekommen, damit Text + Daten `8FD8H` bleiben (§17.1).  Seit Plan 54d (`gastbau.md` §17) haengt nichts mehr an dieser Lage; `fdpad` hat 184 B und haelt die BSS bei `8FD8H`.
