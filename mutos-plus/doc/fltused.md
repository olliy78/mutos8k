# `fltused` / `ffltpr`: Gleitkomma-Ausgabe nur bei Bedarf binden (Plan 63, Teil A)

Stand 2026-12-15, Branch `mutos-plus`.  Plan: `doc/plan/63_fltused.md`.  Alles *gemessen*, soweit nicht als *Annahme* markiert.
Werkzeug: `tools/plus/ffltpr.py` (Gliedreihenfolge, Gastlauf, `c1`-Selbstbau), Tests: `tests/test_plus_ffltpr.py`, Testprogramme `tests/data/ffltpr/`.

## 1. Wie der MUTOS-`ld` ein Archiv aufloest (A1)

Quelle `mutos8000/userspace/ld/ld.c` (`load1arg`, `step`, `ldrand`, `load1`), dann im Gast mit handgebauten Archiven gemessen (`as -u` fuer die Glieder,
Archive auf dem Host mit `objformat.Archiv` geschrieben -- `ar r` im Gast legt kein Archiv an, auch ohne Meldung; Binden mit `ld -o`).

* **Ohne `__.SYMDEF`** (so ist die ausgelieferte `libc.a`: erstes Glied `getgrgid.o`, keines namens `__.SYMDEF`) liest der `ld` das Archiv in **einem
  Durchlauf** in Dateireihenfolge: ein Glied wird genommen, wenn es ein Symbol definiert, das **in diesem Augenblick** undefiniert ist; seine eigenen
  undefinierten Symbole kommen dazu.  Verweise auf **frueher** im Archiv stehende Glieder werden nicht mehr eingeloest (`Undefined`).
  (Nur mit `__.SYMDEF`, Fall 2 in `load1arg`, wiederholt `ldrand()` bis nichts Neues kommt.)
* Ein genommenes Glied, das ein **schon definiertes** Symbol noch einmal definiert, ist ein Fehler: `pfloat: ld:aR.a(fltpr.o): Multiply defined`.
* Eine unbenutzte Deklaration `X fltused PR` (Nutzerobjekt) **bleibt** in der Symboltabelle von `as -u` und zieht das definierende Glied; ein Verweiswort
  (`WV fltused`) ebenso.  Ist nichts da, das `fltused` definiert, meldet `ld` `Undefined: fltused`.

Messreihe (Mini-Glieder `fltpr` = `fltused`+`pfloat`, ruft `gcv`; `doprnt` ruft `pfloat`; `ffltpr` = `pfloat`; `gcvt` = `gcv`; Nutzer `unf` ruft nur `dop`,
`uf1` zusaetzlich `X fltused PR`, `uf2` zusaetzlich `WV fltused`):

| Reihenfolge im Archiv | Nutzer | geladen / Meldung |
|---|---|---|
| **N**: fltpr doprnt ffltpr gcvt | `unf` | doprnt, **ffltpr** (kein fltpr) |
| N | `uf1`, `uf2` | **fltpr**, doprnt, gcvt (kein ffltpr) |
| S (ausgeliefert): doprnt fltpr gcvt | `unf`, `uf1` | immer doprnt, fltpr, gcvt |
| R: doprnt ffltpr fltpr gcvt | `uf1`, `uf2` | `Multiply defined` (pfloat) |
| P: gcvt doprnt ffltpr fltpr | `uf2` | `Undefined: gcv` (gcvt steht vor fltpr: ein Durchlauf) und `Multiply defined` |
| Q: doprnt ffltpr gcvt (ohne fltpr) | `uf1`, `uf2` | `Undefined: fltused` |

## 2. Gewaehlte Reihenfolge

```
... setbuf.o  fltpr.o  doprnt.o  ffltpr.o  gcvt.o  ecvt.o  strout.o ...      (Reihe N)
```

`fltpr.o` ruecken **vor** `doprnt.o`, `ffltpr.o` (10 B) **hinter** `doprnt.o`; `gcvt`, `ecvt`, `modf` bleiben hinter `fltpr` (seine Abhaengigkeiten).
Das ist die V7-Reihenfolge.  Sonst aendert sich am Archiv nichts (`ffltpr.stub_einfuegen`, Host-Test mit synthetischen Archiven und mit der echten `libc.a`).
Modell des `ld` fuer den Host-Test: `tests/test_plus_ffltpr.py::ld_modell` (aus den Messungen oben, am echten Archiv: ohne Stub zieht `printf`
`fltpr gcvt ecvt modf`, mit Stub keines davon; ein direkter `ecvt`-Aufruf bindet `ecvt.o` weiterhin, `fltpr.o` nicht).

## 3. Aenderungen

* `mutos-plus/userspace/libc/fltpr.s`: globale Marke `fltused` (am Anfang von `pgen`, wie V7 "force loading").
* `mutos-plus/userspace/libc/ffltpr.s` (neu): Platzhalter, uebernommen aus `mutos8000/userspace/libc_alt/cat/ffltpr.s` (das Glied der ausgelieferten Programme); `pfloat` und
  `pgen` fallen in `pscien`: `inc r13,#8` (Argumentzeiger ueber das `double`), `ldb @r10,#'?'`, `inc r10,#1`, `ret`.  72 B Objekt, 10 B Text.
