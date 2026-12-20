# Codegroesse Z8000 (MUTOS `cc -O`) gegen PDP-11 (V7 `cc -O`)

Stand 2026-12-18.  Reine Messung auf dem Host (nur a.out-Koepfe gelesen), nichts an `kernel/`, `userspace/`, `tools/` oder am Emulator geaendert,
kein Gastlauf.  Kennzeichnung: **gemessen** (mit Befehl/Quelle), **abgeleitet** (Rechnung aus Messwerten), **Annahme** (nicht belegt).
Anlass: `em1024mmu/doc/mmu_studie.md` Abschnitt 5.6 Punkt (4): bei getrennten Code-/Datenraeumen (64 KB + 64 KB wie PDP-11 `cc -i`) haengt es vom Faktor
"Z8000-Text / PDP-11-Text" ab, ob grosse PDP-11-Programme (ex/vi 2.13) in 64 KB Text passen.

## 1. Ergebnis in Kuerze

* **Textfaktor Z8000/PDP-11, gemessen an 54 Programmen aus demselben V7-Quelltext: 0,84 bis 1,74, aber stark von der gelinkten libc abhaengig.**
  * Originalprogramme der MUTOS-Disketten (mit der alten Original-libc gelinkt), V7-Quelltext unveraendert oder fast: **Median 1,09**, Spanne 0,95 bis 1,24 (n = 32);
    nur die Programme mit PDP-11-Text >= 5000 B (n = 13): **Median 1,04**, Spanne 0,95 bis 1,11, summiert 1,047.
  * V7-Ergaenzungen (Plan 45, mit der ausgelieferten `libc.a` gebaut): Median 1,32 (n = 51), Spanne 0,84 bis 1,74.  Der Unterschied zu den Originalen ist
    zum grossen Teil ein **fester libc-Zuschlag von etwa 1,3 bis 1,7 KB** (Abschnitt 5); je groesser das Programm, desto kleiner der Faktor (abgeleitet: Ausgleichsgerade
    Z = 794 + 1,153 * P; fuer P >= 5000 B: Z = 978 + 1,125 * P).  Mit abgezogenem Zuschlag (Annahme 1350 B) und P >= 5000 B: Median 1,07, Spanne 0,94 bis 1,22 (n = 20).
  * Daten (initialisiert) auf dem Z8000: Median 0,91 (A) bis 0,97 (B) des PDP-11-Wertes (gemessen; Ursache nicht untersucht).
* **Kurz: der Z8000-Code ist je Programm rund 4 bis 12 % groesser als der PDP-11-Code (grosse Programme am unteren Ende), nicht 30 bis 50 %.**
* **ex/vi** (64 000 B Text auf der PDP-11): erwarteter MUTOS-Text **etwa 66 bis 72 KB** (Annahme, Spanne 61 bis 78 KB).  Die 64-KB-Grenze (65 536 B) liegt beim
  Faktor 1,024; nur etwa jedes dritte grosse Programm der Stichprobe liegt darunter.  Urteil: **ohne Verkleinerung (Overlays, `ovmakefile`-Optionen, weniger Befehle)
  passt `vi` voraussichtlich nicht in 64 KB; es fehlen wenige KB, nicht Faktoren** (Abschnitt 7).

## 2. Quellen

PDP-11-Seite (heruntergeladen nach `/tmp/claude-1000/s/711830948640/scratchpad/v7bin/`, ausserhalb des Repositories; nichts daraus ausgefuehrt, nur Koepfe mit `python3 -I` gelesen):

| Datei | URL | sha256 |
|-------|-----|--------|
| `v7.tar.gz` (Henry Spencer, V7-Verteilungs-tar mit `bin/`, `etc/`, `usr/lib/`) | https://www.tuhs.org/Archive/Distributions/Research/Henry_Spencer_v7/v7.tar.gz | `e0fd7bdd046e17de177f5d997acf8123fa43c57b46b032c7337f7666ab69a07e` |
| `ovpap` (2.9BSD, "Running Large Text Processes") | https://retro11.de/ouxr/29bsd/usr/doc/ovpap | `c7228241aa04d7c41746bfe9c22eb9d7d4188f379af49f2f00aafc4c0b25378f` |
| `READ_ME` (2.9BSD INGRES 6.3) | https://retro11.de/ouxr/29bsd/usr/ingres/READ_ME | `ea9d129898224572526177af39ccfe8e9b2c74377b2f27490c6c9591ba319779` |

