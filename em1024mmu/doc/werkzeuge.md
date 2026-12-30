# EM1024/MMU: Werkzeuge für Rechnung, Simulation und Platine

Stand: 2026-12-26.  Womit die Karte entwickelt und geprüft wird, und was nach einer Änderung in welcher Reihenfolge läuft.
Vertiefung: [`layout_verfahren.md`](layout_verfahren.md) (Platine), [`gal_zeitterme.md`](gal_zeitterme.md) (Terme wegen der Laufzeit), [`takt8.md`](takt8.md) (8 MHz),
Entwurf 53 in a5120emu, `doc/design/53_em1024_netzmodell.md` (Netzmodell).  Jedes Programm beschreibt seine Aufrufe im Kopf der Datei (`--help` oder Quelltext).

## 1. Überblick

```
   em1024mmu.net      gal/*.pld       laufzeiten.json        layout170/*.kicad_pcb
   (Schaltung)        (Gleichungen)   (Datenblattwerte)      (Platine) -> leitungen.json (Längen)
        |                  |                |                          |
        +---------+--------+----------------+-------------+------------+
                  |                         |             |
                  v                         v             v
          Python-Simulation          Laufzeitrechnung   cpp.py -> C++-Netzmodell im Emulator
          (Logik der Karte)          laufzeit.py          |-- gezielte Zyklusfolgen, mit gewürfelten Laufzeiten
                  |                  schlechtester Fall   |-- Schatten: läuft neben der Karte EM mit
                  |                         |             |      schattenboot.py, systemlauf.py
                  +------- gleich.py -------|-------------+
                     beide Modelle gleich   +-- reserven.py --+
                                            Rechnung gegen gemessene Reserven
```

Es gibt genau vier Quellen (obere Zeile).  Alles andere ist daraus erzeugt und wird nicht von Hand geändert: Schaltplan, `.jed`, `leitungen.json`, `em1024_netz.gen.*` und `em1024_zeiten.gen.*` im Emulator.

**Was welche Stufe beweist**

| Stufe | Frage | Grenze |
|---|---|---|
| Python-Simulation, GAL-Tests | Ist die Logik richtig? | keine Zeiten |
| Laufzeitrechnung | Reicht die Zeit auch im schlechtesten Fall des Datenblatts? | nur die eingetragenen Prüfungen und Buszyklen |
| Netzmodell, gezielte Folgen | Verhält sich die ganze Karte mit Laufzeiten richtig, auch bei Zyklen direkt hintereinander? | nur die geschriebenen Folgen |
| Systemläufe | Arbeitet echte Software Zyklus für Zyklus wie auf der Karte `EM`? | Zeiten nur in Fenstern; die Software nutzt 1 MB |
| `analog.py` | Sind Takt- und Strobeleitungen auffällig lang, koppelt viel über? | grobe Schätzung, kein Ersatz für Messen |

Der Nachweis für die Zeiten ist die **Rechnung**.  Die Simulation findet vergessene Wege und Folgen, sie beweist keinen schlechtesten Fall.

## 2. Einrichten

* **mutos8k und a5120emu nebeneinander.**  Der Emulator wird über `K1520EMU` gefunden (Vorgabe `../a5120emu`).  Für eine Änderung an beiden je ein Arbeitsbaum auf einem gleichnamigen Zweig, `K1520EMU` auf den des Emulators.
* **KiCad 10.**  Die Layoutprogramme brauchen Python mit `pcbnew`, dazu numpy, scipy und Pillow; `luecken.py` und `umlegen.py` auch `g++`.  Alles andere kommt mit der Standardbibliothek aus.
  Mit KiCad aus Flatpak (so gelaufen 2026-12-26; scipy und Pillow vorher mit `pip install --target $W/pylib` für dessen Python-Version ablegen):

  ```
  W=$HOME/.cache/em1024                       # Arbeitsordner, muss im Flatpak sichtbar sein; /tmp ist es nicht
  kpy() { flatpak run --filesystem=$HOME/projects --filesystem=$W --env=TMPDIR=$W --env=PYTHONPATH=$W/pylib --command=python3 org.kicad.KiCad "$@"; }
  FPDIR=/app/extensions/Library/Footprints/footprints
  ```
  Die Meldungen `assert`, `image handler` und `swig` von `pcbnew` sind bedeutungslos.
