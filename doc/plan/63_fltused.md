# Plan 63: Platzhalter `ffltpr` statt Gleitkomma-Ausgabe binden (`mutos-plus`)

Stand 2026-12-15.  Gilt nur im Branch `mutos-plus` (Regeln aus Plan 47 §2: Codeaenderung erlaubt, jede mit Test, der ohne sie rot ist).
Teil von Plan 53 (Compilerprofile, B5: Groesse); Entscheidung des Projektinhabers 2026-12-15: "ja, mit `fltused` und `ffltpr`"; am selben Tag nach der Frage des Inhabers, ob MUTOS ueberhaupt
Gleitkomma rechnen kann, und der Messung in §1a auf **nur `ffltpr`** verkleinert (kein `fltused`, keine `c1`-Aenderung).

## 1. Befund (*gemessen* 2026-12-15, Host)

* Basisbau `o` (Plan 53 B2, `doc/plus/basisbau_o.md` §3): fast alle kleinen Programme sind rund **1340 B Text** groesser als das Original.  Ursache ist
  nicht der c2, sondern die Bibliothek: die Originale sind gegen den aelteren libc-Stand gebunden (`userspace/libc_alt`), unser Bau gegen die
  ausgelieferte `/usr/lib/libc.a`.
* Gemeinsame Glieder sind fast gleich gross (am Beispiel `cat`: 3236 B alt, 3208 B neu; Abweichungen je Glied -10..+2 B).  Gemessen mit
  `objformat.Archiv.lesen(uspace.libc_archiv(...))` gegen `userspace/libc_alt/cat.members`.
* `doprnt` (Kern von `printf`) verweist auf `pfloat pscien pgen`.  Die **alte** libc hatte direkt hinter `doprnt` den Platzhalter `ffltpr` (10 B), der
  diese Verweise erfuellt.  Die **ausgelieferte** `libc.a` hat **kein** `ffltpr`: jedes `printf`-Programm bindet die echte Ausgabe mit
  `fltpr` 320 B + `ecvt` 602 B + `gcvt` 418 B + `modf` 34 B = **1374 B Text** (transitive Huelle von `fltpr` im Archiv; `csv` ist ohnehin gebunden).
* V7 loest das mit dem Symbol `fltused`: `c1` gibt bei Gleitkomma `.globl fltused` aus (`original/unix-v7/usr/src/cmd/c/c10.c:57-58`, gesetzt in
  `isfloat()`, `c11.c:262-276`); `fltpr.s` definiert `fltused` ("force loading"), `ffltpr.s` ist der Platzhalter (gibt `?` aus).
* MUTOS: `c1` hat `nfloat` noch (`userspace/c1/c10.c:36`, gesetzt 456/483), gibt aber **keine** `fltused`-Referenz aus (Kommentar `c10.c:68`);
  das MUTOS-`fltpr` (`userspace/libc/fltpr.s`) definiert `pfloat pscien pgen`, aber kein `fltused`.  Die Hersteller hatten also nur die Wahl
  Platzhalter (klein, `%f` still falsch) oder immer echte Ausgabe (richtig, 1,4 KB mehr).
* **Keine Funktionalitaet** der Originalprogramme haengt daran: keines gibt Gleitkommazahlen aus (*Annahme* fuer alle 55, belegt durch die
  Laufproben der Originale mit dem Platzhalter; Pruefung in Schritt A4).

## 1a. Gleitkomma auf MUTOS 8000 (*gemessen* 2026-12-15)

* Keine Hardware: der A5120.16 hat keine EPU (Z8070); der Emulator auch nicht (`a5120emu/tests/oracle/test_z8000_mame.cpp`: "ohne EPU").
* Kernel: der Trap "extended instruction" (`kernel/c/trap.c`, Fall `1+USER`) wird zu `SIGINS`; nur die Probe `F009` wird ueberlesen.  `savfp`/`restfp`
  (`kernel/plus/low.s`) sind ohne EPU wirkungslos.  Keine Emulation im Kernel.
* libc: kein Gleitkomma-Emulator (V7 hatte fuer PDP-11 ohne FPU `fptrap`; die Gliedliste der ausgelieferten `libc.a` hat nichts Entsprechendes).
* Compiler: Gastprobe mit dem ausgelieferten `cc` (Skript `tests/data/fltused/fpprobe.py ARBEITSORDNER`):
  `main(){printf("int %d\n",42);}` baut (4182 B) und gibt `int 42` aus; `double d = 1.5; main(){printf("f=%f\n", d);}` -> **`Fatal error in /usr/lib/c1`**,
  kein Programm; Rechnen mit `double` -> ebenso.
