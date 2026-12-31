# Kernel-Regressionssatz (Plan 60): Bestand und Abdeckung

Stand 2026-12-11, Branch `mutos-plus`.  AP R0 aus `doc/plan/60_kernel_regression.md` §7 (nur Lesen/Messen auf dem Host, kein Gastlauf).
Dieses Dokument wird von den folgenden APs (R1..R7) um Beschreibung, Soll-Aufnahmeprotokoll und Messwerte erweitert.
Aussagen sind *gemessen* (mit Befehl), *abgeleitet* (mit Fundstelle) oder *Annahme*.

## 1. Bestand

### 1.1 Vorhandene Kerneltests

Zaehlung *gemessen* (`rg -c '^def test_' tests/test_plus_*.py`): 27 Dateien `tests/test_plus_*.py` mit zusammen 157 Testfunktionen.
Alle Gasttests tragen die Marke `gast` (Emulator noetig, sonst Skip/Exit 77).  Dauerangaben stammen aus Docstrings und `mutos-plus/doc/cpa.md`,
`mutos-plus/doc/gastbau.md` (dort jeweils mit Datum); "nicht vermerkt" heisst: in Tests und Doku steht keine Einzelmessung.

Boot-Arten (*abgeleitet* aus den Docstrings und den Aufrufen `gast_as.gast_befehle` / `cpa_lauf` / `cpa.lauf_dbg`):

* **U**: UDOS-Bootdiskette ("BOOT MUTOS" von einer Ladediskette, `gast_as.gast_befehle(..., boot_hfe=lade)`, `gastbau.py boot|fixpunkt|alles`).
* **C**: CP/A-Bootdiskette + Lader `M8KBOOT` (`tools/plus/cpa_lauf.py`, `cpa.lauf_dbg`); das ist der Weg, den Plan 60 §2.1 fuer den Differenztest vorsieht.
* **C0**: CP/A-Lauf ohne Start des U8001 (Lader, Z80-Seite, Debugger-Skript) oder rein Host: kein MUTOS-Boot.