* **Emulator einmal bauen, dann parallel prüfen:** `tools/dev.sh build` in a5120emu.  Danach mit `K1520EMU_NOBUILD=1`, sonst bauen mehrere Läufe gleichzeitig.

## 3. Nach einer Änderung

| Geändert | Schritte |
|---|---|
| Schaltung | 3.1, 3.2, 3.3, 3.4; bei neuen Teilen oder Netzen vorher 3.5 |
| GAL-Gleichung | 3.1, 3.2, 3.3, 3.4; Platine nur bei neuen Pins; Zeitterme in `gal_zeitterme.md` nachtragen |
| Datenblattwert, Takt, Bauteil | `laufzeiten.json` ändern (Quelle und Seite eintragen), dann 3.2 bis 3.4 |
| nur Leiterbahnen | 3.5, dann 3.2 bis 3.4 (die Längen gehen in Rechnung und Netzmodell ein) |

### 3.1 Schaltung und Logik

```
python3 -I tools/em1024/schaltplan.py schreiben          # Schaltplan aus der Netzliste
python3 -I tools/em1024/gal.py bauen --variante voll     # Belegung, Zahl der Terme; ebenso voll4m, em256, z8001, gide, ram
python3 -I -m pytest -q tests/test_em1024mmu_gal.py tests/test_em1024mmu_schaltplan.py tests/test_em1024mmu_zeichnung.py
```

### 3.2 Laufzeitrechnung

```
L=em1024mmu/kicad/layout170/leitungen.json
python3 -I tools/em1024/laufzeit.py --leitungen $L                                  # 1 MB, 4 MHz
python3 -I tools/em1024/laufzeit.py --leitungen $L --tempo 8                        # 8 MHz mit den schnelleren Bauteilen
python3 -I tools/em1024/laufzeit.py --leitungen $L --tempo 8 --variante voll4m      # 4 MB
python3 -I tools/em1024/laufzeit.py --leitungen $L --tempo 8 --variante em256 --ram 128      # oder 512
python3 -I tools/em1024/laufzeit.py --leitungen $L --pfade                          # jeder Weg mit seinen Einzelteilen
```

Reserve = nötiger minus spätester Zeitpunkt; **negativ heißt Fehler**.  Immer mit `--leitungen` rechnen, ohne gilt nur eine Pauschale von 20 pF.
Eine neue Forderung (neues Signal, neuer Buszyklus) braucht eine neue Prüfung in `laufzeit.py`: von selbst findet das Programm nur Wege, keine vergessenen Forderungen.
`tempo.py` rechnet die CPU-Zeiten für einen anderen Takt, `laufzeit.py annahmen` listet die Werte ohne Datenblatt.

### 3.3 Netzmodell

```
export K1520EMU=$HOME/projects/a5120emu
python3 -I tools/em1024/cpp.py                          # Netzmodell neu erzeugen; --pruefen vergleicht nur
python3 -I tools/em1024/gleich.py aufzeichnen $K1520EMU/tests/fixtures/em_netz/reize.txt \
    --nur test_mapper_and_protection,test_fault_word,test_system_cycles_are_mapped,zufall,zufall_em256 --zufall 40
$K1520EMU/tools/dev.sh build
(cd $K1520EMU/build && ctest -j6 -R "EmNetz|em_netz")
python3 -I -m pytest -q tests/test_em1024mmu_netzgleich.py tests/test_em1024mmu_reserven.py tests/test_em1024mmu_laufzeit.py tests/test_em1024mmu_tempo.py
```

* `reize.txt` enthält die Pegel **aller** Netze.  Nach jeder Änderung der Schaltung ist die Aufzeichnung veraltet, und `EmNetzPlatine.GleichWieDiePythonSimulation` schlägt an den neuen Netzen fehl.
  Nur neu aufzeichnen, wenn `test_em1024mmu_netzgleich.py` grün ist: es vergleicht beide Modelle frisch und zeigt, dass wirklich nur die Aufzeichnung alt war.
