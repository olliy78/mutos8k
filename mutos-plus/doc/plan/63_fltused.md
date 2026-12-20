# Plan 63: Gleitkomma-Ausgabe nur bei Bedarf binden (`fltused`/`ffltpr`, `mutos-plus`)

Stand 2026-12-15.  Gilt nur im Branch `mutos-plus` (Regeln aus Plan 47 §2: Codeaenderung erlaubt, jede mit Test, der ohne sie rot ist).
Teil von Plan 53 (Compilerprofile, B5: Groesse); Entscheidung des Projektinhabers 2026-12-15: "ja, mit `fltused` und `ffltpr`"; am selben Tag kurz auf "nur `ffltpr`"
verkleinert (§1a), dann mit **Plan 64** (Gleitkomma-Emulation, Auftrag des Inhabers) wieder auf **`fltused` und `ffltpr`** zurueckgestellt.

## 1. Befund (*gemessen* 2026-12-15, Host)

* Basisbau `o` (Plan 53 B2, `mutos-plus/doc/basisbau_o.md` §3): fast alle kleinen Programme sind rund **1340 B Text** groesser als das Original.  Ursache ist
  nicht der c2, sondern die Bibliothek: die Originale sind gegen den aelteren libc-Stand gebunden (`mutos8000/userspace/libc_alt`), unser Bau gegen die
  ausgelieferte `/usr/lib/libc.a`.
* Gemeinsame Glieder sind fast gleich gross (am Beispiel `cat`: 3236 B alt, 3208 B neu; Abweichungen je Glied -10..+2 B).  Gemessen mit
  `objformat.Archiv.lesen(uspace.libc_archiv(...))` gegen `mutos8000/userspace/libc_alt/cat.members`.
* `doprnt` (Kern von `printf`) verweist auf `pfloat pscien pgen`.  Die **alte** libc hatte direkt hinter `doprnt` den Platzhalter `ffltpr` (10 B), der
  diese Verweise erfuellt.  Die **ausgelieferte** `libc.a` hat **kein** `ffltpr`: jedes `printf`-Programm bindet die echte Ausgabe mit
  `fltpr` 320 B + `ecvt` 602 B + `gcvt` 418 B + `modf` 34 B = **1374 B Text** (transitive Huelle von `fltpr` im Archiv; `csv` ist ohnehin gebunden).
* V7 loest das mit dem Symbol `fltused`: `c1` gibt bei Gleitkomma `.globl fltused` aus (`original/unix-v7/usr/src/cmd/c/c10.c:57-58`, gesetzt in
  `isfloat()`, `c11.c:262-276`); `fltpr.s` definiert `fltused` ("force loading"), `ffltpr.s` ist der Platzhalter (gibt `?` aus).
* MUTOS: `c1` hat `nfloat` noch (`mutos-plus/userspace/c1/c10.c:36`, gesetzt 456/483), gibt aber **keine** `fltused`-Referenz aus (Kommentar `c10.c:68`);
  das MUTOS-`fltpr` (`mutos-plus/userspace/libc/fltpr.s`) definiert `pfloat pscien pgen`, aber kein `fltused`.  Die Hersteller hatten also nur die Wahl
  Platzhalter (klein, `%f` still falsch) oder immer echte Ausgabe (richtig, 1,4 KB mehr).
* **Keine Funktionalitaet** der Originalprogramme haengt daran: keines gibt Gleitkommazahlen aus (*Annahme* fuer alle 55, belegt durch die
  Laufproben der Originale mit dem Platzhalter; Pruefung in Schritt A4).

## 1a. Gleitkomma auf MUTOS 8000 (*gemessen* 2026-12-15)

* Keine Hardware: der A5120.16 hat keine EPU (Z8070); der Emulator auch nicht (`a5120emu/tests/oracle/test_z8000_mame.cpp`: "ohne EPU").
* Kernel: der Trap "extended instruction" (`mutos-plus/kernel/c/trap.c`, Fall `1+USER`) wird zu `SIGINS`; nur die Probe `F009` wird ueberlesen.  `savfp`/`restfp`
  (`mutos-plus/kernel/asm/low.s`) sind ohne EPU wirkungslos.  Keine Emulation im Kernel.
* libc: kein Gleitkomma-Emulator (V7 hatte fuer PDP-11 ohne FPU `fptrap`; die Gliedliste der ausgelieferten `libc.a` hat nichts Entsprechendes).
* Compiler: Gastprobe mit dem ausgelieferten `cc` (Skript `tests/data/fltused/fpprobe.py ARBEITSORDNER`):
  `main(){printf("int %d\n",42);}` baut (4182 B) und gibt `int 42` aus; `double d = 1.5; main(){printf("f=%f\n", d);}` -> **`Fatal error in /usr/lib/c1`**,
  kein Programm; Rechnen mit `double` und der Konstanten `2.5` -> ebenso.  Plan 56 (2026-12-07) grenzt ein: `c1` stuerzt an Konstanten mit
  Dezimalpunkt; `x*2` und Umwandlungen bauen, laufen aber mit Signal 4.
* Folge heute: kein MUTOS-Programm rechnet mit Gleitkomma; die echte Ausgabe ist in jedem `printf`-Programm toter Code.  **Plan 64** macht Gleitkomma
  nutzbar (Emulation, nicht Z8070-kompatibel); dann muessen Programme mit Gleitkomma die echte Ausgabe binden -- dafuer ist `fltused` da.

