# EM1024/MMU: Wie die Platine entsteht

Stand: 2026-12-23.  Beschreibt die Werkzeuge vom Schaltplan bis zur geprüften Platine und wie in den einzelnen Runden entschieden wurde, was sich ändert und
was neu gerechnet wird.  Zahlen sind *gemessen* (Protokoll der Läufe vom 22. und 23.12.2026), wo nichts anderes steht.

## 1. Kurzfassung

1. Ein eigenes Suchprogramm ordnet die Bauteile an und tauscht dabei gleichwertige Pins.
2. Freerouting verlegt die Leitungen, **Masse zuerst als gewöhnliche Leiterbahn**.
3. Ein eigenes Programm schließt die letzten Lücken, Masseflächen füllen den Rest.
4. Skripte verbreitern die Versorgung, schließen +5 V zum Gitter und verbinden die Masseflächen beider Lagen.
5. KiCad prüft die Regeln, eigene Skripte prüfen Netze, Spannungsabfall, Kondensatorwege und Laufzeiten.
6. Die getauschten Pins gehen zurück in Netzliste, GAL-Quellen und Schaltplan.

Von Hand verschoben oder verlegt wurde nichts.  Das letzte Wort hatte immer der Router: Die Bewertung der Suche sagt nur ungefähr voraus, was sich verlegen lässt.

## 2. Werkzeuge

| Schritt | Werkzeug | Herkunft |
|---|---|---|
| Schaltung (einzige Quelle) | `em1024mmu/schaltung/em1024mmu.net`, `em1024mmu/gal/*.pld` | Projekt |
| Regeln für gleichwertige Pins, Aufgabe für die Suche | `tools/em1024/bestueckung.py` | eigen, Python |
| Anordnungssuche | `tools/em1024/bestueckung.cpp` | eigen, C++ |
| Platine mit Umriss, Sperrflächen, Netzklassen | `tools/em1024/leiterplatte.py` | eigen, KiCad-API `pcbnew` |
| Ablauf der Schritte ab hier | `tools/em1024/layout/verlegen.py` | eigen |
| Autorouter | Freerouting 2.6.0, Austausch über DSN/SES | fremd, freie Software |
| Sitzung einlesen, Flächen füllen | `layout/einlesen.py` | eigen, `pcbnew` |
| Restlücken | `layout/luecken.py`, `luecken.cpp`, `flaechen.py` | eigen |
| Änderung der verlegten Platine | `layout/aendern.py`, `umlegen.py`, `umlegen.cpp` | eigen |
| Bahnen verbreitern | `layout/breiten.py` | eigen |
| +5-V-Gitter | `layout/gitter.py` | eigen, numpy/scipy |
| Drahtbrücke W401 | `layout/draht.py` | eigen |
| Masseflächen verbinden, lose Durchkontaktierungen entfernen | `layout/naehen.py`, `layout/sauber.py` | eigen |
| Bestückungsdruck | `layout/druck.py`, Texte in `em1024mmu/schaltung/druck.json` | eigen |
| Spannungsabfall, Kondensatorwege | `layout/messen.py`, Ströme in `layout/strom.py` | eigen |
| Platine gegen Netzliste | `layout/abgleich.py` | eigen |
| Leitungslängen | `layout/laengen.py` | eigen |
| Regelprüfung, ERC | KiCad 10 (`kicad-cli`), bis 2026-12-23 KiCad 9 | fremd |
| Pintausche zurück in die Schaltung | `tools/em1024/tausch.py` | eigen |
| Schaltplan, Emulatormodell, Laufzeiten | `schaltplan.py`, `cpp.py`, `laufzeit.py` in `tools/em1024/` | eigen |

KiCad wird nicht über die Oberfläche bedient, sondern über seine Python-Schnittstelle.  Freerouting lief ohne Netzzugang und mit abgeschalteter Statistik.

## 3. Ablauf

```
Netzliste + GAL-Quellen
      |
      v
Suche (viele Startwerte) ----> anordnung.json: Lage, Drehung, getauschte Pins
      ^                                |
      |  offene Stellen                v
      +------------------------- Platine -> Router -> Restlücken -> Regelprüfung
                                       |
                                       v  0 offen
                     verbreitern -> Gitter -> Drahtbrücke -> Masse nähen -> Prüfungen
                                       |
                                       v
                     tausch.py -> Netzliste, .pld -> Schaltplan, Emulatormodell, alle Tests
```

