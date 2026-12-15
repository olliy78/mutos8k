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
Programme anderer Herkunft ohne Quelle auf der Platte (`nroff`, `ps`, `pstat`, `mt`, ...) und die Binaerglieder der `libc` sind **nicht** erfasst.
Das Doc listet genau die Stellen, die das Skript findet (`tests/test_plus_speichermangel.py`); aendern sich Zeilennummern, wird der Test rot und die Tabelle ist nachzuziehen.

Beobachtungen vorab:
* **`as` und `ld` haben keine Aufrufstelle** (*gemessen*: das Skript findet keine; Grund vermutlich feste Tabellen, *Annahme*), ebenso `cpp`, `mkfs`, `convert`, `yacc`, `sed`, `grep`, `fgrep`, `egrep`, `tail`, `bc`.  Ihre Grenze liegt bei den festen Tabellen (compilerprofile.md, "Limit mit Beleg").
* Reihenfolge der Stellen unten: je Programm nach Dateiname und Zeile (so liefert sie das Skript).
* libc-intern: `fopen`/`fgetc`/`putc` benutzen `_filbuf`/`_flsbuf`, die `malloc(BUFSIZ)` aufrufen (Rueckfall auf ungepuffert); `calloc` und `realloc` setzen auf `malloc` auf; `malloc` ruft `sbrk`.  `popen`, `getpw*`, `ctime`, `getenv`, `qsort` benutzen keine Halde.  `sh` hat eine eigene Verwaltung (`blok.c` `alloc`, `stak.c`) auf `setbrk` -> `sbrk`.

## 2. Tabelle der Aufrufstellen

Spalte "geprueft": ja / nein / teilweise.  "(sbrk(0))" ist die Abfrage des aktuellen Breaks (kein Anfordern).

