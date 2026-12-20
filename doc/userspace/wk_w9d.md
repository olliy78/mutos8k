# W9d: Systemdisketten from Scratch (Plan 52)

Stand 2026-12-12, Branch `us-wk-w9d` (aus `main` 3c494ea).  Alles *gemessen* (`K1520EMU=/home/olliy/projects/a5120emu`), sonst als *Annahme* markiert.
Werkzeug: `tools/userspace/w9d.py` (Teilbefehle `messen libc bau vergleich funktion zaehlen plan`), `w9dfs.py` (Diskette auf dem Wirt lesen), `w9c.py chgrp`.
Handbuch: `doc/from_scratch/09_systemdisketten.md`.  Tabelle der Originale: `mutos8000/userspace/systemsatz/satz.txt`.

## 1. Ergebnis

* **Die sechs Systemdisketten `root usr cmd bin cc1 cc2` entstehen im Gast aus leeren Rohlingen** (`mkfs`, `mkdir`, `mknod`, `cp`, `chmod`, `chgrp`; keine Robotron-Diskette als Vorlage, kein
  Robotron-Kompilat auf dem neuen Satz).  Vergleich mit den Originalen (`w9d.py vergleich`): **0 Fehler** in allen sechs; Modus, uid, gid, Linkzaehler, Geraetenummern, Inhalt, Wurzelinode, `isize`/`fsize` gleich.
  Erklaerte Unterschiede: `etc/mtab`/`etc/utmp` leer, `libc.a` (Symboltabellen von 29 Gliedern, Gliedzeitstempel), `crt0.o`/`mcrt0.o` (Wert der Abschnittssymbole), mtime, Zylinder 0 (IBM-Etikett des Rohlings).
* **`libc.a`, `crt0.o`, `mcrt0.o` im Gast gebaut** (140 Glieder, `cc -O -c`/`as -u`, `popen`/`system` mit `xcc -Xb` + `c2xc0` (R130), `ar q` in der Reihenfolge des Originals, `mutos8000/userspace/libc/libc.order`): 140 Glieder gleiche Namen und Reihenfolge,
  **111 bytegleich**, 29 gleich in Text/Daten/BSS/Relokation und nur in der Symboltabelle verschieden (genau die Klassen E/A aus `wk_w8.md`), Kopfdaten (uid/gid/Modus) gleich, Zeitstempel verschieden.
* **Funktionsnachweis**: Boot mit der eigenen Ladediskette (im Gast gebauter Kernel, MKERN) und dem neuen Satz: `ls`, `sh`, `cc` eines kleinen Programms (`summe = 5050`);
  und `w9c.py alles` mit dem neuen Satz: **Endgueltig: 55 von 55 in einem Lauf** mit dem fertigen Satz und der korrigierten `libc.a` (2026-12-12, `alles --jobs 6 --neu`, Wanduhr 6603 s, Kernel bytegleich, Boot-Test ok; 42 Boots, 197 Wechsel, 54,5 h Maschinenzeit nach `w9c_zaehlen.py`).  Vorher: 54 von 55 in einem Lauf (`alles --jobs 6 --neu`, Wanduhr 9381 s, Kernel bytegleich, Boot-Test ok) mit der ersten `libc.a` (`popen`/`system` ohne R130); `tar` war 2 Byte verschieden (Dateioffset 6599 und 6601: `0xF9` statt `0xF7`/`0xF5`, Operanden zweier `inc SP,#n`-Befehle, das Muster von R130 -- `tar` linkt `system` aus der neuen `libc.a`).  Nach der Korrektur der libc (9.9) und dem Neuanlegen von `usr`/`cc2`: `alles --nur gruppe_tar2` mit dem neuen Satz: **`tar` BYTE-IDENTICAL** (Wanduhr 2202 s).  Die uebrigen 54 Programme linken weder `popen` noch `system` (sonst waeren sie ebenfalls verschieden gewesen; sonst unterscheiden sich die beiden `libc.a` nur in diesen zwei Gliedern), ihr Ergebnis gilt deshalb auch fuer die korrigierte Bibliothek (*abgeleitet*).  Aufruf: `MUTOS_USR_DISK=.../neu_usr.hfe MUTOS_ROOT_DISK=.../neu_root.hfe MUTOS_CMD_DISK=.../neu_cmd.hfe MUTOS_BOOT_DISK=.../lade.hfe python3 -I tools/userspace/w9c.py alles --work W --jobs 6 --neu`.