Die Befehle (Python mit `pcbnew`, dazu `KICAD_CLI` und `FREEROUTING` in der Umgebung):

```
tools/em1024/bestueckung.py suche FPDIR DIR --tiefe 170 --laeufe 12              neue Suche
tools/em1024/bestueckung.py suche FPDIR DIR --tiefe 170 --start best.json        vorhandene Anordnung stauchen oder verfeinern
tools/em1024/layout/verlegen.py platine DIR/best.json FPDIR DIR NAME             verlegen bis zur Platine NAME-r
tools/em1024/layout/verlegen.py versorgung DIR/NAME-r.kicad_pcb DIR NAME         Versorgung, Ergebnis NAME-v
tools/em1024/layout/verlegen.py pruefen DIR/NAME-v.kicad_pcb                     alle Prüfungen der Platine
tools/em1024/tausch.py uebernehmen DIR/best.json                                 Pins in die Schaltung
tools/em1024/layout/verlegen.py aendern BASIS FERTIG ANORDNUNG FPDIR DIR NAME    fertige Platine ändern (3.6)
```

Aufruf mit KiCad aus Flatpak und die Reihenfolge aller Schritte nach einer Änderung: [`werkzeuge.md`](werkzeuge.md).

### 3.1 Anordnungssuche

Simulated Annealing: Das Programm verschiebt oder dreht ein Bauteil oder tauscht zwei Pins, bewertet neu und behält die Änderung, wenn sie besser ist, am Anfang auch
manche schlechtere.  Ein gründlicher Lauf macht rund 2 bis 4 Millionen Schritte, je Runde rechnen mehrere Startwerte nebeneinander.

Bewertet wird:

* **Leitungslänge:** kürzeste Verbindung aller Pins eines Netzes, je Netz gewichtet.  +5 V und Masse zählen nicht mit.
* **Kreuzungen der Luftlinien**, je 8 Punkte.
* **Dichte:** In einem Feld von 10 x 10 mm sind 90 mm Leitung frei, darüber gibt es Strafpunkte.
* **Überlappung** von Bauteilen; im Ergebnis muss sie praktisch null sein.

Fest vorgegeben sind Bus-Stecker, Rückkante, Aussparung und 4 mm Rand (`konzept_v2.md` Abschnitt 7).  Die Abblockkondensatoren hängen am +5-V-Pin ihres ICs.

### 3.2 Pintausch

Getauscht wird nur, was die Funktion nicht ändert: Kanäle gleich gesteuerter Treiber und Register, Hälften eines 74x74, Adress- und Datenpins der SRAMs, Plätze in
Widerstandsnetzen, Eingänge eines GALs und Ausgänge, wenn der neue Pin genug Produktterme hat.  Der Takt eines GALs bleibt an Pin 1.  `bestueckung.py regeln` druckt die Gruppen.

### 3.3 Router und Restlücken

Der Router bekommt die Platine **ohne** Masseflächen.  Signale sind 0,25 mm breit, +5 V, +12 V und Masse 0,6 mm, Abstand 0,2 mm.  Er arbeitet in Durchgängen: Ist kein Weg
frei, reißt er störende Leitungen heraus und verlegt sie neu.

Was danach offen ist, sucht `luecken.cpp` auf einem Raster von 0,1 mm und verschiebt dabei nichts.  Es findet fast immer einen Weg, notfalls einen sehr langen.
Deshalb zählt eine so geschlossene Lücke nur als gelöst, wenn die Leitung unkritisch ist.

### 3.4 Versorgung

1. `breiten.py` teilt die Bahnen in Stücke bis 1,5 mm und macht jedes so breit, wie der Platz erlaubt, höchstens 2 mm.
2. `gitter.py` rechnet die Spannung an jeder Stelle des +5-V-Kupfers.  Es legt die Querverbindung, die gemessen an ihrem Widerstand die größte Spannungsdifferenz überbrückt,
   rechnet neu und hört auf, wenn eine weitere weniger als 3 % bringt.
