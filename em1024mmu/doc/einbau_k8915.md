# EM1024/MMU im K8915: Machbarkeit

Stand: 2026-12-30.  Grundlage: Stromlaufplan der ZRE 045-8762 (1.45.518762.1/04, drei Blätter), Unterlagen in `a5120emu` (`doc/design/16_k8915.md`, `24_k8915_varianten.md`), Netzliste der EM1024.
Nichts davon ist am Gerät erprobt.  Der Emulator kennt am K8915 keine EM.

**Ergebnis für den K8915 V3 (ZRE 045-8762):** elektrisch voraussichtlich möglich, ohne Änderung an Platine oder ZRE.  Nötig sind ein anderes GAL `IODEC` (Ports B8H statt A8H), drei andere Brücken
und ein passender Platz in der Interruptkette.  **MUTOS läuft damit noch nicht:** die U880-Seite (`mutoscpa`, `M8KBOOT`, EMTEST) ist für den A5120 geschrieben und muss portiert werden.

## 1. Vergleich mit dem A5120

| | A5120 | K8915 V3 | Folge für die EM1024 |
|---|---|---|---|
| Takt des Busses | 2,4576 MHz | 2,4576 MHz | keine |
| Bus X1 | K1520 | gleich belegt, außer C25 (B25) | JP110 öffnen, Abschnitt 3 |
| Port A8H..ABH | frei | **Speicherregister der ZRE** | GAL `IODEC` umstellen, Abschnitt 2 |
| Arbeitsspeicher | OPS, sperrbar mit `/MEMDI` | auf der ZRE, `/MEMDI` ist dort nur **Ausgang** | Fenster über A8H freigeben, Abschnitt 4 |
| Diskette | K5122 mit DMA der ZVE2 | K5122 im `/WAIT`-Betrieb, eine CPU | nur Software |
| Bildspeicher, serielle Karte | F800H, K8025 | 1000H, ATS K7028.30 (40H..5FH) | nur Software |

## 2. Ports

`OUT (A9H)` der MUTOS-Software träfe das Speicherregister der ZRE (es belegt A8H..ABH, *Plan*: D33 dekodiert nur AB2..AB4) und schaltete dem Rechner den Speicher um.
A8H ist im ROM und BIOS des K8915 fest, also weicht die EM1024 aus:

```
python3 -I tools/em1024/gal.py bauen --em B8 --latch B0 --gide D0 --nach DIR
```

Läuft durch, und nur `iodec.jed` ändert sich gegenüber der Vorgabe (*verglichen* 2026-12-30).  Aus A8H..AFH wird B8H..BFH; Latch B0H und GIDE/RTC D0H bleiben.
Belegt sind am V3 nach den vorhandenen Unterlagen 10H..18H, 40H..5FH, 61H, 80H..87H (CTC, PIO) und A8H..ABH.  Ein Kassettenanschluss K5020 läge auf D0H..D7H und verträgt sich nicht mit GIDE.

## 3. Brücken

| Brücke | Stellung | Grund |
|---|---|---|
| **JP110** `/RDY` | **offen** | die ZRE gibt auf X1:B25 `/HALT` aus, mit einem Gegentakttreiber (D22, SE82).  Geschlossen arbeiten zwei Ausgänge gegeneinander.  Einen Eingang für `/RDY` hat die ZRE nicht |
| **JP107** `/MEMDI` | **offen** | in Weg A (Abschnitt 4) ohne Nutzen |
| **JP104** | **offen**, bis X2:26 an diesem Rahmen gemessen ist | die ZRE benutzt X2:26 nicht |
| JP109 | offen | X2:A17, B17 führen am V3 `/PBSTB`, `/PASTB` der ZRE-PIO |
| JP101, JP102 | 1-2 | Interruptkette X1:10 wie im A5120: B10 = Eingang, A10 = Ausgang |
| JP103, JP111 | offen | |
| JP105 | je nach Platz | nur, wenn die Kette X1:27 durch den Platz läuft |
| JP106, JP108 | geschlossen | `/INT`, `/IODI` |

## 4. Speicherfenster des U880

MUTOS greift über 4000H..7FFFH auf den Speicher der EM zu.  Dort liegt am V3 RAM der ZRE, das vor dem Bus Vorrang hat.

**Weg A, ohne Eingriff:** Bit 1 von A8H = 0 nimmt genau 4000H..7FFFH aus dem RAM der ZRE, der Zugriff geht an den Bus.
Also `OUT (A8H),85H` statt des Normalwerts 87H, solange das Fenster gebraucht wird, danach wieder 87H.
Das BIOS setzt nach jeder Bildschirmausgabe fest 87H; Fensterzugriffe müssen deshalb selbst umschalten und gegen Interrupts gesperrt sein.
Andere Fenster gehen nicht: Bit 2 schaltet 8000H..FFFFH nur gemeinsam.

