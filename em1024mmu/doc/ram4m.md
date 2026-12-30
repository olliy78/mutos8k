# EM1024 mit 4 MB: RAM-Platine statt der beiden DIP-RAMs

Stand 2026-12-28.  **Entwurf, nicht gebaut und nicht an Hardware geprüft.**

Statt der zwei AS6C4008 (512K x 8, DIP-32) sitzt eine kleine Platine mit zwei SRAMs 2M x 8 in den Fassungen von U302 und U303, oder sie wird statt der Fassungen eingelötet.
Mischen geht nicht: entweder zwei DIP-RAMs (1 MB) oder die RAM-Platine (4 MB).  Eine Karte ohne RAM-Platine bleibt, wie sie ist.

## Was sich ändert

| Ort | Änderung |
|---|---|
| Hauptplatine | zwei Lötaugen **TP301 (`MA20`)** und **TP302 (`MA21`)** in der Lücke zwischen U302 und U303, Bohrung 1,0 mm; sie bleiben bei 1 MB leer; dazu **R303** und **R304**, 680 Ohm (bis 2026-12-28 1 kOhm) |
| Schaltung | `MA20` = `PD3`, `MA21` = `PD4`: Bit 3 und 4 des Schutzbytes, sonst unbenutzt; außerhalb der abgebildeten Zyklen aus Port B0H Bit 3 und 4.  Kein zusätzlicher IC |
| GAL MAPCTL (U502) | eigene Fassung: `gal.py bauen --variante voll4m`.  Die übrigen GALs sind dieselben wie bei `voll` |
| JP301 | Stellung 1-2 (Auslieferung) |
| Software | nichts, solange die Bits 3 und 4 des Schutzbytes 0 sind: dann sieht sie 1 MB |

**Seitennummer:** 10 Bit = Bit 4 und 3 des Schutzbytes (ungerade Adresse im Tabellenfenster), dann das Rahmenbyte (gerade Adresse).  4 MB = 1024 Seiten zu 4 KB.

**Der U880 erreicht die ganzen 4 MB** (seit 2026-12-26, Auftrag des Inhabers): Port B0H **Bit 3 = `MA20`** (`SG4P`), **Bit 4 = `MA21`** (`SG5P`), dieselben Bitnummern wie im Schutzbyte.  Megabyte `m`, Segment `s` (0..15):

```
OUT (0B0H), (m << 3) | (s >> 2)       ; Bit 2 (DGO) und 7 (LED TEST) wie gewünscht
OUT (0A9H), ... | (s & 3)             ; wie bisher
```

* Die Bits 3 und 4 sind **nicht rücklesbar** (Bit 3 liest `/SEGT`): die Software merkt sich den Wert.
* `/RESET` löscht das Latch: nach dem Einschalten gilt das unterste Megabyte, wie bei 1 MB.
* **Solange der U8001 ohne Mapper arbeitet (`MAPEN` = 0), müssen beide Bits 0 sein**, sonst sieht auch er das andere Megabyte.  Mit `MAPEN` = 1 sind sie ihm gleichgültig.
* Mit 1 MB haben die Bits keine Wirkung.

## Woher MA20 und MA21 kommen

```
U206 Pin 5 (B0H Bit 3) --[R303 680]-+-- MA20 = PD3 -- TP301 -- RAM-Platine
                                    +-- U506 (Schutztabelle)
U206 Pin 6 (B0H Bit 4) --[R304 680]-+-- MA21 = PD4 -- TP302 -- RAM-Platine
                                    +-- U506 (Schutztabelle)
```

In abgebildeten Zyklen treibt die Schutztabelle und setzt sich gegen die Widerstände durch (*gerechnet* höchstens 7 mA; der 71256SA15 zieht laut Datenblatt 8 mA bei 0,4 V nach unten und treibt 4 mA bei 2,4 V, nötig sind dort 3,5 mA).
Kleiner als 680 Ohm darf der Wert deshalb nicht werden.  Bei anderen SRAMs an U506 diese beiden Ströme im Datenblatt nachsehen.  Sonst ist sie abgeschaltet, und das Latch bestimmt über die Widerstände.
Direkt verbinden geht nicht: ein 74HCT273 lässt sich nicht abschalten.  Bis 2026-12-26 saßen zwei Widerstände nach Masse auf der RAM-Platine; damit kam der U880 nur an das unterste Megabyte.
R303 und R304 dürfen auch bei 1 MB bestückt sein: dort treibt U506 dauernd, die Leitungen wertet niemand aus.  Bei `em256` bleiben sie leer.

