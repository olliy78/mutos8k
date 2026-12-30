# Speichermangel: Bestand der Heap-Aufrufe (Plan 53 B2a)

Stand 2026-12-15.  Schritt 1 (Bestand, nur Host) und Schritt 2 (`libc` `sbrk`).  Die Aufrufliste ist *gemessen* (Skript), die Spalten "geprueft" und
"Folge" sind *Urteil aus dem Quelltext* (gelesen, nicht im Gast ausgeloest), soweit nicht anders vermerkt; Folgen mit "*Annahme*" sind nicht gemessen.

## 1. Verfahren

Aufrufstellen von `malloc`, `calloc`, `realloc`, `sbrk`, `brk` in `userspace/` (Programme, Werkzeugkette `cc cpp c0 c1 c2 as ld`, `libc`, `userspace/ergaenzung/`):

    python3 -I tools/plus/speichermangel.py            # Programm, Datei:Zeile, Funktion, Quelltext (TAB-getrennt)
    python3 -I tools/plus/speichermangel.py --keys     # nur Datei:Zeile

Das Skript kennt nur Aufrufe `name(` (Kommentare, Deklarationen `char *malloc();` und Funktionsdefinitionen am Zeilenanfang sind keine Stellen) und
ueberspringt `work/`, `fertig/`, `test/` (Bauausgaben, Testeingaben), `kregress/` (Gasttests, absichtlich am Limit) und `libc_alt/` (Binaerglieder).
Gegenprobe mit Wortsuche (nur zur Kontrolle der Namen, nicht der Stellen):

    rg -nw "malloc|calloc|realloc|sbrk|brk" userspace -g '*.{c,y,s,h}' -g '!**/work/**' -g '!**/fertig/**' -g '!**/test/**' -g '!kregress'

(195 Wortfunde, davon die meisten Kommentare, Namen wie `execbrk`/`brk` als Variable in `cpp.c`, `end`/`alloc` in Kommentaren und Deklarationen).
Programme anderer Herkunft ohne Quelle auf der Platte (`nroff`, `mt`, ...) und die Binaerglieder der `libc` sind **nicht** erfasst.
Das Doc listet genau die Stellen, die das Skript findet (`tests/test_plus_speichermangel.py`); aendern sich Zeilennummern, wird der Test rot und die Tabelle ist nachzuziehen.

Beobachtungen vorab:
* **`as` und `ld` haben keine Aufrufstelle** (*gemessen*: das Skript findet keine; Grund vermutlich feste Tabellen, *Annahme*), ebenso `cpp`, `mkfs`, `convert`, `yacc`, `sed`, `grep`, `fgrep`, `egrep`, `tail`, `bc`.  Ihre Grenze liegt bei den festen Tabellen (compilerprofile.md, "Limit mit Beleg").
* Reihenfolge der Stellen unten: je Programm nach Dateiname und Zeile (so liefert sie das Skript).
* libc-intern: `fopen`/`fgetc`/`putc` benutzen `_filbuf`/`_flsbuf`, die `malloc(BUFSIZ)` aufrufen (Rueckfall auf ungepuffert); `calloc` und `realloc` setzen auf `malloc` auf; `malloc` ruft `sbrk`.  `popen`, `getpw*`, `ctime`, `getenv`, `qsort` benutzen keine Halde.  `sh` hat eine eigene Verwaltung (`blok.c` `alloc`, `stak.c`) auf `setbrk` -> `sbrk`.

## 2. Tabelle der Aufrufstellen

Spalte "geprueft": ja / nein / teilweise.  "(sbrk(0))" ist die Abfrage des aktuellen Breaks (kein Anfordern).

