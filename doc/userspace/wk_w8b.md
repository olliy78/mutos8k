# W8b: `libc.a`, `crt0.o`, `mcrt0.o` bytegleich im Gast (Plan 52 Abschnitt 5c Punkt 5)

Stand 2026-12-12, Branch `us-wk-w8b` (aus `us-wk-w9d`/`main` 4275fe5, nicht gemergt).  Alles *gemessen* (`K1520EMU=/home/olliy/projects/a5120emu`), sonst als *Annahme* markiert.
Werkzeug: `tools/userspace/w9d.py libc` (Gastbau), `tools/userspace/w9c.py instage asx` (Job `instage_asx`), Quellen `mutos8000/userspace/libc/`, `mutos8000/userspace/as/as_ini.c`.
**Nachtrag 2026-12-15: `crt0.o`/`mcrt0.o` sind seit W8c bytegleich (ANNAHME-Regel in `asx`, `wk_w8c.md`); die Abschnitte 5 und 7 unten beschreiben den Stand davor.**
Vorgaenger: `wk_w8.md` (Klassen G/E/A), `wk_w9d.md`.

## 1. Ergebnis

* **`libc.a` BYTEGLEICH** (71914 B, 140 Glieder, einschliesslich Gliedkoepfe: Datum, uid 0, gid 1, Modus 0100664), im Gast gebaut (`w9d.py libc`, 4 Teilboots + R130-Boot + Merge-Boot, 451 s/413 s/278 s/117 s/91 s/407 s Wanduhr).
  Vorher 111 G / 24 E / 5 A; jetzt **140 G**.  Kein Robotron-Objekt im Bau.
* **`crt0.o`, `mcrt0.o`: weiter Klasse E** (Text, Daten, BSS, Relokation gleich; nur der Wert der Abschnittssymbole `BSS_B`/`crt0_s_d` bzw. `BSS_B`/`mcrt0_s_`: Original 0x34 bzw. 0xB4 = Gesamtgroesse, wir 0).  **Offen, braucht eine Entscheidung/weitere Messung**, Abschnitt 5.
* **Systemdisketten neu** (`w9d.py bau --nur usr,cc2` mit der neuen `libc.a`, die uebrigen vier Disketten unveraendert): `w9d.py vergleich`: **0 Fehler**, `libc.a` steht nicht mehr unter den Unterschieden; es bleiben `crt0.o`/`mcrt0.o` (usr, cc2), mtab/utmp, mtime.
  `w9d.py funktion`: OK (`summe = 5050`).  **`w9c.py alles` mit dem neuen Satz: 55 von 55 BYTE-IDENTICAL**, Kernel bytegleich, Boot-Test ok (Wanduhr 6474 s, `--jobs 6 --neu`, mit dem neuen Job `instage_asx`).

## 2. Die `~f`-Regel des aelteren `as` (24 E-Glieder)

* **Befund (gemessen)**: `cc` schreibt vor jede Prozedur die Marke `~~f:` (zwischen `G _f PR` und `E`).  Der `as` des Originals gibt dem Symbol `~f` den Wert **Textadresse des Prozedurbeginns**
  (Zaehler des Textabschnitts); der ausgelieferte `as` gibt ihm den Zaehler des **aktuellen** Abschnitts -- nach `end` ist das der Datenabschnitt (`endproc` ruft `secsel(3)`), also die Groesse der bis dahin
  gesehenen Daten.  Messung am Original (`/tmp`-Skript, nicht eingecheckt): **alle 118** `~f`-Symbole der ausgelieferten `libc.a` haben den Wert des Symbols `_f` (Typ Text).
  Mit dieser Regel (auf dem Host an unseren Objekten nachgerechnet) sind alle 24 E-Glieder bytegleich; es bleiben nur die 5 A-Glieder.
* **Umsetzung**: Bauvariante `asx` des `as` -- `mutos8000/userspace/as/as_ini.c`, Funktion `nodeset`, Fall 0: unter `#ifdef ASX` `a->s_v = sectab[2].se_pc` (Textzaehler) statt `g9046`.  Der Standard-`as`
  bleibt unveraendert (Rundlaufwaechter: `w9c.py instage as` bleibt BYTE-IDENTICAL, siehe 6).  Gebaut wird `asx` wie `as` (w9c, Quellform `plan_von("asx")`: `#define ASX 1` vor `as_ini.c`; gleiche Stufen, gleiche
  Variante c2xas): **`asx` unterscheidet sich vom ausgelieferten `as` in genau 2 Byte** (Dateioffset 17437/17438 = ein Adresswort im Text von `nodeset`); Job `instage_asx` in `w9c.py alles` (kein Byte-Vergleich).
* **Einsatz**: kein Schalter in `cc` noetig.  Der Bau ruft `cc -O -S` (cpp, c0, c1, c2 -- derselbe Text, den `cc -c` dem `as` gibt) und danach `/tmp/asx -u -o NAME.o NAME.s`
  (`w9d.py`, `libc_script`); fuer `popen`/`system` `xcc -O -Xb -S` (R130).  Gegenprobe: acht E-Glieder (`rand getgrent doscan timezone malloc ctime sleep crypt`) mit `cc -O -S` + `asx`
  im Gast: alle 8 bytegleich zum Original, mit dem ausgelieferten `as` keines.
