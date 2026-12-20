# Formatieren unter MUTOS (Plan 57, Pakete F0-F6)

Stand 2026-12-10, Branch `mutos-plus`.  *Gemessen* = im Emulator gemessen (Test/Befehl angegeben), *gelesen* = aus Quellen/Dokumenten, *abgeleitet* = gefolgert.
**Nichts davon ist an echter Hardware erprobt** (Schreibzeiten, Luecken und Vorkompensation sind Modell, Plan 57 §4).

## F0. Analyse der Spurschreib-Routine von `FORMAT.COM` (V19.05.89)

Quellen: Disassemblat (`k1520emu: tools/z80_disasm2.py --org 0x100 --linear tools/cpa_a5120/inhalt/FORMAT.COM`, Adressen unten = Laufadresse),
`k1520emu: doc/design/07_k5122_afs.md` §7.3a, `doc/format.md`, `doc/analyse_format_leerspur.md`, BIOS-Listing `tests/fixtures/disks/cpa_cpa780_k5601_clock.prn` (`diorun`, `diskio`).

**Aufbau.**  `FORMAT.COM` schreibt jede Spur mit **zwei Prozessoren**: ZVE1 (CP/A, Bus gehalten) startet ZVE2 und parkt in `JR $` (`1D21`); ZVE2 liefert den
**ganzen Spurstrom** byteweise an Port 14H (Daten-PIO A, Takt durch die Hardware), die Steuerworte an Port 10H (Steuer-PIO A).  Der Index-Interrupt (Vektor `E8`)
steuert den Ablauf von ZVE1 aus.

