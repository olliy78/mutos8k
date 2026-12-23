# Plan 67: Bau und Tests von MUTOS-plus auf der Festplatte

Stand 2026-12-23: **erledigt**: H1 bis H4 umgesetzt (§6, §7), H5 mit begruendeter Entscheidung abgeschlossen (§8).  Auftrag des Projektinhabers 2026-12-22: gleich nach dem Merge von `plus-rtc-gide`, vor Plan 65 L5/L6 und Plan 61.  Setzt Plan 51 P5/P6 voraus.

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

## 7. Ergebnis H4: Programmbau (2026-12-23)

* **Aufruf** (nur `MUTOS_SYSTEM=plus`): `pipeline.py bau|alles NAME[,NAME] --hd`, `erg.py bau|alles NAME... --hd`.  Alle genannten Programme entstehen in **einer** Sitzung
  (`uspace.hd_bauen`); ein Compilerfehler betrifft nur sein Programm (`bin` None, Text in `err`), ein Haenger bricht den Lauf ab.  `uspace.bau_plan` erzeugt die Befehle fuer beide Wege.
* **Bytegleich zur Diskette** (*gemessen*, `work/p67h4/`): `date`, `mkfs`, `ncheck`, `sh` (20 Module), `ed`, `date` mit `--xcc --libc alt`, `sed`, `grep`.
* **Dauer derselben acht Programme** (*gemessen*, je ein Lauf, ruhiger Rechner):

| Weg | Wanduhr | Maschinenzeit |
|-----|---------|---------------|
| Diskette, 8 Sitzungen nacheinander | 1 145 s | 10 409 s |
| Platte, 1 Sitzung | 785 s | 3 886 s |

* **Vorgabe bleibt die Diskette:** Diskettensitzungen laufen parallel (`sh` allein 592 s, *Annahme*: die Stichprobe also rund 600 s), und ein kleines Programm ist auf Diskette
  schneller (`date` 36 s).  `--hd` lohnt fuer Serien und fuer Quellen, die nicht auf eine Diskette passen.
* **Nicht getestet auf der Platte:** `--c2emu`, `--asm`, `--xcc` bei mehrteiligen Programmen, `USERSPACE_KEEPS`.  Tests: `tests/test_plus_hdbau.py`.

## 8. Ergebnis H5: Tests durchgesehen, keiner umgestellt (2026-12-23)

**Grund:** jeder Plattenlauf baut ein Abbild; die kleinste Probe braucht 68 s (53 s Vorbereitung, 15 s Lauf, `work/p67/probe.log`), ein ganzer Diskettenbau von `date` 36 s.
Eine Umstellung kurzer Laeufe macht sie langsamer, ohne mehr zu pruefen.

| Gruppe | Tests | Weg |
|--------|-------|-----|
| Diskette ist Gegenstand | `test_plus_cpa_*`, `test_plus_kregress`, `test_plus_schalter`, `test_plus_rtc_{io,kern}`, `test_plus_em1024_m0`, `test_plus_kopt_profil` (eigene Ladediskette) | Diskette |
| Platte ist Gegenstand | `test_plus_gide*`, `test_plus_hdrun`, `test_plus_hdbau` | Platte |
| Diskette nur Transport, mit Wechsel | Kernelbau: `test_plus_selbstbau`, BAU und LAGE in `kregress.py` | Platte seit H3 |
| Diskette nur Transport, kurze Laeufe ohne Wechsel | `test_plus_{basisbau_libc,sbrk,rtc_date,libm,ecvt,c1shift,speichertest,ffltpr,fpanw,laufprobe,fptest}` | bleibt Diskette |

**Regel fuer neue Tests:** auf die Platte (`hdrun.lauf`, `--hd`), wenn die Dateien nicht auf eine Diskette passen, ein Wechsel noetig waere oder viele Schritte in eine Sitzung passen; sonst Diskette.
