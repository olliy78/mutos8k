# Einbau der EM1024/MMU in einen A5120

Stand: 2026-12-30.  **Ergebnis:** EM1024 auf Platz 1, OPS von Platz 1 auf Platz 7.  An der Rückverdrahtung ist nichts zu ändern.
Gilt für den unten beschriebenen Rahmen mit 7 Plätzen; andere Rahmen vorher nachmessen (Abschnitt 6).  Am Gerät noch nicht erprobt.

## 1. Bestückung (Plätze von links)

| Platz | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| A5120 (Rechner des Inhabers) | OPS K3526 | AFS K5122 | ASS K8025 | ZRE K2526 | ABS K7024 | frei | frei |
| **mit EM1024** | **EM1024** | AFS | ASS | ZRE | ABS | frei | **OPS** |
| A5120.16 ab Werk (Handbuch EM, 1.1) | ASS | U8001 | EM-RAM | ZRE | ABS | AFS | OPS |

Die Werksfolge des A5120.16 nicht nachstecken: sie setzt eine andere Verdrahtung voraus (*Schluss*).

## 2. Rückverdrahtung des Rahmens

*Vom Inhaber am Gerät abgelesen (2026-12-30).*  X1 ist parallel gedruckt, ausgenommen die beiden Ketten.
Reihe A liegt zu den Laufwerken hin, Reihe C (in manchen Unterlagen B) zum Bildschirm.

**Interruptkette, X1 Kontakt 10** (C10 = `/IEI`, Eingang; A10 = `/IEO`, Ausgang):

* gedruckt: C10 von Platz n mit A10 von Platz n+1;
* gewickelt: A10 von Platz 1 mit C10 von Platz 7; Brücken A10-C10 an den leeren Plätzen 6 und 7.

```
ZRE(4) A10 -> (3) -> (2) -> (1) A10 == langer Draht ==> C10 (7) Brücke -> (6) Brücke -> (5) -> ZRE(4) C10 (CTC)
```

Der Ring ist geschlossen, Platz 1 liegt darin und hat keine Brücke.  Die OPS reicht die Kette also auf der Karte durch, sonst liefe der Rechner nicht (*Schluss*).

**DMA-Kette, X1 Kontakt 27** (C27 = `/BAI`, A27 = `/BAO`): gleich aufgebaut, mit Brücken an 6 und 7, aber der lange Draht geht von C27 (7) nach A27 (2).  Platz 1 ist ausgelassen:
C27 hängt als Stichleitung an A27 (2), A27 ist offen.  Ohne Bedeutung, die EM1024 fordert den Bus nie an (`/BUSRQ` nicht angeschlossen).

**Koppelbus X2** (*vom Inhaber abgelesen, 2026-12-30*; Signalnamen aus der Betriebsdokumentation K2526, 4.3):

| Kontakte | Verbindung | Signale |
|---|---|---|
| 2, 3 | gedruckt, parallel über alle 7 Plätze | gestützte Speicherspannungen |
| C7, C20 | ebenso | `/IEP`, `SA` |
| 21 | ebenso | `/MEMDI1` (A), `/MEMDI2` (C) |
| 22 | ebenso | `/SUE` (C) |
| 23, 24, 25 | ebenso | Takte des CTC der ZRE (`CLK/TRG`, `ZC/TO`) |
| 26 | Kette, Brücken an den Plätzen 6 und 7; ob Platz 1 darin liegt, ist noch nicht abgelesen | zweite Interruptkette: C26 = `/IEI1`, A26 = `/IEO1` |

**Platz 5 und 6** sind an X2 zusätzlich an allen Kontakten 1:1 verbunden (26 als Kette).  *Vermutet:* für Bildschirmsteuerungen aus zwei Karten (K7023).
Für die OPS wird deshalb Platz 7 genommen: dort ist sie nicht mit den freien Kontakten der ABS verbunden, und das Handbuch sieht den Speicher beim A5120.16 ebenfalls auf 7 vor.
Ein Konflikt auf Platz 6 ist nicht bekannt, die Stromlaufpläne von K3526 und K7024 sind darauf nicht durchgesehen.

Die OPS findet damit auf jedem Platz dieselben Signale vor.  Die EM1024 ist an 2, 3 und 20 bis 25 sowie C7 nicht angeschlossen; Kontakt 26 reicht sie mit JP104 durch.

## 3. Umbau

1. Netzstecker ziehen.  OPS von Platz 1 auf Platz 7; alle Wickelbrücken an 6 und 7 bleiben (parallel zur Verbindung auf der OPS).
2. EM1024 auf Platz 1.  Vorrang in der Kette: AFS und ASS, EM1024, CTC der ZRE.
3. Erst CP/A prüfen (Tastatur, Diskette, Uhr), dann EMTEST, dann MUTOS (`takt8.md`, Inbetriebnahme).