## Warum MAPCTL eine eigene Fassung braucht

Auf der 1-MB-Karte treibt die Schutztabelle (U506) ihre Leitungen auch außerhalb der abgebildeten Zyklen; dort wertet sie niemand aus.  Mit 4 MB wären das zwei Adressleitungen mit zufälligem Pegel.
Die Fassung `voll4m` schaltet U506 deshalb außerhalb der abgebildeten Zyklen ab, `NOEPRO = MEMC*WIN*/RW + /MAPACT*/WIN + /MAPACT*/MEMC`; dann gilt das Latch.

* Mit dem **Standard-GAL** landen U880 und unabgebildete Zyklen in falschen Megabytes (*simuliert*, Gegenprobe in `tests/test_em1024mmu_schaltplan.py`).
* `PD5..PD7` schweben mit `voll4m` außerhalb der abgebildeten Zyklen; sie führen nur zu U508, der dann abgeschaltet ist.  `PV`, `PW`, `PX` halten die Pin-Keeper von U502.  Ob das auf der 1-MB-Karte stört, ist nicht untersucht: dort das Standard-GAL nehmen.

**Zeit der Widerstände** (*gerechnet*, 2,2 RC mit den Annahmen aus `laufzeiten.json` und den Leitungslängen): 94 ns, mit 1 kOhm waren es 138 ns.
* **Nach `OUT (0B0H)`:** neue Prüfung `K-MA20` in `laufzeit.py`: `MA20`, `MA21` stehen vor dem frühesten `/MREQ` des nächsten Zyklus.  163,6 von 227,0 ns, **Reserve 63 ns** (vom Takt des U8001 unabhängig).
  Mit einem U880 bei 4 MHz sind nur 165 ns erlaubt: **Reserve 1,4 ns**, mit 1 kOhm fehlten 42 ns.  Mehr brächte ein 74ACT273 an U206 (*angenommen* 12 ns Laufzeit: rund 31 ns Reserve), nicht vorgesehen.
* **Nach dem Abschalten der Tabelle** (Prozessorwechsel, Schreiben des Mapperregisters) braucht der Pegel dieselbe RC-Zeit; bis zum nächsten unabgebildeten Zugriff liegt mindestens ein ganzer E/A-Zyklus (*aus dem Ablauf gelesen*, 1 µs bei 4 MHz, 0,5 µs bei 8 MHz).
  Diesen Fall prüfen weder `laufzeit.py` noch das Netzmodell; am Aufbau an TP301 und TP302 nachmessen.

**Wiedereinschalten der Tabelle:** `MAPACT` fällt auch in jedem Zyklus ohne Speicherzugriff ab (E/A, Refresh, intern).  Im folgenden abgebildeten Zyklus muss U506 erst wieder treiben: Status -> `MEMC` -> `MAPACT` -> `NOEPRO` -> `/OE` von U506 -> `PV`, `PW` und `MA20`, `MA21`.
*Gerechnet* mit den Leitungslängen: an der engsten Stelle, der Schutzprüfung `Z-VIOL`, ist dieser Weg nach rund 180 ns fertig, nötig sind 250 ns.  Bestimmend bleibt dort `/MREQ` mit 18,0 ns Reserve (seit 2026-12-25 mit ungleichen Taktflanken gerechnet, vorher 25,9), deshalb erscheint der Weg nicht in der Tabelle.
Gegenprobe (2026-12-25, von Hand, kein fester Test): `NOEPRO` um 5 m verlängert ergibt mit `voll4m` bei `Z-VIOL` -3,2 ns und bei `Z-FAULT` -7,1 ns, mit `voll` ändert sich nichts; bis 1 m ändert sich keine Prüfung.

## Die RAM-Platine

Zweilagig, 41 x 42 mm mit ausgesparter Ecke über U408, Bestückung nur oben.  `../kicad/ram4m/` (Schaltplan und Platine), Schaltung als Daten: `../schaltung/ram4m.json`, Werkzeug `tools/em1024/ram4m.py`.

