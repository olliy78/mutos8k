# W9a: Selbsthosting-Beweis, erster Schritt (Plan 52)

Stand 2026-12-10, Branch `us-wk-w9a`.  Alles *gemessen* (`K1520EMU=/home/olliy/projects/a5120emu`), soweit nicht als *Annahme* markiert.

## 1. Ergebnis

* Eine `usr`-Diskette **A**, deren Werkzeugkette (`cc cpp c0 c1 c2 as ld`) und eine `cmd`-Diskette, deren `ar nm size strip` die **im Gast gebauten** Binaries (`userspace/NAME/work/bau/neu_x.bin`) sind, liefert:
  * **Kernel** (`gesamtbau.py --uebersetzen --xcc --stufe 1 --boot`): 230/230 Funktionen, `Gesamt: BYTEGLEICH (0 Byte ungleich)`, Boot-Test ok -- mit A und mit B.
  * **Stichprobe** `bau sh|ed|ls --xcc --libc alt` + `vergleich`: **BYTE-IDENTICAL** (sh 18280 B mit `--variante v7fix`, ed 11456 B, ls 8244 B) -- mit A und mit B.
* Disk **B** = A + `libc.a`, `crt0.o`, `mcrt0.o` aus unseren Gliedobjekten: **gleiche Ergebnisse** wie A (Kernel, sh, ed, ls).
* Alle 11 Werkzeug-Binaries waren vor dem Einbau **bytegleich** zum Original (`cmp` in `w9.py`), die Disketten sind also ein Gleichheitsbeweis der Kette, kein Ersatz durch Abweichendes.  (Gleichheit der Binaries ist die Voraussetzung; der Beweis ist, dass die Disketten aus *im Gast gebauten* Dateien entstehen und dasselbe tun.)

## 2. Werkzeug

    python3 -I tools/userspace/w9.py --check                    # Selbsttest (Austausch einer Datei auf Kopie: Modus/uid/gid/mtime bleiben); Exit 77 ohne Emulator
    python3 -I tools/userspace/w9.py bau --work mutos8000/userspace/w9/workB   # usr_A.hfe, usr_B.hfe, cmd_A.hfe + cmp-Tabelle

* Werkzeugdateien liegen auf `usr` (`bin/cc bin/as bin/ld lib/cpp lib/c0 lib/c1 lib/c2 lib/libc.a lib/crt0.o lib/mcrt0.o`) und `cmd` (`bin/ar bin/nm bin/size bin/strip`); `cc1`/`cc2` sind Teilmengen-Kopien derselben Dateien (vom Gast-Weg nicht benutzt).
* Ein Binary wird nur eingebaut, wenn es dem Original gleicht; sonst bleibt das Original und die Tabelle sagt es.  Alle 11: `identical, replaced`.
* Modus, uid, gid, mtime der Originaleintraege werden mit `k1520disktool attr` wiederhergestellt (rm + put).  Dateien unter `disks/` werden nie angefasst.
* **Haken** (Standard unveraendert): `tools/kernel/gast_as.py disk()` liefert bei gesetztem `MUTOS_USR_DISK` / `MUTOS_CMD_DISK` diese Abbilder statt `usr`/`cmd`.  `gesamtbau.py`, `pipeline.py bau` (auch `--xcc`, das darauf seine Kopie mit `xcc`/`c2x` anlegt) und `uspace.py` kommen alle ueber `gast_as.disk`.  `pipeline.py holen`/`vergleich` lesen weiter die echten Originale (`emu.mutos_disk`).
* Sitzungsskripte: `mutos8000/userspace/w9/{prog,chainB,libctest}.sh`; Protokolle `mutos8000/userspace/w9/*.log`, `lt/`.
* **Wichtig fuer `--xcc`**: `xcc_usr` ersetzt dort `lib/libc.a` auf der Kopie durch ein Ein-Glied-Archiv (4 KB frei auf `usr`), die `--xcc --libc alt`-Laeufe (und der Kernel, der gar nicht gegen libc linkt) pruefen also **nicht** unsere libc.  Dafuer Abschnitt 4.

## 3. libc B gegenueber dem Original

Quellen: `wk_w8.py holen`, `cbau`, `sbau` (Gast, 445+370+168+96 s), `ssau/mbau popen system` (Regel R130, 25+31 s), `sbau crt0 mcrt0`.

* `libc.a` B: **70966 B** statt 71914 B (-948 B, nur Symboltabellen der A-Glieder), 140 Glieder, Reihenfolge/Namen/Kopfdaten wie Original (Strukturwaechter ok), **111 Glieder bytegleich**, 29 nicht (E: Wert der `~f`-Symbole; A: `fltpr ecvt atof frexp ldexp`: Symboltabellenreihenfolge).  Das Archiv als Ganzes ist daher nicht G; der Byteunterschied der Gesamtdatei (~31000 B) ist durch die Verschiebung nach dem ersten kleineren Glied aufgeblaeht und nicht aussagekraeftig.
* `popen` und `system` liefert der Gast-`cc` ohne Regel um 2 Byte falsch (R130, `wk_w8.md` Befund 2); fuer B wurden sie ueber `ssau`/`mbau` gebaut: `system` G, `popen` E.  `ecvt`/`atof` als C unuebersetzbar (Gast-c1), B nimmt die Datenwort-`.s` (A).
* `crt0.o`, `mcrt0.o`: gleiche Groesse (200/548 B), je **2 Byte** anders (Wert der Abschnittssymbole, Klasse E, wie `wk_w8.md`).

## 4. Frage: bleiben Programme mit nicht-G-libc bytegleich?

Messung ohne `--xcc` (damit `libc.a` der Diskette wirklich gelinkt wird): `pipeline.py bau NAME` mit Originaldiskette und mit B, die beiden `neu.bin` verglichen (`libctest.sh`):

* `ls` (9620 B), `ed` (11410 B), `od` (6918 B): **Original-libc == B-libc, bytegleich** (`cmp`).  (Diese Baeume sind ohne `--xcc` nicht gleich dem Original-Programm -- bekanntes c2-Modellthema --, aber untereinander gleich.)
* Aussagekraft: E-Glieder unterscheiden sich nur im `~f`-Symbolwert, den `ld -s` mit den Symbolen entfernt; **Annahme**: dasselbe gilt fuer A-Glieder (Symbolreihenfolge, `ld -s`).  Gemessen nur an den drei Programmen; welche der 29 nicht-G-Glieder dort tatsaechlich gelinkt wurden, ist nicht ausgewertet (offen).

## 5. Dauern

Kernel A 403 s inkl. Boot (73 s), Kernel B 381 s (Boot 65 s) -- deutlich unter den erwarteten 25 min.  `bau sh --xcc` 553-621 s, `ed` 149-151 s, `ls` 48-49 s.  libc-Bau gesamt ca. 18 min.

## 6. Offen

* `popen`/`system` ohne R130-Modell nicht bytegleich (nur ueber `mbau` im Host-Modell) -- fuer ein vollstaendiges Selbsthosting der libc braucht es die c2-Quelle (W5/W10).
* libc als ganzes (29 nicht-G-Glieder) und `crt0.o`/`mcrt0.o` bleiben E/A (W7, `as`-Stand).
* W9 ganz: alle 55 G-Programme mit Diskette B (`xccalle` mit `MUTOS_USR_DISK`) -- nicht gelaufen (ca. 2 h).
* Programme/Dateien auf anderen Disketten (`root`: `make`, `sh`...) nicht ersetzt.
