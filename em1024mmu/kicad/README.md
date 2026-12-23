# EM1024/MMU: Schaltplan (KiCad 9)

Stand: 2026-12-23, **Entwurf 0.1**.  Platine: [`layout170/`](layout170/README.md), Verfahren: [`../doc/layout_verfahren.md`](../doc/layout_verfahren.md).  Öffnen: `em1024mmu.kicad_pro`.

**Nicht von Hand ändern.**  Alle Dateien hier außer dieser erzeugt `python3 -I tools/em1024/schaltplan.py schreiben` aus der Netzliste [`../schaltung/em1024mmu.net`](../schaltung/em1024mmu.net)
(KiCad-Format, einzige Quelle der Schaltung) und den Plätzen der Bausteine in `../schaltung/anordnung.json`; die Leitungen legt `tools/em1024/leitweg.py`.
Die GAL-Anschlüsse der Netzliste werden beim Einlesen gegen `../gal/*.pld` geprüft.  `python3 -I tools/em1024/netzliste.py zeigen U207` zeigt alle Anschlüsse eines Bausteins.

**Zeichenweise:** Auf einem Blatt ist jede Verbindung gezeichnet, Daten und Adressen als Busse (dicke Linien), Steuersignale als einzelne Leitungen; der Punkt ist eine Verbindung, eine Kreuzung ohne Punkt keine.
Fahnen führen auf andere Blätter, `[3,5]` dahinter nennt die Seiten.  Flipflops, Inverter und Treiberhälften sind einzeln gezeichnet (`U207A`, `U207B`); die Versorgungsanschlüsse
aller Schaltkreise stehen mit ihren Kondensatoren auf Blatt `power`.  Nur dort stehen Signale ohne gezeichnete Verbindung an Widerstandsnetzen und LEDs.  Seite 1 ist das Blockschaltbild.

| Blatt | Inhalt | Bezugszeichen |
|---|---|---|
| `bus` | Stecker X1, X2, Brücken, IODEC, KCTL, Datentreiber A11 | 1xx |
| `pio` | PIO, Attributspeicher, Latch B0H, 8/16- und INT-FF | 2xx |
| `ram` | RAMCTL, 1 MB SRAM, U880-Adress- und Datentreiber | 3xx |
| `cpu` | U8001, Takt, Adresslatch, STATUS, MODE, A33..A36 | 4xx |
| `mapper` | SEGSEL, MAPCTL, Abbildung, Schutz, Fehlerlatch | 5xx |
| `ide` | GIDE, 74HCT646, RTC, Batterie, IDE-Stecker | 6xx |
| `power` | Widerstandsnetze, LEDs, Messstifte, Abblockkondensatoren | 7xx |

Die Eigenschaft `Block` (K, Z, I) nennt den Bestückungsblock.

Die Platine hat gleichwertige Pins getauscht (`tools/em1024/tausch.py`).  Treiber, Register und RAMs sind deshalb in der Reihenfolge der **Signale** gezeichnet, nicht der Pinnummern;
ein getauschter Baustein hat ein eigenes Symbol (`74x245_U103`).

## Prüfungen

| Prüfung | Ergebnis 2026-12-23 |
|---|---|
| KiCad ERC (`kicad-cli sch erc --severity-all`) | 0 Verstöße |
| von KiCad exportierte Netzliste gegen `em1024mmu.net` (`schaltplan.py netzliste FILE`) | 172 Teile, 310 Netze, gleich |
| Verbindungen aus den gezeichneten Linien zurückgelesen, ohne KiCad (`tests/test_em1024mmu_zeichnung.py`) | gleich `em1024mmu.net` |
| Gehäuse: vorhanden, Lötaugen = Symbolanschlüsse, keine SMD (`schaltplan.py gehaeuse FPDIR SYMDIR`) | alle 35 Bauteiltypen |
| Anschlussnummern gegen KiCad-Symbole (74xx, AS6C4008, 62256, Oszillator) | gleich |
| Simulation der ganzen Karte an den Steckerpins (`tests/test_em1024mmu_schaltplan.py`) | bestanden; 12 von 12 künstlich vertauschten Leitungspaaren gefunden |