PDP-11 a.out-Kopf: 8 little-endian Worte (magic, text, data, bss, syms, entry, unused, flag).  Gelesen aus `bin/`, `etc/`, `usr/lib/` des Baums
(139 a.out-Dateien in `bin/`; `0410` = Text schreibgeschuetzt, `0411` = getrennt I/D).  **Hinweis (gemessen):** bei `0410`/`0411` ist der Textwert auf 64-Byte-Klicks aufgerundet
(alle PDP-11-Textwerte im Baum sind durch 64 teilbar), der Fehler betraegt also bis 63 B (unter 2 % ab 3 KB) -- die Z8000-Werte sind nicht gerundet.

MUTOS-Seite (a.out-Kopf big-endian, Magic `E807`, 16-Byte-Kopf):

* **Ergaenzungen** (Gruppe B): `userspace/ergaenzung/NAME/work/bau/NAME.bin` (59 vorhanden, gebaut mit `cc -O -s` im Gast, ausgelieferte `libc.a`;
  Quelle laut `userspace/ergaenzung/NAME/erg.json` `quelle`; Herkunft je Programm in `doc/userspace/erg_e*.md`).
* **Originalprogramme** (Gruppen A, A*): aus den Disketten-Abbildern in `mutos8000/disks/original/` mit dem DiskTool (`tools/emu.py`/`dev.sh tool k1520disktool get`), Abbilder:

| Abbild | sha256 |
|--------|--------|
| `a5120_mutos8000_root.td0` | `ad73bd26ef4e55e210ac960642832b5ca99e0646c4a7a9e075845e2dfc85ddaf` |
| `a5120_mutos8000_m8k2_root.td0` | `35c39bb50d181f582f6262621a1ab3cc237cdd9b177c1349b9b1cab4c2018c35` |
| `a5120_mutos8000_m8k2_cmd.td0` | `05b6277a448ee7f77a3535428873d64b9f053df9575a9e99b754513d3abf2142` |
| `a5120_mutos8000_m8k_cmd.td0` | `7f2cb46cafcb8a9d7c8749023e672ff4c183ff6f2424bb4e76195037e27aa480` |
| `a5120_mutos8000_m8k_bin.td0` | `8eb15b11ef844c5b9932471977c017bef99eca854b5ff37cdff53d392a006ae8` |
| `a5120_mutos8000_cc1.td0` | `7ba69c995d5152db2459f0ca377006cfab6b696b3f6b91b449bac45aa5dd2130` |
| `a5120_mutos8000_cc2.td0` | `2d5e06f28e2830166d35a60a63a4cf23e1ed67d8cf18569c435dc56a582b41b0` |
| `a5120_mutos8000_m8k_usr.td0` | `fe2984fe23d59a60a261f41f1d1560937888eaa3ee8e6ec6c5c0732971d9a0ee` |

Herkunft des Eigencodes der Originale (V7-Text unveraendert / mit markierten Abweichungen): `doc/userspace/README.md` (Abschnitte "Herkunft der Quellen", ganzdatei bytegleich
nachgebaut, `original/unix-v7/usr/src/cmd/NAME.c` als Vergleich).  Dass die V7-PDP-11-Binaerdateien des Baums aus genau diesem Quelltext stammen, ist **Annahme**
(gleiche Verteilung V7, 1979; nicht pro Programm geprueft).

## 3. Methode und Gruppen

Je Programm Text, Daten (initialisiert) und BSS aus den Koepfen; Faktor f = Z8000-Text / PDP-11-Text (entsprechend f data).  Gruppen:

* **A**: MUTOS-Originalprogramm, Eigencode V7-Text unveraendert oder nur Include-/Pfadzeilen geaendert (echo pwd rmdir mkdir chmod kill cp ln wc cmp od who mv rm chown dd passwd pr ar cat ls date); mit der Original-libc gelinkt.
* **A\***: Originalprogramm mit **dokumentierten inhaltlichen Abweichungen** vom V7-Text (strip nm size: `A_MAGIC2` entfaellt; df: andere Geraete/Puffer; ed: 3 Aenderungen; sh: 3; login: 3;
  dcheck icheck ncheck: kleinere Tabellen `NI` 8).  Auswirkung auf die Textgroesse klein (*Annahme*).
* **B**: V7-Ergaenzung, V7-Text (Plan 45; `fgrep` aus dem Addendaband; `vmake` = V7 `make` mit 2 markierten Abweichungen in `files.c`; `yacc` mit Groessenklasse SMALL, aendert nur die BSS; `lex` ohne `-O`),
  mit **ausgelieferter** `libc.a` gebaut (nicht die Original-libc).
* **B-**: wie B, aber **ohne `-O`** (`bc`, `dc`: `-s`; `lex`: `-DSMALL -s`, siehe `erg.json`) -- Faktor nicht mit `-O`-Programmen vergleichbar, nicht in den Statistiken von B.
* **Nicht verglichen** (kein V7-Text oder kein PDP-11-Gegenstueck): `ps pstat hex convert mt stty` (Rekonstruktionen), `tar` (System-III-Text), `adb` (Z8000-Disassembler statt PDP-11),
  `as` (kein V7), `c0 c1 c2 cpp cc ld` (stark umgearbeitet, nur Richtwert unten), `mount umount sync init getty`, `format fsck lpd lpr uname` (kein PDP-11-Gegenstueck im Baum), `diffh`/`diff3`/`makekey` verglichen mit `usr/lib/`.

Richtwert (kein V7-Text, nur zur Einordnung, gemessen): `c0` 23614 / 20736 = 1,14; `c1` 30176 / 30592 = 0,99; `c2` 16976 / 10176 = 1,67 (starke Umarbeitung, Z8000-Befehlstabelle); `cpp` 13202 / 11072 = 1,19;
`ld` 9686 / 9664 = 1,00; `cc` 5902 / 5568 = 1,06; `ps` 6618 / 6976 = 0,95; `pstat` 5830 / 6208 = 0,94; `adb` 21568 / 21376 = 1,01.

## 4. Tabelle (Bytes)

Gruppe A = Original, V7 unveraendert; A* = Original mit Abweichungen; B = Ergaenzung (ausgelieferte libc); B- = Ergaenzung ohne `-O`.