| Adresse | Inhalt |
|---|---|
| `1CE2-1D20` | ZVE1: Start: `(0001H)` := Startadresse von ZVE2 (der Warmstart-Sprung bei `0000H` wird von ZVE2 ausgefuehrt, `BC` rettet den alten Wert), `OUT (14H)`=0, `OUT (04H)` (ZVE2 Reset), Port 17H zweimal FFH (Daten-PIO B Mode 3, alles Eingang), `OUT (10H)`=B9H (Strobe aus, Fault Reset), =A5H/A1H (Seite, Marke zurueck), 17H=7FH (Mode 1), `IN A,(16H)` **startet ZVE2** ueber BUSRQ, `(0001H)` zurueck, `OUT (10H)`=B4H/B0H (Schreiben), `OUT (11H)`=83H (Index-Interrupt scharf), `JR $` |
| `1D21-1D38` | Warteschleife; ZVE2 setzt die Verschiebung (`1D22`) auf 0 und traegt die Zaehlung in `LD HL,nn` (`1D26`) ein; danach Rueckkehr (`OUT (11H)`=03H: Index-Interrupt aus) |
| `1D39-1DF6` | ZVE2, **MFM**; `1DF7-1E87` ZVE2, **FM** (Vorlage fuer 8"-MF3200) |
| `1E88` | Index-ISR: `LD (HL),3EH` / `EX DE,HL` / `EI` / `RETI` (HL, DE = Adressen der beiden Warteschleifen in ZVE2) |
| `1E93-1EB5` | Vektortabelle `I:E8..EB` retten und neu belegen, davor/danach die BIOS-Erweiterungen `18H` (Sondertasten verzoegern) und `1B` (wieder erlauben) ueber den Vektor `(004EH)` |
| `1EDF-1F29` | Patchtabellen: Startadresse/Steuerworte (drei Varianten MFM 5", FM, MFM 8"), 4 Bytes je Sektorlaenge fuer die `OUTI`/`OTIR`-Kette des Datenfelds (`80 A3 A3 A3` = 128 B, `00 A3 A3 A3` = 256 B, `00 A3 A3 B3` = 512 B, `00 B3 B3 B3` = 1024 B) |
| `6CB0H` | Spurpuffer von `FORMAT.COM` (je Sektor: ID 4 Byte + CRC 2 Byte, Datenfeld n Byte + CRC 2 Byte, **CRC in Software** berechnet) |

**Strom (MFM, gemessen am Mitschnitt `K5122_FMT_CAPTURE`, Format E = 9 x 512 und Format 6 = 26 x 128 des Emulators):**
`4E` bis zum 1. Index, dann 80 x `4E`, 12 x `00`, `C2 C2 C2 FC`, 50 x `4E`; je Sektor 12 x `00`, `A1 A1 A1 FE C H R N CRC CRC`, 22 x `4E`, 12 x `00`, `A1 A1 A1 FB <n Byte> CRC CRC`, Luecke 3
(9 x 512: 70 x `4E`; 26 x 128: 40 x `4E`), danach `4E` bis zum 2. Index.  Daten `E5` (26 x 128: CRC `62 A7`, gleicher Wert wie in `FORM.M`, `doc/plan/39_mutos8000.md` §9.2).
**FM (gelesen aus `1DF7-1E87`):** Fuellbyte `FFH`, 40 x `FF`, 6 x `00`, `FC`, 26 x `FF`; je Sektor 6 x `00`, `FE C H R N CRC`, 11 x `FF`, 6 x `00`, `FB` Daten `CRC`, Luecke 3.
**Steuerworte an Port 10H** (Bits: 0 /WE, 1 MK, 2 /FR = Seitenwahl, 3 /STR, 4 MK1, `07_k5122_afs.md` §4): vor dem Strom `BDH` (Schreiben aus), die erste Marke schaltet mit `B6H` (MK + /WE = 0) ein, nach den Syncbytes
(MFM: nach `A1 A1 A1`; FM: nach der Marke selbst) wieder `B4H` (MFM) bzw. `A4H` (FM); Seite 1: Bit 2 geloescht; am Ende `B1H` (Schreiben aus).
**Ende:** der 1. Index laesst die ISR die erste Schleife (`1D4E`) verlassen (Strom beginnt phasenrichtig am Index), der 2. die Schlussschleife (`1DE2`), deren Zaehlung (`HL`) ZVE2 nach `1D26` schreibt
(Spurlaenge: "Laenge in Bytes").  Der 2.-Index-Zaehler ist der einzige Rueckkanal.

**Zusammenspiel mit dem BIOS:** Lage des Kopfes, Laufwerkswahl, Datenrate (`/HF`) und Motor besorgt vor dem Spurstrom `diskio` (CP/A-Erweiterung `21H` = Vektor `(004EH)`+21H, `cpmx21`): `HL` = Parameterfeld
(`+0` Flags: `diofps` Bit 6 = physische Spur/Seite/Sektor, `dioftr` Bit 4 = keine Fehlermeldung, `diofs1` Bit 7 = Rueckseite; `+1` logisches Laufwerk, `+2` Spur, `+3` Seite, `+4` Sektor, `+5` Sektorlaengencode, `+6` Zahl der
Sektoren, **0 = nur positionieren**, `+7/+8` DMA); Rueckgabe `A` = 0.  Das BIOS selbst formatiert nicht (`IF format`-Zweig enthaelt nur Tabellen).
**Zeitbudget:** Bytetakt 78 Takte (2,4576 MHz; MFM 5 1/4" 250 kbit/s, FM 8" 31 250 B/s); die Hardware bremst ZVE2 (`OUT (14H)` hintereinander), zusaetzliche Befehle zwischen zwei Schreibzugriffen duerfen rund 55 Takte kosten.
**Besonderheiten.**  Die ZVE2-Register `HL'` (Datenzeiger), `D'/E'` (Steuerworte), `C'` (10H/14H) liegen im zweiten Registersatz; beim ZVE2-Reset werden im Emulator **alle Register auf 0** gesetzt (`z80.cpp reset`), auf echter Hardware
bleiben sie erhalten -- das Programm darf sich auf keinen Anfangswert verlassen (unser Code setzt beide Bank-Registersaetze selbst).  Die ISR-Tabelle `F7E8H` ist unter CP/A frei; `F7EAH` ist in `mutoscpa` die Anforderungs-ISR und bleibt unberuehrt.
`INIT.COM` (SCPX) ist keine Vorlage (`doc/analyse_scpx_init_format.md` §7a).

## F1. Spurschreiber und CP/A-Testprogramm

`mutos-plus/versuche/cpa/fmtrk.inc` (Block `FMT_TRACK`, ZVE1 + zwei ZVE2-Programme, rund 1,1 KB) ist ein **eigener Entwurf nach dem Muster von `FORMAT.COM`**: gleiche Strombauweise und Steuerwortfolge, aber die Sektor-IDs kommen aus einer 3-Byte-Tabelle (R, CRC) und ein **einziger Fuellblock**
dient allen Datenfeldern (statt eines 4,7-KB-Puffers; `OTIR` ab dem gleichen Zeiger je Sektor); die CRC rechnet ZVE1 (`FZ_CRC`, bitweise, einmal je Spur).  Aufruf: Parameter `FZ_DRV`, `FZ_MODE` (0 MFM/1 FM), `FZ_NSEC`, `FZ_N` (Sektorlaengencode),
`FZ_G3`, `FZ_C`, `FZ_H`, `FZ_FILL`, `FZ_ILP` (Sektorfolge oder 0), Puffer `FZ_FILLB` (n+2 Byte); Rueckgabe `A` = 0 oder Fehlerbuchstabe.
`mutos-plus/versuche/cpa/fmttest_main.mac` ist das Testprogramm (`FMTTEST.COM`), Host-Seite `tools/plus/cpa_format.py`, Test `tests/test_plus_cpa_f1.py`.

*Gemessen* (Emulator, einfaches CP/A, B: = `create --fs mutos8k_ss77_8x512`): Zylinder 0-1 als 9 x 512 (Luecke 3 = 70): `disk verify` 77 Spuren, 618 Sektoren, 0 CRC-Fehler, `measure` c0..c1 9 x 512 IDs 1-9 MFM, c2..c76 weiter 8 x 512;
alle 77 Zylinder als 26 x 128 (Luecke 3 = 40): 2002 Sektoren, 0 CRC-Fehler, `measure` passt zu `ss77_26x128`; `check --full` ohne Befund.  FM wird in F6 an der 8"-Variante geprueft.

## F2. Speicherplan

Der Formatcode (`FMT_TRACK` rund 1,1 KB, `FMT_CMD` und Etikett rund 0,3 KB) liegt in einem **neuen Ladesegment `B936H`** (Marken `SEGB936`/`SEGB936E` in `mutoscpa.mac`, Ende `BED1H`) im **oberen Teil des bisherigen Stackbereichs**
(`B936H..C8B5H`, 3968 B; der Stack zeigte nach allen Arbeitstests nur rund 60 B Tiefe, `cpa.md` §3).  `STKBOT` (untere Grenze des mit `E5H` gefuellten Stacks) rueckte von `B936H` auf `BF00H`; der Stack ist damit 2486 B tief.
Das Segment steht im Abbild dort, wo bisher Nullen standen: **das Abbild bleibt 14 696 B lang** (`M8KBOOT` unveraendert, 24 B Spielraum bis `4000H` unveraendert, kein Lader-Eingriff, die Grenze `4000H` der `.COM` wird nicht beruehrt).
Die Segmenterkennung (`ladediskette.baue`: Marken `SEGnnnn`/`SEGnnnnE`) nimmt das neue Segment ohne Aenderung auf.  Eingriffe in die alten Segmente: acht Byte im Plattenpfad `PLATTE` (Segment 9400H, nach der Laufwerkszuordnung:
`LD A,(V_CMD) / CP 02H / JP Z,FMT_CMD`), ausgeglichen durch acht Byte weniger Fuellbytes (`FILLFF 208` -> `200`) vor `CFGTAB`: **`CFGTAB` bleibt bei `A286H`, Segment 9000H 45 B und 9400H 63 B frei** (unveraendert).
Der **Fuellblock** des Spurschreibers (n + 2 Byte, hoechstens 1026) liegt im 4-KB-Plattenpuffer `BUF_DISK` (`A8B6H`): die Formatanforderung wird im Plattenbehandler synchron erledigt, keine Uebertragung ist offen.
Waehrend des Spurschreibens laufen die Interrupts weiter (50-Hz-Takt, Tastatur, Anforderungs-ISR): *gemessen* im Emulator kein Fehler; auf echter Hardware zu pruefen (Plan 57 §4).
`tests/test_plus_cpa_io.py` rechnet den Stackbereich jetzt ab `STKBOT`.

## F3. `mutoscpa`: Auftrag "formatieren"

* **Mailbox:** Richtungsbyte (`mb_dir`, DCB+8) **2** statt 0 (Lesen) / 1 (Schreiben); `mb_unit` = MUTOS-Einheit, `mb_blk` = Spurnummer `t`; `mb_cnt` = 2 (nur damit die Anforderung eine Laenge hat), keine Daten (`ISR_ANFRAGE` und `MELDEN` kopieren nur bei 1 bzw. 0).  Ein altes `mutos_io` wuerde 2 als Lesen deuten (Plan 57 F3).
* **Ablauf `FMT_CMD`:** Einheit < 4, Typ aus `CFGTAB+5+Einheit`, CP/A-Laufwerk aus der Einheitenzuordnung; Aufzeichnung aus dem BIOS (`SELDSK` mit E = 1 liefert den DPH, DPB+24 Bit 3 = 0: Einzeldichte = **FM**, sonst MFM); Spur `t` zu
  Geometrie: Typ 1 `t` = 0..76 je 26x128; Typ 2 `t` = 0 26x128 (Etikett), 1..76 8x512; Typ 3 `t` = 0..159 mit Zylinder = `t` div 2, Kopf = `t` mod 2, 9x512.  Luecke 3 (*Annahme*; kurz gewaehlt, weil der Strom vor dem zweiten Index enden soll und die Interrupts Zeit kosten): 26x128 MFM 27, FM 22; 8x512 MFM 50, FM 30; 9x512 MFM 40
  (`FORMAT.COM`/IBM: 40, 27, 80, 70; Strom 5788 B gegen 6282 B je Umdrehung bei 26x128 MFM).  Sektorfolge 1, 2, 3, ... (wie `FORM.M` mit "sectorsequence 1"), Datenbyte `E5H`.
  Danach auf Spur 0 der Typen 1/2 die beiden Etikettsektoren per `diskio` (physisches Schreiben): Sektor 5 `ERMAP`, Sektor 7 `VOL1MUTOS`, Byte 75 = `40H` (128 B) bzw. `F2H` (512 B), Bytes 76..79 `F0 F1 40 E6`, Rest `40H`/`00H`
  wie auf einer von `FORM.M` formatierten Diskette (Vorlage: `a5120_mutos8000_bin_mfm.hfe`).  Zum Schluss `PL_ABMELDEN` (das BIOS erkennt das neue Format beim naechsten Zugriff), `PL_GUT`; jeder Fehler -> `PL_FEHLER` (Status `C0H`, die Kernel-Schicht meldet `EIO`).
* Schreibschutz: `/WP` (Port 12H Bit 5) wird vor dem Start geprueft (`'W'`).  Kein Index (Laufwerk leer): die Spur haengt wie bei `FORMAT.COM`; **kein Zeitgrenzen-Schutz** (offen).
* **Zwei Abweichungen von `FORMAT.COM`, beide am BIOS *gemessen*:** (1) `FORMAT.COM` ruft vor und nach dem Strom die BIOS-Erweiterungen 18H/1BH (`delsps`/`delspr`: Sondertasten verzoegern).  Mit `mutoscpa` **verklemmt** das: `ISR_TAKT` fragt die Tastatur
  alle 20 ms ueber BIOS `CONST`/`CONIN` ab; bei verzoegerten Sondertasten wartet `CONIN` im Interrupt (DI) fuer immer, ZVE2 wartet dann auf den zweiten Index-Interrupt (*gemessen*: ZVE1 im BIOS, `DI`, ZVE2 in der Schlussschleife).  Der Aufruf entfaellt, dazu
  ueberspringt `ISR_TAKT` die Tastaturabfrage, solange `FC_BUSY` = 1 (Spurschreiben; +6 B in Segment 9000H, ausgeglichen im Fuellbereich).  (2) Das BIOS zaehlt je Sekunde `fl.zto` herunter und schaltet dann Motor und Index-Interrupt ab (`headup`, `doc/format.md` §8.2 des Emulatorprojekts):
  vor dem Spurstrom wird das 1-s-Zeitsignal ueber den BIOS-Eintritt 0CH (`tim1of`) abgeschaltet und danach ueber 09H wieder eingeschaltet; die Positionierung (`diskio`) liegt deshalb **nach** dem Aufbau der Sektortabelle unmittelbar vor dem Start.
* **Zeit (*gemessen*, Emulator, Spur 26x128 MFM):** ein Spurauftrag dauert rund 1,7 Mio. Takte; der Strom braucht dabei rund 1,8 Umdrehungen (Index zu Index 0,42 Mio. Takte), weil ZVE2 nur Takte bekommt, wenn ZVE1 keine Interrupts bedient.
  Das Emulatormodell bildet die Spur aus dem ganzen Strom, unabhaengig davon; **ob der Strom auf echter Hardware vor dem zweiten Index endet, ist offen** (daher `FZ_COUNT` nur zur Diagnose und der Pruefleselauf von `format`).

## F4. Kernel (`-DPLUSCFG`, `mutos-plus/kernel/c/rk.c`)

* `ioctl(fd, RKFMTIOC = 0x6D10, &trk)` auf `/dev/rrkN` (`cdevsw[13].d_ioctl = rkioctl`, `conf.c` unter `PLUSCFG`): `trk` = ein `int` (0..255).  `rkioctl` setzt `u_offset` auf Block `RKFMT + trk` (`0x4000 + trk`), zwei Byte, und ruft `rkwrite`:
  ein roher Schreibauftrag **hinter dem Medienende**.  `rkstrategy` laesst ihn nur durch (`rkfmt`), wenn der Block in `RKFMT..RKFMT+255` liegt, es ein Schreibauftrag ist und die Einheit **nicht eingehaengt** ist; `rkstart` gibt ihn mit
  Richtung 2 und Blocknummer `trk` an die U880-Seite.  (Bewusst ohne neuen Auftragsweg: neuer Kernelcode ist durch die BSS-Lage-Abhaengigkeit des Plus-Kernels teuer, `mutos-plus/doc/cpa.md` §17.1.)
* **Sperre:** `rkopen`/`rkclose` zaehlen die Oeffnungen des **Blockgeraets** (Major 4) je Einheit in `rkmnt[4]` (BSS-Ende): `mount` (`smount` -> `d_open`), `umount` (`d_close`) und die Wurzel (`iinit`).  Eingehaengte Einheit,
  Wurzel (= Swap, Pipe) -> `ENXIO`.  Ein 2-Byte-Schreiben bei `0x4000..0x40FF` ohne `ioctl` (`lseek` + `write`) wirkt genauso; ein Schreiben anderswo hinter dem Medienende bleibt `ENXIO`.

## F5. Programm `format`

`mutos-plus/userspace/ergaenzung/format/format.c` (Eigenentwurf, K&R-C, Diskette `v7erg3`, Bau `tools/userspace/erg.py alles format`, eingecheckt `fertig/format.bin` 6432 B): `format [-y] [-t 3] [-b Bloecke] /dev/rrkN` -- Rueckfrage (ohne `-y`), je Spur `ioctl(fd, 0x6D10, trk)`
(`trk` = 512 Byte im Datensegment, `trk[0]` = Spurnummer; *gemessen*: `physio` verlangt ganze Bloecke und Adressen im Datensegment, eine automatische Variable oder 2 Byte ergaben `EFAULT`), Fortschritt, dann Pruefleselauf (Typ 1/2: Block 0..493, `-b 608` fuer Typ 2, `-t 3`: 160 Spuren und 1440 Bloecke).
Der Typ der Einheit kommt nicht vom Programm, sondern aus `M8KCFG` (`mutoscpa` weist Spuren ausserhalb des Typs mit `EIO` ab).  Eine Probe durch Lesen hinter dem Medienende wurde verworfen (bei Typ 3 geraet sie ins BIOS, das auf einer unformatierten Diskette minutenlang wiederholt).
Kernel-Meldung bei Wurzel/eingehaengt: `ENXIO` ("unit mounted, root, or no such track").  Rahmentest `mutos-plus/userspace/ergaenzung/format/test` (Aufruf-/Geraetefehler, Original-Kernel).

## F6. Typen, Tests, Messwerte

`tests/test_plus_cpa_f5.py` (Emulator, 3-Laufwerk-Variante, Plus-Kernel mit `rkioctl`): Ziel in einer **anderen** Ausgangsgeometrie, danach `format -y`, `mkfs`, `mount`, `cp`, `cmp`, Ablehnung der eingehaengten Einheit und der Wurzel, `umount`; Host: `measure`, `check --full` (DiskTool), Etikett der Spur 0:

| Fall | Laufwerk | Ausgang | gemessen nach `format` |
|---|---|---|---|
| Typ 1 | B: K5601 (MFM) | 77 x (1 Spur 26x128, Rest 8x512) | `c0..c76: 26 Sektoren a 128 B, mfm`, passt zu `ss77_26x128`, `check` ohne Befund, Etikett == `FORM.M`-Disketten (Sektor 5 `ERMAP`, 7 `VOL1MUTOS`, Byte 75 = `40H`, Rest `E5H`) |
| Typ 2 | B: K5601 | 26x128 | `c0: 26x128`, `c1..c76: 8 Sektoren a 512 B`, `check` ohne Befund, Byte 75 = `F2H` |
| Typ 3 | B: K5601 doppelseitig | 5x1024 | 80 Zylinder, 2 Koepfe, 9x512 mfm, `check` ohne Befund |
| Typ 1 | A: MF3200 (FM) | 26x128 FM | wie MFM, `fm` |
| Typ 2 | A: MF3200 | 26x128 FM | `c0: 26x128 fm`, `c1..c76: 8x512 fm` (DiskTool kennt das Format nicht: kein `check`; Datei per `cmp` im Gast geprueft), in der Wirklichkeit **nicht erprobt** |

Sektor fuer Sektor gegen eine mit `FORM.M` formatierte Diskette: die Etikettsektoren und die `E5H`-Fuellung der Spur 0 sind gleich (Vorlage `a5120_mutos8000_bin_mfm.hfe`); die Spurgrenzen (Luecken, Verschraenkung 1:1) sind *nicht* die von `FORM.M` (dort 128 B MFM: CRC `62 A7`, gleicher Wert wie hier, Luecken nicht gelesen).
Kernel: `gastbau.py bauen`: text 34 996 B, Daten 1 828 B (davon 180 B Fuelldatei `fdpad`), BSS ab `8FD8H` (unveraendert), Ende `D164H` (Grenze `D266H`); `fdioctl` (426 B, *gemessen* im Rundlauf) entfaellt, `rkioctl` + `rkfmt` + Aenderungen in `rkopen`/`rkclose`/`rkstrategy`/`rkstart` kosten zusammen 266 B.
Rundlauf ohne `-DPLUSCFG`: `rk` 13/13, `machdep` 4/4, `main` 3/3, `bio` 19/19, `sys3` 8/8, `dev0` (`OHNE_O=1`) 11/11 bytegleich.
