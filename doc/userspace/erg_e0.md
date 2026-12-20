# E0: Rahmen fuer die V7-Ergaenzungen (Plan 45)

Ergaenzung, V7-Quelle, **keine Originalreferenz** -- die Programme sind nie "rekonstruiert".  Vertrag: `doc/plan/45_v7_ergaenzungen.md` Abschnitt 7.
Umsetzung: `tools/userspace/erg.py` (nutzt `uspace.gast_bauen` und `gast_as.gast_befehle`; `pipeline.py`/`uspace.py` unveraendert).

## Aufrufe

```
python3 -I tools/userspace/erg.py bau   NAME [--parallel N]   # Gast: cc -O -s -> userspace/ergaenzung/NAME/work/bau/NAME.bin, NAME.err
python3 -I tools/userspace/erg.py test  NAME                  # baut bei Bedarf, fuehrt test/befehle.sh im Gast aus, vergleicht
python3 -I tools/userspace/erg.py alles NAME...               # bau + test, Ergebniszeile je Programm: B | T | N
python3 -I -m pytest tests/test_erg.py                        # alle userspace/ergaenzung/*/test (Marke gast)
```

Exit: 0 gleich/gebaut, 1 Abweichung oder kein Binary, 77 Emulator fehlt (`K1520EMU=/home/olliy/projects/a5120emu`).
`alles` meldet B (Bau und Test gruen), T (gebaut, Test weicht ab), N (Bau fehlgeschlagen); X (ausgelassen) traegt der Agent in seine Doku ein.

## Eingecheckte Bauergebnisse (mutos-plus, 2026-12-07)

Ein Gastbau dauert Minuten (alle 39 und `libl.a`: 24 Min. Wanduhr bei 4 gleichzeitigen Bauten, gemessen 2026-12-07), deshalb liegt je Programm das Ergebnis eingecheckt in
`userspace/ergaenzung/NAME/fertig/NAME.bin`, daneben `NAME.quelle` mit zwei Zeilen: sha256 ueber alle Quellen des Baus (`.c`/`.h` des Ordners,
`dateien` und `header` aus `erg.json`, `flags`; `erg.quellhash`) und `werkzeug <sha256>` der Gast-Werkzeugkette (`erg.werkzeug_hash`: alle Dateien
der `usr`-Diskette, die der Gastbau einhaengt -- `cc`, `c0`, `c1`, `c2`, `cpp`, `as`, `ld`, `libc.a`, `include/` --, dazu `bin/ar` der `cmd`-Diskette;
Lesen mit `k1520disktool get`, ca. 0,3 s).  `lex/fertig/libl.a` entsprechend (`libl.a.quelle`: V7-`lex/lib`-Quellen + Hash von `ranlib`, Werkzeugkette).

* `bau`, `test`, `alles`, `bau_v7erg.py`, `erg_yacc.py`, `vmake_gram.py`, `tools/plus/gastbau.py` nehmen das eingecheckte Binary, wenn beide Hashes
  zum aktuellen Stand passen (`erg.bereitstellen`), sonst bauen sie im Gast.  `--neu` erzwingt den Gastbau.  Wechselt die `usr`-Diskette (z. B. auf die
  rekonstruierte Werkzeugkette), gelten alle eingecheckten Builds als veraltet.
* Nach einer Quellaenderung: `erg.py bau NAME --neu`, dann `erg.py ablegen NAME` (prueft, dass `work/bau/NAME.bin` aus genau diesen Quellen stammt) und committen.
  `erg.py stand` zeigt je Programm `aktuell`/`veraltet`/`fehlt`; der Host-Test `test_ergaenzung_fertig_aktuell` schlaegt bei einem veralteten Binary an.
* Ohne Emulator vergleicht `erg.py stand` (und der Host-Test) nur die Quellen und sagt das.  Stand 2026-12-07: die `usr`-Diskette ist
  `a5120emu: disks/a5120_16_MUTOS/a5120_mutos8000_usr_mfm.hfe`; `cc c0 c1 c2 cpp as ld libc.a` darauf sind bytegleich zum Archiv
  `mutos8000/disks/original/a5120_mutos8000_best_usr.zip` (*gemessen*, sha256), also die Original-Werkzeugkette.