| Programm | Gr. | PDP text | PDP data | Z8000 text | Z8000 data | f text | f data |
|----------|-----|---------:|---------:|-----------:|-----------:|-------:|-------:|
| echo | A | 1600 | 184 | 1986 | 166 | 1.24 | 0.90 |
| pwd | A | 2816 | 356 | 3134 | 310 | 1.11 | 0.87 |
| rmdir | A | 3200 | 562 | 3630 | 514 | 1.13 | 0.91 |
| mkdir | A | 3264 | 430 | 3562 | 372 | 1.09 | 0.87 |
| chmod | A | 2944 | 404 | 3326 | 368 | 1.13 | 0.91 |
| kill | A | 2496 | 966 | 2850 | 942 | 1.14 | 0.98 |
| cp | A | 2816 | 436 | 3188 | 388 | 1.13 | 0.89 |
| ln | A | 2880 | 1042 | 3304 | 1010 | 1.15 | 0.97 |
| wc | A | 3520 | 342 | 3836 | 296 | 1.09 | 0.87 |
| cmp | A | 3776 | 532 | 4154 | 486 | 1.10 | 0.91 |
| od | A | 5440 | 364 | 5218 | 318 | 0.96 | 0.87 |
| who | A | 5824 | 508 | 6198 | 448 | 1.06 | 0.88 |
| mv | A | 5248 | 1198 | 5690 | 1130 | 1.08 | 0.94 |
| rm | A | 4224 | 558 | 5226 | 540 | 1.24 | 0.97 |
| chown | A | 3904 | 1180 | 4386 | 1120 | 1.12 | 0.95 |
| dd | A | 4928 | 2048 | 5284 | 1996 | 1.07 | 0.97 |
| passwd | A | 6784 | 1654 | 7546 | 1578 | 1.11 | 0.95 |
| pr | A | 7360 | 570 | 7796 | 498 | 1.06 | 0.87 |
| ar | A | 7872 | 1956 | 8148 | 1886 | 1.04 | 0.96 |
| cat | A | 3392 | 340 | 3782 | 290 | 1.11 | 0.85 |
| ls | A | 7296 | 760 | 7540 | 704 | 1.03 | 0.93 |
| date | A | 5056 | 638 | 5144 | 614 | 1.02 | 0.96 |
| strip | A* | 3392 | 476 | 3602 | 412 | 1.06 | 0.87 |
| nm | A* | 5504 | 484 | 5574 | 438 | 1.01 | 0.90 |
| size | A* | 3328 | 382 | 3714 | 334 | 1.12 | 0.87 |
| df | A* | 2944 | 416 | 3170 | 376 | 1.08 | 0.90 |
| ed | A* | 10752 | 306 | 11222 | 234 | 1.04 | 0.76 |
| sh | A* | 15680 | 1614 | 16746 | 1534 | 1.07 | 0.95 |
| login | A* | 7616 | 1550 | 8468 | 1436 | 1.11 | 0.93 |
| dcheck | A* | 3776 | 464 | 4074 | 424 | 1.08 | 0.91 |
| icheck | A* | 6080 | 812 | 5758 | 768 | 0.95 | 0.95 |
| ncheck | A* | 4352 | 452 | 4650 | 412 | 1.07 | 0.91 |
| basename | B | 1600 | 184 | 1972 | 166 | 1.23 | 0.90 |
| cal | B | 3136 | 530 | 4898 | 538 | 1.56 | 1.02 |
| cb | B | 4992 | 414 | 7158 | 416 | 1.43 | 1.00 |
| checkeq | B | 3776 | 582 | 5546 | 564 | 1.47 | 0.97 |
| chgrp | B | 3904 | 1176 | 5708 | 1144 | 1.46 | 0.97 |
| col | B | 4288 | 346 | 6438 | 348 | 1.50 | 1.01 |
| comm | B | 3904 | 378 | 5674 | 360 | 1.45 | 0.95 |
| crypt | B | 4544 | 388 | 6088 | 356 | 1.34 | 0.92 |
| deroff | B | 8320 | 422 | 11532 | 428 | 1.39 | 1.01 |
| diff | B | 8576 | 628 | 10582 | 578 | 1.23 | 0.92 |
| diff3 | B | 5952 | 454 | 7660 | 436 | 1.29 | 0.96 |
| diffh | B | 5248 | 644 | 6916 | 620 | 1.32 | 0.96 |
| du | B | 3584 | 468 | 5306 | 446 | 1.48 | 0.95 |
| egrep | B | 7616 | 1472 | 9820 | 1454 | 1.29 | 0.99 |
| expr | B | 6912 | 1764 | 8832 | 1780 | 1.28 | 1.01 |
| fgrep | B | 4864 | 448 | 6738 | 564 | 1.39 | 1.26 |
| file | B | 5248 | 1078 | 7398 | 1054 | 1.41 | 0.98 |
| find | B | 9792 | 1164 | 10508 | 1100 | 1.07 | 0.95 |
| grep | B | 5440 | 642 | 7044 | 624 | 1.29 | 0.97 |
| join | B | 5440 | 414 | 7088 | 396 | 1.30 | 0.96 |
| look | B | 4544 | 482 | 5774 | 464 | 1.27 | 0.96 |
| m4 | B | 11072 | 2354 | 13162 | 2312 | 1.19 | 0.98 |
| makekey | B | 1216 | 854 | 1324 | 842 | 1.09 | 0.99 |
| mesg | B | 2816 | 368 | 4530 | 348 | 1.61 | 0.95 |
| newgrp | B | 5888 | 1996 | 7884 | 1964 | 1.34 | 0.98 |
| nice | B | 3456 | 1004 | 5194 | 998 | 1.50 | 0.99 |
| quot | B | 8960 | 726 | 10006 | 748 | 1.12 | 1.03 |
| ranlib | B | 5504 | 508 | 6814 | 468 | 1.24 | 0.92 |
| rev | B | 3136 | 310 | 4844 | 292 | 1.54 | 0.94 |
| sed | B | 11520 | 1340 | 14792 | 1322 | 1.28 | 0.99 |
| sleep | B | 2752 | 292 | 4368 | 294 | 1.59 | 1.01 |
| sort | B | 7744 | 1660 | 10206 | 1626 | 1.32 | 0.98 |
| split | B | 3520 | 340 | 5284 | 322 | 1.50 | 0.95 |
| su | B | 5376 | 1246 | 7378 | 1214 | 1.37 | 0.97 |
| sum | B | 3456 | 348 | 4922 | 330 | 1.42 | 0.95 |
| tabs | B | 2432 | 322 | 2986 | 304 | 1.23 | 0.94 |
| tail | B | 1792 | 88 | 1692 | 58 | 0.94 | 0.66 |
| tee | B | 1216 | 114 | 1158 | 66 | 0.95 | 0.58 |
| test | B | 2688 | 172 | 2712 | 146 | 1.01 | 0.85 |
| time | B | 4224 | 1100 | 5532 | 1086 | 1.31 | 0.99 |
| touch | B | 2688 | 346 | 4314 | 322 | 1.60 | 0.93 |
| tr | B | 2432 | 200 | 2970 | 176 | 1.22 | 0.88 |
| tsort | B | 7040 | 716 | 8080 | 730 | 1.15 | 1.02 |
| tty | B | 2688 | 306 | 4406 | 292 | 1.64 | 0.95 |
| uniq | B | 3776 | 460 | 5576 | 442 | 1.48 | 0.96 |
| update | B | 576 | 42 | 486 | 30 | 0.84 | 0.71 |
| wall | B | 4096 | 408 | 5834 | 384 | 1.42 | 0.94 |
| write | B | 4800 | 654 | 6578 | 606 | 1.37 | 0.93 |
| yacc | B | 19904 | 4348 | 24214 | 4324 | 1.22 | 0.99 |
| yes | B | 2240 | 266 | 3898 | 274 | 1.74 | 1.03 |
| vmake | B | 16512 | 3772 | 18672 | 3718 | 1.13 | 0.99 |
| bc | B- | 7936 | 5084 | 11442 | 5068 | 1.44 | 1.00 |
| dc | B- | 21504 | 1462 | 31728 | 1430 | 1.48 | 0.98 |
| lex | B- | 21824 | 6960 | 29486 | 6970 | 1.35 | 1.00 |