| Programm | Datei:Zeile | Aufruf | geprueft | Folge bei 0 / -1 |
|---|---|---|---|---|
| adb | `mutos-plus/userspace/adb/pcs.c:64` | `sbrk` | ja | Meldung `error(SZBKPT)` (adb-Fehlerpfad), adb laeuft weiter |
| adb | `mutos-plus/userspace/adb/setup.c:92` | `sbrk` | ja | Meldung `BADNAM`, Symboltabelle leer |
| adb | `mutos-plus/userspace/adb/setup.c:95` | `sbrk` | ja (Schritt 3) | Rueckfall-`sbrk` nach Fehlschlag: bei -1 `symvec` = 0, kein Symbolvektor (`findsym` kennt 0); vorher `symptr` = -1 und Schreiben ueber -1 (im Test ohne sichtbare Folge, Abschnitt 6) |
| c0 | `mutos8000/userspace/c0/c00.c:89` | `sbrk` | nein (sbrk(0)) | Abfrage des Breaks, kann nicht fehlschlagen |
| c0 | `mutos8000/userspace/c0/c01.c:479` | `sbrk` | ja | `error("Out of space")`, `exit(1)` |
| c1 | `mutos-plus/userspace/c1/c10.c:80` | `sbrk` | nein (sbrk(0)) | Abfrage des Breaks, kann nicht fehlschlagen |
| c1 | `mutos-plus/userspace/c1/c12.c:973` | `sbrk` | ja | `error("Out of space-- c1")`, `exit(1)` |
| c2 | `mutos-plus/userspace/c2/c20.c:713` | `sbrk` | nein | `sbrk(2)` am Anfang, Ergebnis ungeprueft; Fehlschlag nur bei vollem Speicher vor main (praktisch ausgeschlossen) |
| c2 | `mutos-plus/userspace/c2/c21.c:790` | `sbrk` | ja | `C Optimizer: out of space` auf stderr, `exit(1)` (bekannt: Halde 61K bei as_code, compilerprofile.md) |
| c2 | `mutos-plus/userspace/c2/c21.c:792` | `sbrk` | ja | alter Text derselben Stelle (nur mit `-DC2_UNFIXED_F9` und in c2x) |
| cc | `mutos-plus/userspace/cc/cc.c:428` | `malloc` | ja | `error("no space for file names")`, `dexit()` |
| dcheck | `mutos8000/userspace/dcheck/dcheck.c:91` | `malloc` | ja | `Not enough core`, `exit(04)` |
| dd | `mutos-plus/userspace/dd/dd.c:265` | `sbrk` | ja (spaeter) | Pruefung nach Zeile 270 auf -1: Meldung `not enough memory`, **`exit(1)`** (Schritt 3; V7: `exit(0)`) |
| dd | `mutos-plus/userspace/dd/dd.c:269` | `sbrk` | ja (spaeter) | wie Zeile 265; bei `-1` fuer `ibuf` wird `obuf = sbrk(obs)` noch gerufen |
| dd | `mutos-plus/userspace/dd/dd.c:270` | `sbrk` | nein | `sbrk(64)` "for good measure", Ergebnis ungeprueft; folgenlos |
| ed | `mutos-plus/userspace/ed/ed.c:145` | `malloc` | ja (Schritt 3) | Anfangspuffer `zero`: bei NULL `?MEM?` und `exit(1)` (noch kein Text im Puffer, nichts geht verloren); vorher `dol = zero` auf Adresse 0 |
| ed | `mutos-plus/userspace/ed/ed.c:754` | `realloc` | ja | `error("MEM?")`, alter Zeiger `ozero` bleibt (nach `free`, V7-Verfahren), Befehl abgelehnt, Puffer behalten |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.c:409` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.dir.c:47` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.dir.c:123` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.dir.c:240` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.exp.c:508` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.func.c:383` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.func.c:418` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.h:408` | `malloc` | ja | Makro `xalloc` selbst, bei Fehlschlag `nomem()` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.lex.c:666` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.lex.c:1210` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.lex.c:1218` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.lex.c:1342` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.lex.c:1344` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.misc.c:164` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.misc.c:196` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.misc.c:337` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.mutos.c:68` | `malloc` | ja | `opendir()` schliesst die Datei und gibt NULL; die Aufrufer pruefen |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.parse.c:230` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.parse.c:237` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.parse.c:280` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.parse.c:320` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.parse.c:360` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.parse.c:402` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.parse.c:503` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.parse.c:504` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/csh | `mutos-plus/userspace/em1024/csh/sh.proc.c:458` | `calloc` | ja | A: eigene `calloc` in `sh.misc.c` ueber `xalloc`, bei Fehlschlag `nomem()` mit `Out of memory` |
| em1024/ex | `mutos-plus/userspace/em1024/ex/ex.c:247` | `sbrk` | nein | `sbrk(0)`, fragt nur den Break ab |
| em1024/ex | `mutos-plus/userspace/em1024/ex/ex_subr.c:402` | `sbrk` | ja | `morelines()` gibt -1; alle Rufer pruefen es (`ex_cmdsub.c`, `save()`, seit Plan 68 M5 auch `vmacchng()`): `Out of memory`, Puffer bleibt |
| em1024/hack | `mutos-plus/userspace/em1024/hack/alloc.c:30` | `malloc` | ja | `panic("Cannot get %d bytes")` (Plan 68 M5) |
| em1024/hack | `mutos-plus/userspace/em1024/hack/alloc.c:42` | `realloc` | ja | `panic("Cannot reallocate %d bytes")` (Plan 68 M5) |
| erg/col | `mutos-plus/userspace/ergaenzung/col/col.c:215` | `malloc` | ja | `col: no storage`, `exit(2)` |
| erg/cron | `mutos-plus/userspace/ergaenzung/cron/cron.c:147` | `realloc` | nein | V7-Text: NULL wird als Puffer fuer die crontab benutzt (Schreiben ueber Adresse 0); erst bei erschoepftem Datenraum |
| erg/cron | `mutos-plus/userspace/ergaenzung/cron/cron.c:149` | `malloc` | nein | wie oben |
| erg/cron | `mutos-plus/userspace/ergaenzung/cron/cron.c:159` | `realloc` | nein | wie oben, beim Vergroessern der Liste |
| erg/ptx | `mutos-plus/userspace/ergaenzung/ptx/ptx.c:34` | `calloc` | nein (Deklaration) | kein Aufruf |
| erg/ptx | `mutos-plus/userspace/ergaenzung/ptx/ptx.c:193` | `calloc` | ja | `diag("Out of memory space")` |
| erg/quiz | `mutos-plus/userspace/ergaenzung/quiz/quiz.c:294` | `malloc` | nein | V7-Text: NULL wird als Zeilenpuffer benutzt; 10 kleine Stuecke beim Start |
| erg/awk | `mutos-plus/userspace/ergaenzung/awk/b.c:275` | `malloc` | ja | `overflo()` |
| erg/awk | `mutos-plus/userspace/ergaenzung/awk/b.c:473` | `malloc` | ja | `overflo()` |
| erg/awk | `mutos-plus/userspace/ergaenzung/awk/freeze.c:28` | `brk` | nein | nur beim Laden eines eingefrorenen Programms; das folgende `read` scheitert dann |
| erg/awk | `mutos-plus/userspace/ergaenzung/awk/freeze.c:5` | `sbrk` | nein (`sbrk(0)`) | fragt nur den Break ab |
| erg/awk | `mutos-plus/userspace/ergaenzung/awk/parse.c:7` | `malloc` | ja | `error(FATAL)` |
| erg/awk | `mutos-plus/userspace/ergaenzung/awk/run.c:323` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/awk | `mutos-plus/userspace/ergaenzung/awk/run.c:533` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/awk | `mutos-plus/userspace/ergaenzung/awk/tran.c:222` | `malloc` | ja | `error(FATAL)` |
| erg/awk | `mutos-plus/userspace/ergaenzung/awk/tran.c:239` | `malloc` | nein (Testausgabe) | nur mit `#define malloc`, wird nicht uebersetzt |
| erg/awk | `mutos-plus/userspace/ergaenzung/awk/tran.c:44` | `malloc` | ja | `error(FATAL)` |
| erg/awk | `mutos-plus/userspace/ergaenzung/awk/tran.c:87` | `malloc` | ja | `error(FATAL)` |
| erg/beautify | `mutos-plus/userspace/ergaenzung/beautify/beauty.c:123` | `malloc` | ja | `error()` |
| erg/beautify | `mutos-plus/userspace/ergaenzung/beautify/beauty.y:304` | `malloc` | ja | `error()` |
| erg/beautify | `mutos-plus/userspace/ergaenzung/beautify/lextab.c:181` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/beautify | `mutos-plus/userspace/ergaenzung/beautify/lextab.c:296` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/beautify | `mutos-plus/userspace/ergaenzung/beautify/lextab.c:59` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/beautify | `mutos-plus/userspace/ergaenzung/beautify/tree.c:12` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/beautify | `mutos-plus/userspace/ergaenzung/beautify/tree.c:16` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/beautify | `mutos-plus/userspace/ergaenzung/beautify/tree.c:75` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/beautify | `mutos-plus/userspace/ergaenzung/beautify/tree.c:89` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/beautify | `mutos-plus/userspace/ergaenzung/beautify/tree.c:95` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/neqn | `mutos-plus/userspace/ergaenzung/neqn/lex.c:192` | `malloc` | ja | `error(FATAL)` |
| erg/neqn | `mutos-plus/userspace/ergaenzung/neqn/lookup.c:199` | `malloc` | ja | `error(FATAL)` |
| erg/ratfor | `mutos-plus/userspace/ergaenzung/ratfor/r1.c:184` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/ratfor | `mutos-plus/userspace/ergaenzung/ratfor/r1.c:237` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/ratfor | `mutos-plus/userspace/ergaenzung/ratfor/rlook.c:46` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/ratfor | `mutos-plus/userspace/ergaenzung/ratfor/rlook.c:64` | `malloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/spell | `mutos-plus/userspace/ergaenzung/spell/spell.h:52` | `calloc` | ja | gibt 0 zurueck |
| erg/structure | `mutos-plus/userspace/ergaenzung/structure/0.alloc.c:17` | `malloc` | ja | Meldung `alloc out of space` |
| erg/structure | `mutos-plus/userspace/ergaenzung/structure/0.alloc.c:93` | `malloc` | ja | `error()` |
| erg/structure | `mutos-plus/userspace/ergaenzung/structure/0.parts.c:107` | `realloc` | nein | V7-Text: danach `free(graph)` des alten Zeigers, obwohl `realloc` ihn schon freigibt |
| erg/tbl | `mutos-plus/userspace/ergaenzung/tbl/tb.c:46` | `calloc` | ja | `error("no space for characters")` |
| erg/tbl | `mutos-plus/userspace/ergaenzung/tbl/tb.c:63` | `calloc` | nein | V7-Text: NULL wird benutzt; erst bei erschoepftem Datenraum |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc2.c:319` | `malloc` | nein | `dummy = malloc(1)`: Reserve, die vor Fehlerbehandlung freigegeben wird; NULL harmlos |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:439` | `malloc` | ja | `garbage()` und zweiter Versuch |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:442` | `malloc` | ja | `ospace("salloc")`: `out of space`, Zaehler, `abort()` (Kernabbild, Exit != 0) |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:456` | `malloc` | ja | `garbage()`, zweiter Versuch |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:459` | `malloc` | ja | `ospace("headers")`, `abort()` |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:524` | `realloc` | ja | `garbage`, zweiter Versuch |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:526` | `realloc` | nein | Ersatz-`realloc` im Fehlerpfad (stellt den Block wieder her), Ergebnis ungeprueft; NULL ginge in `hptr->beg` |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:528` | `realloc` | ja | `ospace("seekc")`, `abort()` |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:557` | `realloc` | ja | `garbage`, zweiter Versuch |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:559` | `realloc` | nein | wie 526 (`more`) |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:561` | `realloc` | ja | `ospace("more")`, `abort()` |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:637` | `malloc` | ja | `ospace("dummy")` |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:639` | `realloc` | ja | `ospace("redef")` |
| erg/dc | `mutos-plus/userspace/ergaenzung/dc/dc3.c:699` | `malloc` | ja | gibt 0 zurueck, Aufrufer `copy` ruft `garbage`/`ospace` |
| erg/deroff | `mutos-plus/userspace/ergaenzung/deroff/deroff.c:183` | `calloc` | ja (Schritt 3) | `fatal("Cannot allocate memory")` wie Zeile 490; vorher `q->nextp` auf NULL |
| erg/deroff | `mutos-plus/userspace/ergaenzung/deroff/deroff.c:490` | `calloc` | ja | `fatal("Cannot allocate memory")` |
| erg/diff | `mutos-plus/userspace/ergaenzung/diff/diff.c:119` | `malloc` | ja | `noroom()`: `files too big, try -h`, `done()` |
| erg/diff | `mutos-plus/userspace/ergaenzung/diff/diff.c:132` | `malloc` | nein | `dummy`-Reserve, NULL harmlos |
| erg/diff | `mutos-plus/userspace/ergaenzung/diff/diff.c:133` | `realloc` | ja | `noroom()` |
| erg/diff | `mutos-plus/userspace/ergaenzung/diff/diff.c:201` | `malloc` | ja (Schritt 3) | `noroom()` (`files too big, try -h`, Status 2); vorher Schreiben ueber Nullzeiger |
| erg/diff | `mutos-plus/userspace/ergaenzung/diff/diff.c:324` | `malloc` | nein | `dummy`-Reserve, NULL harmlos |
| erg/diffh | `mutos-plus/userspace/ergaenzung/diffh/diffh.c:41` | `malloc` | ja | `hardsynch()` oder `progerr("5")` |
| erg/expr | `mutos-plus/userspace/ergaenzung/expr/expr.c:106` | `malloc` | ja (Schritt 3) | `emalloc` (neu): `yyerror("no space")`, Status 2; alle fuenf Aufrufer (`arith`, `length`, `index`, `match` 2x) benutzen es; vorher `sprintf` auf NULL |
| erg/expr | `mutos-plus/userspace/ergaenzung/expr/expr.y:116` | `malloc` | ja (Schritt 3) | wie `expr.c` (`expr.y` ist die Quelle, `expr.c` neu mit dem Gast-yacc erzeugt) |
| erg/find | `mutos-plus/userspace/ergaenzung/find/find.c:230` | `sbrk` | ja (Schritt 3) | `-cpio`: bei -1 `find: out of memory`, `exit(1)`; vorher `Buf` = -1 |
| erg/find | `mutos-plus/userspace/ergaenzung/find/find.c:231` | `sbrk` | ja (Schritt 3) | wie 230 (eine Pruefung fuer beide) |
| erg/fsck | `mutos-plus/userspace/ergaenzung/fsck/fsck1.c:54` | `sbrk` | nein (sbrk(0)) | Abfrage des Breaks |
| erg/fsck | `mutos-plus/userspace/ergaenzung/fsck/fsck1.c:57` | `sbrk` | ja | Schleife verkleinert `memsize` um 1 KB bis es klappt; darunter `Can't get memory`, Abbruch |
| erg/gkermit | `mutos-plus/userspace/ergaenzung/gkermit/gwart.c:268` | `malloc` | nein | `gwart.c` ist nur die Quelle des Generators von `gproto.c` und wird nicht gebaut (GPL, unveraendert) |
| erg/gkermit | `mutos-plus/userspace/ergaenzung/gkermit/gwart.c:604` | `malloc` | nein | wie Zeile 268: nicht gebaut |
| erg/gkermit | `mutos-plus/userspace/ergaenzung/gkermit/gwart.c:622` | `malloc` | nein | wie Zeile 268: nicht gebaut |
| erg/lex | `mutos-plus/userspace/ergaenzung/lex/lmain.c:193` | `calloc` | ja (Schritt 3) | `myalloc` gibt 0 zurueck (Warnung `OOPS`); alle Aufrufer in `get1core`..`get3core`, `parser.y` (`%t`-Baum) und `sub2.c` pruefen mit `error("Too little core ...")`; einzige Luecke war `%k` (`parser.y:298`, jetzt `Too little core for size classes`) |
| erg/m4 | `mutos-plus/userspace/ergaenzung/m4/m4.c:498` | `malloc` | ja | `m4: no space for alloc`, `exit(1)` |
| erg/m4 | `mutos-plus/userspace/ergaenzung/m4/m4.c:539` | `malloc` | ja | wie 498 |
| erg/quot | `mutos-plus/userspace/ergaenzung/quot/quot.c:243` | `malloc` | ja (Schritt 3) | `quot: out of memory`, `exit(1)`; vorher `p[n] = s[n]` auf NULL |
| erg/sort | `mutos-plus/userspace/ergaenzung/sort/sort.c:239` | `sbrk` | nein (sbrk(0)) | Abfrage des Breaks |
| erg/sort | `mutos-plus/userspace/ergaenzung/sort/sort.c:240` | `brk` | ja, aber | `while(brk(ep)==-1) ep -= 512`: verkleinert die Anforderung; da `brk` unter den Break immer gelingt, kann `ep` unter `lspace` fallen (`nlines` negativ, *Annahme*, nicht gemessen); nach F5 liefert `brk` ueber SP-512 ENOMEM, so dass die Schleife jetzt greift |
| erg/sort | `mutos-plus/userspace/ergaenzung/sort/sort.c:242` | `brk` | nein | Reserve fuer Rekursion, Ergebnis ungeprueft |
| erg/tsort | `mutos-plus/userspace/ergaenzung/tsort/tsort.c:122` | `malloc` | ja | `error("too many items")` (Zeile 124 prueft `t==NULL`) |
| erg/tsort | `mutos-plus/userspace/ergaenzung/tsort/tsort.c:123` | `malloc` | ja | wie 122 (Pruefung `i->nextnode==NULL`) |
| erg/tsort | `mutos-plus/userspace/ergaenzung/tsort/tsort.c:61` | `malloc` | ja (Schritt 3) | `error("too many items")`; vorher `t->nextpred` auf NULL |
| erg/uucico | `mutos-plus/userspace/ergaenzung/uucico/anlwrk.c:145` | `calloc` | ja | `return(FAIL)` |
| erg/uucico | `mutos-plus/userspace/ergaenzung/uucico/gnsys.c:104` | `calloc` | ja | `return(n)`: das System fehlt in der Liste |
| erg/uucico | `mutos-plus/userspace/ergaenzung/uucico/pk1.c:37` | `malloc` | ja | `pkopen` gibt NULL, `turnon` meldet Fehlschlag |
| erg/uucico | `mutos-plus/userspace/ergaenzung/uucico/pkp.h:13` | `malloc` | teilweise | Makro `GETEPACK`: `pk1.c` bricht bei NULL ab, `pk0.c:342` (`pkwrite`) prueft nicht (V7, unveraendert) |
| erg/uucp | `mutos-plus/userspace/ergaenzung/uucp/chkpth.c:100` | `calloc` | (Deklaration) | `extern char *calloc()`, kein Aufruf |
| erg/uucp | `mutos-plus/userspace/ergaenzung/uucp/chkpth.c:114` | `calloc` | ja | `return(FAIL)` |
| erg/uucp | `mutos-plus/userspace/ergaenzung/uucp/chkpth.c:143` | `calloc` | ja | `return(FAIL)` |
| erg/uucp | `mutos-plus/userspace/ergaenzung/uucp/ulockf.c:82` | `calloc` | ja | `ASSERT`: Meldung im LOGFILE, Abbruch |
| erg/vmake | `mutos-plus/userspace/ergaenzung/vmake/misc.c:142` | `calloc` | ja | `fatal("out of memory")` |
| erg/vmake | `mutos-plus/userspace/ergaenzung/vmake/misc.c:88` | `calloc` | ja | `fatal("out of memory")` |
| icheck | `mutos8000/userspace/icheck/icheck.c:145` | `malloc` | ja | `Not enough core; duplicates unchecked`: arbeitet ohne Doppelpruefung weiter (Rueckfall) |
| libc | `mutos-plus/userspace/libc/calloc.c:16` | `malloc` | ja | gibt NULL weiter |
| libc | `mutos-plus/userspace/libc/filbuf.c:43` | `malloc` | ja | Puffer faellt auf ungepuffert (`_IONBF`) zurueck: weiter lesen, 1 Byte je `read` |
| libc | `mutos-plus/userspace/libc/flsbuf.c:53` | `malloc` | ja | wie `filbuf`, ungepuffertes Schreiben |
| libc | `mutos-plus/userspace/libc/malloc.c:154` | `malloc` | ja | `realloc` gibt NULL weiter (`free` vorher, V7-Verfahren: Altblock bleibt lesbar bis zum naechsten Aufruf) |
| libc | `mutos-plus/userspace/libc/malloc.c:94` | `sbrk` | nein (sbrk(0)) | Abfrage; danach Pruefung `q+temp+GRANULE < q` gegen Ueberlauf (in Worten, Zeigerarithmetik) |
| libc | `mutos-plus/userspace/libc/malloc.c:98` | `sbrk` | ja | `-1` -> NULL; zuvor Ueberlaufpruefung in malloc, jetzt zusaetzlich in `sbrk` (B2a) |
| ls | `mutos8000/userspace/ls/ls.c:338` | `malloc` | ja | `ls: out of memory`, `nomocore`: macht mit schon gelesenen Eintraegen weiter |
| make | `mutos8000/userspace/make/make.c:107` | `malloc` | ja | `fatal("kein Speicher")` (deutsche Meldung, nach Sprachregel zu migrieren) |
| nm | `mutos-plus/userspace/nm/nm.c:172` | `malloc` | ja | `nm: out of memory on FILE`, `exit(2)` |
| nm | `mutos-plus/userspace/nm/nm.c:174` | `realloc` | ja | wie 172 |
| ps | `mutos-plus/userspace/ps/ps.c:97` | `malloc` | ja | `ps: no memory`, `exit(1)` (Plan 61 T6) |
| pstat | `mutos-plus/userspace/pstat/pstat.c:169` | `malloc` | ja | `pstat: no memory`, `exit(1)` (Plan 61 T6) |
| sh | `mutos-plus/userspace/sh/setbrk.c:54` | `sbrk` | ja (Schritt 3) | `setbrk` gibt bei -1 ohne `brkend` zu aendern -1 zurueck; `stak.c` `locstak` ruft dann `error(nospace)` (Prompt bzw. Abbruch mit `no space`), `main.c` meldet `sh: no space`, `exit(1)` wenn schon der Anfang fehlt; `fault.c` (`MEMF`) prueft wie bisher |
| tar | `mutos8000/userspace/tar/tar.c:414` | `malloc` | ja | `Out of memory. Link information lost`, macht weiter |

