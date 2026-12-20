# Laufproben (Plan 53 B2, Differenzprobe)

Stand 2026-12-15, Branch `mutos-plus` (B2 Schritt 1: 18 Proben, Schritt 2: 26 weitere).  Werkzeug `tools/plus/laufprobe.py`, Proben `tests/laufprobe/<prog>/{befehle.sh,soll.txt}`,
Eingaben `tests/laufprobe/eingabe/`, Test `tests/test_plus_laufprobe.py`.  Testtiefe nach Plan 53 §5: nur "laeuft es und verhaelt es sich wie das Original".

## 1. Aufruf

    python3 -I tools/plus/laufprobe.py soll    [NAME...]             # mit den Originalen aufnehmen (zwei Laeufe, nur bei Gleichheit geschrieben)
    python3 -I tools/plus/laufprobe.py pruefen [NAME...] [--bin DIR] # Kandidaten DIR/NAME oder DIR/NAME.bin; ohne --bin die Originale
    python3 -I tools/plus/laufprobe.py liste

Exit 0 gleich, 1 Abweichung/Haenger/Kandidat fehlt, 77 Emulator oder Disketten fehlen.  Hoechstens 10 Proben je Boot, 2 Sitzungen nebeneinander.
Die Sitzungen werden nach Platz geschnitten (`einteilen`): die Dateien einer Sitzung (Pruefling, Helfer, Eingaben) duerfen hoechstens 440 Bloecke
belegen (Diskette: 478 frei; *gemessen* 2026-12-15: Schaetzung 527 Bloecke, `k1520disktool put` meldete 552 -- daher der Abstand).  `adb` beginnt immer eine neue
Sitzung: `$r` haengt an r0/r4/r5 ein Symbol an (`_environ+#51`), sobald die Prozessnummer ueber der Adresse von `_environ` liegt -- spaet in einer
Sitzung war die Probe deshalb rot (*gemessen* 2026-12-15 am Basisbau Plan 63 B).  Faellt eine Sitzung aus
(Diskette voll, Emulatorfehler), sind nur ihre Proben rot.  Dauer aller 44 Proben (*gemessen* 2026-12-15, `pruefen` ohne `--bin`): **644 s**, fuenf
Sitzungen von 139-311 s.

## 2. Ablauf und Vergleich

Laufwerk D = `/v7`: `bin/` Pruefling, `h/` Helfer (immer Originale), `t/` Skripte, `in/` feste Eingaben (mtime 1987).  Die Diskette ist klein
(480 Bloecke frei): je Sitzung kommen nur die Helfer und Eingaben darauf, deren Name in einem Skript der Sitzung steht (`mkdir`, `rm` immer).
`run.sh` leert den Arbeitsordner nach jeder Probe (`rm -f`), sonst laeuft `/tmp` voll.  `in/fs.img` (50 Bloecke, Verzeichnisse, indirekter Block,
zwei Geraeteeintraege) und `in/fs2.img` (ohne Geraeteeintraege) sind mit dem **Original-`mkfs`** im Gast erzeugt und eingecheckt: dadurch sind die
Zeitstempel fest und `icheck dcheck ncheck clri df convert` deterministisch.  Jede Probe laeuft im leeren Ordner `/tmp/w_NAME`; Ausgabe und Fehlerausgabe stehen zusammen in einer Datei, Exitstatus
als `r=$?`, erzeugte Dateien gibt das Skript selbst aus (`cat`, `ls -l`, `od`, `cmp`).  Letzte Zeile `PROBE-ENDE`; fehlt sie, ist die Probe rot
(Haenger).  Haenger-Grenzen: 2 Mrd. Takte je Probe, 900 s je Sitzung.  Haengt eine Probe, sind alle folgenden derselben Sitzung ebenfalls rot:
dann einzeln nachfahren.

Normalisiert wird nur, je Programm: Datumsspalte von `ls -l` (chmod ln mknod mv strip chown cp ls ed tar mkdir cat mt mkfs), Anmeldezeit der echten
`/etc/utmp` (who), Prozessnummern vor `Terminated`/`Killed`/`IOT trap` (kill sh adb), bei date die laufende Uhr (Jahr 20xx) und die Sekunden,
bei passwd der Kennworthash (Salz aus Uhr und Prozessnummer) und die Uhr der Anmeldung, bei `ls -i` die Inode-Nummern von `/v7/in`,
bei adb die Register r0 r4 r5 nach `abort()` (Prozessnummer).

