# Machbarkeitsstudie: Speicherverwaltung (MMU) fuer die neue EM1024-Platine

Stand 2026-12-18.  Studie mit Entscheidungen (Abschnitt 0); nichts an `kernel/`, `mutos_io/`, `userspace/` oder am Emulator geaendert.
Kennzeichnung: **gemessen/gelesen** (mit Fundstelle), **abgeleitet** (Folgerung aus Quellen), **Annahme** (nicht belegt).
Bezug: `doc/herkunft/speicher.md` (Speicherverwaltung V7 gegen MUTOS), `doc/referenz/em1024.md`, `mutos-plus/doc/em1024.md`, Plan 61;
P8000-Unterlagen im Emulatorprojekt: `k1520emu: doc/p8000/z8010_mmu.md`, `doc/p8000/schaltplan_16bit.md` §1, `doc/p8000/hw_16bit.md` §5.

## 0. Entscheidungsstand (2026-12-18)

Die Abschnitte 1 bis 5 dokumentieren den Weg der Studie; verbindlich ist dieser Stand:

1. **Ziel:** zuschaltbare Trennung von Programm und Daten (`E811`, wie PDP-11 `411`) **plus bedarfsgenaue Belegung** (4-KB-Seiten), damit grosse V7/2BSD-Programme
   (`vi`/`ex`, `csh`, INGRES, volle `yacc`/`lex`-Tabellen, 5.6) laufen.  Segmentierte Programme, Xenix-artige Speichermodelle: kein Ziel.
2. **Hardware:** **Abbildungs-SRAM ("Mapper")**, Abschnitt 4.7: SRAM 32K x 8 (Index Kontext/I-D/Segment/A15..A12 -> 4-KB-Seite), 74HCT273 (Kontext, `MAPEN`,
   Bit 5 frei), Tabelle als Segmente 64..79 im Systembetrieb (4.7.1), 74HCT245, 74HCT244 (Durchreichen), 74HCT00/10; optional zweites SRAM fuer Schutz (`V`/`W`/`X`, Schreibsperre, `SEGT`).  Hauptspeicher 2 x AS6C4008 (512K x 8 SRAM) = 1 MB.
   Alles DIL, kein GAL, Bauteile "praktisch heute" (nachbaufreundlich, nicht zeitgetreu).
3. **Vertraeglichkeit:** nach dem Ruecksetzen reicht der Mapper durch; das originale MUTOS 8000 und alle EM256-Software laufen unveraendert (4.7).
4. **Timing:** ohne Wartetakt bei 4 MHz, kleinste Reserve 60 ns (4.8); auch der 55-ns-Mapper-SRAM genuegt.
5. **Naechster Schritt:** Mapper im Emulator `k1520emu` modellieren (Stufe M0, Abschnitt 6), danach Kernel (M1 ff.).
6. Verworfen bzw. Rueckfall: 3 x Z8010 (4.1, 4.6), Segmentregister (4.2/4.5.1), Ein-Baustein-Loesung Segmentpaar + A33 Bit 5 (4.5.1a, Rueckfall ohne Mapper).
   Groessenvergleich Z8000/PDP-11: `mutos-plus/doc/codegroesse_z8000_pdp11.md` (vor der Verkleinerung von libc/Optimierer gemessen).

## 1. Ergebnis in Kuerze

1. **Es geht.**  MUTOS hat die V7-Speicherverwaltung nicht ersetzt, sondern *geleert*: 16 V7-Funktionen (`sureg`, `estabur`, `expand`, `grow`, die acht
   Texttabellen-Funktionen in `text.c`, `backup` ...) sind Stumpfe, ihre rund 20 Aufrufstellen stehen noch im V7-Gerippe (`speicher.md` §3, §4).
   Eine MMU wieder einzubauen heisst also im Wesentlichen: diese Stumpfe nach V7-Vorbild fuellen und die etwa 0,4 KB Hand-Assembler (`resume`, `trapent`,
   `fubyte..copyout`) auf das neue Abbildungsregister umstellen.  *abgeleitet*
2. **Es geht zusaetzlich und je Programm.**  Alte Programme (Kopf `E807`, Text+Daten+Stapel in einem 64-KB-Raum) laufen unveraendert weiter; nur Programme,
   die mit getrenntem Text gebunden sind (`ld -i`, Kopf `E811`), bekommen 64 KB Code **plus** 64 KB Daten/Stapel.  Der MUTOS-`ld` kann `-i` schon
   (`mutos8000/userspace/ld/ld.c:36,296,575-578,649`: `IMAGIC 0xE811`, Daten ab Adresse 0); nur der Kernel weist `E811` heute mit `ENOEXEC` ab (`mutos-plus/kernel/c/sys1.c:231-247`).
   Compiler, Assembler und die vorhandenen Programme muessen **nicht** neu gebaut werden.  *gelesen / abgeleitet*
3. **Grosse Programme ueber 128 KB (echt segmentierte Benutzerprogramme)** sind hardwareseitig mit jeder der Varianten unten moeglich, softwareseitig aber ein
   eigenes Grossprojekt: der MUTOS-`cc` erzeugt nur nichtsegmentierten Code mit `int` = Zeiger = 16 Bit (`doc/werkzeugkette/as_dialekt.md`, `k1_cc_im_gast.md`);
   ein segmentierter Zeiger ist ein Paar aus Segmentwort und Offsetwort (zusammen 4 Byte, kein linearer 32-Bit-Raum), das braucht einen neuen Compiler-Hinterteil,
   eine neue `libc` und ein neues Programmformat (Abschnitt 5.4; ein Mittelweg mit 16-Bit-Datenzeigern und nur fernen Aufrufen ebenda).  Nicht als erster Schritt empfohlen.
4. **Nachtrag 2026-12-18: Ziel auf zuschaltbare Code/Daten-Trennung festgelegt -> Minimalschaltung mit drei 74HCT-Bausteinen, Abschnitt 4.5.**  Urspruengliche Empfehlung fuer den allgemeinen Fall: der dritte Weg -- ein **Abbildungs-SRAM** ("Mapper", Seitengroesse 4 KB, Kontexte je Prozess, Code/Daten ueber die
   Statusleitungen des U8001 getrennt, Schreibschutz- und Gueltig-Bit, `SEGT` an die CPU) als **neue Betriebsart der Segmentweiche**, abgeschaltet = heutiger Modus 2.
   Drei Z8010 wie in der P8000 gehen auch, bringen aber gegenueber dem Mapper fuer MUTOS keinen Vorteil und haben Nachteile (Abschnitt 4).

## 2. Ausgangslage

### 2.1 Was MUTOS heute macht (gelesen, `speicher.md` §5)

* Ein Prozess = **ein ganzes 64-KB-Segment** der EM-Karte.  Der Benutzer laeuft **nichtsegmentiert** im Normalbetrieb; der U8001 gibt dabei bei jedem
  Speicherzugriff die Segmentnummer des PC aus, die Segmentweiche (Modus 2) nimmt SN0..SN1 (EM256) bzw. SN0..SN3 (EM1024) als physisches Segment.
* `p_addr` (Klicknummer, Klick = 256 Byte) ist bitgleich das Segmentwort `usegm`; der Adressraumwechsel geschieht, indem `trapent` bei der Rueckkehr
  `usegm` ins PC-Segment des Rahmens schreibt.
* Kein Schutz innerhalb eines Prozesses (Text beschreibbar, keine Stapelgrenze), kein geteilter Text, kein Segment-Trap (`SEGT` auf der A5120.16 fest H,
  `doc/referenz/a5120_16.md`).  Schutz Prozess gegen Prozess und gegen den Kernel ergibt sich allein daraus, dass der Benutzer seine Segmentnummer nicht
  waehlen kann (gemessen, `doc/herkunft/gastversuche.md` V1/V2).
* Folgen: hoechstens 64 KB je Programm (Text+Daten+Stapel zusammen), jeder Prozess belegt 64 KB Speicher auch wenn er 6 KB braucht
  (EM1024: hoechstens 15 Benutzerprozesse im Speicher), jedes Ein-/Auslagern bewegt das ganze Abbild.

### 2.2 Was V7 auf der PDP-11 hatte

V7 nutzt die PDP-11-MMU fuer (a) Verschiebbarkeit (Prozess irgendwo im Speicher, `expand` waechst ihn), (b) getrennten Text und Daten (`411`, je 64 KB),
(c) geteilten, schreibgeschuetzten Text (Texttabelle `text.c`), (d) Stapelwachstum ueber Segmentfehler (`grow`).  Alle vier Stellen sind in MUTOS als Stumpf
erhalten (`speicher.md` §3.1).  Echt segmentierte Programme (mehr als 64+64 KB) kannte V7 auf der PDP-11 nicht -- sie kamen erst mit den Portierungen auf
segmentierte Prozessoren (Abschnitt 5.4).

### 2.3 Zur Vermutung "Z8010 in der DDR nicht verfuegbar/zu teuer"

Der UB8010 (DDR-Nachbau des Z8010) war 1985 dokumentiert (*Technische Beschreibung MMU U 8010*, Mikroelektronik Erfurt, Ausgabe 11/85, `z8010_mmu.md` §0) und
steckt in der P8000.  Warum die A5120.16 ihn nicht hat, ist **nicht belegt**.  Plausibel (*Annahme*): die EM-Karte ist eine billige Zusatzkarte zu einem
8-Bit-Buerorechner, und die Segmentweiche mit festem Segment je Prozess war die kleinste Loesung, die Mehrprogrammbetrieb mit Schutz ermoeglicht.
Ob der Baustein zur Entwurfszeit der EM-Karte schon lieferbar war, ist offen (Entstehungsjahr der EM-Karte nicht ermittelt).

## 3. Was der U8001 einer Abbildungshardware liefert (Grundlage fuer alle Varianten)

* Je Speicherzyklus: Segmentnummer SN0..SN6 (im nichtsegmentierten Betrieb die des PC), Offset A0..A15, N/S (System/Normal), Status ST0..ST3:
  `1100/1101` Befehlsholen, `1000` Daten, `1001` Stapel.  *gelesen (`a5120_16.md` §2.4, `z8010_mmu.md` §2)*
* **Code und Daten lassen sich ueber den Status sauber trennen**: jeder Befehlsabruf kommt mit `11xx`.  *gelesen*
* **Daten und Stapel lassen sich ueber den Status nicht trennen**: der Status `1001` kommt nur bei `push/pop/call/ret`/Interrupt, ein Zugriff ueber
  `ld r1,4(r15)` (Lokalvariable) hat Status `1000`.  Deshalb vergleicht die P8000 bei nichtsegmentierten Programmen die Adresse mit einem
  Grenzregister (NBR) statt den Status zu nehmen (`schaltplan_16bit.md` §1.2: "Status 1001 wird nicht ausgewertet").  *gelesen*
* Fehlerbehandlung: der Z8001 kann einen Befehl **nicht** abbrechen und wiederholen.  `SEGT` wird erst am Befehlsende als Trap angenommen; ein fehlerhafter
  Schreibzugriff muss von der Hardware unterdrueckt werden (Z8010: `SUP`).  Folge: **kein Nachladen von Seiten bei Bedarf (demand paging)**, nur Schutz,
  Verschiebung und Auslagern ganzer Prozesse; Stapelwachstum nur ueber eine Warnzone vor der Grenze (Z8010-Attribut `DIRW`, WEGA `grow`).  *gelesen (`z8010_mmu.md` §6)*

**Folgerung:** fuer V7-artige Prozesse (Text 64 KB + Daten/Stapel 64 KB) genuegt "Befehlsabruf ja/nein" als Unterscheidungsmerkmal.  Die Datenraum/Stapel-
Trennung der P8000 bringt keinen zusaetzlichen Adressraum (logisch bleiben es 64 KB fuer Daten+Stapel), nur unabhaengiges Wachsen und Verschieben.

## 4. Hardwarevarianten

### 4.1 Variante A: drei Z8010 wie P8000

Aufbau (gelesen, `schaltplan_16bit.md` §1, `hw_16bit.md` §5): Code-, Daten-, Stapel-MMU an gemeinsamem SN/AD/Status; eine Auswahllogik (74S51, NAND, NOR) legt je
Zyklus genau eine MMU ueber deren N/S-Eingang aktiv (Mode-Register `MST = 1, NMS = 0`); fuer nichtsegmentierte Benutzer zusaetzlich das **8-Bit-Grenzregister NBR**
mit zwei 74S85 (Adresse >= NBR -> Stapel-MMU); Steuerregister SCR (`MMU ON`, `SEG USR`); `SEGT`/`SUP` an CPU bzw. Speicher.

| | |
|---|---|
| Leistung | 3 x 64 Segmente, Basis in 256-Byte-Schritten, Grenze in 256-Byte-Bloecken, Attribute RO/SYS/EXC/CPUI/DIRW, Abwaertssegmente fuer den Stapel, Warnzone, Verletzungsregister.  Uebersetzung ohne Wartetakt bei 4 MHz (`z8010_mmu.md` §8). |
| Fuer MUTOS nutzbar | getrennter Text, Schreibschutz, Stapelwachstum, segmentierte Benutzerprogramme (Daten-/Stapel-MMU ueber SN6). |
| Nachteile | drei 48-polige NMOS-Bausteine, abgekuendigt, aber aus Restbestaenden kaeuflich (Angabe des Projektinhabers 2026-12-18; Beschaffung ist kein Ausschlussgrund); viel Platz und Strom; Programmierung ueber Spezial-E/A pro Deskriptor (Kontextwechsel = bis zu 3 x 64 x 4 Byte umladen oder Segmente ueber `MSEN` umschalten); zusaetzliche TTL-Logik fuer NBR und Auswahl.  Die Softwarevorlage WEGA ist System-III-Linie und hier nur Referenz (`original/wega/README.md`), der MUTOS-Kernel muesste trotzdem eigenen Code bekommen. |
| Kompatibilitaet | WEGA-Binaerkompatibilitaet bringt die Platine **nicht** (E/A der A5120.16 ist voellig anders als P8000); "wie P8000" ist also nur ein Schaltungsvorbild. |

### 4.2 Variante B: Segmentweiche erweitern ("Segmentregister je Raum")

Kleinste Erweiterung der vorhandenen Logik: statt `SN0..SN3` waehlt ein kleines Register das physische 64-KB-Segment, und zwar getrennt fuer
Befehlsabruf und Datenzugriff im Normalbetrieb (2 x 4 Bit, dazu ein Schreibschutzbit fuer den Coderaum).  Systembetrieb bleibt Modus 2.