## Ordner je Programm

`userspace/ergaenzung/NAME/`: `NAME.c` (oder mehrere `*.c`/`*.h`, dann alphabetisch einzeln `-c` und gelinkt), `erg.json`
(`header` relativ zu `original/unix-v7/usr/include`, flach neben die Quelle auf `/mnt`; `flags`; `quelle`), `test/befehle.sh`,
`test/erwartet.txt`, `test/herkunft.txt`, optional `test/eingabe/*`.  `work/` ist git-ignoriert.  Programmname hoechstens 9 Zeichen
(`NAME.err2` muss in 14 Gastzeichen passen).
Seit Plan 56 (2026-12-07): `erg.json` `module` = Liste der `.c`, die uebersetzt werden (Linkreihenfolge wie angegeben); die anderen `.c` des
Ordners werden von ihnen per `#include` eingebunden und liegen wie Kopfdateien daneben (`lpd`: `daemon.c`, `daemon0.c`).  `werkzeuge` aus der
`cmd`-Diskette: `bin/NAME`, sonst `etc/NAME` (`mkfs`, `clri` fuer den `fsck`-Test).

## Ablauf des Tests (gemessen)

Eine Emulator-Sitzung (Platten als Kopien): A = leeres `/tmp`, B = `usr`, C = `root`, D = Quelldiskette = `/mnt` mit dem Binary
(Ausfuehrbit 0755), `befehle.sh` und den Eingaben.  Befehle im Gast: `cat /mnt/e_X >/tmp/X` je Eingabedatei, dann
`cd /tmp; PATH=/mnt:/bin:/usr/bin sh /mnt/befehle.sh >/tmp/aus.txt 2>/tmp/aus.err`.  Verglichen wird nur die Standardausgabe
(CR werden entfernt); Standardfehlerausgabe liegt in `work/test/NAME.stderr`, das Ist in `work/test/NAME.ist`.

Grenzen fuer Testskripte (*gemessen am Aufbau*, nicht jedes Werkzeug einzeln geprueft): im Gast sind nur die Platten `root` und `usr`
eingehaengt, also keine `cmd`-Befehle (`echo`, `cp`, `wc`, `rm`, `mkdir` ...).  Verfuegbar: `sh` (mit Pipes, Umlenkung), `cat`, `ls`, `date`, `stty`,
`sync`, `cc`/`as`/`ld`, das Testprogramm.  Eingaben also als Dateien unter `test/eingabe/` liefern, nicht per `echo`.
Dateinamen auf `/mnt` werden bei 14 Zeichen abgeschnitten (Eingabe-Praefix `e_`, daher Eingabenamen mit hoechstens 12 Zeichen).
*Annahme/Luecke:* die Gastzeit wird nicht auf 1987 gestellt (nur fuer `make`-Tests noetig; die Quellplatte traegt mtime 1987).

## Nachweis an zwei Programmen (gemessen)

| Programm | V7-Quelle | Bau | Test | Ergebnis |
|----------|-----------|-----|------|----------|
| basename | `cmd/basename.c`, unveraendert | 2154 B, 37 s | gleich (9 Faelle) | B |
| tee | `cmd/tee.c`, unveraendert, Zusatzheader `errno.h` | 1240 B, 39 s | gleich (3 Laeufe, 40 Zeilen = 1,2 KB, ueber die 512-Byte-Puffer) | B |

* `tee` braucht `errno.h` (fehlt in `/usr/include`, Fehler ohne: `Can't find include file errno.h`); aus V7 flach daneben gelegt (`erg.json`).
* Erwartung: GNU coreutils 9.7 auf dem Host (`sh befehle.sh > erwartet.txt`), Herkunft in `test/herkunft.txt`.  Nur Faelle, in denen V7 und GNU gleich
  arbeiten (V7-`basename` ohne Argument gibt eine Leerzeile, GNU einen Fehler -- nicht getestet; ebenso Suffix = ganzer Name).
* Der Bau ist hier ohne Quelltextaenderung gelungen, also keine `Differs from V7`-Kommentare.
