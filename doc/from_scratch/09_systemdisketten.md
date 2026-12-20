# 9. Systemdisketten anlegen (root, usr, cmd, bin, cc1, cc2)

Bis Kapitel 8 liegen die 55 Programme und der Kernel als *Ergebnisse* auf Arbeitsdisketten.  Dieses Kapitel macht daraus den
**Systemdisketten-Satz**, der dem Originalsatz entspricht: `root`, `usr`, `cmd`, `bin`, `cc1`, `cc2` -- **ab leeren Disketten**.
Keine Robotron-Diskette dient als Vorlage; die Originale sind nur der Massstab fuer die Pruefung (9.11).

Befehle in Codebloecken sind die Zeilen, die `tools/userspace/w9d.py` selbst tippt (`w9d.py plan` zeigt sie fuer jede Diskette).
Gekennzeichnet wird wie im ganzen Buch: *gemessen*, *abgeleitet*, *Annahme*.

**nroff** gehoert (noch) nicht zu diesem Bauvorhaben; die Diskette `nroff` bekommt ein eigenes Kapitel, sobald nroff rekonstruiert ist.

## 9.1 Der Ablauf in einem Satz

Pro neuer Diskette ein Gastlauf (Boot): Leere Diskette in B -- `mkfs` -- Verzeichnisse (`mkdir`) -- Geraetedateien (`mknod`) --
Konfigurationsdateien und Header (`cp` von der Quelldiskette `S0`) -- Programme (`cp` von den Ergebnisdisketten, Tausch in A) --
Modi (`chmod`) und Gruppen (`chgrp`) -- `umount` -- `sync`.  Vorher einmal die Bibliothek `libc.a` samt `crt0.o`/`mcrt0.o`
im Gast bauen (9.9).

## 9.2 Die drei Laufwerke und die Startwurzel

| Laufwerk | Rolle | Inhalt |
|---|---|---|
| A (`/dev/rk0`, auf `/mnt`) | wechselnde **Quelle** | `S0`, dann je eine Ergebnisdiskette von `w9c.py alles`, die libc-Diskette, fuer `cc1`/`cc2` die neuen `usr`/`cmd` |
| B (`/dev/rk1`, auf `/tmp`) | die **neue** Diskette | leer, wird von `mkfs` beschrieben |
| C (`/dev/rk2`) | **Startwurzel** (Wurzel des Laufs, unveraenderlich) | Wurzel mit den Werkzeugen `mkfs mknod mkdir cp ln chmod chgrp echo` |

**Warum eine Startwurzel**: Ein laufendes MUTOS braucht eine Wurzel auf C (`rootdev` ist 0402), und die Werkzeuge muessen
erreichbar bleiben, waehrend A zwischen den Quellen wechselt -- also muessen sie auf C liegen.  Die Startwurzel ist eine Kopie der
Originalwurzel (ohne `bin/date` und `etc/getty`, wegen des Platzes) mit den im Gast gebauten Werkzeugen (byteidentisch mit den
Originalen); sie *laeuft* nur, nichts von ihr gelangt auf den neuen Satz.  *Gemessen*: 8 Werkzeuge belegen ~36 KB, die Originalwurzel
hat 40 KB frei.

**Boot-Diskette**: die eigene des w9c-Laufs (`kernel_boot/lade.hfe`: im Gast gebauter Kernel, mit MKERN auf die UDOS-Ladediskette
geschrieben), sonst die UDOS-Ladediskette der Originale.  Sie liefert nur den Kernel; das Dateisystem laedt sie nicht.

## 9.3 Leere Diskette und `mkfs`

**Warum**: Die Diskette muss zuerst ein MUTOS-Dateisystem bekommen.  Die leere Diskette ist ein formatiertes Medium
(`k1520disktool create IMG --fs tar_ss77_26x128_leer` auf dem Wirt; an der Maschine: ein formatierter Rohling); `mkfs` im Gast schreibt
Superblock, Inode-Liste, Freiliste und das Wurzelverzeichnis.

**Parameter der Originale** (*gemessen*: Superblock und Inode 2 der sechs Originaldisketten, `w9dfs.py`, in `satz.txt`):

