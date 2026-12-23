# EM1024/MMU: Stand und offene Punkte

Stand 2026-12-23.  **Einstieg für die weitere Arbeit**; die anderen Dokumente verweisen hierher.

## Stand

Schaltung, GALs, Schaltplan und Platine (215 x 170 mm, zweilagig) sind fertig, einschließlich Bestückungsdruck.  Der Inhaber hat die Platine am 2026-12-23 so angenommen.

* Geprüft: KiCad-Regelprüfung ohne offene Verbindung und ohne Abstandsfehler, Lötaugen gegen die Netzliste, 54 Laufzeitprüfungen ohne negative Reserve, einzelne Buszyklen in der Logiksimulation.
* Nicht geprüft: Software auf der Verdrahtung, Hardware.  Bestellt ist nichts, Fertigungsdaten gibt es noch nicht.
* Platine: `../kicad/layout170/em1024_versorgung.kicad_pcb`; Ablauf und Werkzeuge: `layout_verfahren.md`.
* Netzmodell: Projekt `a5120emu`, Zweig `em1024-netzmodell`, Plan `doc/design/53_em1024_netzmodell.md`; Stufen N0 bis N3 fertig (2026-12-23).
  N3 (Schatten neben der Karte `EM`, `test_em*.cpp` 50 Fälle ohne ungeklärte Abweichung) fand einen Schaltungsfehler: der Einzelbefehlszähler im GAL MODE stand nach dem Einschalten auf 15 statt 11
  (erster NVI nach 8 statt 4 Stapelzugriffen); behoben in `gal/mode.pld`, Platine und Netzliste unverändert.

## A. Vor der Bestellung, am Rechner

Empfohlene Reihenfolge.  Die frühere Frage nach `RDY` der GIDE ist erledigt (siehe „Geklärt“).

1. **Netzmodell N4:** Prüfprogramme `em256adr`, `em256ful`, `em16abl`, dann MUTOS 8000 bis zur Anmeldung; den Mapper prüft ein eigenes Z8001-Programm.
2. **`/IORQ`-Verlängerung (A19 des Originals)** bis zur nächsten Taktflanke für die PIO: Zweck und Notwendigkeit am Datenblatt der U855D klären.
3. **`/WAIT`-Setzzeit** des U8001 nachrechnen (das WAIT-Flipflop wechselt mit steigendem CLK, Abtastung in T2 mit fallendem).
4. **Kennwerte ATF22V10C:** Reichen 16 mA für `RDY` und `/MEMDI` (offene Senke)?  Halten offene Eingänge ihren Pegel (Teilbestückung)?  Beides ist bisher Annahme.
5. **Laufzeitrechnung:** 12 Werte sind Annahmen (Uhr nach Schwestertyp, IDE, Leitungslast); die Pfadregeln hat noch niemand gegengelesen.
6. **Störungen der schnellen Treiber:** prüfen, ob U507 und U508 74HCT245 statt 74ABT245 sein können (gleiche Anschlüsse).
7. **Fertigungsdaten:** Gerber- und Bohrdateien erzeugen und prüfen; Summen und Preise in `bom.md` und `bestellung.md` abgleichen.

## B. Vor der Bestellung, beim Inhaber

1. **RTC 72421 und 74HCT646 (DIP)** aus Restbestand sichern, bevor die Platine bestellt wird.
2. **Batteriehalter:** Das Bohrbild ist Keystone 103; den Halter aus `bom.md` dagegen prüfen oder passend bestellen.

## C. Beim Aufbau

1. **JP109:** `/MDI` und `/MDO` am Koppelbus A17/C17 an der Originalkarte messen, erst danach stecken (Handbuch und Schaltplan widersprechen sich).
2. **X4:** Mit einem Diskettenkabel prüfen, dass die rote Ader (+5 V) an Stift 1 liegt.  F602 (+12 V) bis dahin nicht einsetzen.
3. **W403:** Ein Lötauge liegt zwischen den Beinen von C720; Draht dort bündig abschneiden, bevor C720 eingesetzt wird.
4. **Oszilloskop:** Versorgung an U508 und U411 (Massewege bis 98 mm), Richtungswechsel am Bus in den Stufen 2, 4 und 7 der Inbetriebnahme (`konzept_v2.md`).

## D. Danach: MUTOS-plus nutzt die MMU

Stufen M1 bis M5 in `mmu_studie.md` Abschnitt 6, offene Fragen dazu in Abschnitt 8.  Im Emulator entwickelbar, unabhängig von der Platine.

## E. Aufräumen

* `../kicad/layout200/` ist überholt (13 Eingänge ohne Netz, dort gekennzeichnet) und kann nach Zustimmung des Inhabers gelöscht werden.

## Geklärt, nicht erneut fragen

* **Reihen A und C an X1 und X2:** Reihe A ist die vordere Lötreihe, näher am Steckergesicht.  Vom Inhaber bestätigt, eine Gegenprobe steht nicht mehr aus (2026-12-23).
* **Sicherungen** F601 und F602: T 2 A, so in Schaltung und Druck.
* **Drahtbrücken** W401 bis W403 sind gewollt.  Keine SMD, keine Fassungen mit Kondensator, keine Variante ohne MMU.
* **Kein `RDY` für die GIDE** (D0H..DFH), Schaltung und GAL bleiben (2026-12-23, aus Unterlagen, nicht an Hardware gemessen).  Die ZRE K2526 wertet `/RDY` nur im Konfigurationstest aus
  (Handbuch 6.6.1: BS-PIO A6); das Boot-ROM maskiert den Eingang (`K2526ROM.MAC`, Bitmaske 7FH) und schaltet keinen Interrupt ein, die CP/A-Quellen 890925 sprechen die BS-PIO nicht an.  Die `WAIT`-Bildung hängt nicht daran.
  Folge: TGL 37271/01 2.3.3 verlangt es für E/A-Einheiten, die Karte weicht dort ab wie Rehs GIDE; ein Testprogramm, das E/A-Tore über `RDY` sucht, fände die GIDE nicht.
* **Laufzeit von `/MEMDI`:** U202 muss ein 74ACT573 sein, kein HCT-Typ.
