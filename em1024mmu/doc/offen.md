# EM1024/MMU: Stand und offene Punkte

Stand 2026-12-24.  **Nicht bestellen: die Segmentnummer braucht ein Latch (A 1).**  **Einstieg für die weitere Arbeit**; die anderen Dokumente verweisen hierher.

## Stand

Schaltung, GALs, Schaltplan und Platine (215 x 170 mm, zweilagig) sind fertig, einschließlich Bestückungsdruck.  Der Inhaber hat die Platine am 2026-12-23 so angenommen.

* Geprüft: KiCad-Regelprüfung ohne offene Verbindung und ohne Abstandsfehler, Lötaugen gegen die Netzliste, 56 Laufzeitprüfungen ohne negative Reserve, einzelne Buszyklen in der Logiksimulation.
* Software auf der Verdrahtung (Logik, ohne Laufzeiten): MUTOS 8000 bis zur Shell, `em256adr`, `em16abl`, `em256ful` und ein Mapperprogramm laufen im Netzmodell ohne ungeklärte Abweichung (N4); CP/A bootet dort von der GIDE und liest die Uhr (N5).
* Mit Laufzeiten (N6): **die Platine wie gezeichnet fällt durch** (A 1).  Mit dem vorgeschlagenen Latch bootet MUTOS im Modell bis zur Shell ohne Verletzung (1 % der Zyklen mit Zeiten gerechnet).
* Nicht geprüft: Hardware.  Bestellt ist nichts.
* Platine: `../kicad/layout170/em1024_versorgung.kicad_pcb`; Ablauf und Werkzeuge: `layout_verfahren.md`.
* Netzmodell: Projekt `a5120emu`, Zweig `main`, Plan `doc/design/53_em1024_netzmodell.md`; Stufen N0 bis N6 fertig (2026-12-24).  Einschalten mit `--em-schatten` (`boot_trace`, `k1520dbg`).
  N3 (Schatten neben der Karte `EM`, `test_em*.cpp` 50 Fälle ohne ungeklärte Abweichung) fand einen Schaltungsfehler: der Einzelbefehlszähler im GAL MODE stand nach dem Einschalten auf 15 statt 11
  (erster NVI nach 8 statt 4 Stapelzugriffen); behoben in `gal/mode.pld`, Platine und Netzliste unverändert.
  N4 und N5 fanden keinen Schaltungsfehler.  Wiederholen: `tools/em1024/schattenboot.py` (MUTOS, bis 1 h), `tools/em1024/schattenprobe.py` (Fehlerprobe, 60 von 60 bemerkt).

## A. Vor der Bestellung, am Rechner

Empfohlene Reihenfolge.  Die frühere Frage nach `RDY` der GIDE ist erledigt (siehe „Geklärt“).

1. **Segmentnummer ohne Latch (Schaltungsfehler, gefunden mit N6, 2026-12-24).**  SN0..SN3 und SN6 gehen vom U8001 direkt in U501 und bestimmen MA12..MA19.  Der U8001 hält sie nur bis 20 ns nach Beginn von T2
   (Datenblatt Nr. 7, Handbuch S. 80 und 95); beim Schreiben fällt `/DS` erst danach.  Wechselt das Segment von Zyklus zu Zyklus, gehen Zugriffe an die falsche Adresse oder in die Mappertabelle.
   **Vorschlag, noch nicht entschieden:** ein 74HCT573 mit `LE` = `AS` wie U407/U408; kleinste Haltereserve im Modell 9,4 ns.  U501, U407 und U408 haben keinen freien Anschluss dafür.
   Dazu gehört eine Prüfung in `laufzeit.py`, wie lange SN steht; bisher prüft sie nur, ob es rechtzeitig kommt.
   Kleinere Befunde (Zahlen: a5120emu, Entwurf 53, 8.6):
   * Tabellenfenster schreiben: Treiber und `/WE` enden mit derselben Flanke, bis 7 ns zu früh.  *Idee, nicht geprüft:* in `mapctl.pld` beim Schreiben `/NE245M` und `/NE245P` ohne `/NDS` bilden, ohne Änderung der Platine.
   * IDE schreiben: Daten bis 28,7 ns zu früh weg (gefordert 30 ns nach `/IOWR`, ATA t4).  Noch kein Vorschlag.
2. **Laufzeitrechnung:** 7 Werte sind Annahmen (`laufzeit.py annahmen`: Adressvorlauf der Uhr beim Lesen, Leitungslast), Uhr und IDE sind seit 2026-12-24 belegt; die Pfadregeln hat noch niemand außer dem Verfasser gegengelesen.
   Zwei Regeln fehlten und sind seit 2026-12-23 drin (Schreiben und Abschalten am Tabellenfenster, `Z-TAB-WR-DW`, `Z-OVL-TAB`): 56 Prüfungen, keine negativ.

**Befunde aus EMTEST** (2026-12-23, aus GAL-Quellen und Netzliste gelesen, nicht an Hardware; `emtest.md`):

