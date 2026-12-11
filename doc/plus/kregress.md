# Kernel-Regressionssatz (Plan 60): Bestand und Abdeckung

Stand 2026-12-11, Branch `mutos-plus`.  AP R0 aus `doc/plan/60_kernel_regression.md` §7 (nur Lesen/Messen auf dem Host, kein Gastlauf).
Dieses Dokument wird von den folgenden APs (R1..R7) um Beschreibung, Soll-Aufnahmeprotokoll und Messwerte erweitert.
Aussagen sind *gemessen* (mit Befehl), *abgeleitet* (mit Fundstelle) oder *Annahme*.

## 1. Bestand

### 1.1 Vorhandene Kerneltests

Zaehlung *gemessen* (`rg -c '^def test_' tests/test_plus_*.py`): 27 Dateien `tests/test_plus_*.py` mit zusammen 157 Testfunktionen.
Alle Gasttests tragen die Marke `gast` (Emulator noetig, sonst Skip/Exit 77).  Dauerangaben stammen aus Docstrings und `doc/plus/cpa.md`,
`doc/plus/gastbau.md` (dort jeweils mit Datum); "nicht vermerkt" heisst: in Tests und Doku steht keine Einzelmessung.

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
| `test_plus_selbstbau.py` | **Selbstbau-Waechter**: 11 Hosttests (Makefile gegen `kernel/plus`, ASCII, feste Adressen, `bewerten` trennt gut/schlecht, `wakeup` neu) + **Fixpunkt** (`-k lang`: Lauf 1 baut K1, Lauf 2 bootet K1 und baut K2, `cmp` K1 = K2, Arbeitstests) | Host / U | Fixpunkt 1690 s (gemessen, `gastbau.md` 7), Marke `K1520_PLUS=1` | Original -> Plus |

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
  * `su`: nicht vorhanden; nur als V7-Ergaenzung `userspace/ergaenzung/su/fertig/su.bin` (Quelle `original/unix-v7/usr/src/cmd/su.c`).  Ein zweiter Benutzer existiert ohnehin nicht: `etc/passwd` der Wurzeldiskette enthaelt nur `root::0:1::/:` (gemessen, Rest sind Leerzeilen).  Plan 60 §8.2 (zweiter Benutzer ueber `setuid()` im Testprogramm) bleibt damit der einzige Weg.
  * `fsck`: nur `userspace/ergaenzung/fsck/fertig/fsck.bin` (Plan 45/56); wird in `test_plus_cpa_k64.py` bereits eingespielt.  Auch nicht auf `v7erg1`/`v7erg2` (Liste in `doc/userspace/erg_e6.md`).
  * `sleep`, `nice` (Befehl), `touch`, `tee`, `grep`, `sed`, `find`, `sort`, `tail`, `uname`, `test`, `time`, `tty`: nur als V7-Ergaenzung (`userspace/ergaenzung/*`; `v7erg1`/`v7erg2` tragen laut `erg_e6.md` einen Teil davon); auf den Originaldisketten fehlen sie.
* Kernelnahe Testprogramme in C (Plan 60 §2.3) sind **neu zu bauen**: die vorhandenen C-Programme in den Tests (`K65_C`, `K64_C`, `K63_C`, `PROBE_C`, `SWL_C`, `SWV_C`) stehen als Python-Zeichenketten in den Testdateien und werden je Lauf im Gast mit `cc` uebersetzt (nicht vorgebaut).
* Bereitstellung im Gast: `gastbau.testdateien` legt `t.c`, `t2.c`, `prf.c`, die Kernelheader sowie `ps`, `pstat` (aus `cmd:bin/`) auf `/mnt` (`_cmd_programme` per `disktool get`); weitere Programme (`cmp`, `fsck`, `mkfs`, `icheck` ...) holen `k63`/`k64`/`acht` je selbst.

## 2. Abdeckung

### 2.1 Systemaufruftabelle (`kernel/conf/sysent.c`)

*Gemessen* 2026-12-11 (Python-Zaehlung der Zeilen von `struct sysent sysent[64]`):

* **64 Zeilen**, davon **15 `nosys`**, **3 `nullsys`** (Nr. 0, 38, 39), **46 Zeilen mit eigenem Handler**.
* `nosys`-Nummern: 31, 32, 40, 45, 49, 50, 51, 52, 53, 55, 56, 57, 58, 62, 63.
* Der Plan nennt "18 `nosys`": das trifft nur zu, wenn man `nullsys` mitzaehlt (15 + 3 = 18, beide ohne Wirkung).  Strenggenommen sind es 15 `nosys`; siehe §3.
* Die Spalte "Argumente" ist die Zahl aus der Tabelle; `nrarg` ist ueberall 0.  Der Kopfkommentar der Datei sagt, 6 Zeilen (31, 32, 51, 52, 53, 56) seien gegenueber V7 (58 von 64) `nosys`.  Der Vergleich mit der V7-Tabelle ist hier nicht Gegenstand.

### 2.2 Grenzwerte (`kernel/h/param.h`)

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
`tests/test_plus_kregress.py` (pytest-Huelle).  Soll-Dateien: `tests/kregress/soll/<referenz>/<test>.txt` (noch keine; Stufe 0 verlangt sie erst, wenn ein Katalogeintrag `soll=True` traegt).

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
Tests ohne Soll (`soll=False`, derzeit alle) beurteilt die Uebergangsregel `gastbau.bewerten`; Modus steht im Bericht (`regel`/`soll`).

Stufe 0 (`kregress.stufe0`, auch `pytest -m "not gast"`): Namen eindeutig und als Gastdateiname brauchbar, Gruppe/Stufe gueltig, Ergebnisdateien nicht doppelt,
Normalisierungsnamen bekannt, Soll-Datei `original` je `soll=True`-Test vorhanden, keine Soll-Datei ohne Test, `regel` ist ein `gastbau`-Test,
`fertig/NAME.bin` + `.quelle` (sha256 von `src/NAME.c`) passen -- die letzten beiden Pruefungen greifen, sobald R2 Testprogramme einfuehrt.

Abnahme R1, Gruppe ALT (14 Tests, 0 Abweichungen), *gemessen* 2026-12-11 (Arbeitsordner `/tmp/mplus/r1/`):

| Kernel | Gastlauf (Wanduhr) | Gesamt |
|---|---|---|
| Original (`mutos_1216` aus der Original-Bootdiskette, sha256 5e105bc0...) | 78 s | -- (nicht einzeln gestoppt) |
| Plus `disks/gebaut/mutos_1216.plus-54d` (sha256 fb5e0d40...) ueber `pytest` mit `K1520_PLUS_KERNEL` | 81 s | 124 s (6 Tests, inkl. Stufe 0 und Aufbau der Disketten) |

Der Gastlauf ist damit deutlich kuerzer als die ~5 Min. der Planannahme; die Dauer wird mit R2/R3 (mehr Tests) wachsen.

## 6. Testprogramme I: PROC, SIG, PIPE, MEM (AP R2)

Stand 2026-12-11.  Quellen `userspace/kregress/src/*.c` (K&R-C fuer das MUTOS-`cc`, ASCII, Englisch), gebaute Binaerdateien `userspace/kregress/fertig/NAME.bin` +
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

Hilfsmittel: das Gast-`libc` hat kein `getppid` (nur `getpid`, der Wert in `r5` geht verloren); `src/kgetppid.s` (3 Befehle, gleiche Form wie `userspace/libc/getpid.s`)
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
