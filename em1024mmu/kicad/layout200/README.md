# Zwischenstand Platine 215 x 200 mm (2026-12-22)

Erste vollständig verlegte Anordnung, **kein Fertigungsstand**.  Wird nicht weiterentwickelt: aktueller Stand ist `../layout170/`.

* `anordnung.json`: Ergebnis der Suche (`tools/em1024/bestueckung.py suche`): Lage und Drehung aller Teile, getauschte Pins.
* `em1024.kicad_pcb`: daraus mit `tools/em1024/leiterplatte.py` erzeugt und mit Freerouting 2.6.0 verlegt.  Masse wurde wie ein Signal verlegt; die Masseflächen sind
  ungefüllt gespeichert (in KiCad mit `B` füllen).

*Gemessen* (KiCad-Regelprüfung nach dem Füllen): 0 offene Verbindungen, 336 Durchkontaktierungen.

Offen:

1. Drei Abstandsmeldungen (kleinster Wert 0,147 statt 0,2 mm), alle an einer Stelle: +5 V neben dem unbenutzten Pin 18 der PIO.  28 Pins mit zu wenigen Stegen zur Massefläche.
2. **Die getauschten Pins stehen noch nicht in der Netzliste, im Schaltplan und in den GAL-Quellen.**  Platine und Schaltplan passen also noch nicht zusammen; Simulation und
   Laufzeitrechnung gelten für den Stand ohne Tausch.
3. Die Stecker und LEDs der Rückkante sitzen hier noch wie vor der Vorgabe „Gehäuse dürfen überstehen" (`../../doc/konzept_v2.md` Abschnitt 7).
4. Footprint von X4 vorläufig, siehe `../README.md`.