Die Simulation rechnet ohne echte Laufzeiten.  Das PIO-Modell ist vereinfacht (kein Interrupt, keine Betriebsarten).

## Herkunft der Anschlussbelegungen

* **X1:** TGL 37271/01 Tabelle 11, gleich mit dem Handbuch der EM256.  **X2:** Handbuch EM256 und K2526 (`/IEI1` C26, `/IEO1` A26).
* **Z8001:** Zilog-Handbuch Anhang A, gleich mit dem Symbol aus `tgtakaoka/kicad-library`.  **U855:** RFT-kicad-library.
* **74HCT646, RTC 72421, 71256:** Datenblätter.  **8K x 8 (IDT7164), Pin 26 = CS2, Pin 1 = NC:** nicht an einem Pinbild nachgeprüft.

## Stecker EFS 58

KiCad liefert keinen.  Fertig gibt es ihn in <https://github.com/boert/RFT-kicad-library> (Steckerleiste 304-58 TGL 29331/03).  Dort steht **keine Lizenz**, deshalb liegt hier ein
eigenes Footprint `em1024.pretty/EFS_304-58_TGL29331-03` mit denselben Maßen: Raster 2,5 mm, Reihen a und c im Abstand 5 mm, Befestigungslöcher 2,7 mm im Abstand 82,5 mm, Bohrung 1,0 mm.
Die TGL-Zeichnung selbst war nicht zu bekommen.  An der Originalkarte nachgemessen (2026-12-22): Lochabstand 82,5, Loch bis Steckkante 5, Loch bis zum ersten und letzten Stift 6,25 mm; das Footprint stimmt darin überein.
Ebenfalls gemessen: Loch bis zur ersten Stiftreihe 7,5, Reihenabstand 5, Stiftdicke 0,7 mm.  Reihe A liegt näher am Steckergesicht (TGL 37271/01 Bild 12); Gegenprobe mit dem Durchgangsprüfer vor der Bestellung: `../doc/konzept_v2.md` Abschnitt 7.

## Beim Schaltplan entschieden

* 74HCT240 und Attribut-SRAM treiben beim Schreiben denselben Bus, `/OE` des SRAM liegt fest auf L: das SRAM schaltet bei `/WE` = L selbst ab.
* Sechstes Widerstandsnetz, 4,7 kOhm an KD0..7: die nicht getriebenen Bits beim Rücklesen von AFH und B0H sollen 1 lesen (`FCH | Latch`).
* 33 Ohm in der CLK-Leitung; Vorwiderstand der LED RAM EIN 2,7 kOhm, weil sie direkt am PIO-Ausgang hängt.
* `CS1` der RTC liegt an +5 V: ohne Versorgung ist die Uhr gesperrt.
* Brücken: JP101/JP102 Interruptkette 1 (1-2) oder 2 (2-3), JP103/JP104 die jeweils andere durchschleifen, JP105 `/BAI`-`/BAO`, JP106 `/INT`, JP107 `/MEMDI`, JP108 `/IODI`, JP109 `/MDI`-`/MDO`, JP601 5 V für DOM.

## Offen

1. JP109: `/MDI` und `/MDO` am Koppelbus A17/C17 an der Originalkarte messen (Handbuch und Schaltplan widersprechen sich).
2. Batteriehalter: Footprint ist Keystone 103 (bedrahtet, liegend); der in `bom.md` genannte Halter ist nicht dagegen geprüft.
3. Footprint des Laufwerksanschlusses X4 (`TE_171826-4`) ist vorläufig: vor dem Layout nach der Zeichnung des Herstellers berichtigen.
4. Laufzeiten, `RDY` bei GIDE und `/IORQ`-Verlängerung wie `../doc/konzept_v2.md` Abschnitt 6.
