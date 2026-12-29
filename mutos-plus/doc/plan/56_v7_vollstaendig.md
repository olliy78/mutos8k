# Plan 56: Restliche V7-Programme und das V7-Addenda-Band

Stand 2026-12-07, Branch `mutos-plus` (Plan 47).  Fortsetzung von Plan 45 (V7-Ergaenzungen) mit demselben Rahmen (`tools/userspace/erg.py`,
`doc/userspace/erg_e0.md`: Gastbau mit dem Original-`cc`, Gasttest gegen eine Erwartung, eingecheckter Build `fertig/`).  Quellen nur aus V7
und dem V7-Addenda-Band (`original/v7addenda/`, Bell Laboratories 12/1980), nichts aus System III.

## 1. Ausgangslage (gemessen 2026-12-07)

* `original/unix-v7/usr/src/cmd`: 158 Eintraege.  Auf `mutos-plus` vorhanden: MUTOS-Originale (Plan 44) und 39 Ergaenzungen (Plan 45).
  Es fehlen 69 Eintraege, davon sind `cmake`, `makeall`, `mip`, `prep.h`, `in`, `standalone` keine Programme bzw. PDP-Bauhilfen.
* Bibliotheken: auf der `usr`-Diskette nur `libc.a`; es fehlen `libm`, `libmp`, `libdbm`, `libplot`, `libF77`, `libI77` (`libfpsim` ist PDP-11).
* Addenda-Band (`original/v7addenda/README`): `fsck`, `lpr`/`lpd`, `awk` (neu), `fgrep.c` (neu), `malloc.c` (Fehlerbehebung), `tmac.r`,
  `f77`, `c2`, Bandtreiber, `lp.c`, Fehlerhinweise (u. a. `sed0.c`: `continue` nach `case '\0'` in `compile()` streichen).
* Kernel: `physio()` nimmt hoechstens 16 x 256 = 4096 Byte je Aufruf (`mutos-plus/kernel/c/bio.c`); Rohzugriffe groesserer Programme muessen das beachten.

## 2. Einteilung

| Gruppe | Programme | Bemerkung |
|---|---|---|
| **A1 Addenda** | `fsck`, `lpr`, `lpd`; danach `fgrep` (neue Fassung), `sed`-Fehlerbehebung, `tmac.r`, `malloc.c` (libc) | hoechster Nutzen |
| **A2 klein, portabel** | `su` `newgrp` `chgrp` `wall` `write` `update` `makekey` `crypt` `col` `deroff` `tabs` `cb` `diff3` `random` `checkeq` `ptx` `calendar` `quot` | je Gasttest |
| **A3 mit Kernel/Uhr** | `cron`, `at`/`atrun` (Uhr: Plan 50), `ac`/`accton`/`sa` (Abrechnung im Kernel?), `dmesg` (Meldungspuffer?), `mail` | erst pruefen, ob der Kernel es traegt |
| **A4 libm und Folge** | `libm` (V7 `usr/src/libm`), dann `units`, `bas` | `libm` als Archiv im Gast, Ablage wie `libl.a`.  **2026-12-16: `libm.a` gebaut** (Plan 64 U6, `mutos-plus/userspace/libm`, `tools/plus/libm.py`); frei sind damit `units`, `bas`, `random` (brauchen nur noch Quellen/Bau), `dc`/`bc` mit Bruechen; `awk` braucht `libm` + `printf %g` (richtig bis 79 Stellen) |
| **A5 gross** | `awk` (Addenda), `tbl`, `neqn`, `spell`, `prep`, `ratfor`, `struct`, `prof`, `lint` | Groessenprobe (64 KB je Prozess, vgl. `yacc` SMALL) |
| **A6 Spiele** | `arithmetic` `backgammon` `fish` `fortune` `hangman` `quiz` `wump`, Skript `words` | Daten (`fortunes`, `quiz.k`, `/usr/dict/words`) brauchen Platz |
| **A7 Datensicherung** | `dump`, `dumpdir`, `restor` | Band ueber `mt`/Kernel-Bandtreiber |
| entfaellt | `pcc`, `f77` (PDP-11-Code), `factor`/`primes` (PDP-Assembler), `iostat`, `tp`, `arcv`, `tc`, `tk`, `vpr`, `plot`, `graph`, `spline`, `standalone`, `osh` (`uucp`/`cu`: gebaut mit Plan 65 L5, Diskette `v7erg4`) | an PDP-11 oder fremde Geraete gebunden |

