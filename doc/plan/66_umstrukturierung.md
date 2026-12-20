# Plan 66: Ein Zweig, zwei Systeme -- Umbau der Verzeichnisstruktur

Stand 2026-12-20.  **U0-U5 auf Zweig `umbau` umgesetzt, U6 (Gastabnahme) und U7 (Umschalten) offen.**  Zahlen sind an `main` `e52da01`
(Tag `vor-umbau-main`) und `mutos-plus` `de71937` (Tag `vor-umbau-plus`) *gemessen*, soweit nicht als *Annahme* gekennzeichnet.

Entscheidungen des Projektinhabers (2026-12-20): `mutos-plus/` nur mit Abweichungen, keine Vollkopien; die plus-Bauskripte holen
Unveraendertes aus `mutos8000/`.  Kein Ordner `projekte/`: neue Vorhaben bekommen einen eigenen Hauptordner (`em1024mmu/`) oder gliedern
sich unter einen bestehenden.  Erzeugbare Dateien gehoeren nicht ins Repository.

## 1. Ziel

* `main` enthaelt beide Systeme nebeneinander: `mutos8000/` (bytegleiche Rekonstruktion) und `mutos-plus/` (Weiterentwicklung).
* Zweige gibt es nur noch fuer einzelne Vorhaben; sie gehen nach `main` zurueck und werden dann geloescht.
* Gemeinsam Genutztes (Werkzeuge, Grundlagendokumente, Fremdquellen) liegt einmal auf der obersten Ebene.
* Eigenstaendige Vorhaben wie die EM1024-MMU bekommen einen eigenen Hauptordner (`em1024mmu/`).

## 2. Ausgangslage

| Messung | Wert | Folge |
|---|---|---|
| Commits seit der gemeinsamen Basis `aed6c13` (2026-12-10) | `main` 72, `mutos-plus` 253 | die Zweige laufen auseinander, obwohl `main` regelmaessig gemergt werden sollte |
| Dateien nur auf `mutos-plus` / nur auf `main` / verschieden | 1339 / 73 / 80 | der groesste Teil von plus ist Zuwachs, keine Aenderung |
| Probe-Merge `main` + `mutos-plus` | 5 Konfliktdateien: `.gitignore`, `doc/README.md`, `chgrp/erg.json`, `chgrp/test/herkunft.txt`, `libc/fltpr.s` | kleiner Aufwand |
| Originalkomponenten, die plus geaendert hat | Kernel sowie `adb as c1 c2 cc dd ed libc sh` | alles andere im Userspace ist in beiden Systemen dasselbe Programm |
| `mutos_io` | plus aendert das Original nicht, es ergaenzt `mutos_io/cpa` | sauber trennbar |
| Skripte mit fest eingetragenen Ordnernamen | 244 von 463 | **Hauptaufwand des Umbaus** |
| Dokumente mit Pfadangaben in den Code | 250 Dateien, 2125 Zeilen | per Skript umschreiben |

Die Branch-Trennung hat also vor allem die gemeinsamen Teile verdoppelt: Korrekturen an Werkzeugen landen auf einer Seite und fehlen auf der anderen.

## 3. Struktur (umgesetzt)

```
README.md  CLAUDE.md  LICENSE  mk  pytest.ini

mutos8000/              das Original; Massstab: Bytegleichheit
  kernel/               c h conf karte abdeckung ... (asm/ref wird erzeugt, nicht eingecheckt)
  mutos_io/             src udos mkern build.py
  userspace/            alle Originalprogramme, libc, libc_alt, include, ergaenzung/yacc
  disks/original/       Originalabbilder und Archive;  disks/gebaut/ (nicht eingecheckt)
  versuche/

mutos-plus/             die Weiterentwicklung; Massstab: Funktionstests (README.md)
  kernel/               c h conf (ganze Komponenten), asm/ (frueher kernel/plus)
  mutos_io/             frueher mutos_io/cpa
  userspace/            NUR geaenderte und neue Programme: adb as c1 c2 cc dd ed libc sh; ergaenzung, libm, kregress, ergaenzung_abnahme
  versuche/  doc/       frueher versuche/plus_*, doc/plus, Plaene 45-51, 53-58, 60-65
  arbeit/  disks/gebaut/  (nicht eingecheckt: Arbeitsordner unveraenderter Komponenten, Bauausgaben)

em1024mmu/              Teilprojekt EM1024 mit MMU: README.md, doc/ (Studie, Schaltung, Bauteile), versuche/ (Spiegeltest)

original/               Fremdquellen
tools/                  ALLE Werkzeuge beider Systeme, auch tools/plus/; dazu pfade.py
tests/                  ALLE Tests; test_plus_* laufen nur fuer plus (conftest.py)
doc/                    gemeinsame Dokumentation und die Plaene 39-44, 52, 59, 66
```

