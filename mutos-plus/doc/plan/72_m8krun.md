# Plan 72: `m8krun`, MUTOS-Programme direkt auf dem Host

**Stand 2026-12-28.**  Auftrag (Projektinhaber 2026-12-28): Host-Bau umsetzen; das Programm heisst `m8krun`, enthaelt alle wichtigen Schnittstellen des Kernels
(auch getrennten Befehls- und Datenraum, Overlays, Gleitkomma), und das Dateisystem der Gastprogramme ist ein echtes Verzeichnis des Hosts (wie bei `cparun`),
damit es in eine Build-Pipeline passt.  In Plan 71 die Pakete H1 bis H3.

## 1. Anlass (*gemessen* 2026-12-28, Rechner durch andere Laeufe belastet)

| Kernel | Bau im Gast | Bau auf dem Host (`z8krun`, 4 Module gleichzeitig) | Ergebnis |
|---|---|---|---|
| EM256 | 909 s + 65 s Abbild | 26 s | bytegleich (`473d4e95...`) |
| EM1024 (Stand C5) | 855 s + 62 s Abbild | 35 s | bytegleich (`abf76286...`) |

`tools/userspace/z8krun.cpp` (Plan 71 A2) kann nur `E807`, rund 25 Aufrufe, kein `fork`/`exec`, keine Gleitkommabefehle.  `m8krun` loest es ab.

## 2. Entwurf

* **Ort:** `tools/m8krun/`, C++17.  Den Z8000-Kern liefert das Emulatorprojekt (ueber `K1520EMU`), er wird nicht kopiert.
* **Aufruf:** `m8krun [-r WURZEL] [-m GASTPFAD=HOSTVERZEICHNIS]... [Optionen] PROGRAMM [ARGUMENTE]`.  Der Gast sieht nur WURZEL und die eingehaengten Verzeichnisse; `..` fuehrt nicht hinaus.
  Das Arbeitsverzeichnis des Hosts ist auch das des Gasts; liegt es in keinem der Verzeichnisse, erscheint es als `/work`.  Ein-/Ausgabe und Exitstatus wie bei einem Hostprogramm.
* **Programmformate:** `E807`, `E810` (geteilter Text), `E811` (getrennte Raeume), `E831` (Overlays, `sc #80H`), mit Seitenschutz, Stapelwachstum und den Signalen des Kernels.
* **Systemaufrufe:** alle belegten Zeilen von `sysent.c`.  `fork` und `pipe` ueber die des Hosts, `exec` laedt im selben Prozess.  Was auf dem Host keinen Sinn hat (`mount`, `mknod` fuer Geraete),
  liefert den V7-Fehler; nichts wird still uebergangen.
* **Dateisystem:** Verzeichnisse lesen sich wie V7-Verzeichnisse (16-B-Eintraege), Namen gelten bis 14 Zeichen, `stat` im V7-Format, der Aufrufer ist `root`.
* **Gleitkomma:** eigene Umsetzung der Befehle, die `fpemu.s` kennt; Massstab ist `fpemu.s` selbst, im Z8000-Kern ausgefuehrt und bitgenau verglichen.
* **Reproduzierbarkeit:** feste Uhrzeit waehlbar.

## 3. Pakete

| Nr. | Inhalt | Abnahme |
|---|---|---|
| H1 | `m8krun` | Pruefprogramme laufen im Gast und unter `m8krun` mit gleicher Ausgabe; Gleitkomma bitgleich; Kernelbau mit dem Makefile des Gasts bytegleich |
| H2 | Host-Bau in `gastbau.py`, Ablage nach Pruefsumme von Quellen und Werkzeugen; Test- und Gegenprobenkernel entstehen damit | beide Kernel und alle `--var` bytegleich zum Gastbau (mindestens je einmal), Testlaufzeiten vorher und nachher |
| H3 | Host-Bau der Anwenderprogramme (`pipeline.py`, `erg.py`) | bytegleich zu den eingecheckten Programmen |

**Der Gast bleibt der Massstab:** je Kernelpaket ein Selbstbau-Fixpunkt im Gast, verglichen mit dem Host-Bau.  Laufzeittests (Boot, Last, Swap, `fsck`) laufen weiter im Emulator.

## 4. H1: Ergebnis (2026-12-28)

* `tools/m8krun/`, `tools/plus/hostbau.py`, `tests/test_plus_m8krun.py`; `z8krun.cpp` ist entfernt, `hostcc.py` benutzt `m8krun`.
* *Gemessen:* 12 Laeufe geben im Gast (Kernel `plus-m10-em1024`) und unter `m8krun` dasselbe aus; Gleitkomma 4 Mio. Zufallsfaelle bitgleich zu `fpemu.s`;
  beide Kernel mit dem Makefile des Gasts bytegleich zu `plus-p9` und `plus-m10-em1024`.