* Leistung: getrennter Text (`E811`) mit 64 + 64 KB, Schreibschutz des Texts, geteilter Text (zwei Prozesse, gleiches Codesegment).
* Grenzen: Granularitaet 64 KB (ein `E811`-Prozess belegt immer 128 KB, auch fuer 8 KB Code) -- auf 1 MB passen dann nur 7 solche Prozesse; kein Stapel-/Grenzschutz.
* Aufwand: ein Latch mehr, ein Multiplexer, ein paar Gatter; Programmierung = ein Registerwort beim Kontextwechsel.  Sehr gering.
* Bemerkenswert: die heutige Segmentweiche hat in **Modus 1** schon eine Befehl/Daten-Unterscheidung (SG0 = Befehlsabruf, SG1 = N/S, `a5120_16.md` §2) --
  das Prinzip ist der Karte also nicht fremd, nur auf zwei Bits beschraenkt.

### 4.3 Variante C (empfohlen): Abbildungs-SRAM mit 4-KB-Seiten

Ein schnelles SRAM bildet logische Seiten auf physische Seiten ab.  Vorschlag (Entwurf, *nicht* durchgerechnet):

```
SRAM-Adresse (12..15 Bit) = Kontext (4..6 Bit, Register, vom Kernel je Prozess gesetzt)
                          | I/D  (1 Bit: Status 11xx = Befehlsabruf)
                          | SN0..SN3 (4 Bit, nur fuer segmentierte Benutzer; nichtsegmentiert = 0 oder PC-Segment)
                          | A15..A12 (4 Bit, Seite im 64-KB-Raum)
SRAM-Datenwort (16 Bit)   = physische Seite (8 Bit fuer 1 MB / 4 KB; 12 Bit liessen 16 MB zu)
                          | V (gueltig) | W (beschreibbar) | X (Warnzone: Zugriff erlaubt, aber SEGT) | Reserve
```

* **Nur im Normalbetrieb wirksam**; Systembetrieb (N/S = System) geht unveraendert durch Modus 2 -> der Kernel sieht weiter Segment 0 und erreicht jedes
  physische Segment wie heute ueber das Segmentwort (`fubyte`, `copyseg`).  Mapper aus = heutiges Verhalten bitgleich; ein ungeaenderter MUTOS-Kernel laeuft.
  *Nachtrag 2026-12-23 (Plan 61):* zusaetzlich wird im Systembetrieb das Befehlsholen in Segment 0 abgebildet (Code/Daten-Trennung des Kernels; Zusatzterm in `gal/segsel.pld`,
  Pflichten `em1024_schaltung.md` 7.1).  Bei `MAPEN = 0` und damit fuer das originale MUTOS aendert sich nichts.
  *Nachtrag 2026-12-24:* bei `MAPEN = 1` laeuft jetzt der ganze Systembetrieb ausser dem Tabellenfenster durch den Mapper, auch Daten und Stapel (`segsel_systemdaten.md`).
  "Nur im Normalbetrieb wirksam" und "Systembetrieb = unveraendert" hier und in den folgenden Abschnitten sind insoweit ueberholt.
* Fehler (V = 0, oder Schreiben bei W = 0): Schreibimpuls zum Speicher unterdruecken, `SEGT` an den U8001 (auf der neuen Platine verdrahten -- auf der
  A5120.16 fest H), Fehleradresse und Status in ein Leseregister latchen (wie VTR/VOFF des Z8010).  Der Kernel hat den Trapfall 9 im V7-Gerippe schon (`speicher.md` §5.9).
* Laden der Tabelle: der Kernel schreibt die Eintraege ueber ein E/A-Fenster (Adresse + Datum) oder blendet das SRAM im Systembetrieb in Segment 0 ein.
  Kontextwechsel = ein Registerwort (Kontextnummer); Tabellen der im Speicher liegenden Prozesse bleiben stehen (16 Kontexte x 32 Eintraege reichen fuer
  15 nichtsegmentierte Prozesse; mit SN-Bits 16 x 512).
* Zeitbedarf (*abgeleitet*): der Z8010 braucht bis 175 ns und kommt bei 4 MHz ohne Wartetakt aus (`z8010_mmu.md` §8); ein SRAM mit 10..15 ns plus ein
  CPLD/GAL mit 7..10 ns liegt weit darunter.  SN ist eine Taktperiode vor `/AS` gueltig, A15..A12 mit `/AS`.  Die genaue Rechnung gegen das Speicher-
  timing der neuen Platine steht aus (offen 8.1).
* Bauteile: 1 bis 2 SRAM (z. B. 32K x 8, 5 V, gaengig), 1 CPLD/GAL fuer Auswahl, Fehlerlogik und Register, 1 bis 2 Latches.  Alles heute lieferbar.
* Was es bringt, mehr als A fuer MUTOS:
  1. **Prozessgroesse nach Bedarf**: ein Prozess belegt nur seine Seiten (Text + Daten + Stapel, je auf 4 KB gerundet).  Auf 1 MB passen deutlich mehr als 15 Prozesse,
     Ein-/Auslagern bewegt nur die belegten Seiten.
  2. **Getrennter Text** (`E811`): Coderaum und Datenraum je 64 KB.  Nichtsegmentierte Programme brauchen **keine** NBR-Logik.
  3. **Geteilter Text** (V7-Texttabelle) und **Schreibschutz** des Texts.
  4. **Stapelschutz/-wachstum**: Luecke zwischen `brk` und Stapel als ungueltige Seiten, unterste Stapelseite mit X-Bit (Warnzone) -> `grow`.
  5. **Fenster fuer grosse Daten** ohne neuen Compiler (8.3): ein Systemaufruf blendet physischen Speicher in einen Teil des Datenraums (V7 `sysphys`, in MUTOS entfernt).
  6. Segmentierte Benutzerprogramme spaeter moeglich (SN-Bits im Index), ohne Platinenaenderung.
* Ein-/Ausgabe ueber den U880 (`mutos_io`) ist nicht betroffen: der U880 adressiert physisch ueber sein Fenster (SG0P..SG3P); der Kernel uebergibt im Postfach
  wie heute physisches Segment + Offset.  Einzige Bedingung: ein Uebertragungsauftrag darf keine Seitengrenze physisch nicht zusammenhaengender Seiten
  ueberspannen -- einfachste Loesung: Speicher je Prozessteil zusammenhaengend zuteilen (wie V7 `malloc(coremap)`), der Mapper verschiebt dann nur.

### 4.4 Vergleich

| | A: 3 x Z8010 | B: Segmentregister | C: Abbildungs-SRAM |
|---|---|---|---|
| Code+Daten getrennt (64+64 KB) | ja | ja | ja |
| Granularitaet | 256 B | 64 KB | 4 KB |
| Prozesse auf 1 MB (kleine Programme) | viele | 15 (`E807`) / 7 (`E811`) | viele |
| Schreibschutz Text, geteilter Text | ja | ja | ja |
| Stapelgrenze / Wachstum | ja (DIRW) | nein | ja (V/X-Bit) |
| Segmentierte Benutzer | ja | nein | ja (mit SN-Bits) |
| Bauteile | 3 x 48-Pin NMOS (Restbestand) + TTL | 2..3 TTL/GAL | 1..2 SRAM + CPLD/GAL |
| Kontextwechsel | Deskriptoren umladen / MSEN | 1 Registerwort | 1 Registerwort |
| Platinenrisiko | Platz, Strom, Zusatzlogik (Bauteile aus Restbestand erhaeltlich) | gering | gering |
| Kernelaufwand | hoch (Deskriptoren, NBR, 3 MMUs) | gering | mittel |

**Wahl: C.**  Grund: gleiche Faehigkeiten wie die P8000-Loesung fuer alles, was MUTOS/V7 nutzen kann, ohne NBR-Logik, mit einem Registerwort
je Prozesswechsel; dazu die 4-KB-Granularitaet, die auf der EM1024 den eigentlichen Engpass (64 KB je Prozess) aufhebt.  Wer Platz sparen will, kann B als
Teilmenge von C bauen (ein Eintrag je Raum statt 16) -- die Kernelschnittstelle bleibt dieselbe.  Einen Z8010-Vorhalt neben C auf die Platine zu setzen, empfehle ich
**nicht**: er braeuchte die P8000-Auswahllogik zusaetzlich, und es gaebe keine Software, die ihn nutzt.
Nachtrag 2026-12-18: Z8001/Z8010 sind aus Restbestaenden kaeuflich; die Beschaffung faellt als Argument gegen A weg.  Fuer A sprechen dann die 256-Byte-Granularitaet,
eine erprobte Schaltung (P8000) und WEGA als Referenz fuer den Kerneltreiber.  Die Wahl bleibt C wegen des einfacheren Kontextwechsels, der fehlenden NBR-/Auswahllogik
und des kleineren Kernelaufwands; wer die P8000-Naehe hoeher gewichtet, kann A bauen -- die Softwarestufen in Abschnitt 6 gelten fuer beide.

### 4.5 Festgelegtes Ziel und Minimalschaltung (Stand 2026-12-18)

**Ziel (Projektinhaber, 2026-12-18):** die neue EM1024-Platine bekommt eine **zuschaltbare Trennung von Programm und Daten** (PDP-11 `411`, MUTOS `E811`).
Begruendung: libc und Optimierer von MUTOS-plus sind inzwischen verkleinert, der Code ist damit etwa so gross wie auf der PDP-11 (Messung vor dieser Ueberarbeitung:
Eigencode-Faktor 1,04 Median, `mutos-plus/doc/codegroesse_z8000_pdp11.md`).  Programme der "grossen" PDP-11 (5.6) sollen laufen.  Schutz, Seitengranularitaet und
segmentierte Programme sind **kein** Ziel; Overlays nur, soweit billig.  Bauteile: so wenige wie moeglich, kein TTL-Grab, moeglichst ohne GAL.
Damit genuegt eine Teilmenge von Variante B; Variante C (Mapper) ist fuer dieses Ziel ueberdimensioniert.

**Was schon da ist** (*gelesen*, `doc/referenz/a5120_16.md` §7.3): die Segmentweiche A42 (74253) waehlt in Modus 1 zwischen `INSTR` und `N/S`; das Signal
**`INSTR` (Status 1100/1101 = Programmraum) erzeugt der vorhandene Statusdecoder bereits**.  Der Befehl/Daten-Unterschied muss also nicht neu dekodiert werden.

#### 4.5.1 Getrennte I/D: drei Bausteine

```
                 SEP, DSEG0..3  (Register, vom Kernel per Wort-OUT gesetzt, RESET16 loescht)
                      |
SN0..SN3 ---->[B]  74HCT157  [A]<---- DSEG0..3
                      | S
                      +---- SEL = NAND(SEP, N/S=Normal, /INSTR)        (1 Gatter 74HCT10)
                      v
               SN'0..SN'3  ---> bisheriger Eingang "Modus 2" der Segmentweiche (heute SN0/SN1, EM1024 SN0..SN3)
```

* **Logik:** im Normalbetrieb, bei gesetztem `SEP` und bei jedem Zugriff, der *kein* Befehlsabruf ist (Daten, Stapel), ersetzt das Register `DSEG` die Segmentnummer;
  Befehlsabrufe behalten die Segmentnummer des PC (= Codesegment).  Systembetrieb und `SEP = 0` laufen unveraendert durch -> **ohne `SEP` bitgleich das heutige Verhalten**,
  ein ungeaenderter Kernel und alle `E807`-Programme laufen wie bisher.
* **Bauteile:**
  1. **74HCT273** (8-Bit-Register mit Ruecksetzeingang): Bit 0..3 `DSEG`, Bit 4 `SEP`, Bit 5..7 frei (Vorhalt Overlay).  `/MR` an dieselbe Ruecksetzleitung wie A33
     (RESET16), damit `SEP` nach dem Einschalten 0 ist.  Takt = Schreibstrobe einer neuen U8001-E/A-Adresse.
  2. **74HCT157** (4 x 2:1-Multiplexer) vor dem Segmenteingang.
  3. **74HCT10** (3 x NAND mit 3 Eingaengen): ein Gatter fuer `SEL`, ein bis zwei fuer die Adressdekodierung der neuen E/A-Adresse (Verknuepfung des vorhandenen
     U8001-E/A-Schreibstrobes mit einem freien Adressbit; genaue Adresse beim Platinenentwurf festlegen).
  HCT statt HC wegen der TTL-Pegel der uebrigen Karte.  Kein GAL, kein SRAM, keine Leiterplattenflaeche der Rede wert.
* **Zeitbedarf** (*abgeleitet*): SN ist eine Taktperiode vor `/AS` gueltig, der Status ebenfalls frueh in T1; der 157 fuegt rund 20 ns ein.  Zum Vergleich: der Z8010
  braucht bis 175 ns und kommt bei 4 MHz ohne Wartetakt aus (`z8010_mmu.md` §8).  Gegen das Speichertiming der neuen Platine nachrechnen.
* **Schutz als Nebeneffekt:** ein `SEP`-Programm kann sein Codesegment nicht beschreiben -- alle Datenzugriffe gehen nach `DSEG`.  Ein Programm kann auch kein fremdes Segment
  waehlen (das Register ist ueber E/A-Befehle erreichbar, die im Normalbetrieb privilegiert sind, gemessen `gastversuche.md` V2).
* **Geteilter Text** geht: zwei Prozesse mit gleichem Codesegment und verschiedenem `DSEG` (V7-Texttabelle).
* **Bedingung an die Programme:** keine Datenzugriffe ueber `LDR`/`LDAR` (PC-relativ): sie laufen mit Status *Programmraum* (`k1520emu: doc/p8000/z8000_abdeckung.md`
  Zeile 71) und traefen das Codesegment.  `c1`, `c2`, `libc`, `libm` enthalten **keine** `ldr`/`ldar` (gemessen 2026-12-18:
  `rg -i '\bldrb?\b|\bldar\b' mutos-plus/userspace/c1 mutos-plus/userspace/c2 mutos-plus/userspace/libc mutos-plus/userspace/libm` ohne Treffer).  Umgekehrt koennte ein Programm damit Konstanten aus dem Code lesen -- so war es bei Zilog gedacht.
* **Speicher:** ein `E811`-Prozess belegt zwei 64-KB-Segmente.  Auf der EM1024 (15 Benutzersegmente) also z. B. 5 grosse + 5 kleine Prozesse im Speicher; der Rest wird ausgelagert.

**Kernel** (gegenueber 5.1 deutlich kleiner, weil es keine Abbildungstabelle gibt): `usegm` in Code- und Datensegment aufteilen (`trapent` schreibt das Codesegment in den
Rahmen, `fubyte..copyout` nehmen das Datensegment), `resume` schreibt beim Prozesswechsel ein Wort in das neue Register; `getxfile` nimmt `E811` an und belegt zwei Segmente;
`swap`/`xswap`/`swapin`/`newproc` behandeln Code und Daten getrennt; V7-Texttabelle fuer geteilten Text; `fuibyte`/`fuiword` fuer `ptrace`/`adb`.

