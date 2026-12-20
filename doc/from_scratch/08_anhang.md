# 8. Anhang

## 8.1 Diskettentabelle

Originale (in jedem Boot oder zum Vergleich), alle 26x128 MFM:

| Diskette | Datei | Belegung (`k1520disktool info`) | Rolle |
|---|---|---|---|
| Ladediskette | `a5120_mutos8000_boot_udos_k5601.hfe` | UDOS, Kernel, `mutos_io` | nur Boot; in Phase 7 eine **Kopie** mit `MKERN` |
| `root` | `a5120_mutos8000_root_mfm.hfe` | 37 Dateien, 77 KB belegt, 40 KB frei | C, in jedem Boot; Vergleichsoriginal (11 Programme) |
| `usr` | `a5120_mutos8000_usr_mfm.hfe` | 24 Dateien, 239 KB belegt, 4 KB frei | A, in jedem Boot; Vergleichsoriginal (7) |
| `cmd` | `a5120_mutos8000_cmd_mfm.hfe` | 36 Dateien, 213 KB belegt, 29 KB frei | Lieferant `ar`, `dd`, `echo`, `wc`, `cmp`; Vergleichsoriginal (34) |
| `bin` | `a5120_mutos8000_bin_mfm.hfe` | -- | Vergleichsoriginal (`adb mt tar`) |

Gebaute Disketten (Abbildnamen im Arbeitsordner; "nach Lauf" = `lauf_<job>/work.hfe`):

| Phase | Anzahl | Namen | Laufwerk | Status |
|---|---|---|---|---|
| 1 | 1 | `arbeit_xcc` | B | gemessen (W9c2d) |
| 2 | 22 (+3) | `instage_var_VAR_w`, `_src2`, `_src3` (c2x 1+1; c2xc1 1+2; cc, cv, ld, c0 je 1+1; ed, cpp, as je 1+2); `c2xk` 1+2 | B bzw. A | 22 gemessen; `c2xk` +3 abgeleitet |
| 4 | 21 | `gruppe_TAG` | B | gemessen |
| 5 | 18 | `instage_NAME_w` (7), `_src2/_src3` (11) | B bzw. A | gemessen |
| 6 | 9 | `kernel1_w`, `kernel1_src2..4`, `kernel2_w`, `kernel2_src2..5` | B bzw. A | gemessen (W9c2e) |
| 7 | 3 | Datendiskette D, Transferdiskette T, UDOS-Kopie mit MKERN | A, B | gemessen (W9c2f, mit Wirt-D) |
| | **74 + 3** | (ohne `usr`, `root`, Ladediskette, `cmd`, `bin`) | | Summe 74 nicht von einem Lauf bestaetigt |

## 8.2 Zeittafel

Gastzeit = Emulator-Wanduhr eines einzelnen Boots, soweit nicht "Wand".  Auf echter Hardware nicht gemessen.

| Schritt | Zeit | Quelle |
|---|---|---|
| Boot bis `#` | ca. 8-10 s Rechenzeit | plan 39 A2 |
| Phase 1 `xcc` | 54 s / 68 s / 60 s (W9c2a/c/e); Wand im Volllauf 64-66 s | Berichte, `alles_state.json` |
| Phase 2 Varianten | c2x 412, c2xc1 561, c2xcc 512, c2xcv 507, c2xld 477, c2xc0 433, c2xed 539, c2xk 570 s; "8-17 min" | W9c2c, W9c2e, W9c2d |
| Phase 3 nur `libc_alt0.a` | `ls` 96 s, `sh` 100 s | W9c2a |
| Phase 4 Gruppe | 90 s bis 13 min; `tar` 758 s; "5-20 min" | W9c2c, W9c2d |
| Phase 5 `sh` | 624 s; `c1` 442 s; `c2` 260-265 s; `as` 450 s; `c0`, `cpp`, `adb` einzeln nicht berichtet | W9c2b, W9c2c |
| Phase 6 Kernel | 405 s + 658 s (zwei Boots) = 1063 s | W9c2e |
| Phase 5.7.1 Transferdiskette schreiben | 47..93 s | W9c2f |
| Phase 5.7.2 MKERN | "wenige Minuten" (nicht genauer berichtet) | W9c2f |
| Phase 8 Boot-Test | 101 s / 105 s | W9c2e, W9c2f |
| `alles` Summe Gastzeit | 30157 s (8,4 h) fuer 38 Jobs | W9c2d |
| `alles --jobs 6` Wand | 5229 s + 1244 s Nachlauf = ca. 6500 s (1 h 48 min) | W9c2d |
| `alles --jobs 6` am Stueck, mit Kernel | Wand 6309 s, Gastzeit 34654 s, 41 Boots, 196 Wechsel, 77 Disketten, Maschinenzeit 55,2 h | 7.4, `w9c_zaehlen.py` |
| W9d Systemdisketten (`w9d.py`) | chgrp 451 s, libc 13290 s (4 Teile parallel + Merge), sechs Disketten 8758 s (root 1888, cmd 2502, bin 663, usr 1780, cc1 1132, cc2 794), Maschinenzeit zusammen 22500 s = 6,25 h; 53 Wechsel, 12 Boots | 9.14, `wk_w9d.md` |
| `alles --nur kernel` | 3062 s Gastzeit (Summe der Teilmessungen wuerde 1693 s ergeben; Differenz ungeklaert) | W9c2f; 8.5 |