Ohne EM1024 muss die OPS zurück auf Platz 1, sonst ist die Interruptkette offen.

| Brücke | Stellung |
|---|---|
| JP101, JP102 | 1-2 (Kette an X1) |
| JP103 | offen |
| JP104 bis JP108, JP110 | geschlossen (JP104 hält die zweite Interruptkette geschlossen; JP105 ist auf Platz 1 ohne Wirkung) |
| JP109, JP111 | offen; die Montagevorschrift verlangt keine Verbindung für `/MDI`, `/MDO` |

## 4. Vorher noch zu prüfen

* **DIL-Schalter der OPS:** alle vier Gruppen auf `/MEMDI` (Vorzugsstellung): A7 5-12, A10 2-15, A7 1-16, A5 3-14.  Sonst schaltet die EM1024 den Speicher der OPS nicht ab.

## 5. Alternative: EM1024 auf Platz 6

Die OPS bleibt auf Platz 1, an Platz 6 wird die **Brücke A10-C10 abgenommen**.  Neue Drähte braucht es nicht, die Brücken an X1 27 und X2 26 bleiben.
Mit der Brücke darf die Karte dort nicht laufen: Ein- und Ausgang der Kette wären kurzgeschlossen.

**Original:** Die Montagevorschrift des EM (Handbuch, Teil I; Scan `~/projects/A5120.16/docs/tiffe/Doku_04.jpg`) setzt die Karten hinter die vorhandenen und verlängert die von Platz 1, X1:A10, ausgehende Verbindung
bis X1:C10 der Steuerkarte.  Für die Nachrüstung nennt das Handbuch die Plätze 7 und 8 oder 6 und 7.

## 6. Anderer Rahmen

Stromlos, Karten gezogen, an X1.  Reihe C ist die, die an Kontakt 21 **und** 22 Masse führt.

| Messung | Soll für den Tausch |
|---|---|
| A10 von Platz 1 zu C10 der ZRE, oder zu C10 des letzten Platzes | Durchgang |
| C10 von Platz 1 zu A10 von Platz 2 | Durchgang |
| C10 zu A10 an Platz 1 | kein Durchgang |

## 7. Versorgung

+5 V liegt an vier Kontakten: X1 A29, C29 und X2 A1, C1 (aus der Netzliste).  Das Original (EM256, zwei Karten) nimmt laut Handbuch 1,1 + 0,95 = 2,05 A auf;
die EM1024 *geschätzt* typisch 1,4 A, höchstens 2,7 A ohne Laufwerk (`takt8.md`).

## 8. Kann X2 auf der EM1024 entfallen?

**Ja, aber dann muss an Platz 1 der Rückverdrahtung an X2 eine Brücke A26-C26 gewickelt werden** (wie an den leeren Plätzen 6 und 7).
Sie ersetzt JP104 und hält die zweite Interruptkette geschlossen.  Mit bestücktem X2 ist sie nicht nötig, der Umbau bleibt dann ohne Wickeln; deshalb wird das Bestücken empfohlen.

Die Karte nutzt an X2 (aus der Netzliste):

| Kontakt | Zweck | ohne X2 |
|---|---|---|
| A1, C1 | +5 V | Strom nur über X1 A29, C29: bei 3,2 A 1,6 A je Kontakt.  Der Spannungsabfall in `takt8.md` ist schon so gerechnet |
| 28, 29 (A, C) | Masse | es bleiben die sechs Massekontakte an X1 |
| A26, C26 | JP104 reicht die zweite Interruptkette durch | liegt Platz 1 in dieser Kette, ist sie **unterbrochen** |
| A17, C17 | `/MDI`, `/MDO` über JP109 | nichts, JP109 ist offen |

An der zweiten Kette hängen der BS-PIO der ZRE und, je nach Brücken W1:8 bis W1:11 der K8025, der SIO für Drucker und Tastatur.
Ist die Kette offen, können deren Interrupts ausfallen, auch die der Tastatur.
Entbehrlich wäre die Brücke nur, wenn Platz 1 gar nicht in der Kette liegt (wie bei X1 Kontakt 27): dann endet der lange Draht von Kontakt 26 an A26 von Platz 2 statt von Platz 1.  Das ist noch nicht abgelesen.
Die Brücke darf bleiben, wenn später eine Karte mit X2 auf Platz 1 steckt, die die Kette nur durchreicht (EM1024 mit JP104, OPS).
