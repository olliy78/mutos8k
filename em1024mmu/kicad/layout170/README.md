# Platine 215 x 170 mm (2026-12-29)

Aktueller Stand des Layouts.  Fertigungsdaten liegen in `../../fertigung/em1024mmu_gerber.zip` (2026-12-29, erzeugt mit `tools/em1024/fertigung.py export`, geprüft, 0 Fehler); **vor dem Bestellen** X11 mit der Maßzeichnung vergleichen (`../../doc/offen.md`).

* `anordnung.json`: Ergebnis der Suche (`tools/em1024/bestueckung.py suche`): Lage und Drehung aller Teile, getauschte Pins.
* `em1024.kicad_pcb`: daraus mit `tools/em1024/leiterplatte.py` erzeugt und mit Freerouting 2.6.0 verlegt.  Masse wurde wie ein Signal verlegt, 0,6 mm breit; die
  Masseflächen sind ungefüllt gespeichert (in KiCad mit `B` füllen).
* `em1024_versorgung.kicad_pcb`: **damit weiterarbeiten.**  Dieselbe Platine mit nachbearbeiteter Versorgung: Bahnen verbreitert (bis 2 mm), +5 V mit drei Querverbindungen
  zum Gitter geschlossen, zusätzliche Massedurchkontaktierungen, Drahtbrücke W401, Flächen gefüllt.  Skripte: `tools/em1024/layout/`.

**Stand 2026-12-28: X11 und JP401 auf einer Platine.**  Am 2026-12-27 wurde die Platine wegen X11 (DIN 41612 C, `../../doc/busstecker_alternative.md`), JP110 und JP111 mit Freerouting 2.6.0 ganz neu verlegt;
die Teile blieben an ihrem Platz, nur JP104 rückte nach rechts.  Das geschah auf einem Stand ohne JP401, R303, R304 und ohne die neue Beschaltung von U509.  Diese kamen am 2026-12-28 dazu (`aendern.py einsetzen`, `umlegen.py`, dann die Versorgung neu, Ablauf wie `verlegen.py aendern`).
Von zwölf Einstellungen von `umlegen.py` schlossen zwei alles; eingebaut ist `--strafe=4 --haeufung=.1 --stummel=2`.
**Die Abschnitte weiter unten nennen Längen und örtliche Nachverlegungen der alten Verlegung**; Bauteile, Plätze und Beschaltung gelten weiter, die Längen stehen in `leitungen.json`.

**Zusätzliche Massebahnen** zum Massepin des Bausteins haben C712, C713, C719, C728, C732, C741 und C742 (`luecken.py --reissen --masse=C732-U412`, je Lauf eine Bahn, übernommen nur ohne offene Verbindung und ohne Abstandsfehler).  Bei C720 ging es nicht auf.

*Gemessen* (KiCad-Regelprüfung beider Platinen): 0 offene Verbindungen, keine Abstandsfehler; 183 Teile ohne Abweichung von der Schaltung.
Gemeldet bleiben, hingenommen: das Befestigungsloch von X11 im Schienenstreifen, die überlappenden Umrisse X11/X1, X11/JP104 und X11/JP105, 34 Lötaugen mit wenigen Stegen zur Massefläche
und 16 Meldungen über lose Enden (13 Bahnen, 3 Durchkontaktierungen), deren Entfernen nach `aendern.py stumpf` eine Verbindung öffnen würde.

*Gerechnet* (Kupfer 35 um; **Ströme angenommen**): größter Abfall 151 mV auf +5 V (2,2 A; vor X11 106) und 14 mV auf Masse (1,7 A).  Längster Masseweg eines Abblockkondensators 71 mm, im Mittel 31 mm.
Laufzeiten: 66 Prüfungen, keine negativ, bei 4 und bei 8 MHz (Reserven: `../../doc/takt8.md`).  `BD7` ist durch die Massebahn von C732 mit 422 mm die längste Datenleitung, vorher 291 mm; in der Rechnung enthalten.

**Drahtbruecke W401:** isolierter Draht 0,5 mm2, 15 mm, auf der Loetseite, von Pin 11 (+5 V) der U8001 zu den Abblockkondensatoren C721/C746.
Die Massebruecken W402/W403 der alten Verlegung gibt es nicht mehr.

Die getauschten Pins stehen in Netzliste, Schaltplan und GAL-Quellen; `tests/test_em1024mmu_platine.py` vergleicht jedes Lötauge mit der Schaltung.  Die erste Fassung
(Commit `25639b0`) hatte 16 Eingänge ohne Anschluss und ist nicht zu verwenden.  `leitungen.json`: Länge jedes Netzes für `laufzeit.py --leitungen`.
Wie die Platine entstanden ist: [`../../doc/layout_verfahren.md`](../../doc/layout_verfahren.md).