| Datei | Inhalt (Kurzfassung) | Boot | Dauer | Kernel |
|---|---|---|---|---|
| `test_plus_cpa.py` | `cpa.py`: Hilfsfunktionen, `probe` | C0 | Gast Sekunden | -- |
| `test_plus_cpa_system.py` | CP/A-System (`cpa_system.pruefen`) | C0 | ~3 Min. (Docstring) | -- |
| `test_plus_cpa_disk.py` | CP/A-Bootdiskette bauen, `kstart` | C0 | ~2 Min. | -- |
| `test_plus_cpa_export.py` | Archiv der Bootdiskette, SHA-1 `@OS.COM` | C0 | ~1 Min. | -- |
| `test_plus_cpa_quelle.py` | `mutoscpa` Quelle ASCII, `build.py --check`, Abbild | C0 | Sekunden | -- |
| `test_plus_cpa_lader.py` | Lader `M8KBOOT` und `M8KCFG` (19 Tests: Quelle, Fehlerpfade, Patchblock, `M8KCFG`-Dialog, Vollbetrieb bis 9000H) | C0 | Sekunden je Test | Original (ein Test mit Plus) |
| `test_plus_cpa_lauf.py` | `cpa_lauf probe` (Plan 47 P1.0 ueber CP/A) | C0 | ~5 Min. | -- |
| `test_plus_cpa_f1.py` | Spurschreiber `FMTTEST` (Formatieren, Z80-Seite) | C0 | nicht vermerkt | -- |
| `test_plus_cpa_lampe.py` | Tastatursperre (Lampenbefehl) beim Plattenfehler: Blockfolge 400, 607, 607, 607 auf `/dev/rrk2`, dann 60 x BEL | C | Wanduhrgrenze 900 s | Original |
| `test_plus_cpa_k3.py` | Einheiten -> Laufwerke, Autostart, `M8KCFG`-Dialog (Plan 54 K3) | C0/C | 1-3 Min. je Lauf | Original |
| `test_plus_cpa_k4.py` | Zeilenparameter Drucker/tty1 (Patchblock 40..46) | C0/C | nicht vermerkt | Original |
| `test_plus_cpa_k5.py` | Konfigurationstabelle bei EB80H, Boot + Arbeitstests lassen EM-Segment 0 unberuehrt, Typ unbekannt abgelehnt | C | `test_bereich_bleibt_unberuehrt` zusammen mit k61: 12:43 Min. (gemessen, `gastbau.md` 14) | Original + Plus |
| `test_plus_cpa_io.py` | `mutoscpa`: Quelle, Stapel, Boot bis `login:`, Tastatur ueber BIOS, Betrieb 200 Tasten unter Last, Plattenwechsel, Drucker | C | je ~2 Min.; `betrieb` ~10 Min. (Docstring) | Original |
| `test_plus_cpa_k61.py` | Blockgrenze je Einheit aus der Tabelle (`rkblks`): Arbeitstests, Block 608 -> `ENXIO`, Typ 1 auf Einheit 3: Block 1440 -> `ENXIO`; Marke im Kernel | C | mit k5: 12:43 Min. | Plus |
| `test_plus_cpa_k62.py` | `mutoscpa` Format 1 (wega_ds80_9x512) und Typ 2 (8x512): alle Bloecke lesen, schreiben, Grenze, falsche Diskette | C | je Lauf 1,5-3 Mrd. Zyklen Frist | Plus |
| `test_plus_cpa_k62b.py` | `umount`, Diskette wechseln, `mount` (F7-Szenario): Format 1/Typ 2/Typ 1 gegeneinander, Schreibfehler | C | nicht vermerkt | Plus |
| `test_plus_cpa_k62c.py` | `smount` verwirft Puffer des Geraets (`binval`): sofortiger Wechsel, verzoegerte Schreibdaten | C | nicht vermerkt | Plus (K6.2c) |
| `test_plus_cpa_k63.py` | Datendiskette 1440 Bloecke als `/mnt`: Dateien bis `ENOSPC`, loeschen, neu fuellen, `umount`, `icheck`/`dcheck`/`ncheck`/`df`; zweiter Boot liest alles zurueck; `mkfs` im Gast | C | 433 s gesamt, Gastlaeufe 141/87/85 s (gemessen 2026-12-08, `cpa.md` §10) | Plus |
| `test_plus_cpa_k64.py` | V7-Dateisystemwerkzeuge auf 1440 Bloecken: `icheck -s` auf beschaedigter Freiliste, alle 456 Inodes belegt (`Out of inodes`), `fsck` auf am Host beschaedigter Kopie, Tabellengrenzen (1200/11400 Inodes), `mkfs` mit Prototyp, `clri` | C | nicht vermerkt (Gruppe k62..k64: 2961 s, `cpa.md` 632) | Plus |
| `test_plus_cpa_k65.py` | Wurzel + Swap auf Typ-3-Platte (Dateisystem 1026 Bloecke, Swap 414 dahinter): Lader lehnt Original-/K6.2c-Kernel ab; Plus: Arbeitstests, `ps`/`pstat`, **Swap-Lasttest** (n Kinder mit 12 KB, jedes prueft sein Muster), jede Plattenanfrage am Mailbox ueberwacht, zweiter Boot, Typ 1 behaelt `swplo` 250 / `nswap` 244 | C | `test_wurzel_format*` je ~22 Min. bei 6 Laeufen parallel (`gastbau.md` 14, gemessen 2026-12-10); Wanduhrgrenze 2400 s | Plus |
| `test_plus_cpa_k66.py` | Typwahl in `M8KCFG`, Kernelpruefung des Laders (Kennung 023EH), Typ 3 getippt, 720K-Diskette mounten | C0/C | nicht vermerkt | Original + Plus |
| `test_plus_cpa_k8.py` | **Wurzelpruefung (K8)**: kein Kernelstart ohne Wurzel mit Platz fuer Swap; Pruefregeln an Grenzwerten, echte falsche Disketten, Typ 2/3, Autostart; Kernel: `s_fsize = swplo` bootet, `swplo + 1` -> Panic ohne Plattenschreiben | C | Frist 900 s je Lauf | Original + Plus |
| `test_plus_cpa_k9.py` | Typen 1/2/3, gemessene Adressen (`swplo`/`nswap` 8884H/8888H), Kennung des Kernels (K9.3), Swap-Patch des Originals (K9.4), Bootmeldung und `uname` (K9.5) | C | nicht vermerkt (Gruppe k9+k8+k61: 1216 s, `cpa.md` 632) | Original + Plus |
| `test_plus_cpa_acht.py` | 3-Laufwerks-Variante (8"-FM): Systemdiskette, `M8KBOOT`, FM-Diskette als Einheit 3 (jede Datei gleich der MFM-Zwilling), **Wurzel im 8"-Laufwerk mit Arbeitstests b1..b11, pp, pi, pf**, Typ 3 im 8"-Laufwerk abgelehnt | C | nicht vermerkt (Gruppe k65+k66+acht: 1498 s) | Original + Plus |
| `test_plus_cpa_f5.py` | **Formatieren aus MUTOS** (`format /dev/rrkN` -> `ioctl` -> Mailbox Richtung 2): MFM Typ 1/2/3, FM Typ 1/2; `mkfs`, `cp`, `cmp`, Ablehnungen (eingehaengt, Wurzel) | C | nicht vermerkt | Plus (`rkioctl`) |
| `test_plus_cpa_lang.py` | **Langtest ueber CP/A**: Originalkernel, Arbeitstests b1..b11, pp, pi, pf, `bewerten` | C | 156,9 s (gemessen 2026-11-18, `cpa.md` 42); Docstring ~3 Min.; Marke `K1520_PLUS=1` | Original |
| `test_plus_selbstbau.py` | **Selbstbau-Waechter**: 11 Hosttests (Makefile gegen `mutos-plus/kernel/asm`, ASCII, feste Adressen, `bewerten` trennt gut/schlecht, `wakeup` neu) + **Fixpunkt** (`-k lang`: Lauf 1 baut K1, Lauf 2 bootet K1 und baut K2, `cmp` K1 = K2, Arbeitstests) | Host / U | Fixpunkt 1690 s (gemessen, `gastbau.md` 7), Marke `K1520_PLUS=1` | Original -> Plus |

Ganze Suite `tests/test_plus_cpa*.py` in einem Durchgang: 143 bestanden, 1 uebersprungen, 91:09 Min. (gemessen 2026-12-09, `cpa.md` 483).
Fuenf Gruppen parallel: 1216 s / 1498 s / 2961 s (`cpa.md` 632).

Weitere kernelnahe Tests ausserhalb `test_plus_*` (nur Hosttests, kein Boot; *abgeleitet* aus den Dateinamen, hier nicht gelesen): `tests/test_header_layout.py`,
`tests/test_kernel_c2_modell.py`, `tests/test_mutos_gesamtbau.py`, `tests/test_c2x_k.py`.

### 1.2 Die Arbeitstests `gastbau.TESTS`

`tools/plus/gastbau.py` Zeile 199: `TESTS = G.BOOTTEST + [pp, pi, pf]`; `G.BOOTTEST` in `tools/kernel/gesamtbau.py` Zeile 651.  Alle Tests sind **Shellbefehle**
mit Ausgabe nach `/tmp/<name>`, ausgewertet nur durch `bewerten` (Text-Heuristik auf dem Host: Fehlertext `not found|core|cannot|can't|No space|error` ist ein Fehler, leere Ausgabe ist ein Fehler, dazu je Test eine Pruefung).

| Name | Befehl | Pruefung von `bewerten` | Kernelpfad (*abgeleitet*) |
|---|---|---|---|
| b1 | `ls -l /` | `.profile` in der Ausgabe | open/read Verzeichnis, `stat`, `/etc/passwd` lesen |
| b2 | `(ls /etc \| cat)` | Zeile `init` | `pipe`, `fork`, `exec`, `dup` |
| b3 | `(cat t.c \| cat \| cat)` | `return a + 1` | Pipekette mit 3 Gliedern |
| b4 | `cc -c t.c` | Ausgabe muss leer sein | `cc`: `fork`/`exec`/`wait`, `creat`, `unlink`, grosse Prozesse (c0, c1, c2, as) |
| b5 | `ls -l t.o` | Zeile mit `t.o` | `stat` |
| b6 | `date` | nur "nicht leer", kein Fehlertext | `time`/`ftime` |
| b7 | `cat t.c >/tmp/e1; cat /tmp/e1; ls -l /tmp/e1` | `35` und `/tmp/e1` | `creat`, `write`, `read`, `stat` (Groesse 35 Byte) |
| b8 | `cc t2.c; a.out; a.out \| cat` | `summe = 5050` genau zweimal | `cc` + `ld` + Lauf, Pipe |
| b9 | `cc -O -c prf.c; ls -l prf.o` | `1600 ... prf.o` | `cc -O` (c2), Dateigroesse reproduzierbar |
| b10 | `ps` | Zeilen mit `sh` und `ps` | `/dev/mem`, `/dev/kmem`, `/dev/swap`: `open`/`lseek`/`read` |
| b11 | `ls -l /dev/lp; cat t.c >/dev/lp; ...` | `/dev/lp` in der Ausgabe | Druckertreiber `open`/`write`/`close` (Papier fehlt im Emulator: nur "kein Fehler, kein Haengen") |
| pp | `pstat -p` | mindestens 3 belegte Prozesszeilen (`^[0-9A-F]{4}\s+\d`) | Prozesstabelle ueber `/dev/mem` |
| pi | `pstat -i` | nur "nicht leer", kein Fehlertext | Inodetabelle |
| pf | `pstat -f` | nur "nicht leer", kein Fehlertext | Dateitabelle |

Befund (*abgeleitet*): Die Zeichen-Pruefungen sind schwach (b6, pi, pf, b11 pruefen nur Abwesenheit von Fehlertext); kein Test prueft Exitstatus, `errno` oder Rueckgabewert eines Systemaufrufs.
Gelaufen werden sie in: `gastbau.py boot|alles` (Boot U, ~1,5 Min. = 79 s gemessen, `gastbau.md` 6), `cpa_lauf.py boot` (Boot C, `test_plus_cpa_lang.py`), im Fixpunkt (in Lauf 2 mit Kernel K1, `gastbau.md` 7),
bei `k5`, `k61`, `k65` (Plus-Kernel, Teilmenge `ps`/`pstat`), `acht` (Wurzel im 8"-Laufwerk) und `io`.

### 1.3 Einzelwaechter mit eigenem Aufbau und Boot

| Waechter | Datei | Kern der Pruefung | Eigener Boot / Aufbau |
|---|---|---|---|
| K6.5 Swap | `test_plus_cpa_k65.py` | Last ueber Speichergrenze (Kinder mit je 12 KB, `ps`/`pstat` waehrenddessen), Swap-Anfragen am Mailbox innerhalb `swplo..swplo+nswap`, Wurzel bleibt heil, zweiter Boot | Typ-3-Wurzel (`bau_wurzel_wega.py`), CP/A, 1 Boot je Test plus Wiederholung |
| K8 Wurzelpruefung | `test_plus_cpa_k8.py` | siehe 1.1 | je Fall eigener Debugger-Lauf (Frist 900 s), falsche Wurzeldisketten nacheinander |
| F5 Formatieren | `test_plus_cpa_f5.py` | siehe 1.1 | 3-Laufwerks-CP/A, Wurzel Einheit 2, Befehle von der Kommandodiskette als `/usr` |
| Fixpunkt | `gastbau.py fixpunkt` / `test_plus_selbstbau.py -k lang` | K1 = K2 bytegleich nach zwei Selbstbauten im Gast | drei Quelldisketten, Boot mit Original, Boot mit K1 |
| F8/54d `wakeup` | `test_plus_selbstbau.py::test_54d_wakeup_neu_von_vorn` | Host: Quellform von `wakeup()` in `slp.c` (statisch); das Verhalten prueft nur der Swap-Lasttest (k65) | -- |

### 1.4 Programme fuer Tests auf den Disketten

*Gemessen* 2026-12-11 mit `k1520disktool ls` (nur lesend, `tools/dev.sh tool k1520disktool`) auf den Abbildern des Emulatorprojekts
`disks/a5120_16_MUTOS/a5120_mutos8000_<name>_mfm.hfe`; keine Datei unter `disks/` des Repos beschrieben.

| Diskette | Programme |
|---|---|
| `root` (43 Dateien) | `bin/`: cat date login ls sh stty sync; `etc/`: getty init mount umount (dazu Dateien `etc/passwd`, `etc/ttys`, `etc/motd`, `etc/mtab`, `etc/utmp`, `.profile`); `dev/`: console kmem lp lp0 mem null rk0..rk3 rlp rlp0 rrk0..rrk3 swap tty tty1 |
| `cmd` (38 Dateien) | `bin/`: ar cat chmod chown cmp convert cp dd df echo ed hex kill ln ls mkdir mv nm od passwd pr ps pstat pwd rm rmdir size strip wc who; `etc/`: clri dcheck icheck mkfs mknod ncheck |
| `bin` | `adb`, `mt`, `tar` |
| `usr` (28) | `bin/`: as cc ld; `lib/`: c0 c1 c2 cpp crt0.o libc.a mcrt0.o; `include/*` |
| `cc1`, `cc2` | Teile der Werkzeugkette (`c0`, `c1` / `c2`, `cpp`, `nm`, Bibliothek) |
| `nroff` | `nroff` mit `lib/term`, `lib/tmac` |

Fuer die Tests des Plans 60 (*gemessen* gegen die Listen oben):

* **Vorhanden auf den Originaldisketten:** `icheck`, `dcheck`, `ncheck`, `clri`, `mkfs`, `mknod` (alle `cmd:etc/`), `dd`, `df`, `cp`, `cmp`, `ps`, `pstat`, `kill`, `chmod`, `chown`, `ln`, `mv`, `rm`, `mkdir`, `pwd`, `od`, `wc` (`cmd:bin/`), `stty`, `sync`, `date`, `mount`, `umount`, `login`, `getty`, `init`, `sh` (`root`), `cc`, `as`, `ld` (`usr`).
* **Nicht auf den Originaldisketten:**
  * `su`: nicht vorhanden; nur als V7-Ergaenzung `mutos-plus/userspace/ergaenzung/su/fertig/su.bin` (Quelle `original/unix-v7/usr/src/cmd/su.c`).  Ein zweiter Benutzer existiert ohnehin nicht: `etc/passwd` der Wurzeldiskette enthaelt nur `root::0:1::/:` (gemessen, Rest sind Leerzeilen).  Plan 60 §8.2 (zweiter Benutzer ueber `setuid()` im Testprogramm) bleibt damit der einzige Weg.
  * `fsck`: nur `mutos-plus/userspace/ergaenzung/fsck/fertig/fsck.bin` (Plan 45/56); wird in `test_plus_cpa_k64.py` bereits eingespielt.  Auch nicht auf `v7erg1`/`v7erg2` (Liste in `doc/userspace/erg_e6.md`).
  * `sleep`, `nice` (Befehl), `touch`, `tee`, `grep`, `sed`, `find`, `sort`, `tail`, `uname`, `test`, `time`, `tty`: nur als V7-Ergaenzung (`userspace/ergaenzung/*`; `v7erg1`/`v7erg2` tragen laut `erg_e6.md` einen Teil davon); auf den Originaldisketten fehlen sie.
* Kernelnahe Testprogramme in C (Plan 60 §2.3) sind **neu zu bauen**: die vorhandenen C-Programme in den Tests (`K65_C`, `K64_C`, `K63_C`, `PROBE_C`, `SWL_C`, `SWV_C`) stehen als Python-Zeichenketten in den Testdateien und werden je Lauf im Gast mit `cc` uebersetzt (nicht vorgebaut).
* Bereitstellung im Gast: `gastbau.testdateien` legt `t.c`, `t2.c`, `prf.c`, die Kernelheader sowie `ps`, `pstat` (aus `cmd:bin/`) auf `/mnt` (`_cmd_programme` per `disktool get`); weitere Programme (`cmp`, `fsck`, `mkfs`, `icheck` ...) holen `k63`/`k64`/`acht` je selbst.

## 2. Abdeckung

### 2.1 Systemaufruftabelle (`mutos-plus/kernel/conf/sysent.c`)

*Gemessen* 2026-12-11 (Python-Zaehlung der Zeilen von `struct sysent sysent[64]`):

* **64 Zeilen**, davon **15 `nosys`**, **3 `nullsys`** (Nr. 0, 38, 39), **46 Zeilen mit eigenem Handler**.
* `nosys`-Nummern: 31, 32, 40, 45, 49, 50, 51, 52, 53, 55, 56, 57, 58, 62, 63.
* Der Plan nennt "18 `nosys`": das trifft nur zu, wenn man `nullsys` mitzaehlt (15 + 3 = 18, beide ohne Wirkung).  Strenggenommen sind es 15 `nosys`; siehe §3.
* Die Spalte "Argumente" ist die Zahl aus der Tabelle; `nrarg` ist ueberall 0.  Der Kopfkommentar der Datei sagt, 6 Zeilen (31, 32, 51, 52, 53, 56) seien gegenueber V7 (58 von 64) `nosys`.  Der Vergleich mit der V7-Tabelle ist hier nicht Gegenstand.

### 2.2 Grenzwerte (`mutos-plus/kernel/h/param.h`)

*Gemessen* (Quelle gelesen, 2026-12-11); die `param.h`-Kopfzeilen nennen als im Kernel *gemessen* NOFILE, BSIZE, NINODE, NFILE, NBUF, NMOUNT, NPROC, MAXUPRC, NCALL, NSIG, HZ, PZERO.

| Name | Wert | Plan 60 nennt | Anmerkung |
|---|---|---|---|
| NPROC | 30 | 30 | Prozesstabelle A11C..A464 |
| MAXUPRC | 15 | 15 | Prozesse je Benutzer; `fork` vergleicht mit 15 |
| NOFILE | 20 | 20 | offene Dateien je Prozess |
| NFILE | 50 | 50 | Dateitabelle |
| NINODE | 50 | 50 | Inodetabelle im Kern |
| NBUF | 20 | 20 | Puffercache |
| NMOUNT | 5 | 5 | einhaengbare Dateisysteme (Wurzel zaehlt mit, *abgeleitet* aus V7: `mount[NMOUNT]`) |
| NCALL | 9 | 9 | Callout-Eintraege (6 Byte je Eintrag) |
| NSIG | 17 | 17 | Signale 1..16 nutzbar (Bits in einem Wort); definiert sind SIGHUP 1 .. SIGTRM 15 |
| HZ | 50 | 50 | Takt |
| (nicht im Plan) NCARGS | 5120 | -- | Zeichen der `exec`-Argumentliste, laut Kommentar *geraten* |
| (nicht im Plan) MAXMEM | 64 | -- | KB je Prozess, laut Kommentar *geraten* |
| (nicht im Plan) BSIZE / DIRSIZ | 512 / 14 | -- | Block / Namenslaenge |
| (nicht im Plan) NICINOD / NICFREE | 100 / 50 | -- | Inode- und Freiblockliste im Superblock |
| (nicht im Plan) MAPSIZ | NPROC/2 = 15 | -- | Karten haben 16 Eintraege (core- und swapmap) |

Alle zehn Werte des Plans stimmen.  `NINDIR` = 128 (BSIZE/4): einfach indirekt 128 Bloecke, doppelt 128 x 128 (*abgeleitet*, V7-Layout).

### 2.3 Abdeckungsmatrix: Systemaufruf x vorhandener Test

Schluessel (*abgeleitet*, `strace` o. ae. steht nicht zur Verfuegung; Grundlage: Aufrufe in den C-Quellen von `userspace/*` und in den eingebetteten C-Programmen der Tests):

* **G** = gezielt: ein Testprogramm ruft den Aufruf selbst auf und gibt Rueckgabewert/`errno` aus oder der Host prueft die Wirkung.
* **W** = mit Wirkungspruefung durch die Arbeitstests: ein Befehl ruft ihn auf und `bewerten` prueft eine Folge (z. B. Dateigroesse, Pipe-Ausgabe).
* **L** = laeuft nur mit: das Programm, das in Boot oder Arbeitstests gestartet wird, enthaelt den Aufruf, geprueft wird nur "kein Fehlertext / kein Haenger"; ob der Pfad durchlaufen wird, ist nicht gemessen.
* **-** = ungetestet: kein in einem Test gestartetes Programm enthaelt den Aufruf (oder nur auf Pfaden, die kein Test erreicht).

Die Programme im Boot sind `init`, `getty`, `login`, `sh` (alle Tests laufen unter Boot bis `login:` und Anmeldung als root, *abgeleitet* aus `cpa_lauf.boot`).
Zeilen mit **-** sind die Luecken, die Plan 60 zu schliessen hat.

| Nr | Aufruf | Arg. | Test (Kurz) | Stufe |
|---|---|---|---|---|
| 1 | exit | 1 | G: `k65` (Kinder `exit(0/1)`, Elternteil zaehlt Status); W: alle Befehle | G |
| 2 | fork | 0 | G: `k65` (Fehlschlag wird gemeldet, `SWL_C`); W: b2/b3/b4/b8 (Shell) | G |
| 3 | read | 3 | G: `k61`, `k62`, `k63`, `k65` (`errno`, Muster gegen Hostabbild) | G |
| 4 | write | 3 | G: `k62`, `k63`, `k65`; W: b7 | G |
| 5 | open | 2 | G: `k61..k65` (`errno` bei Fehlschlag); W: b1, b10 | G |
| 6 | close | 1 | G: `k62b`, `k62c`, `k63`, `k64`, `k65` | G |
| 7 | wait | 0 | G: `k65` (Status je Kind); W: b8 (Shell) | G |
| 8 | creat | 2 | G: `k62c`, `k63`, `k64`, `k65` | G |
| 9 | link | 2 | G: `k64` (viele Eintraege); L: `ln`, `mv`, `ld` | G |
| 10 | unlink | 1 | W: b4/b8 (`cc` loescht Zwischendateien); L: `rm`; Verzeichnisse leeren in `k63` | W |
| 11 | exec | 2 | G: `k65` (`execl`); W: `init`, `cc` (execv) | G |
| 12 | chdir | 1 | L: `sh`, `login`, `ps` | L |
| 13 | time | 0 | L: `date`, `ls -l`, `login`, `init` | L |
| 14 | mknod | 3 | G: `k64` (Inodes belegen); L: `mkdir` | G |
| 15 | chmod | 2 | L: `init` (tty); `chmod` kein Test | L |
| 16 | chown | 3 | L: `init`, `login` (tty); `chown` kein Test | L |
| 17 | break (sbrk) | 1 | L: `sh`, `cc`, `dd`; Wirkung nicht gepruefte Speichermuster | L |
| 18 | stat | 2 | W: b1, b5, b7 (35 Byte), b9 (1600 Byte) | W |
| 19 | seek (lseek) | 4 | G: `k61`, `k62`, `k63`, `k65` (`SWV_C`, Zeigerversatz > 32767: `lseek(long)`) | G |
| 20 | getpid | 0 | L: `sh`, `ed` | L |
| 21 | mount | 3 | G: `k62b`, `k62c` (Rueckgabe/`errno`), Harness mountet `/mnt` in jedem Boot | G |
| 22 | umount | 1 | G: `k62b`, `k62c`, `k63`, `k64` (`EBUSY` nicht gezielt) | G |
| 23 | setuid | 1 | L: `login` | L |
| 24 | getuid | 0 | L: `sh`, `ps`, `mkdir` | L |
| 25 | stime | 2 | - (`date` ohne Argument stellt nicht) | - |
| 26 | ptrace | 4 | - (`adb` nicht in Tests) | - |
| 27 | alarm | 1 | L: `login`, `init` | L |
| 28 | fstat | 2 | L: `cat`, `cp`, `pwd`, `ar`, `ld` | L |
| 29 | pause | 0 | - (nur Shell-Pfad `sleep`/builtin, kein Test erreicht ihn, *Annahme*) | - |
| 30 | utime | 2 | - (`mv`, kein Test) | - |
| 33 | access | 2 | L: `login`, `init`, `rm`, `mkdir` | L |
| 34 | nice | 1 | L: `login` | L |
| 35 | ftime | 1 | L: `date` (b6, ohne Pruefung des Wertes) | L |
| 36 | sync | 0 | L: `sync`, `umount`, `icheck`; W: nach Schreibtests (Host liest das Abbild danach) | W |
| 37 | kill | 2 | - (`kill`-Befehl, kein Test; `init` nur bei Aenderung) | - |
| 41 | dup | 2 | W: b2, b3, b8 (Shell-Pipes)| W |
| 42 | pipe | 0 | G: `k65` (Synchronisation der Kinder); W: b2, b3, b8 | G |
| 43 | times | 1 | - (`sh`-Builtin, kein Test) | - |
| 44 | prof (profil) | 4 | - | - |
| 46 | setgid | 1 | L: `login` | L |
| 47 | getgid | 0 | L: `mkdir` | L |
| 48 | sig (signal) | 2 | L: `sh`, `init`, `login`, `cc`; Zustellung/Standardaktion nicht geprueft | L |
| 54 | ioctl | 3 | G: `f5` (`format` -> `rkioctl`, Verweigerungen); L: `getty`, `stty`, `sh` (gtty) | G |
| 59 | exece | 3 | L: `sh` (jedes Programm startet damit, W: b2..b11) | W |
| 60 | umask | 1 | L: `login`, `ld`, `chmod` | L |
| 61 | chroot | 1 | - | - |

Zaehlung (*gemessen* an dieser Tabelle): G = {1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 14, 19, 21, 22, 42, 54} = **16**; W = {10, 18, 36, 41, 59} = **5**; L = {12, 13, 15, 16, 17, 20, 23, 24, 27, 28, 33, 34, 35, 46, 47, 48, 60} = **17**; ungetestet = {25, 26, 29, 30, 37, 43, 44, 61} = **8**.  16 + 5 + 17 + 8 = 46.

Nicht in der Tabelle, aber abzudecken (Verhalten unter Last/Grenzen, nicht nur Aufrufe):

* **Fehlerpfade jedes Aufrufs** (`errno`): ausser `open`/`mount` auf Geraete in `k61`/`k62b` (`ENXIO`, `EIO`, `ENOSPC` bei `k63`/`k64`) prueft kein Test `EBADF`, `EMFILE`, `ENFILE`, `EAGAIN`, `EACCES`, `EPERM`, `EBUSY`, `EEXIST`, `ENOTDIR`, `EISDIR`, `EINVAL`, `E2BIG`, `ESRCH`, `ECHILD`, `EPIPE`, `EINTR`.
* **Nicht belegte Nummern** (`nosys`, 15 Stueck) und `indir` (0): kein Test ruft sie auf (Erwartung V7: `SIGSYS`, *Annahme*).
* **Signale** (Zustellung, Abfangen, Ignorieren, Standardaktion, `core`): nur indirekt (Shell, `login` `signal`-Aufrufe, Tastatursteuerzeichen in `test_plus_cpa_io.py::test_betrieb_c3_4`: Zeichen `BS`, `^U`, `^Z` am `cat`).
* **Grenzen:** NPROC/MAXUPRC (nur "Kinder bis n" in `k65`, n klein), NOFILE, NFILE, NINODE, NBUF, NMOUNT, NCALL: nicht gezielt; indirekt `ENOSPC` und "Out of inodes" auf Datendisketten (`k63`/`k64`), `ENXIO` an der Blockgrenze (`k61`, `k62`).
* **Dateisystem:** einfach indirekte Bloecke, doppelt indirekte Bloecke (eine Datei mit Doppelindirektblock in `k63`, vom Host geprueft), Verzeichnis > 1 Block (456 Inodes in `k64`), Lochdateien, `rmdir`/Verzeichniszaehler (L: `mkdir`/`rmdir` in `k63`, kein Rueckgabewert geprueft, *abgeleitet*).
* **Prozesse:** `fork` bis NPROC (`EAGAIN`), Waisen an `init`, Zombies, `exec` mit grossen Argumenten (NCARGS 5120), `nice`-Wirkung: nicht getestet.
* **Pipes:** Daten > Pipepuffer, SIGPIPE/`EPIPE`, EOF: nur Ketten kleiner Daten (b2/b3/b8); der Swap-Lasttest (`k65`) nutzt eine Pipe als Sperre (Einzelbytes).
* **Speicher:** Swap (Last ueber die Grenze) und Adressraum der `ps`/`pstat`-Tabellen: abgedeckt durch `k65`; `sbrk` wachsen/schrumpfen mit Muster, Stapelwachstum: nicht getestet.

## 3. Abweichungen vom Plan-Text (nicht still korrigiert)

1. **`nosys`-Zahl:** Plan 60 §3 nennt "64 Eintraege, davon 18 `nosys`".  Gemessen: 64 Zeilen, 15 `nosys` + 3 `nullsys` (0, 38, 39).  18 stimmt nur als Summe `nosys` + `nullsys`.
   Fuer `kregress.py` (R1) zaehlt "ungueltig" = 15 (`nosys` meldet `SIGSYS`/Fehler), "wirkungslos" = 3 (`nullsys`), der Rest 46 ist implementiert.  Plan 60 §3 sollte entsprechend geaendert werden (Entscheidung beim Projektinhaber).
2. **Grenzwerte:** keine Abweichung; alle zehn Werte stimmen mit `param.h`.  Die Kopfkommentare nennen sie ausdruecklich als gemessen.
3. **Plan 60 §1** ("Bestand ... pruefen vor allem Shell, `cc`, `ls`, `ps` laufen"): bestaetigt, mit einer Ergaenzung: `k64`/`k63` (Dateisystemgrenzen, `ENOSPC`, Inodes voll, `mkfs`, `fsck`), `k62b`/`k62c` (Einhaengen/Diskettenwechsel, F7), `k65` (Fork-Last, Swap), `f5` (`ioctl`) pruefen **mehr** als "laeuft": Fehlerpfade des Dateisystems und `mount`/`umount` sind bereits zum Teil gedeckt.  Die Gruppen MOUNT, GRENZ (Platte voll, Inodes voll) und SWAP des Plans (§3) duerfen deshalb vorhandene Logik **aufrufen statt neu schreiben** (Plan 60 §7 R5 sagt das schon fuer SWAP).
4. **Plan 60 §7 R0 "welche Programme ... `su`":** `su` und `fsck` liegen auf keiner Originaldiskette (siehe 1.4); `su` ist fuer Plan 60 wegen Entscheidung 8.2 nicht noetig, `fsck` ist als `fertig/fsck.bin` vorhanden.
5. **Plan 60 §4 "`test_plus_cpa_k65.py`-Logik ... aufrufen":** Die Last (`SWL_C`) ist eine Python-Zeichenkette in der Testdatei, kein eigenes Modul; R5 muss sie entweder importieren (`from test_plus_cpa_k65 import SWL_C`) oder auslagern.  Auslagerung aendert eine vorhandene Testdatei (Entscheidung R5).

## 4. Auffaelligkeiten

* **Keine Prozess-/Signal-/Pipe-Tests:** Ausser dem Swap-Lasttest (`fork` n-mal, Status, Pipe als Sperre) prueft kein Test `wait`-Status, Signale, `EAGAIN`, `EMFILE` oder volle Pipes.
* **`bewerten` ist schwach** (siehe 1.2): b6, pi, pf, b11 koennten bei kaputtem Kernel gruen bleiben, solange kein Text mit `error`/`core`/... erscheint.
* **Testprogramme im Gast bei jedem Lauf uebersetzt** (`cc` im Gast, mehrere Minuten): erklaert, warum die Tests `k62c`, `k63`, `k64`, `k65` einzeln lang sind; Plan 60 §2.3 (vorgebaute Binaerdateien) wuerde das ersparen.
* **Zwei Bootwege:** Die Arbeitstests laufen sowohl ueber UDOS (`gastbau.py boot`, Selbstbau) als auch ueber CP/A (`cpa_lauf boot`); Plan 60 legt CP/A fest (§2.1).  Der Fixpunkt benutzt den UDOS-Weg.
* **`passwd` hat nur `root`** (kein Passwort): `login`/`su` mit zweitem Benutzer ist ohne Aenderung der Wurzeldiskette unmoeglich; `setuid()` im Testprogramm (Entscheidung 8.2) ist richtig.
* **`.profile` der Wurzeldiskette** ruft `stty length 23 width 80` und `date` auf: ein Teil von `ioctl`/`ftime` wird also bei jeder Anmeldung durchlaufen (*abgeleitet* aus dem Inhalt, `L`).

## 5. Rahmen und Aufruf (AP R1)

Stand 2026-12-11.  Dateien: `tools/plus/kregress.py` (Laeufer), `tools/plus/kregress_katalog.py` (Katalog als Python-Daten),
`tests/test_plus_kregress.py` (pytest-Huelle).  Soll-Dateien: `tests/kregress/soll/<referenz>/<test>.txt` (seit R4 vorhanden, siehe §8).

Aufruf (Gastlaeufe im Hintergrund, mit `timeout`):

```
python3 -I tools/plus/kregress.py stufe0                                   # Host, Sekunden
timeout 900 python3 -I tools/plus/kregress.py lauf --stufe 1 --kernel original|DATEI [--referenz original|plus] --arbeit DIR [--nur ALT,...] [--json F]
python3 -I tools/plus/kregress.py soll --kernel original --referenz original --arbeit DIR   # nimmt Soll auf (nur Tests mit soll=True)
python3 -I tools/plus/kregress.py bauen                                    # Geruest fuer AP R2 (vorgebaute Testprogramme)
K1520_PLUS=1 K1520_PLUS_KERNEL=original|DATEI python3 -m pytest -q tests/test_plus_kregress.py   # Stufe 0 + Stufe 1
```

Exit 0 = alles gleich, 1 = Abweichung, 77 = Emulator fehlt.  Bericht: Text (je Test `gleich`/`ABWEICHUNG`, bei Soll-Vergleich mit Unified Diff) und `<arbeit>/kregress.json`.

Ablauf von `lauf`: Stufe 0 -> Katalog nach Stufe/Gruppe filtern -> Quelldiskette D wie `gastbau.testdateien` (`t.c`, `t2.c`, `prf.c`, Kernelheader, `ps`, `pstat`)
plus `fertig/*.bin` -> **ein** CP/A-Boot (`cpa_disk.bootdiskette`, `cpa_lauf.gast_befehle`), alle Befehle in einer Sitzung -> Ergebnisdateien `/tmp/<name>` holen ->
Normalisierung (`zeit`, `adressen`, `laufzeit`; nur was im Katalogeintrag steht) -> Vergleich mit Soll der Referenz (`plus` faellt auf `original` zurueck, wenn es keine eigene Datei gibt).
Seit R4 haben alle 26 Tests ein Soll; die frueheren Uebergangsregeln (`gastbau.bewerten`, `zeilen`, `bootmsg`, `uname`) laufen als Plausibilitaetsregel zusaetzlich auf dem Rohtext (§8).

Stufe 0 (`kregress.stufe0`, auch `pytest -m "not gast"`): Namen eindeutig und als Gastdateiname brauchbar, Gruppe/Stufe gueltig, Ergebnisdateien nicht doppelt,
Normalisierungsnamen bekannt, Soll-Datei `original` je `soll=True`-Test vorhanden, keine Soll-Datei ohne Test, `regel` ist ein `gastbau`-Test,
`fertig/NAME.bin` + `.quelle` (sha256 von `src/NAME.c`) passen -- die letzten beiden Pruefungen greifen, sobald R2 Testprogramme einfuehrt.

Abnahme R1, Gruppe ALT (14 Tests, 0 Abweichungen), *gemessen* 2026-12-11 (Arbeitsordner `/tmp/mplus/r1/`):

| Kernel | Gastlauf (Wanduhr) | Gesamt |
|---|---|---|
| Original (`mutos_1216` aus der Original-Bootdiskette, sha256 5e105bc0...) | 78 s | -- (nicht einzeln gestoppt) |
| Plus `mutos-plus/disks/gebaut/mutos_1216.plus-54d` (sha256 fb5e0d40...) ueber `pytest` mit `K1520_PLUS_KERNEL` | 81 s | 124 s (6 Tests, inkl. Stufe 0 und Aufbau der Disketten) |

Der Gastlauf ist damit deutlich kuerzer als die ~5 Min. der Planannahme; die Dauer wird mit R2/R3 (mehr Tests) wachsen.

## 6. Testprogramme I: PROC, SIG, PIPE, MEM (AP R2)

Stand 2026-12-11.  Quellen `mutos-plus/userspace/kregress/src/*.c` (K&R-C fuer das MUTOS-`cc`, ASCII, Englisch), gebaute Binaerdateien `userspace/kregress/fertig/NAME.bin` +
`NAME.quelle` (Zeile 1: sha256 der Quelle, bei `kproc` zusaetzlich `kgetppid.s`; Zeile 2: `werkzeug <sha256>` der Gast-Werkzeugkette, wie `erg.py`).
Bau: `python3 -I tools/plus/kregress.py bauen [NAME ...] [--neu] [--arbeit DIR]` (Gastbau mit `cc -O -s`, ein Gastlauf je Programm, parallel; aktuelle
Binaerdateien werden uebersprungen; benutzt `erg.werkzeug_hash`/`erg._quelle_text` und `uspace.gast_bauen`, ohne diese Dateien zu aendern).  Bauzeit *gemessen*
55-105 s je Programm (parallel, Wanduhr).  Stufe 0 (`kregress.py stufe0`, pytest `-m "not gast"`) prueft `quellhash(NAME) == .quelle Zeile 1`.

Ausgabe je Pruefung eine Zeile: `name: ok`, `name: rc=-1 errno=N` (unerwarteter Systemaufruffehler) oder `name: FAIL got=X want=Y` (falscher Wert;
das ist eine Erweiterung der im Plan genannten zwei Formen).  Letzte Zeile jedes Programms `end: ok` (Programm lief bis zum Ende; ein Absturz oder Haenger
laesst sie weg).  Aufruf im Gast: `/mnt/NAME >/tmp/<test> 2>&1`; `kfork` und `kpipe` schreiben Zahlen nach stderr in `/tmp/<test>_i` (Infodatei, nicht
verglichen).  Bis R4 Soll-Dateien aufnimmt, beurteilt die Uebergangsregel `zeilen` (`kregress.zeilen_regel`) die Tests: jede Zeile `name: ok`, letzte Zeile
`end: ok`.  `kregress.py lauf` legt die rohen Ergebnisdateien nach `<arbeit>/ergebnis/` ab.

Katalog (alle Stufe 1): `proc`, `fork` (Gruppe PROC), `sig` (SIG), `pipe` (PIPE), `mem` (MEM).  Alle Programme laufen als root; "zweiter Benutzer" nur
ueber `setuid(1000)` im Kind (Plan 60 §8.2).  Dateien in `/tmp` nur `core` (wird entfernt); die Programme brauchen kein eigenes Verzeichnis, weil sie
ausser `core` nichts anlegen (Abweichung vom Plan: kein Verzeichnis, da die Wurzeldiskette weder `mkdir` noch `rm` hat und nichts zu raeumen bleibt).

Hilfsmittel: das Gast-`libc` hat kein `getppid` (nur `getpid`, der Wert in `r5` geht verloren); `src/kgetppid.s` (3 Befehle, gleiche Form wie `mutos-plus/userspace/libc/getpid.s`)
liefert ihn aus dem zweiten Ergebnis von Systemaufruf 20 (`sys4.c`: `r_val2 = p_ppid`).

### 6.1 `kproc` (PROC)

| Zeile | Pruefung |
|---|---|
| `wait_nochild` | `wait()` ohne Kinder: -1, `ECHILD` (10) |
| `fork_wait_pid`, `fork_exit_stat` | Kind `exit(7)`; `wait` liefert die Pid des Kindes, Status = `7 << 8` |
| `pid_child_self`, `pid_child_ppid`, `pid_distinct` | Kind meldet ueber eine Pipe `getpid()` (= Rueckgabe von `fork`) und `getppid()` (= Pid des Vaters); Pids verschieden, Kind-Pid > 1 |
| `exec_status` | Kind startet `/mnt/kproc exit42` per `execl`; Exitstatus 42 kommt durch `exec` zurueck |
| `exec_noent`, `exec_noexec` | `exec` einer fehlenden Datei: -1 `ENOENT` (2); einer Datei ohne Ausfuehrrecht (`/etc/passwd`): -1 `EACCES` (13) |
| `exec_bigargs` | `execve` mit 50 Argumenten zu je 80 Zeichen (4050 Byte, unter `NCARGS` 5120) und einer Umgebungsvariablen; das Kind prueft jedes Zeichen und `getenv` |
| `exec_toobig` | 70 Argumente zu je 80 Zeichen (5670 Byte): `execve` -1 `E2BIG` (7), das Kind meldet 60 + errno im Exitstatus |
| `zombie_present`, `zombie_gone` | beendetes Kind bleibt bis `wait` in der Tabelle (`kill(pid,0)` = 0, nach 1 s Wartezeit), danach `kill` -1 `ESRCH` (3) |
| `wait_three`, `wait_none_left` | drei Kinder mit Exitcodes 1, 2, 3: alle drei Pids mit richtigem Status eingesammelt (Reihenfolge egal), dann `ECHILD` |
| `orphan_init` | Enkel, dessen Vater endet, meldet nach 2 s `getppid()`: 1 (`init`) |
| `nice_ret` | im Kind: `nice(5)` und `nice(-3)` als root liefern 0; als Nicht-root (`setuid(1000)`) liefert `nice(-10)` -1 `EPERM` (der Kernel ruft `suser()`, das `u_error` setzt) |

Nicht geprueft (Annahme Plan 60: nur "nice"-Aufruf, kein Messen der Wirkung): die Wirkung von `nice` auf die Zuteilung (nicht deterministisch messbar ohne `ps`-Spalte `PRI`).

### 6.2 `kfork` (PROC)

Kinder blockieren in `read` auf einer Pipe und gehen, sobald der Vater das Schreibende schliesst; der Vater sammelt alle ein und prueft, dass `fork` danach wieder geht.

| Zeile | Pruefung |
|---|---|
| `fork_root_limit` | als root `fork` bis zum Fehler: errno 11 (`EAGAIN`, Tabelle voll) oder 12 (`ENOMEM`, Swap voll) |
| `fork_root_count` | 5 bis 29 Kinder passten |
| `fork_root_reaped` | alle Kinder sauber (Status 0) eingesammelt |
| `fork_again` | danach `fork`/`wait` wieder moeglich |
| `fork_user_limit`, `fork_user_reaped`, `fork_user_count` | dasselbe als `setuid(1000)`-Kind (MAXUPRC 15): Grenzfehler 11 oder 12, alle sauber, 5 bis 14 Kinder |
| `fork_final` | nach beiden Phasen ist alles frei |

**Fund auf dem Originalkernel:** die Grenze ist **nicht** NPROC/MAXUPRC, sondern der Swap: `fork` bricht mit `ENOMEM` (12) ab (`sys1.c`: `malloc(swapmap, size)`, Swap nur 244 Bloecke), als root nach
12 Kindern, als Benutzer nach 11 (Infodatei `fork_i`).  `EAGAIN` ueber NPROC 30 / MAXUPRC 15 ist mit Programmen dieser Groesse auf dem Originalkernel nicht erreichbar.  Deshalb akzeptieren die Pruefungen 11 oder 12;
die Soll-Aufnahme (R4) friert fest, was der jeweilige Kernel liefert (Plus-Kernel mit mehr Swap koennte `EAGAIN` liefern; dann Soll `plus` mit Begruendung).  Die Zahlen der Infodatei haengen von den laufenden Prozessen und der
Programmgroesse ab und werden nicht verglichen.

### 6.3 `ksig` (SIG)

Wait-Status: niedrige 7 Bit = Signal, `0200` = Speicherabzug, Bits 8..15 = Exitcode.

| Zeile | Pruefung |
|---|---|
| `sig_range_0`, `sig_range_nsig`, `sig_kill_einval` | `signal(0)`, `signal(NSIG)`, `signal(SIGKILL)`: -1 `EINVAL` (22) (`ssig`) |
| `kill_esrch` | `kill` auf nicht vorhandene Pid: -1 `ESRCH` (3) |
| `kill_other_user` | `kill(1,0)` als `setuid(1000)`: der Kernel ueberspringt fremde Prozesse, Ergebnis -1 `ESRCH` (3), nicht `EPERM` (V7 kennt dort kein `EPERM`) |
| `kill_rc` | `kill(pid, SIGTERM)` liefert 0 |
| `sig_catch` | Kind faengt `SIGTERM` ab, `pause` kehrt zurueck, Handler lief genau einmal (Kind meldet ueber Exitstatus) |
| `sig_reset` | V7: nach der Zustellung steht die Aktion wieder auf Standard: das zweite `SIGTERM` an sich selbst beendet das Kind (Status 15) |
| `sig_ignore` | `signal(SIGTERM, SIG_IGN)` liefert die alte Aktion 0; das Kind ueberlebt `kill` an sich selbst (Exitcode 5) |
| `sig_ign_exec` | `SIG_IGN` bleibt ueber `exec` bestehen (Kind startet `/mnt/ksig ignchk`, ueberlebt `SIGTERM`) |
| `sig_dfl_hup` | Standardaktion `SIGHUP`: Status 1 |
| `sig_dfl_kill` | schlafendes Kind wird von aussen mit `SIGKILL` beendet: Status 9 |
| `sig_quit_stat`, `sig_quit_core` | `SIGQUIT` an sich selbst: Status `3 \| 0200`, danach Datei `/tmp/core` mit Groesse > 0 (wird entfernt) |
| `alarm_pause` | `alarm(1)` + `pause`: Handler lief |
| `alarm_cancel` | `alarm(1); alarm(0)`: in den folgenden 3 s (Abfrage von `time`) laeuft der Handler nicht |
| `sig_eintr_read` | `alarm(1)` unterbricht `read` auf leerer Pipe (eigenes Schreibende offen): -1 `EINTR` (4) |
| `sig_eintr_wait` | dasselbe fuer `wait` mit lebendem Kind: -1 `EINTR`; danach `SIGKILL` an das Kind, Status 9 |
| `sig_kill_reaped` | das Kind ist eingesammelt |

**Funde (Bibliothek, nicht Kernel):** der `libc`-Aufruf `pause()` hat keinen Fehlerausgang (kein `cerror`), `errno`/Rueckgabewert sind danach nicht definiert, geprueft wird deshalb nur der Handler;
`alarm()` kopiert den alten Wert nicht ins Rueckgaberegister (`r2`), der Rest-Wert ist nicht nutzbar (die Pruefung `alarm_cancel` geht deshalb ueber die Zeit).  Der Handler wird nach jeder Zustellung zurueckgesetzt
(V7), also vor jedem `alarm` neu setzen.

### 6.4 `kpipe` (PIPE)

Datenstrom: Byte i = `(i * 7 + 3) & 0377`; jeder Leser prueft Byte fuer Byte (= Pruefsumme) und die Laenge.  Parameter: ein Argument mit Ziffern (`/mnt/kpipe 78`) fuehrt nur die genannten Abschnitte aus (Fehlersuche).

| Zeile | Pruefung |
|---|---|
| `pipe_big_data`, `pipe_eof_again`, `pipe_writer_exit` | 20000 Byte (fast 5 x `PIPSIZ` 4096), Schreiber 700-Byte-Stuecke (blockiert bei voller Pipe), Leser 300-Byte-Lesezugriffe; Laenge und alle Bytes stimmen; nach Schliessen des Schreibers `read` = 0 (EOF), auch ein zweites Mal; Schreiber endet mit 0 |
| `pipe_small_reads` | 3000 Byte in 1000er-Stuecken, Leser holt je 1 Byte |
| `pipe_slow_reader` | **ein** `write` von 6144 Byte (> `PIPSIZ`) gegen einen Leser, der 1 s spaeter anfaengt: nichts geht verloren |
| `pipe_epipe` | Leser zu, `SIGPIPE` ignoriert: `write` -1 `EPIPE` (32) |
| `pipe_sigpipe_handler` | mit Handler: einmal zugestellt, `write` -1 `EPIPE` |
| `pipe_sigpipe_dfl` | Standardaktion: das schreibende Kind stirbt an `SIGPIPE` (Status 13); das Kind wartet 1 s, damit der Vater das Leseende sicher geschlossen hat |
| `pipe_capacity` | 64-Byte-Stuecke in eine Pipe ohne Leser: genau 4096 Byte (= `PIPSIZ`) werden angenommen, dann blockiert `write`, `alarm(20)` unterbricht (-1 `EINTR`) |
| `pipe_chain_data`, `pipe_chain_exit` | Kette aus 5 Prozessen (Erzeuger, drei Zwischenstufen `+1`, Elternprozess prueft): 9000 Byte, jedes Byte = `gen(i) + 3`; alle vier Kinder enden mit 0 |

Hinweis zur Fehlersuche (R2): die erste Fassung von `pipe_capacity` (Einzelbyte-Schreibzugriffe, `alarm(10)`) blieb haengen, weil der Alarm schon vor dem Fuellen der Pipe ablief
und der blockierende `write` danach nie unterbrochen wurde; jetzt 64-Byte-Stuecke, `alarm(20)` und Abbruch der Schleife, sobald der Handler gelaufen ist.

### 6.5 `kmem` (MEM)

| Zeile | Pruefung |
|---|---|
| `bss_zero`, `bss_pattern` | 20000 Byte BSS kommen genullt an, lassen sich beschreiben und zuruecklesen |
| `sbrk_start` | `sbrk(0) >= &end` |
| `sbrk_contiguous`, `sbrk_new_zero`, `sbrk_pattern`, `sbrk_break` | zweimal `sbrk(4096)`: Bloecke liegen hintereinander, sind genullt, behalten ihr Muster; Bruch = alt + 8192 |
| `sbrk_shrink_ret`, `sbrk_shrink_break`, `sbrk_shrink_keep` | `sbrk(-4096)`: liefert den alten Bruch, neuer Bruch stimmt, der erste Block bleibt unberuehrt |
| `sbrk_regrow_zero` | erneutes Wachsen: ab der naechsten Click-Grenze (256 Byte, *abgeleitet*: 0x100 Clicks = 64-KB-Segment) ist alles genullt (der Kernel loescht nur neue Clicks, `sys1.c` `sbreak`) |
| `brk_rc`, `brk_break` | `brk(a + 100)`: 0, Bruch stimmt |
| `malloc_20`, `malloc_reuse`, `malloc_pattern`, `calloc_zero` | 20 Bloecke zu 200 Byte mit eigenen Mustern, jeder zweite frei und mit 150 Byte neu belegt, alle Muster stimmen; `calloc` liefert Nullen |
| `stack_deep` | im Kind: 200 Rekursionsstufen mit 64-Byte-Rahmen (~14 KB Stapel), Rahmen auf dem Rueckweg geprueft (ein Fehler zeigte sich als Signalstatus) |
| `fork_copy` | eigener Speicher je Prozess: Aenderung im Kind nicht im Vater sichtbar |

**Funde:** `sbrk_regrow_zero` mit der ersten Fassung (ganzer Block) zeigte 14 nicht genullte Bytes: der Kernel loescht beim Wachsen nur ganze neue Clicks, der Rest des angebrochenen Clicks behaelt den alten Inhalt (wie V7).  Die Pruefung beginnt deshalb
an der Click-Grenze.  Nicht getestet (Plan 60 §3): F5 (Halde gegen Stapel; `sbreak` prueft nichts, `grow()` ist ein Stumpf, der Stapel waechst nicht) und das groesste ladbare Programm.

### 6.6 Abnahme R2 (*gemessen* 2026-12-11, Originalkernel `mutos_1216`, CP/A-Boot, Arbeitsordner `/tmp/mplus/r2/`)

* Stufe 1 gesamt (ALT 14 + `proc`, `fork`, `sig`, `pipe`, `mem` = 19 Tests): 0 Abweichungen, Gastlauf **216 s** Wanduhr (ALT allein 78 s, R1); die vier neuen Gruppen allein 91-94 s.
* Zweiter Lauf: alle fuenf Ergebnisdateien und die Infodatei `fork_i` bytegleich zum ersten (Voraussetzung fuer die Soll-Aufnahme in R4).
* Stufe 0 und `pytest -m "not gast"` gruen (`tests/test_plus_kregress.py`: 9 Tests, 4 neu fuer R2).
* Erste Laeufe zeigten Fehlbilder, die auf Annahmen des Testprogramms zurueckgingen und dort korrigiert wurden (Erklaerung in 6.1-6.5): `ENOMEM` statt `EAGAIN` bei `fork` (Swap-Grenze, echter Befund), `nice` als Nicht-root liefert `EPERM`,
  `pause`/`alarm` der `libc` ohne Fehlercode/Rueckgabewert, Rest des angebrochenen Clicks bei `sbrk`, Haenger von `pipe_capacity` (Alarm schon abgelaufen).
  Ein Fehler des Originalkernels ist dabei nicht aufgetreten; die Befunde betreffen Grenzen (Swap vor NPROC/MAXUPRC) und die Bibliothek.

## 7. Testprogramme II: FS, DEV, BOOT (AP R3)

Stand 2026-12-11.  Quellen `mutos-plus/userspace/kregress/src/{kfs,kfb,kfa,kdev,kboot}.c`, Binaerdateien `mutos-plus/userspace/kregress/fertig/` (Bau wie §6, *gemessen* 73-176 s je
Programm, parallel).  Ausgabeform und Uebergangsregel `zeilen` wie §6; `lauf` legt die Infodateien (stderr) neben die Ergebnisse (`<arbeit>/ergebnis/`).
Katalog (Stufe 1): `fs` (kfs), `fsb` (kfb), `fsa` (kfa) -- Gruppe FS; `dev` (kdev) -- DEV; `boot` (kboot), `bootmsg`, `uname` -- BOOT.

**Aufteilung von FS (Abweichung vom Plan-Text, der ein Programm vorsah).**  Die erste Fassung (ein Programm, `main` mit 600 Zeilen, 29 KB) brach nach 28 Min. in
`cc` nicht ab (Abbruch von Hand; `uspace.STUFEN_AB` = 20000 Byte schaltet ausserdem auf den Stufenbau um).  Gleicher Inhalt in drei Programmen unter 15 KB mit je einer
Funktion je Abschnitt: 2-3 Min. je Programm.  Merke fuer kuenftige Testprogramme: **kleine Funktionen, Quellen < 15 KB**.  Jedes FS-Programm arbeitet in einem eigenen
Verzeichnis (`/tmp/kfs.d`, `/tmp/kfb.d`, `/tmp/kfa.d`), legt es mit V7-`mkdir`-Technik an (`mknod` mit Verzeichnismodus 040777, dann `link` fuer `.` und `..`, denn die
Wurzeldiskette hat weder `mkdir` noch `rmdir` noch `rm`) und raeumt rekursiv auf (letzte Zeile vor `end: ok` ist `cleanup: ok` = das Verzeichnis ist weg).  Beim Start raeumt
es Reste eines frueheren, abgebrochenen Laufs weg.  `umask(0)` zu Beginn, die alte Maske wird am Ende zurueckgesetzt.  Plan §8.3 beachtet: nichts fuellt die Diskette
(die grosse Datei hat 150 Bloecke = 75 KB, ein Fuenftel der Diskette; die Lochdatei bis Block 3000 belegt nur ~14 Bloecke).
Aufruf: `/mnt/kfs [Abschnittszeichen]` (Ziffern 1-9, `a` = 10, `b` = 11) fuehrt nur die genannten Abschnitte aus.

### 7.1 `kfs` (FS: Dateien, Verzeichnisse, Zaehler)

| Zeile | Pruefung |
|---|---|
| `mkdir_make`, `mkdir_stat`, `mkdir_type`, `mkdir_perm` | `mknod(dir, 040755, 0)` + `link` ".", "..": Datei ist Verzeichnis, Modus 0755 |
| `mkdir_nlink`, `mkdir_size`, `mkdir_dot`, `mkdir_dotdot`, `mkdir_parent_nlink` | Zaehler 2, Groesse 32 (zwei Eintraege), `.` = es selbst, `..` = der Vater, Zaehler des Vaters + 1 (der Kernel legt `.`/`..` nie selbst an) |
| `mkdir_exists`, `mknod_noent` | `mknod` auf vorhandenen Namen: `EEXIST` (17); in fehlendem Verzeichnis: `ENOENT` (2) |
| `mknod_reg`, `mknod_reg_mode`, `mknod_reg_size`, `mknod_reg_unlink` | `mknod(f, 0100640, 0)` legt eine leere gewoehnliche Datei an |
| `dirfile_in_sub`, `rmdir_run`, `rmdir_gone`, `rmdir_parent_nlink` | Datei im Verzeichnis, dann V7-`rmdir` (`unlink` von `.`, `..`, Verzeichnis): weg, Zaehler des Vaters wieder 2 |
| `creat_write`, `creat_size`, `creat_mode`, `creat_nlink` | 1000 Byte Muster in zwei Bloecken, Groesse, Modus 0644 (Maske 0), Zaehler 1 |
| `open_rd`, `read_len`, `read_data`, `read_eof` | Lesen in 300-Byte-Stuecken: Laenge 1000, jedes Byte stimmt, dann 0 (EOF) |
| `write_rdonly`, `read_wronly` | `write` auf Nur-Lese-Deskriptor und `read` auf Nur-Schreib-Deskriptor: `EBADF` (9) |
| `open_noent`, `open_dir_write`, `creat_nodir` | fehlende Datei `ENOENT`; Verzeichnis zum Schreiben `EISDIR` (21); `creat` in fehlendem Verzeichnis `ENOENT` |
| `open_empty_name`, `open_empty_is_cwd` | **V7: der leere Name ist das aktuelle Verzeichnis** (`open("")` geht; `rmdir` benutzt `stat("")` dafuer): gleiche Inode wie `.` |
| `creat_trunc`, `creat_trunc_size`, `creat_trunc_mode`, `creat_trunc_read` | `creat` auf vorhandene Datei leert sie und behaelt den Modus (der neue Modus 0600 wird ignoriert) |
| `rw_size`, `rw_middle`, `rw_around`, `rw_append` | `open(f, 2)`, mitten ueberschreiben, mit `lseek(fd,0,2)` anhaengen; Rest unveraendert |
| `lseek_set` .. `lseek_past_read` | `lseek` mit 0/1/2: Rueckgabe = neuer Offset (100, 160, 100, 1000, 990, 5000); Lesen hinter dem Ende liefert 0 |
| `lseek_negative`, `lseek_after_neg` | negativer Offset: `EINVAL` (22) **und der Offset wird 0** (`sys2.c` `seek`: `uap->off = 0`), nicht unveraendert |
| `lseek_pipe` | `lseek` auf Pipe: `ESPIPE` (29) |
| `dup_offset`, `open_offset`, `dup_still_open` | `dup` teilt den Offset, ein zweites `open` nicht |
| `link_rc`, `link_nlink`, `link_same_inode`, `link_unlink_one`, `link_nlink_after`, `link_data` | `link` -> Zaehler 2, gleiche Inode; ein Name weg -> Zaehler 1, Daten da |
| `link_exists`, `link_noent`, `link_xdev`, `unlink_noent` | `EEXIST`; `ENOENT`; `/tmp` -> `/mnt`: `EXDEV` (18); `unlink` eines fehlenden Namens `ENOENT` |
| `unlink_open`, `unlink_open_gone`, `unlink_open_nlink`, `unlink_open_read`, `unlink_recreate` | geoeffnete Datei nach `unlink`: Name weg, `fstat` Zaehler 0, Daten noch lesbar, Name sofort wieder benutzbar |
| `link_three`, `link_last`, `link_all_gone` | drei Namen -> Zaehler 3, 1, dann 0/weg |

### 7.2 `kfb` (FS: Loecher, grosse Dateien, grosses Verzeichnis)

V7-Inode: 10 direkte Bloecke, Block 10..137 ueber den einfach indirekten, ab Block 138 doppelt indirekt (128 x 128).

| Zeile | Pruefung |
|---|---|
| `hole_size`, `hole_read_len`, `hole_read_data` | "A" bei 0, "B" bei 20000: Groesse 20001, Lesen = A, Nullen, B |
| `sparse_size`, `sparse_markers`, `sparse_holes` | Markerbyte in den Bloecken 0, 9, 10, 137, 138, 139, 266, 267, 3000 (je Grenze direkt/einfach/doppelt, Blattwechsel im doppelt indirekten Bereich); jeder Marker kommt zurueck, die Loecher dazwischen lesen als Nullen.  Der letzte Block hat nur 8 Byte (Lesen liefert 8, nicht 512) |
| `big_write`, `big_size`, `big_data` | dichte Datei aus 150 Bloecken (ueber die Grenze 138), blockweise geschrieben, Muster Byte fuer Byte (= Pruefsumme) gelesen |
| `big_border_overwrite` | Bloecke 137 und 138 mit "Z" ueberschrieben, die Nachbarn 136 und 139 bleiben |
| `big_truncate`, `big_rewrite`, `big_rewrite_data`, `big_unlinked` | `creat` gibt die Bloecke frei (Groesse 0), die Datei passt erneut, `unlink` |
| `bigdir_create`, `bigdir_size`, `bigdir_read_entries`, `bigdir_read_names`, `bigdir_lookup` | 40 Dateien + `.` + `..` = 42 Eintraege, Groesse 672 (> 512 = zwei Bloecke), Lesen des Verzeichnisses (16-Byte-Eintraege) findet jeden Namen genau einmal, Oeffnen jeder Datei nach Namen |
| `bigdir_reuse`, `bigdir_reuse_size` | jede zweite Datei weg, 20 neue: freie Plaetze werden wiederverwendet, das Verzeichnis waechst nicht |
| `name_cut`, `name_cut_other` | Namen werden bei 14 Zeichen abgeschnitten (21 Zeichen angelegt, ueber die ersten 14 und mit anderem Ende gefunden) |
| `path_deep`, `path_dots`, `path_updown`, `path_notdir` | Pfad ueber drei Ebenen, `.`/`..` im Pfad, Datei als Verzeichnis: `ENOTDIR` (20) |
| `chdir_deep`, `chdir_relative`, `chdir_dotdot`, `chdir_file` | `chdir` und relative Namen; `chdir` auf eine Datei: `ENOTDIR` |

### 7.3 `kfa` (FS: Rechte, `stat`, Zeitstempel)

| Zeile | Pruefung |
|---|---|
| `chmod_rc`, `chmod_mode`, `chmod_suid`, `chmod_sticky_root`, `chmod_noent` | `chmod` aendert nur die Bits 07777 (0600, 04755; als root bleibt das Sticky-Bit 01000), fehlende Datei `ENOENT` |
| `chown_rc`, `chown_ids`, `chown_keeps_mode`, `chown_keeps_suid` | `chown` setzt uid/gid, der Modus bleibt; **V7: das set-uid-Bit bleibt** beim `chown` |
| `umask_ret`, `umask_creat`, `umask_mode`, `umask_022` | `umask` liefert die alte Maske; wirkt auf `creat` (0666 -> 0600 bzw. 0644) |
| `user_*` (14 Zeilen) | **Entscheidung 8.2:** ein Kind macht `setuid(1000)`; es meldet 0 (Aufruf ging) oder `errno`: eigene Dateien 0600 root: `open` `EACCES`; fremde 0644: Lesen 0, Schreiben `EACCES`; eigene Datei 1000: Lesen/Schreiben 0; Verzeichnis 0700 ohne Suchrecht `EACCES`; `creat`/`unlink` in Verzeichnis 0755 `EACCES`, in 0777 0; `chmod` fremder Datei `EPERM` (1), eigener 0; `chown` `EPERM`; `mknod` `EPERM`; `access(f, 4)` meldet `EACCES`/0 nach dem wirklichen Benutzer; `stime` `EPERM`; `setuid(0)` nach `setuid(1000)` `EPERM` (die Rechte kommen nicht zurueck); `link` in beschreibbares Verzeichnis 0 |
| `root_open_mode0`, `root_access_rw`, `root_access_x`, `root_exec_nobit` | root ist von den Rechtebits frei (`open` einer Datei mit Modus 0, `access` auch fuer x: 0 -- V7 `access()`), aber `exec` ohne irgendein x-Bit: `EACCES` |
| `stat_fstat_same`, `stat_type`, `stat_ids`, `stat_size`, `stat_nlink`, `stat_same_dev`, `stat_ino_nonzero`, `stat_ino_differ`, `stat_dev_differ`, `stat_dir_type`, `stat_root_ino`, `stat_chr_type`, `stat_blk_type`, `stat_noent`, `fstat_ebadf`, `stat_trailing_slash` | `stat`-Felder: `fstat` = `stat`; Typ-, Modus-, uid/gid-, Groessen-, Zaehlerfelder; Geraet gleich im selben Dateisystem, `/tmp` und `/mnt` verschieden; Wurzel hat Inode 2; `/dev/null` Zeichen-, `/dev/rk0` Blockgeraet; Fehler `ENOENT`/`EBADF`; Name mit `/` am Ende |
| `time_create_*`, `time_read_atime`, `time_write_mtime`, `time_chmod_ctime`, `time_link_ctime` | Zeitstempel (jeweils 2 s Abstand, Vergleich mit `time()`): neue Datei hat alle drei Stempel = jetzt; Lesen hebt nur `atime`, Schreiben `mtime`+`ctime`, `chmod` und `link` nur `ctime` |
| `utime_rc`, `utime_atime`, `utime_mtime`, `utime_ctime_now`, `utime_noent` | `utime` setzt Zugriffs- und Aenderungszeit genau, `ctime` = jetzt |
| `stime_rc`, `stime_clock`, `stime_file_mtime`, `stime_runs`, `stime_restored` | **`date`-Stellen:** `stime(600000000)` setzt die Uhr, `time()` liest sie, eine neue Datei traegt die neue Zeit, die Uhr laeuft weiter (2 s Wartezeit), danach wird die Uhr auf "alte Zeit + vergangene Sekunden" zurueckgestellt (weicht um hoechstens 1 s ab) |
| `fd_lowest`, `fd_reuse_lowest`, `close_twice`, `read_ebadf`, `write_ebadf`, `dup_ebadf`, `write_zero` | niedrigste freie Deskriptornummer, `close` doppelt / `read`/`write`/`dup` auf ungueltige Nummer: `EBADF`; `write` mit 0 Byte |

Risiko `stime`: bricht das Programm zwischen `stime_rc` und `stime_restored` ab (z. B. Frist des Laufers), bleibt die Gastuhr im Jahr 1989; nachfolgende Tests der selben
Sitzung sehen dann andere Zeiten (die Gastuhr geht nach jedem Boot neu auf).

### 7.4 `kdev` (DEV, Stufe-1-Teil)

Roh gegen Blockgeraet (`dd` von `rk`/`rrk`, Pruefsumme gegen Dateiinhalt) ist Stufe 2 und nicht hier.  `/dev/lp`: nur ein Zugriff, den auch der Arbeitstest `b11` schon macht (kein Haenger ohne
Drucker, gemessen); er schreibt 8 Byte "kdev lp" und schickt beim `close` einen Seitenvorschub an den (emulierten) Drucker.

| Zeile | Pruefung |
|---|---|
| `null_open` .. `null_write_many` | `/dev/null`: `write` nimmt immer alles (1000, 2048 Byte, 0 Byte, 40 x 2048), `read` liefert 0 (zweimal), `lseek` wird angenommen |
| `null_as_stdin_fd`, `null_as_stdin_read`, `null_stdin_back` | als Standardeingabe (fd 0 geschlossen, `open` liefert 0): leere Datei; danach ist das Terminal wieder fd 0 |
| `null_group_rw`, `null_other_read`, `null_other_write` | **Fund:** `/dev/null` hat Modus 0664 (root, Gruppe 1): Benutzer der Gruppe 1 duerfen lesen und schreiben, ein Benutzer mit anderer Gruppe (Kind mit `setgid(77)`, `setuid(1000)`) nur lesen: `EACCES` beim Schreiben |
| `null_ioctl`, `null_type`, `null_rdev` | `ioctl` auf `/dev/null`: `ENODEV` (19; `cdevsw[2]` hat kein `ioctl`); Typ Zeichengeraet, `rdev` 0x0202 (`mm`, Nebennummer 2) |
| `tty_open`, `tty_write_zero`, `tty_isatty`, `tty_stdin_isatty`, `tty_stdout_not_tty`, `tty_type`, `tty_group_rw` | `/dev/tty` (`cdevsw[1]`, `sy`) ist das Steuerterminal; `isatty` auf fd 0 wahr, auf fd 1 falsch (der Laufer lenkt um) |
| `tty_geta`, `tty_getp`, `tty_speeds_equal`, `tty_erase_kill_set`, `tty_flags_echo_crmod`, `tty_flags_not_raw`, `tty_getp_stdin` | Terminalparameter: `TIOCGETA` (alle 12 Byte `sgttyb`) und `TIOCGETP` (die ersten 6 Byte) stimmen ueberein; Geschwindigkeiten gleich; Erase und Kill gesetzt und verschieden; `ECHO` und `CRMOD` an, `RAW`/`CBREAK` aus; fd 0 und `/dev/tty` liefern dasselbe |
| `tty_getc`, `tty_intr_quit`, `tty_start_stop`, `tty_eof_brk` | `TIOCGETC`: ^C, ^\, ^Q, ^S, **^Z als Dateiende** (so beendet der Laufer Eingaben, `mutos-plus/kernel/h/tty.h`), Trennzeichen 0xFF |
| `tty_setn`, `tty_setn_back`, `tty_setn_rest_same`, `tty_seta_unchanged`, `tty_restore`, `tty_restored` | `TIOCSETN` setzt Erase `#`/Kill `@`, `TIOCGETP` zeigt sie; Rest unveraendert; `TIOCSETN`/`SETP` betreffen nur die ersten 6 Byte (Seitenlaenge und Breite bleiben); zurueckgesetzt |
| `tty_seta`, `tty_seta_back`, `tty_seta_restore`, `tty_seta_restored` | `TIOCSETA` setzt die Breite 80, `TIOCGETA` zeigt sie; Seitenlaenge bleibt (ein Wert > 0 haelt die Ausgabe am Seitenende an: nicht angefasst); zurueckgesetzt, Struktur bytegleich |
| `file_ioctl`, `file_not_tty`, `ioctl_ebadf` | `ioctl` auf gewoehnliche Datei: `ENOTTY` (25); `isatty` falsch; ungueltiger Deskriptor `EBADF` |
| `kmem_read_count`, `kmem_table_magic`, `mem_read_count`, `mem_equals_kmem`, `kmem_stable`, `kmem_big_read`, `kmem_pieces`, `kmem_text_not_zero` | `/dev/kmem` (Nebennummer 1, Segment 0) liest die Tabelle von `M8KBOOT` bei 0xEB80 ("M8KC", 24 Byte); `/dev/mem` mit Offset 0xEB80 (Segment 0) liefert dasselbe; zweimal gelesen gleich; 2048 Byte aus dem freien Bereich D600 ohne Fehler; stueckweises Lesen = Lesen am Stueck; Vektortabelle bei Adresse 0 nicht nur Nullen.  Nur bekannte, unkritische Adressen, nie geschrieben |
| `kmem_other_read`, `kmem_other_write`, `mem_other_read`, `mem_other_write`, `kmem_rdev`, `mem_rdev` | Modus 0664 root/Gruppe 1: jeder darf lesen (`ps`/`pstat` laufen als Benutzer), mit fremder Gruppe nicht schreiben (`EACCES`); `rdev` 0x0201 / 0x0200.  **Fund:** Gruppe 1 darf `/dev/kmem` und `/dev/mem` **schreiben** (Modus 0664) |
| `lp_open`, `lp_open_twice`, `lp_write`, `lp_close`, `lp_type`, `lp_read`, `lp_reopen` | Zeilendrucker ist exklusiv (zweites `open` bei offenem ersten: `EIO` (5), `lp.c` `lpopen`), `write` nimmt 8 Byte an, `close` ok, `read` `ENODEV` (kein Leser), nach dem Schliessen wieder frei |
| `dev_*` (18 Zeilen) | Geraetedateien der Wurzeldiskette, Typ + `rdev` + Modus: `console` 0,0 und `tty1` 0,1 (Modus 0622), `tty` 1,0, `mem` 2,0, `kmem` 2,1, `null` 2,2, `lp`/`lp0` 5,0, `rlp`/`rlp0` **5,4** (Nebennummer 4 = Rohbetrieb, `lpopen` Bit 04), `rk0..3` Block 4,0..3, `rrk0..3` Zeichen 13,0..3 (alle sonst 0664) |

### 7.5 `kboot` (BOOT, Teil im Gast), `bootmsg`, `uname`

Der Bootschirm: `gastlauf` (`kregress.py`) setzt direkt nach dem Erscheinen von `login:` ein `screen` in das Debuggerskript (`cpa_lauf.vorspann` wird fuer den Lauf umhuellt, `cpa_lauf.py`
bleibt unveraendert) und liest den ersten `screen`-Block des Logs als Ergebnis `bootmsg` (Host-Extraktor `bootschirm`, Katalogfeld `host`).  Der Text ist der Bildschirm der Maske von `M8KBOOT`
samt Meldung des Kernels.  **Normalisierung nach Plan §2.4:** nur die Uhrzeit (`HH:MM:SS` allein in der ersten Zeile, Maske `uhr`); sonst nichts.

| Test / Zeile | Pruefung |
|---|---|
| `bootmsg` (Regel `bootmsg`) | auf dem Schirm: `remove mutos8000 boot - disk`, `insert mutos8000 root - disk on rk2` (Wurzel = Einheit 2), Zeilen `floppy - drive......: 0 1 2 3` und `mutos  - rk.........: 0 1 2 3` (die `M8KCFG`-Zuordnung Einheit -> Laufwerk), die Kernelzeile `mem = N`, der Prompt `single user login:`, und `login_in_time: ok` (der Debugger fand den Prompt innerhalb seiner Frist von 600 Mio. Zyklen; gemessen gebraucht: rund 30 Mio.) |
| `uname` (Regel `uname`) | `/mnt/uname -a` (V7-Ergaenzung, `mutos-plus/userspace/ergaenzung/uname/fertig/uname.bin`, per Katalogfeld `extern` auf die Quelldiskette gelegt): Originalkernel `uname: not a mutos-plus kernel`, Plus-Kernel `MUTOS-PLUS 1.0 2`; die Regel nimmt beides, die Soll-Dateien (R4) unterscheiden |
| `cfg_read`, `cfg_magic`, `cfg_version`, `cfg_units`, `cfg_unit0..3` | Tabelle bei 0xEB80 (`mutos-plus/kernel/h/m8kc.h`): "M8KC", Version 1, 4 Einheiten, je Einheit Format 1..3 und Blockzahl 0..0x3FFF (Laufwerksfeld nur Information) |
| `unit0_super` .. `unit3_super` | Block 1 von `/dev/rk0..3` (Blockgeraet, nur Superblock) ist ein Dateisystem: `s_isize` > 2, `s_fsize` > `s_isize` und <= Blockzahl der Tabelle (Einheiten wirken: jede Einheit liest ihre eigene Diskette).  Das ist nicht der `dd`-Rohtest (Stufe 2) |
| `root_dev`, `usr_dev`, `tmp_dev`, `mnt_dev` | `st_dev` von `/`, `/usr`, `/tmp`, `/mnt` = 0x0402, 0x0401, 0x0400, 0x0403: die Wurzel liegt auf Einheit 2, die vom Laufer eingehaengten Disketten auf 1, 0, 3 |
| `kvars_rootdev`, `kvars_swapdev`, `kvars_pipedev`, `kvars_swplo`, `kvars_nswap`, `kvars_swap_behind_fs` | **nur wenn** bei 0x887C `rootdev` = 0x0402 liest (Adressen des Originalkernels, `mutos8000/kernel/karte/karte.txt`): Wurzel/Swap/Pipe-Geraet = 0x0402; `swplo`/`nswap` nach dem Format der Wurzeleinheit aus der Tabelle (1: 249/244 -- `startup` zaehlt `swplo` um 1 herunter --, 2: 351/256, 3: 1025/414); Swap beginnt direkt hinter dem Dateisystem der Wurzel (`swplo + 1` = `s_fsize`, 250) |
| `ident_plus` | nur im Plus-Kernel: 24 Byte bei 0x023E beginnen mit "MUTOS-PLUS " |
| `clock_runs`, `init_alive` | die Uhr laeuft (2 s Wartezeit = 1..3 s Differenz), `kill(1, 0)` = 0 |

### 7.6 Abnahme R3 (*gemessen* 2026-12-11, Arbeitsordner `/tmp/mplus/r3/`)

* Stufe 1 gesamt (ALT 14 + R2 5 + R3 7 = 26 Tests, 0 Abweichungen), Original-Kernel, CP/A-Boot: Gastlauf **194 s** und **189 s** (zwei Laeufe, dabei gleichzeitig drei Emulatoren; allein 181 s).
  Mit `mutos_1216.plus-54d` (sha256 fb5e0d40...; nur zur Information): ebenfalls 0 Abweichungen nach der Uebergangsregel, 194 s.
* Zweiter Lauf des Originalkernels gegen den ersten: alle Ergebnisdateien von `fs`, `fsa`, `fsb`, `dev`, `boot`, `uname` und der Infodateien bytegleich.  Unterschiede nur dort, wo noch nichts
  normalisiert wird: `b1` (`ls -l`-Zeiten) und `bootmsg` (Uhrzeit der Maske -- die Maske `uhr` gleicht sie aus, Test in `test_boot_regeln_und_uhr`).
* Stufe 0 und `pytest tests/test_plus_kregress.py -m "not gast"` gruen (11 Tests, 2 neu).

**Gewollte Abweichungen Original <-> Plus-Kernel (fuer die Soll-Dateien `plus` in R4, Plan §2 Regel 1):**

| Ergebnis | Original | Plus (`plus-54d`) | Grund |
|---|---|---|---|
| `uname` | `uname: not a mutos-plus kernel` | `MUTOS-PLUS 1.0 2` | Kennzeichenkette bei 0x023E (K9.3), nur im Plus-Kernel |
| `bootmsg`, Zeile `mem = ...` | `mem = 196608` | `mem = 196608 MUTOS-PLUS 1.0 2` | `startup` gibt die Kette aus (`mutos-plus/kernel/asm/README.md`) |
| `boot`: `ident_plus` | fehlt | `ident_plus: ok` | dieselbe Kette |
| `boot`: `kvars_*` (6 Zeilen) | vorhanden | fehlen | bei 0x887C liest `rootdev` im Plus-Kernel nicht 0x0402 (gemessen EEFC): die BSS/Daten liegen anders (Plan 54d); die Zeilen gelten nur fuer das Layout des Originals.  Die Swap-Pruefung des Plus-Kernels (Typ 1/2/3) ist damit **nicht** abgedeckt -- offen fuer R4/R5 (Adressen aus der Linkkarte des jeweiligen Kernels holen oder `ps`-aehnlich ueber das Symbolfeld) |

Alle anderen Zeilen (`fs`, `fsa`, `fsb`, `dev`, `proc`, `fork`, `sig`, `pipe`, `mem`) sind auf beiden Kerneln bytegleich, auch die Infodateien `dev_i`, `fork_i`, `pipe_i` (nicht `boot_i`: `s_isize` der
Diskette D haengt von der Zahl der Dateien darauf ab).  `ps`/`pstat` (`b10`, `pp`, `pi`, `pf`) und `b7` unterscheiden sich in den Rohdateien (Adressen, Zeiten): R4 normalisiert.

**Funde und Ueberraschungen (alle als Annahme des Testprogramms gefunden und dort berichtigt; der Originalkernel zeigte keinen Fehler):**

1. **Compiler:** `main` mit 600 Zeilen: `cc` laeuft > 28 Min. ohne Ende.  Aufgeteilt (siehe oben).
2. **Compiler, ungeklaert:** in `kfb` (Verzeichnis lesen) zaehlte eine Schleife `if (de.d_name[0] == 'f' && de.d_name[3] == 0) { j = ...; seen[j]++; }` mit `de` als anonymer Struktur in
   einem Block nie hoch (alle 40 Zaehler 0, obwohl die Namen richtig gelesen waren); mit benannter Struktur (`struct dent`), einer Funktion `fidx()` fuer die Namenspruefung und `seen[j] = seen[j] + 1`
   ist das Ergebnis richtig.  Welche der drei Aenderungen es behoben hat, wurde **nicht** eingegrenzt (Verdacht Optimierer `c2 -O` oder anonyme Struktur im Block; *Annahme*, nicht gemessen).
3. **`libc` `lseek`:** bei einem Fehler wird nur `r2 = -1` gesetzt (`cerror`), der Rest der `long`-Rueckgabe ist undefiniert; ein Fehler ist nur an `< 0L` zu erkennen (nicht an einem `int`-Wert).
   `lseek` mit negativem Offset setzt den Offset **auf 0** (`sys2.c`), nicht unveraendert.
4. **V7-Eigenheiten, die der Kernel einhaelt:** leerer Name = aktuelles Verzeichnis; `chown` laesst das set-uid-Bit stehen; `access()` fuer root immer 0 (auch fuer x), `exec` verlangt trotzdem ein x-Bit.
5. **Rechte der Geraetedateien:** alle 0664 root/Gruppe 1 (`console`, `tty1` 0622): ein Benutzer mit anderer Gruppe als 1 darf `/dev/null` **nicht beschreiben**, Gruppe 1 darf `/dev/kmem` und `/dev/mem`
   **schreiben**.  Das ist so installiert (Wurzeldiskette, gemessen mit `k1520disktool ls`), kein Kernelverhalten; fuer die Pruefung wichtig, weil der Test mit `setuid(1000)` allein die Gruppe des Aufrufers behaelt (die Gruppe von root = 1).
6. **Wurzel `.profile` und Terminal:** im Lauf stehen Breite und Seitenlaenge des Terminals auf 0 (das `stty length 23 width 80` der `.profile` wirkt auf der Konsole nicht oder nicht mehr).  Gemessen `sgttyb: ... flags 2430 width 0 length 0`.
7. **Tabelle `M8KBOOT`:** das Laufwerksfeld jeder Einheit liest 255 (nur Information, `m8kc.h`); alle vier Einheiten Format 1, 608 Bloecke (Vorgabe); die Dateisysteme sind 494 Bloecke gross, die Wurzel 250 (+ 244 Swap = 494).

Nicht geprueft (bewusst): Platte voll/Inodes voll (Stufe 2, Plan §8.3), `ETXTBSY`, Rohzugriff auf `/dev/rrkN` (Stufe 2), `/dev/tty1` und `/dev/console` (Terminalzustand der Sitzung, kein Mehrwert gegen `/dev/tty`),
Schreiben nach `/dev/mem`/`/dev/kmem`, `M8KCFG` mit anderen Typen (Gruppe TYPEN, Stufe 2).

## 8. Soll-Aufnahme Stufe 1 (AP R4)

*Gemessen* 2026-12-11, Arbeitsordner `/tmp/mplus/r4/`.

**Befehle:** `kregress.py soll --kernel original --referenz original --arbeit DIR` (zweimal, getrennte Gastlaeufe, zweiter Lauf 80 s spaeter gestartet, Ausgabe mit `--soll-dir` in einen Vergleichsordner);
`kregress.py soll --kernel mutos-plus/disks/gebaut/mutos_1216.plus-54d --referenz plus --test bootmsg,boot,uname --arbeit DIR`; Pruefung `kregress.py lauf --stufe 1 --kernel ... --referenz original|plus`.

**Ergebnis:** 26 Soll-Dateien `tests/kregress/soll/original/`, beide Aufnahmen **bytegleich** (`diff -r`).  Nach dem ersten Versuch (ohne Normalisierung) unterschieden sich Plus- und Originalrohdaten in `b1`, `b7`, `b10`, `pp`, `pi`, `pf`;
dafuer wurden die Normalisierungen praezisiert (Plan §2.4, nur das, was legitim abweicht; Katalogfeld `normal`):

| Test | Maske | Was |
|---|---|---|
| `b1`, `b7` | `zeit` | `ls -l`-Zeit `Mon TT HH:MM` (mtime von `/mnt`, `/tmp/e1`; **mitmaskiert** werden dadurch auch die stabilen `Oct 26 13:01` von `/tmp` -- Muster kann es nicht trennen; Daten mit Jahr, `Jan  9  1986`, bleiben) |
| `b10` | `ps`, `laufzeit` | Spalte pid (ausser 0, 1, 2), CPU-Anteil `NN%`, cptime `m:ss` |
| `pp` | `pstat_p` | LOC, CP (CPU-Nutzung), PI (ausser 0, 1, 2), WCH/LINK/TEXT wenn ungleich 0 (0 bleibt sichtbar) |
| `pi` | `adressen` | LOC |
| `pf` | `pstat_f` | LOC, INOD, OFFS nur wenn es dem LOC einer anderen Zeile gleicht (Zeigerrest der Konsole) |
| `bootmsg` | `uhr` | Uhrzeit der Maske |

Die Regeln (`regel`) bleiben als Plausibilitaetspruefung auf dem Rohtext **zusaetzlich** zum Soll-Vergleich (`bootmsg`: Maske, Zuordnung Einheit -> Laufwerk, Prompt in der Frist; `uname`; `zeilen`; `gastbau.bewerten`), Bericht: Modus `soll`, Meldung `rule ...`.
Grenze: das Soll von `b1` haengt von der Zahl der Dateien auf `/mnt` ab (Verzeichnisgroesse 1072): gilt fuer den vollen Lauf Stufe 1, nicht fuer `--nur`.

**`kboot`, kvars:** `kboot.c` sucht `rootdev` selbst (Muster `0402 0402 0402 0001` in Segment 0, 0x6000..0xC000, genau ein Treffer = Zeile `kvars_found`) und liest `swplo`/`nswap` relativ dazu.  Damit laufen die `kvars_*`-Zeilen (Swap-Pruefung) auch im Plus-Kernel
(dort liegt `rootdev` bei 0x8DAA, Dateioffset gleich Adresse, gemessen am Kernelabbild; Original 0x887C).  Die Luecke aus §7.6 ist geschlossen; `fertig/kboot.bin` neu gebaut (7550 B, 50 s).

**Gewollte Abweichungen Original <-> Plus (`tests/kregress/soll/plus/`, nur diese drei Dateien; fuer alle anderen Tests gilt Rueckfall auf `original`):**
`uname` (`MUTOS-PLUS 1.0 2` statt `uname: not a mutos-plus kernel`), `bootmsg` (`mem = 196608 MUTOS-PLUS 1.0 2`), `boot` (Zeile `ident_plus: ok`); Grund K9.3/K9.5, `mutos-plus/doc/abweichungen.md` (Zeile Plan 60 R4).
Die `fork`-Grenze (ENOMEM/EAGAIN) ist auf beiden Kerneln gleich (Test `fork` gleich).  Die `kvars_*`-Zeilen sind in beiden Soll-Mengen vorhanden.

**Laeufe (Wanduhr, ein Boot, Stufe 1 = 26 Tests):** Original 194 s / 180 s / 189 s / Verifikationslauf gegen Soll: 0 Abweichungen; Plus-54d (sha256 fb5e0d40...) gegen Soll `plus`: **160 s**, 0 Abweichungen, `kvars`: rootdev bei 8DAA, swplo 249, nswap 244 (wie Original).  Ziel <= 10 Min. erreicht.

## 9. Stufe 2 (AP R5)

*Gemessen* 2026-12-11, Arbeitsordner `/tmp/mplus/r5/`.

**Aufruf:** `timeout 3000 python3 -I tools/plus/kregress.py lauf --stufe 2 --kernel original|DATEI [--referenz original|plus] --arbeit DIR` (Hintergrund).
**Stufe N = alle Tests bis N** (Stufe 2 enthaelt Stufe 1; Entscheidung R5).  Die Tests sind in **Jobs** gegliedert (Katalog `JOBS`; Felder `job`, `boot`, `kern`), jeder Job
ist ein Emulatorprozess (`kregress.py job`, gestartet von `kregress_lauf.parallel`, hoechstens 4 gleichzeitig; Prozesse statt Threads, weil jeder Job Globale von `cpa_lauf`
patcht).  `--jobs g2,sw` waehlt Jobs.  `kern = plus`: der Originalkernel kann es nicht (Lader lehnt eine Typ-3-Wurzel ab) -> fuer ihn uebersprungen, Soll nur unter `plus`.

| Job | Wurzel | Tests (Gruppe) | Besonderheit |
|---|---|---|---|
| `s1` | Typ 1 | die 26 Stufe-1-Tests, unveraendert; `kh_s1` | Diskette D unveraendert (b1 haengt von der Dateizahl auf D ab) |
| `g2` | Typ 1 | `gr` (GRENZ), `grspace`, `grinode` (GRENZ), `mount`, `mntf7` (MOUNT), `raw` (DEV), `kons1`, `kons2`, `kh_g2` (KONS) | Diskettenwechsel in D; zweiter Boot |
| `sw` | Typ 1 | `swap`, `swapps`, `swapreq`, `kh_sw` (SWAP, KONS) | Mailbox ueberwacht (`wpa`) |
| `mem` | Typ 1 | `brk`, `kh_mem` (MEM, KONS; seit Plan 53 B1b, §12) | eigene Sitzung, damit die Zaehlungen in `g2` bleiben |
| `t2` | Typ 2 (DISK-ROOT 8 x 512) | `t2boot`, `t2fs`, `t2fsb`, `t2fsa`, `t2msg`, `t2kons1`, `t2kons2`, `kh_t2` (TYPEN) | Skriptfehler `/bin/mount` statt `/etc/mount` |
| `t3` | Typ 3 (1026 + 414 Bloecke) | wie `t2`, `t3*` (TYPEN), nur Plus | Wurzelbild `wega.bauen` |
| `sw3` | Typ 3 | `swap3`, `swapps3`, `swapreq3`, `kh_sw3` (SWAP), nur Plus | wie `sw` |

Hilfsmittel: `tools/plus/swap_last.py` (SWL_C/SWV_C/SWAP/`anfragen`/`pruefe_zugriffe`, **unveraendert aus `tests/test_plus_cpa_k65.py` ausgelagert**, k65 importiert sie von dort;
`test_wurzeldiskette` und die Gasttests `-k format0` (2 passed, 467 s, Plus-54d) laufen nach der Auslagerung weiter; Begruendung der Aenderung an `test_plus_cpa_k65.py`: zwei Tests brauchen dieselbe Last, ein Import aus einem Testmodul in `tools/` ist nicht moeglich, also Verschiebung ohne Inhaltsaenderung, k9 importiert `_pruefe_zugriffe` weiter ueber k65); `kregress_lauf.py` (Jobs, Diskettenwechsel, zweiter Boot aus
den Disketten des ersten); neue Programme von der cmd-Diskette auf D: `dd cmp cp echo icheck dcheck`.  Diskettenwechsel `("wechsel", NAME[, "roh"])`: vor dem Wechsel liest das Skript
`/usr/lib/libc.a` nach `/dev/null` (mehr als 20 Bloecke eines anderen Laufwerks: der Originalkernel behaelt die Puffer eines ausgehaengten Geraets, F7), "roh" laesst das weg.
Das `NAME`-Diskettenbild entsteht wie die Quelldiskette (`PLATTEN` im Katalog).

### 9.1 Pruefzeilen

**`gr` (`kgr`, GRENZ, /tmp als A):** `nofile_*` -- 17 `open` von `/dev/null` (20 minus fd 0..2), dann `EMFILE` (24); auch `dup`, `creat`, `pipe` -> `EMFILE`; nach `close` kommt die niedrigste Nummer zurueck;
`nofile_again` = 17 nach dem Schliessen.  `nfile_*` -- vier Kinder oeffnen dieselbe Datei bis `open` fehlschlaegt und warten an einer Pipe; Kinder 1-3 erreichen `EMFILE`, das letzte `ENFILE` (23);
der Elternprozess bekommt nichts mehr (`nfile_parent_enfile`: `ENFILE`), auch `/etc/passwd` nicht; Summe der Kinder + Eltern < 50 (der Rest sind Eintraege des Systems und der Pipe); nach dem Loslassen
17 `open` wieder moeglich.  Die Tabelle hat laut Disassemblat 50 Eintraege (`falloc`, 9EEE..A07E).  Der erste Lauf zeigte "59" geoeffnete Dateien: das Testprogramm hatte nicht lange genug gewartet
und seine eigenen fds nicht geschlossen -- Fehler des Tests, korrigiert (`sleep(3)`, `closefrom`).  `ninode_*` -- 60 verschiedene Dateien in `/tmp`; vier Kinder oeffnen sie der Reihe nach, 41 sind
moeglich (Inodetabelle 50, davon 9 vom System: Mount-Punkte, Arbeitsverzeichnisse, ...); `ENFILE` ab da.
**Ursache ungeklaert:** solange die Inodetabelle voll ist, scheitert **jeder** Pfadname mit `ENFILE`, auch der einer Datei, deren Inode im Kern liegt (ein Kind haelt sie offen); `iget` selbst
findet im Kern liegende Inodes ohne freien Platz.  Vermutung: der Namenslauf braucht unterwegs (`/tmp` ist ein Mount-Punkt) einen freien Platz.  Der Test haelt das gemessene Verhalten fest
(`ninode_probe_enfile`: alle 60 Oeffnungen scheitern); die Infodatei `gr_i` zeigt es.  **Kein Beweis, dass es ausser der Inodetabelle nichts anderes ist.**
**`grspace`, `grinode` (`kfull`):** auf leerer Diskette in D (nicht /tmp): Datei bis `write` -1 `ENOSPC` (28), Groesse = Zahl der geschriebenen Bloecke, Lesen gleich Muster, zweite Datei anlegbar aber
nicht beschreibbar, nach `unlink` Muster-Datei von 20 Bloecken, zweite Fuellung schreibt **genau so viele** Bloecke wie die erste (437 = 437, Platz vollstaendig zurueck).  Inodes: `creat` bis `ENOSPC`
(44), bestehender Name noch oeffenbar, `mknod` `ENOSPC`, nach `unlink` aller wieder 44.
**`mount` (`kmount`, als Kopie /tmp/kmount):** Zeilen `busy_cwd`/`busy_open` (`EBUSY` 16), `busy_root_dev`/`busy_root_mount` (`EBUSY`), `umount_twice` `EINVAL`, Zeichengeraet `ENXIO` (6, nicht `ENOTBLK`:
`getmdev` setzt zuletzt `ENXIO`, weil die Hauptnummer 13 ueber `nblkdev` liegt), `mount_noent_*` `ENOENT`, `mount_unit7` (`mknod` Einheit 7) `ENXIO`, `mount_point_busy`, `mount_twice` `EBUSY`,
8 Zyklen umount/mount.  **V7 hat in `sys3.c` keinen `suser()`-Test** (mount/umount nur ueber den Dateimodus der Befehle geschuetzt): ein Benutzer (`setuid(1000)`) kann umounten und mounten
(`user_umount`, `user_mount` = 0); gemessen, kein Fehler dieses Satzes.  (NMOUNT seit Plan 71 C6: 10; MAXUPRC = NPROC.)  **NMOUNT (5) laesst sich nicht ausschoepfen:** vier Einheiten, jede nur einmal mountbar (zweites Mal `EBUSY`), die Tabelle
(Wurzel, /usr, /tmp, /mnt) ist nie voll; geprueft wird nur die Rueckgabe des Platzes (8 Zyklen > NMOUNT).
**`mntf7`:** Wechsel nach m1 ohne Entleeren des Cache (`roh`), lesen, eine Datei schreiben, die zwei grossen Dateien auf m1 vergleichen (`cmp`).  **F7 war mit diesem Aufbau am Originalkernel nicht sichtbar**
(Listing und Inhalt richtig, `big_equal`): die Zeile haelt den heutigen Stand fest (Original und Plus gleich).  Eine Abweichung des Originals (alter Superblock) zeigte nur ein Aufbau mit Mount
einer Diskette anderen Formats (`test_plus_cpa_k62b.py`).
**`raw` (`kraw`, DEV):** `/mnt/kraw.dat` (16 Bloecke, je mit Kennung `KRAWnnnn`) wird geschrieben und synchronisiert; die 16 Bloecke werden im Rohgeraet `/dev/rrk3` gesucht (`raw_found`), Muster gleich ueber Roh-,
Block-Geraet und Datei (`raw_pattern`, `blk_pattern`, `file_pattern`), der ganze Datenbereich (Block `isize+2`..`fsize`, 4096 Byte je Lesen) ueber `rk` und `rrk` gleich (`area_equal`, `area_sum`),
`dd` von `rrk3` und `rk3` fuer den ersten und letzten Block gegen den erwarteten Block (`dd_raw_*`, `dd_blk_*`, `cmp`).
**`kons1`, `kons2` (und `t2kons*`, `t3kons*`):** Dateien auf allen vier Dateisystemen (`/ksave`, `/tmp/ksave`, `/mnt/ksave`), `sync`, `icheck` und `dcheck` auf `/dev/rrk0..3`; Regel `kons`: je Dateisystem
`files`, `used`, `free`, `missing 0`, kein anderer Text.  Pruefungen laufen auf **gemounteten** Dateisystemen nach `sync` und ohne Befund.  Die Ausgabe von /tmp geht nach /mnt, alle anderen nach /tmp,
damit das geprueft Dateisystem nach dem `sync` still bleibt.  `kons2` im zweiten Boot (Disketten des ersten): `cmp` der Dateien (`ksave_tmp/mnt/root: ok`), `ls -l`, erneut `icheck`/`dcheck`.
`kh_*`: `k1520disktool check --full` der Abbilder nach dem letzten Boot als unabhaengige Gegenprobe (`NAME: ok`; `warnings=N`).
**Typ 2 hat bekannte Befunde in der gelieferten Wurzel (DISK-ROOT):** `dcheck /dev/rrk2` meldet Inode 26 (Linkzaehler 1, ohne Eintrag), `kh_t2` `root: warnings=3` -- Zustand der ausgelieferten
Diskette (auch in `bau_8x512.py` erwaehnt), kein Kernelfehler; die Regel `kons_t2` erlaubt genau diese Meldung.
**`swap*`:** `SWL_C`/`SWV_C` aus `swap_last.py` im Gast uebersetzt; Typ 1: **4 Kinder** (`swplo=249 nswap=244`), Typ 3: 8 Kinder (`swplo=1025 nswap=414`); `swapps*` pruefen `ps`/`pstat -p` waehrend
der Last nach Regel (ausgelagerte Kinder namentlich, Prozesszahl; Zeitpunkte nicht verglichen); `swapreq*` = `pruefe_zugriffe` auf den Mailbox-Zugriffen (jede Plattenanfrage der Wurzel liegt im Cache
oder im Swapbereich; bei Typ 3 auch ueber die alten 244 Bloecke hinaus).  **Fund:** mit **8** Kindern auf Typ 1 (244 Swapbloecke) bleibt die Maschine stehen (U8001 HALT, kein `panic`-Text auf dem
Schirm, Plus-54d); `test_plus_cpa_k65.py` benutzt dort ebenfalls nur 4.  Der Swapbereich ist erschoepft; kein Auftrag fuer R5, aber nicht beschoenigt: die Zahl 4 steht im Katalog.
**`t2*`, `t3*`:** `kboot`, `kfs`, `kfb`, `kfa`, Bootschirm, `kons`, mit Wurzel Typ 2/3 (M8KCFG-Tabelle wie `k65`/`k9`).  `kvars_*` bestaetigen swplo/nswap je Typ (Typ 2: 351/256, Typ 3: 1025/414).

### 9.2 Aufnahme und Laeufe

* Soll `original`: Stufe 2 mit `kregress.py soll --stufe 2 --kernel original` **zweimal** (getrennte Ordner), `diff -r` **gleich**; die 26 Stufe-1-Dateien aus s1 dabei **bytegleich** zu R4.
  Neu: 22 Dateien (`gr grspace grinode mount mntf7 raw kons1 kons2 kh_s1 kh_g2 kh_sw kh_t2 swap swapreq t2boot t2fs t2fsb t2fsa t2msg t2kons1 t2kons2`).
* Soll `plus` (Plus-54d, zweimal, gleich): nur `t2boot`, `t2msg` weichen vom Original ab (Kennzeichenkette, Eintrag `abweichungen.md` 60 R5); Tests nur fuer Plus: `t3*`, `swap3`, `swapreq3`, `kh_t3`, `kh_sw3`
  (13 Dateien).  Alle anderen Stufe-2-Tests (inkl. `mntf7`, `gr`, `kons*`) sind auf Original und Plus **bytegleich**.  **Keine ungewollte Abweichung des Plus-Kernels gefunden.**
* **Laeufe gegen die Soll-Dateien (Wanduhr, 4 Jobs parallel):** Original 48 Tests, **0 Abweichungen, 422 s** (g2 422, s1 313, sw 187, t2 284); Plus-54d 60 Tests, **0 Abweichungen, 474 s** (g2 455, s1 278, sw 182, sw3 190, t2 255, t3 284).
  Ziel <= 45 min weit unterschritten.  Aufnahmen: 437/434 s (original, zweimal), 500 s (plus).  Stufe 0: 60 Tests ok, `pytest -m "not gast"` 20 passed.
* Beim ersten Verifikationslauf gegen das Original fielen zwei Regeln auf (nicht ungewollte Kernelabweichungen, sondern Regeln des Satzes): `swapps` pruefte `ps`-Zeilen, bevor `echo` auf D lag (jetzt auf der Diskette),
  `kons` kannte die Waise des Typ-2-Wurzelbildes nicht (jetzt `kons_t2`); `kh_*` nutzt die Regel `diskcheck`.
* **Funde (offen):** (1) Typ 1 mit 8 `swl`-Kindern: Maschine HALT (Swapbereich 244 Bloecke), Plus-54d; am Original nicht gemessen.  (2) `ninode`: jeder Pfadname scheitert mit `ENFILE`, auch fuer im Kern liegende Inodes -- Ursache ungeklaert,
  Test haelt den Befund fest.  (3) F7 mit `mntf7` nicht reproduziert (siehe oben).  (4) NFILE-Grenze erst durch EMFILE der Kinder sichtbar (Kinder 1-3 EMFILE, 4. ENFILE; Swap-ENOMEM bei `fork` trat nicht auf).

## 10. Wirksamkeit: absichtlich verdorbene Kernel (AP R7)

*Gemessen* 2026-12-11/12, Arbeitsordner `/tmp/mplus/r7/`.  Frage: findet der Satz Kernelfehler?  Nachweis mit neun verdorbenen Plus-Kerneln.

**Bau.**  `python3 -I tools/plus/gastbau.py bauen --arbeit DIR --var NAME` (Gastbau der Plus-Kette, Plan 47, Original-Kernel als Bauplattform).  `--var` haengt `-D<Schalter>` an die
`cc`-Zeile des betroffenen Moduls in der **Speicherkopie** von `mk1`/`Makefile` (`gastbau.VARIANTEN`; die eingecheckten Makefiles bleiben unveraendert).  Die Quelländerung steht in `mutos-plus/kernel/c/<modul>.c`
unter `#ifdef`/`#ifndef KREGV_xx`; die Schalternamen unterscheiden sich in den ersten 8 Zeichen (Gast-`cpp`).  Stufe-0-Waechter: `test_stufe0_verdorbene_varianten_stimmig`.
**Ohne Schalter bleibt der Kernel gleich:** `--var none` ergibt `mutos_1216` mit sha256 `fb5e0d40...` = `mutos-plus/disks/gebaut/mutos_1216.plus-54d` (bytegleich, gemessen mit dem Quellstand vor der letzten Umstellung der Variante `ssig`;
danach wurden nur Zeilen unter dem Schalter geaendert).  Ergebnisse liegen als `mutos-plus/disks/gebaut/mutos_1216.kreg-<name>` (nicht eingecheckt).
**Bauzeit:** zehn Bauten parallel 1535-1854 s Wanduhr je Bau (Maschine zusaetzlich durch andere Sitzungen belastet), ein einzelner Bau 880 s.

**Lauf:** `kregress.py lauf --stufe 1 --kernel kreg-<name> --referenz plus`; nur was Stufe 1 nicht fand, lief in Stufe 2.  Stufe 1 gleichzeitig mit 8 Laeufen: 414-570 s (allein 160 s), Stufe 2: 1252-1265 s (g2 laengster Job).

| Variante (Schalter) | Aenderung | Stufe | Test | Abweichung |
|---|---|---|---|---|
| `f8` (`KREGV_F8`; `slp.c` ohne `-DPLUSCFG`) | `wakeup()` wieder wie V7/Original (`p = sp` statt Neubeginn am Kettenkopf), kein Quelltext geaendert | 2 (Stufe 1: nicht gefunden, 0/26) | `gr` (GRENZ, g2), Zeile `nfile_total` | `FAIL got=0 want=1`, in zwei Laeufen gleich; Grundkernel in demselben Job 0 Abweichungen.  In der Infodatei `gr_i` verteilen sich die Kinder anders (ein Kind oeffnet 0, ein anderes 14, Eltern 13): ein Kind laeuft spaeter an (*Annahme*: aus der Laufschlange abgehaengt, nicht weiter untersucht).  **Swap-Jobs `sw`, `sw3` (Swap-Lasttest) gleich -- der alte Haenger (`gastbau.md` §17) trat im Satz nicht auf** |
| `nofile` (`KREGV_NF`, `fio.c`) | `ufalloc`: `i < NOFILE-1` | 2 (Stufe 1: nicht gefunden) | `gr`, `nofile_count`, `nofile_again`, `nfile_again` | `got=16 want=17` |
| `pipew` (`KREGV_PW`, `pipe.c`) | `writep`: volle Pipe verwirft den Rest (`return`) statt zu schlafen | 1 | `pipe` | `pipe_big_data got=17500 want=20000`, `pipe_slow_reader got=4096 want=6144`, `pipe_capacity`, `pipe_chain_data got=4096 want=9000` |
| `iput` (`KREGV_IP`, `iget.c`) | `iput`: Inodes mit `i_nlink <= 0` (geloeschte Dateien, Pipes) behalten ihren Tabellenplatz (Leck) | 1 | Haenger bei `b2` (`ls /etc \| cat`, Pipe) | `END2` nie erreicht, Job nach 1675 s abgebrochen, alle 26 Tests ohne Ergebnis |
| `kill` (`KREGV_SK`, `sys4.c`) | `kill`: kein `ESRCH` | 1 | `sig` `kill_esrch`, `kill_other_user`; `proc` `zombie_gone` | `rc=0 errno=22 want errno=3`; `got=0 want=768`; `rc=0 errno=13 want errno=3` |
| `ssig` (`KREGV_SS`, `sys4.c`) | `signal`: `SIGKILL` wird angenommen (kein `EINVAL`) | 1 | `sig` | Test haengt (kein `/tmp/sig`, Job nach 500 s), im Gesamtlauf Haenger bei `pipe` (Test 18) |
| `bmap` (`KREGV_BM`, `subr.c`) | `bmap`: oberste Ebene der Doppelindirektbloecke immer Index 0 | 1 | `fsb` `sparse_markers` | Marker in Block 138 und 139 falsch (`got=2 want=0`): erste Bloecke hinter der einfach indirekten Ebene |
| `link` (`KREGV_LK`, `sys2.c`) | `link`: `i_nlink` wird nicht erhoeht | 1 | Haenger bei `kfb` (Test 21, `fsb`) | `END21` nie erreicht, Job nach 1676 s abgebrochen |
| `umount` (`KREGV_UM`, `sys3.c`) | `sumount`: Pruefung "Einheit belegt" (`EBUSY`) uebersprungen | 2 (Stufe 1: nicht gefunden) | Gruppe `g2` | Job `g2` haengt (U8001 HALT, 2639 s); vorher `grspace`: `/mnt/kfull: not found`, `cat: can't open fertig3`; alle neun Tests des Jobs ohne Ergebnis (`mount`, `mntf7`, `kons*`, ...) |

Alle neun Varianten sind gefunden: sechs in Stufe 1 (`pipew`, `iput`, `kill`, `ssig`, `bmap`, `link`), drei erst in Stufe 2 (`f8`, `nofile`, `umount`).

### 10.1 Befunde und Grenzen (nicht beschoenigt)

* **F8 (`wakeup`) wird nur indirekt und schwach gefunden:** die Swap-Last (`sw`, `sw3`) bleibt gruen, obwohl der Kernel in der Kollisionslage (BSS 8FD8H) liegt.  Der Haenger aus §17 haengt an der **Hash-Kette von `runout` und dem Pipe-Kanal des Inode-Eintrags 46**,
  also von der Vorgeschichte (welche Inodes vorher belegt waren); die Swap-Jobs des Satzes laufen mit anderem Vorlauf.  Gefunden wird F8 hier nur durch eine geaenderte Reihenfolge im `nfile`-Teil von `gr`.  Die Methode, die F8 zuverlaessig zeigt, ist die
  Lagevariation (Gruppe LAGE, Stufe 3, AP R6): nicht Teil dieser Messung.
* **Haenger statt Meldung:** `iput`, `link`, `umount`, `ssig` zeigen sich als Haenger (Frist `gscreen`/Wanduhr).  Das ist rot, kostet aber 25-45 Min. je Lauf und lokalisiert nur auf den Test, an dem es steht.  Ein kuerzerer Abbruch je Test (Frist je Befehl) waere eine Verbesserung des Rahmens.
* **Eine erste Fassung von `ssig` blieb unentdeckt (aequivalenter Mutant):** `signal()` mit falschem Rueckgabewert (`r_val1 = 0`) wirkt im Benutzerprogramm nicht, denn `libc` (`mutos-plus/userspace/libc/signal.s`) liefert die alte Aktion aus eigener Tabelle `dvect`
  und benutzt das Kernelergebnis nur in einem Sonderfall.  Ein zusaetzlicher Test (`signal` gibt alte Aktion zurueck) bestand deshalb auf dem verdorbenen Kernel und wurde wieder entfernt (`ksig.c`, `sig`-Soll unveraendert).  Die jetzige Variante (SIGKILL annehmen) ist am Benutzerprogramm sichtbar.
* **Rahmenfehler gefunden und behoben:** der Auszug `kregress.bootschirm` (Zeile `login_in_time`) scheiterte, wenn der Debugger bei belastetem Rechner eine Fortschrittszeile (`... N cyc (Maschine) ...`) zwischen Befehl und Ergebnis ausgab: Regel `bootmsg` rot, obwohl der Kernel
  gleich war (Zyklenzahl 30503368 in allen Laeufen).  Das Muster `gscreen "login:" ...` toleriert jetzt Fortschrittszeilen.  Betroffen waren bei diesen Messungen `nofile`, `umount`, `ssig`, `bmap` in Stufe 1 (ohne die Behebung gerechnet; in der Tabelle nicht als Fund gezaehlt).
* Das `none`-Abbild besteht Stufe 2 (`g2` allein, 434 s, 0 Abweichungen) und Stufe 1 gleich dem Plus-54d (R4/R5).

## 11. Stufe 3 und Frist je Befehl (AP R6)

*Gemessen* 2026-12-12, Arbeitsordner `/tmp/mplus/r6/`.  Stufe 3 = Stufe 2 + BAU + LAST + LAGE; `timeout 14400 python3 -I tools/plus/kregress.py lauf --stufe 3 --kernel DATEI --referenz plus --arbeit DIR [--lage-kontrolle] [--lage-kernel DIR]`
(Hintergrund; Exit 0 = alles gleich Soll **und** jede Kontrollvariante rot).  Alle Befehle laufen als Items eines Planers (`kregress_lauf.plan`, hoechstens 4 Prozesse, mit Abhaengigkeiten und Wanduhrfrist je Item).

### 11.1 Frist je Befehl (Haenger statt 25-45 Min.)

* **Mechanismus.**  Jede Marke `gscreen "END<n>"` bekommt eine eigene Obergrenze in Maschinenzyklen (deterministisch, unabhaengig von der Last des Rechners): `max(400e6, 2 x laengste gemessene Zeit des Tests)`
  (`tests/kregress/fristen.json`, geschrieben von `kregress.py fristen ORDNER... --schreiben` aus den `job.json` (`zyklen`) gesunder Laeufe; ein Test ohne Messwert: 3e9).  Der Debugger faehrt nach einer
  abgelaufenen Marke mit dem naechsten Befehl fort (`screen NOT matched (cap)`), deshalb beobachtet `cpa_lauf.lauf_ueberwacht` das Log und **beendet den Lauf bei der ersten abgelaufenen Marke**
  (eigene Prozessgruppe, Kill).  Der Job meldet `Haenger bei <Test> (marker N: C cycles without the marker)`, die Tests danach `not run: ...`, die davor werden normal verglichen
  (ihre Ergebnisdateien werden trotzdem geholt; sie sind meist da).  Auch ein Haenger beim Boot (`login:`) und die Wanduhr eines Jobs (`wanduhr`) enden so.  Gesunde Laeufe aendern sich nicht
  (Soll, Normalisierung, Befehle gleich; nur die Kappe der Marken ist kleiner; `kregress.py job` meldet Exit 3 bei Haenger).
* **Messwerte** (Plus-54d, Stufe 2, 60 Tests, `/tmp/mplus/r6/s2`): laengste Marke `raw` 1,35e9 Zyklen (Kappe 2,7e9), `grspace` 0,70e9, `swap3` 0,59e9, `b8` 0,55e9; die meisten Tests liegen unter 0,1e9 (Mindestkappe 0,4e9 ~ 35 s).
* **Nachweis** (R7-Kernel `kreg-link`, Stufe 1, `--referenz plus`): vorher Abbruch erst nach 1676 s (Wanduhr), jetzt **`Haenger bei fsb (marker 21: 855491844 cycles without the marker)`** nach **203 s** Gesamtlauf; die Tests vor `fsb` bleiben
  auswertbar (`fs`: `link_nlink FAIL got=1 want=2` ... zeigt den Fehler selbst), `fsa dev boot bootmsg uname` = `not run`.
* Stufe 0: `test_haenger_ueberwachung_beendet_den_lauf` (Scheinprozess, Kill nach `NOT matched`, Ende von selbst, Kappe im letzten Moment, Wanduhr), `test_marken_frist_und_zyklen`, `test_haenger_urteil`, `test_plan_abhaengigkeiten_und_frist`.

### 11.2 BAU

**Seit Plan 67 (2026-12-23) laufen BAU und die LAGE-Baue auf der Festplatte**; vor einem Merge mit Kernel- oder Bauaenderung zusaetzlich ein Bau mit `--diskette`, byteweise verglichen (`gastbau.md` §20).

Job `bau` = `gastbau.py fixpunkt --arbeit DIR/bau/fix` (aufgerufen, nicht kopiert; Wanduhrfrist 7200 s).  Regel `bau`: `FIXPUNKT: ja` **und** K1 (aus den eingecheckten Quellen gebaut) == Kandidat (sha256).
Plus-54d: K1 = K2 = `fb5e0d40...` (36 864 B); Gast 891 s + 1010 s, Job 2012 s.  **Das ist zugleich der Nachweis, dass `mutos-plus/kernel/asm/daten.c` mit `fdpad[184 + KREG_PAD]` den Kernel ohne Schalter bytegleich laesst** (sha256 `fb5e0d402c64d7c5...`; ebenso `gastbau.py bauen --var pad0` = `fb5e0d40...`).

### 11.3 LAGE

**Nachtrag Plan 61 M0b (2026-12-15):** `fdpad` ist entfernt (die BSS beginnt ohne Schalter bei 8F50 statt 8FD8, Grenze E536 statt D266); der Schalter `KREG_PAD=n` wirkt auf einen Fueller `lagepad[4 + n]` (`daten.c`).  `f8lage` verwendet jetzt `KREG_PAD=132` (8F50 + 4 B des Original-`wakeup` + 132 = 8FD8, die alte Kollisionslage; vorher -4).  Die Gastlagen unten sind der Stand davor.  Das Postfach liegt bei E802 (`tools/plus/seg0karte.py`, erkannt am Kernelabbild; Originalkernel D532).

* **Schalter.**  `mutos-plus/kernel/asm/daten.c`: `char fdpad[184 + KREG_PAD]`, `KREG_PAD` ist ohne `-D` 0.  `gastbau.VARIANTEN`: `pad0`, `pad2`, `pad16`, `pad64`, `pad256` (`-DKREG_PAD=n`), `f8lage` (= `f8`, also `slp.c` ohne `-DPLUSCFG`, plus `KREG_PAD=-4`).
  Gemessene Lage (Bauprotokoll): pad0 BSS 8FD8..D164, pad2 8FDA..D166, pad16 8FE8..D174, pad64 9018..D1A4, pad256 90D8..D264 (Grenze D266 eingehalten), f8lage 8FD8..D164.  Kernel `mutos-plus/disks/gebaut/mutos_1216.kreg-pad*`, `kreg-f8lage` (nicht eingecheckt).
* **Ablauf.**  Je Variante ein Gastbau (`bau_<v>`, 890-940 s, vier parallel), dann die Jobs `s1` (Stufe 1 gegen Soll `plus`, 26 Tests + `kh_s1`) und **`la`**.  `la` (neu, Gruppe LAGE, 17 Tests) ist die Folge der Arbeitstests b1..pf
  (nur nach Regel beurteilt: auf /mnt liegen hier mehr Dateien, `b1` wuerde vom Soll abweichen) **und danach** der Swap-Last in **einer** Sitzung -- die Reihenfolge von `test_plus_cpa_k65.py`.  Der getrennte Job `sw` (R5/R7) hat eine andere Vorgeschichte und
  fand F8 nicht (§10.1); die Vorgeschichte (welche Inode-Eintraege belegt sind, also welcher Pipe-Kanal in welcher Hash-Kette liegt) ist das, worauf F8 anspricht.  Soll fuer `la_swap`/`la_swapreq` = das von `swap`/`swapreq` (`soll_von`).
* **Normalisierung nur fuer LAGE** (`_pstat_p_lage`): in `pstat -p` sind die Spalten TI (Zeiger auf die tty-Struktur) und LINK (naechster Prozess in einer Schlafkette) **adressabhaengig**; ein verschobener BSS aendert sie ohne Fehler (gemessen: pad16 LINK von `init`, pad64/pad256 TI des `pstat`-Prozesses; erster Lauf: 1 Abweichung `pp` je Variante).
  Maskiert wird in Ist **und** Soll, nur mit `lage=True`; alle anderen Spalten (S, F, PY, ..., WCH, TEXT) bleiben im Vergleich.
* **Ergebnis Plus-54d-Varianten:** pad2, pad16, pad64, pad256: 44 Tests, **0 Abweichungen** (nach der Maske; offline neu bewertet aus den Rohdaten des ersten Laufs und im zweiten Lauf bestaetigt, siehe 11.6).  `la` allein auf Plus-54d, pad2, pad16: 17 Tests gleich, 292/293/293 s.
* **Wirksamkeit (Auftrag: F8 finden).**  Der R7-Kernel `kreg-f8` (ohne F8-Fix, BSS 8FDC) **und** `kreg-f8lage` (BSS 8FD8, die Kollisionslage aus `gastbau.md` §17) werden im Job `la` **rot**:
  `Haenger bei la_swap (marker 18)` -- `swl 4` endet nie, `la_swapps`/`la_swapreq` laufen nicht (Einzellauf 298 s / 297 s; im Stufe-3-Lauf Kappe 1,0e9 Zyklen, Job 241 s).  Das gesunde Plus-54d besteht denselben Job in 292 s.
  **Die R7-Lage reichte also schon:** nicht die Auffuellung machte F8 sichtbar, sondern die Vorgeschichte der Sitzung (Arbeitstests vor der Last); `f8lage` mit Auffuellung -4 war nicht noetig, wurde aber als Kontrolle eingebaut, weil es die dokumentierte Kollisionslage trifft.
  Im Stufe-3-Lauf (`--lage-kontrolle`) ist `f8lage` rot in `la` (3 Tests), `s1` gleich (26 Tests ohne Abweichung): Stufe 1 allein findet F8 weiterhin nicht.  Die Auffuellungsliste (2, 16, 64, 256) bleibt; sie schuetzt gegen die *anderen* Kollisionen, die nur im gesunden Kernel auftreten koennten.
  Grenze (nicht beschoenigt): ob irgendeine der vier Auffuellungen **ohne** Fix rot wuerde, wurde nur fuer `f8` (+4) und `f8lage` (-4) gemessen, nicht fuer `f8` + 2/16/64/256.

### 11.4 LAST

`kregress_last.py` (neu): `erg` ruft `erg.py test NAME` (alle 59 Programme der V7-Ergaenzungen, zwei Jobs `ergA`/`ergB` je jedes zweite Programm), `xcc` die Logik von `pipeline.py xccalle` fuer eine Teilmenge (`XCC_TEIL`: echo wc cat df size ls cmp dd date ar ed,
alle in `XCC_GLEICH`, bytegleich zum ausgelieferten).  Beide Werkzeuge duerfen nicht geaendert werden und booten sonst den Originalkernel von der ausgelieferten Ladediskette: der Wrapper ersetzt **im eigenen Prozess** `gast_as.gast_befehle` durch eine Fassung, die
standardmaessig die Ladediskette mit dem Kandidatenkernel (`gesamtbau.ladediskette`, UDOS-Boot) nimmt.  Regel `last`: jede Zeile `RESULT ... ok`, Zeile `LAST ...: n ok, 0 FAIL`, Zahl der Ergebnisse = Zahl der erwarteten Programme.
* **Bekannte Abweichung:** `uname` (Erwartung `erwartet.txt` stammt vom Originalkernel) liefert auf Plus `MUTOS-PLUS 1.0` / `MUTOS-PLUS 1.0 2`; `BEKANNT_PLUS` im Wrapper verlangt genau diese Ausgabe (gemeldet als `ok (known difference ...)`).
* **Voraussetzung `xcc`:** die Bauartefakte `mutos-plus/userspace/cc/work/bau/xcc_c2_s.bin`, `mutos-plus/userspace/c2/work/bau/*_c2.bin` und `userspace/<programm>/work` (nicht im Git, entstehen im Hauptbaum `mutos8k`) muessen im Arbeitsbaum liegen; fehlen sie, endet der Befehl mit 77 und die Regel `last` meldet es.
  Hier wurden sie aus `/home/olliy/projects/mutos8k/userspace/` kopiert (c2: nur `*_c2.bin`, cc: `xcc*.bin`, die elf Programme ganz).
* **Messwerte:** ergA 30 Programme 1438 s, ergB 29 Programme 1370 s (je ~46 s; zwei bei laufenden 4 Emulatoren), alle ok; xcc 11 Programme 780 s (je ~30 s, `ed` laenger), alle bytegleich (z. B. echo 2152/2152, ls 8244/8244).

### 11.5 Lauf Stufe 3 (Plus-54d, `--lage-kontrolle`, Bauten im Lauf)

`/tmp/mplus/r6/s3`, Wanduhr **3752 s** (62,5 Min.): Items (Sekunden) bau_pad2/16/64/256 890-902, bau_f8lage 938, ergA 1438, ergB 1370, xcc 780, bau (Fixpunkt) 2012, g2 454, s1 291, t2 266, la 266, sw3 178, sw 166, t3 264; Varianten-Jobs je 241-299.
Kandidat: **81 Tests, 0 Abweichungen** (60 aus Stufe 2 + 17 `la` + `bau_fix`, `last_erga`, `last_ergb`, `last_xcc`).  Der erste Lauf endete mit Exit 1 nur wegen der `pp`-Adressspalten der Lagevarianten (oben, behoben).
Stufe 2 allein mit dem neuen Rahmen (vor der Frist je Befehl gemessen): 60 Tests, 0 Abweichungen, 629 s Wanduhr (g2 602 s, s1 385 s; Rechner durch vier Bauten belastet).

### 11.6 Bestaetigungslauf

`/tmp/mplus/r6/s3b`, nach der Maske `_pstat_p_lage`, mit den vorgebauten Varianten (`--lage-kernel mutos-plus/disks/gebaut`, also ohne die vier Bauten): **Stufe 3 gruen, Exit 0, Wanduhr 2653 s (44 Min.)**; Kandidat 81 Tests 0 Abweichungen (bau 2028 s, ergA 1450 s, ergB 1382 s, g2 450 s, s1 296 s, t3 278 s, t2 264 s, la 264 s, sw3 182 s, sw 166 s);
pad2/pad16/pad64/pad256: je 44 Tests, 0 Abweichungen (284-296 s); Kontrolle `f8lage`: rot (`la_swap` Haenger; 3 Abweichungen), `s1` gleich.  **Mit Bauten im Lauf rund 63 Min., mit vorgebauten Varianten rund 44 Min.**
Stufe 0 danach: `pytest -m "not gast"` fuer `tests/test_plus_kregress.py` 27 bestanden; alle `tests/test_plus_*.py -m "not gast"` ohne Fehler (die Aenderung an `cpa_lauf.py` ist rein additiv: neuer Parameter `haenger=False`, Standardverhalten `subprocess.run(..., timeout=wanduhr)` unveraendert; `ausgabe["haenger"]` ist ein zusaetzlicher Schluessel).
**Funde:** (1) `la` findet F8 (Stufe 1 und `sw` nicht).  (2) `pstat -p` TI/LINK sind adressabhaengig (Normalisierung nur LAGE).  (3) Der Test `uname` der V7-Ergaenzungen erwartet den Originalkernel (BEKANNT_PLUS).  (4) xcc braucht Bauartefakte aus dem Hauptbaum.

## 12. Test `brk` (Plan 53 B1b, Fehler F5)

`mutos-plus/userspace/kregress/src/kbrk.c`, eigener Job `mem` (mit `kh_mem`), Gruppe MEM, Stufe 2.  Jeder Fall in einem Kind (Frist `alarm(20)`); gemeldet wird `accepted`, `ENOMEM` oder `destroyed`
(Kind kommt nicht heil zurueck; die Kinder melden mit ungewoehnlichen Exit-Codes, weil ein auf geloeschtem Stapel weiterlaufendes Kind sonst zufaellig "Erfolg" liefert).

| Zeile | Fall | Original | Plus |
|---|---|---|---|
| `near` | `brk` 768 B unter einer lokalen Variablen | accepted | accepted |
| `zone` | 384 B darunter (in der Schutzzone); danach Break unveraendert, `malloc`/`sbrk` gehen | accepted | ENOMEM |
| `into` | `brk` in einen belegten 2-KB-Rahmen | destroyed | ENOMEM |
| `wrap` | `brk(0xFF80)` (Original: `u_dsize` wird 0) | accepted | ENOMEM |
| `shrink` | Verkleinern, nachdem der Stapel unter den Break gewachsen ist | accepted | accepted |
| `full` | `sbrk(1024)` bis zur Ablehnung, 4 KB Stapel belegt | destroyed | ENOMEM |
| `other` | anderer Prozess danach | accepted | accepted |

*Gemessen* 2026-12-12: zweimal gleich auf dem Originalkernel; der unbehobene Plus-54d ist gegen Soll `plus` rot (`zone`, `into`, `wrap`, `full`).
**Fund am Rahmen:** `kregress.py soll` in einen schon benutzten Arbeitsordner: der Job bricht ab (`disktool get`: Zieldatei existiert), aufgenommen wird trotzdem das alte Ergebnis aus `ergebnis/`.  Je Lauf einen frischen `--arbeit` nehmen; nicht behoben.

**Eigener Job:** in `g2` war `kbrk` ein zusaetzliches Programm auf `/mnt`; `grspace`, `mntf7`, `raw`, `kons1`, `kons2` und `kh_g2` wichen dadurch ab (*gemessen* im ersten
Stufe-3-Lauf; ohne `brk` in `g2` wieder gleich).  Ein neuer Test mit eigenem Programm gehoert deshalb nicht in eine Sitzung, deren Soll Datei- oder Blockzahlen enthaelt.

Seit B1b ist die Fuellung `fdpad[140 + KREG_PAD]` (vorher 184; die Angaben in §11 gelten fuer den damaligen Stand): +44 B Code in `sbreak`, BSS-Lage unveraendert; mit 184 B haette `pad256` die Grenze D266H ueberschritten (BSS bis D290H, *gemessen*).

## 13. Test `fp` (Plan 64 U2): Gleitkomma-Emulation

Eigener Job `fp` (Gruppe FP, Stufe 2, nur `plus`-Kernel), Programm `mutos-plus/userspace/kregress/src/kfq.c` + `kfq1.s` (der Name enthaelt bewusst kein `fp`), Soll `tests/kregress/soll/plus/fp.txt`, **vom Modell erzeugt**
(`python3 -I tools/plus/fptest.py soll [--stufe 2|3]`; `tests/test_plus_fptest.py` haelt Soll und Generator gleich).  Die Befehlsworte werden als Daten in einen Codeblock gepatcht (unabhaengig vom `c1`); je Fall zufaelliger
FP-Zustand, `user`, Register r1..r14, Flags und Operandenspeicher; eine Zeile `name index signal hash` (Hash ueber FP-Zustand, Register, Flags, Speicher).  1500 Faelle der Befehlsarten + 300 rohe Befehlsworte
(8E 8F 0E 4E), dazu `odd` (Bit 0 einer Wortadresse wird ignoriert), `fork_child/parent`, `exec`, `switch_child/parent` (Prozesswechsel ueber Pipes).  Signale werden gefangen (Zeile mit Signalnummer, der
Zustand muss unveraendert sein).  *Gemessen* 2026-12-16: 74 s (Gast), gleich dem Modell; auf `mutos_1216.plus-m0b` (ohne Emulator) rot.
* **SIGBUS ist im Gast nicht ausloesbar** (ein Prozess hat seinen ganzen 64-KB-Bereich, keine Grenzen); dieser Pfad ist nur auf dem Host geprueft (`tests/test_plus_fpemu.py`, Harness mit `copyin`/`copyout` = -1).
* Stufe 3 (U3): `fptest.py soll --stufe 3` und neues Soll; die Rechenfaelle (Arten 11..15) gehen dann von SIGINS auf Ergebnis ueber.  Die Fristen (`fristen.json`) und die Zahl der Faelle sind dann anzupassen
  (der Test braucht jetzt etwa 70 s Gastzeit von 400 s Alarm).
* **Falle des Testprogramms** (*gemessen*): `longjmp` der libc laeuft die Rahmenkette ab `r14` ab; mit dem Zufallswert in `r14` hing es in einer Schleife (Fall 945).  Das Programm benutzt darum `qlong` (`kfq1.s`).
* `bauen` speichert kein Programm mehr, wenn `cc`/`as`/`ld` Fehler meldeten (`kregress.bau_fehler`, Test in `tests/test_plus_kregress.py`); vorher landete ein Programm mit undefinierten Symbolen als `fertig/*.bin`.

### 13.1 Plan 64 U3: Rechenwerk und Wandlungen (2026-12-16)

* Das Soll von `fp` kommt jetzt aus dem Modell mit `stufe=3` (die Rechenarten 11..15 liefern Ergebnisse statt `SIGINS`); das Programm ist dasselbe.
* **Job `fpa`, Stufe 3, 16 Tests `fa_*`**: `kfq g KIND SUB N` fuehrt N = 2 000 Faelle **einer** Befehlsform aus (`r`/`d`/`s` = Registerform / `d`-Speicherform / `s`-Speicherform x `fadd fsub fdiv fmul`; `il_st il_ld iq_st iq_ld` = `fldil`/`fldiq`
  nach Ganzzahl / aus Ganzzahl) und druckt je 250 Faelle eine Zeile (Zahl erledigt / SIGINS / andere Signale, Hash der Fallhashes); Soll `tests/kregress/soll/plus/fa_*.txt` aus `fptest.py gruppe`.  Gemessen: 649 s Wanduhr fuer alle 16
  (je Gruppe etwa 40 s); die Frist je Befehl (3e9 Zyklen) ist weit genug, kein Eingriff noetig.  Weil es 11 Minuten dauert, steht der Job in Stufe 3 (nicht in Stufe 2); Aufruf einzeln:
  `kregress.py lauf --stufe 3 --nur FP --kernel DATEI --referenz plus --arbeit DIR`.
* Stufe 3 insgesamt (`--lage-kontrolle` usw.) gehoert zu U5.


## 14. Stufe 3 auf `plus-u3`: drei Funde (Plan 64 U5, 2026-12-17)

Erster Lauf `work/u5/s3` (nicht geloescht).  Drei Ergebnisse waren rot oder unwirksam; Ursache und Behebung:

1. **`bau` (Fixpunkt), "Kein Platz mehr auf dem Datentraeger" beim Kopieren der Quellen von Lauf 2.**  *Ursache (gemessen/abgeleitet):* `gastlauf.lauf` legte die Markerdateien `fertig1..fertigN` auf **jede** Quelldiskette; Lauf 2 hat 36 Schritte,
   also 36 Dateien mit je einem Block und einem Inode auf Diskette 2 (Makefile, 220 440 B, mit `fpemu.s` (10 KB) am Rand der 239 KB).  Behebung (`tools/plus/gastlauf.py`): `markierungen()` legt je Diskette nur die Marker der Schritte an, die bei
   ihr eingehaengt laufen (`skript` liest `cat fertigN` immer von der gerade eingehaengten Diskette); Diskette 1: 1, 2: 3, 3: 17 Marker statt je 36.  Der Quelltext des Emulators bleibt unveraendert (Kommentare).  Nachweis: siehe unten (Fixpunkt).
2. **`xcc`: dd 7279/7280 und ed 812/11456 Byte gleich.**  *Ursache:* `mutos-plus/userspace/dd/dd.c` (`exit(1)` bei Speichermangel) und `mutos-plus/userspace/ed/ed.c` (`?MEM?`-Pruefung) sind seit Plan 53 B2a Schritt 3 absichtlich geaendert; der xcc-Vergleich geht gegen die
   ausgelieferten Binaerdateien.  Behebung (`tools/plus/kregress_last.py`): `XCC_ORIGINAL` bildet `dd` und `ed` auf die unveraenderten Quellen `tests/data/xcc_original/{dd,ed}.c` (Stand von `main`) ab, `cmd_xcc` baut sie als Variante `neu_x`
   (`pipeline.py bau --quelle neu_x=DATEI`); die Pruefung bleibt der Byte-Vergleich mit dem Original.  Host-Test `test_xcc_originalquellen_nur_an_markierten_zeilen_verschieden`: die Kopien duerfen sich von den Plus-Quellen nur in den mit
   `mutos-plus` markierten Aenderungen unterscheiden.  Die anderen neun Programme des xcc-Satzes (echo wc cat df size ls cmp date ar) sind gegen `main` unveraendert (`git diff main`).  *Gemessen* (`work/u5/xcc.log`): dd 7280/7280, ed 11456/11456 gleich.
3. **LAGE-Kontrolle `f8lage` blieb gruen ("control NOT found").**  *Ursache (gemessen):* F8 (`gastbau.md` §17) trifft nur, wenn `runout` und der Pipe-Kanal des Inode-Eintrags 46 (`inode + 46*74 + 2`, Jobfolge `la`) in derselben
   Schlafkette `(x >> 5) & 63` liegen.  Beides liegt in der BSS, die Kette haengt also vom BSS-Beginn ab (`gastbau.lage_kollision`, aus `bss.s` berechnet).  Mit dem Emulator ist Text+Daten 9720; die Kontrolle (Original-`wakeup`, +4 B) mit `KREG_PAD=132`
   begann bei 97A8: `runout` Kette 62 / Pipe Kette 61 (*berechnet*), keine Kollision, kein F8.  Mit `KREG_PAD=0` beginnt die BSS bei 9724 und beide liegen in Kette 57 (*berechnet*).  *Gemessen* (`work/u5/f8la`, Kernel `work/u5/mutos_1216.f8` = `gastbau.py bauen --var f8`,
   sha256 `bf72ebfd...6468`): Job `la` auf dem Kernel ohne F8-Behebung: `la_swap`, `la_swapps`, `la_swapreq` **Haenger**, die elf Arbeitstests und `pp pi pf` gleich; Kandidat `plus-u3` im selben Lauf gruen ("control found (red, as expected)").
   Behebung: `VARIANTEN["f8lage"]` nimmt `KREG_PAD=0` (der Kernel ist damit der von `--var f8`); `gastbau.pruefen` bricht den Bau der Kontrolle ab, wenn die beiden Ketten nicht zusammenfallen (Meldung "F8 cannot show"); Host-Test
   `test_f8lage_kontrolle_kollidiert_im_aktuellen_layout`.  *Merke:* die Kollisionslage haengt von jeder Aenderung an Text+Daten oder an `bss.s` ab; der Bauabbruch meldet es dann beim naechsten Stufe-3-Lauf statt eine tote Kontrolle zu behalten.
   Die 8FD8-Lage von 2026-12-10 (`runout` 8FF0) kollidiert mit der heutigen `bss.s` weiterhin (Ketten 63/63), nur ist sie mit dem 9720 grossen Text nicht mehr erreichbar (Auffuellung negativ).

**Rerun `work/u5/s3b` (2026-12-16/17, unbrauchbar, Ursache Ueberlast):** 65 von 100 Abweichungen auf `plus-u3`, 44 von 44 je LAGE-Variante, Jobs 5 Stunden lang ("HANG ... wanduhr").  Geprueft (*gemessen*):
(a) die Aenderung an `gastlauf.py` (`markierungen`) ist unschuldig: die CP/A-Jobs benutzen von `gastlauf` nur `skript`, und ein Host-Test (`test_marker_je_diskette_gleich_dem_skript`) zeigt, dass die Marker je Diskette genau die sind, die das Skript
liest (auch bei `wechsel`-Schritten); ein einzelner Job `s1` auf `plus-u3` mit dem heutigen Stand: 26 von 26 gleich in 7 Minuten (`work/u5/chk.log`); (b) im Gastprotokoll von `g2` (`work/u5/s3b/g2/boot/lauf.log`) laeuft der Gast mit normalem Zyklenfortschritt weiter und wartet auf `END26`, die Meldung ist `HANG ... wanduhr`
(Wanduhrkappe, nicht Zyklenkappe); `s1`, `t2`, `mem`, `fp`, `fpa` und alle LAGE-Jobs schrieben nicht einmal ein `job.log` (nie bis zum Emulatorstart gekommen).  Gleichzeitig liefen bis zu 14 Stufe-3-Jobs, die CP/A-Suite und Bauten anderer Arbeiten (Last bis etwa 13 auf 16 Kernen).
Folge: Stufe 3 nur auf einem sonst leeren Rechner starten (Absprache mit dem Auftraggeber).

**`bau_fix` im Stufe-3-Lauf `work/u5/s3c` (2026-12-17, allein auf dem Rechner, 3 369 s) -- keine Abweichung des Kernels:** die Regel `bau` vergleicht das Ergebnis des Selbstbaus mit dem Kandidaten (`plus-u3`, `54d3dfc0...`).  Der Selbstbau baut aber aus den **heutigen Quellen**, und der Baum enthaelt inzwischen Plan 62 O2
(`55387e6`, Quelleinsparungen in Segment 0): K1 = K2 = `978b421c...` (37 888 B, Text+Daten 9260), das ist `mutos-plus/disks/gebaut/mutos_1216.plus-o2`.  Die Zeile `FIXPUNKT: ja` (K1 == K2, `cmp` im Gast, Arbeitstests) belegt, dass der Selbstbau den heutigen Stand Bit fuer Bit reproduziert; dass er
nicht den aelteren Kandidaten trifft, ist die erwartete Folge des Quellstands.  Den Fixpunkt fuer genau `plus-u3` zu zeigen, haette einen Lauf mit den Quellen von `17a266c` (`git worktree`) gebraucht; er wurde begonnen und auf Weisung des Auftraggebers nicht zu Ende gefuehrt (*nicht gemessen*).
Regel fuer kuenftige Laeufe: bei Stufe 3 den Kandidaten aus demselben Quellstand bauen wie der Baum, in dem der Fixpunkt laeuft.
Ergebnis Stufe 3 (`work/u5/s3c.log`): Kandidat 100 Tests, 1 Abweichung (`bau_fix`, wie beschrieben); `pad2 pad16 pad64 pad256` je 44 Tests, 0 Abweichungen; `f8lage` 44 Tests, 3 Abweichungen (`la_swap`, `la_swapps`, `la_swapreq`: Haenger) = Kontrolle gefunden.

**Stufe 3 auf dem kopt-Standardkernel (Plan 62 O8, 2026-12-18, allein auf dem Rechner, `work/s3k/lauf.log`, 4 375 s):** Kandidat `plus-l1kopt` (sha256 `9f834eaf...9456`, = `gastbau.py bauen` ohne Optionen) 100 Tests, 0 Abweichungen (Fixpunkt eingeschlossen); `pad2 pad16 pad64 pad256` je 44 Tests, 0 Abweichungen.  Die Kontrolle `f8lage` liess sich nicht bauen: `-DKREGV_F8` nahm `slp.c` das `-DPLUSCFG` weg, seit O2 stehen dort aber weitere Einsparungen unter `PLUSCFG` (Binden: `_xlock _xunlock _sureg` undefiniert).
Behebung: `KREGV_F8` ist ein eigener Schalter in `slp.c` (nur die Neubeginn-Behebung aus Plan 54d haengt daran, Makro `WAKEFIX`), `VARIANTEN["f8"]`/`["f8lage"]` behalten `-DPLUSCFG`; Host-Test `test_stufe0_verdorbene_varianten_stimmig` verlangt das.  Das liess Diskette 2 ueberlaufen (`slp.c` +183 B: 461 Datenbloecke, 460 gingen noch, `work/f8fix/none.log` "Kein Platz mehr"); `text.c` wird deshalb mit `mk1` auf Diskette 1 uebersetzt (440/441 Bloecke), Waechter `test_quelldisketten_haben_platzreserve` (hoechstens 450 Bloecke je Diskette und Variante).
Nachmessung (`work/f8fix`): Standardbau weiter `9f834eaf...9456`; `f8lage` Text+Daten 877A, `runout` und Pipe-Kanal in Kette 60; `s1` 26 gleich, `la` **rot** (`la_swap` Haenger, `la_swapps`/`la_swapreq` nicht gelaufen) = Kontrolle gefunden.

**Stufe 3 nach Plan 65 L4 (2026-12-19, `work/l4v/s3`, 4 985 s):** Kandidat `plus-l4kopt` (sha256 `6e38118d...`) 100 Tests, `pad2 pad16 pad64 pad256` je 44 Tests, **0 Abweichungen**.
Die Kontrolle `f8lage` wurde nicht gebaut: mit `KREG_PAD=0` lagen `runout` und der Pipe-Kanal nach dem um 156 B gewachsenen BSS in Ketten 7/6 (Bauabbruch von
`gastbau.pruefen`, wie vorgesehen).  Behebung: `VARIANTEN["f8lage"]` nimmt `KREG_PAD=20` (Mitte des Fensters 12..26, beide Kette 7); Nachlauf `work/l4v/s3f8`:
`la_swap` **Haenger**, `la_swapps`/`la_swapreq` nicht gelaufen, "control found (red, as expected)".  Waechter `test_f8lage_kontrolle_kollidiert_im_aktuellen_layout`
rechnet die frueheren Lagen jetzt mit der BSS vor L4.
**Referenz `plus` maskiert TI und LINK von `pstat -p` immer** (`bewerten_test`, `dab28c6`): Stufe 2 auf dem L4-Kernel zeigte nur `pp` mit einem LINK ungleich 0
bei `init` (Nachbar in der Schlafkette), also dieselbe Adressabhaengigkeit wie bei LAGE.  Die Plus-Kernel teilen die Sollausgaben, ihr BSS aendert sich aber mit
Schaltern und jedem Paket.  Gegen die Referenz `original` wird die Spalte weiter verglichen; Test `test_referenz_plus_maskiert_adressabhaengige_spalten`.

**Stufe 3 auf `plus-p5` (RTC und GIDE, 2026-12-22, `work/merge/`, *gemessen*):** Hauptlauf 99 von 100 gleich (Selbstbau-Fixpunkt ja), `pad2/16/64/256` je 44 von 44 gleich, Wanduhr 8 468 s neben anderer Last.  Zwei Teile hatten nichts bewiesen und liefen nach der Korrektur einzeln nach:
* **`last_xcc` war nicht gelaufen:** in einem frischen Worktree fehlen die nicht eingecheckten Gastbauten `mutos-plus/userspace/cc/work/bau/xcc_c2_s.bin` und `mutos-plus/userspace/c2/work/bau/{c2x,c2xc1,c2xed}_c2.bin`; aus dem Haupt-Checkout kopiert (Quellen gleich).
  Danach `date` 961 von 5 758 Byte gleich, weil die plus-Fassung (Plan 50 R4) gebaut wurde: `XCC_ORIGINAL` enthaelt jetzt auch `date`.  Ergebnis 11 von 11 Programmen bytegleich.
* **Kontrolle `f8lage` blieb gruen:** Text+Daten ohne Auffuellung jetzt 8D36, mit `KREG_PAD=28` Ketten 43/42.  `KREG_PAD=40` (Fenster 34..48, Ketten 43/43): `la_swap` **Haenger** (1,0 Mrd. Takte ohne Marke), Kontrolle rot wie verlangt; `plus-p5` im selben Lauf gleich.

**Stufe 3 auf `plus-p6` (Behebung F9, 2026-12-23, `work/p6/st3.log`, 4 855 s, *gemessen*):** Kandidat `plus-p6` (sha256 `c6597215...`) 100 Tests, `pad2 pad16 pad64 pad256`
je 44 Tests, **0 Abweichungen** (Selbstbau-Fixpunkt eingeschlossen).  Kontrolle `f8lage`: `la_swap` **Haenger**, `la_swapps`/`la_swapreq` nicht gelaufen, rot wie verlangt;
`KREG_PAD=40` gilt weiter.

## 15. Stufe 3 fuer den EM1024-Kernel (Plan 61 T8, 2026-12-24)

* **Aufruf:** `kregress.py lauf --stufe 3 --kernel DATEI --referenz em1024 --lage-kontrolle --arbeit DIR`.  Die Referenz waehlt die Karte `em1024+mapper`, baut Lagevarianten und
  Fixpunkt mit `--ziel em1024` und startet LAST ueber CP/A (`kregress_last.py --em`; der UDOS-Lader kann den Kernel nicht starten).  Bei `plus`/`original` unveraendert.
* `--lage-kernel DIR` erwartet Dateien `mutos_1216.kreg-<variante>`.  `--nur LAGE` wertet bei den Varianten nur die 17 Tests von `la` aus, nicht `s1`.
* **Lagekontrolle `f8lage`:** im EM1024-Kernel liegt die Inode-Tabelle fest (6880H), nur `runout` wandert mit der Auffuellung.  Die Last benutzt dort den Inode-Eintrag **34**
  (*gemessen* an der Spalte WCH; EM256: 46).  `KREG_PAD=800` (Fenster 784..815) legt beide in Kette 18.  Gegenprobe: dieselbe Auffuellung mit richtigem `wakeup` ist 44/44 gleich.
* **Bekannter Unterschied `kstat`** (`BEKANNT_EM1024`): die Aufnahme stammt von einem Kernel ohne Zaehler (Meldung, Exit 1); der EM1024-Kernel gibt sie aus.  Verglichen wird das
  Format per Muster, nicht die Werte.  Keine neuen Sollwerte.

**Ergebnis** (*gemessen*, Logs `work/plan61/t8`), **zusammengesetzt aus Hauptlauf und Nachlaeufen**, kein einzelner durchgehend gruener Lauf:

| | EM256 `c6597215...` (= `plus-p6`) | EM1024 `85134ac4...` |
|---|---|---|
| Kandidat | 99 von 100 gleich; `last_xcc` nachgeholt (Bauartefakte fehlten im Worktree), gleich | 99 von 100 gleich; `last_erga` nachgeholt (Regel fuer `kstat` ergaenzt), gleich |
| `pad2 pad16 pad64 pad256` | je 44 Tests, 0 Abweichungen (nachgeholt: Dateinamen) | je 44 Tests, 0 Abweichungen |
| `f8lage` | rot (`la_swap` Haenger) | rot (Haenger bei `fork` in `s1` und `la_swap`) |

Fuer den EM256-Kernel gibt es den durchgehenden gruenen Lauf vom 2026-12-23 (oben).  Eine Wiederholung in einem Durchgang entfiel auf Anweisung des Projektinhabers.
**Ueberlast:** ein erster Lauf war unbrauchbar, weil die CPU neben anderen Sitzungen bei 100 Grad drosselte (`m80` ueber 60 s).

## 16. Sicherheitsnetz fuer den Umbau der Speicherverwaltung (Plan 68, 2026-12-25)

Pruefung der Aenderungen aus Plan 61 und Plan 68 K0 (*gelesen*, nicht mit `cover` gemessen): Kernelanlauf, `mapinit`, Tabellengroessen und Zaehler waren abgedeckt; kein kregress-Test nutzte
die Segmente 4..14, und es fehlten `ptrace`, der Inhalt der core-Datei, u-Daten ueber Swap, `sbrk`, die Argumentgrenze, falsche Zeiger und Roh-E/A unter Swaplast.  Neu (`stufe_p68()` im Katalog):

| Stufe, Job | Tests | Gegenprobe (`gastbau.py --var`), rot |
|---|---|---|
| 1, `um` (neben `s1`) | `umem`: Daten, BSS, Heap, Stapel, Register, u-Daten ueber `fork`, viele Wechsel und Swap | `swshort`, `swapseg` (EM1024) |
| 2, `mm` | `sleep` tiefe Schlaefer; `grow` `sbrk`; `args` argv-Grenze | `pipew`; `nozero`; `ncargs` |
| 2, `mm` | `badptr` falsche Zeiger; `ptrace`; `corefile` Inhalt | `iomodd`; `pokeoff`; `coreu` |
| 2, `mm` | `phys` Roh-E/A; `kh_mm` Pruefung der Disketten | `physseg` (EM1024); `kh_mm` ohne |

* Die Programme pruefen nur von aussen Sichtbares, nicht die Umsetzung im Kernel.  Soll vom Originalkernel aufgenommen.
* Eigene Jobs, weil weitere Dateien auf `/mnt` und `/tmp` die Ausgaben von `b1`, `b6` und `pi` veraendern.
* *Gemessen* mit dem Emulator nach M0 (`8b823279`): `plus-p7` und `plus-p7-em1024` je Stufe 1 27 Tests, `mm` und `exec` 9 Tests, 0 Abweichungen.
* **Swap der Diskette:** 244 Bloecke; speicherhungrige Tests laufen dort leicht in `panic: out of swap space` (V7-Verhalten).

**Nicht abgedeckt:** dass ein Prozess waehrend Roh-E/A nicht ausgelagert wird (Kernel ohne `SLOCK` in `physio` blieb bei `phys` gruen); Ueberlauf des Swaps als eigener Test.
`badptr` haelt fest, dass beide Kernel Zeiger in die Luecke zwischen Daten und Stapel annehmen; mit Plan 68 M2 aendert sich das auf der EM1024 (eigenes Soll).

## 17. Stufe 3 nach Plan 68 (M7c, 2026-12-26, *gemessen*)

Kernel `plus-p7` (EM256, `fe216f6c...`, 3 954 s) und `plus-m7-em1024` (`36a73852...`, 3 861 s), nacheinander, sonst leerer Rechner; danach die betroffenen Jobs einzeln wiederholt.
Alle Lagevarianten `pad2 pad16 pad64 pad256` und die Selbstbauten bytegleich in Ordnung.  Keine Abweichung lag am Kernel:

* **`swap` auf Typ 1 (EM256) blieb stehen:** das Lastprogramm `swl.c` war fuer die EM1024 gewachsen, vier Kinder passten nicht mehr in 244 Swapbloecke (V7: Swap voll).  Neues Programm: auch in den
  Wiederholungen Stillstand, frueheres Programm zweimal gruen.  Der Zusatz steht jetzt unter `FAT` und wird nur fuer die EM1024 uebersetzt (`swap_last.swl_c`).
* **`last_xcc`:** `size` ist in plus seit Plan 68 F1 ein anderes Programm; verglichen wird der Originaltext (`tests/data/xcc_original/size.c`).  Die Bauartefakte (§12) fehlten wieder im Worktree.
* **`bau_fix` (EM1024):** K1 = K2 bytegleich; danach stuerzte in `b9` der ausgelieferte `c2` ab.  Die Arbeitstests bekommen jetzt die usr-Diskette mit dem plus-`c2`; die Plattenbauten
  laufen ohne `MUTOS_USR_DISK`, weil sie diese Variable ablehnen.
* **`find`, `fsck`, `quot` (EM1024)** zeigen Groesse und Rechte dieses `c2`; erlaubt sind genau diese Stellen (`kregress_last.C2_EM1024`).
* **`f8lage` (EM1024):** Fuellung 1584 statt 768, sonst liegen `runout` und der Pipe-Kanal in verschiedenen Ketten.
* **`b6` in `pad2` und `pad16` (EM256):** die Uhrzeit wich reproduzierbar um 1 s ab.  Diese Kernel sind schon beim Anmelden 0,3 s spaeter, der Abstand waechst nicht;
  `date` fiel ueber die Sekundengrenze.  Die letzte Sekundenziffer wird nicht mehr verglichen.

## EM1024 mit 4 MB (Plan 71 C4, 2026-12-28)

`--em em1024+mapper+4m` vergleicht zuerst mit `tests/kregress/soll/em1024-4m` (nur die `mem`-Zeile weicht ab).  `umem`, `sleep`, `ptrace`, `phys` und als Folge `kh_mm` brauchen Speicherdruck und
weichen auf 4 MB ab; dafuer den Kernel mit `gastbau.py --var hochmem` bauen (nur die oberen 228 Seiten): Jobs `um` und `mm` damit ohne Abweichung.  Die LAST-Jobs laufen fest auf der 1-MB-Karte.

## EM1024 mit Plattencache (Plan 71 C5, 2026-12-28)

Ab `plus-m11-em1024`: `mem = 815104` (1 MB), `2039808` (4 MB).  `swap` hat auf 1 MB 12 statt 14 Kinder (die Last richtet sich nach dem freien Speicher); eigene 4-MB-Sollwerte auch fuer `b6`, `b9`, `swap`.

## LAST: Auswahl statt aller Programme (Projektinhaber, 2026-12-30)

Seit Plan 71 E1 und E2 hat `userspace/ergaenzung` 102 Programme (vorher rund 60); `ergA` und `ergB` erreichten in 5 400 s nur 77 davon und wurden abgebrochen.
Stufe 3 prueft den Kernel, nicht die Programme: jetzt 20 Programme, die verschiedene Teile des Kernels benutzen (`kregress_katalog.ERG_AUSWAHL`, dort steht je Programm der Grund).
Reine Textfilter, Spiele und Rechenprogramme entfallen.  **Alle Programme** laufen weiter mit `tests/test_erg.py` (Gast), wenn sich ein Programm, die libc oder der Compiler aendert;
mit einem bestimmten Kernel: `kregress_last.py erg --kernel DATEI --arbeit DIR` ohne Namen.
`phys` begrenzt die Last seit demselben Tag auf 40 Prozesse (mit 4 MB forderte sie 61 bei `NPROC` 50, und der Test wartete endlos).

## Abnahme von `plus-p10` und `plus-m13-em1024` (Plan 71 C8, 2026-12-30, *gemessen*)

| Pruefung | `plus-p10` (EM256, `f3f72a7c...`) | `plus-m13-em1024` (`eb525a16...`) |
|---|---|---|
| Stufe 3, Kandidat | 110 Tests gleich; `t3` und `xcc` einzeln wiederholt (Rechner ueberlastet, Bauartefakte fehlten) | 108 von 110 gleich, dazu die Programme (`ergA`/`ergB`) einzeln |
| Programme (LAST) | alle 102 | die 20 der Auswahl; `kstat` mit ergaenztem Muster (Zeilen des Plattencaches) |
| Selbstbau, Host-Bau, Diskettenbau | bytegleich | bytegleich; baut auch `plus-p10` bytegleich |
| `pad2` `pad16` `pad64` `pad256` | je 44 Tests, 0 Abweichungen | je 44 Tests, 0 Abweichungen |
| Kontrolle `f8lage` | rot (`la_swap`) | rot (`la_swap`, dazu `pf`, `proc`, `fork`: die umgebaute Kontrolle haengt frueher) |
| Stufe 2 mit 4 MB | - | `umem`, `sleep`, `ptrace` nur mit `hochmem` gleich, `b6` (Uhrzeit) einige Sekunden spaeter, sonst gleich |

Emulator (Zweig `plan71-em4mb`): Regression 5 251 Faelle gruen (ein Fall nach Zeitablauf unter Last wiederholt), Diskettentests 101 gruen; P8000/WEGA, Formatmatrix und Windows-Bau nicht gelaufen.

## Startsystem aus einem festen Stand der Workbench (2026-12-30)

`cpa_system.py` baut CP/A aus dem Commit `WB_STAND` der CPA_Workbench (`git archive`), nicht mehr aus deren Arbeitsbaum.  Ein Umbau dort hatte waehrend einer Stufe 3 alle spaeter gestarteten
Sitzungen beendet ("@OS.COM differs").  `CPA_WORKBENCH` nimmt weiterhin den genannten Baum, wie er ist.

## `phys`: hoechstens 16 Lastprozesse (2026-12-30)

Mit 4 MB blieben alle 40 Lastprozesse im Speicher und ueberlasteten den Prozessor; der Pruefprozess verhungerte (`fehler.md` §4).  Ob `phys` durchlief, hing vom zeitlichen Ablauf ab.
Mit `MAXHOG` 16 *gemessen*: `plus-m15-em1024` auf 4 MB 325 Mio. Takte, auf 1 MB unveraendert 697 Mio. (dort forderte der Test nie mehr als 16), `plus-p10` ohne Abweichung.

## `fair`: rechnende Prozesse kommen alle dran (Plan 71 S1, 2026-12-31, *gemessen*)

Stufe 1, eigene Sitzung, nur plus-Kernel.  8 Prozesse rechnen 45 s lang; keiner darf weniger als ein Viertel des Durchschnitts schaffen (Runden je Prozess in `fair_i`).

| Kernel | Runden je Prozess | Ergebnis |
|---|---|---|
| `plus-m15-em1024` | 189 151 **18** 264 264 264 264 264 | rot |
| `plus-m16-em1024` (`41f9e3e8...`) | 189 189 189 206 226 226 226 226 | gruen |
| `plus-p10` | 188 244 293 263 239 236 230 222 | gruen |
| `plus-p11` (`e5a5198e...`) | 181 260 287 257 250 251 215 212 | gruen |

**Grenze:** fuer den EM256-Kernel gibt es keinen Test, der ohne die Aenderung rot ist.  *Vermutung:* dort sind zu wenige Prozesse zugleich im Speicher, und das Auslagern mischt die Reihenfolge.  Mehr Prozesse gehen nicht:
bei 10 scheiterte auf beiden EM256-Kerneln ein `fork`.
Grund ist der Swap, nicht `NPROC` 30: der EM256-Kernel haelt 4 Prozesse im Speicher (`NSLOT`), alle weiteren liegen im Swap, auf der Diskettenwurzel (Typ 1) 244 Bloecke.  *Gemessen* mit einem kleineren Programm:
12 Kinder, das 13. `fork` liefert `ENOMEM`; ob die Kinder schlafen oder rechnen, aendert nichts.  Mit der Wurzel auf der Festplatte sind es 2048 Swapbloecke (`rk.c`, `swapcfg`), *gemessen* 25 Kinder, dann `EAGAIN`: mit den 5 anderen
Prozessen ist die Tabelle (`NPROC` 30) voll.

## Startsystem aus der Ablage (2026-12-31)

Jede Gastsitzung baute CP/A neu; auf einem ueberlasteten Rechner brach das an der 120-s-Grenze des Workbench-Baus ab.  `cpa_system.os_com()` nimmt jetzt `work/cpaablage/<sha1>`, nur mit der festgeschriebenen Groesse und
SHA-1; `cpa_system.py pruefen`/`bauen` bauen immer neu, ebenso ein gesetztes `CPA_WORKBENCH` und `MUTOS_ABLAGE=0`.  Grenze je Baubefehl jetzt 900 s.

## Abnahme von `plus-p11` und `plus-m16-em1024` (Plan 71 S1, 2026-12-31, *gemessen*)

Gilt auch fuer C7b, D und E: der EM1024-Kernel enthaelt sie, seine Vorgaenger `plus-m14` und `plus-m15` wurden nicht ausgeliefert.

| Pruefung | `plus-p11` (EM256, `e5a5198e...`) | `plus-m16-em1024` (`41f9e3e8...`) |
|---|---|---|
| Stufe 3, Kandidat | 111 Tests gleich | 111 Tests gleich |
| `pad2` `pad16` `pad64` `pad256` | je 44 Tests, 0 Abweichungen | je 44 Tests, 0 Abweichungen |
| Kontrolle `f8lage` | rot (`la_swap`, 3 Tests) | rot (17 Tests) |
| Host-Bau, Selbstbau, Diskettenbau | bytegleich | bytegleich |
| 4 MB: `s1`, `fair`, `mm`; `um` und `mm` mit `hochmem` | - | mit `hochmem` alles gleich; ohne: `sleep`, `ptrace` (zu wenig Speicherdruck) und `b6` (Uhrzeit), wie bei `plus-m13`.  Ganze Stufe 2 mit 4 MB: zuletzt `plus-m15` |
| Start vom Plattenabbild `wurzel_start_2026-12-31_m16.img.gz` | Anmeldung, `cc`, 25 Kinder, Dateisystem fehlerfrei | ebenso mit 1 MB, 40 Kinder |
| Jobsteuerung `test_plus_d_jobs.py`, `test_plus_jobs_csh.py` | - | 24 und 15 gruen |
| `test_plus_em1024.py`, `_m0`, `_4m`; `test_plus_m4c.py` | - | 24 gruen; 15 gruen, 1 erwarteter Fehlschlag |
| `test_plus_em1024_last.py`, `_auslieferung.py` | - | 12 gruen (zwei nach Berichtigung der freien Seiten: der Kerneltext braucht seit `plus-m14` 13 Seiten) |

## Sitzungen von der Festplatte (Plan 71 T1, 2026-12-31)

`s1 um fair mm mem exec fp fpa la` starten mit Wurzel, Swap (Einheit 4), `/usr` (5) und `/tmp` (6) auf der GIDE-Platte (`tools/plus/kregress_platte.py`).  Die Einheiten sind blockgenaue Kopien der Disketten, die die
Diskettensitzung benutzt; `/mnt` bleibt Diskette (auch verlegt nur 147 statt 151 s bei `s1`).  Auf Diskette bleiben `g2 sw t2 t3 sw3` und die neue Sitzung `bt` (`boot`, `bootmsg`): sie pruefen die Diskette selbst.
`--medium diskette` stellt alle Sitzungen um; der Originalkernel laeuft immer von Diskette.

* **Sollwerte** werden von Diskette aufgezeichnet.  `platte_angleichen` gleicht nur an, was am Medium liegt: Uhrzeiten (`b5 b6 b9`), CPU-Spalte von `ps` (`b10`), Geraetenummern und Reihenfolge der Inodetabelle (`pi`),
  Swapbereich (`la_swap`).
* **Fristen** der Platte: `tests/kregress/fristen-platte.json` (`kregress.py fristen ORDNER --schreiben` trennt nach `medium` in `job.json`).

*Gemessen* mit `plus-p11`, Mio. Maschinentakte Diskette -> Platte: `s1` 4567 -> 1670, `la` 4534 -> 1317, `mm` 2281 -> 1125, `exec` 1285 -> 490, `um` 832 -> 453, `fair` 680 -> 512, `fp` 816 -> 702, `mem` 460 -> 388.
Von der Platte 0 Abweichungen: `plus-p11` und `plus-m16-em1024` in allen neun Sitzungen und `bt`; 4 MB `s1 fair bt`.  Weiter rot: `bmap`, `pipew`, `kill`, `f8lage` (beide Kernel) und `plus-m15-em1024` in `fair`.