| Diskette | Bloecke (`s_fsize`) | Inodes | Wurzelverzeichnis |
|---|---|---|---|
| root | 250 | 96 (Proto) = 104 Inodes | 0777, gid 1 |
| usr | 494 | 32 = 40 | 0775, gid 1 |
| cmd | 494 | 48 = 56 | 0775, gid 1 |
| bin | 494 | 8 = 16 | 0775, gid 1 |
| cc1 | 494 | 40 = 48 | 0775, gid 1 |
| cc2 | 494 | 8 = 16 | 0775, gid 1 |

Die Zahl nach `s_fsize` im Prototyp-Aufruf ist die Inode-Wunschzahl; `mkfs` macht daraus `isize = Zahl/8 + 3` Bloecke, die
Diskette hat dann `(isize - 2) * 8` Inodes (die Zahl der letzten Spalte).  Die Wurzel hat nur **250** Bloecke: `swplo` im Kernel
ist 250, `nswap` 244 -- der Rest der Diskette ist der Auslagerungsbereich (`/dev/swap` = `rk2`).  *Abgeleitet* aus `mutos8000/kernel/conf/conf.c`.
Freiliste: Abstand 3 (`m/n` = Vorgabe 3/500).

Der Prototyp ist eine kleine Textdatei (`mkfs` liest sie, `/mnt/proto_NAME` auf `S0`); fuer `usr`:

```
/dev/null
494 32
d--775 0 1
$
```

Zeile 1: Name des Boot-Programms (`/dev/null`: keines, `mkfs` meldet `bad format` und macht weiter), Zeile 2: Bloecke und Inodes,
Zeile 3: Modus, Eigentuemer und Gruppe der Wurzel, `$` beendet das Verzeichnis.

```
/etc/mkfs /dev/rk1 /mnt/proto_usr
/etc/mount /dev/rk1 /tmp
```

## 9.4 Konfigurationsdateien (Kopiervorlagen)

Die Vorlagen liegen im Repo unter `mutos8000/userspace/systemsatz/vorlagen/` -- **eine Quelle**: `w9d.py` schreibt genau diese Dateien auf `S0`,
dieses Kapitel zitiert sie wortgleich (`w9d.py --check` prueft das).  Von Hand (Bordweg): `cat >DATEI`, Text tippen, Strg-D.

**`/.profile`** (root, 0664) -- von der Shell beim Anmelden gelesen.  Setzt den Suchpfad auf die Orte, an denen die
Werkzeugdisketten im Betrieb haengen (`/mnt/bin`, `/usr/bin`, `/bin`, `/etc`, `/tmp/bin` ...), und die Terminalgroesse, dann das Datum:

```
PATH=:/mnt/bin:/usr/bin:/bin:/etc:/mnt/etc:/tmp/bin:/mnt:/usr:/tmp
export PATH
stty length 23 width 80
date
```

**`/etc/passwd`** (0664) -- `login` und `passwd` lesen sie.  `root` hat uid 0 und **gid 1** (daher haben alle Dateien, die `root`
anlegt, gid 1, siehe 9.7); die beiden Zeilen mit leerem Namen sind in den Originalen vorhanden (uid 0, gid 0) und werden uebernommen:

```
root::0:1::/:
::0:0:::
::0:0:::
```

**`/etc/group`** (0664) -- Gruppen `other` (1), `sys` (2), `bin` (3):

```
other::1:
sys::2:bin,sys
bin::3:sys,bin
```

**`/etc/motd`** (0664) -- Meldung nach dem Anmelden (`login` zeigt sie):

```

MUTOS 8000 V.1.0

actual system date :
```

(die erste Zeile ist leer)

**`/etc/ttys`** (0664) -- `init` startet je Zeile ein `getty`: Zeichen 1 = aktiv (`1`), Zeichen 2 = Terminalart (`w` bzw. `2`), der Rest der
Name des Geraets in `/dev`:

```
1wconsole
12tty1
```