## 3. Vorgehen je Programm

Ordner `userspace/ergaenzung/NAME/` wie Plan 45 (`erg.json`, `test/befehle.sh`, `erwartet.txt`, `herkunft.txt`); Abweichungen vom V7-Text als
Kommentar `Differs from V7` bzw. `Differs from the V7 addenda` in der Quelle und in der Tabelle von `doc/userspace/README.md`.  Neu im Rahmen:
`erg.json` `module` (nur diese `.c` werden uebersetzt, die anderen per `#include` eingebunden, `lpd`), Hilfsprogramme auch aus `etc/` der
`cmd`-Diskette (`mkfs`, `clri`).  Nach gruenem Test `erg.py ablegen NAME`; Disketten `v7erg*` (Plan 45 E6) bzw. eine dritte erhalten die Programme.

## 4. Stand (2026-12-07)

| Programm | Ergebnis | Abweichungen / Bemerkung |
|---|---|---|
| `fsck` | **B**: Prototyp-Dateisystem (`mkfs`), Schaeden mit `clri`, Reparatur bis "unveraendert", `usr`-Diskette roh und als Blockgeraet; 18 716 B | in drei Dateien geteilt (`as`: symbol table overflow), Kopfdateien flach, `MAXDATA` fuer `U8000`, `s_dinfo[0/1]` -> `s_m`/`s_n`, Rohlesen hoechstens 8 Bloecke (Kernel `physio`: 4096 B) |
| `lpr` | **B**: Steuerkarten mit `-#`, Kopie mit `-c`; 9212 B | keine im Quelltext |
| `lpd` | **B**: Auftrag von `lpr` wird abgearbeitet, Warteschlange danach leer; 12 754 B | `<sys/dir.h>` als `<dir.h>`; liegt als `/etc/lpd` (V7-Ausweichpfad von `lpr`), `chrtab.c` mitgelinkt (fehlt im Addenda-makefile) |
| `fgrep` | **B** auf Addenda-Stand (gemeinsame Praefixe, `-y`, weiter nach nicht lesbarer Datei) | keine |
| `sed` | **B** mit der Addenda-Korrektur (`continue` nach `case '\0'` gestrichen) | diese eine |
| `su`, `newgrp`, `chgrp`, `wall`, `write`, `update`, `makekey`, `crypt`, `col`, `deroff`, `cb`, `diff3`, `checkeq` | **B** | keine; `crypt` braucht `makekey` als `/lib/makekey`; `newgrp` ist in der V7-sh eingebaut (`exec /bin/newgrp`) |
| `tabs` | **B** | Verzoegerungen ueber die MUTOS-Felder `sg_nldly`..`sg_vtdly` statt Bits in `sg_flags`; `CR1` -> `sg_crdly = 5` (*Annahme*), `BS1` entfaellt |
| `quot` | **B** | Superblock als ganzer Block gelesen, 64 Inodes je Rohlesen, ein `long`-Ausdruck geteilt (`c1`: Register overflow) |
| `random` | **blockiert** | siehe Befund Gleitkomma |

