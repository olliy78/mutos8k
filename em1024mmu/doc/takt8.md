# U8001 mit 7,37 oder 8 MHz

Stand: 2026-12-28.  Die 16-Bit-Seite der Karte läuft schneller, die 8-Bit-Seite (U880, 2,4576 MHz) bleibt unverändert.
**Alles hier ist gerechnet oder simuliert, nichts an Hardware gemessen.**  Die Grundbestückung bleibt 4 MHz.

## Ergebnis

| Takt | Karte voll (1 MB), voll4m (4 MB) | em256, 2 x 128K oder 2 x 512K |
|---|---|---|
| 4 MHz | freigegeben | freigegeben |
| 7,3728 MHz | Rechnung ohne negative Reserve | ebenso |
| 8 MHz | Rechnung ohne negative Reserve, knappste Zeiten 1,3 ns (Taktbreite) und 2,3 ns | ebenso, 1,3 und 2,3 ns, mit 512K 1,0 ns |
| 10 MHz | **geht nicht** (`Z-SEGT`, `Z-SN-SU`, `Z-OVL-BD`, `Z-BACK` negativ) | nicht gerechnet |

**Empfehlung:** erst mit 4 MHz in Betrieb nehmen, dann umrüsten.

## Was geändert wird

**Einkauf seit 2026-12-30:** alle acht GALs als ATF22V10C-7 (Wahl des Inhabers, eine Sorte).  *Gerechnet:* keine Prüfung negativ bei 8 MHz, am A5120 und mit Z80A-Buswerten, je 1 MB, 4 MB, em256.

Kein zusätzlicher IC; alles sitzt in den vorhandenen Fassungen.  Die Platine braucht mindestens den Stand vom 2026-12-25 (U509 am fallenden CLK, `gal_zeitterme.md` Z10, und JP401).

| Platz | 4 MHz | 7,37 und 8 MHz |
|---|---|---|
| U401 | U8001 (4 MHz) | **Z8001 der 10-MHz-Sorte**; mit der 6-MHz-Sorte ist der Zyklus zu kurz |
| JP401 | 4 MHz | 8 MHz, siehe unten |
| U402, Oszillator | 16 MHz | 8 MHz: 16 MHz bleibt; 7,37 MHz: 14,7456 MHz |
| U301, U409, U501, U502 | ATF22V10C-15 | ATF22V10C-7, derselbe Inhalt |
| U204 | 74AHCT240 | bleibt (*gerechnet* 2026-12-28; vor dem Wechsel auf AHCT war ein 74ACT240 nötig) |
| U414 | 74HCT574 | 74ACT574 |
| U507, U508 | 74HCT245 | 74ACT245 |

U501 und U502 brauchen die Terme vom 2026-12-25 (`[Z9]`, `[Z10]`), und zwar **beide zusammen**.
Bei 8 MHz ist jedes Teil der Liste nötig, nur U502 nicht: mit der Sorte -15 ist auch keine Prüfung negativ.  Seit 2026-12-28 ist dort trotzdem -7 vorgesehen, weil es die Reserven vergrößert (*gerechnet*, 8 MHz):
`Z-OVL-TAB` 5,5 -> 13,0 ns, `Z-VIOL` 20 -> 35 ns, `Z-VIOL-E` 20 -> 38 ns; keine Reserve wird kleiner.  Die schnellen Teile laufen auch mit 4 MHz (*gerechnet*, kleinste Reserve ohne `Z-VIOL-H` 2,2 ns): eine umgerüstete Karte braucht für 4 MHz nur JP401 umgesteckt.
Die ACT-Typen schalten steiler: auf der zweilagigen Platine die Versorgung an diesen Plätzen mit dem Oszilloskop ansehen.

## Bedingungen

* **Taktbreite:** keine mehr.  Bis 2026-12-25 musste die H-Phase an TP704 gemessen werden; mit der späteren Abtastung reichen die Datenblattgrenzen des 74ACT74 (auch em256).
* **`/MREQ` frühestens 1 ns nach CLK** (*angenommen*, nicht im Datenbuch): sonst Fehlalarm des Speicherschutzes in seltenen Grenzfällen, bei jedem Takt.  Durch den Aufbau des U8001 gegeben, Begründung `gal_zeitterme.md` Z10.

## Reserven

*Gerechnet* mit `tools/em1024/laufzeit.py --tempo 7|8 --leitungen em1024mmu/kicad/layout170/leitungen.json`, schlechtester Fall in ns, 66 Prüfungen (em256: 47):