#### 4.5.1a Noch einfacher: Segmentpaar und freies A33-Bit (Kernel passt sich an, ein Baustein)

Vorgabe Projektinhaber (2026-12-18): Aenderungen an Compiler oder Kernel sind erlaubt, wenn die Schaltung dadurch einfacher wird.  Zwei Kernelkonventionen sparen
Register, Multiplexer und Adressdekodierung:

1. **Segmentpaar statt Datensegmentregister:** ein `E811`-Prozess bekommt immer ein **Paar** `2k` (Code) / `2k+1` (Daten).  Die Hardware muss dann nur noch **SN0 auf 1 zwingen**,
   statt vier Bits umzuschalten:
   `SN0' = SN0 ODER (SEP UND Normalbetrieb UND nicht INSTR)`.  SN1..SN3 bleiben unberuehrt.
2. **`SEP` = A33 Bit 5:** die Segmentweiche wertet A33 Bit 5 (`AD5*`) nur in Modus 0 aus (`a5120_16.md` §7.3: A42-Eingaenge C0 = C1 = `AD5*`, C3 = SN); MUTOS laeuft
   immer in Modus 2 (A33 = C7H beim Start, `mutos-plus/kernel/asm/low.s:216`).  **Im Modus 2 ist Bit 5 frei** -> kein neues Register, keine neue E/A-Adresse (die vorhandene
   Dekodierung wertet ohnehin nur AD7 aus und schreibt A33 und A35 gemeinsam, §7.3 -- ein drittes Register braeuchte dort neue Dekodierlogik).

**Bauteil:** eine UND-ODER-Funktion aus 4 Eingaengen (`AD5*`, N/S, `/INSTR`, SN0).  Mit **einem 74HCT10** (3 x NAND3), wenn `/INSTR` (aktiv hoch bei *Nicht*-Befehl) als
Signal vorliegt: `g1 = NAND(AD5*, NS, /INSTR)`, `g2 = NAND(SN0, SN0, SN0)`, `SN0' = NAND(g1, g2, H)`.  Liefert der Statusdecoder (DS8205, Ausgaenge aktiv tief) nur
`/S12` und `/S13`, wird es ein **74HCT20** (`NAND4(AD5*, NS, /S12, /S13)`) plus ein Inverter -- zwei Gehaeuse oder ein freies Gatter der neuen Platine.  Die Pegel sind am
Schaltplan der neuen Platine festzulegen (*offen*).  Der Ausgang ersetzt SN0 am Modus-2-Eingang der Segmentweiche.

**Kernel** (alles in `low.s`, `slp.c`, `sys1.c`, `text.c`, `bio.c`; *abgeleitet* aus dem heutigen Code):
* A33 hat einen Schatten `L8DC2`; `trapent` legt ihn im Rahmen ab (`low.s:271-272`) und schreibt ihn bei der Rueckkehr zurueck (`low.s:296-298`).  `_spl0`/`_spl1` maskieren mit
  `00C0` und **loeschen Bit 5** (`low.s:391-407`) -> Maske auf `00E0`; bei der Rueckkehr in den Benutzerbetrieb Bit 5 = `u_sep` des laufenden Prozesses setzen.
  Im Systembetrieb ist Bit 5 wirkungslos (N/S im Gatter), der Kernel erreicht beide Segmente direkt.
* Speicherzuteilung: `E811` braucht ein freies Paar (2,3), (4,5) ... (14,15); `E807`-Prozesse duerfen jedes Segment nehmen.  Fehlt ein Paar, wird ausgelagert (V7-`sched`-Logik).
* Benutzerdaten (`fubyte..copyout`, `physio`, `core`, `ptrace`): Datensegment = `usegm | 0x0100`, wenn `u_sep`.
* `getxfile` nimmt `E811` an (Text ins gerade, Daten/BSS/Stapel ins ungerade Segment); `swap`/`xswap`/`swapin`/`newproc` behandeln zwei Segmente.
* **Compiler:** keine Aenderung (`ld -i` erzeugt `E811`; Bedingung "kein `LDR`/`LDAR` auf Daten" ist erfuellt, 4.5.1).

**Was man gegenueber 4.5.1 aufgibt:** geteilter Text (das Datensegment haengt fest am Codesegment), freie Platzwahl (nur Paare; auf der EM1024 hoechstens 7 `E811`-Prozesse
gleichzeitig im Speicher, auf der EM256 genau einer, Paar 2/3).  Fuer das Ziel "PDP-11-Programme lauffaehig" ist beides verzichtbar.

**Verworfen -- null Bauteile:** Benutzerprogramme segmentiert laufen lassen (der Z8001 kann im segmentierten Normalbetrieb jedes Segment adressieren).  Ohne Abbildungshardware
haette dann jeder Prozess Zugriff auf Kernel und fremde Prozesse, und es braeuchte einen segmentierten Compiler (5.4).

#### 4.5.1b Bedarfsgenaue Belegung: was sie bringt und kostet

Mit 4.5.1/4.5.1a belegt jeder Prozess weiter **mindestens ein ganzes 64-KB-Segment** (`E811`: zwei).  Eine echte MMU (Z8010: 256-Byte-Schritte; Mapper C: 4-KB-Seiten)
belegt nur, was Text + Daten + BSS + Stapel brauchen.

* **Groessenordnung** (Text+Daten gemessen, `codegroesse_z8000_pdp11.md`; BSS/Stapel *Annahme* einige KB): `sh` 16 746 + 1 534 B, `login` 8 468 + 1 436, `ls` 7 540 + 704,
  `cat` 3 782 + 290, `update` 486 + 30.  Typische Prozesse nutzen also **2 bis 25 KB von 64 KB** (5 bis 40 %).
* **Gewinn:** mehr Prozesse gleichzeitig im Speicher.  EM1024 heute: hoechstens 15 (mit `E811`-Paaren weniger); bedarfsgenau bei 4-KB-Seiten und z. B. 16 KB Mittel
  *abgeleitet* rund 60.  Das zaehlt bei mehreren Terminals und Pipelines (`cc` = `cpp`/`c0`/`c1`/`c2`/`as`/`ld` nacheinander, Shell, `getty` je Leitung, `update`, `cron`).
  Bei Einbenutzerbetrieb mit wenigen Prozessen reichen 15 Segmente meist (*Annahme*, Prozesszahl nicht gemessen).
* **Kein Gewinn beim Auslagern:** MUTOS schreibt schon heute nur u-Bereich, Text+Daten und den benutzten Stapel (`speicher.md` §5.6), nicht das ganze Segment.  Gewinn nur bei `fork`
  (heute Kopie von 256 Klicks im Speicher) und beim Speicherloeschen in `exec`.
* **Kosten:** Abbildung der Adressbits A15..A12 (bzw. feiner) -> Abbildungs-SRAM oder Z8010.  Kleinste denkbare Form ohne Schutzlogik (*Entwurf*): 1 schnelles SRAM
  (Index Kontext + I/D + A15..A12, Ausgang physische 4-KB-Seite), 1 Kontextregister, 1 Datenbustreiber zum Beschreiben, 2 x 74HCT157 fuer den Systembetrieb
  (Umgehung) -- etwa 5 bis 6 Gehaeuse; unbenutzte Seiten zeigen auf eine Abfallseite statt einen Trap auszuloesen.  Kritisch ist das Timing: A15..A12 sind erst mit `/AS`
  gueltig, die Uebersetzung liegt im Adresspfad des Speichers (bei SN nicht, SN kommt einen Takt frueher).  Der Kernelaufwand entspricht 5.1 (Seitentabellen, Zuteilung je Seite).
* **Einordnung:** das ist der eigentliche Mehrwert einer echten MMU gegenueber 4.5.1a; fuer "PDP-11-Programme lauffaehig" nicht noetig.  Wer ihn spaeter will, sollte
  auf der Platine einen Steckplatz/Vorhalt fuer einen Mapper vorsehen (Segment- und Adressleitungen A12..A15 ueber einen Stecker oder eine Bruecke fuehren).

#### 4.5.2 Overlays: was sie an Hardware brauchen

| Art | Hardware | Bemerkung |
|---|---|---|
| **Handgesteuert, V7 `405`** (exec ersetzt den Code, Daten bleiben, 5.5) | **keine** | geht schon auf der heutigen Karte; mit `SEP` noch einfacher, weil der neue Code einfach in ein anderes Codesegment geladen wird |
| **Automatisch (2BSD), Umschalten durch Kopieren** | **keine** zusaetzlich zu 4.5.1 | Kernel kopiert beim Wechsel das Overlay (z. B. 16 KB) aus einem Ablagesegment in das Codesegment.  Dauer *Annahme*: `ldir` mit etwa 9 Takten je Wort -> 8 192 Worte ~ 18 ms je Wechsel bei 4 MHz.  Tragbar, wenn selten gewechselt wird; bei `vi` (Wechsel in Bedienschleifen) unklar |
| **Automatisch, Umschalten durch Hardware-Fenster** | **+3 Bausteine** | Befehlsabrufe im Fenster C000..FFFF (`INSTR`, A15, A14, `OVL`) nehmen die Segmentnummer aus einem zweiten Register `OSEG`; Wechsel = ein Registerwort, Mikrosekunden |

Hardware-Fenster im Einzelnen: zweites **74HCT273** (`OSEG0..3`, `OVL`), zweiter **74HCT157** in Reihe vor dem ersten (Codeseite: SN oder `OSEG`), **74HCT20** (2 x NAND mit 4 Eingaengen:
`INSTR`, A15, A14, `OVL`; zweite Haelfte fuer die E/A-Dekodierung).  Einschraenkungen (*abgeleitet*): (a) A15/A14 sind erst mit `/AS` gueltig (gelatchte Adresse) -- dieser Pfad ist
spaeter als der SN-Pfad und muss gegen das Speichertiming geprueft werden; (b) ohne Umsetzen von A15/A14 liegt jedes Overlay im Bereich C000..FFFF *seines* Segments, die
unteren 48 KB dieses Segments bleiben fuer Overlays ungenutzt (koennen aber Daten- oder Codesegment eines anderen Prozesses sein, wenn dessen Programm C000..FFFF nicht braucht --
in der Praxis eher verschenkt).  Vier Overlays je Segment braeuchte zwei weitere Registerbits und einen weiteren 157 fuer A15/A14.

**Empfehlung (ersetzt durch 4.5.1a):** 4.5.1a bauen (ein, hoechstens zwei Gehaeuse); 4.5.1 nur, falls geteilter Text gewuenscht ist.  Fuer das Overlay-Fenster nur den **Platz vorsehen** (Footprints fuer 273, 157, 20, Bruecke statt 157 im SN-Pfad), nicht bestuecken.
Zuerst pruefen, ob `ex`/`vi` mit der verkleinerten libc ueberhaupt Overlays braucht (Bau von `ex` 2.13 im Gast, 5.6); wenn ja, zuerst Overlays durch Kopieren (keine Hardware) und die
Wechselhaeufigkeit messen; erst wenn das zu langsam ist, das Fenster bestuecken.

### 4.6 Aufwandsvergleich bedarfsgenaue Belegung: Z8010 gegen Mapper (2026-12-18)

Annahmen: Ziel ist getrennte I/D **plus** bedarfsgenaue Belegung fuer nichtsegmentierte Programme; Z8010 aus Restbestand verfuegbar; Kernel- und Werkzeugaenderungen erlaubt.
Aufwandsangaben sind Einschaetzungen (*Annahme*), keine Messung.

**Der Kernunterschied** (*abgeleitet*): ein nichtsegmentiertes Programm hat je Raum **genau eine** Segmentnummer.  Der Z8010 gibt je Segmentnummer **einen** Deskriptor
(Basis + Grenze, aufwaerts *oder* abwaerts).  Der Datenraum der V7-Programme hat aber zwei Enden: Daten/BSS/`brk` unten, Stapel oben, Luecke dazwischen.  Die P8000 loest das
mit einer **dritten** MMU (Stapel) und dem Grenzregister NBR mit Komparatoren (4.1).  Der Mapper bildet je Raum 16 Seiten zu 4 KB ab -- das ist im Aufbau die
**PDP-11-MMU** (8 Seiten zu 8 KB je Raum, Basis + Laenge): V7 `estabur`/`sureg` (`original/unix-v7/usr/sys/sys/ureg.c`) belegen Text-, Daten- und Stapelseiten mit
zusammenhaengendem physischem Speicher, Stapel oben, Luecke ungemappt -- das laesst sich fast woertlich uebertragen.

Zwei Z8010-Varianten:
* **Z3 (wie P8000):** Code-, Daten-, Stapel-MMU + NBR (8-Bit-Register, 2 Komparatoren) + Auswahllogik.
* **Z2 (vereinfacht durch Softwarekonvention):** nur Code- und Daten-MMU; Auswahl ueber `INSTR` an den N/S-Eingaengen (wie P8000, `MST = 1`).  Stapel **unter** die Daten legen:
  Datenraum = `[0 .. S)` Stapel (waechst nach 0), `[S .. brk)` Daten/BSS; ein Aufwaertsdeskriptor 0..`brk` deckt beides.  Aenderungen: `ld` (Datenursprung `S` statt 0),
  `crt0`/`exec` (SP = `S`), feste Stapelgroesse je Programm (Kopffeld oder Vorgabe, z. B. 8 KB), Stapelueberlauf unter 0 laeuft nach FFFF = ausserhalb der Grenze -> Segmentfehler.
  Kein Stapelwachstum wie V7 `grow`.

