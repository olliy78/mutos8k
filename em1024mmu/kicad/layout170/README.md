# Platine 215 x 170 mm (2026-12-23)

Aktueller Stand des Layouts, **noch kein Fertigungsstand**.

* `anordnung.json`: Ergebnis der Suche (`tools/em1024/bestueckung.py suche`): Lage und Drehung aller Teile, getauschte Pins.
* `em1024.kicad_pcb`: daraus mit `tools/em1024/leiterplatte.py` erzeugt und mit Freerouting 2.6.0 verlegt.  Masse wurde wie ein Signal verlegt, 0,6 mm breit; die
  Masseflächen sind ungefüllt gespeichert (in KiCad mit `B` füllen).
* `em1024_versorgung.kicad_pcb`: **damit weiterarbeiten.**  Dieselbe Platine mit nachbearbeiteter Versorgung: Bahnen verbreitert (bis 2 mm), +5 V mit drei Querverbindungen
  zum Gitter geschlossen, 949 zusätzliche Massedurchkontaktierungen, Drahtbrücken W401 bis W403, Flächen gefüllt.  Skripte: `tools/em1024/layout/`.

*Gemessen* (KiCad-Regelprüfung von `em1024_versorgung.kicad_pcb`): 0 offene Verbindungen, keine Abstandsfehler, 1479 Durchkontaktierungen, 17 Pins mit zu wenigen Stegen
zur Massefläche.

*Gerechnet* (Kupfer 35 µm; **Ströme angenommen**, nicht aus Datenblättern: U8001 300 mA, GAL je 90 mA, PIO 100 mA, RAM je 50 mA, übrige ICs je 10 mA, Laufwerk 500 mA):
größter Abfall auf der Karte 106 mV auf +5 V (2,2 A) und 18 mV auf Masse (1,7 A, ohne Laufwerk).  Stecker, Rückwand und Netzteil kommen dazu.

**Drahtbrücke W401:** isolierter Draht 0,5 mm², 19 mm, auf der Lötseite, von Pin 11 (+5 V) der U8001 zu den Abblockkondensatoren C721/C746.  Ohne sie sind es rund 100 mm
Leiterbahn vom Kondensator zum Pin, mit ihr höchstens 25 mm.

Die getauschten Pins stehen in Netzliste, Schaltplan und GAL-Quellen; `tests/test_em1024mmu_platine.py` vergleicht jedes Lötauge mit der Schaltung.  Die erste Fassung
(Commit `25639b0`) hatte 16 Eingänge ohne Anschluss und ist nicht zu verwenden.  `leitungen.json`: Länge jedes Netzes für `laufzeit.py --leitungen`.
Wie die Platine entstanden ist: [`../../doc/layout_verfahren.md`](../../doc/layout_verfahren.md).

**Drahtbrücken W402 und W403 (Masse):** ebenso, 30 mm neben U102 (C702 Pin 2 nach U102 Pin 12) und 47 mm neben U303 (C720 Pin 2 nach U303 Pin 16).  Eigene Lötaugen 1,8 mm mit Bohrung 1,0 mm.
Sie verkürzen die längsten Massewege der Kondensatoren (*gerechnet*, `messen.py`): C702 127 -> 37, C720 121 -> 54, C713 113 -> 57 mm, Masseabfall 18 -> 12 mV.
Für das Lötauge an C702 sind `NRD` und `DGO` dort neu verlegt.  Als Leiterbahn geht es nicht, siehe `../../doc/layout_verfahren.md`.

**Bestückungsdruck** (`druck.py`, Texte in `../../schaltung/druck.json`): vorn die Werte, hinten Nummern und Namen, dazu Tabellen der Brücken und Messpunkte; der Schriftzug am Rand ist hinten in Kupfer.  358 Texte, 5 davon kleiner als 1 mm; die Regelprüfung findet keinen auf einem Lötauge oder auf einem anderen Text.
Ein GND von X4 steht vorn unter dem Stecker.  Ein Lötauge von W403 liegt zwischen den Beinen von C720: Draht dort bündig abschneiden, bevor C720 eingesetzt wird.

Offene Punkte: [`../../doc/offen.md`](../../doc/offen.md) (Abschnitt C: Massewege, X4, W403).
