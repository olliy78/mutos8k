# Auftrag: SEGSEL bildet auch die Datenzugriffe des Systembetriebs ab

Stand 2026-12-24.  Der Inhaber hat die Änderung freigegeben.  **Umsetzung, Laufzeitsimulation und Optimierung macht ein eigener Agent**; dieses Dokument beschreibt Ziel, Sollverhalten und Abnahme.
Die Gleichungen in Abschnitt 5 sind ein Vorschlag, bindend ist die Tabelle in Abschnitt 3.
**Umgesetzt am 2026-12-24** seit 2026-12-25 auf `main` beider Projekte, Ergebnis in Abschnitt 9.  "Heute" meint unten den Stand davor.

## 1. Ziel

MUTOS-plus soll Prozessen Speicher in 4-KB-Seiten zuteilen, Text teilen und Overlays umschalten (`../../mutos-plus/doc/plan/68_prozessspeicher.md`).  Dann liegt der Speicher eines Prozesses verstreut.

* **Heute** gehen im Systembetrieb nur die Befehle aus Segment 0 durch den Mapper (Plan 61 T1), Datenzugriffe gehen daran vorbei.  Der Kernel müsste jede Benutzeradresse selbst umrechnen und den Schutz selbst prüfen.
* **Künftig** gehen bei `MAPEN` = 1 alle Speicherzyklen des U8001 durch den Mapper, außer dem Tabellenfenster.

| Nutzen | Wie |
|---|---|
| Kernel greift auf Benutzerdaten zu wie der Prozess selbst | festes Segment 1, gleiche Tabelleneinträge |
| falsche Zeiger in Systemaufrufen fängt die Hardware ab | `V` und `W` wirken auch im Systembetrieb |
| Prozesswechsel ohne Kopieren | der u-Bereich (Segment 0, Seite F) wird über einen Eintrag (D, 0, F) gewechselt |

## 2. Rahmen

* **Platine und Netzliste unverändert, kein zusätzlicher IC.**  Nur der Inhalt von GALs ändert sich.
* **`MAPEN` = 0: Verhalten unverändert.**  Original-MUTOS, UDOS und CP/A dürfen nichts merken.
* **Variante `em256`** (dort `MAPEN` fest L): Verhalten unverändert.
* **Aufsetzen auf dem Zweig `em1024-n6`** (lokal, noch nicht auf `main`): dort speichert SEGSEL die Segmentnummer selbst und Pin 13 ist `NAS` statt `M8`.
  In dessen Arbeitsverzeichnis liegen am 2026-12-24 nicht committete Änderungen; vorher mit dem Bearbeiter abstimmen.

## 3. Sollverhalten (bindend)

Gilt für Speicherzyklen des U8001 (`MEMC` = 1, Status 8 bis D).  "Heute" ist der Stand nach Plan 61 T1.

| Fall | `MAPEN` | N/S | SN6 | Zugriff | heute | **Soll** |
|---|---|---|---|---|---|---|
| 1 | 0 | beliebig | 0 | alle | Durchreiche | Durchreiche |
| 2 | beliebig | System | 1 | alle | Tabellenfenster | Tabellenfenster |
| 3 | 1 | Normal | beliebig | alle | Mapper | Mapper |
| 4 | 1 | System | 0 | Befehl, Segment 0 | Mapper | Mapper |
| 5 | 1 | System | 0 | Befehl, Segment 1 bis 15 | Durchreiche | **Mapper** |
| 6 | 1 | System | 0 | Daten und Stapel, alle Segmente | Durchreiche | **Mapper** |

Dazu:
1. **Normalbetrieb mit SN6 = 1** ist kein Tabellenfenster (wie bisher).  SN4 und SN5 gehen nirgends ein.
2. **Index wie bisher:** Kontext, I/D (`IDX8`), Segment `SG0..3`, A15..A12.  Ohne `MAPEN` und in Modus 0/1 der Segmentweiche ändert sich nichts.
3. **`WIN`, `MAPACT` und `SG0..3` stehen den ganzen Zyklus fest.**  Die SN-Leitungen gelten nur bis kurz nach Beginn von T2 (Befund aus N6); auch der neue Term hängt an SN6 und muss gespeichert sein.
4. **Schutz gilt mit:** bei `PROTEN` = 1 lösen ungültige und schreibgeschützte Seiten auch bei Systemdaten `SEGT` aus, der Zugriff wird unterdrückt.  Die Warnzone `X` meldet sich, der Zugriff wird ausgeführt.
   MAPCTL bildet das bereits aus `MAPACT` (*gelesen*); eine Änderung dort sollte nicht nötig sein.
5. **U880-Zugriffe** auf den Hauptspeicher bleiben physisch.

## 4. Was sich für das Timing ändert