| | Z3 (3 x Z8010) | Z2 (2 x Z8010 + Stapel unten) | Mapper (SRAM) |
|---|---|---|---|
| Bausteine | 3 x Z8010 (48 Pins, NMOS), NBR-Register, 2 x 74HCT85, Auswahl 2-3 Gatter-ICs, Spezial-E/A-/CS-Dekodierung 1, Durchreich-Treiber fuer Systembetrieb 2 x 74HCT244 -> **etwa 10** | 2 x Z8010, Auswahl/Dekodierung 1-2, Treiber 2 -> **etwa 6** | SRAM 1, Kontextregister 74HCT273 1, Datenbustreiber 74HCT245 1, Gatter 1-2 -> **etwa 4-5**, alles kleine Standardteile |
| Adresspfad der Platine | Z8010 liefert A8..A23 (Basis + Offset-High-Byte): A8..A15 zum Speicher kommen **aus der MMU**, nicht mehr vom Adresslatch; Umbau des Speicher-Adresspfads | wie Z3 | nur A12..A15 + Segment werden ersetzt; A0..A11 unveraendert |
| Timing | Datenblatt: bis 175 ns, bei 4 MHz ohne Wartetakt (`z8010_mmu.md` §8), in der P8000 erprobt | wie Z3 | SRAM 10-15 ns + Gatter, nach `/AS`; eigene Rechnung noetig, aber grosser Abstand |
| Programmierung | Spezial-E/A (Status 3); die Karte dekodiert Status 3 heute **nicht** (`a5120_16.md` §7.3) -> neue Dekodierung | wie Z3 | Kontextregister per Spezial-E/A (neue Dekodierung von Status 3, 4.9); Tabelle im Systembetrieb als Segmente 64..79 les- und schreibbar (4.7.1) |
| Schutz / Fehler | eingebaut: Grenze, RO, SEGT, SUP (Schreibunterdrueckung), Fehlerregister | wie Z3 | nur mit Zusatz (Gueltig-/Schreibbit + Gatter + SEGT): +1 Gehaeuse; ohne: Abfallseite |
| Kontextwechsel | keiner noetig: 64 Deskriptoren je MMU, Prozess *i* behaelt Segmentnummer *i* (wie heute `usegm`) | wie Z3 | ein Registerwort |
| Granularitaet | 256 B (= MUTOS-Klick) | 256 B | 4 KB |
| Kernel | Treiber Spezial-E/A, Deskriptoren aus `estabur`, Segmentfehler (VTR/VOFF), V7-`expand` (Verschieben beim Wachsen); Vorlage WEGA nur als Referenz | wie Z3 ohne Stapel-MMU, dafuer Stapel-unten-Konvention in `exec`/`sbreak`/`core` | V7 `estabur`/`sureg`/`expand`/`grow` nahezu woertlich (Seiten statt PDP-11-Seiten), Zuteilung zusammenhaengend wie V7 -> keine Sonderfaelle fuer `mutos_io` |
| Werkzeuge | keine | `ld` Datenursprung, `crt0`, ggf. Kopffeld Stapelgroesse; `adb`/`core` anpassen | keine |
| Emulator (`k1520emu`) | **Z8010-Modell vorhanden** (`core/primitives/z8010.{h,cpp}`, P8000), Auswahllogik nachbilden | wie Z3 | neues, kleines Modell |
| Spaeter segmentierte Programme | ja (128 Segmente) | ja (64 je Raum) | nur mit SN-Bits im SRAM-Index (groesseres SRAM) |
| Gesamturteil | hoechster Hardware-Aufwand, erprobt | mittel; Hardware wie P8000-Teil, Software-Konvention weicht von V7/PDP-11 ab | geringster Hardware-Aufwand, V7-Software am naechsten, Timing selbst nachweisen |

**Einschaetzung:** fuer *bedarfsgenaue Belegung bei nichtsegmentierten V7-Programmen* ist der Mapper die kleinere und V7-naehere Loesung.  Der Z8010 lohnt sich, wenn (a) spaeter
segmentierte Programme kommen sollen, (b) eingebauter Schutz (Grenzen, RO, SUP) ohne eigene Logik gewuenscht ist oder (c) eine erprobte Schaltung wichtiger ist als die Teilezahl.
In beiden Faellen bleibt die Ein-Baustein-Loesung 4.5.1a der erste Schritt; der Vorhalt aus 4.5.1b (Segment- und A12..A15-Leitungen an einem Stecker) sollte so ausgelegt
werden, dass beide Zusatzplatinen moeglich bleiben -- fuer den Z8010 zusaetzlich A8..A11, Status ST0..ST3, N/S, `SEGT`, Schreibfreigabe.

### 4.7 Gewaehlt: Mapper -- Bauteile und Vertraeglichkeit mit EM256/Original-MUTOS (2026-12-18)

**Entscheidung Projektinhaber (2026-12-18):** die Mapper-Variante wird weiterverfolgt.  Anforderung: das **originale MUTOS 8000** (und alle EM256-Software) laeuft auf der
neuen Platine unveraendert.

**Ja, unter vier Bedingungen** (*abgeleitet*):

1. **Aus nach dem Ruecksetzen = Durchreichen.**  Ein Freigabebit `MAPEN` im Kontextregister wird von RESET16 geloescht (74HCT273 mit `/MR`, wie A33).  Bei `MAPEN = 0`
   -- und bei `MAPEN = 1` im Systembetrieb -- gehen Segment und A15..A12 **unveraendert** an den Speicher.  Das SRAM ist nach dem Einschalten undefiniert (Pflichten der Software: `em1024_schaltung.md` 7.1); deshalb darf es im
   Aus-Zustand **nicht** im Pfad liegen (keine Identitaetstabelle noetig, die originale Software nie laden wuerde).  Umsetzung: SRAM-Ausgaenge und ein 74HCT244 teilen sich die
   physischen Seitenleitungen; `/OE` des einen ist das Komplement des anderen.
   *Nachtrag 2026-12-23:* bei `MAPEN = 1` geht im Systembetrieb das Befehlsholen in Segment 0 durch den Mapper (Plan 61); fuer `MAPEN = 0` gilt der Satz unveraendert.
   *Nachtrag 2026-12-24:* bei `MAPEN = 1` laeuft jetzt der ganze Systembetrieb ausser dem Tabellenfenster durch den Mapper, auch Daten und Stapel (`segsel_systemdaten.md`).
2. **Hinter der Segmentweiche, vor dem 8/16-Umschalter A41.**  Der Mapper nimmt die von der Segmentweiche gebildete Segmentnummer (Modus 0, 1 oder 2) und sitzt nur im
   16-Bit-Pfad.  Damit bleiben Modus 0/1 (BIOS-Selbsttests, CP/A-Treiber) und das U880-Fenster (`mutos_io`, Ein-/Auslagern per Mailbox) unberuehrt.
3. **Eigene E/A-Adresse ohne Ueberschneidung.**  Heute schreibt **jede** U8001-E/A-Adresse mit AD7 = 1 die Register A33 und A35 (`a5120_16.md` §7.3).  Das Kontextregister braucht
   eine Unterscheidung.  **Entscheidung 2026-12-18 (4.9): Spezial-E/A** (`SOUTB`, Status 3), das die Karte heute nicht dekodiert -- die Dekodierung von A33/A35 bleibt
   unveraendert, kein Konflikt mit Standard-E/A-Ports von Kernel (nur `%0080`, gemessen: `rg -n -i '\b(out|outb)\b' mutos8000/kernel/asm/ref/*.s`) oder Pruefprogrammen.
   (Erster Entwurf war AD7 = 1, AD6 = 1 bei Standard-E/A.)
4. **Segmente wie EM1024.**  Die Vertraeglichkeit der Speicherausstattung ist schon nachgewiesen: das originale MUTOS bootet auf der EM1024 unveraendert und nutzt Segment 0..3
   (`mem = 196608`, gemessen im Emulator, `doc/referenz/em1024.md` §4, `mutos-plus/doc/em1024.md` Tabelle).  Der Mapper aendert daran im Aus-Zustand nichts.

**Bauteile (Entwurf):**

| Nr. | Baustein | Aufgabe |
|---|---|---|
| 1 | SRAM 32K x 8, 10..15 ns, 5 V (DIP-28 lieferbar) | Abbildungstabelle: Index = Kontext (4 Bit) + I/D (`INSTR`) + Segment (4 Bit, spaeter fuer segmentierte Programme; nichtsegmentiert konstant) + A15..A12; Ausgang = physische 4-KB-Seite (8 Bit = 1 MB) |
| 2 | 74HCT273 | Kontextregister: Kontext 0..3, `MAPEN` (Bit 4), Bit 5 frei, `PROTEN` (Bit 6), Bit 7 frei; RESET16 loescht |
| 3 | 74HCT245 | Datenbus <-> SRAM beim Lesen/Schreiben der Tabelle ueber die Segmente 64..79 (4.7.1) |
| 4 | 74HCT244 | Durchreichen bei `MAPEN = 0` oder Systembetrieb |
| 5 | 74HCT00 oder 74HCT10 | `/OE`-Auswahl SRAM/244, `/WE` des SRAM, E/A-Dekodierung des Kontextregisters, Erkennung Tabellenfenster (SN6 im Systembetrieb), I/D-Indexbit aus A11 statt `INSTR` im Fenster |
| 6 (optional, Schutz) | zweites SRAM 32K x 8 + freie Gatter aus 5 | Bits `V` (gueltig), `W` (beschreibbar), `X` (Warnzone): bei Verstoss `/WE` zum Speicher sperren und `SEGT` an den U8001 (auf der neuen Platine verdrahten); ggf. ein Latch fuer die Fehleradresse (+1) |

Damit **5 Gehaeuse** ohne Schutz, **6 bis 7** mit Schutz; kein GAL.

**Groesse der SRAMs** (*abgeleitet*): Index = Kontext 4 + I/D 1 + Segment 4 + A15..A12 4 = **13 Bit = 8 192 Eintraege**.  Beide SRAMs brauchen dieselbe Tiefe (gleicher Index);
das Schutz-SRAM braucht nur 3 Bit Breite (`V`, `W`, `X`), die 5 freien Bits koennen die Seitennummer erweitern (bis 32 MB) oder weitere Merkmale tragen.  Rein rechnerisch
genuegt 8K x 8 (6264); schnelle 8K-Typen sind aber kaum noch erhaeltlich, schnelle **32K x 8** (z. B. 62256-Bauform mit 10..15 ns, 5 V, DIP-28) gut -> **zweimal derselbe
32K-x-8-Typ**, A13/A14 auf Masse (oder als Reserve fuer mehr Kontexte).  Massgeblich ist die Zugriffszeit (10..15 ns), nicht die Groesse.  Die Ein-Baustein-Loesung 4.5.1a wird mit dem Mapper ueberfluessig (I/D steckt im Index), bleibt aber als
Rueckfall, falls der Mapper nicht bestueckt wird.

#### 4.7.1 Zugriff des Kernels auf die Tabelle: eigene Segmente (Entscheidung 2026-12-18)

Ein Programmierbit (`MAPPRG`: solange gesetzt, gehen Schreibzugriffe im Systembetrieb in das SRAM) wurde verworfen: auch `push`, `call` und Interruptrahmen wuerden dann
im SRAM landen.  Stattdessen ist die Tabelle **im Systembetrieb als Segmente 64..79 ansprechbar**:

* Speicherzyklus im Systembetrieb mit **SN6 = 1** -> nicht der Hauptspeicher, sondern die Mapper-SRAMs.  Segment **64 + s** (SN0..3 = s) ist die Tabelle fuer Zielsegment *s*
  im **aktuellen Kontext** (Kontextregister).
* Offset: A15..A12 = Seite, **A11 = I/D** (im Fenster ersetzt A11 das Befehlsabruf-Signal am Index), A0 = 0 (gerades Byte, AD8..15) Seiteneintrag, A0 = 1 Schutzeintrag;
  Wortzugriff = beide.  Lesen und Schreiben wie gewoehnlicher Speicher, Interrupts und Stapel unberuehrt.
* Hardware: Indexleitungen wie bei der Uebersetzung (SN0..3, A15..A12, Kontext); dazu ein Gatter fuer "SN6 und Systembetrieb und Speicherzyklus" und eins fuer die Wahl A11/`INSTR`
  am I/D-Indexbit -- passt in Baustein 5, kein zusaetzliches Gehaeuse.
* Ohne Mapper bzw. bei `MAPEN = 0`: die Segmente >= 16 verhalten sich wie heute auf der EM1024 (Spiegelung auf `SN & 15`); das originale MUTOS benutzt sie nicht.
  Das Fenster ist **unabhaengig von `MAPEN`** aktiv, sobald der Mapper bestueckt ist (der Kernel fuellt die Tabelle vor dem Einschalten).  Vertraeglichkeit setzt voraus,
  dass Original-Software im Systembetrieb nie Segmente >= 64 anspricht (Original-Kernel prueft Speicher nur bis 0x400 Klicks = Segment 0..3); Nachweis in M0.

**Hauptspeicher hinter dem Mapper** (*Vorschlag*, keine Datenblattpruefung in dieser Studie): **statisches RAM statt DRAM**.  Zwei SRAM **512K x 8** (5 V, DIP-32, 55 ns,
z. B. AS6C4008, neu erhaeltlich) ergeben 512K Worte x 16 Bit = **1 MB**; Adresse A1..A19 (A12..A19 vom Mapper bzw. Durchreichen), je Chip ein `/CE` fuer oberes/unteres Byte
(aus B/W und A0, fuer das U880-Fenster byteweise).  Vier Chips = 2 MB (dann 9 Bit Seitennummer, freies Bit im Schutz-SRAM).  Gegen DRAM spricht: Zeilen-/Spaltenmultiplex (2-3 x 157),
RAS/CAS-Zeitsteuerung, Auffrischen, Bausteine (1M x 1 wie 511000/TMS4C1024: 16 Stueck fuer 2 MB; 256K x 4: 8 Stueck fuer 1 MB) nur noch aus Altbestand -- genau das "TTL-Grab".
Zeitrahmen (*abgeleitet*): 55 ns SRAM + 10..15 ns Mapper + Dekodierung liegen weit unter dem Speicherzyklus des U8001 bei 4 MHz (drei Takte zu 250 ns); die Auffrischzyklen des
U8001 (Status 0001) laufen weiter und sind fuer SRAM bedeutungslos.  Paritaet: bei SRAM verzichtbar (*Annahme*; ob die Original-EM eine Paritaet auswertet, ist hier nicht geprueft).

**Bauteilwahl "praktisch heute", alles DIL** (Entscheidung Projektinhaber 2026-12-18: nachbaufreundlich, kein TTL-Grab; Haendlerangaben recherchiert 2026-12-18, Datenblaetter nicht im Detail geprueft):

| Aufgabe | Baustein | Gehaeuse | Stand |
|---|---|---|---|
| Hauptspeicher (2 Stueck = 1 MB, 4 = 2 MB) | Alliance **AS6C4008-55PCN**, 512K x 8, 55 ns, 2,7..5,5 V | PDIP-32, 600 mil | lieferbar (Digi-Key-Lager, RS) |
| Mapper und Schutz (je 1) | Alliance **AS7C256C-15PCN**, 32K x 8, 15 ns, 2,7..5,5 V | PDIP-28 (300 mil) | lieferbar; Vorgaenger AS7C256B-15PIN abgekuendigt |
| Mapper, falls Timing es zulaesst | Alliance **AS6C62256-55PCN**, 32K x 8, 55 ns | PDIP-28, 600 mil | lieferbar; nur wenn die Zeitrechnung 55 ns im Adresspfad erlaubt |
| Logik | 74HCT273, 74HCT245, 74HCT244, 74HCT00/10 | DIP | Standard |

Pruefen beim Entwurf: Eingangspegel der 2,7..5,5-V-SRAMs bei 5 V gegen TTL-Ausgaenge der vorhandenen Karte (VIH), sonst HCT-Treiber dazwischen.