* **Zahlen**: 6 neue Disketten, 61 Diskettenwechsel, 13 Boots, 6,59 h Maschinenzeit (Summe), davon die sechs Disketten 2,43 h (`w9d.py zaehlen`).

## 2. Entscheidungen des Projektinhabers und wie sie umgesetzt sind

1. *Leere Disketten, `mkfs` im Gast*: Rohling = leere tar-Diskette im MUTOS-Layout (`k1520disktool create --fs tar_ss77_26x128_leer`, formatiert, ohne Dateisystem).  Parameter der Originale aus Superblock und Wurzelinode
   gemessen (`w9dfs.py`): root 250 Bloecke (= `swplo` des Kernels), 104 Inodes; die anderen 494 Bloecke, usr 40, cmd 56, bin 16, cc1 48, cc2 16 Inodes; Freilisten-Abstand 3.  `mkfs` mit Prototypdatei (`d--775 0 1`).
2. *Verzeichnisse, Dateien, `mknod`, Links, Attribute*: `satz.txt` (154 Zeilen aus den Originalen gemessen).  Links: **keine** (alle Linkzaehler 1; `lp`/`lp0`, `rlp`/`rlp0` sind eigene Inodes).  uid immer 0.
3. *Kein Robotron-Objekt*: `libc.a` etc. aus Quellen (`mutos8000/userspace/libc/`, V7-Text fuer `gen`/`stdio`); die Reihenfolge der Glieder ist ein Datensatz (`libc.order`, Namen aus der ausgelieferten `libc.a`).
4. *Header als Quellen von der Quelldiskette `S0` mit `cp`*: `mutos8000/userspace/include/` (14 Dateien, 9 V7-Text, 5 MUTOS-Fassungen, `doc/userspace/include_header.md`); `w9d.py --check` vergleicht sie Byte fuer Byte mit den Originalen (14 von 14 gleich).
5. *nroff* nicht Teil dieses Bauvorhabens (Kapitel 9: "eigenes Kapitel, sobald nroff rekonstruiert ist").
6. *Texte als Kopiervorlagen*: `mutos8000/userspace/systemsatz/vorlagen/{profile,passwd,group,motd,ttys}` (eine Quelle); das Kapitel zitiert sie wortgleich, `w9d.py --check` prueft es.
7. *gid*: **Befund**: die Originaldisketten enthalten kein `chgrp` (V7 hat es in `/bin`), V7-`chown` behaelt die gid.  `login` setzt die gid des Prozesses aus `/etc/passwd` (`root`: gid 1), deshalb haben die Dateien, die `root` anlegt, gid 1;
   Programme von 1987 haben auf den Originalen gid 0.  Loesung: V7-`chgrp` als **Bauhilfe** (`mutos8000/userspace/ergaenzung/chgrp/chgrp.c`, V7 unveraendert; Gastbau `w9c.py chgrp`, auch Job `chgrp` in `alles`; plain `cc -O -s`, kein Byte-Vergleich moeglich) --
   `chgrp 0 DATEI..` fuer jede Datei mit gid 0.  `chgrp` liegt **nicht** auf dem neuen Satz (er soll dem Original entsprechen); es kann bei Bedarf auf `cmd` kopiert werden.

## 3. Ablauf (Bordweg, `w9d.py bau`)