**Lötbrücke JP301, Größe des Haupt-RAMs (2026-12-23):** auf der Lötseite zwischen U302 und U303.  1-2 geschlossen (Auslieferung, dünne Bahn): 2 x 512K x 8 (AS6C4008), 1 MB.
Auftrennen und 2-3 schließen: 2 x 128K x 8 (AS6C1008), 256 KB, die Segmente spiegeln ab 4; mit 512K-RAMs arbeitet die Karte in dieser Stellung auch.
Die Typen unterscheiden sich nur an Pin 1 (A18 / frei) und Pin 30 (A17 / CE2, Datenblatt AS6C1008).  Dort liegen jetzt `MA19` und `RA17` = `MA18` über JP301; diese Pins nicht mehr tauschen (`bestueckung.py` lässt sie stehen).
Falsche Stellung: 128K-RAMs bleiben in den Segmenten 0 bis 3 stumm, kein Ausgang treibt gegen einen anderen (*simuliert*, `tests/test_em1024mmu_schaltplan.py`).
Dafür sind 13 Signale um die RAMs örtlich neu verlegt (einmaliges Skript, nicht im Baum), die Platine ist also nicht mehr allein aus `anordnung.json` und einem Routerlauf entstanden; `em1024.kicad_pcb` hat dieselben Bahnen.
Abfall auf +5 V und Laufzeiten sind unverändert (106 mV, knappste Reserve `K-INTA` 5,4 ns).

**Widerstände R301 und R302 (2026-12-24):** 22 kOhm von `SG0P` und `SG1P` nach Masse, liegend zwischen U306 und U303 (Raster 7,62 mm).  `SG0P`, `SG1P`, `NWEM`, `NCEL`, `NMDO`, `MA14` und `MA18` sind dort
um höchstens 3 mm verlängert, die Laufzeiten ändern sich um höchstens 0,1 ns (*gerechnet*).  Pin 1 von R302 hat ein ovales Lötauge (1,6 x 1,36 mm), damit 0,2 mm Abstand zu `NCEL` bleiben.
Eingesetzt mit einem einmaligen Skript (nicht im Baum), in beiden Platinen.  Beide Dateien sind seitdem im Format von **KiCad 10**, KiCad 9 öffnet sie nicht mehr.

**`/AS` an U501 (2026-12-24):** Pin 13 von U501 hat `NAS` statt `M8` (Latch für die Segmentnummer, `../../doc/offen.md`).  Die Zuleitung von `M8` lief an Pin 34 des U8001 (`NAS`) vorbei: Stück von (142,9/56,0) bis
(168,0/52,7) samt einer Durchkontaktierung entfernt, dafür rund 2 mm Bahn von Pin 34 dorthin; der Rest der Leitung bleibt liegen und heißt jetzt `NAS`.  In beiden Platinen, Regelprüfung wie vorher.

**Batteriehalter BT601 (2026-12-25):** ein gemeinsames Lochbild für die gängigen liegenden Halter (`../em1024.pretty/BatteryHolder_CR2032_CR1632_flat.kicad_mod`, erzeugt von `schaltplan.py`).
Plus-Lötaugen eckig, Minus-Lötaugen rund, `+` und `-` daneben auf beiden Seiten.  Maße aus den Zeichnungen der Hersteller, `tests/test_em1024mmu_platine.py` prüft jeden Halter gegen die Löcher; nicht mit echten Haltern probiert.

| Halter | Stifte | Abstand Plus-Minus | Löcher |
|---|---|---|---|
| Keystone 103, 106; Goobay 56617 = Reichelt KZH 20-1; Takachi BCR20H5 | 2 | 20,5 mm | 1,5 mm |
| Keystone 1066, MPD BH32T-C | 2 | 20,0 mm | 1,5 mm |
| Renata HU2032-LF, MPD BU2032-1-G (flach, 5,2 mm hoch) | 3, Plus doppelt | 27,2 / 26,9 mm | 1,2 mm |
| **CR1632:** Renata HU1632-LF, MPD BU1632-JJ-1-G (5,2 mm hoch) | 3, Plus doppelt | 23,0 mm | Plus 1,2 mm, Minus 1,5 mm |

Nicht passend: Takachi BCR20H4 (Plus-Stifte 15 mm auseinander), stehende Halter und SMD-Halter.  Der Halter liegt rund 0,7 mm versetzt; `VBAT` ist dort neu verlegt, die Massebahn daneben auf 3 mm Länge
von 2 auf 1 mm verschmälert.  Regelprüfung und Spannungsabfall wie vorher.  Eingesetzt mit einem einmaligen Skript (nicht im Baum), in beiden Platinen.

