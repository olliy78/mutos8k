# mutos-plus/mutos_io -- CP/A-Fassung von mutos_io (Plan 48)

Zweck: `mutos_io` (U880-Seite von MUTOS 8000) unter CP/A statt UDOS (Plan 48, `doc/plan/48_mutos_io_cpa.md`).
`mutos8000/mutos_io/src/`, `mutos8000/mutos_io/build.py`, `mutos8000/mutos_io/mutosio.bin` gehoeren zur bytegleichen Rekonstruktion und bleiben unberuehrt.

* `src/mutoscpa.mac` -- CP/A-Fassung, hervorgegangen aus `mutos8000/mutos_io/src/mutosio.mac` (C2.1 bytegleiche Kopie, C3.1 Namen statt Zahlen,
  ab C3.2 umgebaut: Start, Stapel C8B6H, BIOS-Sprungleiste, Vektoren in der CP/A-Tabelle F700H, Ausgabe ueber CONOUT; ab C3.3 Plattenweg synchron ueber die
  BIOS-Einspruenge SELDSK/SETTRK/SETSEC/SETDMA/READ/WRITE, Boot bis `login:`; ab C3.4 Tastatur ueber BIOS CONST/CONIN im 50-Hz-ISR, Betrieb bis `#`; ab C4.1 Drucker als interruptgetriebener Treiberkern aus IFSSPR (`PRN_*`, Vektoren F7F0H..F7F6H); Befunde `mutos-plus/doc/cpa/c3_*.md`, `c4_1_drucker.md`).
* `mutoscpa.bin` -- Bauergebnis des aktuellen Stands, eingecheckt; `--check` vergleicht dagegen.  Bytegleich zu `mutos8000/mutos_io/mutosio.bin` war es bis C3.1.
* `src/m8kboot.mac`, `m8kboot.com` -- CP/A-Lader (C2.3); Patch-Block (Plan 54 K1/K3/K4, Layout in `mutos-plus/doc/cpa.md` §6).  `m8kboot.com` enthaelt seit Plan 54 K7 das `mutoscpa`-Abbild (Code + 00H bis `IMGSRC` + `abbild()`; Speicherplan und Bauverfahren `mutos-plus/doc/cpa.md` §9): nach jeder Aenderung an `mutoscpa.mac` auch `m8kboot.com` neu bauen.
* `src/m8kcfg.mac`, `m8kcfg.com` -- Konfigurationsdialog fuer den Patch-Block (Plan 54 K2/K3/K4: u. a. Drucker- und tty1-Leitungsparameter, §7).
* Konfigurationsflaeche `CFGTAB` in `mutoscpa.mac` (Plan 54 K3): `M8KBOOT` traegt die Werte vor dem Sprung nach 9000H ein; `build.py --check` vergleicht `CFGTAB EQU` in `m8kboot.mac` mit der Marke im M80-Listing von `mutoscpa.mac`.
* Plattenformate je MUTOS-Einheit (Plan 54a K6.2, `CFGTAB`+5..8): 0 = 26 x 128 / 8 x 512 wie bisher, 1 = WEGA `wega_ds80_9x512` (1440 Bloecke).  Rechenweg, Messwerte und die Grenze beim Diskettenwechsel: `mutos-plus/doc/cpa.md` §10.
* Formatwahl (Plan 54a K6.6): `M8KCFG` fragt das Format je Einheit; `M8KBOOT` verlangt bei Typ 3 die Kennzeichenkette `MUTOS-PLUS <Version> <Faehigkeit>` an `023EH` des Kernels (seit K9.3; vorher die Marke `M8KCFG1`).  Anleitung "WEGA-Format benutzen": `mutos-plus/doc/cpa.md` §11.
* Wurzel auf Format 1 (Plan 54a K6.5): `M8KCFG` laesst es fuer Einheit 2 zu; `M8KBOOT` verlangt dann Faehigkeit 2 der Kennzeichenkette (seit K9.3; vorher `M8KCFG2`, `mutos-plus/doc/cpa.md` §13, §17).
* Diskettentypen seit Plan 54c K9.2: 1 = 26x128x77, 2 = 8x512x77 (Swap ab 352), 3 = WEGA 9x512x160; die frueheren Namen "Format 0/1" in den Zeilen davor meinen Typ 1/3.  Kennzeichenkette `MUTOS-PLUS <Version> <Faehigkeit>` bei 023EH (ersetzt die Marken `M8KCFG1/2`), Typ 2 am Original-Kernel durch Patch im Lader: `mutos-plus/doc/cpa.md` §16/§17.
* Wurzelpruefung vor dem Kernelstart (Plan 54b K8): `mutos-plus/doc/cpa.md` §14.  8-Zoll-Variante `acht` (Plan 58, `boot8.hfe`): §15.  Formatieren unter MUTOS (Plan 57, Segment B936H, `format`): §18, `mutos-plus/doc/formatieren.md`.
* Gesamtanleitung `M8KCFG`/Start: `mutos-plus/doc/m8kcfg_bedienung.md`.
* `build.py` -- Bau aller `src/*.mac` (M80 + LINKMT ueber `tools/emu.py` -> `cpm_bau`); `m8kboot` ergibt `.com`, sonst `.bin`.

```
python3 -I mutos-plus/mutos_io/build.py                 # baut mutoscpa.bin, m8kboot.com (mit Abbild), m8kcfg.com
python3 -I mutos-plus/mutos_io/build.py --check         # 0 gleich, 1 verschieden, 77 ohne Werkzeugkette/Emulator
python3 -I mutos-plus/mutos_io/build.py abbild [--out MUTOSIO.IMG]
```

`abbild` legt die vier Ladesegmente (9000H, 9400H, A400H, C8B6H) an ihre Adressen, Luecken 00H; Laenge C968H-9000H = 14696 Byte
(*gemessen*).  Die Funktion `build.abbild()` ist importierbar (Einbettung, Bootdiskette).  Die Datei `MUTOSIO.IMG` braucht der Lader nicht mehr.  Der Bau nutzt `ladediskette.baue(quelle=...)`.

**Basis-Commit** = der Commit von Plan 48 C2.1: `git diff <basis> -- mutos-plus/mutos_io/src/mutoscpa.mac` zeigt alle CP/A-Aenderungen.

Gesamtbild (Startkette, Aufrufe, Speicherkarte, Laufzeiten, Grenzen): `mutos-plus/doc/cpa.md`.  Hostwerkzeuge: `tools/plus/cpa_system.py` (4-Floppy-`@OS.COM`; Variante `acht` = A: 8" MF3200 + B:/C: K5601, Plan 58, `mutos-plus/doc/cpa.md` §15, Gastlauf `cpa_acht.py`), `cpa_disk.py` (Bootdiskette, `kstart`),
`cpa_lauf.py` (Gastlauf, `probe`/`boot`).  Waechter: `tests/test_plus_cpa_*.py`; Langtest `K1520_PLUS=1 python3 -m pytest -q tests/test_plus_cpa_lang.py` (Arbeitstests ueber CP/A, `bewerten` ohne Fehlschlag).
`mutoscpa.bin` ist ab C3.2 **nicht mehr** bytegleich zu `mutos8000/mutos_io/mutosio.bin`; Basis-Commit siehe oben.