Wand je Job im Volllauf (`alles_state.json` des W9c2d-Laufs, 6 Boots parallel, **nicht** im Repository; Zeit schliesst Diskettenbau
auf dem Wirt ein): `xcc` 66; Varianten 808 (c2x), 867 (cc), 972 (cpp), 988 (ed), 1065 (c1), 974 (cv), 923 (ld), 1023 (as), 924 (c0);
Gruppen 261 (gcv) bis 1244 (ca3, cb3, bei der Wiederholung); Stufenprogramme sh 1239, c1 972, c2 670, as 915, c0 803, cpp 653, adb 848 s.
Diese Zahlen sind unter Last gemessen (1,0-1,3 x die Einzelzeit) und dienen nur der Groessenordnung.

## 8.3 Fehlersuche (alle aus den Berichten)

| Symptom | Ursache | Abhilfe |
|---|---|---|
| `syntax error at line 1: '(' unexpected` beim `sh` | `#`-Kommentar im Skript; V7-`sh` kennt keine | Kommentare als `: 'text'` (4.4) |
| `xcc: not found` | `xcc` nicht im PATH | `/tmp/xcc` (4.4) |
| `Can't create temp`, `Write error on temp` | Inodes oder Platz zu knapp | mehr Inodes (3.3), mehr leeren (4.3), mehr Stufen |
| `no space on dev 4/1` | Arbeitsdiskette voll (Link, Archiv, Quelle) | Gliedobjekte/-quellen/`asm.out` vor dem Link leeren (5.3); `c2xc1` in 3 Stufen; Gruppe teilen |
| `c_ : ... syntax error ... illegal --totab-- in PASS1 ... error exit from assembler` und `ld: c10.o: cannot open` / `c11.o: Premature EOF` | Diskette voll, `as` bekam abgeschnittene Eingabe | Stufen, `xcc`/`c2x` und Quelle frueher leeren (5.5) |
| `Premature EOF` im Archiv (`tar`, 64 Glieder) | Archiv + Objekte passen nicht zweimal | Glied fuer Glied anhaengen und `.o` leeren (5.3) |
| `bad directory` bei Programmen ohne G-Glied (`sh`) | Verzeichnis `NAME/s` fehlt | Platzhalter `KEEP` (3.4) |
| `Binary expression botch`, `Write error on temp` bei `sh` auf Einzeldiskette | 20 Objekte (79 KB) + Rest passen nicht | zwei Stufen (5.5) |
| Ergebnis falsch lang (`login` 11316 B statt 9920) | Archiv bei Platzmangel zu gross | `login` allein / Gruppe kleiner |
| `mount: I/O error`, danach `umount: Invalid argument` | Diskette nicht eingelegt / falscher Name beim Mount | A vor dem `mount` tauschen; Reihenfolge 4.2 |
| Gastbefehl bricht ab, `gscreen "ENDE4"` erreicht das Limit (nur Emulator) | Zyklenlimit `frist=20e9` des Debuggers | `frist=60e9` fuer Gruppen (im Code) |
| Temp-Datei `c1`/`c2`/`ci` kollidiert mit Verzeichnis | gleiche Namen wie Programmverzeichnisse | Temp-Namen `t.i t.1 t.2 t.5 t.3` (4.6) |
| `IsADirectoryError` auf dem Wirt | Datei `ar` und Verzeichnis `ar` auf einer Diskette | Archivprogramm heisst `libar` (4.6) |
| Zeichen gehen verloren | Tippzeile ueber ca. 200 Zeichen | Zeilen kuerzen, Arbeit ins Skript (4.2) |
| Start: `DISK INITIALIZATION ERROR C6` / `I/O ERROR C2 ON UNIT 00` | beim Start ist ausser A eine MUTOS-Diskette bestueckt | nur die Ladediskette in A einlegen (2.3) |
| `BOOT MUTOS` -> `I/O ERROR C2 ON UNIT 00` direkt nach `FORM.M` | (nicht untersucht) | Neustart (plan 39) |
| MKERN: `ABORT: ...` | Transferformat verletzt (`MKRN 1 <Laenge>`) | nichts wurde veraendert; T pruefen (5.7) |
| MKERN: `ERROR: ... incomplete/gone` | Anlegen scheiterte nach dem Loeschen | MKERN erneut starten, T bleibt (5.7) |
| Job haengt (Limit abgelaufen) | haengt, nicht langsam | eigene Prozesse beenden, Einzelmodul `cc -c` und Gast-Log (CLAUDE.md) |

