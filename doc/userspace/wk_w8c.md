# W8c: `crt0.o`, `mcrt0.o` -- Abschnittssymbol-Wert (Ergebnis: BYTEGLEICH durch eine ANNAHME-Regel in `asx`)

Stand 2026-12-15, Branch `us-wk-w8c` (aus `main` b11b76b).  Abschnitte 1-3: Quelltext- und Datenauswertung auf dem Host; Abschnitt 4: Entscheidung des Projektinhabers (2026-12-15) und Gastlauf.  *Gemessen* = am Original/Quelltext
nachgeprueft, *Annahme* = ausdruecklich markiert.

## 1. Befund (gemessen)

* Original `crt0.o` (200 B): Text 0x30, Daten 2, BSS 2; Symbole `BSS_B` und `crt0_s_d` beide Typ 0x1E, **Wert 0x34** = Text+Daten+BSS = `sectab[5].se_d`.
  Original `mcrt0.o` (548 B): Text 0x92, Daten 0x1E, BSS 4; `BSS_B`, `mcrt0_s_d` Typ 0x1E, **Wert 0xB4** = 0x92+0x1E+4.  (Gelesen mit `w9dfs.holen` aus `usr:lib/*.o`.)
* Original `libc.a`, alle 140 Glieder ausgewertet (Symbolsatz 12 B je Eintrag): **24 Abschnittssymbole** (Typ 0x1E: `BSS_B` in 22 Gliedern, `c__d` in `doscan ecvt atof`), **alle Wert 0**, auch bei Gliedern mit Text, Daten und BSS (z. B. `getgrent`: 298/18/722).
* Auf allen Originaldisketten (6 Platten, `w9dfs.eintraege`, und alle `best_*.zip`) gibt es als Objekte nur `crt0.o`, `mcrt0.o`, `libc.a`.  **Kein weiteres Orakel.**

## 2. Warum der W8b-Versuch wirkungslos blieb (Quellbefund; Gastlog des Versuchs existiert nicht mehr, daher *teilweise Annahme*)

* `gca80` ist **kein** "Modul endet im Abschnitt"-Merker: `passini` setzt `gca80 = 1` am Anfang **jedes** Moduls (`as_main.c`), `$NONSEG`/`$NONSEGMENTED` (`secdir(1, 0)`) ebenfalls, und im ausgelieferten `as` liest es **niemand** (`rg gca80 mutos8000/userspace/as`: nur Schreibstellen).  Er ist also der Merker "nichtsegmentiert" (*Annahme* fuer die Bedeutung) und ab Modulbeginn konstant 1; eine Regel, die darauf aufbaut, kann nichts unterscheiden.  Die W8b-Annahme "vom Original nur geschrieben = Hinweis auf eine Rolle am Modulende" trifft deshalb nicht zu.
* Der ausgelieferte `as` kann diesen Wert aus **keiner** Quellform erzeugen: Abschnittsnamen tragen Typ 0x1E (`secdir`, `*a = 30`); die Verschiebung um `se_d` im Durchlauf 1 (`as_hash.c`: `switch (s_t & ~0x20)`) gilt nur fuer Typ 3 und 4; sonst bleibt `s_v` aus Durchlauf 0, und dort ist es 0.  Das deckt sich mit den 30-60-s-Laeufen aus W8b (alle Quellvarianten: 0) und mit dem Test der Optionen: `as` kennt nur `-u -d -c -l -o`, keine beeinflusst Symbolwerte.
* Der Unterschied liegt also im Code des **aelteren `as`** (wie schon bei der `~f`-Regel, `asx`), nicht in der Quelle.  *Annahme*: `crt0.s`/`mcrt0.s` des Originals haben ausserdem eine andere Form als unsere Rekonstruktion (diese ist nach dem Glied- und Programmabbild gebaut); das ist nicht pruefbar.

## 3. Warum die Daten keine Regel belegen (Stand vor der Entscheidung)

Die Daten legen einen Unterschied fest, aber keinen Mechanismus: Einziger beobachteter Unterschied der zwei Positiven zu den 138+ Negativen ist, dass das Modul in einem `$SECTION`-gewaehlten Datenabschnitt endet (Quellen `mutos8000/userspace/libc/*.s`: nur `crt0.s`/`mcrt0.s`; 3 enden in `$CODE`, 4 in `$SDEFAULT`, 56 ohne Abschnittsdirektive; C-Module enden in `$CODE`).  Zwei Beobachtungen sind mit mehreren Regeln vereinbar, ein trennendes Gegenbeispiel gibt es nicht.  `$SDEFAULT` waehlt Abschnitt 3, "Modulende in Abschnitt 3" allein trennt nicht (`fork`, Wert 0).