* *Annahme*: der `as` des Originals ist ein aelterer Stand desselben Programms (Befund 5e des c2 gleich); wie er die Marke intern behandelt (`PR` waehlt den Textabschnitt vor der Marke, oder die Marke zaehlt im Text), ist am Objekt nicht zu unterscheiden.

## 3. Die fuenf A-Glieder (`fltpr ecvt atof frexp ldexp`)

* **`frexp`, `ldexp`, `fltpr`** sind von Hand geschriebener Assembler: neue Quellen aus der Disassemblierung des ausgelieferten Glieds (`z8kdis --format as`), Marken und Deklarationsreihenfolge aus dessen
  Symboltabelle.  Die Tabelle ist die **Reihenfolge der ersten Nennung** (`symget` im zweiten Durchlauf); eine echte Befehlsfolge liefert sie von selbst (`jr z,small` vor `rue:`), die Datenwortform
  nicht -- darum waren sie A.  Zwei Feinheiten, am Original gemessen: `sign`/`decpt` (`fltpr`) und `NU` (`ldexp`) sind **vor** der Prozedur als `G NAME L` deklariert, die Definition steht danach.
  Die EPA-Befehle (`EXT4F`/`EXT0F`, Fliesskomma) bleiben Datenworte (`WV`), der `as` hat dafuer keine Mnemoniken; ihre Operanden (Marken, Relokationen) stehen als Namen.  Ergebnis: **alle drei G**.
* **`ecvt`, `atof`** sind im Original C, vom Robotron-`cc` uebersetzt.  **Der ausgelieferte `c1` laeuft auf diesen Quellen im Gast nicht durch**: `Fatal error in /usr/lib/c1` ist ein **`Illegal instruction - core dumped`**
  (SIGILL, gemessen: `c1` von Hand gestartet, die Shell meldet es) -- *Annahme*: ein vom Emulator nicht ausgefuehrter EPA-Befehl in `c1` selbst (`c1` faltet Fliesskommakonstanten mit eigenen EPA-Befehlen);
  `10.` im Quelltext von `ecvt` wurde noch uebersetzt, das Ende der Ausgabe fehlt (Pufferverlust).  Das ist eine Eigenschaft der Maschine (Emulator), nicht der Quellen oder des Werkzeugs.
  Darum stehen `ecvt.s` und `atof.s` jetzt in der **Form der Compilerausgabe (c1 + c2)**: `~~f:`-Marken, `~name:=...`-Zeilen (Parameter, Register- und Stapelvariablen), Konstantenbloecke
  (`$DATA / $SECTION c__d / I / L6000: WV .. / $CODE`), `~buf:=L10`-Block fuer `static char buf[80]`, c1-Marken `L4 L9001 L6003 ...`; Text aus der Disassemblierung des Glieds, EPA-Befehle als `WV`.
  Die Reihenfolge der Symbole ergibt sich aus der Lage der Zeilen (gemessen: beide Glieder **G** mit `asx`).  Der Weg ist umkehrbar: sobald der Emulator den fehlenden EPA-Befehl kann, kann `cc -O -S` den Text aus
  `original/unix-v7/usr/src/libc/gen/atof.c`/`ecvt.c` erzeugen (Vergleich mit den hier eingecheckten `.s`: *offen*, nicht gemessen).
* Herkunft der Quellen: **rekonstruiert** (Disassemblat + Symboltabelle des ausgelieferten Glieds), kein Robotron-Objekt im Bau; Kopfzeile jeder Datei sagt es.

## 4. Archiv

* `ar q` uebernimmt Datum, uid, gid und Modus des Glieds aus der Objektdatei (`stat`).  uid 0, gid 1 und Modus 0100664 ergeben sich im Gast wie bisher (`root` mit gid 1, `umask 02`, `wk_w9d.md`).
* **Datum**: je Glied ein eigenes Datum (1986-06-27 bis 1986-07-23, gemessen am Kopf der ausgelieferten `libc.a`; `mutos8000/userspace/libc/libc.dates`, 140 Zeilen `NAME.o SEKUNDEN`, Wachter in `tests/test_w9d.py`).
  Das Merge-Boot baut zuerst `settime` (`mutos8000/userspace/libc/settime.c`, `utime(2)`), setzt je Glied die Zeit und ruft dann `ar q libc.a NAME.o` in der Reihenfolge von `libc.order`.
* `ar` ist das im Gast gebaute (w9c-Ergebnis), unveraendert.

## 5. `crt0.o`, `mcrt0.o`

