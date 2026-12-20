# A1b: `libc_alt` fuer adb, `bau adb --xcc --libc alt` bindet (Plan 59)

Stand 2026-12-09, Branch `us-adb-a1b` (von main b5c3d97).  Vorgaenger `wk_a1.md`, `wk_a2.md`.  Alles *gemessen*, ausser wo *Annahme* steht.

## Ergebnis
* **`bau adb --xcc --libc alt` bindet**: text 18034, data 2276, bss 3092 (Original 21490 / 6264 / 3116; Abbild 20310 B gegen 27754; die Luecke ist `opset`: 3358 B Code, 3984 B Daten, plus 24 B bss, weiter ungeklaert).
* **libc-Bereich gleich dem Original bis auf Relokation**: 1834 B Text (Original 4CC8-53F1, Bau 3F48-466D), 172 Byte in 86 Woertern verschieden, *alle* Relokationsdeltas (Code `0xD80` = Verschiebung durch das fehlende `opset`;
  Daten/BSS-Adressen `0x1D14`, `0x1D22`, `0x1D2C`).  Daten 6BF2-6C69 (118 B) byteweise gleich bis auf das `sbrk`-Wort 6C68 (= `_end`, verschoben).
  Messung: Wortvergleich `adb.raw[4CC8:53F2]` gegen `bau/neu_x.bin[16+3F48:...]` (Skript in der Sitzung, kein Werkzeug).  Die Gliedreihenfolge ist wie im Original, `libc_alt.py bau adb`: 0 Glieder abweichend.
* **c2x-Befund: adb wurde vom ausgelieferten c2 ohne Zusatzregeln gebaut** (wie c1, c2).  `C2_AUS["adb"]` = alle Regeln R1-R133 + R5T (`xcc_einstellung` gibt `-X`, leere Buchstaben).
* Zahlen, `fnvergleich.py tabelle adb`: **73 von 85 Funktionen G, 4837 von 5992 Befehlen gleich (ohne `opset` 4837/5025 = 96,3 %)** -- genau der A2-Stand; der xcc-Bau ohne Buchstaben ist dem Normalbau (`cc -O`) gleich
  (text 18034 / data 2276 / bss 3092 wie `a2b`).  Mit den allgemeinen Buchstaben (`-XpcmzkwWs73tr546eandgoquv`, die Voreinstellung vor A1b) nur **42 von 85 G, 4725 Befehle** (text 18058): die allgemeinen
  c2x-Regeln feuern in adb an Stellen, die das Original nicht hat.

## 1. libc_alt fuer adb
* `libc_alt.py members adb` erzeugt 21 Glieder + `ctime` (22 Zeilen mit `fakcu`), `mutos8000/userspace/libc_alt/adb.members.zusatz` korrigiert zwei Dinge:
  1. **`fakcu` (5154-5156, schwaches `_cleanup`, ein `ret`)** lag am Ende des geratenen `ctime`-Glieds (4CD6-5156).  Ohne eigenes Glied fehlt `__cleanu` im Archiv und `ld` zoege es aus der ausgelieferten libc an andere Stelle.
     Neu im Mechanismus `libc_alt.py zusatz_anwenden`: die Schluessel `von=`/`bis=` verschieben die Gliedgrenzen (`ctime bis=5154`), dazu die `+`-Zeile `fakcu 5154 5156 ... src=S`.
  2. **`_environ` liegt bei 7832** (`crt0` speichert bei `001E` `ld %7832,r7`), nicht bei dem geratenen 783C: `execl`/`execv` (5200, 5214) laden 7832, `quelle` brach mit `direct address 7832 in no member` ab.
     `extern _environ 7832 2`.  Anker `__sibuf`/`__sobuf` entfallen: adb benutzt kein stdio.