**Exitstatus:** `dd`, `od` und `sync` setzen im Erfolgsfall keinen (*gemessen*: r=72, r=207, r=194, r=182) -- ein neu gebautes Programm darf dort
abweichen, die Proben geben ihn bei `od`/`sync` nicht aus (bei `dd` nur in den Fehlerfaellen, wo er 0 ist).

## 3. Was je Programm geprueft wird

| Programm | geprueft | Fehlerfall | nicht geprueft / Grund |
|---|---|---|---|
| chmod | oktal und symbolisch, mehrere Dateien, `ls -l` | fehlende Datei, falscher Modus, ohne Argument | Rechtewirkung (alles laeuft als root) |
| kill | Vorgabesignal und -9 an eine Endlosschleife, `wait` | fremde PID, ohne/unsinniges Argument | Prozessgruppen |
| ln | harter Verweis, Ziel im Verzeichnis, Inhalt nach `rm` | vorhandenes Ziel, fehlende Quelle, Verzeichnis | ueber Dateisystemgrenze |
| wc | ein/mehrere Dateien, `-l -w -c`, stdin, leer, binaer | fehlende Datei | |
| size | Programm, Objekt, mehrere | keine Objektdatei, fehlt | Ueberlauf grosser Segmente |
| pwd | Tiefe, Wurzel, ueber Mount-Grenze | geloeschtes Arbeitsverzeichnis | |
| mknod | c/b mit Major/Minor, `ls -l` | vorhanden, falscher Typ, zu wenig Argumente | Benutzbarkeit des Geraets; `p` |
| who | echte und feste utmp, `am i`, leer | fehlende Datei | |
| mv | Umbenennen, in/aus Verzeichnis, Verzeichnis umbenennen, mehrere | fehlt, identisch, ohne Argument | ueber Dateisystemgrenze |
| nm | crt0.o und libc-Glieder, `-n -r -g -u -p -o` | ohne Symbole, falsches Format, fehlt | |
| strip | Objekte (Groesse, `od -x`, `nm` danach), schon gestrippt | falsches Format, fehlt | Lauffaehigkeit nach strip eines ungestrippten Programms (keins auf den Disketten) |
| chown | numerisch, `root`, mehrere | unbekannter Name, fehlende Datei, ohne Argument | nur root in `/etc/passwd` |
| pr | Seitenkopf, `-l -t -2 -3 -w -h +N -m -s`, stdin | fehlende Datei | Kopf mit laufender Zeit (stdin ohne `-t`), Warten auf Terminal |
| ar | `r t tv p d q m x cr rv`, Archivbytes (`od -c`) | fehlendes Glied/Archiv, kein Archiv | `a b i l u` |
| od | Vorgabe, `-c -b -x -d -o`, Offset, stdin, leer | fehlende Datei | |
| cp | Datei, Programm (danach ausgefuehrt), in Verzeichnis, Ueberschreiben | auf sich selbst, fehlt, ohne Ziel | |
| date | anzeigen, setzen (1987, 1980), `-u` | unlesbares Datum | wtmp-Eintraege; Zeitzone ausser GMT |
| sync | laeuft und kehrt zurueck, Datei bleibt | **keiner** (kennt keine Argumente und meldet nichts) | die Wirkung (Zurueckschreiben) ist ohne Absturz nicht beobachtbar |
| cat | eine/mehrere Dateien, stdin, `-`, Programmdatei (`cmp`), leer, `-u` | fehlende Datei, Ausgabe = Eingabe | Terminal |
| echo | Argumente, Leerraum, Anfuehrung, `-n`, viele Argumente | Ausgabe nicht anlegbar (nur Shell) | echo meldet selbst nichts |
| ls | Vorgabe, `-a -l -d -s -r -i -1 -g -p`, mehrere Namen | fehlende Namen | `-t -u -c` (gleiche Zeiten, Reihenfolge zufaellig) |
| cmp | gleich, verschieden, `-l -s`, EOF, stdin | fehlende Datei, zu wenig Argumente | |
| dd | `bs ibs obs skip seek count`, `conv=ucase swab ebcdic ascii` | fehlende Datei, `ibs=0`, unbekanntes Argument | Bandgeraete, `files=`; **`bs=0` haengt** das Original (nicht in der Probe) |
| hex | Text, mehrere, stdin, leer, Programm, Wiederholungszeilen `*`, ungerade Laenge | fehlende Datei | `-` (liest `/dev/tty`) |
| mkdir | mehrere, `ls -al` | vorhanden, fehlender Weg, Datei als Weg, ohne Argument | |
| rm | mehrere, `-f -r -i` (Antwort aus Datei), schreibgeschuetzt | fehlt, Verzeichnis, unbekannter Schalter, `..` | Nachfrage am Terminal; `/bin/rmdir` wird fuer die Probe eingerichtet |
| rmdir | mehrere, nicht leer dann leer | fehlt, Datei, `.`, ohne Argument | |
| ed | Adressen, `s g v a i c d m t j k r w f u l p =`, Muster, `!`, `e`, `-` (Skript ueber Pipe, sonst bricht das erste `?` ab) | falsche Befehle, fehlende Datei, `x` ohne Terminal | Verschluesselung (`x` braucht Terminal) |
| sh | Argumente, `for while if case set shift read export`, Ersetzungen, Backquotes, Heredoc, Pipes, Umlenkung, `set -e/-x`, `trap`, `exit` | nicht gefunden, nicht oeffenbar, Syntaxfehler, fehlendes Skript | Hintergrund, Signale, Terminalverhalten |
| tar | `c t x v r b w`, `-` (stdout/stdin), Verzeichnis mit hartem Verweis (`mkdir`, `pwd` werden aufgerufen) | fehlende Datei/Archiv, kein Archiv, falscher Schalter, ohne Argument | Band `/dev/mt0`, `u` (braucht `sort`/`awk`), Blockung am Geraet |
| mt | Argumentzerlegung, `-t`, Kommandoabkuerzung, `ioctl` auf Datei und `/dev/null` | ohne Argument, unbekannt, `/dev/nrmt0` fehlt, `failed:`-Meldungen | **die Bandwirkung: der Emulator hat kein Bandgeraet** |
| mkfs | Groesse, Prototypdatei (Verzeichnis, Geraete), `m n`; geprueft mit Original-`icheck dcheck ncheck` und Datenbloecken | ohne Argumente, keine Zahl, zu klein, nicht anlegbar | Zeitstempel im Superblock (nicht ausgegeben) |
| icheck | gesund, `-b`, nach `clri` (fehlende Bloecke), `-s` Neuaufbau | fehlende Datei | Rohgeraet (k63/k64) |
| dcheck | gesund, `-i`, nach `clri` | fehlende Datei, falscher Schalter | `clri` der Wurzel (Original laeuft dann endlos) |
| ncheck | `-a -i -s`, nach `clri` | fehlende Datei, falscher Schalter | |
| clri | eine/mehrere Inodes, Inodeblock als `od`, Folgen in `ncheck/icheck/dcheck` | ohne/unsinnige Nummer, 0, ausserhalb, fehlende Datei | Geraete |
| df | Abbild, mehrere, `mkfs`-Abbild | fehlende Datei, kein Dateisystem | ohne Argument (haengt von der Platte ab) |
| convert | `to` und `from` hin und zurueck (`cmp`), Superblock, Inodes, Verzeichnis (`od`); Freilisten-Kette (200 Bloecke) | Usage, fehlende Datei, Lesefehler | Geraeteeintraege: **Original meldet `read error block : 0x0209`** (Geraetenummer als Blockadresse behandelt, `fs.img`) |
| mount | `/usr` ab- und wieder einhaengen, `-r`, mtab-Liste | doppelt, fehlendes Geraet/Verzeichnis, Argumentzahl | andere Laufwerke |
| umount | wie oben | nicht eingehaengt, fehlt, ohne Argument, `/usr` belegt | |
| nroff | `-T1152`, Fuellen, Blocksatz, Makros, Register, Zeichenketten, `.ta .tm .ie`, `-ms`, `-i` (stdin) | Tabelle/Makros/Datei fehlen, falscher Schalter | Tabellen liegen nicht auf der `usr`-Platte: die Probe haengt `/usr` aus und richtet `/usr/lib` auf der Wurzel ein; `ms.txt` setzt das Datum fest (`.DA`, sonst steht das heutige in der Fusszeile); `troff`-Ausgabegeraete |
| adb | `$m`, `?i ?x ?o`, Ausdruecke, `$v $s`, Kernbild (`$r $c $m`, `name/d`), Haltepunkt `:b :r :s :c $b` (Programm mit `cc` erzeugt) | unbekanntes Symbol, fehlende Datei, ungueltiger Schalter | Schreiben (`-w`, `?w`), Fliesskommaformate |
| passwd | `/dev/tty` durch eine Datei ersetzt (auf der Wurzelkopie): leeres/kurzes/nur Ziffern/gutes Kennwort, ohne Argument, `/etc/ptmp` belegt; Hash durch Anmeldung mit `/bin/login` (richtig und falsch) | unbekannter Benutzer, Sperrdatei | Nicht-root (kein `su` auf den Disketten), alte-Kennwort-Abfrage |
| stty | alle Modusgruppen, Verzoegerungen, Terminaltypen, `erase kill width length` am Konsolgeraet, danach wiederhergestellt | unbekannter Modus, `bs0 tab2` | `hup`; Wirkung auf Ein-/Ausgabe (kein Lesen am Terminal) |

