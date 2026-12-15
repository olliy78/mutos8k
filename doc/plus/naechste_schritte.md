# `mutos-plus`: Stand und naechste Schritte (Uebergabe, 2026-12-15)

Einstieg fuer eine neue Sitzung.  Alles nur im Emulator gemessen, **nichts an echter Hardware**.

## 1. Erledigt (Branch `mutos-plus`, gepusht bis `38af273`)

| Paket | Inhalt | Doku |
|---|---|---|
| Plan 54 K1-K8 | `M8KBOOT`/`M8KCFG` (Patch-Block), Einheiten, Autostart, Drucker/tty1, EM-Tabelle EB80H, eingebettetes Abbild, Formate, Wurzel auf WEGA-Format, Wurzelpruefung | `doc/plus/m8kcfg_bedienung.md`, `cpa.md` §5-§14 |
| Plan 58 | 8"-Variante `acht` (A: MF3200 FM, B:/C: K5601, GIDE bleibt) | `cpa.md` §15 |
| Plan 54c K9 | Diskettentypen 1 (26x128x77), 2 (8x512x77), 3 (WEGA 9x512x160); Kennzeichenkette `MUTOS-PLUS 1.0 2` bei 023EH; Typ 2 am Original-Kernel; Bootmeldung; `uname` | `cpa.md` §16/§17, Plan 54c |
| Plan 57 | Formatieren unter MUTOS (`format`, Typ 1/2/3, MFM und FM) | `doc/plus/formatieren.md`, `cpa.md` §18 |
| Plan 54d | Ursache des BSS-Lage-Problems: `wakeup()` (V7-Fehler, F8 auf `main`), Fix unter `-DPLUSCFG` | `gastbau.md` §17, Plan 54d |

Letzte Messwerte: volle Suite `tests/test_plus_cpa*.py` und Selbstbau-Fixpunkt gruen mit dem Kernel `disks/gebaut/mutos_1216.plus-54d` (nicht eingecheckt, per `gastbau.py bauen` neu zu erzeugen).  Schnelltest `test_mutos8000_werkzeuge.py::test_bau_alle_kennt_genau_die_fertigen_disketten` scheitert (Referenzsatz des Emulatorprojekts hat eine Zusatzdatei), gehoert nicht zu unserer Arbeit.

## 2. Naechste Schritte (Stand 2026-12-15)

Massgeblich sind die Stand-Tabellen der Plaene; hier nur Reihenfolge und Zusammenhang.

**Erledigt seit 2026-12-11:** Plan 60 R0-R7; Plan 53 B0, B1, B2 und B2a Schritte 1+2; Plan 62 O0/O1; Plan 61 M0 und **M0b** (Reserve 5210 B, Referenzkernel
`disks/gebaut/mutos_1216.plus-m0b`); Plan 63 (`fltused`/`ffltpr`, `printf`-Programme -1364 B Text); Plan 64 S1-S4 und U1.

**Reihenfolge:**
1. **Plan 64 U2-U6: Gleitkomma** per Emulation im Kernel (alles Assembler, <= 2 KB, vor dem Plattencache), danach `libm` mit behobenem `modf`.
2. **Plan 53 B2a Schritt 3:** 21 ungepruefte Speicheranforderungen in den Programmen (`doc/plus/speichermangel.md`).
3. **Zwei `c1`-Fehler** (`doc/plus/fltused.md` §7): `i = (a == b)` mit `double`, `float`-Anfangswerte.
4. **Plan 61 M1** (Messrahmen), dann **Plan 62 O2-O5** (Groesse), dann **Plan 61 M2-M10** (EM1024, Zusatzpuffer, Plattencache), dann **Plan 62 O6-O8**.

Noch nicht auf den Disketten: neue `libc.a` (`sbrk`, `ffltpr`) und neuer `c1` (Plan 53 B6; `libc.a` zuerst, sonst `Undefined: fltused`).
Offene Reste aus Plan 60: ninode-Ursache, F7 sichtbar machen, HALT bei 8 swl-Kindern Typ 1 am Original gegenpruefen.  Offene Entscheidung: Plan 61 §5.4.

