# W8b: `libc.a`, `crt0.o`, `mcrt0.o` bytegleich im Gast (Plan 52 Abschnitt 5c Punkt 5)

Stand 2026-12-12, Branch `us-wk-w8b` (aus `us-wk-w9d`/`main` 4275fe5, nicht gemergt).  Alles *gemessen* (`K1520EMU=/home/olliy/projects/a5120emu`), sonst als *Annahme* markiert.
Werkzeug: `tools/userspace/w9d.py libc` (Gastbau), `tools/userspace/w9c.py instage asx` (Job `instage_asx`), Quellen `userspace/libc/`, `userspace/as/as_ini.c`.
Vorgaenger: `wk_w8.md` (Klassen G/E/A), `wk_w9d.md`.

## 1. Ergebnis

@@ERGEBNIS@@

## 2. Die `~f`-Regel des aelteren `as` (24 E-Glieder)

* **Befund (gemessen)**: `cc` schreibt vor jede Prozedur die Marke `~~f:` (zwischen `G _f PR` und `E`).  Der `as` des Originals gibt dem Symbol `~f` den Wert **Textadresse des Prozedurbeginns**
  (Zaehler des Textabschnitts); der ausgelieferte `as` gibt ihm den Zaehler des **aktuellen** Abschnitts -- nach `end` ist das der Datenabschnitt (`endproc` ruft `secsel(3)`), also die Groesse der bis dahin
  gesehenen Daten.  Messung am Original (`/tmp`-Skript, nicht eingecheckt): **alle 118** `~f`-Symbole der ausgelieferten `libc.a` haben den Wert des Symbols `_f` (Typ Text).
  Mit dieser Regel (auf dem Host an unseren Objekten nachgerechnet) sind alle 24 E-Glieder bytegleich; es bleiben nur die 5 A-Glieder.
* **Umsetzung**: Bauvariante `asx` des `as` -- `userspace/as/as_ini.c`, Funktion `nodeset`, Fall 0: unter `#ifdef ASX` `a->s_v = sectab[2].se_pc` (Textzaehler) statt `g9046`.  Der Standard-`as`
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
* **Datum**: je Glied ein eigenes Datum (1986-06-27 bis 1986-07-23, gemessen am Kopf der ausgelieferten `libc.a`; `userspace/libc/libc.dates`, 140 Zeilen `NAME.o SEKUNDEN`, Wachter in `tests/test_w9d.py`).
  Das Merge-Boot baut zuerst `settime` (`userspace/libc/settime.c`, `utime(2)`), setzt je Glied die Zeit und ruft dann `ar q libc.a NAME.o` in der Reihenfolge von `libc.order`.
* `ar` ist das im Gast gebaute (w9c-Ergebnis), unveraendert.

## 5. `crt0.o`, `mcrt0.o`

@@CRT@@

## 6. Rundlauf und Pruefungen

@@PRUEF@@

## 7. Abweichungen und Offenes

@@OFFEN@@