**Weg B, zwei Wickeldrähte auf der ZRE:** Stift **X3** sperrt bei L beide `/CAS` und den Datentreiber (*Plan*, Blatt 3: D14, D6; R1 zieht ihn auf H).
Brücke X9-X8 entfernen, X3 mit X8 verbinden, JP107 schließen: dann ist `/MEMDI` ein Eingang wie an der OPS, jedes Fenster geht, und A8H bleibt unberührt.
Keine Karte des V3 wertet `/MEMDI` aus.  Zeitverhalten nicht gerechnet, Lage von X3 auf der Karte nicht nachgesehen.

Empfehlung: Weg A.  Weg B nur, wenn die Umschaltung in der Software stört.

## 5. Steckplatz

Am Gerät des Inhabers (V3): 1 leer, 2 leer, 3 K5122, 4 ZRE, 5 leer, 6 ATS, 7 K7024.  Die Rückverdrahtung ist nicht bekannt.
Zu messen, stromlos, Karten gezogen, an X1 Reihe 10 (danach Reihe 27 und X2 Reihe 26 ebenso):

1. Sind A10 und C10 an den Plätzen 1, 2 und 5 gebrückt?
2. Welche Kontakte 10 benachbarter Plätze sind verbunden, und gibt es wie im A5120 einen langen Draht?

Liegt Platz 5 mit einer Wickelbrücke in der Kette, wird sie dort abgenommen und die EM1024 kommt auf Platz 5.  Ein Platz in der Kette **ohne** Brücke wäre ganz ohne Eingriff nutzbar.
Unterhalb des Platzes darf die Kette nicht offen bleiben, wenn die Karte wieder gezogen wird.

**Versorgung:** die Karte braucht *geschätzt* 1,4 A, höchstens 2,7 A an +5 V (`takt8.md`).  Belastbarkeit des K8915-Netzteils: keine Angabe gefunden.  Vor dem Einbau Typenschild lesen, danach unter Last messen.

## 6. Software

| Teil | Aufwand |
|---|---|
| Kernel und Programme (U8001) | voraussichtlich unverändert: sie sprechen den K1520-Bus nicht an, nur die Karte und das Postfach |
| EMTEST | Ports B8H..BFH; Fenster 7000H..A000H nach 4000H..7FFFH verlegen (Weg A) oder unverändert (Weg B); Bildschirm- und Tastaturzugriffe prüfen |
| `M8KBOOT` | Ports, Fensterumschaltung; der Speicherplan ist gegen SCPX zu prüfen |
| `mutoscpa` | Ports, Fensterumschaltung; Vektortabelle F700H und BIOS-Adressen gelten für CP/A, das BIOS von SCPX 8915 liegt ab D600H |
| Platten | **größter Brocken:** `mutoscpa` liest über das BIOS und dessen Formaterkennung.  Ob das BIOS von SCPX MUTOS-Disketten lesen kann, ist nicht geprüft; vorgegeben ist dort 5 x 1024.  Ausweg: CP/A für den K8915 (unten) mit GIDE an der EM1024 |
| Drucker, `tty1`, `tty2` | neu für die ATS K7028.30 |
| Emulator | EM am K8915 mit einstellbarer Portbasis, damit vor dem Gerät getestet werden kann |

**CP/A statt SCPX:** die CP/A-Quellen vom 25.09.89 (`~/projects/CPA/CPA_890925_Quellen_A5120`) kennen `dev equ k8915`: Kaltstart mit A8H = 8FH, Anzeigefeld, eigene Lage des Kaltstartcodes, CPU K2521.
Damit bliebe die BIOS-Schnittstelle, für die `mutoscpa` geschrieben ist, samt GIDE-Treiber und Formaterkennung.  Das ist der aussichtsreichste Weg.
*Nicht geprüft:* ob sich die Variante bauen lässt.  Der zugehörige Lader `CPUBAS` fehlt in den Quellen, und für Bildspeicher 1000H und Tastatur K7672 wurde kein eigener Zweig gefunden.

## 7. K8915 V2 (ZRE K2521, RAM K3528)

Das Register A8H liegt dort auf der K3528, mit denselben Bits 0, 1, 2 und 7.  Weg A und die Ports B8H sollten daher ebenso gehen.
Belegt sind 80H..87H.  **Nicht geprüft:** X1:B25, Treiber von `/MEMDI`, Steckplätze.  JP110 und JP107 deshalb auch dort offen.

## 8. Reihenfolge

1. Kette und Netzteil messen (Abschnitt 5).
2. CP/A für den K8915 bauen und im Emulator zum Laufen bringen; EM am K8915 im Emulator, EMTEST portieren und dort prüfen.
3. Karte mit umgestelltem `IODEC` stecken, SCPX muss unverändert laufen, dann EMTEST.
4. Erst danach `M8KBOOT` und `mutoscpa`.