| Teil | Wert | Gehäuse |
|---|---|---|
| U1, U2 | Lyontek **LY62W20488ML-55LLI**, 2M x 8, 55 ns, 2,7 bis 5,5 V ([Datenblatt](https://www.lyontek.com.tw/pdf/lp/LY62W20488-1.1.pdf)) | TSOP2-44, 400 mil, Raster 0,8 mm |
| C1, C2 | 100 nF | 0805 |
| X1 | 32 runde Stifte 0,5 mm nach unten, Fassung U303 | Raster 2,54 mm |
| X2 | 10 runde Stifte nach unten, Fassung U302, **nur Pin 13 bis 22** | Raster 2,54 mm |
| X3, X4 | je ein Stift nach TP301 und TP302 | Bohrung 1,0 mm |

* Adressen, `/OE`, `/WE` und +5 V kommen nur aus der Fassung U303, aus U302 nur die Daten des oberen Bytes, sein `/CE` und Masse: 44 Stifte statt 66.
* Welche Adress- oder Datenleitung an welchem gleichartigen Pin des RAMs liegt, ist für ein RAM egal und nach kurzen Bahnen gewählt; U1 und U2 sind verschieden belegt.
* Höhe: die Platine liegt über den Kondensatoren C713 und C720 und über U408 frei, weil sie dort ausgespart ist.  R301, R302 und JP301 sind flach.  *Gemessen* an den Umrissen im Layout, nicht am Muster.
* Preis der RAMs: je rund 16 bis 26 USD (Suche 2026-12-25; Farnell, Memphis).  Andere 2M x 8 mit 5 V waren abgekündigt oder unsicher (Infineon CY62167).

**Aufbau:** Stifte in die Fassungen stecken, Platine auflegen, dann löten, so stehen sie gerade.  Für TP301 und TP302 zwei Drahtstifte in die Hauptplatine löten oder dort eine einzelne Buchse einsetzen.

## Geprüft

*Simuliert* (Logik der ganzen Platine mit den Bits der GAL-Dateien, `tests/test_em1024mmu_schaltplan.py`): jede Leitung der 10-Bit-Seitennummer wählt eigenen Speicher, Schreiben, Lesen und Schreibschutz auch oberhalb von 1 MB;
unabgebildete Zyklen und U880-Fenster sehen die Tabelle nicht, auch wenn alle Einträge die Bits 3 und 4 gesetzt haben; der U880 schreibt und liest in jedem der vier Megabytes, und der U8001 findet dieselben Zellen über den Mapper, egal was in B0H steht.
*Simuliert mit Laufzeiten* (Netzmodell in a5120emu, `EmNetzZeitlauf.U880ErreichtJedesMegabyte`): dasselbe mit Zugriff unmittelbar nach dem `OUT`, je 60 Würfe `ecken` und `zufall`, dazu `lang` und `kurz`, bei 4 und 8 MHz; keine Zeit verletzt.  Die RC-Zeit ist im Modell enthalten.

*Gerechnet* (`laufzeit.py --variante voll4m --leitungen ...`): 67 Prüfungen, keine negativ, sonst dieselben Reserven wie mit 1 MB.  `MA20` und `MA21` kommen direkt aus der Schutztabelle und sind nie der längste Weg.
Die Bahnen auf der RAM-Platine sind darin nicht enthalten (längstes Signal `NOEM`, 58 mm, mit den Annahmen der Rechnung rund 1 ns).

*Geprüft* (KiCad 10.0.9): RAM-Platine ohne offene Verbindung und ohne Abstandsfehler; einzige Meldung (außer den Hinweisen auf die eigene Bibliothek) ist ein Masse-Lötauge mit nur einem Steg zur Fläche; `ram4m.py pruefen` vergleicht Stifte, Lage und Netze mit der Hauptplatine und die RAM-Pins mit dem Datenblatt.

*Gelesen:* der MUTOS-plus-Kernel (`mapinit.s`) schreibt alle 512 Einträge des Kontexts 0 mit den Schutzbytes 00H, 01H oder 03H, läuft also unverändert im ersten Megabyte.  Mit der RAM-Platine **nicht** ausprobiert sind Kernel und EMTEST.

## Offen

* Emulator: 4 MB mit `--em em1024+mapper+4m` (Plan 71 C2); das Netzmodell kennt sie als Bestückung `voll4m`.
* EMTEST und der Kernel von MUTOS-plus nutzen 4 MB (Plan 71), beides nur im Emulator geprüft; `mutos_io` und eine RAM-Disk unter CP/A müssten B0H Bit 3 und 4 mitführen.
* Hardware: nichts gebaut.