**Stifte TP301 und TP302 (2026-12-25):** `MA20` (Netz `PD3`) und `MA21` (Netz `PD4`) für die RAM-Platine mit 4 MB (`../../doc/ram4m.md`), bei (102,2/114) und (102,2/119) in der Lücke zwischen U302 und U303, Bohrung 1,0 mm; bei 1 MB leer.
Dafür sind 14 bestehende Netze örtlich neu verlegt, am meisten `NCS1` (+9 mm) und `BD4` (+5 mm); eine Masseverbindung an U409 liegt jetzt als Bahn.  Laufzeiten: 59 Prüfungen, keine negativ, Änderung höchstens 0,1 ns (*gerechnet*).
Regelprüfung: 0 offen, keine Abstandsfehler, 18 Lötaugen mit nur einem Steg wie vorher.  Verlegt mit einem einmaligen Router (nicht im Baum), in beiden Platinen dieselben Signalbahnen.

**Abtastung des Speicherschutzes (2026-12-25):** U509 Pin 2 = `VIOLM`, Pin 3 und 11 = `DIVB`, Pin 4 = `NSEGT` (vorher `GND`, `GND`, `NVTQ`, `CLK`); Pin 8 frei, das Netz `NVTQ` gibt es nicht mehr.  Grund: `../../doc/gal_zeitterme.md` Z10.
Neu verlegt: `DIVB` 11 -> 37 mm, `VIOLM` 7 -> 14 mm, `NSEGT` +11 mm; der Stich von `CLK` ab TP704 ist weg (76 -> 69 mm).  Die Massebahn auf der Rückseite neben Pin 2 und 3 ist auf 6 mm Länge von bis zu 2 auf 0,6 mm verschmälert.
Regelprüfung: 0 offen, keine Abstandsfehler, sonst wie vorher.  Mit `luecken.py` verlegt, in beiden Platinen.

**R303, R304 und der Zugriff des U880 auf 4 MB (2026-12-26):** 680 Ohm (seit 2026-12-28, vorher 1 kOhm; nur Wert und Aufdruck geändert) liegend, Raster 7,62 mm: R303 bei (109,5/96,3) oberhalb von U408, R304 bei (134/101,5).  Zuleitungen von U206 Pin 5 (`SG4P`, 160 mm) und Pin 6 (`SG5P`, 257 mm);
sie ändern sich nur beim Umschalten, die Länge ist unkritisch.  Elf vorhandene Signale sind örtlich neu verlegt, Änderung höchstens 7 mm (`PD3`).
Verlegt auf der Platine **ohne** nachbearbeitete Versorgung, die Lötaugen von W401 bis W403 schon gesetzt; danach `breiten.py`, `gitter.py`, `naehen.py`, `druck.py` neu.  Auf der fertigen Platine geht es nicht:
dort sperren die Masse-Durchkontaktierungen und die breiten Bahnen den Weg.  Der Router, der vorhandene Bahnen aufnimmt, ist ein einmaliges Skript (nicht im Baum).  `SG5P` läuft nicht zwischen U207 und C710 durch:
dort schnitt er die Masse auf (Masseweg von C710 über 150 mm).  Regelprüfung wie vorher (0 offen, keine Abstandsfehler, 18 Lötaugen mit nur einem Steg);
Abfall auf +5 V 106 mV, Masse 12 statt 11 mV, längster Masseweg eines Kondensators 98 statt 93 mm (*gerechnet*).

**JP401, Takt 4 oder 8 MHz (2026-12-25):** Stiftleiste 2 x 3 zwischen U403 und U509, Mitte (196,97/56,17), Pin 1 rechts oben.  Rechts gesteckt 4 MHz, links 8 MHz; beide Seiten sind beschriftet.  Bedeutung: `../../doc/takt8.md`.
Der alte Taktweg ist dafür aufgeteilt: `CLK4` 9 mm, `CLKQ` 4 mm, `NCLK` 31 mm (vorher Teil von `DIVB`), `DIVA` 11 -> 32 mm, `OSC8` 9 -> 19 mm.  `NAS` und `SN6` machen einen Bogen um die Stifte (+3 mm).
Die Bahn +5 V zu U403 Pin 10 (nur ein Eingang) ist 0,25 statt 0,7 bis 1,6 mm breit; vier Masse-Durchkontaktierungen der Fläche sind weg.  Mit `luecken.py` verlegt, in beiden Platinen dieselben Signalbahnen.
Regelprüfung: 0 offen, keine Abstandsfehler, sonst wie vorher.  Spannungsabfall unverändert (*gerechnet*: +5 V 106 mV, Masse 11 mV).

**Bestückungsdruck** (`druck.py`, Texte in `../../schaltung/druck.json`): vorn die Werte, hinten Nummern und Namen, dazu eine Tabelle der Brücken (unter X2; der Platz unter X1 gehört X11), JP401, JP601 und die Messpunkte sind an ihren Stiften beschriftet; der Schriftzug am Rand ist hinten in Kupfer.  381 Texte, 8 davon kleiner als 1 mm; die Regelprüfung findet keinen auf einem anderen Text.  Der gedruckte Umriss von X1 läuft vorn über die Lötaugen der Reihe c von X11.
Ein GND von X4 steht vorn unter dem Stecker.

Offene Punkte: [`../../doc/offen.md`](../../doc/offen.md) (Abschnitt C: Massewege, X4).