3. `draht.py` setzt die Lötaugen der Drahtbrücken: W401 (+5 V) von Pin 11 der U8001 zu ihren Kondensatoren.  Die Massebrücken W402/W403 gehörten zur Verlegung vom 2026-12-24; seit der Neuverlegung am 2026-12-27 (`../kicad/layout170/README.md`, dort auch die neuen Werte) gibt es sie nicht.
   An C702 ist nichts frei; dort werden zwei Signale aufgetrennt, und `luecken.py --signale` verlegt sie neu.
4. `naehen.py` verbindet übereinanderliegende Masseflächen beider Lagen, dazu alle 10 mm eine weitere Durchkontaktierung.
5. `luecken.py BOARD OUT --reissen --masse=C732-U412` (seit 2026-12-28) legt auf der fertigen Platine eine direkte Massebahn vom Abblockkondensator zum
   Massepin seines Bausteins; Signale im Weg werden neu verlegt.  Je Lauf eine Bahn, danach Regelpruefung; nur ein fehlerfreies Ergebnis uebernehmen.

### 3.5 Bestückungsdruck

Vorgabe des Inhabers (2026-12-23): auf der Bestückungsseite die Werte, auf der Lötseite die Bauteilnummern, bei den ICs mit einem Namen; LEDs, Sicherungen und die Stifte von X4 auf beiden Seiten; kein Text auf einem Lötauge.

`druck.py` sucht für jeden Text alle freien Plätze (waagerecht oder senkrecht, 0,8 bis 1,3 mm hoch, ein- oder zweizeilig) und bewertet Größe, Abstand zum Bauteil und Verwechslungsgefahr mit dem Nachbarn.
Findet ein Text keinen Platz, verdrängt er andere, die dann neu suchen.  Ein Stiftname muss seinem Stift mindestens 0,5 mm näher sein als jedem anderen.  Durchkontaktierungen sind mit Lack bedeckt und dürfen bedruckt werden.
Namen ändern: `druck.json` bearbeiten und `druck.py BOARD BOARD` neu laufen lassen; die Texte des vorigen Laufs werden ersetzt (auch von Hand verschobene).
Der Schriftzug der Karte steht im Seitenstreifen neben X1: vorn gedruckt, auf der Lötseite in Kupfer ohne Lötstopp (Wunsch des Inhabers).  Er ist das einzige Kupfer im Streifen und mit keinem Netz verbunden, die Metallschiene darf ihn berühren.
Auf der Lötseite stehen unter den Steckerkörpern von X1 und X2 zwei Tabellen (`felder` in `druck.json`, englisch): Brücken mit Grundstellung und Messpunkte.  Die Grundstellungen folgen der Notiz im Schaltplan (`schaltplan.py`, "Default jumpers").  Passt eine Zeile nicht, bricht `druck.py` ab und nennt sie.

### 3.6 Die verlegte Platine ändern

`verlegen.py aendern` (seit 2026-12-26) bringt eine Änderung der Schaltung auf die fertige Platine, ohne sie neu zu verlegen:

1. `aendern.py einsetzen`: fehlende Teile an den Platz aus `anordnung.json`, geänderte Netze an die Pins; Bahnen im Weg werden aufgetrennt.
2. `aendern.py bruecken`: die Lötaugen von W401 bis W403 **vor** dem Verlegen, sonst liegen dort danach neue Bahnen.
3. `umlegen.py`: schließt alle offenen Verbindungen und verlegt dabei Signale um, die im Weg sind.  Takt, Strobes und Versorgung bleiben liegen (Liste `FEST`).  Vier Einstellungen laufen nebeneinander; es gewinnt die ohne Lücke mit der kürzesten Gesamtlänge.
4. `aendern.py stumpf`: lose Enden weg, jedes nur, wenn dadurch nichts aufgeht.
5. Versorgung neu: `breiten.py`, `gitter.py`, `aendern.py massevias` (die alten Masse-Durchkontaktierungen, wo noch Platz ist), `naehen.py`, `aendern.py lose`, `druck.py`.
6. Dieselben Signalbahnen ohne Drahtbrücken und Versorgungsumbau ergeben die neue Grundplatine für das nächste Mal.