* `ctest` nach Namen auswählen, nie nach Nummern: ein Neubau verschiebt sie.
* Neue Zyklusfolgen gehören in a5120emu nach `tests/unit/cards/` zu den Tests `EmNetzZeitlauf` und `EmNetzEm256Takt`.
* Findet das Netzmodell überhaupt Fehler?  `gleich.py fehler` (verfälschte Netzlisten), `schattenprobe.py` (dasselbe im Schatten), `reserven.py --sonde --tempo 8` (verlangsamte Bausteine).

### 3.4 Systemläufe

```
nice python3 -I tools/em1024/systemlauf.py $W/lauf1 --mhz 8                                              # MUTOS mit 1 MB, 4 MB, 256 KB
nice python3 -I tools/em1024/systemlauf.py $W/lauf1 --mhz 8 --ohne-mutos --k0 mutos-plus/disks/gebaut/mutos_1216.plus-k0-em1024
python3 -I tools/em1024/schattenboot.py --bis ready --zeit lang,fenster=2000/200000                      # kurzer Einzellauf
```

* Je Lauf entsteht `NAME.erg`, am Ende eine Tabelle.  Richtig ist: `ok`, 0 Abweichungen, 0 Konflikte, 0 verletzte Zeiten.  Ein zweiter Aufruf mit demselben Ordner holt nur Fehlendes nach; für eine geänderte Schaltung einen **neuen Ordner** nehmen.
* Dauer (*gemessen*, 5 Läufe nebeneinander): MUTOS-Boot 22 bis 36 min, eine Gruppe der Arbeitstests 1 bis 3,5 h.  Alle Tests in einem Lauf überschritten 14 000 s und gingen verloren, deshalb die Gruppen.
* Den K0-Kernel baut `tools/plus/gastbau.py --ziel em1024` (`mutos-plus/doc/gastbau.md`); `disks/gebaut/` ist nicht im Repo.  sha256 des verwendeten: `mutos-plus/doc/em1024.md`.
* Angaben für eigene Läufe mit `k1520dbg`: `--em-mhz 8 --em-schatten=bestueckung=voll4m,zufall,saat=7,neu=500,fenster=2000/60000,mhz=8,mreq=1`.
  `fenster=A/B`: von je B Zyklen rechnen A mit Laufzeiten; `neu=N`: alle N Zyklen neu würfeln; `lang`, `kurz`, `ecken`, `zufall`: Wahl der Laufzeiten; `mreq=NS`: kleinster angenommener Abstand von CLK zu `/MREQ`.
  Bei Läufen über CP/A (`tools/plus/cpa_lauf.py`) stehen sie in der Umgebungsvariablen `MUTOS_EMOPT`.

### 3.5 Platine ändern

Neue Teile oder Netze auf der fertig verlegten Platine; mit dieser Kette sind JP401, R303 und R304 dazugekommen.

1. Schaltung ändern (3.1).  In `layout170/anordnung.json` Platz und Drehung der neuen Teile eintragen (`parts`), geänderte Pins unter `pins`.  Den Platz sucht man von Hand in KiCad: neben den Pins, die verbunden werden, liegend, wo wenige Bahnen kreuzen.
2. Ändern, verlegen, Versorgung neu aufbauen, prüfen:

   ```
   A=$PWD/em1024mmu/kicad/layout170
   kpy $PWD/tools/em1024/layout/verlegen.py aendern $A/em1024.kicad_pcb $A/em1024_versorgung.kicad_pcb $A/anordnung.json $FPDIR $W/neu p [--zeit 120] [--sperre 101,47,120,72]
   ```