**`/etc/mtab`** und **`/etc/utmp`** -- werden **leer** angelegt (`>DATEI`).  `mount`/`umount` fuehren `mtab` (feste Tabelle
8 x 32 Byte, wird beim ersten Schreiben aufgefuellt) und `init` legt `utmp` bei jedem Start neu an (`creat(utmp, 0644)`, *gemessen* im
Quelltext `mutos8000/userspace/init/init.c`).  Die Originale tragen Reste eines laufenden Systems (`mtab` 256 Byte mit alten Eintraegen, `utmp` mit einer Anmeldung);
diese Reste sind **kein** Inhalt, der nachgebaut werden muss (daher leer angelegt; byte-gleich waere moeglich, wuerde aber einen alten Sitzungszustand kopieren).

## 9.5 Geraetedateien (`mknod`)

`mknod NAME b|c HAUPT NEBEN` (`/etc/mknod`).  Die Hauptnummern sind die Zeilen von `bdevsw`/`cdevsw` in `mutos8000/kernel/conf/conf.c`
(*gemessen* am Original und an der Kernelquelle):

| Datei | Typ | Nummer | Warum |
|---|---|---|---|
| `dev/console` | c | 0,0 | Treiber `tc`, Zeile 0: die Konsole (0622: jeder darf schreiben, `login` stellt sie auf den Benutzer um) |
| `dev/tty1` | c | 0,1 | `tc`, Zeile 1: das zweite Terminal aus `/etc/ttys` (0622, gid 0: `login` setzt sie um) |
| `dev/tty` | c | 1,0 | Treiber `sy`: das Terminal des laufenden Prozesses |
| `dev/mem`, `dev/kmem` | c | 2,0 / 2,1 | `mm`: Speicher, Kernelspeicher (`ps`, `pstat`, `adb`) |
| `dev/null` | c | 2,2 | `mm`: Papierkorb |
| `dev/lp`, `dev/lp0` | c | 5,0 | Drucker (zwei Namen, **zwei** Inodes, keine harten Links) |
| `dev/rlp`, `dev/rlp0` | c | 5,4 | Drucker, Nebennummer 4 |
| `dev/rk0`..`rk3` | b | 4,0..4,3 | Diskettenlaufwerke A..D als Blockgeraete (`mount`, `mkfs`) |
| `dev/rrk0`..`rrk3` | c | 13,0..13,3 | dieselben Laufwerke roh (`dd`, `icheck`, `dcheck`) |
| `dev/swap` | b | 4,2 | der Auslagerungsbereich liegt auf der Wurzeldiskette (= `rk2`) |

Alle ausser `console`/`tty1`: Modus 0664, gid 1.  Die Tabelle ist `satz.txt` (Zeilen vom Typ `c`/`b`).

## 9.6 Verzeichnisse und Links

`mkdir` legt an: `root`: `bin dev etc mnt tmp usr` (je 0777); `usr`: `bin include include/sys lib` (0775); `cmd`: `bin etc`; `cc1`:
`bin include lib`; `cc2`: `bin lib`; `bin`: keine.  **Links** (`ln`): *gemessen* -- in keiner der sechs Disketten hat eine Datei
mehr als einen Namen (alle Linkzaehler 1, Verzeichnisse 2 + Unterverzeichnisse); `ln` wird nicht gebraucht.  (`lp`/`lp0`, `rlp`/`rlp0` sind getrennte Inodes.)

## 9.7 Modi und Gruppen (`chmod`, `chgrp`) -- wie die gid entsteht

Der Eigentuemer (uid) ist auf **allen** Dateien 0 (gemessen) -- `chown` ist nicht noetig.  Die **Gruppe** (gid) legt der Prozess fest, der
die Datei anlegt: `login` setzt sie aus `/etc/passwd` (`root`: gid 1).  Wer als `root` arbeitet, erzeugt also alles mit gid 1 -- das passt zur
Wurzeldiskette und den meisten Verzeichnissen.  Viele Programme der Disketten `usr`, `cmd`, `bin`, `cc1`, `cc2` haben aber gid 0
(sie wurden 1987 aus einer Umgebung mit gid 0 kopiert), ebenso `dev/tty1` (`login` hat sie umgesetzt) und `etc/utmp` (`init`).