Gelernt an R303/R304 (zwei Leitungen, für die es zuerst keinen Weg zu geben schien):

* **Auf der Grundplatine verlegen, nicht auf der fertigen.**  Dort sperren über 1400 Masse-Durchkontaktierungen und die verbreiterten Bahnen den Platz.  Das war der Grund, nicht die Dichte der Signale.
* **Danach die Versorgung messen.**  Ein neuer Weg kann die Masse eines Kondensators zerschneiden, ohne dass die Regelprüfung etwas meldet; bei C710 war es so.  Dann die Stelle mit `--sperre` schützen und neu verlegen.
* **Kein +5-V-Via löschen, weil es doppelt aussieht:** ein Versuch ergab 386 statt 106 mV Abfall.  `massevias` entfernt nur Vias am selben Ort.
* `sauber.py` hat hier eine Verbindung geöffnet; deshalb `stumpf` und `lose`.

*Gemessen* (2026-12-26, Probe der Kette): Von der Platine vor JP401, R303 und R304 (Commit `365fbb67`) aus, mit `--sperre 101,47,120,72`: 0 offene Verbindungen, keine Abstandsfehler, 180 Teile ohne Abweichung von der Schaltung,
106 mV auf +5 V, 12 mV auf Masse, längster Kondensatorweg 98 mm, wie die eingebaute Platine.  Dauer 13,5 min auf einem stark belasteten Rechner.
Nur eine der vier Einstellungen schloss alles, die übrigen brauchten ihre 60 s auf und ließen 33 oder 34 Verbindungen offen.  Bleibt überall etwas offen, hilft zuerst mehr `--zeit`; die Suche ist durch die Uhr begrenzt, ihr Ergebnis hängt also auch von der Last ab.
*Gemessen* (2026-12-28, X11-Platine): die vier festen Einstellungen ließen auch mit `--zeit 400` 61 bis 283 Verbindungen offen, die Zahl stieg mit der Zeit.  Kleinere Strafen halfen, nicht mehr Zeit:
`4/.1/2` und `8/.2/2` (Strafe/Häufung/Stummel) schlossen alles in 130 s, zehn andere nicht.  Bei einem Fehlschlag also zuerst die Einstellungen streuen (12 Läufe nebeneinander).
Übrig blieben am 2026-12-26 zwei Meldungen `track_dangling` (lose Enden, deren Entfernen eine Verbindung öffnen würde); solche Reste sieht man in KiCad an und kürzt sie von Hand.  Die eingebaute Platine hat keine.

## 4. Wie in den Runden entschieden wurde

**Vergleichsmaß** war immer die Zahl der offenen Verbindungen nach gleich vielen Durchgängen des Routers.  Danach zählten Umwege, Länge der Taktleitungen, Zahl der
Durchkontaktierungen und dünne Masseanbindungen.

**Was neu gerechnet wird,** richtete sich danach, wo der Fehler lag:

| Befund | Was geändert wurde | Was neu gerechnet wurde |
|---|---|---|
| viele Lücken, die Kurve wird flach | Anordnung | Suche, dann Router von vorn |
| wenige Lücken an engen Stellen | Anordnung leicht (`--start`, wahlweise `--luecken`) | kurze Suche, dann Router von vorn |
| Router noch im Fortschritt, nur Zeit abgelaufen | nichts | derselbe Lauf mit mehr Durchgängen |
| 1 bis 3 Restlücken | nichts an der Anordnung | nur der Lückenschließer |
| Vorgabe geändert (Rand, Rückkante, Massebreite) | Platinenerzeuger | Router von vorn, bei neuem Platzbedarf auch die Suche |
| Versorgung schwach, sonst alles verlegt | nur Kupfer von +5 V und Masse | nur die Schritte aus 3.4 |
| Fehler in einem eigenen Programm | das Programm | nur die Schritte ab dieser Stelle |

### 4.1 Der Verlauf