Kennzahlen (gemessen/abgeleitet aus der Tabelle):

| Menge | n | f text min | Median | Mittel | max |
|-------|--:|-----------:|-------:|-------:|----:|
| A (unveraendert) | 22 | 0,96 | 1,11 | 1,10 | 1,24 |
| A + A* | 32 | 0,95 | 1,09 | 1,09 | 1,24 |
| A + A*, PDP-11-Text >= 5000 B | 13 | 0,95 | 1,04 | 1,05 (summiert) | 1,11 |
| B (ausgelieferte libc) | 51 | 0,84 | 1,32 | 1,33 | 1,74 |
| B, abzueglich 1350 B (Annahme), PDP-11-Text >= 5000 B | 20 | 0,94 | 1,07 | -- | 1,22 |

## 5. Einflussgroessen

* **libc (wichtigster Effekt, gemessen).**  Dasselbe V7-Programm hat auf MUTOS je nach libc anderen Text: `doc/userspace/cmd_a1.md` misst fuer `pwd`/`rmdir`/`mkdir` 4486/4976/4908 B Text mit der
  ausgelieferten `libc.a` gegen 3134/3630/3562 B mit der Original-libc (`libc_alt`), also **+1346 bis +1352 B**; `echo` dagegen -18 B.  Die Original-Programme (A) sind mit der Original-libc gelinkt, die
  Ergaenzungen (B) mit der ausgelieferten.  Das erklaert, warum B im Median um etwa 0,2 bis 0,3 hoeher liegt, besonders bei kleinen Programmen (`yes` 1,74, `tty` 1,64, `sleep` 1,59 -- alle fast nur libc);
  Programme ohne stdio/`exit`-Aufraeumen (`tee`, `tail`, `test`, `update`) zeigen keinen Zuschlag (Faktor 0,84 bis 1,01).  Was in der ausgelieferten libc die 1,3 bis 1,7 KB ausmacht, ist hier
  **nicht untersucht** (offen).  Ob die ausgelieferte oder die Original-libc fuer neue Programme massgeblich ist, haengt vom Bau ab (Plan 47: eigene `mutos-plus/userspace/libc/`).
