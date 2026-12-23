# Plan 67: Bau und Tests von MUTOS-plus auf der Festplatte

Stand 2026-12-23: **H1 bis H3 erledigt** (§6), offen H4 und H5.  Auftrag des Projektinhabers 2026-12-22: gleich nach dem Merge von `plus-rtc-gide`, vor Plan 65 L5/L6 und Plan 61.  Setzt Plan 51 P5/P6 voraus.

## 1. Anlass

* Der Gastbau des Kernels (`tools/plus/gastbau.py`) braucht drei Quelldisketten (`mk1`, `mk2`, `Makefile`) mit Wechsel im Lauf; zwei waren mit 449 von 450 Bloecken voll (Plan 51 P5).
* Auf der Plattenwurzel sind 10 950 Bloecke frei, auf `/usr2` 15 355 (Plan 51 §7): Quellen, Objekte und `/tmp` passen zusammen darauf.
* Jeder Bau prueft nebenbei Plattenweg und Swap.

## 2. Was auf Disketten bleibt

* **`mutos8000/` vollstaendig:** der Original-Kernel kennt keine Platte.  `tools/userspace/pipeline.py` und `uspace.gast_bauen` dienen beiden Systemen, der Diskettenweg bleibt darin erhalten.
* **Tests, deren Gegenstand die Diskette ist:** Typen 1 bis 3, `format`, Wechsel, Wurzel und Swap auf Diskette.  Die echte Maschine hat keine GIDE.
* **Ein Kernelbau ueber Disketten vor jedem Merge**, byteweise verglichen: sonst baut und prueft sich der Plattenweg nur selbst.

## 3. Arbeitspakete

| AP | Inhalt | Abnahme |
|----|--------|---------|
| H1 | Gastlauf auf der Platte: Dateien vom Host in ein Plattenabbild, Befehle, Ergebnisse zurueck (Gegenstueck zu `gastlauf.lauf`; Vorlage: Klasse `Lauf` in `tests/test_plus_gide_wurzel.py`) | Probe wie `gastlauf.probe`; ein Fehler im Gast bricht den Lauf mit Meldung ab |
| H2 | `gastbau.py bauen` wahlweise auf der Platte, **ein** Makefile, kein Wechsel; dieselben Werkzeuge (`cc`, `c2xkopt`, `vmake`) wie beim Diskettenbau | Kernel **bytegleich** zum Diskettenbau, Fixpunkt; Dauer beider Wege gemessen (Maschinenzeit und Wanduhr, Rechner sonst ruhig) |
| H3 | Entscheidung nach den Messwerten: Platte als Vorgabe von `gastbau.py`, Disketten als Schalter; Diskettenbau als Pflicht vor dem Merge in `kregress.md` und `CLAUDE.md` | `test_plus_selbstbau.py` fuer beide Wege gruen |
| H4 | Programmbau fuer plus (`pipeline.py`, `erg.py`) wahlweise auf der Platte | Stichprobe (`date`, `mkfs`, `ncheck`, ein mehrteiliges Programm) bytegleich zum Diskettenbau |
| H5 | Tests durchsehen: Liste "Diskette ist Gegenstand" / "nur Transport"; nur die zweite Gruppe umstellen, neue Tests gleich auf der Platte | Liste in diesem Plan; umgestellte Tests gruen, jeder mit seiner Gegenprobe |

## 4. Offene Fragen (Stand vor H1/H2; beantwortet in §6)

* **Geschwindigkeit:** unbekannt.  Gemessen ist nur die Platte allein: rund 69 ms je einzeln geschriebenem und 64 ms je gelesenem Block (Plan 51 §5).
* **Speicher und Startzeit bei parallelen Laeufen:** ein Abbild ist entpackt 256 MB gross, der Host packt es je Lauf aus und ein.
* **Henne und Ei:** der Plattenbau braucht einen lauffaehigen plus-Kernel mit Faehigkeit 4.  Festzulegen ist, welcher gepruefte Stand als Baukernel dient (*Vorschlag:* der zuletzt gemergte, nie der gerade gebaute).
* **Datum:** Quellen 1987, Gastdatum 1987, RTC beim Bau aus (sonst baut `make` immer oder nie neu).

## 5. Abbruchkriterium

Ist der Plattenbau deutlich langsamer oder nicht bytegleich herzustellen, bleibt der Diskettenbau Vorgabe und die Platte ein Schalter fuer grosse Vorhaben; H4/H5 entfallen dann.

## 6. Ergebnis H1 bis H3 (2026-12-23)

Einzelheiten und Messwerte: `mutos-plus/doc/gastbau.md` §20.

* **H1/H2:** `tools/plus/hdrun.py`, `gastbau.bauen_platte`.  Kernel bytegleich zum Diskettenbau, auch verschoben (`f8lage`); Fixpunkt ja.
* **H3:** die Platte ist Vorgabe (Entscheidung des Projektinhabers 2026-12-23), `--diskette` der Schalter.  Kein Abbruch nach §5: rund 10 % weniger Wanduhr, ein Drittel der Maschinenzeit.
* **Baukernel:** der zuletzt gemergte (`plus-p5`).
* **Datum:** im Gast 1987 ohne RTC, Quellen 1987, das Abbild entsteht je Lauf neu; `make` baut also immer alles.
