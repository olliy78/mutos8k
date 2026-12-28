# GAL-Terme, die nur wegen des Zeitverhaltens da sind

Stand: 2026-12-28.  Quellen: `../gal/*.pld`; die Kennung `[Zn]` steht dort am Term.
`tests/test_em1024mmu_gal.py::test_timing_terms_are_documented` verlangt jede Kennung an beiden Stellen.

**Wozu:** Diese Terme ändern die logische Funktion nicht.  Wer nur die Logik liest, hält sie für überflüssig und kürzt sie weg; die Logiktests blieben dann zum Teil grün.
Deshalb steht hier zu jedem: was ohne ihn passiert, welche Zahlen das belegen, was ihn absichert.

**Woher die Zahlen kommen:**

| Kürzel | Verfahren | Aussage |
|---|---|---|
| R | `tools/em1024/laufzeit.py`, Rechnung mit Datenblattgrenzen und Leitungslängen | schlechtester Fall je Pfad |
| N | Netzmodell mit Laufzeiten (a5120emu, `doc/design/53_em1024_netzmodell.md` 8.6), je 200 Würfe je Art, dazu MUTOS und CP/A | ganze Schaltung, zufällige und extreme Laufzeiten |
| V | eigene Simulation nur des IDE-Teils neben der GIDE-Karte von Reh, 2000 Folgen je Art (ebenda 8.7); Programm nicht im Repo | Vergleich mit einer bewährten Karte |

Nichts davon ist an Hardware gemessen.  Negative Zahlen: um so viel wird die geforderte Zeit unterschritten.
"Gleichlauf" heißt: alle Ausgänge eines GAL sind etwa gleich schnell.  Das ist üblich, das Datenblatt sichert es nicht zu; deshalb stehen beide Fälle da.

## Übersicht

| Nr. | GAL, Signal | Zweck | vorher | nachher |
|---|---|---|---|---|
| Z1 | SEGSEL: `WIN`, `MAPACT`, `SG0..3` | Segmentnummer speichern | Adresse beim Schreiben ungültig | keine Verletzung, kleinste Reserve 2,7 ns, mit Z9 17,0 ns |
| Z2 | MAPCTL: `NE245M`, `NE245P` | Schreibdaten der Mappertabelle halten | -7,0 ns | keine Verletzung |
| Z3 | RAMCTL: `NOEDH`, `NOEDL` | Schreibdaten des U880 halten | -21,5 ns | keine Verletzung |
| Z4 | GIDE: `NIORD` | oberes Byte beim Lesen halten | 5,6 ns bei nötigen 5 | 8,5 ns |
| Z5 | GIDE: `NIORD`, `NG1` | U602 nicht gegen die Platte treiben | bis 16 ns Kollision | keine (mit Gleichlauf) |
| Z6 | GIDE: `NG1`, `NG2` | Schreibdaten zur Platte halten | 3 ns bei geforderten 30 | mindestens 73 ns |
| Z7 | GIDE: `SAB1` | nicht auf das falsche Byte umschalten | -57,5 ns | keine Verletzung |
| Z9 | SEGSEL: `WIN`, `SG0..3`; MAPCTL: alle Terme mit `WIN` | Segment-Latch früher öffnen (nötig für 8 MHz) | Reserve 2,7 ns (4 MHz), -2,3 ns (8 MHz) | 17,0 ns (4 MHz), 4,5 ns (8 MHz) |
| Z10 | MAPCTL: `VIOLA`, `VIOLM` | kein Fehlalarm des Speicherschutzes in T1 | `/MREQ` mindestens 4 ns nach CLK nötig | 1 ns |
| Z11 | SEGSEL: `SG0`, `SG1` | kein kreisender Störimpuls nach dem Schreiben von A33 | Netzmodell: `schwingt=1` | kein Befund |
| Z8 | SEGSEL: `NOEBYP` | Durchreiche nicht kurz öffnen | Reserve 165,1 ns (`Z-WR-ADR`) | 174,8 ns |

**Bauform:** fast alle nutzen die Selbsthaltung `/X = <Bedingung> + /Y*/X`: ein laufendes Signal bleibt, bis `Y` beendet ist, ein ruhendes startet dadurch nicht.
Der Ausgangspin wird dabei zurückgelesen; die Reihenfolge "erst `Y`, dann `X`" gilt also unabhängig davon, wie schnell der Baustein ist.