* **Kleine Programme sind libc-dominiert**: minimale Vergleichsprogramme sind `echo` (PDP-11 1600 B, Z8000 1986 B: 1,24) und `basename` (1600 / 1972: 1,23) -- beide fast nur libc (stdio-Kern, `exit`, `fputs`); der feste
  Anteil ist auf dem Z8000 um etwa 400 B (Faktor 1,24) groesser.  `true`/`false` sind auf der PDP-11 leere Dateien (Shell-Skripte), nicht vergleichbar.
* **Eigencode**: die grossen Programme zeigen den Eigencode-Faktor: `ed` 1,04, `sh` 1,07, `ls` 1,03, `ar` 1,04, `date` 1,02, `login` 1,11 (alle Gruppe A), `make` 1,13, `yacc` 1,22, `m4` 1,19 (Gruppe B, enthalten noch den Zuschlag).
  Fuer grosse Programme gilt also (abgeleitet) **Z8000-Eigencode ist 0 bis 15 % groesser**, im Mittel rund 5 bis 8 %.  Gemessen ist die Streuung je Programm; warum der Z8000-Code dichter ist als erwartet
  (Annahme der Ursache: mehr Register, kurze Befehlsformen; nicht untersucht), ist **Annahme**.
* **`-O`**: B- ohne `-O` (`bc` 1,44, `dc` 1,48, `lex` 1,35) liegt hoeher als vergleichbare `-O`-Programme; Unterschiede der PDP-11-Binaerdateien (V7 baut fast alles mit `-O`) hier nicht gegengeprueft.
* **Gleitkomma**: keines der verglichenen Programme enthaelt nennenswerten Gleitkommacode (PDP-11 `-f` nicht gesetzt); ob Z8000-Gleitkomma (Software, kein FPU-Befehl) groesseren Text erzeugt, ist **nicht gemessen**.
  `bc`/`dc` benutzen kein Gleitkomma.  ex/vi braucht keines, INGRES 6.3 laut READ_ME schon (Gleitkomma-Hardware gefordert) -- dort bleibt der Faktor unsicher.
* **gestrippt**: alle verglichenen Binaerdateien sind gestrippt (`syms` 0); der Text ist davon unabhaengig.
* **Daten und BSS**: Daten Z8000 / PDP-11 (Programme mit PDP-11-Daten >= 300 B): Median Gruppe A 0,91 (0,76 bis 0,98), B 0,97 (0,92 bis 1,26, Ausreisser `fgrep`).  BSS ist meist gleich; wo sie abweicht, liegt es an Tabellen (`yacc`, `egrep`, `fgrep`, `sed`), nicht am Compiler.
* **c2-Stand**: die Originale wurden mit einem anderen (verlorenen) c2 gebaut als dem ausgelieferten (`doc/userspace/README.md`, c2-Gegenprobe); die Regeln aendern die Textgroesse nur um wenige Bytes
  je Programm (README Punkt 3: `sh` ohne Regeln laengengleich, `init` 29 Stellen) -- fuer den Faktor vernachlaessigt (*Annahme*).
* **Rundung PDP-11**: Text auf 64 B aufgerundet (siehe 2), Faktor der Programme unter 3 KB bis etwa 2 % zu klein; das gilt in beide Richtungen nur fuer den Nenner.

## 6. Grenzen der Messung

