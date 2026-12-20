# W9b: Selbsthosting-Beweis, zweiter Schritt (Plan 52)

Stand 2026-12-10, Branch `us-wk-w9b` (aus `main` d23f8da).  Alles *gemessen* (`K1520EMU=/home/olliy/projects/a5120emu`), soweit nicht als *Annahme* markiert.

## 1. Ergebnis

* **`xccalle` 55/55 BYTE-IDENTICAL** (Tabelle `mutos8000/userspace/w9/xccalle_w9b.txt`) mit **allen drei** Ersatzdisketten gleichzeitig: `root_A` (11 Gast-gebaute Root-Programme), `usr_B` (Gast-gebaute `cc cpp c0 c1 c2 as ld`, eigene `libc.a`/`crt0.o`/`mcrt0.o`), `cmd_A` (Gast-gebaute `ar nm size strip`).  Laufzeit: erste Haelfte (28 Programme) 26 min, zweite (27, mit `sh c1 as adb`) rund 1 h 35 min.
* **Kernel** (`gesamtbau.py --uebersetzen --xcc --stufe 1 --boot`, alle drei Disketten): 230/230 Funktionen, `Gesamt: BYTEGLEICH (0 Byte ungleich)`, Boot-Test ok (88 s, 11 Arbeitstests ok; Protokoll `mutos8000/userspace/w9/k_W9b.log`).
* **libc-Frage** (Abschnitt 4): die 29 nicht-G-Glieder haben gleichen Text, gleiche Daten, gleiches BSS und gleiche Relokation (Symbolindizes durch Namen ersetzt); Unterschiede nur in Symboltabellen.  Mit W9a (ls/ed/od: Original-libc == B-libc, bytegleich) ist **W9 erledigt**.

## 2. Werkzeug

    python3 -I tools/userspace/w9.py bau --work mutos8000/userspace/w9/work    # usr_A, usr_B, cmd_A, root_A + cmp-Tabelle
    MUTOS_ROOT_DISK=.../root_A.hfe                                    # Haken in tools/kernel/gast_as.py disk(), wie USR/CMD
    python3 -I tools/userspace/w9_libc.py                             # Abschnitt 4

* `w9.py` ersetzt auf der Root-Diskette `bin/sh` (aus `v7fix.bin`), `etc/init`, `bin/login`, `etc/getty`, `etc/mount`, `etc/umount`, `bin/sync`, `bin/cat`, `bin/stty`, `bin/date`, `bin/ls` (aus `neu_x.bin`) -- alle 11 Programme der Disk `root` in `pipeline.PROGRAMME`.  Jedes wurde vorher gegen das Original mit `cmp` geprueft: alle 11 `identical, replaced`.  Modus, uid, gid, mtime bleiben (disktool `attr`).
* Die Gast-Laeufe lesen die Root-Diskette ueber `gast_as.disk()` (Laufwerk C beim Bau); sie ist also wirklich die Ersatzdiskette.

## 3. Was bleibt Original, und warum

* **`make`**: wird von den Bauten **nicht** von einer Diskette benutzt.  `pipeline.py bau` und der Kernelbau mit `--xcc --stufe 1` rufen `cc`/`as`/`ld` direkt je Modul; nur der Modus `gesamtbau --natuerlich` startet `make`, und zwar **unser** `mutos8000/userspace/make/make.bin` (vom Host auf die Quelldiskette gelegt), nicht das Original.  Das Original-`make` (falls auf einer Diskette) spielt in W9 keine Rolle (*Annahme*: nicht auf `root`/`usr`/`cmd` benutzt; nicht einzeln durchsucht).
* **Andere Programme auf `root`, `usr`, `cmd`** (z.B. `cp`, `mv`, `rm`, `mkdir`, `chmod`, `ln`, `echo`, `wc` ... auf `cmd`; `ps`; `mt`, `tar`, `adb` auf `bin`): die Bauten benutzen sie zum Teil (`ps`, `ls`, `cat` im Boot-Test), ersetzt sind aber nur Root-Programme und die Werkzeugkette.  Gruende: `cmd`-Programme sind in `xccalle` zwar G, aber fuer die Bauten nicht noetig; ihr Ersatz waere eine einfache Erweiterung von `BINARIES` (nicht Teil von W9b).
* **Kernel `unix`/`mutos_1216` und Boot-Diskette** (U880-Seite `mutos_io`): Original; der Boot-Test bootet den *im Gast* gebauten Kernel, aber vom Original-Boot-Loader.
* **`lib/libc.a`, `crt0.o`, `mcrt0.o`**: auf `usr_B` unsere Glieder (111/140 + crt0/mcrt0 ohne G, Abschnitt 4); auf `usr_A` Original.  `--xcc` ersetzt `libc.a` auf der Kopie durch ein Ein-Glied-Archiv (W9a Abschnitt 2), also gehen die `xccalle`-Laeufe nicht gegen unsere `libc.a`; dafuer ist die Frage in Abschnitt 4 gestellt.
* **`cc1`/`cc2`, Headerdateien, `lib/c2x*`/`xcc`** (aus `pipeline --xcc`): Hilfsdateien der Host-Seite, keine Binaries zum Ersetzen.