| Prüfung | Bedeutung | 4 | 7,37 | 8 |
|---|---|---|---|---|
| `Z-CLK-W` | kürzeste H- und L-Phase | 12,2 | 1,3 | 1,3 |
| `Z-SEGT` | Anforderung `/SEGT` am U8001 | 36 | 8,5 | 3,2 |
| `Z-OVL-BD` | RAM gibt BD frei, bevor die CPU treibt | 44 | 9,4 | 4,1 |
| `Z-SN-SU` | Segment-Latch vor `/AS` eingestellt | 17,1 | 9,9 | 4,6 |
| `Z-SN-HOLD` | Segment-Latch zu, bevor SN ungültig wird | 33 | 7,6 | 2,3 |
| `K-INTA` | Interruptquittung, nur U880-Seite | 5,5 | 5,5 | 5,5 |
| `Z-OVL-TAB` | Tabellenpuffer geben BD frei, bevor die CPU treibt | 14 | 18 | 13 |
| `Z-VIOL`, `Z-VIOL-E` | Schutzverletzung am Flipflop VT (7,37 und 8 MHz mit U502 -7) | 120 | 48 | 35 |
| `Z-VIOL-H` | Fehlalarm in T1, mit der Annahme 1 ns | 0,4 | 0,3 | 0,3 |

`Z-CLK-W` misst gegen eine selbst gesetzte Grenze (halbe Periode weniger 10 ns, daraus sind die CPU-Zeiten gerechnet).  Der Z8001 selbst verlangt nur 40 ns, bei 8 MHz sind es mindestens 53,8.
`Z-VIOL-H` ist mit der Annahme 1 ns gerade erfüllt: jede längere Leitung an `NCLK` macht sie negativ.

em256 bei 8 MHz: `Z-SN-SU` und `Z-SG-OE` je 2,8 ns mit 128K und **1,0 ns** mit 512K, `Z-SG-HOLD` 2,6 ns (Platine vom 2026-12-28; vorher alle 2,6).
**`Z-SG-HOLD` berichtigt:** 0,3 ns (512K: -0,5) galten für einen Weg über `WIN`, das in dieser Fassung immer L ist; 8,2 ns galten nur mit gemessener Taktbreite.
Jetzt zählt der Weg durch das GAL ohne die Last am Ausgang, denn der Ausgang ändert seinen Pegel beim Halten nicht.
**Last eines Jumperstifts:** 3 pF (*angenommen*, üblich sind 1 bis 2), nicht 8 pF wie ein Eingang.  Das bringt an den Taktleitungen 1 ns.

**Was eine zu kleine Reserve bei `Z-VIOL` hieße** (*aus der Schaltung gelesen*): der Verstoß wird erst einen Takt später erkannt.  Das Schreiben sperrt `SEL16` davon unabhängig; falsch werden könnten Fehlerwort und Zeitpunkt der Meldung.

## Zeiten der CPU

`tools/em1024/tempo.py` enthält die Kennwerte des Z8001 für 4, 6 und 10 MHz (Zilog Data Book 1988) und die Formeln für einen langsameren Takt; `laufzeiten.json` (`tempo`) die daraus gerechneten Werte.
Die Tests vergleichen beide.

*Angenommen:* H- und L-Phase mindestens eine halbe Periode weniger 10 ns; die CPU treibt nach `/BUSACK` einen Takt später (`Z-BACK`); `/MREQ` frühestens 1 ns nach CLK.
**Widerspruch im Datenbuch:** Kennwert 48 bei 10 MHz hat in Formel und Tabelle verschiedene Werte; genommen ist der strengere.

## Simulation

Netzmodell der Platine mit Laufzeiten (Projekt a5120emu, Entwurf 53, Abschnitt 8.9); Aufrufe: [`werkzeuge.md`](werkzeuge.md).  Buszeiten und Bauteile kommen für jeden Takt aus denselben Daten.

Systemläufe mit der Karte `EM` als Vergleich, Laufzeiten gewürfelt, Fenster von 2000 je 60000 Zyklen:

| Lauf | Schaltung | Takt | verglichene Zyklen je Lauf | davon mit Laufzeiten | Abweichungen, Konflikte, verletzte Zeiten |
|---|---|---|---|---|---|
| MUTOS bis zur Shell: `em256`, 1 MB, 4 MB | mit X11, SEGSEL Z11, U502 -7, R303/R304 680 Ohm (2026-12-28) | 4 und 8 MHz | 94,4 und 92,0 Mio. | 3,15 und 3,07 Mio. | 0 |
| MUTOS bis zur Shell: `em256`, 1 MB, 4 MB | vor X11 (2026-12-26) | 8 MHz | 92,0 Mio. | 3,07 Mio. | 0 |
| MUTOS bis zur Shell: `em256`, 1 MB, 4 MB | vor JP401 | 4 und 8 MHz | 92 bis 94 Mio. | rund 3,1 Mio. | 0 |
| K0-Arbeitstests 4, 5: 1 MB, 4 MB | vor JP401 | 4 und 8 MHz | 379 bis 384 Mio. | 12,6 bis 12,8 Mio. | 0 |
| K0-Arbeitstest 8: 1 MB | mit JP401, vor R303/R304 | 4 und 8 MHz | 454 bis 462 Mio. | 15,1 bis 15,4 Mio. | 0 |
| K0-Arbeitstests 9, 11: 1 MB | mit JP401, vor R303/R304 | 4 und 8 MHz | 505 bis 522 Mio. | 16,8 bis 17,4 Mio. | 0 |
| K0-Arbeitstests 1-3, 6, 7, 10, 12-14: 1 MB, 4 MB | endgültig (2026-12-26) | 8 MHz | 308 bis 336 Mio. | 10,3 bis 11,2 Mio. | 0 |

*Nicht gelaufen:* die K0-Arbeitstests mit der Platine vom 2026-12-28 (die Läufe oben mit "endgültig" sind vom Stand vor X11).  Die Software kennt nur 1 MB, die oberen 3 MB prüfen nur die gezielten Folgen.

* **Gezielte Zyklusfolgen** (`Takt/EmNetzZeitlauf.*`, `Takt/EmNetzEm256Takt.*`): je 200 Würfe `ecken` und `zufall` bei 4, 7,37 und 8 MHz (4 MB: 4 und 8), dazu `lang` und `kurz`; Daten, Schutz und Fehlerwort richtig, keine Zeit verletzt.
* **Ohne Netzmodell, 8 MHz:** `plus-k0` auf `em1024+mapper` (zufälliger Einschaltzustand) und `plus-p6` auf `em256`, beide mit Arbeitstests; EMTEST vollständig, auch alle Fälle mit eingebautem Fehler (`EMTEST_MHZ=8`).

Die Fenster treffen nicht jede Zyklusfolge, dafür sind die gezielten Folgen da.

## Gegenproben

* Jeweils nur ein Platz mit dem alten Teil, 8 MHz (*gerechnet*): jedes Mal wird mindestens eine Prüfung negativ, `tests/test_em1024mmu_tempo.py`.
* Latch in SEGSEL dauernd offen (`EmNetzZeitlauf.SegmentLatchNieZuFaelltAuf`): Schreibzugriffe landen falsch, bei allen Takten bemerkt.
* Künstlich verlangsamte Bausteine (`reserven.py --sonde --tempo 8`): die Simulation bemerkt alle acht Gruppen, nie früher als die Rechnung.
* `reserven.py --tempo 8`: gemessene Reserven nie unerklärt kleiner als gerechnete.

## Grenzen

* **Nicht simuliert:** Störimpulse durch Leitungsreflexion, Versorgungseinbrüche, Temperatur außerhalb der Datenblattwerte.
* **`INT16`-Impuls:** der Kernel erzeugt ihn mit einer Befehlsfolge, bei 8 MHz ist er halb so lang (4,75 -> 2,38 µs, *gerechnet*).  Das sind 5,8 PIO-Takte; der Emulator prüft die Mindestbreite nicht.
* **Software mit Warteschleifen** auf der 16-Bit-Seite läuft schneller ab.  MUTOS nimmt die Zeit aus Interrupts (*nur Boot und Arbeitstests geprüft*).
* **Strom:** siehe nächster Abschnitt.

## Stromaufnahme

Volle Karte, 1 MB, 8 MHz, alle acht GALs ATF22V10C-7 (2026-12-30).  **Geschätzt, nichts gemessen**; aus Datenblättern stammen nur die genannten Werte.