## 2. Ziel

Programme mit `printf`, aber ohne Gleitkomma, binden den Platzhalter `ffltpr` (rund 1,37 KB Text weniger auf Diskette und im Prozess); Programme mit
Gleitkomma (`c1` sieht einen Gleitkommaausdruck) bekommen ueber `fltused` die echte Ausgabe.  Restrisiko wie in V7: wer eine Gleitkommazahl ausgibt,
ohne dass `c1` im Programm Gleitkomma sieht, bekommt `?` -- sichtbar statt falsch.

## 3. Arbeitspakete

| AP | Inhalt | Gastlauf | Abnahme |
|---|---|---|---|
| **A1** | **`ld`-Semantik messen:** wie loest der MUTOS-`ld` ein Archiv auf (ein Durchlauf, wiederholte Durchlaeufe, `__.SYMDEF`)?  Daraus die Stelle von `ffltpr` ableiten, sodass `pfloat pscien pgen` von `doprnt` immer vom Platzhalter erfuellt werden (V7: `fltpr` **vor** `doprnt` wird nur ueber `fltused` geladen, `ffltpr` **hinter** `doprnt` erfuellt sonst `pfloat`; keine doppelte Definition). | ja, kurz | Messprotokoll mit handgebauten Archiven in `mutos-plus/doc/fltused.md` |
| **A2** | **Platzhalter:** neu `mutos-plus/userspace/libc/ffltpr.s` (Z8000; dieselbe Aufrufkonvention wie `pfloat/pscien/pgen` des MUTOS-`fltpr`: Argumentzeiger um 8 B weiter, `?` ausgeben); `fltused` als globale Marke in `mutos-plus/userspace/libc/fltpr.s`. | ja | im Gast assembliert |
| **A2b** | **`c1`:** bei gesetztem `nfloat` eine externe Referenz auf `fltused` vor `end`, in einer Form, die `as` in der Symboltabelle behaelt; Kommentar "plus: V7 fltused"; Selbstbau-Fixpunkt der Werkzeugkette mit neuem `c1`. | ja, ~13 min je `c1` | `c1`-Ausgabe: Gleitkommafunktion mit, Ganzzahlfunktion ohne Referenz; Fixpunkt gruen |
| **A3** | **Tests** (ohne Aenderung rot): (a) `printf`-Programm ist mit Platzhalter um die gemessene Groesse kleiner und enthaelt kein `fltpr/ecvt/gcvt`; (b) `%d %s %c %x %o %ld` unveraendert; (c) Programm mit Gleitkommaausdruck (ohne Dezimalkonstante, z. B. `x*2`) bindet `fltpr`; Host: Quellen definieren die Symbole.  Laufzeittest `%f` mit richtigen Ziffern: Plan 64. | ja | Host-Teile als schneller pytest, Gastteile `gast` |
| **B1** | **Archiv:** `libc.a` = Stand nach Plan 53 B2a (`sbrk`-Behebung) + `ffltpr` an der Stelle aus A1; wiederholbar (Werkzeug wie `basisbau.py`, Host-Test fuer den Archivteil); auf **Kopie** der `usr`-Diskette. | ja | alle uebrigen Glieder bytegleich zum Vorstand |
| **B2** | **Basisbau `o` wiederholen** mit neuer `libc.a`, dann Laufproben (`laufprobe.py pruefen --bin`). | ja, ~1 h + 10 min | 55 gebaut, Proben 43/43 gleich; Groessen je Programm gegen den ersten Basisbau (Erwartung: rund -1374 B bei `printf`-Programmen) |
| **B3** | **Doku:** `mutos-plus/doc/fltused.md`, `mutos-plus/doc/abweichungen.md` (eine Zeile), `mutos-plus/doc/basisbau_o.md` (Groessen), Plan 53 §8 und dieser Plan §4. | nein | |

Reihenfolge: A1 -> A2 -> A2b -> A3; B erst, wenn Plan 53 B2a (`libc.a` mit `sbrk`) abgeschlossen ist, damit sich die beiden libc-Aenderungen nicht
ueberschneiden.  Gastlaeufe im Hintergrund mit eingebautem `timeout` (CLAUDE.md).

## 4. Stand

| AP | Stand | Datum | Commit |
|---|---|---|---|
| A1-A3 (inkl. A2b) | **erledigt 2026-12-15**: `ld` ohne `__.SYMDEF` = ein Durchlauf, Reihenfolge `fltpr doprnt ffltpr` (V7), `as` behaelt `X fltused PR`; `c1` gibt die Referenz aus; Test: `printf`-Programm -1364 B Text, Ausgabe gleich, Gleitkommamodul bindet `fltpr`; `c1`-Selbstbau Stufe 2 == Stufe 3 (35798 B).  Das neue `c1` braucht die neue `libc.a` (erst `libc.a`, dann `c1`).  Messungen: `mutos-plus/doc/fltused.md` | 2026-12-15 | siehe `git log` ("Plan 63 A") |
| B1-B3 | **erledigt 2026-12-15**: `libc_ffltpr.a` (aus `libc_sbrk.a`), `basisbau.py bauen --libc ffltpr --c1`; 55/55, 48 Programme -1364 B Text, Proben 43 ok; `mutos-plus/doc/basisbau_o.md` §6 | 2026-12-15 | siehe `git log` ("Plan 63 B") |