* Gliederung: cuexit 4CC8, ctime 4CD6 (`_ctime _localti _gmtime _asctime _dysize`, data 6BF2:6C68, bss 783E:2C), fakcu 5154, setjmp 5156, stty 5196, close, creat, execl, execv, fork (`code=5226`, bss 786A:2),
  ioctl, lseek, open, ptrace, read, sbrk (data 6C68:6C6A), signal (`code=5324`, bss 786C:28), time, wait, write, cerror (bss 7894:2), csv 53D6 (bis 53F1).
* `libc_alt.py bau adb` (Gast, 32 s): `1 members` im Archiv (nur `ctime`, `src=G`) wird gemeldet, 0 Glieder abweichend; das Archiv `mutos8000/userspace/libc_alt/adb/libc_alt.a` enthaelt alle 22 Glieder (`objformat`-Lesen).
* Test: `tests/test_userspace_libc_alt.py::test_zusatz_von_bis_and_adb_members` (reiner Host-Test; die Gasttests dort sind programmunabhaengig).

## 2. c2x
Messung (zwei Gastbauten, beide `bau adb --xcc --libc alt`, danach `vergleich adb --ist neu_x` und `fnvergleich.py tabelle adb`):

| Buchstaben | text | G von 85 | Befehle gleich |
|---|---|---|---|
| alle allgemeinen (Voreinstellung vor A1b) | 18058 | 42 | 4725 |
| keine (`C2_AUS["adb"]`) | 18034 | 73 | 4837 |

Die 12 uebrigen A-Funktionen (`get`, `access`, `command`, `item`, `exform`, `unox`, `getformat`, `error`, `printf`, `printdbl`, `printtrace`, `getreg`) unterscheiden sich in Quellformen
(Stichprobe `error`, `getreg`, `unox`: andere Befehlsfolge fuer Argumente und Schleifen, kein Regelmuster) -- das ist Quellarbeit (A3), keine c2-Frage.  *Annahme:* dass keine der c2x-Regeln einzeln ein Teilstueck verbessert;
nicht je Regel gemessen (nur alle gegen keine); `hostc2.py` wurde nicht benutzt, weil das Ergebnis des Gastbaus schon eindeutig ist.

## 3. `fnvergleich.py tabelle` bereinigt falsche Einsprunge selbst
Neue Funktion `entfalschen(prog)`: ein einzelnes `DW` hinter einem Befehl, gefolgt von einer Marke 2 Byte spaeter (Konstantenwort als Codeziel gelesen), wird als falsches `code`-Eintrag erkannt, aus `neu_x.k` gestrichen,
neu gelistet (Wiederholung bis keine mehr), Ergebnis `neu_x.lst.relist` (das `paths()` ohnehin bevorzugt, solange es neuer ist als `.lst`).  Gemessen: erster Bau 2538 2D00 2E2C 303A 2554 2D20, zweiter Bau 270A 3020 3400 (die `45A6` aus A2 lag im libc-Teil und spielt nicht mehr mit).
`tabelle` ruft sie selbst auf; `as`/`c1` benutzen `tabelle` nicht (nur adb hat `v7zuordnung.txt`), daher keine Regression moeglich; `sizes`/`diff`/`fdiff` unveraendert.
Mehrwortige `DW` (Datenfelder, z.B. in den `opset`-Platzhaltern) und `DW` hinter `DW` werden nicht angefasst.

## Gastbauten
`bau adb --xcc --libc alt`: 2 (483 s mit allen allgemeinen Buchstaben, 401 s ohne), dazu `libc_alt.py bau adb` (32 s).  Der Worktree brauchte `mutos8000/userspace/cc/work`, `mutos8000/userspace/c2/work` und `mutos8000/userspace/adb/work` aus anderen Worktrees (nicht eingecheckt).

## Offen
* Gasttest des gebauten adb (erst nach `opset`).  * `bss` 24 B.  * `adb` in `XCC_GLEICH` erst, wenn Byte-gleich (A5).  * Die 12 A-Funktionen (A3).