Es gibt **kein `chgrp`** auf den MUTOS-8000-Disketten (V7 hat es in `/bin`; `chown` behaelt die gid der Datei).  Wir bauen es deshalb als
**Bauhilfe** (V7-Quelle `original/unix-v7/usr/src/cmd/chgrp.c`, unveraendert, unter `mutos8000/userspace/ergaenzung/chgrp/`; Gastbau
`w9c.py chgrp`, Teil von `alles`) und setzen damit die Gruppe: `chgrp 0 DATEI..` fuer jede Datei mit gid 0 (Liste in `satz.txt`).
`chgrp` kommt **nicht** auf den neuen Satz (der Satz soll dem Original entsprechen); wer es moechte, kopiert es auf den neuen Satz
(z. B. `cp /mnt/o/chgrp /tmp/bin` mit `cmd` in B) -- es ist ein V7-Programm, MUTOS bleibt V7.

Modi: `chmod MODUS DATEI..` je Modusgruppe (`cp` uebernimmt den Modus der Quelle, `mkdir`/`mknod` nehmen 0777/0666 abzueglich `umask 02` von `login`;
deshalb am Ende alles explizit auf den gemessenen Modus).

## 9.8 Programme kopieren (`cp`)

`cp` (nicht `cat`) uebernimmt den Modus.  Die Quelle ist jeweils die Ergebnisdiskette des `w9c`-Laufs (`o/NAME`), in A auf `/mnt`:

```
/etc/umount /dev/rk0
(Diskette in A tauschen)
/etc/mount /dev/rk0 /mnt
/bin/cp /mnt/o/cat /mnt/o/date /tmp/bin
```

Mehrere Dateien mit dem Zielverzeichnis als letztem Argument je Zeile (Zeilen unter ~170 Zeichen).  Die neue `cc1`/`cc2` holen ihre
Programme **vom neuen `usr` bzw. `cmd`** (die neuen Disketten kommen als Quelle in A) -- so ist gleich das Ergebnis geprueft.

## 9.9 Header, `libc.a`, `crt0.o`, `mcrt0.o`

*Header*: `usr/include` (14 Dateien, mit `sys/`) und `cc1/include` (11 Dateien) kommen als **Quellen** von der Quelldiskette `S0` (`include/...`),
gespeist aus `mutos8000/userspace/include/`.  *Offen*: vier dieser Header (`a.out.h`, `stdio.h`, `sys/stat.h`, `sys/types.h`) haben im Repo keine
Quelle ausser den Originaldisketten (MUTOS-Fassungen der V7-Header); sie werden nicht stillschweigend von dort kopiert
(`mutos8000/userspace/include/README.md`).

*Bibliothek*: kein Robotron-Objekt auf dem neuen Satz.  `w9d.py libc --asx DISK` baut im Gast alle 140 Glieder aus den Quellen
(`mutos8000/userspace/libc/*.c|.s`, V7-Text fuer `gen`/`stdio`; `cc -O -c` bzw. `as -u`), haengt sie mit `ar q` in der Reihenfolge der ausgelieferten
`libc.a` an (`mutos8000/userspace/libc/libc.order`) und baut `crt0.o`, `mcrt0.o` mit `asx -u`.  Seit W8b (`wk_w8b.md`): `cc -O -S` und danach die `as`-Variante `asx` (Job `instage_asx` von `w9c.py alles`; `as` mit `-DASX`: `~f`-Regel, seit W8c zusaetzlich der Wert der Abschnittssymbole, siehe 6.6), Gliedtermine aus `libc.dates` mit `settime` vor `ar q`; Ergebnis: **`libc.a`, `crt0.o`, `mcrt0.o` bytegleich**.  Aufbau (gemessen): **vier parallele Teilboots** (je 35 Glieder; eine Arbeitsdiskette
fasst nicht alle Quellen und die Uebersetzungstemporaeren zugleich), **ein Boot fuer `popen` und `system`** (diese beiden braucht das Original mit der c2-Regel R130, `inc SP,#%A ; push` ->
`inc SP,#%8 ; ld`: `xcc -O -Xb -c` mit der im Gast gebauten Variante `c2xc0`; ohne R130 haengt das Ergebnis von `tar` um 2 Byte ab, siehe 9.13) und **ein Merge-Boot**
(`cat` der Objekte von den Teildisketten nach der Arbeitsdiskette, `ar q` in der Reihenfolge des Originals; `ar` kommt aus dem w9c-Lauf).

## 9.10 Beide Wege