* Stichprobe sind Dienstprogramme (PDP-11-Text 0,6 bis 22 KB); kein Programm in der Groesse von ex/vi (64 KB) ist verglichen: die grossen PDP-11-Programme der Tape (`awk` 30400 B, `nroff` 32832 B, `tbl` 24832 B, `lint1` 38336 B)
  gibt es auf MUTOS nicht gebaut.  Der Faktor ist daher von etwa 22 KB (`yacc` 19904, `dc` 21504, `lex` 21824) aus **extrapoliert**.
* Der Eigencode-Faktor der grossen Programme (1,02 bis 1,11 in A) beruht auf 13 Programmen, nur `ed`/`sh` haben mehr als 10 KB.
* Die B-Werte enthalten den libc-Zuschlag; sein Abzug (1350 B) ist eine Annahme aus nur drei Programmen (`pwd`, `rmdir`, `mkdir`).

## 7. Folgerung fuer ex/vi und INGRES

**ex/vi.**  Die 2.9BSD-Schrift `ovpap` gibt fuer `ex` (Version 2.x, nicht 2.13) an: "As normally loaded for an 11/70, this version of the editor uses 64000 bytes of text space.
The additional 5K bytes is taken up by interface code to handle the overlays" und die Summe `15104+(15808,14784,13696,9152)+2946+7294 = 25344b (68544 total text)`.  Als Basis wird hier -- wie im Auftrag -- 64 000 B angesetzt
(2.13 selbst nicht gemessen, kein Binaerabbild).  Hochrechnung (*abgeleitet*, Annahme: ex/vi verhaelt sich wie grosse Programme der Stichprobe):

| Faktor | Herleitung | Text auf MUTOS | in 64 KB (65 536 B)? |
|-------:|------------|---------------:|:--------------------:|
| 1,024 | Grenze | 65 536 | gerade |
| 1,04 | Median der grossen A-Programme (n = 13) | 66 600 | nein, 1 KB zu viel |
| 1,07 | Median B, ohne Zuschlag, P >= 5000 B | 68 500 | nein, 3 KB zu viel |
| 1,09 | Median aller A/A* (n = 32) | 69 800 | nein |
| 1,11 | Maximum der grossen A | 71 000 | nein |
| 1,22 | Maximum B bereinigt | 78 000 | nein, 12 KB zu viel |
| 1,32 | Median B roh (mit libc-Zuschlag) | 84 500 | nein |
| 0,95 | Minimum A | 60 800 | ja |

* **Urteil (Annahme):** `ex`/`vi` 2.13 passt mit grosser Wahrscheinlichkeit **nicht** in 64 KB Text auf MUTOS; erwartet werden 66 bis 72 KB (also 1 bis 8 KB zu viel).  Nur die Programme am unteren Rand der Stichprobe
  (`od` 0,96, `icheck` 0,95, `nm` 1,01, `date` 1,02; 4 von 13) lagen bei oder unter 1,024.  Der Fehlbetrag ist klein genug, dass **Verkleinerung** (weniger Befehle/Optionen im Bau, `ovmakefile`-Teilmengen, eigene
  schlankere libc-Teile statt der ausgelieferten, Handoptimierung) reichen duerfte; Overlays (mmu_studie 5.5) waeren der sichere Weg.  Dagegen haengt das 64-KB-Datensegment (vom Text getrennt) nicht daran: Daten fallen
  um etwa 5 % kleiner aus.
* Zur Gegenprobe taugt nur der **Bau von `ex` 2.13 im Gast** (mmu_studie 5.6: geht bis zum Binden): damit steht der Wert fest; dieses Dokument ersetzt ihn nicht.
* Das Fehlen von Z8001-Segmentierung: ein Z8001-Programm koennte Text ueber 64 KB liegen haben (segmentiert); MUTOS-`cc` erzeugt das nicht -- siehe mmu_studie 5.3 bis 5.5.

