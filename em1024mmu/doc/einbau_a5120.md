# Einbau der EM1024/MMU in einen A5120

Stand: 2026-12-30.  **Ergebnis:** EM1024 auf Platz 1, OPS von Platz 1 auf Platz 6 oder 7.  An der Rückverdrahtung ist nichts zu ändern.
Gilt für den unten beschriebenen Rahmen mit 7 Plätzen; andere Rahmen vorher nachmessen (Abschnitt 6).  Am Gerät noch nicht erprobt.

## 1. Bestückung (Plätze von links)

| Platz | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| A5120 (Rechner des Inhabers) | OPS K3526 | AFS K5122 | ASS K8025 | ZRE K2526 | ABS K7024 | frei | frei |
| **mit EM1024** | **EM1024** | AFS | ASS | ZRE | ABS | **OPS** | frei |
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

**DMA-Kette, X1 Kontakt 27** (C27 = `/BAI`, A27 = `/BAO`): gleich aufgebaut, aber der lange Draht geht von C27 (7) nach A27 (2).  Platz 1 ist ausgelassen:
C27 hängt als Stichleitung an A27 (2), A27 ist offen.  Ohne Bedeutung, die EM1024 fordert den Bus nie an (`/BUSRQ` nicht angeschlossen).

**Koppelbus X2:** gedruckt sind nur Masse und Versorgung (Betriebsdokumentation K2526, 4.2), der Rest ist je nach Gerät gewickelt.  Ein Wickelplan des A5120 ist nicht bekannt.

## 3. Umbau

1. Netzstecker ziehen.  OPS von Platz 1 auf Platz 6 oder 7; die Wickelbrücken dort bleiben (parallel zur Verbindung auf der OPS).
2. EM1024 auf Platz 1.  Vorrang in der Kette: AFS und ASS, EM1024, CTC der ZRE.
3. Erst CP/A prüfen (Tastatur, Diskette, Uhr), dann EMTEST, dann MUTOS (`takt8.md`, Inbetriebnahme).

Ohne EM1024 muss die OPS zurück auf Platz 1, sonst ist die Interruptkette offen.

| Brücke | Stellung |
|---|---|
| JP101, JP102 | 1-2 (Kette an X1) |
| JP103 | offen |
| JP104 bis JP108, JP110 | geschlossen (JP105 ist auf Platz 1 ohne Wirkung) |
| JP109, JP111 | offen; die Montagevorschrift verlangt keine Verbindung für `/MDI`, `/MDO` |

## 4. Vorher noch zu prüfen

* **X2 von Platz 1:** Drähte an 2, 3 (gestützte Speicherspannungen) oder 21 (`/MEMDI1`, `/MEMDI2`)?  Davon könnte die OPS abhängen, die umzieht.
* **DIL-Schalter der OPS:** alle vier Gruppen auf `/MEMDI` (Vorzugsstellung): A7 5-12, A10 2-15, A7 1-16, A5 3-14.  Sonst schaltet die EM1024 den Speicher der OPS nicht ab.

## 5. Alternative: EM1024 auf Platz 6

Die OPS bleibt auf Platz 1, an Platz 6 wird die **Brücke A10-C10 abgenommen**.  Neue Drähte braucht es nicht, die Brücke an 27 bleibt.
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