| Runde | Befund | Entscheidung |
|---|---|---|
| 200 mm, erster Versuch | 152 offen nach 3 Durchgängen, Stau in der Mitte | Dichte in die Bewertung aufnehmen, mehrere Anordnungen gleichzeitig verlegen |
| 200 mm, Mitte entzerrt | bester Lauf 47 offen; ovale Lötaugen 73 (dort zugleich ohne Masse verlegt) | runde Augen behalten |
| starre Gruppen (Funktion, Datenbyte, Teilsysteme, `KD`-Linie) | nach 5 bis 6 Durchgängen 96 bis 159 statt 64 offen, `KD`-Linie nicht unter 203 | verworfen: Reihen ohne Gassen wirken wie eine Mauer |
| weiche Gruppen | etwa doppelt so viele Lücken wie die freie Anordnung (28) | verworfen, frei weiter |
| Rückmeldung der Lücken an die Suche | 8 Signale offen statt 17, aber dieselbe Variante ergab auch 25 | Nutzen nicht belegt; mehr Anordnungen verlegen statt länger an einer rechnen |
| Lückenschließer | 3 offen, aber `A29CLK` 428 mm lang | als Rückfallstand behalten, nicht weiterverfolgt |
| **Masse als Leiterbahn** (Vorschlag des Inhabers) | nach 5 Durchgängen 23 bis 32 statt 67 bis 86 offen; am Ende **4 von 4 Platinen mit 0 offen** | neuer Standardweg |
| Stecker und LEDs über die Rückkante (Vorschlag des Inhabers) | IDE-Stecker gewinnt 7,6 mm | auf 190, 180 und 170 mm stauchen |
| 190 / 180 / 170 mm, Runde 1 | 0 und 0 / 1 und 3 / 8 und 11 offen | 190 mm fertig, 180 und 170 mm mit neuen Anordnungen |
| 180 / 170 mm, Runde 2 | 180 mm: 0; 170 mm: bestenfalls 1 | A und B bei 170 mm beide weiterverfolgen |
| Masse 0,6 statt 0,4 mm (Vorgabe des Inhabers) | 180 mm: 0 offen; kein messbarer Nachteil | übernommen |
| feste Massebahnen unter den ICs für die Kondensatoren | nach 8 Durchgängen 46 statt 18 offen (180 mm) | verworfen, stattdessen Nacharbeit nach dem Verlegen |
| Fehler im Lückenschließer (quadratische Lötaugen zu groß angenommen) | nach der Korrektur gehen zwei 170er mit 0,4 mm Masse auf | nur den Lückenschließer wiederholt |
| 170 mm, Masse 0,6 mm, vier Anordnungen | eine mit **0 offen vom Router allein**, übrige 1 bis 3 | das ist `layout170` |
| Versorgung | +5 V fällt um 395 mV ab | verbreitert, drei Querverbindungen, Masse genäht: rund 100 mV |
| Kondensatoren der U8001 | 100 mm Weg, kein Platz für eine Bahn | Drahtbrücke (Entscheidung des Inhabers) |
| lange Massewege an C702, C713, C720 | kurze feste Massebahnen, störende Signale neu verlegt: 4 Signale offen, mit nur einer Bahn 1 bis 6 | verworfen, zwei Drahtbrücken mit eigenen Lötaugen (Lötaugen: Vorgabe des Inhabers) |
| Pins in die Schaltung übernommen | **16 Eingänge der Platine ohne Netz** (Abschnitt 5) | Netze gesetzt, 5 Massestücke und 3 mal +5 V nachverlegt, Versorgung neu |

### 4.2 Was sich verallgemeinern lässt

* **Der Zufall ist groß.**  Zwei fast gleich bewertete Anordnungen endeten bei 8 und 25 offenen Signalen.  Ein einzelner Lauf beweist keinen Vorteil.
* **Viele Anordnungen verlegen bringt mehr als eine lange optimieren.**  Eine Anordnung ist in Minuten gerechnet, das Verlegen dauerte bei acht Läufen nebeneinander über eine Stunde.
* **Nicht zu früh abschreiben:** Läufe, die flach aussahen, wurden bis zum zehnten Durchgang noch besser.
* **Zeitgrenzen großzügig setzen:** Freerouting speichert erst am Ende.  Mehrere gute Läufe gingen durch zu knappe Grenzen verloren.

## 5. Fehler, die erst spät auffielen

