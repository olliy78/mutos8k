# W8c: `crt0.o`, `mcrt0.o` -- Abschnittssymbol-Wert (Ergebnis: NICHT belegt, nicht umgesetzt)

Stand 2026-12-15, Branch `us-wk-w8c` (aus `main` b11b76b).  Nur Quelltext- und Datenauswertung auf dem Host (kein Gastlauf: es gibt keine
Quellform, die der ausgelieferte `as` anders uebersetzen koennte, siehe 2, und keinen zweiten Orakel-Wert, siehe 3).  *Gemessen* = am Original/Quelltext
nachgeprueft, *Annahme* = ausdruecklich markiert.

## 1. Befund (gemessen)

* Original `crt0.o` (200 B): Text 0x30, Daten 2, BSS 2; Symbole `BSS_B` und `crt0_s_d` beide Typ 0x1E, **Wert 0x34** = Text+Daten+BSS = `sectab[5].se_d`.
  Original `mcrt0.o` (548 B): Text 0x92, Daten 0x1E, BSS 4; `BSS_B`, `mcrt0_s_d` Typ 0x1E, **Wert 0xB4** = 0x92+0x1E+4.  (Gelesen mit `w9dfs.holen` aus `usr:lib/*.o`.)
* Original `libc.a`, alle 140 Glieder ausgewertet (Symbolsatz 12 B je Eintrag): **24 Abschnittssymbole** (Typ 0x1E: `BSS_B` in 22 Gliedern, `c__d` in `doscan ecvt atof`), **alle Wert 0**, auch bei Gliedern mit Text, Daten und BSS (z. B. `getgrent`: 298/18/722).
* Auf allen Originaldisketten (6 Platten, `w9dfs.eintraege`, und alle `best_*.zip`) gibt es als Objekte nur `crt0.o`, `mcrt0.o`, `libc.a`.  **Kein weiteres Orakel.**

## 2. Warum der W8b-Versuch wirkungslos blieb (Quellbefund; Gastlog des Versuchs existiert nicht mehr, daher *teilweise Annahme*)

* `gca80` ist **kein** "Modul endet im Abschnitt"-Merker: `passini` setzt `gca80 = 1` am Anfang **jedes** Moduls (`as_main.c`), `$NONSEG`/`$NONSEGMENTED` (`secdir(1, 0)`) ebenfalls, und im ausgelieferten `as` liest es **niemand** (`rg gca80 userspace/as`: nur Schreibstellen).  Er ist also der Merker "nichtsegmentiert" (*Annahme* fuer die Bedeutung) und ab Modulbeginn konstant 1; eine Regel, die darauf aufbaut, kann nichts unterscheiden.  Die W8b-Annahme "vom Original nur geschrieben = Hinweis auf eine Rolle am Modulende" trifft deshalb nicht zu.
* Der ausgelieferte `as` kann diesen Wert aus **keiner** Quellform erzeugen: Abschnittsnamen tragen Typ 0x1E (`secdir`, `*a = 30`); die Verschiebung um `se_d` im Durchlauf 1 (`as_hash.c`: `switch (s_t & ~0x20)`) gilt nur fuer Typ 3 und 4; sonst bleibt `s_v` aus Durchlauf 0, und dort ist es 0.  Das deckt sich mit den 30-60-s-Laeufen aus W8b (alle Quellvarianten: 0) und mit dem Test der Optionen: `as` kennt nur `-u -d -c -l -o`, keine beeinflusst Symbolwerte.
* Der Unterschied liegt also im Code des **aelteren `as`** (wie schon bei der `~f`-Regel, `asx`), nicht in der Quelle.  *Annahme*: `crt0.s`/`mcrt0.s` des Originals haben ausserdem eine andere Form als unsere Rekonstruktion (diese ist nach dem Glied- und Programmabbild gebaut); das ist nicht pruefbar.

## 3. Warum keine Regel belegt ist

Die Daten legen einen Unterschied fest, aber keinen Mechanismus:

* Einziger beobachteter Unterschied der zwei Positiven zu den 138+ Negativen in unseren Quellen: **das Modul endet in einem `$SECTION`-gewaehlten Datenabschnitt** (Quellen `userspace/libc/*.s`: von 65 Assemblerquellen enden nur `crt0.s`/`mcrt0.s` so; 3 enden in `$CODE`, 4 in `$SDEFAULT`, 56 haben keine Abschnittsdirektive; die C-Module enden stets in `$CODE`).  Zwei Beobachtungen sind mit mehreren Regeln vereinbar (Modulende im Abschnitt; "Abschnitt `<modul>_d` mit `WV`-Inhalt"; zwei benannte Abschnitte *und* kein folgendes `$CODE`/`$SDEFAULT` ...), und ein Gegenbeispiel, das sie trennt, gibt es nicht.  `$SDEFAULT` selbst waehlt Abschnitt 3 (= Daten, `secdir` K=3), "Modulende in Abschnitt 3" allein trennt also nicht (`fork` endet so, Wert 0).
* Jede Regel waere eine Sonderregel, die nur diese zwei Dateien trifft, und ihre Quelle (`crt0.s`) ist selbst eine Rekonstruktion.  Auftragsgemaess **nicht umgesetzt**.  `as`/`asx`, Quellen und Bau unveraendert; `libc.a` bleibt 140/140 bytegleich (Stand W8b), die Regression wurde nicht neu gefahren, weil nichts am Bau geaendert wurde.

## 4. Stand und naechster Schritt

* `crt0.o`/`mcrt0.o`: weiter Klasse E (je 2 Byte, Offset 188/200 bzw. 536/548); Text, Daten, BSS, Relokation, Exporte gleich; `ld -s`-Ergebnisse unberuehrt (W9: 55/55).  Erklaerter Unterschied (`ERWARTET` in `w9d.py`) bleibt.
* Was einen Beleg liefern wuerde: ein weiteres vom aelteren `as` erzeugtes Objekt mit Abschnittssymbolen (etwa auf einer noch nicht ausgewerteten Diskette/Sicherung), oder die Original-`crt0.s`.  Ohne das bleibt die Abweichung dokumentiert.
