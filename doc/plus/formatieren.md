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

`versuche/plus_cpa/fmtrk.inc` (Block `FMT_TRACK`, ZVE1 + zwei ZVE2-Programme, rund 1,1 KB) ist ein **eigener Entwurf nach dem Muster von `FORMAT.COM`**: gleiche Strombauweise und Steuerwortfolge, aber die Sektor-IDs kommen aus einer 3-Byte-Tabelle (R, CRC) und ein **einziger Fuellblock**
dient allen Datenfeldern (statt eines 4,7-KB-Puffers; `OTIR` ab dem gleichen Zeiger je Sektor); die CRC rechnet ZVE1 (`FZ_CRC`, bitweise, einmal je Spur).  Aufruf: Parameter `FZ_DRV`, `FZ_MODE` (0 MFM/1 FM), `FZ_NSEC`, `FZ_N` (Sektorlaengencode),
`FZ_G3`, `FZ_C`, `FZ_H`, `FZ_FILL`, `FZ_ILP` (Sektorfolge oder 0), Puffer `FZ_FILLB` (n+2 Byte); Rueckgabe `A` = 0 oder Fehlerbuchstabe.
`versuche/plus_cpa/fmttest_main.mac` ist das Testprogramm (`FMTTEST.COM`), Host-Seite `tools/plus/cpa_format.py`, Test `tests/test_plus_cpa_f1.py`.

*Gemessen* (Emulator, einfaches CP/A, B: = `create --fs mutos8k_ss77_8x512`): Zylinder 0-1 als 9 x 512 (Luecke 3 = 70): `disk verify` 77 Spuren, 618 Sektoren, 0 CRC-Fehler, `measure` c0..c1 9 x 512 IDs 1-9 MFM, c2..c76 weiter 8 x 512;
alle 77 Zylinder als 26 x 128 (Luecke 3 = 40): 2002 Sektoren, 0 CRC-Fehler, `measure` passt zu `ss77_26x128`; `check --full` ohne Befund.  FM wird in F6 an der 8"-Variante geprueft.