**INGRES 6.3.**  Nicht messbar (*offen*): im 2.9BSD-/2.11BSD-Baum liegen nur Quellen, `usr/ingres/bin` enthaelt nur `READ_ME`; die READ_ME nennt keine Prozessgroessen (nur: "we no longer fit into a single process,
even in a six process system", getrenntes I/D und Gleitkomma-Hardware noetig).  Ohne PDP-11-Prozessgroessen ist kein Faktor anwendbar.  Hinweis: jeder INGRES-Prozess ist ein eigenes Programm mit eigenen 64 + 64 KB, der Faktor
wirkt je Prozess; Gleitkommatext (Software-FP auf dem Z8000) macht den Faktor hier unsicherer als bei ex/vi.

## 8. Offene Punkte

1. `ex` 2.13 im Gast bis zum Binden uebersetzen und die echte Textgroesse ablesen (kein Gastlauf in diesem Auftrag).
2. libc-Zuschlag von 1,3 bis 1,7 KB (ausgelieferte gegen Original-libc) aufschluesseln: welche Glieder ziehen `exit`/stdio/`doprnt` nach?
3. Grosse Programme der Stichprobe erweitern (`awk`, `tbl`, `nroff`, `lint`: PDP-11 24 bis 38 KB) durch Bau im Gast, damit der Faktor nicht aus 30 KB extrapoliert wird.
4. Gleitkomma-Text (Z8000-Software-FP) gegen PDP-11-FPU messen.
5. Gegenprobe der Annahme, dass die V7-Binaerdateien des Baums aus dem Quelltext in `original/unix-v7/` stammen (Stichprobe `cat`, `wc`: Textgroesse aus `cc -O` auf einer PDP-11-Emulation).
6. INGRES-Prozessgroessen auf der PDP-11 (nur ueber einen Bau/Laufprotokoll zu bekommen).

## 9. Nachbau der Messung (Befehle)

Alles auf dem Host, kein Gast.  Arbeitsverzeichnis `S=/tmp/claude-1000/s/711830948640/scratchpad` (beliebiges neues Verzeichnis).

    mkdir -p $S/v7bin/x && cd $S/v7bin
    curl -sLO https://www.tuhs.org/Archive/Distributions/Research/Henry_Spencer_v7/v7.tar.gz
    sha256sum v7.tar.gz                    # e0fd7bdd...a69a07e
    tar -xzf v7.tar.gz -C x --no-same-owner --no-same-permissions --exclude='dev/*'
    # PDP-11-Koepfe (little endian, 8 Worte); nie etwas aus x/ ausfuehren
    python3 -I - x/bin <<'EOF'
    import struct,sys,os
    for n in sorted(os.listdir(sys.argv[1])):
        p=os.path.join(sys.argv[1],n); b=open(p,'rb').read(16)
        if len(b)==16:
            m,t,d,bs,sy,en,_,fl=struct.unpack('<8H',b)
            if m in (0o407,0o410,0o411): print(n,oct(m),t,d,bs)
    EOF
    # MUTOS-Ergaenzungen (big endian), im Repository
    cd /home/olliy/projects/mutos8k-plus
    for f in userspace/ergaenzung/*/work/bau/*.bin; do python3 -I -c 'import struct,sys;m,t,d,b=struct.unpack(">4H",open(sys.argv[1],"rb").read(8));print(sys.argv[1],hex(m),t,d,b)' $f; done
    # MUTOS-Originale: Dateien aus dem Abbild holen (Zielordner muss leer sein), dann Koepfe wie oben
    cd ../a5120emu && tools/dev.sh tool k1520disktool get /home/olliy/projects/mutos8k-plus/disks/original/a5120_mutos8000_root.td0 'bin/*' --to $S/mut/root
    # (ebenso m8k2_cmd, m8k_cmd, m8k_bin, cc1, cc2, m8k_usr; einzelne Dateien bei unlesbaren Bloecken: bin/NAME statt 'bin/*')
    # Quelle und Flags der Ergaenzungen
    jq -c '[.quelle,.flags]' userspace/ergaenzung/NAME/erg.json

Die Auswertung (Paarbildung, Median, Ausgleichsgerade `numpy.polyfit`) liegt nur im Scratchpad (`tools/final.py`, nicht im Repository); sie benutzt genau die obigen Kopfwerte.
