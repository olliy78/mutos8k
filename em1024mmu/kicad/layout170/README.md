# Platine 215 x 170 mm (2026-12-23)

Aktueller Stand des Layouts, **noch kein Fertigungsstand**.

* `anordnung.json`: Ergebnis der Suche (`tools/em1024/bestueckung.py suche`): Lage und Drehung aller Teile, getauschte Pins.
* `em1024.kicad_pcb`: daraus mit `tools/em1024/leiterplatte.py` erzeugt und mit Freerouting 2.6.0 verlegt.  Masse wurde wie ein Signal verlegt, 0,6 mm breit; die
  Masseflächen sind ungefüllt gespeichert (in KiCad mit `B` füllen).
* `em1024_versorgung.kicad_pcb`: **damit weiterarbeiten.**  Dieselbe Platine mit nachbearbeiteter Versorgung: Bahnen verbreitert (bis 2 mm), +5 V mit drei Querverbindungen
  zum Gitter geschlossen, 956 zusätzliche Massedurchkontaktierungen, Drahtbrücke W401, Flächen gefüllt.  Die Skripte dafür sind noch nicht im Projekt.

*Gemessen* (KiCad-Regelprüfung von `em1024_versorgung.kicad_pcb`): 0 offene Verbindungen, keine Abstandsfehler, 1475 Durchkontaktierungen, 14 Pins mit zu wenigen Stegen
zur Massefläche.

*Gerechnet* (Kupfer 35 µm; **Ströme angenommen**, nicht aus Datenblättern: U8001 300 mA, GAL je 90 mA, PIO 100 mA, RAM je 50 mA, übrige ICs je 10 mA, Laufwerk 500 mA):
größter Abfall auf der Karte 106 mV auf +5 V (2,2 A) und 18 mV auf Masse (1,7 A, ohne Laufwerk).  Stecker, Rückwand und Netzteil kommen dazu.

**Drahtbrücke W401:** isolierter Draht 0,5 mm², 19 mm, auf der Lötseite, von Pin 11 (+5 V) der U8001 zu den Abblockkondensatoren C721/C746.  Ohne sie sind es rund 100 mm
Leiterbahn vom Kondensator zum Pin, mit ihr höchstens 25 mm.

Offen:

1. **Die getauschten Pins stehen noch nicht in der Netzliste, im Schaltplan und in den GAL-Quellen**, W401 nicht in Schaltplan und Stückliste.  Platine und Schaltplan
   passen also noch nicht zusammen; Simulation und Laufzeitrechnung gelten für den Stand ohne Tausch.
2. Lange Massewege vom Kondensator zum Massepin: C702 (127 mm), C720 (121 mm), C713 (113 mm).
3. Footprint von X4 vorläufig, siehe `../README.md`.