**Abweichung vom Vorschlag:** Werkzeuge und Tests sind nicht auf die Systeme verteilt.  Sie importieren sich gegenseitig ueber
`sys.path`-Ketten (`tools/plus/*` nutzt `tools/userspace/*` und umgekehrt); eine Verteilung haette diese Ketten zerrissen, ohne etwas zu
trennen, was nicht schon `pfade.py` trennt.  Ebenso bleiben die Grundlagendokumente in `doc/` und die Plaene 39-44/52/59 dort.

### Systemwahl und logische Pfade

Die Werkzeuge nennen Dateien weiter mit den Pfaden von vor dem Umbau (*logisch*: `kernel/c/slp.c`, `userspace/dd/dd.c`, `kernel/plus/low.s`,
`mutos_io/cpa/...`, `versuche/plus_seg0/...`, `doc/plus/...`).  `tools/pfade.py` bildet sie je System auf den physischen Ort ab:

* `MUTOS_SYSTEM=mutos8000|plus`; ohne die Variable plus fuer Skripte unter `tools/plus/`, `mutos-plus/`, `em1024mmu/`, sonst mutos8000.
* plus ueberlagert komponentenweise: gibt es `mutos-plus/userspace/dd`, gilt es, sonst `mutos8000/userspace/dd`.  Ueberlagerungswurzeln
  (`userspace`, `userspace/ergaenzung`) listet `pfade.eintraege()`.
* `work*`-Ordner unveraenderter Komponenten liegen unter plus in `mutos-plus/arbeit/`, damit ein plus-Bau keine Originalergebnisse ueberschreibt.
* Gleiche Datei, ein Ort: Der Wechsel von `os.path.join(ROOT, "kernel", ...)` auf `pfade.ort(...)` in 182 Dateien (U2) lief zuerst mit
  der Identitaetsabbildung (`TEILUNG = False`), die Tests blieben gleich; erst U3 schaltete die Abbildung ein.

### Zuordnungsregel

1. Nur ein System benutzt die Datei -> in dessen Ordner.  2. Beide benutzen sie -> oberste Ebene.  3. Im Zweifel dorthin, wo sie gepflegt wird.

**Plannummern bleiben global fortlaufend** (39-66), damit alte Verweise eindeutig sind; 39-44, 52, 59, 66 bleiben in `doc/plan/`,
45-51, 53-58, 60-65 liegen in `mutos-plus/doc/plan/`.

## 4. Kernentscheidung: plus enthaelt nur, was abweicht

Zwei Arten der Trennung sind moeglich; **empfohlen ist die zweite.**

* *Vollkopie:* `mutos-plus/` enthaelt auch die unveraenderten Programme.  Einfach, aber jede Verbesserung am Original muesste wieder von Hand
  uebertragen werden -- dasselbe Problem wie heute mit den Zweigen.
* ***Abweichungen:*** `mutos-plus/` enthaelt nur geaenderte und neue Komponenten; unveraenderte nimmt der plus-Bau lesend aus `mutos8000/`.

Regeln dazu:

* **Einheit ist die ganze Komponente**, nie die einzelne Datei: Wird `dd` geaendert, liegt `dd` vollstaendig in `mutos-plus/userspace/dd`.
  `kernel/` und `libc` sind je eine Komponente.  Damit mischt kein Bau Dateien aus zwei Baeumen innerhalb eines Programms.
* **Der Weg ist einseitig:** plus darf aus `mutos8000/` lesen.  `mutos8000/` verweist nie auf `mutos-plus/`.  Ein Test prueft das.
* **Abzweigen ist ein bewusster Schritt:** Komponente kopieren, eigener Commit, erst danach aendern.  So bleibt
  `git diff --no-index mutos8000/userspace/dd mutos-plus/userspace/dd` die vollstaendige Liste der Abweichungen.  Eine unveraenderte Kopie
  meldet `tests/test_pfade.py`.  (Statt einer Datei `ABGELEITET.md`: alle beim Umbau vorhandenen Abzweigungen stammen von `vor-umbau-main`.)

