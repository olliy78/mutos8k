# EM1024/MMU: Stand und offene Punkte

Stand 2026-12-29.  **Einstieg für die weitere Arbeit**; die anderen Dokumente verweisen hierher.

## Stand

Schaltung, GALs, Schaltplan und Platine (215 x 170 mm, zweilagig) sind fertig, einschließlich Bestückungsdruck.  Der Inhaber hat die Platine am 2026-12-23 angenommen; seitdem kamen JP401, R303/R304 und X11 dazu (neu verlegt 2026-12-28).

* Geprüft: KiCad-Regelprüfung ohne offene Verbindung und ohne Abstandsfehler, Lötaugen gegen die Netzliste, 66 Laufzeitprüfungen ohne negative Reserve, einzelne Buszyklen in der Logiksimulation.
* Software auf der Verdrahtung (Logik, ohne Laufzeiten): MUTOS 8000 bis zur Shell, `em256adr`, `em16abl`, `em256ful` und ein Mapperprogramm laufen im Netzmodell ohne ungeklärte Abweichung (N4); CP/A bootet dort von der GIDE und liest die Uhr (N5).
* Mit Laufzeiten (N6): fand einen Schaltungsfehler (Segmentnummer ohne Latch), behoben ohne zusätzlichen IC (siehe „Geklärt“).
* Zeitterme in den GALs (`[Z1]` bis `[Z11]`), Gründe und Zahlen: `gal_zeitterme.md`.
* **7,37 und 8 MHz (2026-12-25):** möglich durch andere Teile in sieben Fassungen und eine schnellere CPU, umgeschaltet mit JP401; gerechnet und simuliert, knapp; 10 MHz geht nicht.  An Hardware ungeprüft.  `takt8.md`.
* Nicht geprüft: Hardware.  Bestellt ist nichts.
* Platine: `../kicad/layout170/em1024_versorgung.kicad_pcb`; Ablauf und Werkzeuge: `layout_verfahren.md`.
* Netzmodell: Projekt `a5120emu`, Zweig `main`, Plan `doc/design/53_em1024_netzmodell.md`; Stufen N0 bis N6 fertig (2026-12-24).  Einschalten mit `--em-schatten` (`boot_trace`, `k1520dbg`).
  N3 (Schatten neben der Karte `EM`, `test_em*.cpp` 50 Fälle ohne ungeklärte Abweichung) fand einen Schaltungsfehler: der Einzelbefehlszähler im GAL MODE stand nach dem Einschalten auf 15 statt 11
  (erster NVI nach 8 statt 4 Stapelzugriffen); behoben in `gal/mode.pld`, Platine und Netzliste unverändert.
  N4 und N5 fanden keinen Schaltungsfehler.  Wiederholen: `tools/em1024/schattenboot.py` (MUTOS, bis 1 h), `tools/em1024/schattenprobe.py` (Fehlerprobe, 60 von 60 bemerkt).

## A. Vor der Bestellung, am Rechner

Empfohlene Reihenfolge.  Die frühere Frage nach `RDY` der GIDE ist erledigt (siehe „Geklärt“).

1. **IDE lesen, oberes Byte:** U603, Haltezeit 5 ns bis 0,2 ns zu kurz, nur wenn die Ausgänge eines GAL extrem unabhängig streuen.  Keine Änderung geplant.
2. **Laufzeitrechnung:** 7 Werte sind Annahmen (`laufzeit.py annahmen`: Adressvorlauf der Uhr beim Lesen, Leitungslast), Uhr und IDE sind seit 2026-12-24 belegt; die Pfadregeln hat noch niemand außer dem Verfasser gegengelesen.
   Zwei Regeln fehlten und sind seit 2026-12-23 drin (Schreiben und Abschalten am Tabellenfenster, `Z-TAB-WR-DW`, `Z-OVL-TAB`), drei weitere seit 2026-12-24 (`Z-SN-HOLD`, `Z-SN-SU`, `Z-TAB-WR-DH`): 59 Prüfungen, keine negativ.

