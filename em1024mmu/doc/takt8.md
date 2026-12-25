# U8001 mit 7,37 oder 8 MHz

Stand: 2026-12-25.  Die 16-Bit-Seite der Karte läuft schneller, die 8-Bit-Seite (U880, 2,4576 MHz) bleibt unverändert.
**Alles hier ist gerechnet oder simuliert, nichts an Hardware gemessen.**  Die Grundbestückung bleibt 4 MHz.

## Ergebnis

| Takt | Karte voll, voll4m | Bestückung em256, 2 x 128K | em256, 2 x 512K |
|---|---|---|---|
| 4 MHz | freigegeben | freigegeben | freigegeben |
| 7,3728 MHz | Rechnung ohne negative Reserve, knapp | ebenso | ebenso (0,1 ns) |
| 8 MHz | Rechnung ohne negative Reserve, sehr knapp | ebenso | **nicht freigegeben** (`Z-SG-HOLD` -0,5 ns) |
| 10 MHz | **geht nicht**, 8 Prüfungen negativ, bis -19,7 ns | nicht gerechnet | nicht gerechnet |

**Empfehlung:** erst mit 4 MHz in Betrieb nehmen, dann umrüsten.  Zwischen 7,37 und 8 MHz unterscheiden sich vor allem Buswechsel und Segment-Latch (rund 5 ns).

## Was geändert wird

Keine Änderung an der Platine, kein zusätzlicher IC; alles sitzt in den vorhandenen Fassungen.

| Platz | 4 MHz | 7,37 und 8 MHz |
|---|---|---|
| U401 | U8001 (4 MHz) | **Z8001 der 10-MHz-Sorte**; mit der 6-MHz-Sorte ist der Zyklus zu kurz |
| Oszillator | 16 MHz | 29,4912 MHz oder 32 MHz (Teiler durch 4 auf der Karte) |
| U301, U409, U501, U502 | ATF22V10C-15 | ATF22V10C-7, derselbe Inhalt |
| U204 | 74HCT240 | 74ACT240 |
| U407, U408 | 74HCT573 | 74ACT573 |
| U414 | 74HCT574 | 74ACT574 |
| U507, U508 | 74HCT245 | 74ACT245 |

U501 und U502 brauchen die Terme vom 2026-12-25 (`[Z9]`, `gal_zeitterme.md`), und zwar **beide zusammen**.  Sie gelten auch für 4 MHz und vergrößern dort die kleinste Reserve des Segment-Latches von 2,7 auf 17,0 ns.
Bei 8 MHz ist jedes Teil nötig, bei 7,37 MHz rechnerisch nicht U204, U301 und U409 (jeweils einzeln betrachtet).  Simuliert ist nur die ganze Liste.
Die ACT-Typen schalten steiler: auf der zweilagigen Platine die Versorgung an diesen Plätzen mit dem Oszilloskop ansehen.

## Bedingung an den Takt (vor dem Betrieb messen)

CLK kommt aus dem Teiler U403 (74ACT74).  Dessen beide Flanken dürfen laut Datenblatt verschieden schnell sein, mit der Last der Leitung um bis zu 7,9 ns.  Fällt CLK zu spät, kommt `/MREQ` zu spät für die Schutzprüfung.

**An TP704 messen, H-Phase bei 1,5 V:** höchstens **73 ns** bei 7,37 MHz, höchstens **63 ns** bei 8 MHz (Mitte: 67,8 und 62,5 ns).
Das Datenblatt allein lässt 75,7 und 70,4 ns zu, die Rechnung ist ohne diese Messung also **nicht** abgeschlossen: bei 8 MHz wären `Z-VIOL` und `Z-VIOL-E` negativ.
Bei 8 MHz bleiben nur 0,5 ns über der Mitte.  Hält ein 74ACT74 das nicht ein, ein anderes Exemplar nehmen oder auf 7,37 MHz gehen.

## Reserven

*Gerechnet* mit `tools/em1024/laufzeit.py --tempo 7|8 --leitungen em1024mmu/kicad/layout170/leitungen.json`, schlechtester Fall in ns, 65 Prüfungen (em256: 47):

| Prüfung | Bedeutung | 4 | 7,37 | 8 | 10 (Versuch) |
|---|---|---|---|---|---|
| `Z-VIOL`, `Z-VIOL-E` | Schutzverletzung am Flipflop VT | 18,0 | 1,0 | 0,4 | -19,5 |
| `Z-CLK-W` | kürzeste H- und L-Phase | 12,1 | 2,1 | 2,1 | 2,1 |
| `Z-OVL-BD` | RAM gibt BD frei, bevor die CPU treibt | über 25 | 9,7 | 4,4 | -8,1 |
| `Z-SN-SU` | Segment-Latch vor `/AS` eingestellt | 17,0 | 9,8 | 4,5 | -8,0 |
| `Z-FAULT` | Fehlerlatch | 52,5 | über 10 | 5,3 | -19,7 |
| `K-INTA` | Interruptquittung, nur U880-Seite | 5,4 | 5,4 | 5,4 | 5,4 |

em256: `Z-SG-HOLD` 0,9 (7,37 MHz) und 0,3 ns (8 MHz), `Z-SN-SU` und `Z-SG-OE` 7,9 und 2,6 ns.