| Programm | Datei:Zeile | Aufruf | geprueft | Folge bei 0 / -1 |
|---|---|---|---|---|
| adb | `userspace/adb/pcs.c:64` | `sbrk` | ja | Meldung `error(SZBKPT)` (adb-Fehlerpfad), adb laeuft weiter |
| adb | `userspace/adb/setup.c:78` | `sbrk` | ja | Meldung `BADNAM`, Symboltabelle leer |
| adb | `userspace/adb/setup.c:81` | `sbrk` | nein | Rueckfall-`sbrk` nach Fehlschlag, Ergebnis ungeprueft: `symptr` = -1, danach Schreiben ueber `symptr` (Absturz oder Fehlausgabe, *Annahme*) |
| c0 | `userspace/c0/c00.c:89` | `sbrk` | nein (sbrk(0)) | Abfrage des Breaks, kann nicht fehlschlagen |
| c0 | `userspace/c0/c01.c:479` | `sbrk` | ja | `error("Out of space")`, `exit(1)` |
| c1 | `userspace/c1/c10.c:80` | `sbrk` | nein (sbrk(0)) | Abfrage des Breaks, kann nicht fehlschlagen |
| c1 | `userspace/c1/c12.c:968` | `sbrk` | ja | `error("Out of space-- c1")`, `exit(1)` |
| c2 | `userspace/c2/c20.c:691` | `sbrk` | nein | `sbrk(2)` am Anfang, Ergebnis ungeprueft; Fehlschlag nur bei vollem Speicher vor main (praktisch ausgeschlossen) |
| c2 | `userspace/c2/c21.c:777` | `sbrk` | ja | `C Optimizer: out of space` auf stderr, `exit(1)` (bekannt: Halde 61K bei as_code, compilerprofile.md) |
| cc | `userspace/cc/cc.c:424` | `malloc` | ja | `error("no space for file names")`, `dexit()` |
| dcheck | `userspace/dcheck/dcheck.c:91` | `malloc` | ja | `Not enough core`, `exit(04)` |
| dd | `userspace/dd/dd.c:265` | `sbrk` | ja (spaeter) | Pruefung nach Zeile 270 auf -1: Meldung `not enough memory`, aber **`exit(0)`** (Erfolgsstatus bei Fehlschlag) |
| dd | `userspace/dd/dd.c:269` | `sbrk` | ja (spaeter) | wie Zeile 265; bei `-1` fuer `ibuf` wird `obuf = sbrk(obs)` noch gerufen |
| dd | `userspace/dd/dd.c:270` | `sbrk` | nein | `sbrk(64)` "for good measure", Ergebnis ungeprueft; folgenlos |
| ed | `userspace/ed/ed.c:145` | `malloc` | nein | Anfangspuffer `zero`, NULL ungeprueft: `dol = zero` auf Adresse 0, Schreiben/Lesen in der Textzeigertabelle bei Adresse 0 (stille Fehlausgabe/Absturz, *Annahme*); `nlall` 512 Eintraege = 1 KB, praktisch nur bei vorher fast vollem Speicher |
| ed | `userspace/ed/ed.c:750` | `realloc` | ja | `error("MEM?")`, alter Zeiger `ozero` bleibt (nach `free`, V7-Verfahren), Befehl abgelehnt, Puffer behalten |
| erg/col | `userspace/ergaenzung/col/col.c:215` | `malloc` | ja | `col: no storage`, `exit(2)` |
| erg/dc | `userspace/ergaenzung/dc/dc2.c:319` | `malloc` | nein | `dummy = malloc(1)`: Reserve, die vor Fehlerbehandlung freigegeben wird; NULL harmlos |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:439` | `malloc` | ja | `garbage()` und zweiter Versuch |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:442` | `malloc` | ja | `ospace("salloc")`: `out of space`, Zaehler, `abort()` (Kernabbild, Exit != 0) |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:456` | `malloc` | ja | `garbage()`, zweiter Versuch |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:459` | `malloc` | ja | `ospace("headers")`, `abort()` |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:524` | `realloc` | ja | `garbage`, zweiter Versuch |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:526` | `realloc` | nein | Ersatz-`realloc` im Fehlerpfad (stellt den Block wieder her), Ergebnis ungeprueft; NULL ginge in `hptr->beg` |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:528` | `realloc` | ja | `ospace("seekc")`, `abort()` |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:557` | `realloc` | ja | `garbage`, zweiter Versuch |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:559` | `realloc` | nein | wie 526 (`more`) |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:561` | `realloc` | ja | `ospace("more")`, `abort()` |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:637` | `malloc` | ja | `ospace("dummy")` |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:639` | `realloc` | ja | `ospace("redef")` |
| erg/dc | `userspace/ergaenzung/dc/dc3.c:699` | `malloc` | ja | gibt 0 zurueck, Aufrufer `copy` ruft `garbage`/`ospace` |
| erg/deroff | `userspace/ergaenzung/deroff/deroff.c:183` | `calloc` | nein | `q->nextp` auf NULL: Schreiben ueber Nullzeiger (Absturz oder stille Fehlausgabe, *Annahme*) |
| erg/deroff | `userspace/ergaenzung/deroff/deroff.c:488` | `calloc` | ja | `fatal("Cannot allocate memory")` |
| erg/diff | `userspace/ergaenzung/diff/diff.c:119` | `malloc` | ja | `noroom()`: `files too big, try -h`, `done()` |
| erg/diff | `userspace/ergaenzung/diff/diff.c:132` | `malloc` | nein | `dummy`-Reserve, NULL harmlos |
| erg/diff | `userspace/ergaenzung/diff/diff.c:133` | `realloc` | ja | `noroom()` |
| erg/diff | `userspace/ergaenzung/diff/diff.c:201` | `malloc` | nein | `malloc(100)` fuer Verzeichnisname, NULL ungeprueft: Schreiben ueber Nullzeiger (*Annahme*) |
| erg/diff | `userspace/ergaenzung/diff/diff.c:322` | `malloc` | nein | `dummy`-Reserve, NULL harmlos |
| erg/diffh | `userspace/ergaenzung/diffh/diffh.c:41` | `malloc` | ja | `hardsynch()` oder `progerr("5")` |
| erg/expr | `userspace/ergaenzung/expr/expr.c:118` | `malloc` | nein | `sprintf(rv, ...)` auf NULL (Schreiben ueber Nullzeiger, *Annahme*) |
| erg/expr | `userspace/ergaenzung/expr/expr.c:174` | `malloc` | nein | wie 118 |
| erg/expr | `userspace/ergaenzung/expr/expr.c:186` | `malloc` | nein | wie 118 |
| erg/expr | `userspace/ergaenzung/expr/expr.c:196` | `malloc` | nein | wie 118 |
| erg/expr | `userspace/ergaenzung/expr/expr.c:198` | `malloc` | nein | `strcpy(rv, ...)` auf NULL |
| erg/expr | `userspace/ergaenzung/expr/expr.y:128` | `malloc` | nein | wie `expr.c` (`expr.y` ist die Quelle, `expr.c` die erzeugte Fassung) |
| erg/expr | `userspace/ergaenzung/expr/expr.y:184` | `malloc` | nein | wie `expr.c` (`expr.y` ist die Quelle, `expr.c` die erzeugte Fassung) |
| erg/expr | `userspace/ergaenzung/expr/expr.y:196` | `malloc` | nein | wie `expr.c` (`expr.y` ist die Quelle, `expr.c` die erzeugte Fassung) |
| erg/expr | `userspace/ergaenzung/expr/expr.y:206` | `malloc` | nein | wie `expr.c` (`expr.y` ist die Quelle, `expr.c` die erzeugte Fassung) |
| erg/expr | `userspace/ergaenzung/expr/expr.y:208` | `malloc` | nein | wie `expr.c` (`expr.y` ist die Quelle, `expr.c` die erzeugte Fassung) |
| erg/find | `userspace/ergaenzung/find/find.c:230` | `sbrk` | nein | `-cpio`: `Buf` = -1, danach Schreiben ueber -1 (Absturz oder Fehlausgabe, *Annahme*) |
| erg/find | `userspace/ergaenzung/find/find.c:231` | `sbrk` | nein | wie 230 |
| erg/fsck | `userspace/ergaenzung/fsck/fsck1.c:54` | `sbrk` | nein (sbrk(0)) | Abfrage des Breaks |
| erg/fsck | `userspace/ergaenzung/fsck/fsck1.c:57` | `sbrk` | ja | Schleife verkleinert `memsize` um 1 KB bis es klappt; darunter `Can't get memory`, Abbruch |
| erg/lex | `userspace/ergaenzung/lex/lmain.c:193` | `calloc` | teilweise | `myalloc`: bei 0 nur Warnung `OOPS - calloc returns a 0`, gibt 0 zurueck, die Aufrufer (`lmain.c:121-125`...) pruefen nicht: Schreiben ueber Nullzeiger (*Annahme*); `-1` wird als 0 zurueckgegeben (nie von calloc) |
| erg/m4 | `userspace/ergaenzung/m4/m4.c:498` | `malloc` | ja | `m4: no space for alloc`, `exit(1)` |
| erg/m4 | `userspace/ergaenzung/m4/m4.c:539` | `malloc` | ja | wie 498 |
| erg/quot | `userspace/ergaenzung/quot/quot.c:243` | `malloc` | nein | `p[n] = s[n]` auf NULL: Schreiben ueber Nullzeiger (*Annahme*) |
| erg/sort | `userspace/ergaenzung/sort/sort.c:239` | `sbrk` | nein (sbrk(0)) | Abfrage des Breaks |
| erg/sort | `userspace/ergaenzung/sort/sort.c:240` | `brk` | ja, aber | `while(brk(ep)==-1) ep -= 512`: verkleinert die Anforderung; da `brk` unter den Break immer gelingt, kann `ep` unter `lspace` fallen (`nlines` negativ, *Annahme*, nicht gemessen); nach F5 liefert `brk` ueber SP-512 ENOMEM, so dass die Schleife jetzt greift |
| erg/sort | `userspace/ergaenzung/sort/sort.c:242` | `brk` | nein | Reserve fuer Rekursion, Ergebnis ungeprueft |
| erg/tsort | `userspace/ergaenzung/tsort/tsort.c:120` | `malloc` | ja | `error("too many items")` (Zeile 122 pruefte `t==NULL`) |
| erg/tsort | `userspace/ergaenzung/tsort/tsort.c:121` | `malloc` | ja | wie 120 (Pruefung `i->nextnode==NULL`) |
| erg/tsort | `userspace/ergaenzung/tsort/tsort.c:61` | `malloc` | nein | `t->nextpred` auf NULL (Schreiben ueber Nullzeiger, *Annahme*) |
| erg/vmake | `userspace/ergaenzung/vmake/misc.c:142` | `calloc` | ja | `fatal("out of memory")` |
| erg/vmake | `userspace/ergaenzung/vmake/misc.c:88` | `calloc` | ja | `fatal("out of memory")` |
| icheck | `userspace/icheck/icheck.c:145` | `malloc` | ja | `Not enough core; duplicates unchecked`: arbeitet ohne Doppelpruefung weiter (Rueckfall) |
| libc | `userspace/libc/calloc.c:16` | `malloc` | ja | gibt NULL weiter |
| libc | `userspace/libc/filbuf.c:43` | `malloc` | ja | Puffer faellt auf ungepuffert (`_IONBF`) zurueck: weiter lesen, 1 Byte je `read` |
| libc | `userspace/libc/flsbuf.c:53` | `malloc` | ja | wie `filbuf`, ungepuffertes Schreiben |
| libc | `userspace/libc/malloc.c:154` | `malloc` | ja | `realloc` gibt NULL weiter (`free` vorher, V7-Verfahren: Altblock bleibt lesbar bis zum naechsten Aufruf) |
| libc | `userspace/libc/malloc.c:94` | `sbrk` | nein (sbrk(0)) | Abfrage; danach Pruefung `q+temp+GRANULE < q` gegen Ueberlauf (in Worten, Zeigerarithmetik) |
| libc | `userspace/libc/malloc.c:98` | `sbrk` | ja | `-1` -> NULL; zuvor Ueberlaufpruefung in malloc, jetzt zusaetzlich in `sbrk` (B2a) |
| ls | `userspace/ls/ls.c:338` | `malloc` | ja | `ls: out of memory`, `nomocore`: macht mit schon gelesenen Eintraegen weiter |
| make | `userspace/make/make.c:107` | `malloc` | ja | `fatal("kein Speicher")` (deutsche Meldung, nach Sprachregel zu migrieren) |
| nm | `userspace/nm/nm.c:166` | `malloc` | ja | `nm: out of memory on FILE`, `exit(2)` |
| nm | `userspace/nm/nm.c:168` | `realloc` | ja | wie 166 |
| sh | `userspace/sh/setbrk.c:14` | `sbrk` | nein | Wrapper: `brkend = a+incr` ohne Pruefung, Aufrufer: `stak.c:35` (`locstak`) ungeprueft, `fault.c:26` (`MEMF`, prueft -1, `error(nospace)`); bei -1 ist `brkend` falsch und die Halde laeuft (*Annahme*) in den Stapel; `blok.c` (`alloc`) nutzt `setbrk` indirekt |
| tar | `userspace/tar/tar.c:414` | `malloc` | ja | `Out of memory. Link information lost`, macht weiter |

