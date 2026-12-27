# c2 auf dem Host (`tools/userspace/hostc2.py`)

Referenz fuer spaetere Arbeitspakete.  Entstanden in W7w (Plan 52, `as` bytegleich; Verlauf `doc/userspace/wk_w7w.md` Schritte 10-15,
Erstbericht `doc/userspace/wk_w7w_hostc2.md`).  Stand 2026-12-09.  Alles *gemessen*, soweit nicht als *Annahme* markiert.

## Wozu
Der rekonstruierte MUTOS-Optimierer c2 (`mutos8000/userspace/c2/c20.c`, `c21.c`, `c2.h`, die c2x-Module `c2x_*/c2N.c`) laeuft als natives
Linux-Programm.  Ein c2-Lauf dauert Millisekunden statt eines Gastlaufs (c2-Variante im Gast bauen ca. 6 min, `c2gegen.py lauf` bis 25 min
je Modul).  Damit lassen sich
* Quellformen suchen (welche C-Form gibt nach c2 die Befehlsfolge des Originals?) -- zusammen mit der c1-Ausgabe aus EINEM Gastlauf,
* c2x-Regeln entwickeln und gegen alle gemessenen Eingaben gegenpruefen, bevor eine Variante im Gast gebaut wird,
* Hypothesen ueber das Verhalten des aelteren c2 in Sekunden pruefen (W7w: sieben Hypothesen zu `codemove()`/ivloop an einem Nachmittag).

Der Gast bleibt der Massstab: jede Aenderung, die am Host stimmt, wird mit einem Bau im Gast bestaetigt (Variante + Programm, `vergleich`).

## Bestandteile (alles eingecheckt)
| Datei | Inhalt |
|---|---|
| `tools/userspace/hostc2.py` | `bauen`, `lauf`, `vergleich`, `korpus` (Aufrufe unten) |
| `tools/userspace/hostc2/shim.c` | freistehende Laufzeit: Systemaufrufe ueber `int 0x80`, stdio-Teilmenge, `sbrk` auf nullgefuellter Halde, `str*` |
| `tools/userspace/hostc2/include/stdio.h` | ersetzt `<stdio.h>` (auf dem Rechner gibt es kein 32-bit-libc) |
| `tests/data/hostc2/korpus.tar.gz` | Pruefkorpus: 71 Paare `PROG/MOD.s0` (c1-Ausgabe) + `PROG/MOD.s` (Ausgabe des ausgelieferten c2 im Gast), dazu `as/as_lex.sn` (c2x mit den as-Buchstaben, Gast), `as/as_dir.s0`, `as/as_misc.s0`; 307 KB |
| `tests/data/hostc2/kernel_plus.tar.gz` | Kernelkorpus (Plan 62 O0): c1-Ausgabe aller C-Module des Plus-Kernels, `tools/plus/kopt_korpus.py`; Auswertung `tools/plus/kopt_zaehlen.py` (`mutos-plus/doc/kopt.md`) |
| `tests/test_hostc2.py` | Host-Test: Stichprobe gleich Gast-c2, c2x-Varianten ohne Buchstaben gleich Standard, as-Regeln `D`, ganzer Korpus nur mit den bekannten Abweichungen |
| `tools/userspace/c2fnvgl.py` | eine Funktion einer c2-Ausgabe gegen das Originallisting (Zahl abweichender Zeilen, `--show`) |
| `tools/userspace/fnvergleich.py` | `snip --noopt` (c1-Ausgabe im Gast), `fdiff` (Befehle je Adresse im Gesamtbau), `sizes`, `diff`, `relist` |

Erzeugt, nicht eingecheckt: `mutos8000/userspace/c2/work/host/` (Binaries `c2`, `c2_NAME`; Quellkopien `src*`; ausgepackter Korpus `korpus/`).
Die Quellen in `mutos8000/userspace/c2/` werden NICHT veraendert (`python3 -I tools/userspace/c2gegen.py tokcheck` bleibt gruen).

## Aufrufe
```
python3 -I tools/userspace/hostc2.py bauen [--variante NAME]           # -> mutos8000/userspace/c2/work/host/c2[_NAME]; NAME aus c2gegen.VARIANTEN
python3 -I tools/userspace/hostc2.py lauf [--variante NAME] [-xBUCHST] IN.s OUT.s
mutos8000/userspace/c2/work/host/c2_NAME [-xBUCHST] IN.s OUT.s                    # dasselbe direkt (Aufruf wie das Gast-c2)
python3 -I tools/userspace/hostc2.py vergleich [--variante NAME] [--flags=-xD] [--gegen plain|NAME] [--ext .sn] [--quelle korpus|gegen]
python3 -I tools/userspace/hostc2.py korpus [--sichern]
```
* `lauf` baut ein veraltetes Binary vorher neu (Zeitstempel von `c20.c`, `c21.c`, `c2.h`, Variantenmodul, Huelle, `hostc2.py`).  Wer das
  Binary direkt aufruft, baut nach Quellaenderungen selbst (`bauen`).