## 3. Zusammenfassung je Programm

Zahlen (aus der Tabelle): **88 Aufrufstellen**; **50 geprueft**, 2 "spaeter geprueft" (`dd`), 2 teilweise (`lex`, `uucico`), 1 Deklaration (`uucp`), 1 "ja, aber" (`sort`), **27 nicht geprueft**, 5 reine `sbrk(0)`-Abfragen.
Von den 27 ungeprueften sind 6 folgenlos (Reserveblock `dummy`: `dc2.c:319`, `diff.c:132`, `diff.c:322`; `dd.c:270`; `c2` `c20.c:691`; `sort.c:242`), bleiben **21 mit Folge**.

* **Werkzeugkette:** `c0` (`c01.c:479`), `c1` (`c12.c:973`), `c2` (`c21.c:790`) und `cc` pruefen jeden Zuwachs und melden `Out of space` mit Status 1; `c2` `sbrk(2)` am Anfang ungeprueft (folgenlos).  Offene Luecke: der 16-Bit-Ueberlauf in `sbrk` (jetzt behoben, Abschnitt 5) -- `c0`/`c1` fordern in 1-KB-Schritten ohne Obergrenze an, `c2` in 2000-Byte-Schritten, so dass sie bei Annaeherung an 0xFFFF den Ueberlauf *tatsaechlich erreichen* koennen (`c2`: "Halde 61K bei as_code", compilerprofile.md).
* **`ed`:** Anfangspuffer ungeprueft (`ed.c:145`), Wachstum geprueft (`MEM?`, Puffer bleibt).  Mindestforderung nach Plan erfuellt bis auf den Anfang.
* **`dd`:** Meldung `not enough memory`, aber **Exitstatus 0** (V7-Verhalten); nach Plan zu aendern.
* **`adb`:** zwei Stellen geprueft, der Rueckfall `setup.c:95` nicht.
* **`sh`:** `setbrk` prueft nicht; nur der Signalpfad `MEMF` (`fault.c`) reagiert auf -1.  Die Shell ist ueberall; Folge eines Fehlschlags *Annahme*: Halde lauft in den Stapel.
* **Ergaenzungen:** ungeprueft `quot`, `expr` (9 Stellen, `expr.c` und `expr.y` gleichzeitig), `deroff:183`, `diff:201`, `tsort:61`, `find -cpio`, `lex` (alle Tabellen ueber `myalloc`); geprueft `col`, `dc`, `diffh`, `fsck`, `m4`, `vmake`, `tsort` (Teil), `diff` (Teil), `sort` (Schleife).
* **Programme:** `cc`, `dcheck`, `icheck` (arbeitet weiter ohne Doppelpruefung), `ls` (arbeitet mit den gelesenen Eintraegen weiter), `make`, `nm`, `tar` pruefen und melden.
* **libc:** `malloc` gibt NULL; `calloc`/`realloc`/Stdio-Puffer reichen NULL weiter bzw. fallen auf ungepuffert zurueck.  `sbrk` selbst: siehe Abschnitt 5.