## 3. Zusammenfassung je Programm

Zahlen (aus der Tabelle): **78 Aufrufstellen**; **42 geprueft**, 2 "spaeter geprueft" (`dd`), 1 teilweise (`lex`), 1 "ja, aber" (`sort`), **27 nicht geprueft**, 5 reine `sbrk(0)`-Abfragen.
Von den 27 ungeprueften sind 6 folgenlos (Reserveblock `dummy`: `dc2.c:319`, `diff.c:132`, `diff.c:322`; `dd.c:270`; `c2` `c20.c:691`; `sort.c:242`), bleiben **21 mit Folge**.

* **Werkzeugkette:** `c0` (`c01.c:479`), `c1` (`c12.c:968`), `c2` (`c21.c:777`) und `cc` pruefen jeden Zuwachs und melden `Out of space` mit Status 1; `c2` `sbrk(2)` am Anfang ungeprueft (folgenlos).  Offene Luecke: der 16-Bit-Ueberlauf in `sbrk` (jetzt behoben, Abschnitt 5) -- `c0`/`c1` fordern in 1-KB-Schritten ohne Obergrenze an, `c2` in 2000-Byte-Schritten, so dass sie bei Annaeherung an 0xFFFF den Ueberlauf *tatsaechlich erreichen* koennen (`c2`: "Halde 61K bei as_code", compilerprofile.md).
* **`ed`:** Anfangspuffer ungeprueft (`ed.c:145`), Wachstum geprueft (`MEM?`, Puffer bleibt).  Mindestforderung nach Plan erfuellt bis auf den Anfang.
* **`dd`:** Meldung `not enough memory`, aber **Exitstatus 0** (V7-Verhalten); nach Plan zu aendern.
* **`adb`:** zwei Stellen geprueft, der Rueckfall `setup.c:81` nicht.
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
| 3 | `adb` | 33280 | Rueckfall `setup.c:81` ungeprueft; `adb` fordert die Symboltabelle nach Dateigroesse an |
| 4 | `quot` | 41984 | ungeprueft, Zeichenkettenkopie auf NULL |
| 5 | `ed` | 47616 | Anfang ungeprueft; die Anwenderdaten stehen im Puffer (Datenverlust-Klasse), Wachstumspfad ist vorbildlich |
| 6 | `dd` | 55552 | Meldung vorhanden, Exitstatus 0 (laut Plan: Status != 0) |
| 7 | `sh` | 45312 | `setbrk` ungeprueft; Aenderung an der Shell nur mit grosser Testabdeckung (`v7fix`-Quelle, kleines Eingriffsfenster) |
| 8 | `find` (-cpio), `deroff`, `diff`, `expr`, `tsort` | 50176 / 50432 / 51456 / 51456 / 54016 | ungeprueft, jeweils 1-9 Stellen; `expr` zuerst wegen der Anzahl (aber Abstand gross, Speicherbedarf winzig) |