* `mutos-plus/userspace/c1/c10.c`, `c11.c`: neue globale `fltuse` (gesetzt in `isfloat()`, wie V7 `nfloat`; das MUTOS-`nfloat` wird je Ausdruck zurueckgesetzt und taugt
  nicht); vor `end` gibt `c1` `X	fltused	PR` aus, wenn `fltuse` gesetzt ist.  Direkt im Quelltext, Kommentar "plus: V7 fltused"; `-DC1_NO_FLTUSED` bringt den
  alten Text zurueck (nur fuer Tests).  Auf `main` bleibt `c1` byte-gleich.
* Gast-Werkzeug-Kette: **das neue `c1` braucht die neue `libc.a`**: gegen die ausgelieferte `libc.a` (ohne `fltused`) bindet ein Modul mit Gleitkomma nicht
  (`Undefined: fltused`, gemessen `p_flt`).  Reihenfolge fuer Teil B: erst `libc.a`, dann `c1`.

## 4. Tests (A3)

Host (schnell): Quellen (`ffltpr.s` definiert `pfloat pscien pgen`, verbraucht 8 B, gibt `?`; `fltpr.s` definiert `fltused`), Archivschreiber, `ld`-Modell
(`tests/test_plus_ffltpr.py`).  Gast (`gast`):

| Messung | Ergebnis |
|---|---|
| `p_int.c` (`%d %s %c %x %o %ld %5d %-4d %u`, `sprintf`, `fprintf`), ausgelieferte `libc.a` / V7-Reihenfolge mit Stub | Text 4158 / **2794** B: **-1364 B** (= 1374 - 10); Ausgabe gleich (`int 42 str c FF 10 123456|    7|9   |0`, `5-x`, `100 1000`; `%x` gross und `%u 65535` -> 0 sind das Verhalten der Bibliothek, auf beiden Seiten gleich) |
| Symboltabelle `p_int` | ausgeliefert: `_ecvt _gcvt _modf sign decpt`; mit Stub: keines |
| `p_stub.c` (`printf("a%d|%f|%d\n",1,0L,0L,2)`: `%f` mit zwei `long` als 8 Byte) | Stub: `a1|?|2` (8 B verbraucht, folgendes `%d` richtig); **echtes `fltpr`: keine Ausgabe, Kernabzug `core`** (es fuehrt EPU-Befehle aus, die Maschine hat keine; vgl. Plan 63 §1a) |
| `p_flt.c` (`double dbl(x) double x; { return x*2; }`) mit **altem** `c1` | keine `fltused`-Referenz, bindet den Stub (rot ohne die `c1`-Aenderung) |
| dasselbe mit **neuem** `c1` | `X	fltused	PR` im `cc -S`-Text; `p_flt` bindet `fltpr gcvt ecvt modf`; `p_int`/`p_stub` ohne Referenz |

Programme mit Gleitkomma in den Quellen der 55 (*Host*, `rg` auf `float|double|atof|ecvt|gcvt|modf|%[efg]` ohne Kommentare): nur `c1`
(`float sfval`, `atof`), `adb` (`REAL`/`L_REAL` in `expr.c`, `format.c`), `c0` und `sh` (Typtabellen/Typedef, kein Rechnen).  Keines gibt Zahlen mit `%f/%e/%g` aus.
Von den 49 Originalen, die `doprnt` binden (`mutos8000/userspace/libc_alt/*.members`), tragen 48 den Platzhalter `ffltpr`; nur `c0` hat das echte `fltpr`
(*gemessen*, Gliedliste), obwohl `c0` kein Gleitkomma druckt.  Sehen `c1` oder `adb` Gleitkommaausdruecke, binden sie ueber `fltused` das echte `fltpr`
(richtig, aber auf MUTOS heute ohne Wirkung, solange es keine Gleitkomma-Emulation gibt: Plan 64).

## 5. Selbstbau von `c1` (A2b)

`ffltpr.py c1`: Stufe 1 = neue Quellen mit dem ausgelieferten `c1` und der ausgelieferten `libc.a` (Text **31550**, Daten 5624, bss 1914; zum Vergleich der
ausgelieferte `c1`: 30176 Text, die Differenz sind die 1374 B echte Ausgabe); Stufe 2 = mit Stufe 1 als `/usr/lib/c1` und der `libc.a` dieses Plans
(Text **30186**, Daten 5596, bss 1834: `c1` selbst hat keinen Gleitkommaausdruck, bindet also den Platzhalter; -1364 B); Stufe 3 = mit Stufe 2.
Ergebnis (Gast, `work`-Ordner je Stufe): Stufe 2 und Stufe 3 sind **bytegleich** (35798 B, Text 30186): **Fixpunkt Stufe 2 == Stufe 3 gruen**.  Stufe 1 weicht nur
in der Bibliothek ab (echte Gleitkomma-Ausgabe statt Platzhalter, Text +1364 B); das neue `c1` erzeugt fuer `c1` selbst also keine `fltused`-Referenz.
Der `c1` der Stufe 1 liegt fuer die Tests in `work/ffltpr/c1/stage1.bin` (nicht eingecheckt).