Je neue Diskette ein Boot: Ladediskette (eigene) -> Laufwerk A: `S0` (Prototypen, Vorlagen, Header), B: Rohling, C: Startwurzel.  Zeilen (Beispiel `bin`, `w9d.py plan`):
`/etc/mkfs /dev/rk1 /mnt/proto_bin`, `/etc/mount /dev/rk1 /tmp`, Tausch von A auf die Ergebnisdiskette, `/etc/mount /dev/rk0 /mnt`, `/bin/cp /mnt/o/adb /tmp`, ... `/bin/chmod 755 ...`, `/bin/chgrp 0 ...`, `/etc/umount /dev/rk1`, `sync`.
Die **Startwurzel** ist eine Kopie der Originalwurzel (ohne `date`, `getty`) mit den im Gast gebauten Werkzeugen (`mkfs mknod mkdir cp ln chmod chgrp echo`); sie laeuft nur.  `cc1`/`cc2` holen ihre Programme vom neuen `usr`/`cmd`.
Die Zeilen sind in `( ... ) >>/L 2>&1;echo ENDE""N` eingepackt (Meldungen landen in `/L` der Startwurzel, die Marke steht anders im getippten Text als in der Ausgabe).

## 4. Messungen und Befunde

* Rohling: `tar_ss77_26x128_leer`; das UDOS-Rohling-Format (`udos_ss77_26x128`) laesst sich nach dem Beschreiben nicht als `.img` speichern (Gap-Anhaenge); `w9dfs.py` liest deshalb ersatzweise ueber `.dmk`.
* Die Originale haben auf Zylinder 0 ein IBM-Etikett (`VOL1MUTOS`, `ERMAP`); der Rohling hat dort E5.
* libc-Bau: eine einzige Arbeitsdiskette reicht nicht (nach dem Einspielen aller Quellen 26 KB frei): vier parallele Teilboots (je 35 Glieder; Quellen werden nach dem Uebersetzen geleert), ein Boot fuer `popen`/`system` (R130) und ein Merge-Boot (`cat` der Objekte von den Teildisketten, `ar q`).
  Der erste Versuch mit einer Diskette und einem Boot lief 6460 s Maschinenzeit ohne Ergebnis (abgebrochen).
* Gast hat kein `chmod` auf `usr`/`root` (nur `cmd`): `.o`-Dateien entstehen mit 0664 (`umask 02`), gleich den Gliedkoepfen des Originals (uid 0, gid 1, Modus 0100664).
* `w9c.py --check` und `alles` brauchen in einem frischen Worktree die ignorierten `userspace/*/work`; sie wurden als Symlinks auf den Haupt-Checkout gelegt (nur lesend; `c2/work/var` als Kopie).

## 5. Abweichungen und Offenes

* **Nachtrag W8b (2026-12-12, `wk_w8b.md`)**: `libc.a` ist inzwischen bytegleich; offen bleiben nur `crt0.o`/`mcrt0.o`.

* **R130-Befund**: Mit einer `libc.a`, in der `popen` und `system` ohne R130 uebersetzt waren (erste Fassung), lieferte `w9c.py alles` mit dem neuen Satz **54 von 55** (`tar` 2 Byte verschieden: `tar` linkt `system` aus der neuen `libc.a`, die zwei Bytes (Dateioffset 6599 und 6601) sind die Operanden zweier `inc SP,#n`-Befehle: `0xF9` statt `0xF7` und `0xF5` im Original, das Muster von R130).  Behoben: `popen`/`system` mit `xcc -O -Xb` und `c2xc0` (die Variante, die R130 hat).
* `crt0.o`/`mcrt0.o`: Abschnittssymbolwerte (Original-`as` anderer Stand, `wk_w8.md` Nr. 7).
* Gliedzeitstempel in `libc.a` und alle mtime: Datum des Gastes.
* mtab/utmp leer (Laufzeitzustand: eingehaengte Dateisysteme bzw. Anmeldungen der letzten Robotron-Sitzung, auf einem neuen System leer; Begruendung Kapitel 9).  Zylinder 0 nicht nachgebildet.
* Startwurzel = Kopie einer Originalwurzel (Henne-Ei der Startwerkzeugkette); Selbstanwendung (neuer Satz als Startwurzel fuer eine zweite Generation) nicht gemessen.
* `chgrp` ist nicht Teil des Originalsatzes (Befund, siehe 2.7).