* Folge: kein MUTOS-Programm kann Gleitkomma enthalten.  Die echte Ausgabe (`fltpr ecvt gcvt modf`) ist in jedem `printf`-Programm toter Code; `fltused`
  waere ohne `c1`-Gleitkomma und ohne Emulator wirkungslos.  Richtig ist: **immer den Platzhalter binden**.  Kommt spaeter ein Emulator (Kernel oder libc)
  und ein `c1` mit Gleitkomma, ist `fltused` der naechste Schritt (dann eigener Plan).

## 2. Ziel

Jedes `printf`-Programm bindet den Platzhalter `ffltpr` (rund 1,37 KB Text weniger auf Diskette und im Prozess).  `fltpr ecvt gcvt modf` bleiben im
Archiv und werden nur gebunden, wenn ein Programm `ecvt`/`fcvt`/`gcvt` selbst aufruft.  Funktionsverlust: keiner (§1a); `%e %f %g` geben `?` aus wie
der V7-Platzhalter -- vorher haette das Programm gar nicht uebersetzt werden koennen.

## 3. Arbeitspakete

| AP | Inhalt | Gastlauf | Abnahme |
|---|---|---|---|
| **A1** | **`ld`-Semantik messen:** wie loest der MUTOS-`ld` ein Archiv auf (ein Durchlauf, wiederholte Durchlaeufe, `__.SYMDEF`)?  Daraus die Stelle von `ffltpr` ableiten, sodass `pfloat pscien pgen` von `doprnt` immer vom Platzhalter erfuellt werden (*Annahme*: direkt hinter `doprnt`, vor `fltpr`). | ja, kurz | Messprotokoll mit handgebauten Archiven in `doc/plus/fltused.md` |
| **A2** | **Platzhalter:** neu `userspace/libc/ffltpr.s` (Z8000; dieselbe Aufrufkonvention wie `pfloat/pscien/pgen` des MUTOS-`fltpr`: Argumentzeiger um 8 B weiter, `?` ausgeben).  `fltpr.s` und `c1` bleiben unveraendert. | ja | im Gast assembliert |
| **A3** | **Tests** (ohne Aenderung rot): (a) `printf`-Programm ist mit Platzhalter um die gemessene Groesse kleiner und enthaelt kein `fltpr/ecvt/gcvt`; (b) `%d %s %c %x %o %ld` unveraendert; Host: Quelle definiert die drei Symbole. | ja | Host-Teile als schneller pytest, Gastteile `gast` |
| **B1** | **Archiv:** `libc.a` = Stand nach Plan 53 B2a (`sbrk`-Behebung) + `ffltpr` an der Stelle aus A1; wiederholbar (Werkzeug wie `basisbau.py`, Host-Test fuer den Archivteil); auf **Kopie** der `usr`-Diskette. | ja | alle uebrigen Glieder bytegleich zum Vorstand |
| **B2** | **Basisbau `o` wiederholen** mit neuer `libc.a`, dann Laufproben (`laufprobe.py pruefen --bin`). | ja, ~1 h + 10 min | 55 gebaut, Proben 43/43 gleich; Groessen je Programm gegen den ersten Basisbau (Erwartung: rund -1374 B bei `printf`-Programmen) |
| **B3** | **Doku:** `doc/plus/fltused.md`, `doc/plus/abweichungen.md` (eine Zeile), `doc/plus/basisbau_o.md` (Groessen), Plan 53 §8 und dieser Plan §4. | nein | |
| -- | *entfallen 2026-12-15:* `c1` gibt `fltused` aus, `fltpr` definiert `fltused`, Selbstbau-Fixpunkt fuer den neuen `c1` (§1a). | | |

Reihenfolge: A1 -> A2 -> A3; B erst, wenn Plan 53 B2a (`libc.a` mit `sbrk`) abgeschlossen ist, damit sich die beiden libc-Aenderungen nicht
ueberschneiden.  Gastlaeufe im Hintergrund mit eingebautem `timeout` (CLAUDE.md).

## 4. Stand

| AP | Stand | Datum | Commit |
|---|---|---|---|
| A1-A3 | in Arbeit (Sonnet-Agent) | 2026-12-15 | |
| B1-B3 | offen (nach Plan 53 B2a-libc) | | |