Die Proben sagen nichts ueber nicht aufgerufene Schalter oder Grenzfaelle (Plan 53: hohe Abdeckung nur fuer geaenderte Programme).

## 3a. Abdeckung aller Programme

Die 56 Programme (55 mit Quelle + `nroff`): **44 Laufproben**.  Ohne Probe:

* `ps`, `pstat`: Ausgabe haengt am Kernelzustand; kregress `b10` (ps) und `pp pi pf` (pstat) vergleichen sie normalisiert, `test_plus_cpa_k65`
  wertet beide nach dem Auslagern aus.
* `login`, `init`, `getty`: Boot bis `login:`/`#` (`test_plus_cpa_io` C3.3/C3.4, kregress BOOT); `login` zusaetzlich in der Probe `passwd` (Kandidat ist
  dort aber `passwd`, nicht `login`).  Ein neu gebautes `init`/`getty`/`login` braucht den Boot-Test mit eigener Wurzeldiskette.
* Werkzeugkette `cc c0 c1 c2 cpp as ld`: **keine eigene Probe**.  Jede fehlerhafte Stufe erzeugt falsche oder keine Binaerdateien; der Selbstbau
  (`test_plus_selbstbau.py`, Fixpunkt: neu gebaute Kette baut sich selbst bitgleich), die Arbeitstests `b4 b8 b9` und der Basisbau `o` mit
  anschliessenden Laufproben pruefen das schaerfer als ein Ausgabevergleich.  `cc` und `ld` laufen ausserdem in der Probe `adb`.
