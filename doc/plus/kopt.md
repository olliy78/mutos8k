# Optimierter Kernelbau (Plan 62): Messungen

## §1 Groessenbestand und Kandidaten (AP O0, 2026-12-12)

Alles *gemessen* auf dem Host, soweit nicht anders gekennzeichnet.

### 1.1 Grundlage und Wiederholung

* **Kernelkorpus** `tests/data/hostc2/kernel_plus.tar.gz` (41 KB): c1-Ausgabe (`cc -S`) aller 30 C-Module des Plus-Kernels mit den `-D`-Schaltern aus
  `mk1`/`Makefile`, ein Gastlauf (486 s), Quellstand in `ORIGIN`, Schalter in `FLAGS`.  Neu erzeugen: `tools/plus/kopt_korpus.py`.
* **Zaehlwerkzeug** `tools/plus/kopt_zaehlen.py` (Host-c2 + Laengenmodell; `--funktionen`, `--stellen KANDIDAT`); Tests `tests/test_plus_kopt.py`.
* **Pruefung gegen den gebauten Kernel** (`--binaer disks/gebaut/mutos_1216.plus-f5`): alle 230 `call csv` liegen an der berechneten Adresse, Text + Daten
  36 824 B wie gemessen (35 036 + 1 788), dahinter nur Nullen bis 36 864.
* **Eine Abweichung Host-c2 / Gast-c2:** der `djnz`-Entscheid haengt am Haldeninhalt (Fehler F6, auch ohne die Behebung am Host nicht nachbildbar).
  Drei Schleifen (`bio` L83, `rdwri` L49, `subr` L47) haben im Gast `dec; jr ne`, der Host schreibt `djnz` (6 B); das Werkzeug stellt sie nach
  (`GAST_OHNE_DJNZ`, gemessen am Kernel).

### 1.2 Bestand je Modul (Byte, wie heute gebaut)

| Modul | Text | Daten | Modul | Text | Daten |
|---|---|---|---|---|---|
| `tty2` | 4314 | 196 | `subr` | 996 | 24 |
| `sys1` | 2708 | 12 | `rdwri` | 992 | 0 |
| `bio` | 2392 | 30 | `tty` | 888 | 0 |
| `slp` | 2086 | 52 | `pipe` | 842 | 0 |
| `dev0` | 1946 | 78 | `fio` | 796 | 10 |
| `low` (Asm) | 1676 | 12 | `nami` | 794 | 0 |
| `iget` | 1538 | 52 | `trap` | 704 | 278 |
| `sig` | 1512 | 44 | `main` | 558 | 32 |
| `rk` | 1478 | 0 | `clock` | 522 | 0 |
| `alloc` | 1450 | 64 | `machdep` | 434 | 14 |
| `sys4` | 1438 | 0 | `prf` | 432 | 66 |
| `lp` | 1418 | 0 | `text` | 424 | 18 |
| `sys2` | 1146 | 0 | `malloc` | 342 | 14 |
| `sys3` | 1100 | 0 | `ureg` | 102 | 0 |
| `conf` | 0 | 352 | `sysent` | 0 | 256 |
| `daten` | 0 | 184 | `shim` (Asm) | 8 | 0 |

**Summe Text 35 036, Daten 1 788, BSS 16 780** (vollstaendig in `bss.s`, keine statische BSS in Modulen).

* Groesste Funktionen: `ttyinpu` 916, `getxfil` 812, `exece` 778, `namei` 768, `ttiocco` 742, `trap` 688, `bmap` 616, `newproc` 596, `fdintr` 590,
  `fdstart` 574 (234 C-Funktionen, die 15 groessten zusammen 9 560 B).
* BSS: Puffer 20 x 512 (`_buffers` + `LB1E0` + `LB7FE` = 10 240), `_inode` 3 700, `cfree` liegt ausserhalb; `_buf` 480, `_file` 400, `_ttyt` 240,
  `_cf_a464` 180, `_conlog` 128, `_slpque` 128.
* Daten: `conf` 352 + `sysent` 256 (Tabellen), `trap` 278, `tty2` 196, `daten` 184 (davon **`fdpad` 140 B ohne Zweck**).
* Texte: 45 Zeichenketten, 676 B; Dubletten 15 B, keine teilbaren Suffixe.
* Ausrichtungsluecken: 8 B (je 1 B am Datenende von acht Modulen); keine ungeraden BSS-Felder.
* Felder mit unklarem Zweck: `_cf_a464` (180 B, nur ueber die Tabelle in `conf.c:89` adressiert), `_conlog` (128 B, Konsolenprotokoll in `tty.c`).
  `bufcount[NBUF]` aus Plan 62 §3.1 **ist nicht im Kernel** (`io_info` steht unter `#ifdef DISKMON`).
* Strukturfelder (Fuellbytes in `proc`, `inode` ...) sind nicht untersucht.

### 1.3 Rangliste der Kandidaten

Gezaehlt auf der c2-Ausgabe, mit `dev0` durch c2 (heute ohne `-O`, eigener Posten).  "Byte" = Textersparnis, jeder Posten fuer sich.