## 6. Teil B (Archiv, auf Freigabe)

1. `libc.a` der Stufe `sbrk` (`basisbau.py libc`, `libc_sbrk.a`) als Basis; `python3 -I tools/plus/ffltpr.py archiv --basis work/basisbau/libc/libc_sbrk.a
   --arbeit DIR` -> `DIR/libc_ffltpr.a` (`fltpr.o` mit `fltused` neu aus `fltpr.s` assembliert, an die V7-Stelle gerueckt, `ffltpr.o` eingefuegt; alle
   uebrigen Glieder unveraendert, auch das `sbrk.o` der Basis).
2. Auf **Kopie** der `usr`-Diskette (`lib/libc.a`) zusammen mit dem neuen `c1` (`lib/c1`, `work/ffltpr/c1/stage*.bin`): die Reihenfolge ist
   **erst `libc.a`, dann `c1`** (sonst `Undefined: fltused` bei Gleitkomma-Modulen).
3. Basisbau `o` wiederholen; Erwartung: `printf`-Programme ohne Gleitkomma rund 1364 B Text kleiner.

## 7a. Teil B: Ergebnis (2026-12-15)

`basisbau.py bauen --libc ffltpr --c1 FILE` (Archiv 72112 B, c1 Stufe 2): 55 von 55 gebaut; 48 Programme **-1364 B Text** gegen den sbrk-Lauf, `c1` -1342 B, `adb echo ed getty sh sync` unveraendert
(`adb` hat Gleitkomma und behaelt `fltpr`); Proben 43 ok (`adb` erst nach Behebung der Probe, die an der Prozessnummer hing).  Tabelle: `mutos-plus/doc/basisbau_o.md` §6.
Die Archivreihenfolge ist durch `tests/test_plus_ffltpr.py` (Host) gesichert.

## 7. Offene Punkte -- erledigt in Plan 64 U4 (2026-12-16)

* `c1`: `i = (a == b)` mit `double` (`fld i,r2`): **behoben** (`c10.c`, Vorlagenbuchstabe `V` ohne `f` fuer Vergleichsknoten; Test rot/gruen).
* `c1`: Gleitkomma-Anfangswerte als 8 Byte in eine 4-Byte-Variable: **behoben** (`dtof` in `c10.c`: IEEE-Single).
* `c1` stuerzt an Dezimalkonstanten ab: mit dem Emulator (U3) kein Absturz mehr; **aber** dieses Plan-63-`c1` lieferte fuer jede Konstante 0, weil `mutos-plus/userspace/c1/atof.s` absolute Adressen des Originalbilds enthielt (888E.., 8B2B), die mit dem um 36 B groesseren Text falsch waren: **behoben** (Verweise statt Adressen).  Das war ein Fehler meiner Plan-63-Aenderung, der erst mit dem Emulator sichtbar wurde.
* **Neu gefunden und behoben:** `printf("%d", (int)x)` druckte 0 (`table.s` `sp52` schob das hohe statt des niedrigen Worts).
* Der `c1`-Selbstbau-Fixpunkt (Stufe 2 == Stufe 3, 36 188 B) gilt mit allen vier Aenderungen.  Einzelheiten und Tests: `mutos-plus/doc/gleitkomma.md` §7.1/§7.2.
* Nebenwirkung der Zeilenverschiebung in `c10.c`: `mutos-plus/doc/speichermangel.md` (`c10.c:76` -> `:80`) nachgezogen (Plan 63 A).

## 8. Der `long`-Verschiebefehler des `cc` (Plan 64 U6, 2026-12-16; nicht behoben)

Kleinster Fall: `long lv, r; lv = 0x12345678L; r = lv << 17;` gibt `0x56780000` statt `0xACF00000` (es wurde um 16 verschoben).  **Beide `c1` betroffen** (ausgeliefert und Plan 63/64, gleiche Ausgabe).
Betroffen ist nur die **Linksverschiebung eines `long` um eine Konstante 17..31** (`slal rr2,#%10`); richtig sind: Zaehler 1..16, **alle** Rechtsverschiebungen mit Konstante, alle Verschiebungen mit **Variablen**-Zaehler, `1L << Konstante` (vom `c1` gefaltet).  `unsigned long` gibt es nicht ("Misplaced 'long'").
Ursache: `mutos-plus/userspace/c1/c12.c` (`optim`, Kommentar "Not V7: shift counts are clamped (a long count <= 32 is still cut at 16)"): `if (LONG && value>32) value = 32; else if (value>16) value = 16;` -- die zweite Bedingung gilt auch fuer `LONG` 17..32; das ist das Verhalten des Original-`c1` (aus dem Bild rekonstruiert).
Im Repository **kein betroffener Code** (Quellen von `kernel/` und `userspace/` nach Zaehlern 17..31 durchsucht: nur gefaltete `1L<<24/16/30`).  Einzelheiten, Messreihe und Suche: `mutos-plus/doc/gleitkomma.md` §8.5.