* **Systemdaten laufen künftig den langen Weg** (Statusdecoder, SEGSEL, Mapper-SRAM, Hauptspeicher) statt über die 74HCT244.  Den gleichen Weg gehen heute schon Benutzerdaten.
* **Häufigster Fall wird kritisch:** Stapelzugriffe und Trap-Rahmen des Kernels.  Beim Schreiben muss die Schutzentscheidung (`PV`, `PW` -> `SEL16`) vor dem Schreibimpuls stehen.
* **Bei `MAPEN` = 1 wechselt der Treiber von MA12..19 seltener:** zwischen Mapper-SRAM und 74HCT244 wird im laufenden Betrieb nicht mehr umgeschaltet, nur noch am Tabellenfenster.

Zu simulieren (mit Laufzeiten, N6):
* Lesen, Schreiben und Stapel im Systembetrieb über den Mapper, Wort und Byte;
* Folgen Benutzer -> System -> Benutzer, Systemdaten -> Tabellenfenster -> Systemdaten, U8001 -> U880 -> U8001;
* **Tabelleneintrag schreiben und im nächsten Zyklus benutzen**, auch den Eintrag des laufenden Kernelstapels (so wechselt der Kernel den Prozess);
* Umschalten von `MAPEN` und `PROTEN` durch `SOUT`, während der Kernel läuft;
* `SEGT` durch einen Systemdatenzugriff, auch innerhalb von `LDIR`; keine Störimpulse auf `/WE` bei unterdrückten Zugriffen.

**Zum Optimieren frei:** Form der Gleichungen, Verteilung auf SEGSEL, MAPREG und MAPCTL, freie Produktterme.  Fest sind die Tabelle in Abschnitt 3, die Registerschnittstelle und die Verdrahtung.
Ziel ist, dass keine Reserve kleiner wird als vor der Änderung; ist das nicht erreichbar, bitte mit Zahlen melden.

## 5. Vorschlag für die Gleichung

Auf Basis der Quelle im Zweig `em1024-n6`; die übrigen Gleichungen bleiben:

```
MAPACT = MEMC*NS*MAPEN
       + MEMC*/NS*MAPEN*/NAS*/SN6
       + MEMC*/NS*MAPEN*NAS*MAPACT
       + MEMC*/NS*MAPEN*/SN6*MAPACT
```

Kürzer wäre `MAPACT = MEMC*MAPEN*/WIN`: ein Term, weil `WIN` schon gespeichert ist, dafür ein GAL-Durchlauf mehr.

**Geprüft am 2026-12-24** an einer Kopie von Commit `5fa11ad` mit der ersten Form: `gal.py bauen` geht für `voll` und `em256`, und die Tabelle von `laufzeit.py` ist zeilengleich
(59 Prüfungen, keine negativ, eine unter 10 ns).
**Nicht geprüft:** ob diese Prüfungen den neuen Weg vollständig abdecken, GAL-Netztests, Netzmodell, Emulator, zweite Form.

## 6. Mitzuziehen

| Ort | Was |
|---|---|
| `gal/segsel.pld` | Gleichung und Kommentar |
| `tests/test_em1024mmu_gal.py` | Sollmodell nach Abschnitt 3 |
| `tests/test_plus_mapprobe.py` | `_mapper_fehlt()` erkennt den Emulator am Quelltext von `mapTranslates`.  Ändert sich die Zeile, werden die Gasttests **still übersprungen**; Erkennung mitziehen |
| `tools/em1024/laufzeit.py` | Pfade für Systemdaten, falls sie fehlen |
| EMTEST (`emtest/src/fwmain.s`, `emtest.mac`, `doc/emtest.md`) | Stufe 9: Teilschritt 3 erwartet heute "Daten nicht abgebildet", Teilschritt 5 "Segment 1 bis 15 nicht"; beide kehren sich um.  Das Testprogramm braucht dafür selbst gültige D-Einträge für Segment 0 |
| `doc/em1024_schaltung.md` | G3/G4, Abschnitt 7, Pflichten in 7.1 (Abschnitt 7 unten) |
| `doc/mmu_studie.md`, `doc/konzept_v2.md`, `doc/offen.md` | Verweise auf den alten Term |
| `a5120emu`: `core/cards/em/em.h` `mapTranslates` | bei `MAPEN`: Normalbetrieb immer, Systembetrieb wenn nicht SN6; Fehlereinbau `mapsys`/`mapsn` anpassen; Unittests; Netzmodell neu erzeugen, Schattenvergleich |

## 7. Folgen für die Software (Reihenfolge beachten)

**Der ausgelieferte EM1024-Kernel (`MUTOS1M.SYS`, Plan 61) läuft mit dem neuen SEGSEL nicht.**  `mapinit.s` trägt (D, Segment 0) als ungültig ein (*gelesen*); nach `MAPEN` und `PROTEN` scheitert dann der
erste Stapelzugriff.  Deshalb:

1. **Zuerst der Kernel** (Plan 68, Paket K0, macht MUTOS-plus): `mapinit` trägt (D, 0) 1:1 mit V und W ein.  Mit dem alten SEGSEL ist das wirkungslos, der neue Kernel läuft also mit **beiden** Fassungen.
   **Erledigt 2026-12-25** (`../../mutos-plus/doc/em1024.md` §11), geprüft mit einer Emulatorkopie, in der `mapTranslates` nach Abschnitt 3 geändert war: kregress Stufe 1 ohne Abweichung, der alte Kernel scheitert dort.
2. **Danach** SEGSEL und Emulator auf `main`.  Bis K0 dort ist, bitte nur auf Zweigen arbeiten.

`/dev/mem` liefert mit dem neuen SEGSEL für das physische Segment 15 (Kerneltext) `ENXIO`, weil (D, 15) ungültig ist; gewollt.

Neue Pflicht für jede Software, die `MAPEN` setzt: vorher auch (D, 0) und alle Segmente eintragen, die sie im Systembetrieb anspricht.  Der heutige Kernel hat Segment 1 bis 14 schon 1:1 eingetragen.

## 8. Abnahme

1. Tabelle aus Abschnitt 3 erschöpfend gegen die Sicherungsbelegung geprüft; Gegenprobe mit dem alten Term rot.
2. `laufzeit.py` und Simulation mit Laufzeiten ohne negative Reserve; kleinste Reserven vorher und nachher als Tabelle.
3. Varianten `voll`, `z8001` und `em256` bauen; `em256` verhält sich wie vorher.
4. Emulator und Netzmodell im Schattenvergleich ohne ungeklärte Abweichung, auch mit `--em-zufall` und mehreren Startzahlen.
5. EMTEST grün.
6. Original-MUTOS und EM256-Kernel booten auf `em1024+mapper`; der EM1024-Kernel mit K0 bootet mit altem und neuem SEGSEL.

Rückmeldung bitte in `offen.md` und als Stand in Plan 68 §11 (Paket M0): Commits beider Projekte, Reservetabelle, Abweichungen von diesem Dokument.

## 9. Ergebnis (2026-12-24)

Umgesetzt mit der ersten Form aus Abschnitt 5, dazu `/NOEBYP = MEMC*/MAPEN*/WIN` (Abweichung vom Vorschlag, gleiche Funktion ohne Störimpuls; `gal_zeitterme.md` Z8).  Platine und Netzliste unverändert.

| Reserve (`laufzeit.py`, mit Leitungslängen) | vorher | nachher |
|---|---|---|
| `Z-RD-MAP` | 295,5 ns | 301,5 ns |
| `Z-WR-ADR` | 165,1 ns | 174,8 ns |
| kleinste: `Z-SN-SU` / `K-INTA` | 2,7 / 5,4 ns | 2,7 / 5,4 ns |
| übrige der 59 Prüfungen, keine negativ | | unverändert |

Abnahme nach Abschnitt 8, alles *gemessen* im Emulator, nichts an Hardware:

1. Tabelle erschöpfend geprüft (`test_mapped_cycles_in_every_segment`), mit dem alten Term rot.
2. Folgen aus Abschnitt 4 mit Laufzeiten: `EmNetzZeitlauf.SystemdatenUeberDenMapper`, je 200 Würfe, keine Verletzung.  Die Folge mit U880-Zugriffen dazwischen steht nicht in diesem Test, sie kommt nur in den Bootläufen vor.
3. Alle Varianten bauen.  Die EM256-Bestückung bootet MUTOS im Netzmodell ohne Laufzeiten, 0 Abweichungen.
4. Netzmodell mit Laufzeiten: MUTOS-Boot 94,4 Mio Zyklen (davon 3,1 Mio mit Zeiten), CP/A mit Plattenkopie 73,4 Mio (2,5 Mio), beide 0 Abweichungen und 0 Verletzungen.
   EM1024-Kernel mit K0, Boot bis zur Shell und ein Befehl, zwei Startzahlen: je 260,9 Mio Zyklen (8,7 Mio mit Zeiten), 0 Abweichungen und 0 Verletzungen (2026-12-25).
5. EMTEST: alle 55 Fälle grün.
6. Boot mit Arbeitstests auf `em1024+mapper`:

| Kernel | neues SEGSEL | SEGSEL von Plan 61 (`emstoer mapsys 1`) |
|---|---|---|
| EM1024 mit K0 | läuft (Startzahlen 1 und 4711) | läuft |
| EM1024 ohne K0 (ausgeliefert) | **läuft nicht** | läuft |
| EM256-Kernel `plus-p6` | läuft (Startzahl 7) | nicht gefahren |

Der K0-Kernel ist der von `main` (`mutos_1216.plus-k0-em1024`, sha256 `725e74303c7f...`).
Die Gasttests `test_plus_em1024.py` und `test_plus_mapprobe.py` laufen mit dem neuen Emulator ohne Fehler (2026-12-25).