Abstand und Halde sind nicht dasselbe: `tar`/`ps`/`c2` brauchen zur Laufzeit viel Halde, `quot`/`expr` fast keine; ein Fehlschlag tritt bei diesen nur im Zustand fast vollen Speichers ein (z. B. durch ein Elternprogramm mit grossem Umgebungsblock).  Ein *Testbau mit begrenzter Halde* (Plan 53 B2a Schritt 4) ist fuer die Programme ohne Speicherhunger der einzige Weg, die Stelle auszuloesen.

## 5. Schritt 2: `libc` `sbrk`

**Befund (gemessen aus den Quellen):** `sbrk` ist Assembler, `userspace/libc/sbrk.s` (W8-Rekonstruktion des ausgelieferten Glieds).  Alter Code:
`ld r0,incr; ld r1,nd; or r0,r0; jp eq,$1; add r0,r1; sc #%11; jp ult,cerror; ld nd,r0; ld r2,r1` -- `nd` ist der gemerkte Break, `add` rechnet in 16 Bit,
der Uebertrag wird nicht angesehen; der Kernel bekommt die abgeschnittene Adresse.  `malloc` rechnet vor seinem `sbrk` selbst gegen den Ueberlauf (`q+temp+GRANULE < q`), alle anderen Aufrufer (`sh` `setbrk`, `dd`, `c0`/`c1`/`c2`, `adb`, `find`, `fsck`) nicht.

