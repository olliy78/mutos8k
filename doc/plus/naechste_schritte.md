# `mutos-plus`: Stand und naechste Schritte (Uebergabe, 2026-12-11)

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

## 2. Naechste Schritte (Empfehlung, in dieser Reihenfolge)

0. **Plan 60: Regressionstests fuer den Kernel** (Auftrag 2026-12-11) -- vor weiteren Kernelaenderungen; ab R4 fuer Plan 50 nutzbar.
0. **Plan 62: optimierter Kernelbau (Groesse/Geschwindigkeit)** (Auftrag 2026-12-11) -- nach Plan 60; Einordnung zwischen Plan 61 in Plan 62 §7.
0. **Plan 61: 1 MB Hauptspeicher (EM1024)** (Auftrag 2026-12-11) -- nach Plan 60 R4 (entschieden 2026-12-11); Speichergroesse erkennt der Kernel selbst.  Vorher Speicherreserve (M0b): heute nur 442 B fuer Kernelwachstum, `doc/plus/speicher_seg0.md`.
1. **Checkliste fuer die echte Hardware** (klein): alle Annahmen sammeln, die nur an der Maschine zu pruefen sind: Lade-ROM `UL4` startet die FM-Diskette im 8"-Laufwerk (Systemspuren aus `CPABCGEN`, Plan 58), Luecken und Verschraenkung beim Formatieren (`format`, geschaetzte Werte), FM Typ 2, tty1-Baudrate (Bruecke W1:7 der K8025), Drucker, `MUTOS.SYS`-Groesse, Zeitverhalten (kein Zeitlimit beim leeren Laufwerk).  Ablage: `doc/plus/hardware_pruefliste.md`.
2. **Plan 50: Echtzeituhr (RTC 72421)** -- Grobplan vorhanden, Plan 48 ist Voraussetzung und erledigt.  Erst Detailplan (wie K6/54a), dann Sonnet-Agent.
3. **Plan 51: Festplatte (GIDE), Typ 4** -- Grobplan; vorher ausarbeiten: Dateisystem-/Swap-Aufteilung je Typ (fest, wie 1-3), Treiber in `mutoscpa` (Platz!), `M8KCFG`, `format`; Entscheidungen des Projektinhabers einholen.
4. **Auslieferungsstand:** vollstaendiger Diskettensatz (Boot 4-Floppy und 8", Wurzel, Datentraeger mit `format`/`uname`, Anleitung) als eigener Plan; **erst danach** Emulatorprojekt (`a5120emu`, `tools/mutos8000/bau_cpa.py`, neues Archiv, Testliste) aktualisieren (Entscheidung 2026-12-09).
5. Plan 53 (Fehlerbereinigung, bewusster Einsatz der Optimierer mit Profilen; Neufassung 2026-12-11; B0/B1 direkt nach Plan 60), Plan 55 (`man`), Plan 56 (V7 vollstaendig): unabhaengig von der Hardware; Plan 53 ist seit F8 wichtiger (weitere latente Fehler im Kernel moeglich).

## 3. Kleinkram

* `kernel/plus/daten.c`: `fdpad[184]` hat keinen technischen Zweck mehr (haelt nur die fruehere Haengelage als Waechter); Entfernen eingeplant in Plan 61 M0b.
* `cpa.md` §10-§13 sprechen noch von "Format 0/1" (= Typ 1/3, Uebersetzung am Anfang von §16); Messtexte nicht verfaelschen.
* Luecken beim Formatieren (`format`): aus `FORM.M` ableiten statt schaetzen; Vergleich Sektor fuer Sektor nur fuer Spur 0 gemacht.
* Grenzen aus Plan 54a: `dcheck`/`mkfs`/`fsck`/`ncheck` (siehe `cpa.md` §12.3), fremde Disketten mit gleicher Geometrie nicht unterscheidbar, Rohzugriff/Wechsel unter eingehaengtem Dateisystem ungeschuetzt.
* Optional `main`: `doc/system/befund.md` Satz zu D586..EC00 ergaenzen.

## 4. Arbeitsweise (gilt weiter)

* Eine Sonnet-5.5-Agentin/ein Agent je Paket, ich pruefe vor dem naechsten; fuer Ursachensuche Opus 5.5 (so wurde Plan 54d geloest).  Agenten bei Rate-Limit mit SendMessage fortsetzen, nicht neu starten.
* Kein Push ohne Auftrag; `mutos-plus` nie nach `main` mergen, `main` darf nach `mutos-plus`.  Aenderungen am Original/`main` nur ueber einen eigenen temporaeren Worktree (der Haupt-Checkout `/home/olliy/projects/mutos8k` gehoert einer anderen Sitzung).
* Nicht `git add -A`, kein stash/reset, nur eigene Pfade committen; keine ganzen `/tmp/pytest-of-*`-Verzeichnisse loeschen; nach Gastlaeufen nur eigene Dateien entfernen (die Platte war schon einmal voll).
* Kernelstaende: nach jeder Kerneländerung Swap-Lasttest (`test_plus_cpa_k65.py`), Rundlauf ohne `-DPLUSCFG` bytegleich, Selbstbau-Fixpunkt, `python3 -I mutos_io/cpa/build.py --check`.
* Platz in `mutoscpa`: Segment 9000H 45 B, 9400H 63 B frei, Lader-Code 14 B; Formatsegment B936H im Stackbereich (Stack 2486 B).