## 4. libc: welche der 29 nicht-G-Glieder sind gelinkt, und sind die Unterschiede wirkungslos?

`tools/userspace/w9_libc.py` vergleicht je nicht-G-Glied (Original gegen unser Objekt) **Text, Daten, BSS, Relokationsworte, Kopf** und die externen Symbole; Ergebnis je Glied in `mutos8000/userspace/w9/libc_glieder.txt`.  Die Relokationsworte werden dabei normalisiert (Index eines externen Symbols -> Symbolname), weil sich die Indizes bei anderer Symbolreihenfolge verschieben, ohne dass sich die Bedeutung aendert.

* **Alle 29 Glieder**: Text, Daten, BSS, normalisierte Relokation, Magic/Kopf **gleich**; die **externen Symbole** (Name, Typ, Wert) als Menge **gleich**.  Unterschiede nur: Wert der `~f`-Debugsymbole (E, 24 Glieder) und Reihenfolge/lokale Marken der Symboltabelle (A: `fltpr ecvt atof ldexp`, in `frexp` nur lokale Marken).  Damit kann `ld -s` (entfernt alle Symbole, loest externe nach Namen auf) keinen Unterschied in der Ausgabe erzeugen.
* **Annahme, nicht gemessen**: die *Reihenfolge* der undefinierten Externen in vier A-Gliedern (`fltpr ecvt atof ldexp`) beeinflusst weder die Auswahl noch die Reihenfolge der Archivglieder im Ergebnis (Auswahl folgt den Namen, Reihenfolge der Glieder dem Archiv); es gibt in diesen Gliedern keine Common-Symbole (Wert != 0 bei undefiniert), deren Reihenfolge Adressen vergeben koennte (gemessen).
* **Tatsaechlich gelinkt** (maskierter Text des Glieds kommt im Textabschnitt des Programms vor, `mutos8000/userspace/w9/lt/*.orig.bin` = W9a-Bau ohne `--xcc`):
  * `ls`: `rdwr fltpr ecvt flsbuf endopen ctime malloc qsort stty` (9)
  * `od`: `rdwr fltpr ecvt flsbuf endopen malloc stty` (7)
  * `ed`: `malloc stty` (2)
  Die uebrigen 20 nicht-G-Glieder (`getgrent getpwent timezone popen scanf doscan execvp getenv getlogin sleep ttyslot ttyname atof crypt calloc frexp ldexp l3 nlist rand`) sind in keinem der drei gelinkt (*Heuristik*: Textsuche, kein Linkerprotokoll; ein gelinktes Glied konnte nur dann unentdeckt bleiben, wenn der Text fuer die Suche zu kurz ist -- das gilt fuer Glieder unter 8 Byte, hier keines der 29).
* Zusammen mit dem **gemessenen** Befund aus W9a (`ls`, `ed`, `od`: Bau mit Original-`libc.a` und mit B-`libc.a` bytegleich, darin `ecvt`, `fltpr`, `flsbuf`, `malloc`, `stty` u. a. aus den nicht-G-Gliedern) ist die Frage fuer diese drei Programme belegt, fuer die uebrigen durch den Abschnittsvergleich der 29 Glieder.
* Offen (nicht Teil von W9): `libc.a` als Archiv ist nicht G (W7/W8-Stand des Gast-`as`: `~f`-Werte), `popen`/`system` brauchen R130.

## 5. Offene Punkte

* `libc.a`/`crt0.o`/`mcrt0.o` G (as-Stand `~f`-Werte); c2-Quelle (W5/W10).
* Ersatz der uebrigen `cmd`/`bin`-Programme auf den Disketten (`BINARIES` erweitern) -- fuer den Beweis nicht noetig.
* `xccalle` ohne `--xcc` gegen `usr_B`-libc fuer alle Programme: nur ls/ed/od gemessen.