**Offen fuer den Schaltungsentwurf:** Timing A15..A12 nach `/AS` -> SRAM -> Speicher; Pegel von `INSTR`/N/S; E/A-Adresse; Zeitverhalten des Tabellenfensters (SRAM-Zugriff statt Speicherzugriff, Hauptspeicher dabei gesperrt).  Emulator: Modell in `k1520emu` *vor* der Platine (Stufe M0, Abschnitt 6).

#### 4.7.2 Schaltungsoption G: Mapper-Logik in einem GAL (2026-12-18, *Entwurf*)

Ein **ATF22V10C** (DIP-24, 15 ns, mit TL866II Plus brennbar; JEDEC aus `galette`/`galasm`) ersetzt **drei** Logikbausteine des Mappers:

| ersetzt | im GAL |
|---|---|
| 74HCT273 Kontextregister | 6 Registerausgaenge (Kontext 0..3, `MAPEN`, `PROTEN`); Takt Pin 1 = `/DS`, Halten ueber Rueckfuehrung ausser bei Spezial-E/A-Schreiben (Status 3), gemeinsames asynchrones Ruecksetzen = RESET16 |
| 74HCT00/10 | `/OE`-Wahl SRAM/244, `/WE` Tabelle, Fenster SN6 im Systembetrieb, Indexbit A11 statt `INSTR` im Fenster, Dekodierung Status 3 |
| Schutzgatter | Schreibsperre und `SEGT` aus V/W/X des Schutz-SRAM |

Bleiben: Abbildungs-SRAM, Schutz-SRAM (optional), 74HCT245 (Tabellendaten, bidirektional), 74HCT244 (Durchreichen; eine Identitaetstabelle statt Durchreiche
geht nicht, das SRAM ist nach dem Einschalten leer und das Original-MUTOS fuellt es nicht).  **Mapper: 7 -> 5 Gehaeuse mit Schutz, 5 -> 4 ohne.**
Pinbudget (*Schaetzung*): Eingaenge `/DS`, ST0..3, R/W, N/S, SN6, A11, `INSTR`, MAPEN-Rueckfuehrung intern, AD0..5 (Registerdaten), RESET16, V/W/X = 20 von 22; Ausgaenge 6 Register + `/OE`x2, `/WE`, Indexbit, `SEGT`, Schreibsperre = 12 von 10
-> **zu viele**: entweder die Registerbits auf die Datenleitungen begrenzen und `/WE` aus `/DS` extern bilden, oder Schutzlogik in einen zweiten GAL zusammen mit der Hauptspeichersteuerung (4.9).  Im Schaltplan festlegen.
Zeit: ein GAL-Durchlauf (15 ns) statt zwei Gatterstufen, nur im Steuerweg (`/OE`, `/WE`, Fenster), nicht im Adressweg Latch -> SRAM -> Speicher; die knappste Reserve aus 4.8 (60 ns, Schreiben) wird *voraussichtlich* nicht kleiner -- mit Datenblattwerten nachrechnen.
Pruefung: die erzeugte `.jed`-Sicherungsbelegung in Python simulieren und erschoepfend gegen die Gatterbeschreibung vergleichen (alle Eingangskombinationen), gebrannten Baustein mit dem TL866 zuruecklesen.

### 4.8 Zeitrechnung Mapper + SRAM (2026-12-18)

**CPU-Werte (gelesen):** U8001 bei 4 MHz, `k1520emu: doc/trascripted/CPU_U8001_8002.md`, Tabelle 10.1 (Robotron-Beschreibung, Transkription; Zahlen = Formel mit `tcc = 250`, `twCH = 105`):

| Nr. | Groesse | Wert |
|---|---|---|
| 11 | Adresse gueltig -> Lesedaten muessen gueltig sein, `tdA(DR)` | **475 ns** (max. Zeit, die der Speicher hat) |
| 27 | `/AS` steigend -> Lesedaten gueltig, `tdAS(DR)` | **360 ns** |
| 25 | Adresse gueltig vor `/AS` steigend, `tdA(AS)` | >= 55 ns |
| 48 | Status gueltig vor `/AS` steigend, `tdS(AS)` | >= 50 ns |
| 36 | Adresse gueltig -> `/DS` fallend (Lesen), `tdA(DSR)` | >= 180 ns |
| 33 | `/DS` fallend -> Lesedaten gueltig, `tdDSR(DR)` | 205 ns |
| 40 | `/DS`-Breite beim Schreiben, `tWDSW` | >= 185 ns |
| 55 | `SEGT`-Setzzeit vor Takt steigend | 70 ns |
| -- | SN0..SN6 | "etwa einen Zyklus vor AD0..AD15 gueltig" (Text 8.4.2) |

**Bauteilzeiten (*Annahme*, typische Hoechstwerte bei 5 V; vor dem Entwurf gegen die Datenblaetter pruefen):** Adresslatch 74HCT573 40 ns; Statusdecoder 30 ns; Gatter 15 ns;
Multiplexer (Segmentweiche/8-16-Umschalter, 74HCT257) 35 ns; Datenbustreiber 74HCT245 35 ns; Mapper-SRAM `tAA` 15 bzw. 55 ns; Hauptspeicher AS6C4008 `tAA` 55 ns, `tOE` 30 ns.

**Pfade** (Bezug: Adresse gueltig an AD; Rechnung `python3` in der Sitzung, Formeln unten):

| Pfad | Mapper 15 ns | Mapper 55 ns | Grenze | Reserve |
|---|---|---|---|---|
| Index des Mappers stabil = max(Latch 40, Statusdecoder 30 + Gatter 15 fuer `INSTR`/N/S) | 45 | 45 | -- | -- |
| Physische Adresse am Hauptspeicher = Index + Mapper + Umschalter 35 | 95 | 135 | -- | -- |
| **Lesen**: + `tAA` 55 + Treiber 35 | **185** | **225** | 475 (`tdA(DR)`) | **290 / 250 ns** |
| Lesen, streng ab `/AS` gerechnet (als ob die Adresse erst mit `/AS` gueltig waere) | 185 | 225 | 360 (`tdAS(DR)`) | 175 / 135 ns |
| Lesen ueber `/DS`: Gatter 15 + `tOE` 30 + Treiber 35 | 80 | 80 | 205 (`tdDSR(DR)`) | 125 ns |
| **Schreiben**: Adresse am Speicher vor `/WE` fallend (`/WE` aus `/DS` + Gatter = 195) | 95 | 135 | 195 | 100 / 60 ns |
| **Schutz**: Schreibsperre aus Schutz-SRAM (Index 45 + 15 + Gatter 15) vor `/WE` | 75 | 75 | 195 | 120 ns |
| `/WE`-Breite: `tWDSW` gegen Schreibpulsbreite des SRAM (typ. 40..45 ns) | 185 | 185 | >= 45 | 140 ns |

**Ergebnis (*abgeleitet*):** beide Mapper-SRAMs passen **ohne Wartetakt**, die kleinste Reserve ist 60 ns (Schreiben mit 55-ns-Mapper).  Der langsamere, billigere
**AS6C62256-55** genuegt also; der 15-ns-Typ gibt zusaetzliche Reserve fuer laengere Leitungen und ungepruefte Bauteilwerte.  SN ist einen Takt frueher gueltig und
nicht kritisch; kritisch ist der Index aus A15..A12 und `INSTR`.  **Berichtigt 2026-12-24:** das gilt nur für den Anfang; SN endet 20 ns nach Beginn von T2 und braucht ein Latch (in SEGSEL, `offen.md`, „Geklärt“).

Bedingungen, damit die Rechnung haelt:
1. Das Adresslatch ist **durchlaessig** (74HCT573, `LE` = `/AS` invertiert), damit die Adresse ab "AD gueltig" weiterlaeuft und nicht erst ab `/AS` steigend.
2. `/WE` des Hauptspeichers entsteht aus `/DS` (und R/W), nicht frueher (`/MREQ` kommt schon 55 ns nach der Adresse und waere fuer den Schreibpuls zu frueh).
3. Die Mapper-Ausgaenge schalten zwischen SRAM und Durchreich-244 nur mit N/S und `MAPEN`; N/S ist mit dem Status gueltig (>= 50 ns vor `/AS`), das Umschalten (Gatter 15 +
   Freigabe 30 = 45 ns) liegt im selben Fenster wie der Index.
4. `SEGT` (Schutzverletzung) kann im selben Zyklus gesetzt werden; der U8001 tastet es mit 70 ns Vorlauf an der Taktflanke ab und behandelt es am Befehlsende.

### 4.9 Aufteilung auf Platinen: was auf den EM256-Karten ist und was SRAM einspart (2026-12-18)

**Quellen (gelesen):** Schaltteillisten `~/projects/A5120.16/docs/tiffe/062-9005/Bauteilliste.jpg` (Steuerkarte) und `062-9000/Bauteilliste.jpg` (Speicherkarte EM256),
Handbuch-Auszug `~/projects/CPA_Workbench/tools/16bitTest/docs/Auszug_Handbuch.md` (III.1, III.2, Steckerbelegung X3/X4), `doc/referenz/a5120_16.md` §7.
Typzuordnung DDR -> West (*allgemeine Kenntnis*): DL000/002/004/008/010/020/074/123/175 = 74LS00/02/04/08/10/20/74/123/175, D193 = 74193, DL253/257 = 74LS253/257,
DS8205 = 8205 (1-aus-8), DS8212/8216/8282/8286 = Intel-Bustreiber/-latches, K155RU2 = 74189 (16 x 4 RAM), K155IP2 = 74180 (Paritaet), DL8127 = Taktgenerator (*Annahme*).

**Steuerkarte 062-9005: 48 Schaltkreise** (UB8001, U855-PIO, 46 Logik).  Funktionen (III.1): Takt A55; Statusdecoder A45/A46; Segmentweiche A42 + Umschalter A41;
Register A33-A36 (DS8212/8282); E/A-Dekoder A14; PIO A32; Attributspeicher A22; Betriebsartensteuerung (A29, A31, A38, A212, A310, A311); RDY-Bildung; Speicherprioritaet
MEMDI/MDI/MDO; AD-Treiber A52/A43 (8286); **Eigenrefreshgenerator** (A113 7474, A114 74123, Gatter A211; erzeugt bei ausbleibendem `RU` Refreshzyklen und **WAIT** fuer beide CPUs);
Einzelbefehlszaehler A53/A54.

**Speicherkarte 062-9000: 28 Logikschaltkreise + 36 DRAM** (64K x 1, 4 Bloecke x (8 + Paritaet); die Liste fuehrt den DRAM-Typ U2164 nur unter A1, A2 -- die 36 Stueck nennt das Handbuch
III.2.3, die 36 Abblockkondensatoren C5 passen dazu).  Funktionen:

| Funktion | Bausteine | mit SRAM |
|---|---|---|
| DRAM-Matrix | 36 x 64K x 1 | **2 x AS6C4008** (1 MB) |
| Zeilen-/Spaltenadressregister RA-8, CA-8, RA-16, CA-16 | A13..A16 (4 x 8282) | ersetzt durch **Adressquellen-Wahl** U880/U8001 fuer 19 Leitungen: ca. 3 x 74HCT573 (U8001, mit `/AS` gelatcht, `/OE`) + 3 x 74HCT244 (U880) -> etwa gleich viele |
| Ablaufsteuerung RAS/CAS, Verzoegerungsglieder V1/V2 | A22, A32, A34, A35, A36, A43 (teilw.), A45, A54 | **entfaellt** -> 1 Gatter-IC fuer `/CE`, `/OE`, `/WE` je Byte |
| RAS-Decoder | Gatter in A34/A35 | **entfaellt** (Byteauswahl aus B/W und AOI im selben Gatter-IC) |
| Refreshzaehler + Refreshadresstreiber | A24, A25 (74193), A26 (8282) | **entfaellt** -- aber `RU` muss weiter kommen, sonst schaltet die Steuerkarte ihren Eigenrefresh mit WAIT ein (s. u.): 1 Zaehler (74HCT4040 an `RFI`) oder Pulsquelle |
| Paritaet | A60, A61 (74180), Teile A43/A44, FF A46, LED V1 | **entfaellt** (`PER` per Pull-up inaktiv; NMI ist auf der Steuerkarte ohnehin nicht verbunden, §7.3) |
| Datentreiber intern / K1520-Datenbus | A55..A59 (5 x 8216), A11, A12 (8286) | 2 x 74HCT245 (U8001 16 Bit) + 2 x 74HCT245 (U880-Byte auf obere/untere Bank) |
| Sonstiges | A23, A33, A44 (Gatter/Inverter) | 1 |

**Neue Speicherkarte mit SRAM, Mapper und EM1024-Latch (*Schaetzung*):** 2 SRAM + 6 Adresstreiber + 4 Datentreiber + 1-2 Gatter + 1 `RU`-Erzeugung + Mapper 5 (4.7) + Schutz 1
+ Segmentlatch `B0H` fuer SG2P/SG3P 1 = **etwa 21 bis 23 Gehaeuse statt 64**.

**Was das Kabel X3/X4 heute fuehrt** (Belegungsplan, gelesen): AD0..15, AS, MREQ-8, MREQ-16, RDI, WRI, RFI, B/W, AOI, A15I, A14-8, SG0, SG1, 8/16, PR, PER, RU.
**Es fehlen** fuer EM1024 und Mapper: **SN2, SN3** (Segmente 4..15), **SN6** (Tabellenfenster 4.7.1), **N/S**, **Status ST0..3** bzw. `INSTR`, **DS**, Modus der Segmentweiche
(A33 Bit 6/7, damit SN2/SN3 nur in Modus 2 wirken), **RESET16** (Kontextregister loeschen), Rueckleitung **SEGT** (auf der Steuerkarte fest H).

**Folgen fuer die Aufteilung:**

* **A1 -- nur Speicherkarte tauschen, 256 KB SRAM, kein Mapper:** reiner Ersatz der DRAM-Karte, Steuerkarte und Kabel unveraendert, etwa 12-15 Gehaeuse.  Gut als Reparaturloesung, bringt aber weder EM1024 noch Mapper.
* **A2 -- Steuerkarte behalten, neue Speicherkarte mit EM1024 + Mapper:** die fehlenden ~12 Signale holt ein **Zwischensockel unter dem UB8001** (greift SN2..6, ST0..3, N/S, DS ab
  und fuehrt `SEGT` vom Sockel getrennt zur neuen Karte) plus zwei Draehte fuer A33 Bit 6/7 und RESET16 ueber ein zweites Flachkabel.  Die Originalkarte bleibt **elektrisch unveraendert**
  und rueckbaubar, wenn die beiden Abgriffe ohne Leiterbahnschnitt gehen (*am Bestueckungsplan pruefen*).