* `vergleich` ohne `--gegen`: Host gegen die Gast-Ausgabe `MOD.s` jedes Paars; Exitcode 1 nur bei einer Abweichung ausserhalb der bekannten
  (`BEKANNT` in `hostc2.py`).  `--gegen plain`: Variante gegen den Host-Standard-c2 (Regressionspruefung einer c2x-Aenderung).
* `--quelle gegen`: statt des Korpus die aktuellen Gastmessungen unter `mutos8000/userspace/c2/work/gegen` (`c2gegen.py lauf`).
* `korpus --sichern`: packt den Korpus neu aus `work/gegen` (nach neuen `c2gegen.py lauf`-Messungen; Commit nicht vergessen).

## Nachweis (gemessen 2026-12-09, Korpus)
* Standard-c2 am Host gegen das ausgelieferte c2 im Gast: **69 von 71 Paaren byteweise gleich**; die zwei anderen siehe unten.
* Alle c2x-Varianten (`c2x`, `c2xas`, `c2xall`, `c2xed`, `c2xhz`, `c2xc1`, `c2xld`, `c2xcc`, `c2xc0`, `c2xcv`, `c2xcpp`, `c2xk`) ohne Buchstaben
  gegen den Host-Standard: je **71/71** (alle zwoelf am 2026-12-09 wiederholt, `vergleich --variante NAME --gegen plain`).
* `c2x -xmkwWs76andgoquv` auf `as/as_lex.s0` == `as/as_lex.sn` (Gast) byteweise.
* `c2xas -x...D`: aendert in den as-Modulen genau `yylex`, `cpool`, `mkpair`; alle drei gleich dem Original (Gesamtbau `as` bytegleich).

## Bekannte Abweichungen und Annahmen
(Stand B1a, 2026-12-12: F1, F2, F6 sind im Quelltext behoben (`mutos-plus/doc/abweichungen.md`).  Die NULL-Schutz-Ersetzungen in `bauen()` entfallen, `sh/fault` (Abw. 1) ist gleich dem Gast, Korpus 70/71; die Punkte 1 und 3 unten sind Vorgeschichte.)

1. `sh/fault`, eine Stelle: Gast `djnz`, Host `dec ; jr ne`.  Ursache gemessen: der Fehler F6 (`addsob()` liest `refc` eines nie
   initialisierten DEC-Knotens; im Gast Restinhalt der Halde, am Host 0).  Nicht nachbildbar ohne 16-bit-Halde (Knoten 24 statt 14 Byte).
   Folge: Ergebnisse, die von `djnz`-Entscheidungen abhaengen, im Gast bestaetigen.
2. `cpp/cpy`, drei Stellen (`-%2(r13)` im Gast, `@r13` am Host): Ursache **ungeklaert** (*Annahme*: Haldenrest oder Zeigerbreite).
3. Eingriffe nur in den Quellkopien (`hostc2.bauen`): `int conds[] {` -> `= {` mit `(int)`-Casts; vier Stellen, an denen der Gast Adresse 0
   liest, bekommen einen NULL-Schutz (`iterate()` zweimal, `retopt()`, `dualop()`, `equstr()`).  Was der Gast dort liest, ist *Annahme*
   (gestuetzt auf 69/71).
4. `int` und Zeiger sind am Host 32 Bit (die Quellen casten Zeiger nach `int`), im Gast 16 Bit.  Uebersetzt mit `-fno-common
   -fno-toplevel-reorder -fno-zero-initialized-in-bss`: die Reihenfolge der Globalen aus `c2.h` bleibt wie im Gast, und die mit `= 0`
   initialisierten Schalterworte `xfl*` liegen in `.data` -- sonst ueberschreibt der V7-Ueberlauf in `opsetup()` (ein Eintrag hinter
   `ophash`) das Wort `xfl` (gemessen: ohne die Option wich c2x ohne Buchstaben in 16 von 71 Paaren ab).
5. Die drei as-Zusatzdateien im Korpus sind ein Stand der as-Quellen vom 2026-12-08 (vor W7w Schritt 14/15).  Fuer den Regeltest (`D`) genuegt
   das; fuer Quellformarbeit an as die c1-Ausgabe neu holen (`snip --noopt`, s. u.).  Beispiel: `secsel` zeigt auf `as_dir.s0` 14 Zeilen,
   im Gesamtbau ist es gleich.