## 8.4 Was noch Annahme oder ungetestet ist

* **Ergebnisse auf Systemdisketten bringen, im Gast**: seit W9d **gemessen** (Kapitel 9): die Systemdisketten entstehen ab leeren Disketten mit
  `mkfs`/`mkdir`/`mknod`/`cp`/`chmod`/`chgrp` (`w9d.py bau`), ohne `w9.py` und ohne Robotron-Vorlage.  Was aus 9.13 offen bleibt, steht dort.
* **Vergleich im Gast mit `cmp`** (6.3) und der Weg `cat ...; chmod` fuer Werkzeuge (4.5): *abgeleitet*, nicht gelaufen.
* **Bordweg Kernel -> Datendiskette D** (`cat /tmp/o/kern >/usr/kern` nach Tausch von A, 5.7.1): *abgeleitet*; gemessen ist D vom Wirt.
* **MKERN installieren ohne Wirt**: nicht dokumentiert (5.7.0).
* **Echte Hardware (A5120.16)**: nichts gemessen; die HFE-Abbilder des Satzes auf physische Disketten zu bringen, ist nicht
  beschrieben (Greaseweazle o. ae.: *Annahme*, nichts dazu in den Berichten).
* **Tausch von Laufwerk B im Boot** (fuer `/dev/rrk1`): nicht unterstuetzt (`dbg_skript` tauscht nur A); die Transferdiskette kommt
  in einer neuen Sitzung.
* **Gruppendisketten leeren und wiederverwenden** (mit `mkfs`): nicht gemessen; **eine gemeinsame Diskette fuer mehrere Varianten**
  (`v/VAR` + `cat`): nicht erprobt (W9c2c/d).
* **Spitze von `c2`** (Durchgang fuer Durchgang): nicht einzeln gemessen.
* **`c0`, `cpp`, `adb`, `c2xcpp`, `c2xas`**: Ergebnis bytegleich (W9c2d), aber Gastzeiten nicht je Programm aufgefuehrt.
* **Wirt-Weg des Kernelbaus** (`gesamtbau.py --stufe 1`) mit den geaenderten Quellen (`trap malloc dev0 clock subr`) nicht wiederholt.
* **`crt0.o`/`mcrt0.o`**: seit W8c G (`asx`-Regel fuer den Wert der Abschnittssymbole, eine **Annahme** aus zwei Belegen, siehe 6.6 und `wk_w8c.md`); `libc.a` ist seit W8b G; `popen`/`system` brauchen R130; `ecvt`/`atof` nur als Compilerausgabe-Form (Gast-`c1` SIGILL).
* **Zu grosser Kernel** (Ladediskette voll) bei MKERN: nicht gemessen; groesser als 65535 B: braucht Format v2.
* **Schreibschutz/Zugriffszeiten der Originale**: *Annahme* (2.4).