## 4. Entscheidung und Umsetzung (Gastlauf, gemessen)

**Entscheidung des Projektinhabers 2026-12-15**: Ziel ist Bytegleichheit von `crt0.o`/`mcrt0.o`; die Regel wird als **ANNAHME** in die Bauvariante `asx` (`-DASX`, wie die `~f`-Regel aus W8b) eingebaut, obwohl sie nur durch diese zwei Objekte belegt ist.

**Regel (ANNAHME, Belege: 2 Positive enden in `$SECTION`, 140 libc-Glieder enden in `$CODE` und bleiben 0)**: Endet ein Modul in einem benannten `$SECTION` (letzte Abschnittswahl), so erhalten seine Abschnittssymbole (Typ 0x1E) den Wert der Gesamtgroesse `sectab[5].se_d` (Text+Daten+BSS), sonst 0.
* Ausloeser (nicht `gca80`, siehe 2): Merker `asxend` (`as_ini.c`).  Pass 0: `secdir` (benanntes `$SECTION`, Fall 2) setzt 1, jedes `secsel` (alle anderen Abschnittswechsel, `$CODE`, `$SDEFAULT`, ...) loescht 0, `passini` loescht zu Modulbeginn.  Pass 1: `as_hash.c`, `case 30` der Symbolausgabe setzt `s_v = sectab[5].se_d`, wenn der Merker gesetzt ist.
* Alles unter `#ifdef ASX`; der Standard-`as` bleibt unveraendert (Quelltext, Bytes).  Weil der Merker ueber Module reicht, bekommt `plan_von("asx")` (`w9c.py`) das `#define ASX 1` jetzt vor **jede** `.c`-Datei von `as` (W8b: nur `as_ini.c`); `tests/test_userspace_wk_w8b.py` angepasst.

**Messungen** (`K1520EMU=/home/olliy/projects/a5120emu`):
* `w9c.py alles --nur xcc,var_c2xas,instage_asx`: alle rc=0 (1741 s Wanduhr); danach `w9c.py alles --jobs 6`: **55 von 55 BYTE-IDENTICAL**, Kernel-Boot-Test ok (7777 s).
* `w9d.py libc` (4 Teilboots + R130 + Merge): `o/crt0.o` (200 B), `o/mcrt0.o` (548 B), `o/libc.a` (71914 B) sind **gleich** den Originalen `usr:lib/crt0.o`, `lib/mcrt0.o`, `lib/libc.a` (Vergleich mit `w9d.hol`, Byte fuer Byte).  Die 2 Byte je Objekt waren die Werte der Symbole `BSS_B`/`crt0_s_d` bzw. `mcrt0_s_d` (Offset 188/200 bzw. 536/548).
* Der `ERWARTET`-Eintrag fuer `crt0.o`/`mcrt0.o` (usr, cc2) in `w9d.py` ist entfernt.

## 5. Stand

* `crt0.o`, `mcrt0.o`, `libc.a`: bytegleich.  Die Regel bleibt eine **Annahme** (zwei Belege fuer die Wirkung, 140 fuer das Nichtwirken); ein weiteres vom aelteren `as` erzeugtes Objekt mit Abschnittssymbolen oder die Original-`crt0.s` wuerde sie bestaetigen oder widerlegen.
* `asx` bleibt ein zweites `as`-Binary nur fuer den Bau von `libc.a`/`crt0.o`/`mcrt0.o`; es liegt nicht auf den Systemdisketten.

## Nachtrag: Disketten neu gebaut (2026-12-15, gemessen)

`w9c.py chgrp --work W`, danach `w9d.py bau --nur usr,cmd,cc2` im Gast (cc2 braucht die neuen usr/cmd; `--nur usr,cc2` bricht ohne `neu_cmd.hfe` ab).
`w9d.py vergleich`: **usr, cmd, cc2 je 0 Fehler** (nur mtime als Hinweis), `lib/crt0.o`, `lib/mcrt0.o`, `lib/libc.a` gleich dem Original.
root, bin, cc1 wurden in diesem Lauf nicht neu gebaut (nicht betroffen).