## Z1: Segmentnummer speichern (SEGSEL, U501)

* **Problem:** Der U8001 hält `SN0..SN6` nur bis 20 ns nach Beginn von T2 (Datenblatt Nr. 7, Handbuch S. 80 und 95), beim Schreiben fällt `/DS` erst danach.  `MA12..MA19` hingen direkt daran; ein Schreibzugriff hätte eine falsche Adresse treffen können (N, Befund 1).
* **Term:** je Signal drei Teile: `/NAS*SNx` (durchlässig, solange `/AS` = L), `NAS*X` (halten), `SNx*X` (überbrückt die Flanke von `NAS`, sonst Störimpuls).  Bei `MAPACT` beendet `MEMC` das Halten, bei `WIN` und `SG0..3` seit Z9 erst das nächste `/AS` (`SG0`, `SG1` in Modus 2 seit Z11 wieder `MEMC`).
* **Schaltung:** Pin 13 führt dafür `NAS` statt `M8` (`M8` steckt in `MEMC`).  Ein eigenes Latch schied aus, auf der Platine ist kein Platz (Inhaber, 2026-12-24).
* **Beleg:** R `Z-SN-SU` 2,7 ns, mit Z9 17,0 ns (Bestückung `em256` 15,1 ns, dort zusätzlich `Z-SG-OE` 15,1 ns).  N: keine Verletzung, auch nicht in 3,1 Mio. Zyklen MUTOS mit Zeiten.  Gegenprobe: `/AS` am GAL fest auf L, und die Verletzungen sind wieder da.
* **Preis:** `MA12..MA19` schweben in E/A- und internen Zyklen des U8001; die RAMs sind dann nicht gewählt.

## Z2: Schreibdaten der Mappertabelle (MAPCTL, U502)

* **Problem:** Die Puffer U507/U508 und die Schreibsignale `/NWEMAP`, `/NWEPRO` endeten mit derselben Flanke von `/DS`.  War der Puffer schneller, verschwanden die Daten bis 7,0 ns vor dem Schreibende (N, Befund 2).
* **Term:** `/NWEMAP*/NE245x + /NWEPRO*/NE245x`: offen, bis beide Schreibsignale weg sind.
* **Verworfen:** Puffer beim Schreiben den ganzen Zyklus offen.  Das ragte in den Nachbarzyklus und störte BD (-2,9 ns); Test `BefundTabelleSchreibenDannLesen`.
* **Beleg:** R `Z-TAB-WR-DH`; N: keine Verletzung.

## Z3: Schreibdaten des U880-Fensters (RAMCTL, U301)

* **Problem:** wie Z2, für U880-Zugriffe auf den RAM: `/NOEDH`, `/NOEDL` endeten mit derselben Flanke wie `/NWEM`, Daten bis 21,5 ns zu früh weg (N, Befund 6, `zufall,saat=5`).
* **Term:** `/NWEM*/NOEDx`.
* **Beleg:** N: keine Verletzung, auch mit CP/A und MUTOS.

## Z4: oberes Byte beim Lesen von der Platte (GIDE, U601)

* **Problem:** U603 speichert das obere Byte mit der steigenden Flanke von `LH`.  Die Platte legt die Daten nach dem Ende von `/IORD` nur noch 5 ns an.  Endet `/IORD` zu früh, ist das gespeicherte Byte unsicher.
* **Term:** `.../SAB1*/NIORD`.  `SAB1` folgt `LH` um eine Laufzeit; `/IORD` endet damit sicher nach der Flanke.  Bis 2026-12-24 stand hier `/LH`, das war knapper.
* **Beleg:** V: Haltezeit 5,6 -> 8,5 ns mit Gleichlauf, nötig sind 5 ns (74HCT646).  Im Extremfall ohne Gleichlauf zu kurz in 22 statt 224 von 2000 Folgen (mindestens 3 ns).  N: höchstens 0,2 ns zu kurz statt 3,2.

## Z5: U602 nicht gegen die Platte (GIDE, U601)