**Befund Gleitkomma (gemessen 2026-12-07):** `c1` stuerzt an jeder Gleitkomma-Konstante mit Bruch/Dezimalpunkt ab ("Fatal error in /usr/lib/c1";
Probe: `y = 2.5` stuerzt, `x*2`, `int`/`float`/`double`-Umwandlungen bauen).  Laeuft ein Programm mit Gleitkommabefehlen, endet es mit Signal 4
(illegal instruction, Exit 132): der Kernel rettet zwar den Zustand eines Rechenzusatzes (EPU, `savfp`/`restfp`, `u_fparea`), emuliert die
Befehle aber nicht, und der Emulator hat keine EPU.  Damit waren `random`, `units`, `bas`, `libm` und alles mit Gleitkomma blockiert, bis entweder
der Emulator eine EPU (Z8070) bekommt oder der Kernel die Befehle emuliert.  Ob die echte A5120.16 eine EPU hatte: *offen*.  **Stand 2026-12-16: aufgehoben** durch die Kernel-Emulation (Plan 64 U3) und `libm` (U6); Rest: `c1`-Absturz an Dezimalkonstanten behoben (Plan 64 U4).

Spiele (A6) zurueckgestellt: ihre Daten liegen unter festen Pfaden (`/usr/games/lib/fortunes`, `/usr/games/quiz.k`, `/usr/dict/words`), die
`usr`-Diskette ist voll; erst mit einer Entscheidung zur Diskettenaufteilung (Plan 49/51).

Disketten: die neuen Programme liegen auf `v7erg3` (`tools/disks/bauangaben_v7erg3.yaml`, 18 Programme).

**Plan 71 E1 (2026-12-29):** Rest von A2, A3, A4, A6 und A7 gebaut: `random` `ptx` `calendar` `cron` `at` `atrun` `mail` `ac` `units` `arithmetic`
`backgammon` `fish` `fortune` `hangman` `quiz` `wump` `words` `dump` `dumpdir` `restor`; auf der Plattenwurzel (`bau_wurzel_platte.liefern_e1`) und der
Diskette v7erg7.  Entfallen: `accton`/`sa` (`acct` ist im Kernel `nosys`), `dmesg` (der Ring `conlog` mit 128 Byte steht nicht in der Export-Tabelle),
`bas` (V7 liefert nur PDP-11-Assembler).  Gastpruefung aller 20 auf EM256 und EM1024.  Nicht geprueft: `cron` ueber Stunden, `ac` mit echten Anmeldungen,
`dump`/`restor` ueber mehrere Baender, v7erg7 im Gast eingehaengt.

**Plan 71 E2 (2026-12-29), A5:** `awk` (Addenda), `tbl`, `neqn`, `prep`, `ratfor`, `struct`, `spell`, `lint`, `prof`; dazu `man` (Plan 55) und `more` (eigenes
Programm).  Nur auf der Plattenwurzel.  `awk`, `structure`, `spell*` und `lint*` sind E811 und gehoeren zur EM1024-Ergaenzung (`/m1`); auf der EM256 fehlen sie.  `prof` zeigt keine
Aufrufzahlen (`cc -p` bindet nicht).  Nicht geprueft: `lint` an grossen Quellen, `tbl` mit `T{ T}` gegen eine unabhaengige Referenz.

## 5. Offene Fragen

*Entscheidung 2026-12-18:* (1) Spoolverzeichnis kommt mit Plan 51 auf die Platte; (2) `/etc/checklist` = Wurzel und Dateneinheiten; (3) Messfrage, vor A3 im Kernel nachsehen.

1. Spoolverzeichnis `/usr/spool/lpd` liegt auf der vollen `usr`-Diskette (8 Bloecke frei): reicht fuer Auftraege mit Namensverweis, nicht fuer `lpr -c`.
   Endgueltige Ablage mit Plan 49/51.
2. `/etc/checklist` fuer `fsck` ohne Argument: Inhalt fuer die MUTOS-Laufwerke festlegen (`/dev/rrk2` Wurzel, ...).
3. Gibt es im MUTOS-Kernel Prozessabrechnung (`acct`) und einen Meldungspuffer (`dmesg`)?  Vor A3 im Kernel nachsehen.