## 4. Rangfolge fuer Schritt 3 (je Programm ein Schritt)

Reihenfolge nach Plan: Werkzeugkette und kleinster Abstand zur 64-KB-Grenze (`compilerprofile.md`, Abstand statisch, ohne Halde), dann innerhalb ungeprueft zuerst.

| Rang | Programm | Abstand (B) | Grund |
|---|---|---|---|
| 1 | `c0`, `c1`, `c2` | 25088 / 26624 / 41728 | Werkzeugkette; Stellen geprueft, **Luecke nur im libc-`sbrk`** (jetzt behoben); danach pruefen, ob `Out of space` als Status ankommt (Test mit Testbau mit begrenzter Halde) |
| 2 | `lex` | 22784 | kleinster Abstand unter den ungeprueften; alle Tabellen ueber `myalloc`, 0 wird zurueckgegeben, nicht geprueft |
| 3 | `adb` | 33280 | Rueckfall `setup.c:95` ungeprueft; `adb` fordert die Symboltabelle nach Dateigroesse an |
| 4 | `quot` | 41984 | ungeprueft, Zeichenkettenkopie auf NULL |
| 5 | `ed` | 47616 | Anfang ungeprueft; die Anwenderdaten stehen im Puffer (Datenverlust-Klasse), Wachstumspfad ist vorbildlich |
| 6 | `dd` | 55552 | Meldung vorhanden, Exitstatus 0 (laut Plan: Status != 0) |
| 7 | `sh` | 45312 | `setbrk` ungeprueft; Aenderung an der Shell nur mit grosser Testabdeckung (`v7fix`-Quelle, kleines Eingriffsfenster) |
| 8 | `find` (-cpio), `deroff`, `diff`, `expr`, `tsort` | 50176 / 50432 / 51456 / 51456 / 54016 | ungeprueft, jeweils 1-9 Stellen; `expr` zuerst wegen der Anzahl (aber Abstand gross, Speicherbedarf winzig) |