* **Problem:** `/IORD` ist zugleich `DIR` von U602.  Endete `/IORD` vor `/NG1`, trieb U602 die Datenleitungen, während die Platte sie noch hielt (33 Ohm in Reihe).  Gefunden beim Vergleich mit der GIDE-Karte.
* **Terme:** `.../NG1*/NIORD` hält `/IORD`, bis U602 abgeschaltet ist.  `NRD` bzw. `NWR` in jedem Term von `NG1`: `/RD` endet eine Laufzeit vor `NIOSTB`, `NG1` schaltet dadurch früher ab.  Das verdoppelt die Terme von `NG1` (11 von 12 belegt).
* **Beleg:** V: Kollision bis 16 ns in 390 Fällen -> keine (mit Gleichlauf); ohne Gleichlauf bis 30 ns in 1707 Fällen -> bis 24 ns in 158.
* **Preis:** Adresse und `/CS` stehen nach `/IORD` kürzer an, mindestens 40 ns; nötig sind 20.

## Z6: Schreibdaten zur Platte (GIDE, U601)

* **Problem:** ATA verlangt die Daten bis t4 = 30 ns nach `/IOWR` (PIO-Modus 0; 10 ns in Modus 3 und 4).  Bis 2026-12-24 stand hier `/NIOWR`: der Treiber schaltete eine GAL-Laufzeit nach `/IOWR` ab, V mindestens 3 ns, N bis 26,9 ns zu früh (Befund 3).
  Die Karte von Reh garantiert die Zeit rechnerisch auch nicht (0 ns).
* **Term:** `NG1`: `AB7*AB6*/AB5*AB4*/NG1*NIORD*NRD`, `NG2` ebenso mit der vollen Adresse D8H.  Der Treiber hält sich, bis der U880 die Adresse wechselt: frühestens 130 ns nach `/WR`, die Daten stehen 120 ns (TGL 37271/01 Tabelle 10).
  `NIORD` = H: nur nach einem Schreibzugriff, sonst triebe U602 nach dem Lesen gegen die Platte.  `NRD` = H: auch ein Befehlsabruf von derselben Low-Adresse beendet das Halten.
* **Beleg:** V (1000 Folgen je Art, mit Befehlsabruf zwischen den Zugriffen): t4 mindestens 73 ns im Extremfall, rund 97 mit Gleichlauf; Lesen unverändert.  N: 0 von 800 Würfen verletzt, vorher fast alle.
* **Nebenwirkung, geduldet:** Liegt der nächste Befehl auf einer Adresse mit Low-Byte D8H, treiben U603 und U103 kurz gemeinsam auf KD (V: 12 ns, extrem 50), weil `/RD` zugleich `DIR` von U603 ist.  Gelesene Daten verfälscht das nicht, der U880 übernimmt sie erst viel später.

## Z7: gemerktes unteres Byte (GIDE, U601)

* **Problem:** Beim zweiten Schreibzugriff legt U602 das gemerkte untere Byte an (`SAB1` = H).  `LH` fällt mit dem Ende des Zugriffs; U602 schaltete dann auf den laufenden Bus mit dem oberen Byte um, obwohl er noch trieb: die Setzzeit t3 vor dem Ende von `/IOWR` war um bis zu 57,5 ns unterschritten (N, Befund 5).
* **Term:** `SAB1*/NG1*/AB2*/AB1*/AB0`: umgeschaltet wird erst, wenn der Treiber aus ist oder die Adresse wechselt.
  Die Adresse steht seit Z6 im Term: `NG1` hält sich jetzt selbst, und ohne sie bekäme ein direkt folgender Schreibzugriff auf ein anderes Register das gemerkte Byte
  (Netzmodell, `EmNetzGide.ZufaelligeFolgen`; beim U880 liegt immer ein Befehlsabruf dazwischen).
* **Beleg:** N: 0 von 800 Würfen.

## Z8: Durchreiche von MA12..MA19 (SEGSEL, U501)