* `mode_diag`: das Flipflop `PH` übersteht Reset.  Ist beim Start `DGO` ungleich `PH`, läuft der erste Zyklus ungebremst.  EMTEST gleicht es aus.
* B0H Bit 2 = 0 heißt nicht „CPU steht“: mit `mode_diag` folgt das Bit nur `DGO` und `PH`.  Bit 3 (`/SEGT`) ist praktisch nur im Schrittbetrieb lesbar.
* Ohne Block Z ist nach dieser Lesart auch PIO A Bit 3 (`/VI`) unbestimmt, nicht nur Bit 0 bis 2.
* Die Schleife M-A (00H/FFH von der PIO lesen) geht mit Port B nicht; EMTEST wechselt nur `KD0`/`KD1`.
* `em1024_schaltung.md` §7 ist bei den B0H-Lesebits veraltet.

## B. Vor der Bestellung, beim Inhaber

1. **RTC 72421 und 74HCT646 (DIP)** aus Restbestand sichern, bevor die Platine bestellt wird.
2. **Batteriehalter:** Das Bohrbild ist Keystone 103; den Halter aus `bom.md` dagegen prüfen oder passend bestellen.

## C. Beim Aufbau

1. **JP109:** `/MDI` und `/MDO` am Koppelbus A17/C17 an der Originalkarte messen, erst danach stecken (Handbuch und Schaltplan widersprechen sich).
2. **X4:** Mit einem Diskettenkabel prüfen, dass die rote Ader (+5 V) an Stift 1 liegt.  F602 (+12 V) bis dahin nicht einsetzen.
3. **W403:** Ein Lötauge liegt zwischen den Beinen von C720; Draht dort bündig abschneiden, bevor C720 eingesetzt wird.
4. **Oszilloskop:** Versorgung an U508 und U411 (Massewege bis 93 mm), Überschwingen an `NWRA33`, `NWR36`, `NRES16` und `VTQ`, Richtungswechsel am Bus in den Stufen 2, 4 und 7 der Inbetriebnahme (`konzept_v2.md`).

## D. Danach: MUTOS-plus nutzt die MMU

**Maßgeblich ist Plan 61** (`../../mutos-plus/doc/plan/61_em1024.md`).  Er trennt Code und Daten des Kernels in Segment 0 und braucht dafür einen zusätzlichen Term im GAL SEGSEL (T1) und dasselbe Verhalten in der Karte `EM` (T2).
**Der Emulator v0.4.0 genügt dafür nicht:** ihm fehlt T2.  Für alles andere an der Karte gilt er weiter; N3 bis N5 fanden keine ungeklärte Abweichung zwischen Emulator und Schaltung (Stand vor T1).
**Stand 2026-12-24:** T1 ist in `gal/segsel.pld` umgesetzt (Platine und Netzliste unverändert), T2 in a5120emu.
**Aber:** Mapper- und Schutztabelle stehen auf der Karte nach dem Einschalten auf Zufallswerten und überstehen einen Reset; der Emulator zeigt das nur mit `--em-zufall SAAT` (a5120emu `main` ab `98299c4f`, nicht in v0.4.0). Kernel mit mehreren Startzahlen testen.  Was der Kernel deshalb tun muss: **`em1024_schaltung.md` 7.1**.
**Uhr:** Beim Lesen von D5H sind die oberen vier Bits auf der Karte offen, der Emulator liefert dort 0.  Immer mit `0FH` maskieren (`mutos_io` von MUTOS-plus und das CP/A-BIOS tun es).

Stufen M1 bis M5 in `mmu_studie.md` Abschnitt 6, offene Fragen dazu in Abschnitt 8.  Im Emulator entwickelbar, unabhängig von der Platine.

## E. Aufräumen

* `../kicad/layout200/` ist überholt (13 Eingänge ohne Netz, dort gekennzeichnet) und kann nach Zustimmung des Inhabers gelöscht werden.

## Geklärt, nicht erneut fragen

* **Reihen A und C an X1 und X2:** Reihe A ist die vordere Lötreihe, näher am Steckergesicht.  Vom Inhaber bestätigt, eine Gegenprobe steht nicht mehr aus (2026-12-23).
* **Sicherungen** F601 und F602: T 2 A, so in Schaltung und Druck.
* **`SG0P`/`SG1P`** (PIO B an U306) hatten keinen Widerstand und schwebten nach Reset bis zur Programmierung der PIO.  Seit 2026-12-24 ziehen R301 und R302 (22 kOhm, liegend, Raster 7,62 mm) neben U306 sie nach Masse; Wahl des Inhabers.  Auf der Platine, im Schaltplan und im Netzmodell umgesetzt (`kicad/layout170/README.md`).
  Dabei berichtigt: die Python-Simulation der Platine (`tests/test_em1024mmu_schaltplan.py`) trieb Port B schon vor der Programmierung der PIO, jetzt entscheiden dort die Widerstände.