Die `#ifdef PLUSCFG` im plus-Kernel bleiben beim Umbau unveraendert.  Welche durch die Trennung ueberfluessig werden, ist eine spaetere Aufraeumarbeit.

## 5. Teilprojekt EM1024-MMU

Grenze: **Hardware ins Teilprojekt, Software ins System, Modell in den Emulator.**

| Gegenstand | Ort |
|---|---|
| `mmu_studie.md`, `em1024_schaltung.md`, `em_steuerkarte_bauteile.md`; spaeter GAL-Gleichungen, Schaltplan, Platine, Pruefprogramme | `em1024mmu/doc/` |
| Plan 61 und `em1024.md` (Kernel und `mutos_io` nutzen 1 MB) | `mutos-plus/doc/` |
| `em1024_m0.py` und sein Test | `tools/plus`, `tests` (gemeinsam, siehe Abschnitt 3) |
| `versuche/plus_em1024/spiegel.mac` (Spiegeltest der Karte) | `em1024mmu/versuche/` |
| Emulatormodell (Zweig `em1024-mapper`, Entwurf 52) | bleibt in `a5120emu` |

Jedes Teilprojekt beginnt mit einem `README.md`: Ziel, Stand, Schnittstellen zu den Systemen, offene Punkte.

## 6. Zweige kuenftig

* `main` ist immer pruefbar: `./mk test` gruen.  Commits, die `mutos8000/` aendern, brauchen zusaetzlich den Rundlauf (`--check`) der Komponente.
* Vorhaben auf `feature/<name>`, z. B. `feature/rtc`, `feature/em1024-kernel`.  Kurz halten, mindestens nach jedem abgeschlossenen Arbeitspaket mergen.
* Halbfertiges kommt hinter einen Schalter (wie heute `FDDRV`, `NLP`, `NTTY`), nicht in einen Langzeitzweig.
* Ausgelieferte Staende bekommen ein Tag, z. B. `plus-1.0`.

## 7. Umsetzung

Grundsatz: **Verschieben und Aendern nie im selben Commit.**  Dann erkennt Git die Umbenennungen, und jeder Schritt ist fuer sich pruefbar.

| Schritt | Inhalt | Stand |
|---|---|---|
| **U0** Sichern | Tags `vor-umbau-main`, `vor-umbau-plus` (lokal) | erledigt; Push offen (U7) |
| **U1** Zusammenfuehren | `main` nach `umbau` (= `mutos-plus`) gemergt, 4 Konflikte geloest; die abgezweigten Komponenten exakt auf dem plus-Stand | `0b92040` |
| **U2** Pfade buendeln | `tools/pfade.py`, 250 Stellen in 182 Dateien umgestellt (AST-Skript), Identitaetsabbildung | `378e89b`, Tests wie nach U1 |
| **U3** Verschieben | `git mv` nach Zuordnungstabelle (3269 Umbenennungen), Originalfassungen der abgezweigten Komponenten per `git read-tree` aus `vor-umbau-main`; gemeinsame Werkzeuge, die plus veraendert hatte, arbeiten je System (`hostc2`, `c2gegen`, Tests) | `f1e2083`, `b121056`; Inhaltsvergleich vollstaendig |
| **U4** Erzeugnisse entfernen | Listings, `kernel/asm/ref`, `libc_alt/*/*.s`, `mkern.com` (Abschnitt 7a) | `549b3d2` |
| **U5** Nachziehen | Pfade in 264 Dokumenten (Skript, je System), READMEs, `CLAUDE.md`, Test `test_pfade.py` (Einbahnregel, keine Kopien, Abbildung, Systemvorgabe) | dieser Commit |
| **U6** Abnahme | Gastlaeufe beider Systeme | offen |
| **U7** Umschalten | `main` per fast-forward auf `umbau`; Push; `mutos-plus` und `plan65-*` auf `origin` loeschen (Tags bleiben); Arbeitsbaum `mutos8k-plus` aufloesen | offen, nur nach Rueckfrage |

**Inhaltsvergleich (U3), gemessen:** Ein Skript loest jede Datei der Tags unter `kernel/`, `mutos_io/`, `userspace/`, `disks/`, `versuche/`,
`doc/plus/` mit `pfade.ort(datei, system)` auf und vergleicht die Git-Pruefsumme am Zielort.  `vor-umbau-main`: 2478 Dateien, 2467 gleich;
`vor-umbau-plus`: 3205 Dateien, 3189 gleich.  Die Abweichungen sind ausschliesslich die Wurzelberechnung der verschobenen Skripte
(`mutos_io/*/build.py`, `ladediskette.py`, `pruefen.py`, `versuche/*/lauf.sh`, `vorbereiten.sh`, `versuche/plus_seg0/*`, `plus_cpa/itest.py`,
`plus_sonden/sonde_p1_2.py`).  Die Verschiebung ist damit ohne Gastlauf belegt.

