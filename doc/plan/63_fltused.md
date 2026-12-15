# Plan 63: Gleitkomma-Ausgabe nur bei Bedarf binden (`fltused`/`ffltpr`, `mutos-plus`)

Stand 2026-12-15.  Gilt nur im Branch `mutos-plus` (Regeln aus Plan 47 §2: Codeaenderung erlaubt, jede mit Test, der ohne sie rot ist).
Teil von Plan 53 (Compilerprofile, B5: Groesse); Entscheidung des Projektinhabers 2026-12-15: "ja, mit `fltused` und `ffltpr`".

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

## 2. Ziel

Programme mit `printf`, aber ohne Gleitkomma, binden den Platzhalter (rund 1,37 KB Text weniger auf Diskette und im Prozess); Programme mit
Gleitkomma binden die echte Ausgabe und bleiben richtig.  Nichts geht still verloren: ein Programm, das Gleitkomma rechnet, bekommt ueber
`fltused` immer `fltpr`.

Restrisiko (wie in V7): ein Programm, das eine Gleitkommazahl ausgibt, ohne selbst Gleitkomma zu rechnen (z. B. Wert aus einer Datei als `double`
gelesen und mit `%f` ausgegeben, ohne dass `c1` einen Gleitkommaausdruck sieht), bekommt `?`.  Der Platzhalter macht das sichtbar statt falsch.

## 3. Arbeitspakete

| AP | Inhalt | Gastlauf | Abnahme |
|---|---|---|---|
| **A1** | **`ld`-Semantik messen:** wie loest der MUTOS-`ld` ein Archiv auf (ein Durchlauf, wiederholte Durchlaeufe, `__.SYMDEF`)?  Hat die ausgelieferte `libc.a` ein `__.SYMDEF`?  Daraus die Gliedreihenfolge ableiten (V7: `fltpr` **vor** `doprnt` wird nur ueber `fltused` geladen, `ffltpr` **hinter** `doprnt` erfuellt sonst `pfloat`; in keinem Fall doppelte Definition). | ja, kurz | Messprotokoll mit handgebauten Archiven in `doc/plus/fltused.md`; geht es nicht ohne `ld`-Aenderung: Abbruch und Vorlage |
| **A2** | **`c1`:** bei gesetztem `nfloat` eine externe Referenz auf `fltused` vor `end` ausgeben, in einer Form, die `as` in der Symboltabelle behaelt (pruefen, ob ein unbenutztes `X`-Deklarat ueberlebt). | ja | `c1`-Ausgabe: Gleitkommafunktion mit, Ganzzahlfunktion ohne Referenz (Test) |
| **A3** | **Bibliotheksglieder:** `fltused` als globale Marke in `userspace/libc/fltpr.s`; neu `userspace/libc/ffltpr.s` (Z8000-Platzhalter mit derselben Aufrufkonvention wie `pfloat/pscien/pgen` des MUTOS-`fltpr`: Argumentzeiger um 8 B weiter, `?` ausgeben). | ja | beide Glieder im Gast assembliert |
| **A4** | **Tests** (ohne Aenderung rot): (a) Programm mit `%f %e %g` gibt richtige Ziffern aus; (b) Programm mit `printf` ohne Gleitkomma ist um die gemessene Groesse kleiner und enthaelt kein `fltpr/ecvt/gcvt`; (c) `c1`-Ausgabe wie A2; (d) Liste der 55 Programme, deren Quellen Gleitkomma benutzen (Host-`rg` auf `float`/`double`/`%[efg]`), mit Begruendung, warum sie korrekt bleiben. | ja | Host-Teile als schneller pytest, Gastteile `gast` |
| **A5** | **Selbstbau:** neuen `c1` im Gast bauen; Fixpunkt der Werkzeugkette wie `tests/test_plus_selbstbau.py`. | ja, ~13 min je c1 | Fixpunkt gruen |
| **B1** | **Archiv:** `libc.a` = Stand nach Plan 53 B2a (`sbrk`-Behebung) + `fltpr` mit `fltused` + `ffltpr` in der Reihenfolge aus A1; wiederholbar (Werkzeug wie `basisbau.py`, Host-Test fuer den Archivteil); auf **Kopie** der `usr`-Diskette. | ja | alle uebrigen Glieder bytegleich zum Vorstand; Gliedliste dokumentiert |
| **B2** | **Basisbau `o` wiederholen** mit neuem `c1` und neuer `libc.a`, dann Laufproben (`laufprobe.py pruefen --bin`). | ja, ~1 h + 10 min | 55 gebaut, Proben 43/43 gleich; Groessen je Programm gegen den ersten Basisbau (Erwartung: rund -1374 B bei `printf`-Programmen ohne Gleitkomma) |
| **B3** | **Doku:** `doc/plus/fltused.md` (Messungen, Reihenfolge, Tests), `doc/plus/abweichungen.md` (eine Zeile), `doc/plus/basisbau_o.md` (Groessen), Plan 53 §8 und dieser Plan §4. | nein | |

Reihenfolge: A1 -> A2/A3 -> A4 -> A5; B erst, wenn Plan 53 B2a (`libc.a` mit `sbrk`) abgeschlossen ist, damit sich die beiden libc-Aenderungen nicht
ueberschneiden.  Gastlaeufe im Hintergrund mit eingebautem `timeout` (CLAUDE.md).

## 4. Stand

| AP | Stand | Datum | Commit |
|---|---|---|---|
| A1-A5 | in Arbeit (Sonnet-Agent) | 2026-12-15 | |
| B1-B3 | offen (nach Plan 53 B2a-libc) | | |