Abstand und Halde sind nicht dasselbe: `tar`/`ps`/`c2` brauchen zur Laufzeit viel Halde, `quot`/`expr` fast keine; ein Fehlschlag tritt bei diesen nur im Zustand fast vollen Speichers ein (z. B. durch ein Elternprogramm mit grossem Umgebungsblock).  Ein *Testbau mit begrenzter Halde* (Plan 53 B2a Schritt 4) ist fuer die Programme ohne Speicherhunger der einzige Weg, die Stelle auszuloesen.

## 5. Schritt 2: `libc` `sbrk`

**Befund (gemessen aus den Quellen):** `sbrk` ist Assembler, `mutos-plus/userspace/libc/sbrk.s` (W8-Rekonstruktion des ausgelieferten Glieds).  Alter Code:
`ld r0,incr; ld r1,nd; or r0,r0; jp eq,$1; add r0,r1; sc #%11; jp ult,cerror; ld nd,r0; ld r2,r1` -- `nd` ist der gemerkte Break, `add` rechnet in 16 Bit,
der Uebertrag wird nicht angesehen; der Kernel bekommt die abgeschnittene Adresse.  `malloc` rechnet vor seinem `sbrk` selbst gegen den Ueberlauf (`q+temp+GRANULE < q`), alle anderen Aufrufer (`sh` `setbrk`, `dd`, `c0`/`c1`/`c2`, `adb`, `find`, `fsck`) nicht.