| Rang | Kandidat | Zahl | Byte | Studie | Risiko / Bedingung |
|---|---|---|---|---|---|
| 1 | `dev0` mit `-O` bauen (nur Makefile/`mk1`) | 1 Modul | **330** | -- | c2 entfernt wiederholte Befehle: Gerätezugriffe im Diff pruefen |
| 2 | Quelle: leere/minimale Funktionen und ihre Aufrufe (O2) | 12 Fkt., 18 Aufrufe | **216** | ~250-300 | keins; Aufrufe ohne Argumentauswertung gerechnet (Untergrenze) |
| 3 | Quelle: `fdpad` | 1 | **140** | 140 | keins (nur Waechter der F8-Lage) |
| 4 | A2 + A3 totes `inc r15` (vor `cret`, nach `panic`) | 193 | **386** | 336 | gering |
| 5 | A4 gemeinsames `jp cret` (nur `s`) | 158 | **316** | 270 | gering; +6 Takte |
| 6 | B2 `calr` im Modul | 194 | **388** | 380 | `as`-Probe noetig |
| 7 | B1 Blatt ohne Rahmen (r4..r7), ohne die Stummel aus Rang 2 | 34 | **204** | 145-190 | mittel; -113 Takte je Aufruf |
| 8 | A5 Bittest + A6 Zeichentest | 45 + 17 | **270** | 414 | Lebendigkeitspruefung Pflicht |
| 9 | A8 Stapelbereinigung zusammenlegen | 43 | **86** | 104 | erst nach Messung des Kernelstapels |
| -- | A1 `jp` -> `jr` | 3 | 6 | 176 | **entfaellt** |
| -- | A7 Sprung auf Sprung | 0 | 0 | ~26 | **entfaellt** |
| -- | B2 modulueber. (Linker) | 90 | 180 | 246 | nicht lohnend (neue Relokation) |

Ueberschneidung: 30 der A4-Stellen liegen in Blattfunktionen (B1 macht daraus `ret`), also gemeinsam 60 B weniger.
Summe Rang 1-8 nach Abzug: **rund 2,2 KB** (Text + Daten heute 36,8 KB, ~6 %), davon Quelle/Bauweise (Rang 1-3) ~0,7 KB.

### 1.4 Abweichungen von der Studie (`kopt_studie.md`)

Die Studie zaehlte am Original bzw. an der Rueckuebersetzung des Plus-Kernels (88 % erreicht).

* **A1 (88 -> 3):** die uebrigen `jp` stehen fast alle in `dev0`, das **ohne `-O`** gebaut wird (97 der 99 kuerzbaren im Zustand wie gebaut).  Der
  ausgelieferte c2 kuerzt also praktisch vollstaendig; eine Regel lohnt nicht.  Dasselbe gilt fuer A7 (alle 12 Ketten in `dev0`).
* **A5 (57/258 -> 45/202):** die Studie zaehlte alle Muster (45 + 12 = 57); bei den 12 ist das Register noch lebend oder nicht beweisbar tot
  (auch `cret`, weil `r2` der Rueckgabewert sein kann).
* **A6 (39/156 -> 17/68):** bei 23 Stellen lebt das Register.  Typisch: c2 hat im Folgevergleich das zweite `xorb rh2,rh2` schon entfernt und
  verlaesst sich auf `rh2 = 0` (z. B. `clock`, `fdintr`) -- eine Regel ohne Lebendigkeitspruefung waere **falsch**.
* **A2/A3/A4 (mehr):** die Studie erreichte nur 88 % des Codes.
* **B1 (24-31 -> 39-44):** ebenso; ausserdem zaehlen leere Funktionen als Blatt (10 davon gehen besser an der Quelle weg).
* **B2 modulueber.:** 284 Aufrufe insgesamt in Reichweite (Studie 278).
* **Stummel:** 10 leere + 2 minimale Funktionen ohne genommene Adresse (`nulldev`, `nullsys`, `nodev` stehen in Tabellen und bleiben).

### 1.5 Empfehlung

1. **Ohne Compilerarbeit zuerst** (O2): `dev0` mit `-O` (330 B), `fdpad` (140 B), Stummel (~220 B).  Zusammen ~0,7 KB.
2. **c2-Regeln** in dieser Reihenfolge (O4): totes `inc r15` (A2/A3) -> gemeinsames `jp cret` (A4) -> `calr` modulintern (B2, nach `as`-Probe)
   -> Bit-/Zeichentest (A5/A6, eine Lebendigkeitsanalyse) -> Blattfunktionen (B1, auch fuer Profil `p`).  A8 zuletzt, nach der Stapelmessung.
   A1 und A7 streichen.
3. **c0/c1 (§3.4, O7) ist nicht noetig:** alle Posten liegen in c2, Quelle oder Makefile; der einzige groessere Rest (Aufrufsequenz) ist mit den
   Registerargumenten verworfen (Plan 62 §9).
4. *Zu pruefen (Annahme):* `dev0` ist der Rohfloppy-Treiber; ob der Plus-Kernel ihn unter `mutoscpa` braucht, ist offen (`abweichungen.md` F4 nennt
   schon `fdioctl` "ohne Gegenstelle").  Ganz entfernt waeren es ~1,6 KB Text (mit `-O`) -- eine Entscheidung des Projektinhabers, unter dem
   UDOS-Start mit `mutos_io` wird der Treiber vermutlich gebraucht.