### 7a. Nicht mehr eingecheckt (U4)

Wiedererzeugung *gemessen* in einer Kopie von `vor-umbau-main`:

| Erzeugnis | Erzeuger | Ergebnis |
|---|---|---|
| `userspace/NAME/NAME.lst .namen .strings` (63 Programme) | `pipeline.py karte NAME` (nach `work/`) | 46 von 55 geprueften bitgleich; der Rest unterscheidet sich nur in Namensheuristik und Marken (`ar login ls ncheck passwd stty`) |
| `kernel/asm/ref/*.s` (29) | `tools/kernel/linkbau.py --nur-quelle --schreibe-s` | 27 gleich, `mbx.s`/`tty.s` nur in Markennamen (Karte neuer) |
| `userspace/libc_alt/*/*.s` (1490) | `libc_alt.py quelle NAME`, bei Bedarf `libc_alt.quellen_sicherstellen` (aus `w9c`, `wk_w8`) | bitgleich bis auf `mount/data.s` (ein Datenwort) und `pr/fread.s`, `pr/fwrite.s`, `who/getgrgid.s` (nicht erzeugt); diese vier werden fuer Rundlaeufe ueber `k.txt` beigestellt (*offen*, siehe U6) |
| `mutos_io/mkern/build/mkern.com` | `mutos_io/mkern/build.py` | gleich `mkern.bin` |

Eingecheckt bleiben Eingaben und Bezugswerte: `k.txt`, `*.members`, `libc_alt.a` (Gastbau), Originalabbilder, `fertig/*.bin` der Ergaenzungen.

**Abnahme (U6):**
* MUTOS 8000: Rundlaeufe der Komponenten, `mutos_io --check`, Kernelbau mit Boot, Diskettenbau.
* MUTOS-plus: Gastbau muss wieder den Standardkernel `plus-l4kopt` ergeben (35 328 B, sha256 `6e38118d...`); danach `kregress` Stufe 3 und die
  CP/A-Suite (zuletzt 223 Tests in 2:47 h).  Weicht der Kernel schon nach U1 ab, weil der Merge Quellen aendert, gilt der nach U1 gebaute Stand als Referenz.

### Risiken

* **Nicht eingecheckte Dateien im Arbeitsbaum `mutos8k-plus`:** `work/` (258 MB) und `disks/gebaut/` (17 MB, darunter die Referenzkernel fuer die
  Gegenproben).  Vor U7 sichten und umziehen; beim Aufloesen des Arbeitsbaums gingen sie verloren.
* **Feste Pfade ausserhalb der Skripte:** `tests/data/fltused/fpprobe.py` nennt `/home/olliy/projects/mutos8k-plus`; die Variablen
  `K1520_PLUS_KERNEL*` in `naechste_schritte.md` ebenso.
* **Verweise im Emulator:** `a5120emu` nennt `mutos8k` in `CLAUDE.md` und Dokumenten.  Sein Diskettenbau ist laut `CLAUDE.md` dort unabhaengig.  Texte in U4 nachziehen.
* **Historie:** Fuer verschobene Dateien `git log --follow`; fuer die doppelt vorhandenen Komponenten helfen die beiden Tags.
* **Parallele Arbeit:** von U1 bis U7 keine anderen Aenderungen, sonst muss die Zuordnung nachgefuehrt werden.

Bis U7 bleiben `main` und die Tags unberuehrt; der Umbau laesst sich jederzeit verwerfen.

## 8. Zeitpunkt

**Jetzt, vor Plan 65 L5.**  L4 ist abgenommen, es laeuft kein offenes Paket.  Die naechsten Vorhaben (RTC, GIDE, EM1024) aendern Kernel, `mutos_io` und
Userspace breit und wuerden den Umbau mit jedem Paket teurer machen.

## 9. Entschieden

1. `mutos-plus/` nur mit Abweichungen (2026-12-20).
2. Ordner `mutos8000/`, `mutos-plus/`, `em1024mmu/`; kein `projekte/`.
3. Umbau vor Plan 65 L5.