* **Wirtweg**: `k1520disktool create`, `put`, `attr` bauen die Diskette sofort -- schnell, aber nicht im Gast; so entstehen die *Hilfsdisketten*
  (`S0`, Startwurzel, Rohlinge).  Der Satz selbst **nicht**: ein `put` auf eine fertige Diskette waere genau die Abkuerzung, die dieses Kapitel vermeidet.
* **Bordweg**: alles oben im Gast mit `mkfs mkdir mknod cp chmod chgrp` und Tausch von Laufwerk A.  `w9d.py bau` tippt genau diese Zeilen.

## 9.11 Pruefung (Wirt)

`python3 -I tools/userspace/w9d.py vergleich --work W` vergleicht je Diskette Eintrag fuer Eintrag mit dem Original: Pfad, Typ, Modus,
uid, gid, Linkzaehler, Geraetenummern, Inhalt, Wurzelinode, Superblock (`isize`, `fsize`); Zeitstempel werden gezaehlt, nicht als Fehler gewertet.

## 9.12 Ergebnis der Pruefung (gemessen, `w9d.py vergleich`, 2026-12-12)

Alle sechs Disketten: **0 Fehler**.  Pfad, Typ, Modus, uid, gid, Linkzaehler, Geraetenummern, Inhalt (Byte fuer Byte), Wurzelinode
(Modus 0777/0775, gid 1), Superblock (`isize`, `fsize`) und die Verzeichnisgroessen sind gleich dem Original -- bis auf diese erklaerten Unterschiede:

| Diskette | Datei | Unterschied | Grund |
|---|---|---|---|
| root | `etc/mtab`, `etc/utmp` | 0 Byte statt 256 / 40 | Reste eines laufenden Systems; neu leer (Laufzeitzustand); `init` legt `utmp` beim Start neu an |
| usr, cc2 | `lib/libc.a` | (bis W8b: 70966 statt 71914 Byte; seit W8b **kein Unterschied**) | Altstand:  eigene Bibliothek: 140 Glieder in gleicher Reihenfolge, **111 bytegleich**, die uebrigen **29 nur in der Symboltabelle** verschieden (Klassen E/A, 6.6; Text, Daten, BSS, Relokation gleich); Kopfdaten (uid/gid/Modus) gleich, **Zeitstempel der Glieder** verschieden (140) |
| usr, cc2 | `lib/crt0.o`, `lib/mcrt0.o` | (bis W8c: je 2 Byte, Wert der Abschnittssymbole; seit W8c **kein Unterschied**, gemessen 2026-12-15: `w9d.py vergleich` nach Neubau von `usr`, `cmd`, `cc2` im Gast, je 0 Fehler) | `asx`-Regel (ANNAHME, 6.6, `wk_w8c.md`) |
| alle | Zeitstempel (mtime) | alle verschieden | die Originale tragen 1986/87; neu = Datum des Gastes; **kein Fehler** |
| alle | Zylinder 0 | Originale: IBM-Etikett (`VOL1MUTOS ... 01 W`, `ERMAP`); neu: nur E5 | liegt vor dem Dateisystem (es beginnt auf Zylinder 1), Eigenschaft des formatierten Rohlings; im Gast nicht erreichbar |

Alle Programmdateien (55 Programme, teils doppelt: `cat`, `ls`, `ed`, `as`, `cc`, `ld`, `c0`, `c1`, `c2`, `cpp`, `nm`) sind **bytegleich** den Originalen.

## 9.13 Funktionsnachweis

1. **Boot mit eigener Ladediskette + neuer Satz** (`w9d.py funktion`): Kernel aus dem Gast (`kernel_boot/lade.hfe`), neue `root` in C, neue `usr` in A.
   `ls -l / /bin /etc /usr ...`, `ls /usr/include/sys`, `cc -O -s -o t2 t2.c` mit dem neuen `cc`/`cpp`/`c0`/`c1`/`c2`/`as`/`ld`, `libc.a`, `crt0.o`;
   `t2` druckt `summe = 5050` (OK).