* Ergaenzungen (`userspace/ergaenzung`): eigene `erg.py`-Tests.

kregress/k63/k64/Boot-Tests arbeiten mit den Binaerdateien der Originaldisketten; einen **neu gebauten** Kandidaten nimmt nur die Laufprobe (`--bin`).
Deshalb haben auch `ls cat echo sh cmp dd mkdir rm rmdir df mkfs icheck dcheck ncheck clri mount umount` eine Probe.

## 4. Wirksamkeitsnachweis (gemessen 2026-12-12)

* `soll` mit den Originalen: je Probe zwei Laeufe gleich.
* `pruefen` mit den Originalen: 18 ok, 0 FAIL (Exit 0).
* Falsche Kandidaten (`cp` als `mv`, `mv` als `cp`, `cat` als `wc`, `echo` als `kill`): 4 von 4 rot (Exit 1).  Der Helfer `kill -9` in der
  kill-Probe verhindert, dass ein wirkungsloses `kill` die Sitzung haengen laesst.
* **B2 Schritt 2 (gemessen 2026-12-15):** `pruefen` mit den Originalen 43 ok, 1 FAIL (`nroff`: Datum der `-ms`-Fusszeile; behoben mit `.DA` in
  `ms.txt`, `soll` neu aufgenommen, zwei Laeufe gleich).  Vertauschte Kandidaten (`rm`<->`rmdir`, `icheck`<->`dcheck`, `ls` als `echo`, `cmp` als
  `cat`, `mount` als `umount`, `hex` als `od`): 8 von 8 rot (Exit 1), eine Sitzung 211 s.
* Haenger (`cat` als `pwd`, liest vom Terminal): `pwd` und die folgende `who` rot mit "no output (hang)", Sitzung endet nach 52 s (Exit 1).