* **B -- eine Platine:** Steuerkarte ohne Eigenrefresh (~46) + neue Speicherseite (~22) = **etwa 68 Gehaeuse** auf 215 x 170 mm.  Die alte Speicherkarte traegt heute 64 (davon 36 kleine DIP-16);
  mit Vierlagenplatine *vermutlich* machbar, aber eng (Flaechenabschaetzung, kein Layout).  Das "TTL-Grab" der Steuerkarte bleibt -- es ist K1520-Anpassung, Register, PIO,
  Betriebsartensteuerung, nicht Speicher; SRAM spart dort nur den Eigenrefresh (2 bis 3 Gehaeuse).
* **Empfehlung (*Wertung*):** zwei Karten wie im Original beibehalten und die **neue Speicherkarte** als Kern bauen (A2).  Wer eine Original-Steuerkarte hat, steckt sie mit Zwischensockel
  dazu; wer keine hat, bekommt spaeter einen **Nachbau der Steuerkarte**, der die Zusatzsignale gleich auf einen zweiten Stecker legt.  Eine Einplatinenloesung (B) lohnt erst, wenn ohnehin
  beide Karten neu gebaut werden.

**Nachtrag 2026-12-18 -- beide Karten werden nachgebaut** (Originale zu selten).  Damit entfaellt der Zwischensockel.  Entscheidung offen zwischen
(a) Steuerkarte schaltungstreu nachbauen + neue Speicherkarte und (b) Komplett-Neuentwurf.  **Empfehlung (*Wertung*): (a), mit drei bewussten Abweichungen:**
1. zweiter Stecker zur Speicherkarte mit SN2..SN6, ST0..3 (oder `INSTR`), N/S, DS, A33 Bit 6/7, RESET16; `SEGT` von der Speicherkarte statt fest H (Bruecke, damit rueckruestbar);
2. Eigenrefreshgenerator (A113, A114, Teile A211) **bleibt** (berichtigt 2026-12-18): ohne ihn verliert eine Original-DRAM-Karte an der neuen Steuerkarte ihren Inhalt,
   sobald keine CPU auffrischt (Betriebsartwechsel, U8001-Refresh aus); fuer den Kreuztausch ist er Pflicht.  Die neue Speicherkarte liefert deshalb **weiter `RU`**
   (Zaehler an `RFI`, 1 Gehaeuse), damit sie an einer Original-Steuerkarte keine Eigenrefresh-WAITs ausloest.  Erst in einer reinen SRAM-Fassung koennen beide Teile entfallen;
3. Paritaet entfaellt (`PER` per Pull-up).
Gruende: die Steuerkarte ist der kompatibilitaetskritische Teil (CP/A-BIOS, MON8000, MUTOS, `em256*`-Pruefprogramme sehen nur ihre Ports und Bits); das Emulatormodell ist gegen
genau diesen Schaltplan und am Geraet (G1..G5) geprueft und bleibt so die Referenz zum Fehlersuchen; ein Neuentwurf ohne GAL/CPLD spart nur etwa 5..8 Gehaeuse, mit GAL mehr, aber
dann ist die Logik nicht mehr am Originalplan pruefbar.  Solange ein Originalsatz vorhanden ist, laesst sich **kreuzweise in Betrieb nehmen** (neue Steuerkarte + alte Speicherkarte,
alte Steuerkarte + neue Speicherkarte mit Zwischensockel) -- nur zwei Unbekannte nie zugleich.  Eine Einplatinenfassung kann folgen, wenn beide Karten laufen (Layouts zusammenlegen).
Bauteilwahl: Logik 74HCT (TTL-Pegel des U8001 passen), K1520-Bustreiber in 74LS/74F oder 74ABT wegen der Buslast (*Annahme*, am Bus nachmessen); DS8282 -> 74HCT573, DS8286 -> 74HCT245,
DS8212 -> 74HCT574 bzw. '374 mit Freigabelogik (*Pinbelegung weicht ab, kein Sockeltausch*), DS8205 -> 74HCT138, K155RU2 -> SRAM + 74HCT244/240.  **Vollstaendige Umstellungstabelle: `em1024mmu/doc/em_steuerkarte_bauteile.md`.**

**Variante E -- eine Karte, ohne Refresh, Gatter in GALs (Zaehlung 2026-12-18, *Schaetzung* ohne Schaltplan):**  Faellt der Kreuztausch weg (Originalkarten nicht mehr
eingesetzt), kann alles DRAM-Erbe gehen und die Kartengrenze mit ihren Treibern entfaellt:

| Block | Gehaeuse | Herkunft |
|---|---|---|
| U8001, PIO | 2 | 1:1 |
| Takt (Oszillator, 74AC74, Resetsynchronisation 74HCT74) | 3 | statt DL8127 |
| K1520: Datentreiber A11 (74ABT245), Offenkollektor A17 (74LS03) | 2 | 1:1 |
| Register A33 (273), A34 (273 + 244), A35, A36 (573) | 5 | 1:1; INT-FF von A34 in den GAL |
| Einzelbefehlszaehler A53 (74HCT193), Seitenlatch A13 (74HCT373) | 2 | 1:1 |
| Attributspeicher (SRAM + 244 + 240) | 3 | wie Nachbau |
| GALs Steuerteil: 23 Gatter + 4 x 138 + 253 + 257 + FF A19/A29/INT | **etwa 6** | statt 32 |
| Hauptspeicher 2 x AS6C4008, Daten **direkt am AD-Bus** (der U8001 gibt den Bus bei BUSAK frei) | 2 | -- |
| Adresslatch U8001 AD0..15 (2 x 573, schliesst A44 ein) | 2 | statt A44 + Karten-Adresslatches |
| U880-Weg: Adressen 3 x 244, Daten 2 x 245 (Byte oben/unten) | 5 | |
| Mapper: Abbildungs-SRAM, Schutz-SRAM, 245, 244 | 4 | |
| Segmentlatch B0H (74HCT175) | 1 | EM1024 |
| GALs Speicherteil: Speichersteuerung, Mapper-Logik, Kontextregister, Schutz | **etwa 2** | |
| **Summe** | **etwa 39** | |

Entfallen gegenueber zwei Karten: Eigenrefresh (A113, A114), `RU`-Zaehler, Paritaet, AD-Treiber A43/A52 und die U8001-Datentreiber der Speicherkarte (der Speicher haengt direkt am AD-Bus;
Last fuer den NMOS-U8001: nur CMOS-Eingaenge, *Annahme*, Flankenzeiten messen), das Kabel.

| Aufbau | Gehaeuse |
|---|---|
| Original EM256 (062-9005 + 062-9000) | 48 + 64 = **112** |
| Nachbau zwei Karten, alles diskret (Steuerkarte 54, Speicherkarte mit Mapper und Schutz 22) | **76** |
| dito, Speicherkarte mit GAL (Option G + Speichersteuerung) | 54 + 17 = **71** |
| **Variante E**: eine Karte, kein Refresh, GALs | **etwa 39** |

**Detailplanung (2026-12-18): `em1024mmu/doc/em1024_schaltung.md` -- 44 Gehaeuse mit Schutz, 39 ohne (AD-Puffer, Fehlerlatch und SEGT-Abtast-FF waren in der Schaetzung nicht enthalten); Zeitrechnung dort Abschnitt 6, 14 Typen, acht GALs.**

Ersparnis Variante E: etwa **37 Gehaeuse (knapp die Haelfte)** gegenueber dem diskreten Zweikarten-Nachbau, ein K1520-Steckplatz statt zwei; 39 Gehaeuse auf 215 x 170 mm sind
*voraussichtlich* zweilagig machbar (die alte Speicherkarte trug 64).  Preis: kein Kreuztausch mit Originalkarten mehr; die Absicherung ruht dann auf dem Emulatormodell und der
erschoepfenden Pruefung der GAL-Belegungen gegen die Netzliste der Originalschaltung (die dafuer vollstaendig aus den Scans uebertragen werden muss).

**Typenvielfalt Variante E (2026-12-18, *Entwurf*):** neben der Stueckzahl sinkt die Zahl verschiedener Typen, die man beschaffen muss.  Mit vier Vereinheitlichungen --
Seitenlatch A13 als 74HCT573 statt 373, Attributspeicher im selben schnellen SRAM wie der Mapper, Segmentlatch B0H als 74HCT273 statt 175, Resetsynchronisation im zweiten 74AC74 --
und den Zaehlern/Flipflops (A53, A19, A29, INT) in den GALs bleiben **etwa 12 Typen**:
Z8001, U855/Z84C20, 16-MHz-Oszillator, 74AC74, ATF22V10C, AS6C4008, AS7C256C-15, 74HCT244, 74HCT240, 74HCT273, 74HCT573, 74ABT245 (auch fuer die kartinternen Transceiver)
und 74LS03 (oder Offenkollektor ueber GAL-Ausgang mit OE-Term, ATF22V10C senkt 16 mA, *pruefen*; dann 12).  Der diskrete Zweikarten-Nachbau braucht dagegen etwa **27 Typen**
(sechs Gattertypen, 74123, 74193, 74253, 74257, 74138, 74175, 4040, zwei SRAM-Typen fuer Tabelle/Attribute ...).  Die GALs sind ein Typ; ob einer oder acht gebrannt werden,
aendert nur die Zahl der `.jed`-Dateien (Beschriftung der Bausteine mit Platz und Pruefsumme).

**Zwei Folgerungen fuer den Mapper-Entwurf:**
1. **`RU`:** die Steuerkarte erwartet von der Speicherkarte das Umlaufsignal des Refreshzaehlers.  Bleibt es aus, laeuft ihr Monoflop ab und sie erzeugt Eigenrefresh-Zyklen mit **WAIT fuer
   U880 und U8001** (III.1.11) -- funktional harmlos, aber Leistungsverlust.  Die neue Karte muss `RU` weiter liefern (Zaehler an `RFI`, wie bisher A24/A25, nur ohne Adresstreiber).
   Laeuft keine CPU-Auffrischung (U8001-Refresh aus, wie bei `fw_march`, §7.7), haelt nur eine freie Pulsquelle den Generator ruhig -- am Schaltplan entscheiden.
2. **Kontextregister ueber Spezial-E/A statt Standard-E/A:** die Steuerkarte dekodiert Spezial-E/A (Status 3, `SOUT`/`SIN`) **nicht** (§7.3).  Legt man das Kontextregister dorthin,
   braucht die Dekodierung von A33/A35 (heute: jede Standard-E/A mit AD7 = 1) **keine Aenderung** und es gibt keinen Konflikt mit Firmware-Ports -- wichtig fuer A2, wo die Steuerkarte
   unveraendert bleiben soll.  Spezial-E/A ist wie Standard-E/A privilegiert.  **Entschieden 2026-12-18**, an das Emulatormodell weitergegeben.

## 5. Software: zusaetzlich oder Systemumbau?

**Zusaetzlich.**  Der Kern bleibt nichtsegmentiert fuer Benutzer, das Programmformat `E807` bleibt, alle vorhandenen Programme bleiben.  Je Prozess entscheidet
der Kopf des Programms:

| Kopf | Belegung | Abbildung (Variante C) |
|---|---|---|
| `E807` / `E707` (heute) | Text+Daten+Stapel in einem 64-KB-Raum | Coderaum = Datenraum (gleiche Seiten fuer I und D), Text nicht schreibgeschuetzt |
| `E811` (neu zugelassen, `ld -i`) | Text 0..64 KB im Coderaum, Daten/BSS/Stapel 0..64 KB im Datenraum | I-Seiten auf den Text (RO, teilbar), D-Seiten auf Daten und Stapel |

Programme, die es brauchen (grosse Werkzeuge wie `c1`, `adb`, `ed` mit grossen Puffern), werden mit `-i` neu gebunden; nichts anderes aendert sich.

### 5.1 Kernel (Stellen aus `speicher.md` §3 und `em1024.md` §1.2)

| Bereich | Heute | Neu |
|---|---|---|
| `getxfile` (`sys1.c:231`) | nur `E807`/`E707` | `E811` zulassen: `u_tsize`, `u_sep = 1`, Text getrennt laden (V7-Zweig ist im Gerippe noch da, `sep`) |
| `text.c` `xalloc`, `xfree`, `xccdec`, `xswap` ... | Stumpfe | V7-Text zurueck (Texttabelle, geteilter Text, Text auslagern) |
| `estabur`, `sureg` | Stumpf / leer | Seitentabelle des Prozesses aus `u_tsize/u_dsize/u_ssize` berechnen bzw. in den Mapper laden |
| `expand`, `grow`, `sbreak` | Stumpf / ohne Pruefung | V7-Logik mit Seitenzuteilung; `grow` ueber Warnzone |
| `newproc`, `swapin`, `xswap`, `swap` | ganzes 64-KB-Segment, Dreiteil-Abbild | nur belegte Seiten; Text getrennt |
| `resume`, `trapent` (Assembler) | `usegm` ins PC-Segment | zusaetzlich Kontextregister des Mappers setzen |
| `fubyte..copyout` | `usegm:Offset` im Systembetrieb | Datenraum des Prozesses: entweder physische Adresse aus der Seitentabelle errechnen (seitenweise) oder den Mapper im Systembetrieb fuer ein "Benutzerfenster" nutzen; dazu `fuibyte/fuiword` fuer den Coderaum (`ptrace`, V7 hat sie) |
| `trap` Fall 9, `backup` | wirkungslos | Segmentfehler auswerten -> `grow` oder `SIGSEG` |
| `startup` | Segmentschleife bis 0x400 | Speicher seitenweise pruefen und in `coremap` geben; Mapper vorhanden? (Kennung lesen) |
| `core`, `procxmt` | ein Raum | Text und Daten getrennt |

Groessenordnung (*Annahme*): einige hundert Zeilen C (grossenteils V7-Text, der in `original/unix-v7` vorliegt) und etwa 0,5 KB Assembler -- vergleichbar mit dem,
was beim Portieren entfernt wurde (1 825 V7-Tokens, `speicher.md` §4).  Speicher in Segment 0 ist knapp (`mutos-plus/doc/speichermangel.md`, `speicher_seg0.md`):
Texttabelle und Seitentabellen kosten BSS; vor Beginn gegen die Reserve bis `BSS_GRENZE` rechnen.

### 5.2 Werkzeuge und Programme

* `ld -i`: vorhanden (`E811`, Daten ab 0, Text auf 256 Byte gerundet).  Ob der Original-`ld` das je benutzt hat: nie beobachtet (`objformat.md` Zeile 69).
* `cc`: legt Sprungtabellen von `switch` in `$DATA` (`mutos-plus/userspace/c1/c11.c:429-437`), Zeichenketten in Daten (V7-Art) -> Code liest keine Daten aus dem Textraum.
  **Offen:** Hand-Assembler in `libc`/`libm`/`crt0` (Konstanten im `$CODE`-Abschnitt, die per Datenzugriff gelesen werden, waeren in `E811` falsch).  Pruefen per Durchsicht und Gasttest.