**Aenderung:** vor dem Systemaufruf: Zuwachs >= 0 und Uebertrag nach `add` -> Fehler; Zuwachs < 0 und **kein** Uebertrag (Unterlauf unter 0) -> Fehler; Fehler = `ld r4,#12; jp cerror` (setzt `errno`, liefert -1).
Zuwachs 0 (Abfrage) und alle regulaeren Faelle laufen unveraendert.  `brk` ist unveraendert (die Adresse kommt vom Aufrufer, kein Rechnen).

**Test:** `tests/test_plus_sbrk.py` (Gast, Originalkernel, Werkzeugkette des Gastes, ~100 s; Schnelltest der Quelle mit).  `tests/data/speichermangel/ksbrk.c` laeuft je Fall in einem Kind.  Der Lauf ohne Behebung linkt die ausgelieferte libc, der mit Behebung `sbrk.s` vor `-lc`:

    ohne:  plain: ok / wrap_up: returned 36864, break now 2048 (was 36864) / wrap_down: returned 6262, break now 43126 (was 6262)
    mit:   plain: ok / wrap_up: -1 errno=12 break_unchanged / wrap_down: -1 errno=12 break_unchanged

(`wrap_up`: Break 9000H, `sbrk(7800H)`; ohne Behebung "gelingt" es und der Break steht bei 0800H, d. h. mitten im Programm; `wrap_down`: `sbrk(-7000H)` bei Break 1876H springt auf A876H.)  Der Test ist ohne die Behebung rot (Behauptung `wrap_up: -1 ...` fehlt).