| Gruppe | typisch | höchstens | Grundlage |
|---|---|---|---|
| 8 x ATF22V10C-7 | 0,68 A | 1,20 A | Datenblatt 0735P: Ruhestrom typisch 85 mA, mit Takt 15 MHz höchstens 150 mA (-15: 65 und 90 mA) |
| Z8001, 10-MHz-Sorte | 0,25 A | 0,40 A | Höchstwert Zilog Z8001/Z8002 Product Specification; typisch *geschätzt* |
| 3 x 71256SA15 | 0,24 A | 0,45 A | Höchstwert 150 mA je Stück (Datenblatt IDT, nur über Websuche gelesen); typisch *geschätzt* |
| 5 x 74ABT245 | 0,05 A | 0,15 A | *geschätzt* |
| übrige Logik (HCT, ACT) | 0,07 A | 0,20 A | *geschätzt* |
| 2 x AS6C4008, PIO | 0,09 A | 0,22 A | *geschätzt* |
| Oszillator, LEDs, Widerstände | 0,05 A | 0,09 A | *geschätzt* |
| **Karte** | **1,4 A** | **2,7 A** | |
| CF-Karte | 0,1 A | 0,5 A | *geschätzt*; Höchstwert `konzept_v2.md` |
| **mit CF-Karte** | **1,5 A** | **3,2 A** | |

* **Spannungsabfall auf der Platine** (*gerechnet*, `layout/messen.py`, `em1024_versorgung.kicad_pcb`): mit den Strömen aus `strom.py` (GAL 90 mA, zusammen 2,2 A) 151 mV auf +5 V und 14 mV auf Masse;
  mit 150 mA je GAL (2,7 A) 182 und 18 mV.  Bei 3,2 A *überschlagen* zusammen 0,24 V.
* **Am Busstecker** sind deshalb im ungünstigsten Fall 5,0 V nötig, bei typischem Strom rund 4,9 V: GALs und CPU verlangen mindestens 4,75 V.  Unter Last an U502 nachmessen.
* **+5 V liegt an vier Kontakten** (X1 A29, C29; X2 A1, C1), bei 3,2 A also im Mittel 0,8 A.  Der Spannungsabfall oben ist nur mit der Einspeisung an X1 gerechnet.
  Das Netzteil des A5120 ist *nicht geprüft*; das Original-EM256 nimmt laut Handbuch 2,05 A auf (`einbau_a5120.md`).

## Zwischen 4 und 8 MHz wechseln: JP401

Stiftleiste 2 x 3 zwischen U403 und U509, zwei Kurzschlussbrücken.  Der Oszillator bleibt 16 MHz.

| Stellung | Brücken | Takt des U8001 | Takt von U509 |
|---|---|---|---|
| **4 MHz** (Auslieferung), rechte Seite | 1-3 und 2-4 | U403 2Q (Oszillator / 4) | U403 /2Q (`DIVB`) |
| 8 MHz, linke Seite | 3-5 und 4-6 | U403 1Q (Oszillator / 2) | U403 /1Q (`DIVA`) |

* **Immer beide Brücken auf derselben Seite**, sonst tastet der Speicherschutz zum falschen Zeitpunkt ab.  Treiber gegen Treiber gibt es auch dann nicht (*aus der Schaltung gelesen*).
* **Nur bei ausgeschaltetem Rechner umstecken.**  Ohne Brücken hat der U8001 keinen Takt.
* **8 MHz nur mit den Teilen aus der Tabelle oben.**  Eine umgerüstete Karte läuft in beiden Stellungen, eine 4-MHz-Karte nur in der rechten.
* Die GALs sind nicht beteiligt, ihr Inhalt ist für beide Stellungen derselbe.
* 7,3728 MHz: Oszillator 14,7456 MHz, Stellung 8 MHz.  Die rechte Stellung ergibt dann 3,6864 MHz.
* **Preis:** die erste Teilerstufe treibt in der Stellung 8 MHz zusätzlich die zweite, und die Taktleitungen sind länger.  `Z-CLK-W` sinkt dadurch von 3,0 auf 1,3 ns, `Z-SEGT` von 3,4 auf 2,9 ns.
  Mit 32 MHz und der rechten Stellung geht es weiterhin, mit den alten Reserven bis auf rund 1 ns.

## Inbetriebnahme

1. Karte mit 4-MHz-Bestückung und den neuen GAL-Inhalten für U501 und U502 prüfen (EMTEST, MUTOS).
2. Alle Teile der Liste tauschen, dazu den Oszillator mit 29,4912 MHz.
3. CLK an TP704 ansehen (saubere Flanken, 0 bis VCC).
4. EMTEST, auch im Dauerlauf, danach MUTOS mit Plattenarbeit.
5. Erst dann 32 MHz einsetzen und 3. und 4. wiederholen.

Nachtrag 2026-12-27: `INT16`-Impuls ab `plus-p9` / `plus-m8-em1024` mit vier `nop`, bei 8 MHz 5,0 us (*gerechnet*).