* `adb`, `ps`, `pstat`, `size`, `nm`: `E811` kennen bzw. Seitentabelle statt `p_addr << 2` lesen (`ps.c:162`).
* `mutos_io`: keine Aenderung durch den Mapper; die EM1024-Aenderungen aus Plan 61 (Segmente >= 4) sind ohnehin Voraussetzung.

### 5.3 Grosse Programme ohne neuen Compiler

* **64 + 64 KB** ueber `E811`: deckt die meisten "zu gross"-Faelle (Compilerdurchgaenge, Editor, `adb`).
* **Datenfenster** (V7 `sysphys` bzw. ein eigener Aufruf `mapwin(seite, physisch)`): ein Programm blendet z. B. 8 KB seines Datenraums wechselnd auf verschiedenen
  physischen Speicher -- Prinzip "Bankumschaltung", fuer Puffer und Tabellen.  Braucht nur Kernelcode, keinen Compiler.
* **Echt segmentierte Programme** (Z8001 segmentiert im Normalbetrieb): Hardware A und C tragen es (C: SN-Bits im Index).  Software: Abschnitt 5.4.

### 5.4 Segmentierte Programme: Zeiger, Speichermodelle, V7-Praxis

**Was ein segmentierter Zeiger ist** (*gelesen*, Z8000-Architektur; `a5120_16.md` §2.4, `z8010_mmu.md`): im segmentierten Betrieb steht jede Adresse in einem
Registerpaar `RRn`: oberes Wort = Segmentwort (Bit 15 = Langform, Bits 8..14 = Segmentnummer 0..127), unteres Wort = Offset 0..FFFF.  Das sind also tatsaechlich
**zwei 16-Bit-Teile, Segment und Offset**, keine lineare 32-Bit-Adresse: ein Uebertrag aus dem Offset geht nicht ins Segment, ein einzelnes Objekt bleibt <= 64 KB.
Fuer den C-Compiler ist das Paar aber **ein** Zeigerobjekt von 4 Byte (wird als Paar geladen, gespeichert, uebergeben).  Der Aufwand entsteht nicht durch "32 Bit",
sondern durch `sizeof(char *) = 4 != sizeof(int) = 2`: V7-Code, der Zeiger in `int` haelt oder ohne Deklaration uebergibt (`char *f()` nicht deklariert ->
gilt als `int`), bricht.  Zeigerarithmetik wirkt nur auf das Offsetwort (billig), Vergleiche zweier Zeiger brauchen beide Woerter.

**Speichermodelle** (Begriffe wie bei 8086-Compilern; fuer MUTOS eine Wahl, keine Messung):

| Modell | Code | Daten | Zeiger im C-Code | Aufwand Werkzeugkette |
|---|---|---|---|---|
| klein (heute, `E807`) | 64 KB gemeinsam | gemeinsam | 2 Byte | keiner |
| getrennt (`E811`, PDP-11 `411`) | 64 KB | 64 KB | 2 Byte | keiner (`ld -i` vorhanden) |
| mittel | mehrere Segmente | 64 KB | Daten 2 Byte, Funktionszeiger 4 Byte | `c1`: ferne `call`/`ret`, Funktionszeiger; `as` segmentiert; `ld` mit Segmenten; `libc` neu uebersetzen.  Datenzeiger bleiben `int`-gross -> V7-Quellen laufen fast unveraendert |
| gross | mehrere Segmente | mehrere Segmente | 4 Byte (Segment + Offset) | wie mittel, dazu alle Datenzeiger als Paar; Quellen auf `int`/Zeiger-Mischung durchsehen |

Das **mittlere Modell** ist der guenstige Weg zu Programmen mit mehr als 64 KB *Code* (der haeufigere Fall bei grossen Werkzeugen); fuer mehr als 64 KB *Daten*
genuegt oft das Datenfenster aus 5.3.  Einschraenkung (*abgeleitet*): im segmentierten Betrieb erwartet der Z8001 auch fuer Daten Registerpaare; ein Datenzeiger von
2 Byte heisst, dass der Compiler das feste Datensegmentwort bei jedem Zugriff ins obere Register laedt (oder ein Registerpaar dafuer reserviert) -- mehr Code und
Takte als im nichtsegmentierten Betrieb.  Alternative ohne diesen Preis: Code nichtsegmentiert lassen und nur den *Code* ueber mehrere Segmente verteilen geht mit
dem Z8001 nicht direkt (nichtsegmentiert kann kein Segment gewechselt werden ausser per Trap); ein Kernel-gestuetzter Ueberlagerungsmechanismus (Overlays, siehe unten)
waere der nichtsegmentierte Ersatz.

**Was bei V7-Systemen ueblich war:**

* **V7 auf der PDP-11:** keine segmentierten Programme.  Hoechstens 64 KB Text + 64 KB Daten (`411`, getrennte I/D), geteilter Text (`410`).  Fuer groessere
  Programme gab es **Overlays**: V7 kennt den Kopf `405` im `exec` (MUTOS-Kommentar `sys1.c:230`), ausgebaut wurden Text-Overlays spaeter in 2.9BSD/2.11BSD
  (Codeteile werden in einen Fensterbereich des Textraums umgeschaltet, Aufrufe laufen ueber Sprungtabellen) -- *aus allgemeiner Kenntnis, hier nicht nachgeprueft*.
* **V7-Abkoemmlinge auf Z8001:** Zilogs ZEUS (eine V7-Portierung) hatte neben dem normalen `cc` ein Paket fuer segmentierte Programme (`scc`/`cas`/`sld`) --
  belegt nur durch eine Usenet-Anfrage von 1986, die genau dieses Paket nennt; Zeigergroesse und Modell nicht nachgeprueft (Quelle: ZEUS-Handbuecher bei bitsavers).
  WEGA (P8000) unterstuetzt im Kernel und in der Hardware segmentierte Benutzerprozesse (`SEG USR`, `u_segmented`; `hw_16bit.md` §5); ob und mit welchem Compiler
  dort segmentierte Programme gebaut wurden, ist hier nicht geprueft.
* **V7-Abkoemmlinge auf 8086/80286** (Xenix, Venix): kleines, mittleres und grosses Modell mit "nahen" (16 Bit) und "fernen" (Segment:Offset, 4 Byte) Zeigern --
  das ist die verbreitetste Form "segmentierter V7-Programme" (*allgemeine Kenntnis, nicht nachgeprueft*).  Die Erfahrung dort: das mittlere Modell war
  problemlos, das grosse Modell kostete Portierungsarbeit an `int`/Zeiger-Mischungen.

Folgerung fuer MUTOS: zuerst `E811` (keine Werkzeugarbeit), dann bei Bedarf das mittlere Modell (Arbeit vor allem in `c1`, `as`, `ld`), das grosse Modell nur fuer
einzelne Programme, die es wirklich brauchen.  Die Platinenentscheidung haengt davon nicht ab: A und C tragen alle Modelle.

### 5.5 Overlays und Datenfenster im Einzelnen

**V7-Kopf `405` ("overlaid text")** -- *gelesen*, `original/unix-v7/usr/sys/sys/sys1.c:157-270`:

* Ein Prozess ruft `exec` auf eine `405`-Datei auf.  `getxfile` ersetzt dann **nur den Text**: `ds`, `ss` und `sep` werden vom laufenden Prozess uebernommen
  (`ds = u.u_dsize` ...), `xfree(); xalloc(ip)` tauscht den Text, `u_ar0[PC] = ux_entloc` setzt den Einsprung.  Daten, BSS, Stapel, offene Dateien bleiben;
  `setregs` und das Kopieren der Argumente entfallen (`return(overlay)`).
* Bedingungen: keine Argumente (`nargc == 0`), und ohne getrennte I/D muss der neue Text **dieselbe Zahl von 8-KB-Segmenten** belegen (`ctos(ts) == ctos(u_tsize)`),
  damit die Daten an ihrer Adresse bleiben.
* Das ist ein **Kettenmechanismus von Hand**, kein automatisches Overlay: das Programm entscheidet, wann es "in den naechsten Teil springt"; gemeinsame Daten
  muessen in beiden Teilen an denselben Adressen liegen (gleiche Datenteile binden).  Wofuer V7 ihn nutzte, ist hier nicht ermittelt.
* Fuer MUTOS *abgeleitet*: das geht sogar **ohne neue Hardware** -- Text und Daten liegen ab 0 hintereinander im eigenen Segment; ein neuer Text gleicher Laenge
  (auf eine feste Grenze aufgefuellt) koennte an Ort und Stelle eingelesen werden.  Der Kernel hat den V7-Zweig im Gerippe (`sys1.c:281-290`, plus-Kernel: abgeschaltet).

**Automatische Text-Overlays (2BSD, 2.9/2.11BSD)** -- *allgemeine Kenntnis, nicht nachgeprueft*: `ld` teilt den Text in einen festen Grundteil und mehrere Overlays,
die alle denselben Adressbereich im Textraum belegen.  Jeder Aufruf einer Funktion in einem Overlay laeuft ueber einen kleinen Vorspann ("thunk") im Grundteil,
der dem Kernel die gewuenschte Overlaynummer meldet; der Kernel stellt die MMU-Register um.  **Alle Overlays liegen im Speicher**, der Wechsel ist nur Umschalten
der Abbildung, kein Plattenzugriff.  Mit dem Mapper (Variante C) waere das fuer MUTOS dasselbe: Overlaybereich z. B. 16 KB = 4 Seiten im Coderaum, Wechsel =
4 Tabelleneintraege per Systemaufruf.  Aufwand: `ld` (Overlay-Bindung, Vorspanne), `crt0`, Kernel (Aufruf, Abbild mit allen Overlays, Auslagern); `cc` bleibt.

**Datenfenster** -- Vorbild V7 `phys(segreg, size, physadr)` (*gelesen*, `usr/man/man2/phys.2`, `sys/machdep.c:79` `sysphys`): blendet einen 8-KB-Bereich des
Datenraums auf eine beliebige **physische** Adresse.  Nur fuer den Superuser und fuer Geraeteregister gedacht -- als Mittel fuer grosse Daten ungeeignet
(kein Schutz, keine Zuteilung, nicht ausgelagert).

Fuer MUTOS vorgeschlagen (*Entwurf*): ein Aufruf, der **dem Prozess gehoerende Zusatzseiten** einblendet -- Prinzip wie die Bankumschaltung beim CP/M-Rechner
oder EMS beim PC:

```
n = bankalloc(anzahl);          /* Kernel teilt dem Prozess Zusatzspeicher in Baenken zu (z. B. je 8 KB) */
bankmap(fenster, bank);         /* Fenster 0..k (z. B. Datenraum C000..DFFF) zeigt jetzt auf Bank 'bank' */
p = (char *)0xC000 + offset;    /* gewoehnlicher 16-Bit-Zeiger, gilt nur solange die Bank eingeblendet ist */
```

* Kernel: Baenke stehen in der Seitenliste des Prozesses, werden mit ihm aus- und eingelagert und bei `fork` kopiert; `bankmap` traegt die Seiten in den
  Mapper-Kontext ein (Variante C: 2 Eintraege fuer 8 KB).  Kosten je Umschaltung = ein Systemaufruf.
* Programm: Objekte in Baenken werden ueber **Griffe (Bank, Offset)** verwaltet, nicht ueber Zeiger, weil ein Zeiger ins Fenster nach dem Umschalten auf andere
  Daten zeigt.  Typisch fuer Puffer, Zeilenspeicher eines Editors, Symboltabellen, Sortierlaeufe; ungeeignet fuer verzeigerte Strukturen quer ueber Baenke.
* Grenze: nur Daten, kein Code; kein Compiler noetig, aber das Programm muss dafuer geschrieben oder umgebaut werden.

### 5.5a Overlay-Formen im Ueberblick und Empfehlung (2026-12-18)

Frage des Anwenders: koennen Programme bewusst Overlays verwenden?  Ja -- vier Formen, nach Aufwand geordnet:

| Form | Hardware | Kernel / Werkzeuge | Wechselkosten | Grenze |
|---|---|---|---|---|
| 1. **Selbst nachladen** (Programm liest Codeteil mit `read()` in einen Puffer und springt hinein) | keine, **geht heute** | nichts | ein Plattenzugriff je Wechsel | nur ohne getrennte I/D (bei `E811` ist der Code nicht beschreibbar); Programm muss es selbst tun |
| 2. **Programmkette V7 `405`** (`exec` tauscht nur den Text, Daten bleiben; 5.5) | keine | `getxfile`: `405`-Zweig wieder einschalten | ein `exec` | nur fuer Programme, die in Phasen ablaufen; gleiche Datenlage in allen Teilen |
| 3. **Automatische Overlays wie 2.9/2.11BSD** (Kopf `430`/`431`; Grundteil + Overlays im selben Adressbereich, Thunks; 5.5) | **Mapper** (vorhanden) | `ld` (Overlay-Bindung, Thunks), `crt0`, Kernel (`exec` laedt alle Overlays in eigene Seiten, Umschaltaufruf, Auslagern); `cc` unveraendert | ein Systemaufruf, der wenige I-Eintraege der Tabelle aendert (16-KB-Bereich = 4 Eintraege): Mikrosekunden | Code > 64 KB (2.11BSD: bis 15 Overlays), Daten weiter 64 KB |
| 4. **Datenfenster** (`bankalloc`/`bankmap`, 5.5) | Mapper | Kernelaufruf | ein Systemaufruf | nur Daten; Programm verwaltet Griffe statt Zeiger; MUTOS-eigene Erweiterung, kein V7-Vorbild |

**Empfehlung (*Wertung*): Form 3.**  Dafuer gibt es fertige Programme statt nur einer Technik -- vor allem `ex/vi` 3.7 aus 2.11BSD (6 Overlays unter 16 KB, 5.6) und weitere
2BSD-Programme mit ihren Makefiles.  Die Hardware ist mit dem Mapper vollstaendig vorhanden; der Aufwand liegt in `ld` und Kernel.  Form 2 ist ein kleiner Nebenschritt (kein
Hardwarebedarf), Form 4 nur bei konkretem Bedarf.
**Offen:** wie der Umschaltaufruf in 2BSD genau aussieht (Thunk -> Kernel, Form des Aufrufs, Behandlung beim Auslagern und bei Signalen) -- vor Stufe M4a in den 2.9/2.11BSD-Quellen
nachlesen; die Aussagen zu 2BSD oben sind *allgemeine Kenntnis, nicht nachgeprueft*.

### 5.6 Nutzen: welche PDP-11-Programme getrennte I/D erschliessen wuerde (Recherche 2026-12-18)

Ziel des Projektinhabers: so nah an die "grosse" PDP-11 (11/44, 45, 70 mit getrennter I/D) heran, dass deren V7-Programme laufen.  Xenix/286-artige
segmentierte Programme sind ausdruecklich **kein** Ziel (5.4 bleibt Ausblick).