**Auslieferung:** die Quelle ist geaendert, die Programme noch nicht: ausgelieferte `libc.a` und `libc_alt` enthalten das alte Glied.  Jede spaeter aus `mutos-plus/userspace/libc` gebaute `libc.a` aendert damit jedes gelinkte Programm (in `abweichungen.md` eingetragen).  **Neubau erledigt (2026-12-15):** `python3 -I tools/plus/basisbau.py libc` assembliert `sbrk.s` im Gast (`as -u`) und ersetzt nur das Glied `sbrk.o` der ausgelieferten `libc.a` (212 -> 300 B, 140 Glieder, alle anderen bytegleich); Test `tests/test_plus_basisbau_libc.py` (Gast: Programm ohne `sbrk.s` zeigt nur mit der neuen `libc.a` ENOMEM); Rundlauf aller 55 Programme und 43/43 Proben: `mutos-plus/doc/basisbau_o.md` Abschnitt 5.  Offen: Stufe 0 der Plan-60-Regression, `libc.a` auf den Disketten.  Abgrenzung: der Stapel, der in die Halde waechst, und `exec` mit data+bss ueber FF00H bleiben offen (`fehler.md`).


## 6. Schritt 3: die ungeprueften Stellen (Stand 2026-12-16)

Je Stelle eine kleine Behebung (Ergebnis pruefen, Meldung im Stil des Programms, Status != 0; `ed`, `adb`, `sh` kehren nach Moeglichkeit zum Prompt zurueck bzw. verlieren nichts); Quellstellen siehe Tabelle 2 (Spalte "geprueft" = "ja (Schritt 3)").
Behoben direkt im Quelltext (Regel von Plan 53 B1a: kein Schalter), kein Eintrag in `kregress`.

**Test** (`tools/plus/speichertest.py`, `tests/test_plus_speichertest.py`, Gast): jedes Programm wird **zweimal** gebaut (`cc -O -c`, ausgelieferte Werkzeugkette): aus dem Arbeitsbaum ("fix") und aus den Quellen des Commits 2968174 ("alt"), beide mit
einem Hilfsglied vor `-lc`, das Speichermangel erzeugt, und im Gast mit demselben Skript gefahren; fix muss bestehen, alt nicht (rot/gruen).
Hilfsglieder (`tests/data/speichermangel/`): `mfail.c` (ersetzt `malloc`/`free`/`realloc`, benutzt eine Kopie von `mutos-plus/userspace/libc/malloc.c`; Umgebungsvariable `MFAILAT=N` = ab dem N-ten Aufruf, `MFAILSZ=S` = jede Anforderung von genau S Bytes
scheitert, so trifft ein Binary mehrere Stellen), `sbfail.s` (ersetzt `_sbrk`/`_brk` durch die behobene Fassung, aber Wachsen scheitert nach den ersten K Anforderungen mit ENOMEM), `guard.c` (nur adb, siehe unten).