**Befunde aus EMTEST** (2026-12-23, aus GAL-Quellen und Netzliste gelesen, nicht an Hardware; `emtest.md`):

* `mode_diag`: das Flipflop `PH` übersteht Reset.  Ist beim Start `DGO` ungleich `PH`, läuft der erste Zyklus ungebremst.  EMTEST gleicht es aus.
* B0H Bit 2 = 0 heißt nicht „CPU steht“: mit `mode_diag` folgt das Bit nur `DGO` und `PH`.  Bit 3 (`/SEGT`) ist praktisch nur im Schrittbetrieb lesbar.
* Ohne Block Z ist nach dieser Lesart auch PIO A Bit 3 (`/VI`) unbestimmt, nicht nur Bit 0 bis 2.
* Die Schleife M-A (00H/FFH von der PIO lesen) geht mit Port B nicht; EMTEST wechselt nur `KD0`/`KD1`.
* `em1024_schaltung.md` §7 ist bei den B0H-Lesebits veraltet.

## B. Vor der Bestellung, beim Inhaber

1. **RTC 72421 und 74HCT646 (DIP)** aus Restbestand sichern, bevor die Platine bestellt wird.
2. **Batteriehalter:** Das Bohrbild nimmt seit 2026-12-25 die gängigen liegenden Halter auf (Liste: `kicad/layout170/README.md`).  Einen davon bestellen; der bisher in `bom.md` genannte von Blinkyparts hat keine Maßzeichnung.

## C. Beim Aufbau

1. **JP109:** `/MDI` und `/MDO` am Koppelbus A17/C17 an der Originalkarte messen, erst danach stecken (Handbuch und Schaltplan widersprechen sich).
2. **X4:** Mit einem Diskettenkabel prüfen, dass die rote Ader (+5 V) an Stift 1 liegt.  F602 (+12 V) bis dahin nicht einsetzen.
3. **Oszilloskop:** Versorgung an U508 und U411 (Massewege von Abblockkondensatoren bis 71 mm), Überschwingen an `NWRA33`, `NWR36`, `NRES16` und `VTQ`, Richtungswechsel am Bus in den Stufen 2, 4 und 7 der Inbetriebnahme (`konzept_v2.md`).

## D. Danach: MUTOS-plus nutzt die MMU

**Maßgeblich ist Plan 61** (`../../mutos-plus/doc/plan/61_em1024.md`).  Er trennt Code und Daten des Kernels in Segment 0 und braucht dafür einen zusätzlichen Term im GAL SEGSEL (T1) und dasselbe Verhalten in der Karte `EM` (T2).
**Der Emulator v0.4.0 genügt dafür nicht:** ihm fehlt T2.  Für alles andere an der Karte gilt er weiter; N3 bis N5 fanden keine ungeklärte Abweichung zwischen Emulator und Schaltung (Stand vor T1).
**Stand 2026-12-24:** T1 ist in `gal/segsel.pld` umgesetzt (Platine und Netzliste unverändert), T2 in a5120emu.  Beides ist durch den weitergehenden Term für Plan 68 ersetzt (siehe „Geklärt“, Systemdaten).
**Aber:** Mapper- und Schutztabelle stehen auf der Karte nach dem Einschalten auf Zufallswerten und überstehen einen Reset; der Emulator zeigt das nur mit `--em-zufall SAAT` (a5120emu `main` ab `98299c4f`, nicht in v0.4.0). Kernel mit mehreren Startzahlen testen.  Was der Kernel deshalb tun muss: **`em1024_schaltung.md` 7.1**.
**Uhr:** Beim Lesen von D5H sind die oberen vier Bits auf der Karte offen, der Emulator liefert dort 0.  Immer mit `0FH` maskieren (`mutos_io` von MUTOS-plus und das CP/A-BIOS tun es).

Stufen M1 bis M5 in `mmu_studie.md` Abschnitt 6, offene Fragen dazu in Abschnitt 8.  Im Emulator entwickelbar, unabhängig von der Platine.

