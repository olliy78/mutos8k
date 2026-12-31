# EM1024 mit MMU

Teilprojekt: eine Speicherkarte EM1024 (1 MB) mit Speicherverwaltung für die A5120.16.  Die Hardware selbst emuliert
das Emulatorprojekt k1520emu; hier liegen Studie, Schaltung, Bauteilliste und die Versuche im Gast.

* [`doc/konzept_v2.md`](doc/konzept_v2.md) -- **aktueller Stand**: Bestückungsvarianten, Diagnose, GAL-Aufteilung, Inbetriebnahme
* [`doc/offen.md`](doc/offen.md) -- **Stand und offene Punkte, Einstieg für die weitere Arbeit**
* [`doc/werkzeuge.md`](doc/werkzeuge.md) -- **Werkzeuge**: Rechnung, Simulation und Platine, was nach einer Änderung in welcher Reihenfolge läuft
* [`doc/segsel_systemdaten.md`](doc/segsel_systemdaten.md) -- **Auftrag, umgesetzt 2026-12-24**: SEGSEL bildet auch die Datenzugriffe des Systembetriebs ab (für Plan 68 von MUTOS-plus)
* [`doc/em256.md`](doc/em256.md) -- **Bauanleitung EM256**: dieselbe Platine ohne MMU mit 256 KB, Drahtbrücken, Lötbrücke JP301, GAL-Programme
* [`doc/ram4m.md`](doc/ram4m.md) -- **4 MB**: kleine RAM-Platine in den Fassungen von U302/U303, GAL-Fassung `voll4m` (Entwurf, nicht gebaut)
* [`doc/takt8.md`](doc/takt8.md) -- **7,37 und 8 MHz** auf der 16-Bit-Seite: andere Teile, JP401, Reserven, Simulationsläufe
* [`doc/einbau_a5120.md`](doc/einbau_a5120.md) -- **Einbau in den A5120**: Kartenplatz, Interruptkette, Rückverdrahtung
* [`doc/einbau_k8915.md`](doc/einbau_k8915.md) -- **Machbarkeit im K8915**: Ports B8H, Brücken, Speicherfenster über A8H, offene Software
* [`doc/gal_zeitterme.md`](doc/gal_zeitterme.md) -- GAL-Terme `[Z1]` bis `[Z11]`, die nur wegen des Zeitverhaltens da sind
* [`doc/busstecker_alternative.md`](doc/busstecker_alternative.md) -- X11 (DIN 41612 C) statt der EFS-Stecker, Betrieb am 8-Bit-Bus mit 4 MHz
* [`doc/bestellung.md`](doc/bestellung.md) -- Bestelllisten für drei Karten
* [`doc/stueckliste.md`](doc/stueckliste.md) -- Stückliste je Bestückungsblock
* [`doc/bom.md`](doc/bom.md) -- Bauteile mit Preisen und Lieferanten
* `gal/*.pld` -- Quellen der acht GALs (GALasm-Format; MODE in zwei Fassungen); `python3 -I tools/em1024/gal.py bauen --variante voll|voll4m|z8001|em256|gide|ram` erzeugt die `.jed` nach `gal/jed/VARIANTE/`, Prüfung `tests/test_em1024mmu_gal.py`
* `schaltung/em1024mmu.net` -- **die Schaltung**: Netzliste im KiCad-Format, hier wird geändert; `schaltung/anordnung.json` -- Plätze der Bausteine im Schaltplan
* [`kicad/`](kicad/README.md) -- Schaltplan (KiCad 10), daraus erzeugt von `tools/em1024/schaltplan.py`, Prüfung `tests/test_em1024mmu_schaltplan.py`, `tests/test_em1024mmu_zeichnung.py`
* [`kicad/layout170/`](kicad/layout170/README.md) -- die Platine 215 x 170 mm; [`doc/layout_verfahren.md`](doc/layout_verfahren.md) -- Werkzeuge und Verfahren vom Schaltplan zur Platine
* `fertigung/em1024mmu_gerber.zip` -- Gerber- und Bohrdaten der Platine, Stand 2026-12-29; nach jeder Änderung der Platine mit `tools/em1024/fertigung.py export` neu erzeugen und hierher kopieren
* [`doc/mmu_studie.md`](doc/mmu_studie.md) -- Studie
* [`doc/em1024_schaltung.md`](doc/em1024_schaltung.md) -- Schaltung
* [`doc/em_steuerkarte_bauteile.md`](doc/em_steuerkarte_bauteile.md) -- Bauteile der Steuerkarte
* [`doc/emtest.md`](doc/emtest.md) -- **EMTEST**, Diagnoseprogramm unter CP/A für Aufbau und Abnahme der Karte, bevor MUTOS darauf bootet:
  `EMTEST [RAM|GIDE|Z8001|EM256|VOLL] [1..10|A|D|E|S n] [/N] [/S]` (ohne Angaben Menü); Stufen nach `konzept_v2.md` 3.3, `S n` =
  Einzelschritt mit `mode_diag`.  Bau `emtest/build.py [--check]`, Lauf im Emulator `tools/em1024/emtest_lauf.py`,
  Prüfung `tests/test_em1024mmu_emtest.py`
* `versuche/` -- Gastversuche (logisch `versuche/plus_em1024`, Werkzeug `tools/plus/em1024_m0.py`)

Die Nutzung der EM1024 durch den Kernel (Plan 61) gehört zu MUTOS-plus: [`../mutos-plus/doc/em1024.md`](../mutos-plus/doc/em1024.md).