Gemessen: mit dem ausgelieferten `as` und mit `asx` ist in `crt0.o`/`mcrt0.o` nur der Wert der Abschnittssymbole falsch (0 statt Gesamtgroesse: Text + Daten + BSS = `sectab[5].se_d`).  Nur diese beiden Module haben ein Abschnittssymbol mit Wert
ungleich 0; in allen 140 Gliedern der `libc.a` (auch den handgeschriebenen `fork cerror signal mcount` mit `$SECTION BSS_B`, und `ecvt`/`doscan` mit zwei `$SECTION`) ist der Wert 0.
Probiert, **ohne Wirkung** (alles mit dem ausgelieferten `as`, je Lauf 30-60 s): alle 6 Reihenfolgen von Prozedur/BSS-Abschnitt/Datenabschnitt mit und ohne `$SDEFAULT`, `$CODE`/`$DATA` statt `$SDEFAULT`, `$SDEFAULT` am Ende, ohne `$REL`,
Aufrufoptionen `-l`, `ld -r` mit `-x -d -X -s -u` (letzteres wie W8 Nr. 7).  Probiert und **verworfen** (Bauvariante, am Original geprueft): "ein Modul, das innerhalb eines `$SECTION` endet (Flag `gca80`, vom Original nur geschrieben), setzt den Abschnittssymbolen am
Modulende die Gesamtgroesse" -- als `asx`-Regel gebaut und im Gast geprueft, **wirkungslos** (Werte blieben 0; Ursache nicht weiter verfolgt), wieder entfernt.
Schluss aus den Daten (*Annahme*): der Wert ist nicht eine Funktion des Quelltextanfangs (BSS_B wird in `crt0` und `fork` an gleicher Stelle zum ersten Mal genannt), also schreibt der aeltere `as` die Abschnittssymbole spaeter als der heutige
(am Modulende?) oder `crt0.s`/`mcrt0.s` des Originals sehen anders aus als unsere Rekonstruktion.  `crt0.o`/`mcrt0.o` liegen auf den Originaldisketten mit dem Datum der Installation (1987-03-17 22:18/22:20) neben `c2`/`cpp`, nicht neben dem Bau von `libc.a` (Gliedstempel 1986-06/07).
Auf den Systemdisketten: erklaerter Unterschied (`ERWARTET` in `w9d.py`), kein Fehler; das Binden mit `ld -s` ist davon nicht betroffen (W9: 55/55).

## 6. Rundlauf und Pruefungen

* `w9d.py libc` (Rundlauf): `o/libc.a` == Original (71914 B, `cmp`); `crt0.o`/`mcrt0.o` je 2 Byte verschieden (Offset 188/200 bzw. 536/548).  Pytest: `tests/test_userspace_wk_w8b.py` (`~f`-Regel an der ausgelieferten `libc.a`: 118 von 118; Quellform der fuenf A-Glieder; `asx` = `as` + ein Define;
  `plan_von("asx")` unterscheidet sich von `as` nur in `as_ini.c`), `tests/test_w9d.py` (`libc.dates` = Gliedkoepfe der ausgelieferten Bibliothek, uid/gid/Modus).  `w9d.py --check` prueft `libc.dates` und `settime.c`.
* Der Standard-`as` bleibt bytegleich: `w9c.py instage as` mit dem Stand dieser Aenderung: **BYTE-IDENTICAL** (35814 B); `asx` unterscheidet sich vom ausgelieferten `as` in 2 Byte.
* Neu: `mutos8000/userspace/libc/libc.dates`, `mutos8000/userspace/libc/settime.c` (Bauhilfe), w9c-Job `instage_asx`, `w9d.py libc --asx DISK`.

## 7. Abweichungen und Offenes

* **`crt0.o`/`mcrt0.o` (E)**: Abschnitt 5.  Naechster Schritt waere ein Orakel fuer den aelteren `as` (z.B. ein weiteres Objekt aus dem selben Haus mit `$SECTION`-Datenabschnitt) oder die Entscheidung, eine Regel zu setzen, die nur diese zwei Dateien trifft.
* `ecvt`/`atof`: Quellen sind die Compilerausgabe-Form, nicht C.  Ursache der Unuebersetzbarkeit: `c1` stirbt im Gast mit SIGILL (*Annahme*: ein vom Emulator nicht ausgefuehrter EPA-Befehl); Befehl nicht ermittelt.  Das ist ein Emulator-Befund (separates Projekt).
* `fltpr frexp ldexp`: EPA-Befehle bleiben `WV`-Woerter (der `as` hat keine `EXT4F`/`EXT0F`-Mnemoniken fuer diese Formen; die Fliesskomma-Mnemoniken `FLDD` usw. wurden nicht gegen die Woerter abgeglichen).
* `asx` ist ein zweites `as`-Binary (2 Byte Unterschied), nur fuer den Bau von `libc.a` noetig; es liegt nicht auf den Systemdisketten.
* Reihenfolge der Glieddaten ist ein Datensatz (`libc.order`, `libc.dates`) aus der ausgelieferten Bibliothek (Metadaten, keine Objektbytes).
* Die neuen Systemdisketten wurden nur fuer `usr` und `cc2` neu gebaut (nur dort liegt `libc.a`); die uebrigen vier sind die des W9d-Laufs.