**Aenderung:** vor dem Systemaufruf: Zuwachs >= 0 und Uebertrag nach `add` -> Fehler; Zuwachs < 0 und **kein** Uebertrag (Unterlauf unter 0) -> Fehler; Fehler = `ld r4,#12; jp cerror` (setzt `errno`, liefert -1).
Zuwachs 0 (Abfrage) und alle regulaeren Faelle laufen unveraendert.  `brk` ist unveraendert (die Adresse kommt vom Aufrufer, kein Rechnen).

**Test:** `tests/test_plus_sbrk.py` (Gast, Originalkernel, Werkzeugkette des Gastes, ~100 s; Schnelltest der Quelle mit).  `tests/data/speichermangel/ksbrk.c` laeuft je Fall in einem Kind.  Der Lauf ohne Behebung linkt die ausgelieferte libc, der mit Behebung `sbrk.s` vor `-lc`:

    ohne:  plain: ok / wrap_up: returned 36864, break now 2048 (was 36864) / wrap_down: returned 6262, break now 43126 (was 6262)
    mit:   plain: ok / wrap_up: -1 errno=12 break_unchanged / wrap_down: -1 errno=12 break_unchanged

(`wrap_up`: Break 9000H, `sbrk(7800H)`; ohne Behebung "gelingt" es und der Break steht bei 0800H, d. h. mitten im Programm; `wrap_down`: `sbrk(-7000H)` bei Break 1876H springt auf A876H.)  Der Test ist ohne die Behebung rot (Behauptung `wrap_up: -1 ...` fehlt).

**Auslieferung:** die Quelle ist geaendert, die Programme noch nicht: ausgelieferte `libc.a` und `libc_alt` enthalten das alte Glied.  Jede spaeter aus `userspace/libc` gebaute `libc.a` aendert damit jedes gelinkte Programm (in `abweichungen.md` eingetragen).  **Neubau erledigt (2026-12-15):** `python3 -I tools/plus/basisbau.py libc` assembliert `sbrk.s` im Gast (`as -u`) und ersetzt nur das Glied `sbrk.o` der ausgelieferten `libc.a` (212 -> 300 B, 140 Glieder, alle anderen bytegleich); Test `tests/test_plus_basisbau_libc.py` (Gast: Programm ohne `sbrk.s` zeigt nur mit der neuen `libc.a` ENOMEM); Rundlauf aller 55 Programme und 43/43 Proben: `doc/plus/basisbau_o.md` Abschnitt 5.  Offen: Stufe 0 der Plan-60-Regression, `libc.a` auf den Disketten.  Abgrenzung: der Stapel, der in die Halde waechst, und `exec` mit data+bss ueber FF00H bleiben offen (`fehler.md`).