| Programm | Stelle | Behebung | Skript (Gast) | alt / fix | Mehr Text (B, gleiches Hilfsglied) |
|---|---|---|---|---|---|
| dd | `dd.c:270ff` | `exit(1)` statt `exit(0)` bei `not enough memory` | `dd bs=512 if=/dev/null of=/dev/null`, sbrk scheitert | alt `rc=0`, fix `rc=1` | 0 |
| quot | `quot.c:243` | NULL: `quot: out of memory`, `exit(1)` | `MFAILAT=2 quot /dev/rrk1` | alt Ausgabe der Tabelle `rc=0`, fix `quot: out of memory` `rc=1` | +44 |
| tsort | `tsort.c:61` | NULL: `error("too many items")` | `MFAILSZ=4`, Eingabe `a b` | alt `a b` `rc=0`, fix `tsort: too many items` `rc=1` | +32 |
| deroff | `deroff.c:183` | NULL: `fatal("Cannot allocate memory")` | `.so f`, `MFAILSZ=4` | alt `Cannot open file f` `rc=1` (lief mit NULL weiter), fix `Cannot allocate memory` `rc=1` | +42 |
| diff | `diff.c:201` | NULL: `noroom()` (`files too big, try -h`, Status 2) | `diff /tmp /tmp/f`, `MFAILSZ=100` | alt `rc=0`, fix Meldung `rc=2` | +8 |
| find | `find.c:230` | -1: `find: out of memory`, `exit(1)` | `find /tmp -cpio /tmp/c`, sbrk scheitert | alt keine Meldung, fix Meldung `rc=1` | +56 |
| ed | `ed.c:145` | NULL: `?MEM?`, `exit(1)` (noch kein Text) | `ed` mit `MFAILSZ=256` (128 Eintraege) | alt `?` `rc=0`, fix `?MEM?` `rc=1` | +40 |
| expr | `expr.y:116` (`emalloc`), 10 Stellen in `.y`/`.c` | `emalloc`: `yyerror("no space")`, Status 2; `expr.c` mit dem Gast-yacc neu erzeugt | 5 Faelle (`+`, `length`, `index`, `:` ohne/mit `\(`), je eine Anforderungsgroesse | alt 5x `null`/Ergebnis `rc=0`, fix 5x `no space` `rc=2` | +44 |
| lex | `parser.y:298` (`%k`) | NULL: `error("Too little core for size classes")`; **die uebrigen Stellen waren schon geprueft** (die Liste von Schritt 1 war hier zu pessimistisch) | `%k 50`, `MFAILSZ=50` | alt laeuft mit NULL weiter, fix Meldung `rc=1` | +52 |
| sh | `setbrk.c`, `stak.c` `locstak`, `main.c` | `setbrk` -1 ohne `brkend` zu aendern; `locstak`: `error(nospace)`; `main`: `sh: no space`, `exit(1)` | `sh -c ...`, sbrk scheitert sofort (K=0) bzw. nach der ersten Anforderung (K=1) | K=0: alt `: is not an identifier`, fix `sh: no space` `rc=1`; K=1: alt `: cannot execute`, fix `no space` `rc=1` | +78 |
| adb | `setup.c:95` | bei -1: `symvec` = 0 (kein Symbolvektor; `findsym` kennt das), kein Schreiben ueber -1 | `0?x` und `$q` bei scheiternder sbrk | **alt und fix gleich** (siehe unten) | +24 |

**adb:** der Fehlerfall ist im Gast nicht sichtbar: ohne Pruefung steht `symvec` = -1 und `symptr->typslave = ESYM` schreibt an Adresse -1+2 (16-Bit-Ueberlauf, Adresse 1); das Programm laeuft mit gleicher Ausgabe weiter, auch der Text (Adressen 0..15, `guard.c` vergleicht ihn beim Beenden mit der Datei) bleibt gleich.
Es gibt also keinen roten Test; die Behebung ist durch den gruenen Lauf (Meldung `not enough space for symbols`, `0?x` und `$q` laufen sauber, Status 0, kein verfaelschter Text) und die Quelle belegt, die Wirkung des alten Fehlers *nicht gemessen* (Annahme: Schreiben auf eine unbeobachtete Adresse).

**Nicht behoben (Grund):**
* `dc3.c:526` und `dc3.c:559` (`dc`, Ersatz-`realloc` im Fehlerpfad): der Block wurde unmittelbar davor mit `free` freigegeben und wird mit seiner alten Groesse wieder angefordert; der V7-Allokator liefert ihn dann immer (kein Wachsen noetig), NULL waere eine zerstoerte Halde.  Nicht erreichbar, kein Test.
* `dc2.c:319`, `diff.c:132/324`, `dd.c:270`, `c2` `c20.c:691`, `sort.c:242`: Reserve-/Folgenlosstellen (siehe Abschnitt 3).
* `sort.c:240` (Schleife `brk(ep)`), `fsck`, `malloc.c:94`: schon geprueft bzw. nur `sbrk(0)`.

Programm-Laufproben (`laufprobe.py pruefen`, gebaut mit unserem c2 und `libc.a` mit `sbrk`-Behebung): siehe `mutos-plus/doc/basisbau_o.md` Abschnitt 6.
`erg`-Programme: Test `erg.py alles NAME` (Gast) bleibt gleich dem Erwartungstext (deroff, diff, expr, find, lex, quot, tsort), die eingecheckten Staende `fertig/` sind neu abgelegt (`erg.py ablegen`).