* *Dauer* (Last etwa 18, C5 lief daneben): ein `vmake` EM256 61 bis 104 s, EM1024 76 bis 131 s; ein `vmake` je Objekt 23 bis 27 s.
* `c2x` 7 bis 18 %, `as` rund 9 % langsamer als mit `z8krun`; LTO und PGO brachten nichts.
* Nicht geprueft: `tar`, `awk`-aehnliche Programme.
* **Fuer H2:** `hostbau.quellen()` setzt `gastbau.ZIEL` um und ist nicht threadsicher; Varianten (`--var`, `--param`) reicht es noch nicht durch.  Die Pruefsumme der Ablage umfasst Quellen,
  `xcc`, `c2x`, `vmake`, die Plattenabbilder, `m8krun` samt Z8000-Kern und das Ziel.
* **Fuer H3:** die Wurzel enthaelt nur die Platten root, cmd und usr; `yacc`, `lex` und Include-Ergaenzungen muessen dazu.

## 5. H2: Ergebnis (2026-12-29)

* `gastbau.py bauen --host` mit Ablage (`gastbau.md` §24); `tests/kernbau.py`, `tests/test_plus_kernelablage.py`.
* *Gemessen, bytegleich zum Gastbau:* beide Grundkernel, zehn C5-Varianten, sechs frisch im Gast gebaute Varianten (`f8lage`, `uslbas`, `mapbad`; `seg2offen`, `f9`, `NBUF=32`) und die
  Testprogramme der umgestellten Fixtures.  **Nicht jede `--var` ist im Gast gegengebaut:** auf dem Host entstanden alle baubaren, verglichen sind die genannten.
* Testprogramme brauchen die gelieferte libc-Kette in der Wurzel (`hostbau.liefern()`), sonst weichen sie von denen des Gasts ab.
* *Laufzeiten* (Last ungleich, nur grob vergleichbar): m1 6025 -> 2290 s, m3 9092 -> 4831 s, m4b 6618 -> 1200 s, m4e 4259 -> 655 s, m2b 2509 -> 678 s; m4 1330 -> 1904 s (nicht untersucht).
* *Abnahme:* Fixpunkt EM1024 im Gast = Host-Bau (`abf76286...`), EM256 ebenso; Gasttests m2b, m3, m4b, m4e, aout, Ablage, `m8krun`, Auslieferung gruen; `./mk test` gruen (Stand vor den letzten Testaenderungen).
  Dabei gefunden und angepasst: `test_plus_em1024_auslieferung` (`mem` seit C5 815104) und `test_plus_aout::test_adb` (seit A3 rot: das Original-`adb` fuellt Spalten falsch).
* **Offen:** `f8lage` des EM1024 trifft seit C5 die Kette nicht mehr (`KREG_PAD`, geht in C6).
* **Vorschlaege zur Laufzeit:** Ablage auch fuer den CP/A-Bau (59 s je Gastlauf); in `cpa_lauf.skript` auf den Prompt warten statt fester Takte (rund 300 von 900 bis 1300 Mio.);
  `cc` im Gast in den Fixtures m1, em1024_cache und em1024_4m durch `kernbau.uebersetzen` ersetzen.

## 6. H3: Ergebnis (2026-12-29)

* Host-Weg fuer die Anwenderprogramme (`gastbau.md` §25), `tests/test_plus_h3_hostbau.py`.
* *Gemessen, bytegleich zum Eingecheckten:* Ergaenzungen 68, neu gebundene 9, E810 9, kregress 25, `ps`, `pstat`, `libc.a`, `libm.a`, `c1`, `xcc`, `c2xkopt`; `libl.a` bis auf die Datumsfelder von `ar`.
  Die 51 Ergaenzungen ohne libc-Zeile sind mit der ausgelieferten `libc.a` verglichen; ein Neubau mit der Vorgabe von plus bindet die neue und weicht ab (im Gast ebenso).
* *Gemessen, frisch im Gast gebaut und gleich:* 19 Stichproben, darunter E810, E811, E831 (`csh`) und Gleitkomma.
* *Dauer* Gast gegen Host (Rechner belastet): `expr` 400 / 17 s, `yacc` 1024 / 44 s, `lex` 1155 / 78 s, `csh` 3737 / 604 s, libc-Kette rund 1 h (alte Angabe) / 360 s.
* Behoben: `basisbau.usr_mit_c2` loeschte seit A3 `include/ar.h`; `vmake` und `ranlib` liessen sich auf Disketten nicht mehr bauen.
* Ohne Host-Weg bleiben `libc_alt.py`, `xcc.py`, `w9*.py`.  Nicht auf dem Host gebaut: `ex`, `hack` (E831).