## Arbeitsweise (bewaehrt in W7w)
**Quellform einer Funktion suchen**
1. Varianten als Schnipsel schreiben: je Datei `#include "PROG.h"` (bzw. die Kopfdateien des Programms) + noetige `extern`/`#define` + die Funktion.
2. EIN Gastlauf fuer alle: `timeout -k 30 1800 python3 -I tools/userspace/fnvergleich.py snip PROG DIR --noopt` -> `DIR/*.s` = c1-Ausgabe (1-3 min,
   unabhaengig von der Zahl der Dateien).
3. Am Host fuer alle: `mutos8000/userspace/c2/work/host/c2 DIR/x.s DIR/x.o.s` (oder `c2_c2xNAME -x<Buchstaben des Programms>` fuer Module, die mit c2x
   gebaut werden; Buchstaben: `pipeline.xcc_einstellung`/`xcc_je_modul`), dann `c2fnvgl.py DIR/x.o.s FUNC [--adr HEX --prog PROG --grenze HEX] --show`.
4. Die c1-Ausgabe lesen: sie zeigt die Blockfolge, aus der c2 arbeitet; oft entscheidet ein `return`/`goto` vor einer Marke, welchen Block
   `codemove()` verschiebt.
5. Gefundene Form in die Quelle, Gesamtbau, `vergleich PROG --ist neu_x`, dann `fnvergleich.py relist` + `fdiff PROG` (Befehle je Adresse --
   `sizes` sieht gleich lange Abweichungen nicht).

**c2x-Regel entwickeln** (wenn keine Quellform hilft)
1. Gruppe/Variante/Buchstabe wie bisher (`c2gegen.py`: `VARIANTEN`, `GRUPPENBUCHSTABEN`, `PROGRAMM_VARIANTE`; Code unter `#ifdef C2X_...`,
   eigenes Modul `c2x_NAME/c2N.c` wegen der Symboltabelle von `as` im Gast; Funktionsnamen auf 8 Zeichen eindeutig, Funktionen kurz wegen `jr`-Spannen).
   Neues Modul in `ZUSATZ` von `hostc2.py` eintragen.
2. Am Host entwickeln: `hostc2.py bauen --variante NAME`, Regel auf die `.s0` der betroffenen Module, `c2fnvgl.py` auf die Zielfunktionen;
   alle anderen Funktionen der Module muessen unveraendert bleiben.
3. Gegenprobe am Host: `vergleich --variante NAME --gegen plain` (ohne Buchstaben 71/71) und mit `--flags=-x<neu>` (was aendert sich ausserhalb?).
4. Erst dann im Gast: `c2gegen.py var NAME`, `pipeline.py bau c2 --c2emu --libc alt --quelle ...` (6 min), Programmbau mit `--xcc`, `vergleich`.
5. Tests: `tokcheck`, `tests/test_hostc2.py`, `tests/test_c2x_varianten.py`, `tests/test_userspace_pipeline.py`.

**Pflege**
* Nach Aenderungen an `c20.c`/`c21.c`/`c2.h` oder einem Variantenmodul: `vergleich` (Standard) und `vergleich --variante ... --gegen plain`
  muessen wie oben bleiben; `tests/test_hostc2.py` prueft das an einer Stichprobe und am ganzen Korpus.
* Neue Gastmessungen (`c2gegen.py lauf ...`) in den Korpus: `hostc2.py korpus --sichern`, Zahlen im Test (`71`, `69`) anpassen.

## Die ganze Kette auf dem Host

`tools/userspace/hostcc.py` fuehrt `cpp`, `c0`, `c1`, `c2`, `as`, `ld` ueber `z8krun` auf dem Host aus (Gleitkomma-Befehle nicht unterstuetzt);
`tools/plus/c1vergleich.py` vergleicht zwei `c1` ueber alle plus-C-Quellen.

## Grenzen
* Nur c2.  c0/c1 laufen weiter im Gast; die c1-Ausgabe fuer neue Quellformen braucht einen Gastlauf (`snip --noopt`).
* Abhaengigkeit von Haldenresten (F6) und unbekannte 16/32-bit-Effekte: siehe die zwei bekannten Paare.  Ein Host-Ergebnis, das an einem
  `djnz` oder an einem `-%2(rN)`-Operanden haengt, im Gast bestaetigen.
* `c2fnvgl.py` normalisiert Sprungziele und `cret` weg: ob ein Sprung auf einen gemeinsamen `jp cret`-Block oder direkt nach `cret` geht, sieht
  nur `fdiff`/der Bytevergleich (W7w: `iniput`, `opclass`).