* **Offene Eingänge.**  Die Suche kennt GND und +5 V nur als „kein Netz".  Wurde ein fest gelegter Eingang getauscht, blieb er am neuen Pin ohne Anschluss; auf der ersten
  170-mm-Platine an 16 Stellen, auf der 200-mm-Platine an 13.  KiCad meldet das nicht, weil ein Lötauge ohne Netz auch keine offene Verbindung hat.  Aufgefallen ist es beim Übernehmen der Pins in
  die Netzliste.  Jetzt führt `bestueckung.vollstaendig()` die Pegel mit, und `abgleich.py` vergleicht jedes Lötauge mit der Netzliste.  Das 200-mm-Layout hatte den Fehler bis zuletzt; es ist seit 2026-12-29 gelöscht.
* **Masse schien verbunden.**  Der Router nahm durchgehende Flächen an; nach dem Füllen blieben Inseln.  Gelöst durch Masse als Leiterbahn.
* **Zu kleiner Abstand am Ansatzpunkt.**  Der Lückenschließer durfte neben der Mitte einer eigenen Bahn ansetzen und kam dem Nachbarn dabei 0,014 mm zu nah; die Regelprüfung fand es.
* **Gesperrte Bahnen fehlen im Routerergebnis.**  Freerouting liefert sie nicht zurück.  Ein Versuch mit festen Massebahnen sah deshalb zuerst vollständig verlegt aus und war es nicht.
* **Bohrbild von X4** wurde erst nach dem Verlegen mit der Herstellerzeichnung verglichen; der Körper reicht 2,2 mm hinter die Stifte, R708 musste um 0,7 mm weichen.
* **Falsche Bauteile in der Regelprüfung:** Gleiche Gehäuse hatten dieselbe interne Kennung.

## 6. Prüfungen und ihre Grenzen

| Prüfung | findet | findet nicht |
|---|---|---|
| KiCad-Regelprüfung | Abstände, offene Verbindungen, dünne Anbindungen | Lötaugen ohne Netz, falsche Netze |
| `abgleich.py` | jede Abweichung der Platine von der Netzliste | Fehler in der Netzliste selbst |
| ERC, Simulation, Tests | falsche Schaltung, falsche GAL-Pins | Laufzeiten, Störungen |
| `laufzeit.py --leitungen` | zu langsame Wege, mit den echten Leitungslängen | Übersprechen, Reflexionen |
| `messen.py` | Spannungsabfall, lange Kondensatorwege | Verhalten bei hohen Frequenzen |

**Angenommen, nicht belegt:** die Ströme in `strom.py`, 0,08 pF und 7 ps je mm Leitung, Kupfer 35 µm.

## 7. Ergebnis

`em1024mmu/kicad/layout170/em1024_versorgung.kicad_pcb`, 215 x 170 mm:

| | |
|---|---|
| offene Verbindungen, Abstandsfehler | 0 / 0 |
| Lötaugen, die von der Netzliste abweichen | 0 |
| Durchkontaktierungen | 2879, davon 2130 an Masse, die meisten nur zum Verbinden der Masseflächen |
| dünne Masseanbindungen | 34 |
| größter Abfall auf +5 V (2,2 A) / Masse (1,7 A, ohne Laufwerk) | 151 mV / 14 mV |
| Weg vom Kondensator zum +5-V-Pin | meist 3 mm, höchstens 25 mm |
| Weg vom Kondensator zum Massepin | im Mittel 31 mm, höchstens 71 mm |
| Signalleitungen | 29,1 m in 313 Netzen (mit Versorgung aus `leitungen.json`), längste Signale `BD7` 422 und `MA11` 381 mm |
| Laufzeiten mit echten Längen | 66 Prüfungen, keine negativ; knappste `Z-VIOL-H` mit 0,4 ns, dann `K-INTA` mit 5,5 ns; 8 MHz: `takt8.md` |

`K-INTA` (Interruptvektor der PIO) stand zuerst bei 0,4 ns: gerechnet war mit Datenblattwerten für 50 pF Last, das Datenblatt der U855D gilt aber für 100 pF.  Die Norm lässt der ganzen Karte 365 ns, die PIO allein
braucht bis zu 350; mehr als 15 ns Reserve kann keine K1520-Karte mit U855D haben.

Offene Punkte: [`offen.md`](offen.md).