* **Problem:** `/NOEBYP` hing an `MAPACT`, das selbst erst aus dem GAL kommt.  Zu Beginn jedes abgebildeten Zyklus war die Durchreiche (74HCT244) deshalb eine GAL-Laufzeit lang offen und lief gegen das Mapper-SRAM.
* **Term:** `/NOEBYP = MEMC*/MAPEN*/WIN`.  Seit bei `MAPEN` = 1 alle Speicherzyklen außer dem Tabellenfenster abgebildet werden (`segsel_systemdaten.md`), ist das dieselbe Funktion ohne den Umweg.
* **Beleg:** R mit Leitungslängen: `Z-RD-MAP` 295,5 -> 301,5 ns, `Z-WR-ADR` 165,1 -> 174,8 ns, alle anderen Prüfungen unverändert.
  N: MUTOS mit dem EM1024-Kernel (K0), zwei Startzahlen, je 260,9 Mio. Zyklen, davon 8,7 Mio. mit Zeiten: keine Abweichung, keine Verletzung (2026-12-25).

## Z9: Segment-Latch ohne Umweg über `MEMC` (SEGSEL, U501, und MAPCTL, U502)

* **Problem:** `WIN` und die erste Zeile von `SG0..3` enthielten `MEMC`.  `MEMC` kommt aus dem GAL STATUS (U409), also eine GAL-Laufzeit nach der Adresse; erst danach öffnete das Latch.  Vor dem Schließen durch `/AS` blieben bei 4 MHz 2,7 ns, bei 8 MHz fehlten 2,3 ns.
* **Term:** `WIN = /NS*/NAS*SN6 + ...` und `SGx = /NS*SN6*/NAS*SNx + ...` ohne `MEMC`.  Dafür steht `MEMC` jetzt in MAPCTL vor jedem `WIN` (`/NOEMAP`, `/NWEMAP`, `/NWEPRO`, `NOEPRO`, `/NE245M`, `/NE245P`); `SEL16` und `/NOEBYP` hatten es schon.
* **Folge:** `WIN` kann außerhalb der Speicherzyklen H sein.  Wer `WIN` neu verwendet, muss `MEMC` dazunehmen; ohne `MEMC` in MAPCTL schriebe ein E/A-Zyklus in die Mappertabelle.
* **Funktion:** in Speicherzyklen unverändert.  Beide GALs werden zusammen gebrannt, eine alte MAPCTL neben einer neuen SEGSEL ist falsch.
* **Beleg:** R mit Leitungslängen `Z-SN-SU` 2,7 -> 17,0 ns.  N: alle `EmNetz*`-Fälle bei 4, 7,37 und 8 MHz ohne Verletzung, MUTOS siehe `takt8.md`.

## Z10: Schutzentscheidung zweimal durch das GAL (MAPCTL, U502)

* **Problem:** Seit 2026-12-25 tastet U509 `VIOLM` mit dem **fallenden** CLK ab (`NCLK`, über JP401 `DIVB` oder `DIVA`), einen halben Takt später als vorher; bei 8 MHz war die steigende Flanke zu knapp (0,4 ns).
  Die fallende Flanke gibt es auch in T1.  Dort fällt gerade `/MREQ`, und die neue Adresse ist noch unterwegs: käme die Entscheidung vor der Flanke an, wäre das ein Verstoß, den es nicht gab.
  `NCLK` und CLK sind zwei Ausgänge desselben Flipflops und dürfen laut Datenblatt um 6,1 ns verschieden schnell sein.
* **Term:** `VIOLA` ist die Entscheidung, `VIOLM = VIOLA` nur ihre Wiederholung über den Rückführweg: mindestens 2 x 3 statt 3 ns.  Pin 21 (`VIOLA`) hat keine Leitung.  **Die beiden Gleichungen nicht zusammenfassen.**
* **Schaltung dazu:** U509 Pin 2 = `VIOLM`, Pin 3 und 11 = `NCLK`, Pin 4 (`/S`) = Pin 6 (`/Q`, `NSEGT`): die Anforderung hält sich selbst, bis `NSEGCL` sie löscht.
* **Rest:** `/MREQ` muss mindestens 1 ns nach CLK fallen (*angenommen*, das Datenbuch nennt nur den Höchstwert).  Das ist kein Messauftrag: ein Ausgang des U8001 mit seiner Buslast schaltet nicht in 1 ns.
* **Beleg:** R `Z-VIOL-H` 0,2 ns (4 MHz), 0,0 ns (8 MHz).  N: `FruehesMreqGibtFehlalarm` (200 Würfe `ecken`): ohne Mindestzeit 6 bis 8 Fehlalarme, mit 1 ns keiner; auch ohne Mindestzeit keiner, wenn die beiden Ausgänge auf 2 ns gleich schnell sind.