### Offen: 4 MB und 8 MHz im Kernel und in EMTEST (Inhaber, 2026-12-26)

**Geplant in `../../mutos-plus/doc/plan/70_4mb_8mhz.md` (2026-12-27).**

Die Karte kann beides (`ram4m.md`, `takt8.md`), die Software nutzt es noch nicht.  **Voraussetzung für 4 MB:** die Karte `EM` im Emulator bekommt 4 MB (a5120emu, `doc/open_points.md` 5.1); bisher kennt sie nur das Netzmodell.

**Kernel von MUTOS-plus, `--ziel em1024`:**

* **4 MB:** `startup` in `mutos-plus/kernel/c/machdep.c` gibt fest die Segmente 1 bis `NSLOT`-1 frei, ohne die Größe zu messen.  Seitennummern brauchen 10 statt 8 Bit: Bit 8 und 9 stehen in Bit 3 und 4 des **Schutzbytes**, nicht im Rahmenbyte.
  Betroffen ist alles, was Rahmen in die Tabelle schreibt, kopiert oder löscht, und die Programme, die Speichergrößen lesen (`ps`, `pstat`).  Die Größe der Karte muss der Kernel selbst feststellen: mit 1 MB haben die beiden Bits keine Wirkung, der Speicher spiegelt.
* **`mutos_io` (U880-Seite):** Port B0H Bit 3 und 4 mitführen, sobald ein Puffer oberhalb von 1 MB liegen darf; sonst muss der Kernel solche Puffer im untersten Megabyte halten.
* **8 MHz:** *simuliert* laufen MUTOS und die K0-Arbeitstests unverändert.  Zu prüfen sind Stellen, die von der Befehlszeit abhängen, bekannt ist der `INT16`-Impuls (halb so lang, 5,8 PIO-Takte; der Emulator prüft die Mindestbreite nicht).
* Tests: Stufen 1 bis 3 der Regression (Plan 60) auch mit 4 MB und mit 8 MHz; ein Kernel für 1 MB und 4 MB.
* Reihenfolge: nach Plan 68 (Prozessspeicher), der dieselben Stellen gerade umbaut.

**EMTEST: erledigt** (Plan 71 C8, 2026-12-29, nur im Emulator geprüft): 4 MB von U880 und U8001 mit Größenanzeige und Prüffällen für MA20/MA21; die Stufe Takt kennt beide Stellungen von JP401 und misst den Takt.
Offen beim Inhaber: Prüfung an der Platine, Liste in `emtest.md`.

## E. Aufräumen

Nichts offen.  Das 200-mm-Layout ist gelöscht (Inhaber, 2026-12-29); gültig ist nur `../kicad/layout170/`.

## Geklärt, nicht erneut fragen

* **Segmentnummer (2026-12-24, gefunden mit N6).**  Der U8001 hält SN0..SN6 nur bis 20 ns nach Beginn von T2 (Datenblatt Nr. 7, Handbuch S. 80 und 95), beim Schreiben fällt `/DS` erst danach; MA12..MA19 hingen ungespeichert daran.
  Kein zusätzlicher IC (Vorgabe des Inhabers, kein Platz): SEGSEL (U501) speichert `WIN`, `MAPACT` und `SG0..3` selbst, durchlässig bei `/AS` = L.  Dafür hat Pin 13 jetzt `NAS` statt `M8`; `M8` steckt schon in `MEMC`.
  Auf der Platine rund 2 mm neue Bahn an Pin 34 des U8001, 30 mm `M8` entfallen.  Folge: MA12..MA19 schweben in E/A- und internen Zyklen des U8001, die RAMs sind dann nicht gewählt.