**Weitere Plaene** (danach oder dazwischen):
* Plan 53 B3/B4 (Fehlersuche durch Variation) parallel zum Kernelstrang; B5/B6 nach Plan 62 O4/O6.
* **Checkliste fuer die echte Hardware** (klein): Lade-ROM `UL4` und FM-Diskette 8" (Plan 58), Luecken/Verschraenkung beim Formatieren, FM Typ 2, tty1-Baudrate
  (Bruecke W1:7 der K8025), Drucker, `MUTOS.SYS`-Groesse, Zeitverhalten beim leeren Laufwerk.  Ablage: `doc/plus/hardware_pruefliste.md`.  (EM1024 gibt es nicht als Hardware.)
* **Plan 50: Uhr (RTC 72421)** -- Detailplan, dann Agent; braucht Plan 60 (Regression) und die Speicherreserve (Plan 61 M0b).
* **Plan 51: Festplatte (GIDE), Typ 4** -- Grobplan; Entscheidungen des Projektinhabers einholen.
* **Auslieferungsstand:** vollstaendiger Diskettensatz als eigener Plan; **erst danach** Emulatorprojekt aktualisieren (Entscheidung 2026-12-09).
* Plan 55 (`man`): unabhaengig.  Plan 56 (V7 vollstaendig): `awk`, `random`, `units`, `bas` brauchen Plan 64.

## 3. Kleinkram

* `cpa.md` §10-§13 sprechen noch von "Format 0/1" (= Typ 1/3, Uebersetzung am Anfang von §16); Messtexte nicht verfaelschen.
* Luecken beim Formatieren (`format`): aus `FORM.M` ableiten statt schaetzen; Vergleich Sektor fuer Sektor nur fuer Spur 0 gemacht.
* Grenzen aus Plan 54a: `dcheck`/`mkfs`/`fsck`/`ncheck` (siehe `cpa.md` §12.3), fremde Disketten mit gleicher Geometrie nicht unterscheidbar, Rohzugriff/Wechsel unter eingehaengtem Dateisystem ungeschuetzt.
* Optional `main`: `doc/system/befund.md` Satz zu D586..EC00 ergaenzen.

## 4. Arbeitsweise (gilt weiter)

* Sonnet-5.5-Agenten je Paket, seit 2026-12-15 auch mehrere zugleich (getrennte Dateien, Commit nur mit eigenen Pfaden), ich pruefe vor dem naechsten; fuer Ursachensuche Opus 5.5 (so wurde Plan 54d geloest).  Agenten bei Rate-Limit mit SendMessage fortsetzen, nicht neu starten.
* Kein Push ohne Auftrag; `mutos-plus` nie nach `main` mergen, `main` darf nach `mutos-plus`.  Aenderungen am Original/`main` nur ueber einen eigenen temporaeren Worktree (der Haupt-Checkout `/home/olliy/projects/mutos8k` gehoert einer anderen Sitzung).
* Nicht `git add -A`, kein stash/reset, nur eigene Pfade committen; keine ganzen `/tmp/pytest-of-*`-Verzeichnisse loeschen; nach Gastlaeufen nur eigene Dateien entfernen (die Platte war schon einmal voll).
* Kernelstaende (Plan 60 §4, `doc/plus/kregress.md`): nach jeder Kernelaenderung **Stufe 1** (`tools/plus/kregress.py lauf --stufe 1 --kernel DATEI --referenz plus --arbeit DIR`, ~3 Min.), vor dem Commit eines Kernelstands **Stufe 2** (`--stufe 2`, ~8 Min.), vor Merge/Auslieferung **Stufe 3** (Fixpunkt, Lagevariation, Last; Plan 60 R6).  **Stufe 0** (ohne Gast: `pytest -m "not gast"`, `build.py --check`, Rundlauf ohne `-DPLUSCFG`, BSS-Ende) bleibt immer.  Ersetzt die fruehere Aufzaehlung Swap-Lasttest/Rundlauf/Fixpunkt/`build.py --check`.
* Platz in `mutoscpa`: Segment 9000H 45 B, 9400H 63 B frei, Lader-Code 14 B; Formatsegment B936H im Stackbereich (Stack 2486 B).