## 8.5 Widersprueche zwischen Berichten und Code (der Code gilt)

1. **`w9c.py --help`** beschrieb den **Vier-Laufwerke-Satz von W9c1**; seit 2026-12-12 beschreibt er den Dreilaufwerk-Stand.
   `wk_w9c1.md` Abschn. 1 bis 4 gilt nur noch als Vorgeschichte.
2. **`alles` und der Kernel**: `alles` suchte `lauf_kernel/work.hfe`, `kbau` schreibt `lauf_kernel1/`, `lauf_kernel2/` -- im Code behoben 2026-12-12, im Gesamtlauf 2026-12-12 bestaetigt (bytegleich, Boot ok, 7.4);
   `mkern.md` Abschn. 5 berichtet trotzdem einen Lauf `alles --nur kernel`.
3. **`pruefen.py installieren`** hatte keinen Zweig in `main`; seit 2026-12-12 vorhanden (`installieren TRANSFER.hfe KERN`).
4. **`wk_w9c2e.md` Abschn. 5**: "Auf die UDOS-Bootdiskette bringen ohne Wirt: Paket MKERN (`dd bs=16 skip=1` im Gast waere moeglich, nicht
   erprobt)" -- ueberholt: `mkern.md` hat es gemessen (36352 B, 11/11).
5. **`wk_w9c2b.md` Abschn. 5** ("`as` nicht bytegleich") ist durch `wk_w9c2c.md` Abschn. 1 behoben (35814 B gleich); **Abschn. 4 von `wk_w9c2c.md`** zaehlt 53/55
   mit Host-`xcc`/-`c2x` fuer fuenf Programme, `wk_w9c2d.md` 55/55 rein gastseitig.
6. **Gruppen-Dauer**: W9c2c "90 s - 13 min", W9c2d "5-20 min" -- verschiedene Messbasis (Einzellauf bzw. Volllauf mit 6 parallelen
   Boots).
7. **Gastzeit `alles --nur kernel`** 3062 s (mkern.md) gegen Summe der Teilmessungen 1693 s (W9c2e: 60 + 570 + 405 + 658); die
   Differenz ist nicht erklaert (im Gesamtlauf 2026-12-12: `kernel` 1823 s Wand unter Last, Maschinenzeit der zwei Boots 3278 s + 5850 s) (`wk_w9c2e.md` Abschn. 5: "Gastzeit-Zusammenzaehlung aus den Logs" offen).
8. **`plan`** fuehrt `c0` und `sh` als "single disk"; gemessen laufen beide nur im Stufenfluss (5.5).

## 8.6 Verzeichnis der benutzten Berichte und Befehle

Berichte: `doc/userspace/wk_w9a.md`, `wk_w9b.md`, `wk_w9c1.md`, `wk_w9c2a.md`, `wk_w9c2b.md`, `wk_w9c2c.md`, `wk_w9c2d.md`,
`wk_w9c2e.md`; `doc/mutos_io/mkern.md`; `doc/plan/39_mutos8000.md` (Boot).  Werkzeuge: `tools/userspace/w9c.py`, `tools/kernel/kbau.py`,
`mutos8000/mutos_io/mkern/pruefen.py`, `mutos8000/mutos_io/mkern/build.py`, `tools/userspace/w9.py`, `tools/kernel/gesamtbau.py`.

Ausgefuehrt beim Schreiben (nur Wirt, keine Gast- oder Emulatorlaeufe): `w9c.py --help`, `w9c.py --check` (`w9c check: ohne Befund`,
`kbau check: 9 stages, 29 C modules, 8 asm parts`), `w9c.py alles --liste`, `w9c.py plan`, `pruefen.py --help`, `pruefen.py --check`
(`OK: ... mkern.bin passt zur Quelle (2048 Bytes)`), `k1520disktool info/ls` auf den Originaldisketten, Lesen des Codes.