**(1) V7 selbst** -- *gemessen*: in `original/unix-v7/usr/src` linken mit `cc -i` (also auf der PDP-11 nur mit getrennter I/D lauffaehig in voller Groesse):

| Programm (Ort) | Stand MUTOS-plus |
|---|---|
| `yacc` (`cmd/yacc/makefile:14`) | laeuft nur mit verkleinerten Tabellen `SMALL` (78 314 B mit `MEDIUM` > 64 KB; `doc/userspace/erg_e3a.md`); Versuch mit `ld -i` scheiterte am Kernel (`doc/userspace/exp_ldi.md`) |
| `lex` (`cmd/lex/makefile:15`) | nur `SMALL` (`erg_e3d.md`) |
| `awk`, `tbl`, `spell`/`spellin`/`spellout`, `struct`, `refer`/`hunt` | Plan 56 A5 "Groessenprobe" offen |
| `pcc` (`ccom`) und der `f77`-Hinterteil (`cmd/pcc/makefile:17,56`; `cmd/f77` vorhanden) | nicht angegangen |
| `adb`, `c2`, `tar`, `sort`, `dd`, `fgrep`, `dcheck`/`icheck`/`ncheck`, `restor` (`cmd/cmake`, je `makefile`) | laufen (passen auf Z8000 in 64 KB); `sort` haette mit -i mehr Arbeitsspeicher |

Hinweis: `exp_ldi.md` §5 schliesst getrennte I/D "auch mit Kernelaenderung" aus -- das gilt fuer die **vorhandene** Karte ohne Abbildungshardware; mit Variante A/B/C entfaellt der Einwand.

**(2) 2BSD-Zusaetze fuer V7** (Berkeley lieferte 2BSD als Ergaenzung zu V7 fuer die PDP-11; Quellen im 2.9BSD-Baum, `retro11.de/ouxr/29bsd`):

* **`ex`/`vi` 2.13**: `ex2/makefile.v7` linkt `cc -i ${OBJS} -ltermcap`; Kopfkommentar "Ex is very large - it may not fit on PDP-11's"; daneben `ovmakefile`
  ("with overlays for nonseparate I/D PDP11's", verkleinerte Optionen).  Die Overlay-Arbeit (Haley/Joy/Jolitz, `usr/doc/ovpap`) nennt fuer `ex` 2 auf der 11/70
  **64 000 B Text** -- das Programm fuellt den getrennten Textraum fast ganz aus.  Spaeter `ex` 3.7 (2.11BSD-`Makefile`: `SEPFLAG= -i`, sonst 6 Overlays < 16 KB).
* **`csh`**, **`Mail`**, **Pascal** (`pi`/`px`): laut 2.9BSD-Installationsanleitung gibt es "separate I/D versions of csh, ex, etc." und fuer Pascal eine
  Overlay-Fassung fuer kleine Maschinen (*nur ueber eine Zusammenfassung der Anleitung gelesen, nicht woertlich geprueft*).
* Voraussetzungen: `termcap` (Bibliothek + Eintrag fuer das A5120-Terminal), V7-`ioctl`/`stty`; 2.9BSD-Teile nutzen teils `vfork`/Berkeley-Erweiterungen -- je Programm pruefen.

**(3) INGRES 6.3** (Universitaets-INGRES, im 2.9BSD- und 2.11BSD-Baum unter `usr/ingres`): READ_ME woertlich: "This version of INGRES runs under UNIX version seven.
In its current state it requires separated I/D space and floating point hardware."  Begruendung dort: mit dem groesseren V7-Laufzeitcode "we no longer fit into a single
process, even in a six process system".  Mehrprozessaufbau (Monitor, Parser, Abfrageumformung, Zerlegung, Ausfuehrung, verbunden ueber Pipes), Quelle "huge"
(13 Unterordner), **keine Binaerdateien** -- muss uebersetzt werden.
* Gleitkomma: MUTOS-plus emuliert die EPU-Befehle im Kernel (Plan 64, etwa 0,5..3,5 ms je Befehl, *Annahme*) -- funktional ausreichend, langsam.
* Speicher: mehrere Prozesse zu je bis 128 KB -> braucht EM1024 und Auslagern; mit 4-KB-Seiten (Variante C) belegen sie nur ihren wirklichen Bedarf.
* **Lizenz klaeren**: `source/copyright` (1977) "may not be reproduced or disclosed without the prior written permission of the owner".  Ob spaetere Freigaben der
  Berkeley-INGRES-Quellen diese Fassung decken, ist nicht geprueft; vor dem Einchecken entscheidet der Projektinhaber.

**(4) Haupt-Unsicherheit: Codegroesse Z8000 gegen PDP-11.**  Getrennte I/D gibt dieselben 64 + 64 KB wie die PDP-11; ob ein Programm hineinpasst, haengt davon ab, ob
der MUTOS-`cc` dichteren oder weniger dichten Code als der PDP-11-`cc` erzeugt.  Bei `ex` 2 (64 000 B Text auf der PDP-11) entscheidet das, ob es ohne Overlays geht.
**Gemessen (2026-12-18, `mutos-plus/doc/codegroesse_z8000_pdp11.md`, 54 V7-Programme gegen die PDP-11-Binaerdateien des V7-Abbilds):** Textfaktor Z8000/PDP-11 bei grossen Programmen etwa **1,0 bis 1,1** (Median 1,04, Spanne 0,95 bis 1,11; mit der ausgelieferten libc je nach Programm bis 1,2 bis 1,3 wegen eines festen libc-Zuschlags von 1,3 bis 1,7 KB); fuer `ex` ergibt das *Annahme* etwa 66 bis 72 KB Text, also **voraussichtlich ohne Verkleinerung knapp ueber 64 KB**.
**Naechste Messung (billig, ohne Hardware):** einige V7-Programme, die auf MUTOS schon gebaut sind (`yacc`, `lex`, `ed`, `sort`, `adb`), mit den Textgroessen
der PDP-11-Binaerdateien aus dem V7-Abbild (TUHS) vergleichen -> Faktor Z8000/PDP-11.  Danach `ex` 2.13 im Gast uebersetzen (geht heute schon bis zum Binden)
und die Textgroesse ablesen: liegt sie unter 64 KB, ist `vi` mit `E811` erreichbar; sonst zusaetzlich Overlays (5.5) oder verkleinerte Optionen wie `ovmakefile`.

**Bewertung:** der greifbare Gewinn ist eine **Programmklasse**, nicht ein Einzelprogramm: alles, was auf der 11/45/70 mit `-i` lief -- V7-Werkzeuge in voller Groesse,
`vi`/`ex`, `csh`, `Mail`, Pascal, INGRES, `pcc`/`f77`.  Dafuer reicht Hardware fuer getrennte I/D (Variante B genuegt schon, C ist besser) und Kernelstufe M3;
Datenfenster, Overlays und segmentierte Programme (5.3-5.5) sind dafuer nicht noetig.

### 5.6a 2.11BSD-Programme mit Overlays (Auswertung 2026-12-18)

**Quelle (gelesen):** Makefiles des 2.11BSD-Quellbaums, Spiegel `https://github.com/RetroBSD/2.11BSD` (Ausschnitt nur der Makefiles, Scratchpad, nicht eingecheckt),
gesucht nach `ld -Z` (Overlay-Gruppe; `-Y` beendet die Overlays); `README` des Baums; `ld(1)` von 2.11BSD.  Overlayzahl = Zahl der `-Z`-Gruppen der Bindezeile.

| Programm | Overlays | Art | Bemerkung |
|---|---|---|---|
| `ex`/`vi` | 2 mit getrennter I/D, 5 ohne | Editor | zwei Bindevarianten im Makefile (`SEPFLAG`) |
| `csh` | 2 | Shell | README: auch auf I/D-Maschinen mit Overlays |
| `tcsh` | 7 | Shell | |
| `sendmail` | 3 | Mailserver | README: laeuft nur mit getrennter I/D |
| `f77` (`f77pass1`) | 2 mit I/D, 6 ohne | Fortran-77-Compiler | |
| `pi` (Berkeley Pascal) | 6 | Pascal-Uebersetzer | |
| `ccom` (`pcc`) | 2 | C-Compiler Pass 1 | |
| `uucico` | 2 | UUCP | |
| `named` | 2, nur mit DEBUG und STATS | DNS (BIND) | sonst ohne Overlays |
| `jove` | 5 | Editor (Emacs-artig) | Beitrag (`usr/new`) |
| `kermit` 5A | 4 | Dateiuebertragung | Beitrag, Columbia-Lizenz |
| `rn`, `notes` | je 2 | News, Diskussion | Beitraege |
| `hack`, `phantasia`, `warp` | 5, 3, 3 | Spiele | |

Nicht dabei: INGRES (kein Overlay-Makefile in 2.11BSD), Franz Lisp (README: nicht auf das neue System umgestellt).  Getrennte I/D senkt die Overlayzahl (`ex` 5 -> 2,
`f77` 6 -> 2); mit dem Mapper waeren meist die I/D-Varianten zu bauen.  Daten bleiben bei 64 KB je Programm.

**Entscheidung des Projektinhabers (2026-12-18):** fuer MUTOS-plus ist es **zulaessig, Software ausserhalb von V7 zu ergaenzen** (2BSD und Beitraege; Lizenz je Paket pruefen
und in `LICENSE` vermerken).  Die Auswahl richtet sich nach dem Datentraeger: was auf Disketten passt, wird gesondert festgelegt; ein umfangreiches System ist erst mit Festplatte
(Plan 51, GIDE) sinnvoll.

## 6. Vorschlag Stufen (je mit Test, Regel mutos-plus)

| Stufe | Inhalt | Nachweis |
|---|---|---|
| M0 | Mapper im Emulator modellieren (`k1520emu`, EM1024-Variante; Hardware gehoert dorthin) -- **vor** dem Platinenentwurf | Emulator-Unittests; ungeaenderter plus-Kernel bootet mit Mapper aus (kregress Stufe 1-3) |
| M1 | Kernel erkennt den Mapper, belegt je Prozess Identitaetsabbildung (= heutiges Verhalten) | kregress Stufe 2; Gasttest "Mapper an, alles wie vorher" |
| M2 | Seitenzuteilung nach Bedarf, Auslagern nur belegter Seiten, ungueltige Luecke Daten..Stapel, `SEGT` -> `SIGSEG` | neuer Gasttest: Zugriff in die Luecke liefert Signal; Messung Prozesse im Speicher |
| M3 | `E811` + Texttabelle (geteilter, schreibgeschuetzter Text) | Gasttest: `-i`-Programm mit 60 KB Text + 60 KB Daten; Schreiben in den Text -> Signal; zwei Instanzen teilen den Text |
| M4 | `grow` ueber Warnzone, `sbreak` mit Pruefung | Gasttest Rekursion/`brk` |
| M4a | automatische Overlays wie 2.9/2.11BSD (Kopf `430`/`431`, `ld` + Kernel, 5.5a) | Gasttest: Overlay-Programm mit > 64 KB Code, Wechsel ohne Plattenzugriff; Ziel `ex/vi` 3.7 |
| M5 | Datenfenster-Aufruf | Gasttest |
| M6 | (optional) segmentierte Benutzerprogramme | eigener Plan |

Jede Stufe ist ein Kernelstand auf `mutos-plus`; Eintrag in `mutos-plus/doc/abweichungen.md`.  M0..M1 sind ohne Platine im Emulator pruefbar, und der Emulator
legt die Registerschnittstelle fest, nach der die Platine gebaut wird.

## 7. Antworten auf die Fragen

* **Geht das ueberhaupt?**  Ja.  Die V7-Speicherverwaltung ist im MUTOS-Kernel als Gerippe mit Stumpfen erhalten; die Hardware muss nur liefern, was der U8001
  ohnehin ausgibt (SN, Offset, Status, N/S) und `SEGT` zurueckfuehren.  Grenze: kein Nachladen von Seiten bei Bedarf (Z8001 kann Befehle nicht wiederholen).
* **Zusaetzlich, nur fuer Programme, die es brauchen?**  Ja.  Mapper aus = heutiges System; Mapper an = alte Programme mit Identitaetsabbildung,
  `ld -i`-Programme mit getrenntem Code- und Datenraum.  Kein Neubau des Gesamtsystems.  Echt segmentierte Programme waeren ein Neubau der Werkzeugkette, nicht des Systems.
* **Wie muss die Hardware aussehen?**  Empfohlen: Abbildungs-SRAM (4-KB-Seiten, Kontextregister, I/D aus Status, V/W/X-Bits, Schreibunterdrueckung, `SEGT`,
  Fehlerregister) als zuschaltbare Betriebsart der Segmentweiche, nur im Normalbetrieb wirksam.  Die P8000-Loesung (3 x Z8010 + NBR) ist moeglich (Bauteile aus
  Restbestand), braucht aber mehr Zusatzlogik und Kernelaufwand und ist fuer MUTOS nicht leistungsfaehiger.
  *Nachtrag 2026-12-23:* der Mapper bildet inzwischen auch das Befehlsholen des Systembetriebs in Segment 0 ab (4.7, Plan 61).
  *Nachtrag 2026-12-24:* bei `MAPEN = 1` laeuft jetzt der ganze Systembetrieb ausser dem Tabellenfenster durch den Mapper, auch Daten und Stapel (`segsel_systemdaten.md`).

## 8. Offen

1. **Timing** gegen den Speicherzyklus der neuen Platine (SRAM oder DRAM?): Mapperverzoegerung + Decoder gegen das Zugriffsfenster bei 4 MHz; ggf. SN-Vorlauf nutzen.
2. **Freie Kodierung** fuer eine neue Segmentweichen-Betriebsart in A33 (Bits 5..7) oder eigenes Steuerregister -- am Schaltplan/Emulatormodell klaeren.
3. **`SEGT`-Anschluss** des U8001 auf der neuen Platine und Trapvektor in der PSA (der Kernel hat den Eintrag, `trap` Fall 9) -- im Emulator ist der Segment-Trap noch nicht gebaut (`a5120_16.md` S3).
4. **Hand-Assembler in `libc`/`libm`** auf Datenzugriffe in den Textabschnitt durchsehen (Voraussetzung fuer `E811`).
5. **Kernelspeicher in Segment 0** fuer Texttabelle, Seitentabellen und Kontextverwaltung gegen die BSS-Reserve rechnen.
6. ZEUS-Handbuecher (bitsavers, `pdf/zilog/s8000/`) zu `scc`/`sld` auswerten: Zeigergroesse, Speichermodell, Programmformat -- Vorbild fuer 5.4.
7. Warum die A5120.16 keine MMU hat: Quellen (Entwicklungsunterlagen EM-Karte) suchen; bis dahin Annahme.