* **IDE, unteres Byte beim Schreiben (2026-12-24, N6):** `SAB1` konnte auf falsche Daten umschalten, während der 646 noch trieb.  `SAB1` hält sich jetzt, bis `/NG1` weg ist; nur `gal/gide.pld`.
* **IDE schreiben, Haltezeit t4 (2026-12-24):** die Schreibdaten stehen jetzt mindestens 73 ns nach `/IOWR` (gefordert 30, vorher 3): die Treiber halten sich, bis der U880 die Adresse wechselt; nur `gal/gide.pld`, Z6.
* **Systemdaten durch den Mapper (2026-12-24, Auftrag `segsel_systemdaten.md`, Paket M0 von Plan 68):** bei `MAPEN` = 1 laufen alle Speicherzyklen des U8001 außer dem Tabellenfenster durch den Mapper; nur `gal/segsel.pld`.
  Abweichung vom Vorschlag dort: auch `/NOEBYP` geändert (Z8).  Laufzeiten: 59 Prüfungen, keine negativ; geändert haben sich nur `Z-RD-MAP` 295,5 -> 301,5 ns und `Z-WR-ADR` 165,1 -> 174,8 ns;
  kleinste Reserven unverändert `Z-SN-SU` 2,7 und `K-INTA` 5,4 ns.
  Braucht den Kernel mit Paket K0 von Plan 68; ein `MUTOS1M.SYS` aus der Zeit davor hat keinen gültigen Eintrag (D, Segment 0) und läuft nicht an.
* **IDE lesen (2026-12-24, Vergleich mit Rehs GIDE-Karte):** U602 trieb am Ende eines Registerzugriffs bis 16 ns gegen die Platte (33 Ohm in Reihe).  `/IORD` endet jetzt nach `/NG1`; nur `gal/gide.pld`.  Ohne Gleichlauf im GAL bleiben seltene Fälle bis 24 ns.
* **Bestückung als EM256 (2026-12-24):** durchgerechnet (42 Prüfungen, kleinste Reserve 7,5 ns) und im Netzmodell mit Laufzeiten geprüft, kein Befund; `em256.md` 6.
* **Störimpulse an `NCEH`/`NCEL`:** harmlos, während `/WE` ändert sich keiner ihrer Eingänge (aus den Gleichungen gelesen).
* **Überlappung an MA1..MA11** beim Prozessorwechsel (im Zeitlauf bis 86,7 ns, Extremfall schnellster gegen langsamsten Baustein): *Abschätzung* unkritisch, Versorgung bei der Inbetriebnahme ansehen.
* **PIO, überwachte Ausgangsbits:** Fehler im Emulator (`Z80PIO`), nicht der Platine; behoben, CP/A bootet neben dem Netzmodell ohne Abweichung.
* **Datentreiber beim Schreiben (2026-12-24, N6):** Mappertabelle (MAPCTL) und U880-Fenster (RAMCTL) hielten die Daten nach den Datenblattgrenzen nicht sicher bis zum Ende von `/WE`.  Nur in den GAL-Quellen behoben.
* **Reihen A und C an X1 und X2:** Reihe A ist die vordere Lötreihe, näher am Steckergesicht.  Vom Inhaber bestätigt, eine Gegenprobe steht nicht mehr aus (2026-12-23).
* **Sicherungen** F601 und F602: T 2 A, so in Schaltung und Druck.
* **`SG0P`/`SG1P`** (PIO B an U306) hatten keinen Widerstand und schwebten nach Reset bis zur Programmierung der PIO.  Seit 2026-12-24 ziehen R301 und R302 (22 kOhm, liegend, Raster 7,62 mm) neben U306 sie nach Masse; Wahl des Inhabers.  Auf der Platine, im Schaltplan und im Netzmodell umgesetzt (`kicad/layout170/README.md`).
  Dabei berichtigt: die Python-Simulation der Platine (`tests/test_em1024mmu_schaltplan.py`) trieb Port B schon vor der Programmierung der PIO, jetzt entscheiden dort die Widerstände.