3. `p-v.kicad_pcb` in KiCad ansehen.  Erst dann übernehmen: `p-b` -> `em1024.kicad_pcb`, `p-v` -> `em1024_versorgung.kicad_pcb`, `p.json` -> `leitungen.json`.
4. `python3 -I -m pytest -q tests/test_em1024mmu_platine.py tests/test_em1024mmu_fertigung.py tests/test_em1024mmu_analog.py tests/test_em1024mmu_bestueckung.py`, dann 3.2 bis 3.4.

Was die Kette tut und worauf es ankommt, steht in [`layout_verfahren.md`](layout_verfahren.md) Abschnitt 3.6.

## 4. Alle Prüfungen auf einmal

Dateien nebeneinander statt nacheinander, höchstens so viele wie der Rechner Kerne frei hat:

```
ls tests/test_em1024mmu_*.py tests/test_quelltext_regeln.py | xargs -P6 -I{} nice python3 -I -m pytest -q -p no:cacheprovider {}
```

## 5. Verzeichnis

**`tools/em1024/`**

| Programm | Aufgabe |
|---|---|
| `netzliste.py` | liest die Schaltung, `zeigen REF` listet Anschlüsse |
| `platine.py` | gemeinsame Angaben für Rechnung und Netzmodell, Bestückungsvarianten |
| `gal.py` | GAL-Assembler und -Simulator, `bauen --variante`, `netze` |
| `schaltplan.py`, `anordnung.py`, `leitweg.py` | KiCad-Schaltplan erzeugen und prüfen; Plätze auf den Blättern; Leitungen darauf |
| `ram4m.py` | Schaltung der 4-MB-RAM-Platine |
| `laufzeit.py`, `tempo.py` | Laufzeitrechnung; CPU-Zeiten je Takt |
| `cpp.py` | erzeugt das Netzmodell für den Emulator |
| `gleich.py` | Python-Simulation gegen Netzmodell, Aufzeichnung, Fehlerprobe |
| `reserven.py` | gerechnete gegen gemessene Reserven |
| `schattenboot.py`, `systemlauf.py` | ein MUTOS-Boot im Schatten; Reihe von Systemläufen |
| `schattenprobe.py` | Fehlerprobe für den Schatten |
| `emtest_lauf.py` | Diagnoseprogramm EMTEST im Emulator |
| `analog.py` | Schätzung zu Reflexion und Übersprechen |
| `bestueckung.py`, `bestueckung.cpp` | Suche nach einer Anordnung, gleichwertige Pins |
| `leiterplatte.py` | unverlegte Platine aus der Anordnung |
| `tausch.py` | getauschte Pins in Schaltung und GAL-Quellen |
| `fertigung.py` | Gerber- und Bohrdaten, ausgeben und prüfen |

**`tools/em1024/layout/`** (Python von KiCad)

| Programm | Aufgabe |
|---|---|
| `verlegen.py` | Ablauf: `platine`, `versorgung`, `aendern`, `pruefen` |
| `einlesen.py` | Ergebnis von Freerouting übernehmen |
| `luecken.py`, `luecken.cpp` | offene Verbindungen schließen, ohne etwas zu verschieben |
| `umlegen.py`, `umlegen.cpp` | ebenso, legt dabei störende Signale um |
| `din.py` | X11, JP110 und JP111 auf eine verlegte Platine setzen (einmal gebraucht, 2026-12-27) |
| `aendern.py` | Einzelschritte für Änderungen: Teile einsetzen, Drahtbrücken, lose Enden, Masse-Durchkontaktierungen, Vergleich zweier Platinen |
| `breiten.py`, `gitter.py`, `draht.py`, `naehen.py`, `sauber.py` | Versorgung: Bahnen verbreitern, +5-V-Gitter, Drahtbrücken, Masseflächen verbinden, Loses entfernen |
| `druck.py` | Bestückungsdruck |
| `abgleich.py`, `messen.py`, `laengen.py` | Platine gegen Schaltung; Spannungsabfall und Kondensatorwege; Leitungslängen |
| `flaechen.py`, `strom.py` | Hilfsmodule: gefüllte Flächen; angenommene Ströme |

`tests/test_em1024mmu_werkzeuge.py` prüft, dass hier kein Programm fehlt.