* **Drahtbrücken** W401 bis W403 sind gewollt.  Keine SMD, keine Fassungen mit Kondensator.  Die Variante ohne MMU gibt es seit 2026-12-23 doch: `em256.md`.
* **RAM-Größe:** Lötbrücke JP301, 2 x 512K (Auslieferung) oder 2 x 128K; Pin 1 und 30 von U302/U303 deshalb nicht mehr tauschen.
* **Kein `RDY` für die GIDE** (D0H..DFH), Schaltung und GAL bleiben (2026-12-23, aus Unterlagen, nicht an Hardware gemessen).  Die ZRE K2526 wertet `/RDY` nur im Konfigurationstest aus
  (Handbuch 6.6.1: BS-PIO A6); das Boot-ROM maskiert den Eingang (`K2526ROM.MAC`, Bitmaske 7FH) und schaltet keinen Interrupt ein, die CP/A-Quellen 890925 sprechen die BS-PIO nicht an.  Die `WAIT`-Bildung hängt nicht daran.
  Folge: TGL 37271/01 2.3.3 verlangt es für E/A-Einheiten, die Karte weicht dort ab wie Rehs GIDE; ein Testprogramm, das E/A-Tore über `RDY` sucht, fände die GIDE nicht.
* **Keine `/IORQ`-Verlängerung für die PIO** (Original: A19).  Das Datenblatt der U855D verlangt `/IORQ` 250 ns vor der steigenden Taktflanke (`tsc(IR)`) und Haltezeit 0;
  das erfüllt der `/IORQ` der CPU allein (`K-PIO-IORQ`, Reserve 37 ns).  *Vermutet:* wozu das Original verlängert, ist nicht geklärt; die PIO bei der Inbetriebnahme schreibend und lesend prüfen.
* **`/WAIT`-Setzzeit:** 50 ns (U8001, Nr. 62), gerechnet als `Z-WAIT`, Reserve 66 ns.
* **ATF22V10C** (Datenblatt Atmel 0735U, 2010): `VOL` 0,5 V bei 16 mA (kommerziell und industriell), mehr als beim Original (DL003, *aus der Baureihe:* 8 mA).  Alle Ein- und Ausgänge haben Pin-Keeper
  (Kap. 8, Überschreiben mit typisch 40 µA).  Ein nie getriebener Eingang hält damit **irgendeinen** Pegel; das GAL-Programm der Teilbestückung darf ihn nicht auswerten.
  Register stehen nach Netz-Ein auf 0 (Kap. 4.7), verlangt monotones Ansteigen der Versorgung von unter 0,7 V an.
* **U507 und U508 sind 74HCT245** (Inhaber, 2026-12-23; nur Tabellenfenster): langsamere Flanken wegen der langen Massewege an U508.  Netzliste, Schaltplan, Platinendruck und Bestelllisten sind umgestellt.
  Mit den Leitungslängen der Platine bleibt überall Reserve, am knappsten beim Abschalten nach dem Lesen (`Z-OVL-TAB` 14 ns, mit 74ABT245 58 ns).
* **Analoger Überschlag** (`tools/em1024/analog.py`, 2026-12-23; geschätzte Anstiegszeiten, keine Simulation) für die 27 Takt-, Latch-, Schreib- und Resetleitungen:
  * Übersprechen von parallelen Nachbarbahnen: höchstens 0,33 V (`NPIOM1`), bei 1,2 V typischem und 0,3 V garantiertem Störabstand.
  * Reflexionen: vier Leitungen sind knapp elektrisch lang (`NWRA33` 165, `NWR36` 184, `NRES16` 197 mm bei Grenze 143; `VTQ` 108 bei 107), gerechnet mit der ganzen Netzlänge.  Mit dem Oszilloskop ansehen, keine Änderung.
  * Masseprellen ist so **nicht** zu entscheiden: es hängt an der Induktivität des Massewegs, und die ist hier nur grob schätzbar.  Es verfälscht zuerst die Ausgänge des schaltenden Bausteins selbst und klingt ab.
    An U508 sind das Datenleitungen, für die der 74HCT245 die Flanken verlangsamt; U411 ist ein 74HCT273 und schaltet nur beim Schreiben von A33.
  * Eine SPICE-Simulation der ganzen Karte ist nicht vorgesehen; einzelne Leitungen bei Bedarf mit ngspice und IBIS-Modellen.
* **Fertigungsdaten:** `tools/em1024/fertigung.py export` schreibt Gerber- und Bohrdateien nach `out/em1024mmu_fertigung/` und vergleicht sie mit der Schaltung (1481 Anschlüsse auf beiden Lagen, JP301 nur auf der Lötseite, 3498 + 6 Löcher,
  kleinste Bohrung 0,3 mm, 215 x 170 mm, kein Fehler).  Kurzschlüsse prüft nur die Regelprüfung in KiCad.  KiCad 10.0.9 meldet keine offene Verbindung, aber 18 Masse-Lötaugen mit nur einem Steg zur Fläche
  (`starved_thermal`); sie sind verbunden.
* **Preise:** Summen in `bom.md` berichtigt (eine Karte 158 EUR), `bestellung.md` drei Karten 423 EUR.
* **Laufzeit von `/MEMDI`:** U202 muss ein 74ACT573 sein, kein HCT-Typ.