**Was eine zu kleine Reserve bei `Z-VIOL` hieße** (*aus der Schaltung gelesen*): der Verstoß wird erst einen Takt später erkannt.  Das Schreiben sperrt `SEL16` davon unabhängig; falsch werden könnten Fehlerwort und Zeitpunkt der Meldung.

## Zeiten der CPU

`tools/em1024/tempo.py` enthält die Kennwerte des Z8001 für 4, 6 und 10 MHz (Zilog Data Book 1988) und die Formeln für einen langsameren Takt; `laufzeiten.json` (`tempo`) die daraus gerechneten Werte.
Die Tests vergleichen beide.

*Angenommen:* H- und L-Phase mindestens eine halbe Periode weniger 10 ns; die CPU treibt nach `/BUSACK` einen Takt später (`Z-BACK`); die Bedingung an die H-Phase.
**Widerspruch im Datenbuch:** Kennwert 48 bei 10 MHz hat in Formel und Tabelle verschiedene Werte; genommen ist der strengere.

## Simulation

Netzmodell der Platine mit Laufzeiten (Projekt a5120emu, Entwurf 53, Abschnitt 8.9).  Buszeiten und Bauteile kommen für jeden Takt aus denselben Daten.

| Lauf mit Netzmodell, Laufzeiten in Fenstern (2000 von je 60000 Zyklen) | Zyklen | davon mit Zeiten |
|---|---|---|
| MUTOS 8000 bis zur Shell, 8 MHz, `lang` | 91.970.855 | 3.066.000 |
| dasselbe, 8 MHz, `zufall,saat=3,neu=500` | 91.970.855 | 3.066.000 |
| dasselbe, 7,37 MHz, `zufall,saat=5,neu=500` | 92.334.911 | 3.078.000 |
| dasselbe, 4 MHz mit den neuen Termen, `zufall,saat=3,neu=500` | 94.429.002 | 3.148.000 |
| dasselbe in der Bestückung em256, 8 MHz, `zufall,saat=3,neu=500` | 91.970.855 | 3.066.000 |
| EM1024-Kernel `plus-k0` (mit Mapper) und Arbeitstests, 8 MHz, `zufall,saat=3,neu=500` | läuft noch | |

In allen fertigen Läufen 0 Abweichungen, 0 Konflikte, 0 Verletzungen (2026-12-25).

* **Gezielte Zyklusfolgen** (`Takt/EmNetzZeitlauf.*`, `Takt/EmNetzEm256Takt.*`): je 200 Würfe `ecken` und `zufall` bei 4, 7,37 und 8 MHz, dazu `lang` und `kurz`; Daten, Schutz und Fehlerwort richtig, keine Zeit verletzt.
* **Ohne Netzmodell, 8 MHz:** `plus-k0` auf `em1024+mapper` (zufälliger Einschaltzustand) und `plus-p6` auf `em256`, beide mit Arbeitstests; EMTEST vollständig, auch alle Fälle mit eingebautem Fehler (`EMTEST_MHZ=8`).

Die Fenster treffen nicht jede Zyklusfolge, dafür sind die gezielten Folgen da.

## Gegenproben

* Jeweils nur ein Platz mit dem alten Teil, 8 MHz (*gerechnet*): jedes Mal wird mindestens eine Prüfung negativ, von -2,2 ns (U409) bis -25,8 ns (U507, U508).
* Latch in SEGSEL dauernd offen (`EmNetzZeitlauf.SegmentLatchNieZuFaelltAuf`): Schreibzugriffe landen falsch, bei allen Takten bemerkt.
* Künstlich verlangsamte Bausteine (`reserven.py --sonde --tempo 8`): die Simulation bemerkt alle acht Gruppen, nie früher als die Rechnung.
* `reserven.py --tempo 8`: gemessene Reserven nie unerklärt kleiner als gerechnete.

## Grenzen

* **Nicht simuliert:** Störimpulse durch Leitungsreflexion, Versorgungseinbrüche, Temperatur außerhalb der Datenblattwerte.
* **`INT16`-Impuls:** der Kernel erzeugt ihn mit einer Befehlsfolge, bei 8 MHz ist er halb so lang (4,75 -> 2,38 µs, *gerechnet*).  Das sind 5,8 PIO-Takte; der Emulator prüft die Mindestbreite nicht.
* **Software mit Warteschleifen** auf der 16-Bit-Seite läuft schneller ab.  MUTOS nimmt die Zeit aus Interrupts (*nur Boot und Arbeitstests geprüft*).
* **Strom:** *geschätzt* 0,3 bis 0,4 A mehr an +5 V.

## Inbetriebnahme

1. Karte mit 4-MHz-Bestückung und den neuen GAL-Inhalten für U501 und U502 prüfen (EMTEST, MUTOS).
2. Alle Teile der Liste tauschen, dazu den Oszillator mit 29,4912 MHz.
3. H-Phase an TP704 messen, Grenze oben.
4. EMTEST, auch im Dauerlauf, danach MUTOS mit Plattenarbeit.
5. Erst dann 32 MHz einsetzen und 3. und 4. wiederholen.