* **Drahtbrücke** W401 ist gewollt (W402/W403 entfielen mit der Neuverlegung vom 2026-12-27).  Keine SMD, keine Fassungen mit Kondensator.  Die Variante ohne MMU gibt es seit 2026-12-23 doch: `em256.md`.
* **RAM-Größe:** Lötbrücke JP301, 2 x 512K (Auslieferung) oder 2 x 128K; Pin 1 und 30 von U302/U303 deshalb nicht mehr tauschen.
* **4 MB (2026-12-25, Wahl des Inhabers):** eine RAM-Platine mit zwei SMD-SRAMs 2M x 8 in beiden Fassungen, zwei Zusatzstifte TP301/TP302 und zwei Widerstände (R303, R304) auf der Hauptplatine, kein zusätzlicher IC; `ram4m.md`.
  Der U880 erreicht über Port B0H Bit 3 und 4 alle vier Megabytes (2026-12-26).  Emulator, Kernel und EMTEST kennen 4 MB noch nicht: offener Punkt in Abschnitt D.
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
* **Fertigungsdaten:** `tools/em1024/fertigung.py export` schreibt Gerber- und Bohrdateien nach `out/em1024mmu_fertigung/` und vergleicht sie mit der Schaltung (Stand 2026-12-29 mit X11: 1555 Anschlüsse auf beiden Lagen, JP301 nur auf der Lötseite, 4439 + 8 Löcher,
  kleinste Bohrung 0,3 mm, 215 x 170 mm, kein Fehler).  Kurzschlüsse prüft nur die Regelprüfung in KiCad.  KiCad 10.0.9 meldet keine offene Verbindung, aber 18 Masse-Lötaugen mit nur einem Steg zur Fläche
  (`starved_thermal`); sie sind verbunden.
* **Preise und Bestückung (2026-12-30):** Die Listen sind auf 8 MHz umgestellt, alle GALs -7PX (25 Stück für drei Karten), kein -10 mehr.  Eine Karte 176 EUR (`bom.md`), drei Karten 508 EUR (`bestellung.md`).  Schaltplan, Netzliste und Bestückungsdruck nennen noch die alten Typen.
* **Laufzeit von `/MEMDI`:** U202 muss ein 74ACT573 sein, kein HCT-Typ.

## Neu seit 2026-12-27: X11 und Neuverlegung

1. Massewege nachgebessert (2026-12-28, längster 71 mm); Abfall +5 V 151 statt 106 mV, Masse 14 statt 11 mV (*gerechnet*).
2. X11 an einer echten Rückverdrahtung prüfen (Lage von a1, Maß 5,3 mm); Stifte a1/a32 kappen.
3. X11 steht in `bom.md`, `stueckliste.md`, `bestellung.md`.  Harting **09 03 164 6921** (Messerleiste, abgewinkelt, 64 Kontakte a+c, Raster 2,54, Lötstifte: auf der Herstellerseite gelesen, 2026-12-29).
   Die Maßzeichnung war nicht erreichbar: Lochabstand der Reihen, Bohrung und Maß 5,3 mm vor dem Bestellen der Platine mit ihr vergleichen.
4. Vorhandene PIO prüfen: an U201 gehört eine 4-MHz-Ausführung (UA855D, Z84C2004/06).
5. **Störimpuls an `SG0`/`SG1` beim Umschalten der Segmentbetriebsart: behoben 2026-12-28** im GAL SEGSEL (`gal_zeitterme.md` Z11), ohne Änderung der Platine.  `reserven.py` ist wieder ohne Befund.
   MUTOS läuft damit auf dem Netzmodell bei 4 und 8 MHz ohne Befund (`takt8.md`, Simulation).
6. **Netzmodell in a5120emu** am 2026-12-28 auf diese Platine und das neue SEGSEL gebracht.  Die Haltezeitverletzung an U603 (-0,2 ns) gibt es mit den neuen Leitungslängen nicht mehr;
   `EmNetzZeitlauf.BefundIdeStecker` und `GleichlaufImChip` verlangen jetzt null Verletzungen.
7. **R303, R304 = 680 Ohm** statt 1 kOhm, **U502 = ATF22V10C-7** für 7,37 und 8 MHz (2026-12-28, *gerechnet*): `ram4m.md`, `takt8.md`.