## Z11: Halten von SG0 und SG1 nur in Speicherzyklen (SEGSEL, U501)

* **Problem:** Beim Schreiben von A33 kommen die Bits nacheinander an U501 an.  Ist `A33B7` später als `A33B5` und `A33B6` (Platine mit X11: 213 gegen 125 und 117 mm), sieht Zeile 3 kurz Modus 0 und gibt einen Impuls auf `SG0` oder `SG1`.
  Ist er kürzer als die Laufzeit des GAL, fing ihn die Selbsthaltung von Modus 2 ein, und er lief bis zum nächsten `/AS` um.  Die Reihenfolge ist auch mit kürzeren Leitungen nicht garantiert: die Ausgänge von U411 streuen stärker.
* **Term:** `MEMC*A33B7*A33B6*NAS*SGx + MEMC*A33B7*A33B6*SNx*SGx` für `SG0` und `SG1`.  Das Schreiben von A33 ist ein E/A-Zyklus, `MEMC` ist dann L, der Impuls verschwindet.  Kein zusätzlicher Term, kein Pin.
  Zeile 1 des Modus (`/NAS*SNx`, durchlässig) bleibt ohne `MEMC`, sonst wäre die Verbesserung von Z9 weg.  `SG2` und `SG3` haben keine Zeile 3 und damit keinen Impuls.
* **Funktion:** in Speicherzyklen unverändert; außerhalb ist das RAM nicht gewählt.
* **Verworfen:** ein Überdeckungsterm `/WIN*A33B6*NAS*SGx`: er hält selbst und fängt den Impuls genauso ein (N).
* **Beleg:** N: `EM16.*`, `EMMapper.*` und `EmNetzMapperprogramm.*` vorher mit `schwingt=1`, jetzt ohne Befund (`reserven.py` bei 4, 7,37 und 8 MHz).  R: alle Reserven unverändert, `Z-SN-SU` 17,1 ns (4 MHz) und 4,6 ns (8 MHz).

## Nicht hier: der Zusatzterm für 4 MB

`NOEPRO` in MAPCTL hat in der Fassung `voll4m` die Terme `/MAPACT*/WIN` und `/MAPACT*/MEMC` (der zweite seit Z9).  Sie ändern die **Funktion** (die Schutztabelle gibt `MA20` und `MA21` frei) und tragen deshalb keine Kennung `[Zn]`.
Sie stehen nicht in `mapctl.pld`, sondern in `ZUSATZ` in `tools/em1024/gal.py`; Grund und Zeiten: `ram4m.md`.

## Zusammenspiel in U601

Am Ende eines Zugriffs gilt die Reihenfolge (Pfeil = "danach"):

* Lesen: `/RD` -> `NG1` aus -> `NIORD` aus; beim ersten Byte eines Worts außerdem `LH` -> `SAB1` -> `NIORD` aus.
* Schreiben: `NIOSTB` -> `NIOWR` aus -> (Adresse wechselt oder `/RD`) `NG1`, `NG2`, `SAB1` aus.

`NG1` hängt nicht von `NIORD` ab, es gibt also keinen Kreis.  Wer einen dieser Terme ändert, prüft alle vier.

## Prüfen nach einer Änderung

Vollständige Reihenfolge mit allen Bestückungen und Takten: [`werkzeuge.md`](werkzeuge.md) Abschnitt 3.  Das Nötigste:

```
python3 -m pytest -q tests/test_em1024mmu_gal.py                                  # Logik, Selbsthaltung, Doku-Kennungen
python3 -I tools/em1024/laufzeit.py --leitungen em1024mmu/kicad/layout170/leitungen.json
python3 -I tools/em1024/cpp.py                                                    # Netzmodell neu erzeugen, dann a5120emu bauen
ctest --test-dir build -R EmNetz                                                  # in a5120emu
```

Danach CP/A von der IDE-Platte mit Kontrolllesen, bei Änderungen außerhalb von U601 auch MUTOS (`schattenboot.py --zeit ...`).