2. **Der ganze Bau mit dem neuen Satz** (`w9c.py alles` mit `MUTOS_USR_DISK`/`MUTOS_ROOT_DISK`/`MUTOS_CMD_DISK`/`MUTOS_BOOT_DISK` auf die neuen
   Disketten): **Endgueltig: 55 von 55 in einem Lauf** mit dem fertigen Satz und der korrigierten `libc.a` (2026-12-12, `alles --jobs 6 --neu`, Wanduhr 6603 s, Kernel bytegleich, Boot-Test ok; 42 Boots, 197 Wechsel, 54,5 h Maschinenzeit nach `w9c_zaehlen.py`).  Vorher: 54 von 55 in einem Lauf (`alles --jobs 6 --neu`, Wanduhr 9381 s, Kernel bytegleich, Boot-Test ok) mit der ersten `libc.a` (`popen`/`system` ohne R130); `tar` war 2 Byte verschieden (Dateioffset 6599 und 6601: `0xF9` statt `0xF7`/`0xF5`, Operanden zweier `inc SP,#n`-Befehle, das Muster von R130 -- `tar` linkt `system` aus der neuen `libc.a`).  Nach der Korrektur der libc (9.9) und dem Neuanlegen von `usr`/`cc2`: `alles --nur gruppe_tar2` mit dem neuen Satz: **`tar` BYTE-IDENTICAL** (Wanduhr 2202 s).  Die uebrigen 54 Programme linken weder `popen` noch `system` (sonst waeren sie ebenfalls verschieden gewesen; sonst unterscheiden sich die beiden `libc.a` nur in diesen zwei Gliedern), ihr Ergebnis gilt deshalb auch fuer die korrigierte Bibliothek (*abgeleitet*).  Aufruf: `MUTOS_USR_DISK=.../neu_usr.hfe MUTOS_ROOT_DISK=.../neu_root.hfe MUTOS_CMD_DISK=.../neu_cmd.hfe MUTOS_BOOT_DISK=.../lade.hfe python3 -I tools/userspace/w9c.py alles --work W --jobs 6 --neu`.

## 9.14 Zahlen (gemessen, `w9d.py zaehlen`)

* **Disketten**: 6 neue Systemdisketten; Hilfsdisketten: Ladediskette (1), Startwurzel (1), `S0` (1), libc: 4 Teil- + 1 Merge-Arbeitsdiskette,
  `chgrp`-Arbeitsdiskette (1); Quellen: 28 Ergebnisdisketten von `w9c.py alles`, die libc-Diskette, die neuen `usr`/`cmd` (fuer `cc1`/`cc2`).
* **Boots**: 1 (`chgrp`) + 6 (libc: 4 Teile, R130, Merge) + 6 (Disketten) = 13; **Diskettenwechsel**: 1 + 17 + 43 = 61 (jeder Boot zaehlt den ersten Wechsel Ladediskette -> Quelle mit).
  (`usr` und `cc2` wurden nach dem R130-Befund ein zweites Mal angelegt; gezaehlt ist der letzte, gueltige Lauf.)
* **Maschinenzeit** (Takt 2457600 Hz): `chgrp` 451 s; libc 14528 s (die vier Teile parallel 3878/3246/2220/932 s, R130-Teil 678 s, Merge 3574 s); die sechs Disketten
  8754 s = 2,43 h (root 1888, cmd 2502, bin 663, usr 1776, cc1 1132, cc2 794 s); zusammen 23733 s = 6,59 h (Summe ueber alle Boots, nicht die Wanduhr).
  Der Funktionsnachweis rund 530 s.  Die Zeit besteht zum grossen Teil aus dem **Tippen** (227 Zeilen, je Zeichen ~0,2 Mio Takte).
* **Wanduhr** (Emulator, mehrere Boots parallel): root 221 s, cmd 295 s, bin 52 s, usr 210 s, cc1 und cc2 62-91 s; libc Teile 144-541 s, R130-Teil 82 s, Merge 468 s.

## 9.15 Offen

* Zylinder 0 (IBM-Etikett) und die Zeitstempel der Originale sind nicht nachgebildet.
* `nroff`: noch nicht Teil dieses Bauvorhabens (eigenes Kapitel, sobald nroff rekonstruiert ist).
* Die Startwurzel ist eine Kopie der Originalwurzel (Startwerkzeugkette); der Satz kann sich danach selbst als Startwurzel nehmen (nicht gemessen).
* Boot von der neuen `bin`/`cmd` als Arbeitsdiskette an echter Hardware: nicht gemessen.
