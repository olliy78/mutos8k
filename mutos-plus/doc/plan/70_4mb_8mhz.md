# Plan 70: EM1024 mit 4 MB und 8 MHz

**Stand 2026-12-27: Entwurf, nichts gebaut.**  Hardware: `em1024mmu/doc/ram4m.md`, `takt8.md` (Entwurf, an keiner Karte geprueft).  Ausgangspunkt: `em1024mmu/doc/offen.md`
Abschnitt D, Kernel `plus-m7-em1024` / `plus-p7` (Plan 68).  Aussagen sind *gelesen*, *gemessen*, *gerechnet* oder *Annahme*.

Auftrag (Projektinhaber 2026-12-27): das System an die geaenderte Hardware anpassen; der Kernel soll den ganzen Speicher verwenden koennen.

## 1. Kurzfassung

| Frage | Antwort |
|---|---|
| Compiler | **keine Aenderung noetig.**  Ein Prozess bleibt bei 64 KB Text + 64 KB Daten (nicht segmentiert); der Code haengt nicht am Takt (*Annahme*, fuer MUTOS und K0-Tests *simuliert*, `takt8.md`). |
| 8 MHz | kleiner Posten: Warteschleifen im Kernel, die Befehle zaehlen (P1) |
| 4 MB adressieren | U880-Seite, Seitennummern mit 10 statt 8 Bit, Groessenerkennung (P2, P3) |
| 4 MB **nutzen** | Prozesse allein reichen nicht: dazu groessere Tabellen (P4) und ein Plattencache im Zusatzspeicher (P5) |

**Warum P5:** 4 MB sind 1 024 Seiten.  Nach Kerneldaten (16) und -text (rund 10) bleiben rund 998.  Ein Median-Prozess braucht 5 Seiten (Plan 68 §2, *gemessen*), das waeren rund 200 Prozesse;
`NPROC` ist 50, und die Tabellen liegen in den 64 KB von Segment 0 (heute 2 428 B Reserve, `em1024.md` §24).  Mit 150 Prozessen (*Annahme*, P4) belegen Prozesse hoechstens rund 3 MB,
eine wirkliche Arbeitslast (12 x `cc`) weit weniger.  Den Rest nutzt nur ein Cache oder eine RAM-Disk.

## 2. Entscheidungen (Vorschlag)

| Nr. | Frage | Vorschlag | Alternative |
|---|---|---|---|
| E1 | Verwendung des freien Speichers | **transparenter Plattencache, write-through** (P5): wirkt auf alle Programme, kein Datenverlust, Seiten jederzeit ohne Schreiben freizugeben | RAM-Disk fuer `/tmp`: rund 60 Zeilen Treiber, wirkt nur auf temporaere Dateien, feste Groesse, `mkfs` bei jedem Start |
| E2 | Ein Kernel fuer 1 MB und 4 MB | ja: `MUTOS1M.SYS` erkennt die Groesse selbst | eigene Kerneldatei |
| E3 | Programme mit mehr als 64 KB Daten | **nicht in diesem Plan.**  Braucht einen segmentierten Compiler samt `libc` und Kernel-ABI | spaeter ein Systemaufruf, der Zusatzseiten in ein Fenster des Datenraums blendet (wie die Overlays beim Text) |

## 3. Vorbedingung: Emulator (`a5120emu`, eigenes Projekt)

Die Karte `EM` kennt nur 1 MB (`ram4m.md`, „Offen“); das Netzmodell kennt 4 MB, ist aber fuer die Kernelentwicklung zu langsam.  Noetig:

* Haupt-RAM 4 MB als Option; MA20/MA21 aus Bit 3 und 4 des Schutzbytes, ausserhalb abgebildeter Zyklen aus Port B0H Bit 3 und 4.
* `--em-zufall` auch ueber die oberen 3 MB.
* 8 MHz gibt es schon (`--em-mhz 8`, *gelesen* in `tools/plus/cpa_lauf.py`, `tools/em1024/schattenboot.py`).

`offen.md` verweist auf `a5120emu` `doc/open_points.md` 5.1; im lokalen Stand (`main`, 2026-12-24) steht der Punkt dort nicht.

## 4. Pakete

### P1: 8 MHz (ohne Emulatoraenderung, zuerst)

* Zeitschleifen auf der U8001-Seite suchen und auf Zeit oder doppelte Zahl umstellen.  Bekannt:
  * `putchar()` wartet hoechstens 10 000 Runden auf das vorige Zeichen (`kernel/c/tty.c`).  Bei 8 MHz ist das die halbe Zeit; unter CP/A hat schon eine zu kurze Wartezeit zum fatalen Fehler `B` gefuehrt
    (Kommentar in `machdep.c`).  *Aus der Quelle geschlossen*, bei 8 MHz nicht beobachtet.
  * Der `INT16`-Impuls wird halb so lang (2,38 us, `takt8.md`); der Emulator prueft die Mindestbreite nicht.
* Betrifft beide Kernel (auch `em256` kann mit 8 MHz laufen), also neue Kernelstaende fuer beide.
* Tests: kregress Stufe 2 beider Kernel mit `--em-mhz 8`; ein Konsolentest mit vielen Kernelmeldungen (Scrollen unter CP/A).

### P2: U880-Seite (`mutoscpa`), 64 Segmente

* `EM_SEG`: Segmente 0..63; Bits 4 und 5 der Segmentnummer nach B0H Bit 3 und 4; ab 64 fatal.  Solange der U8001 ohne Mapper laeuft, muss das Latch bei diesen Bits 0 bleiben (`ram4m.md`).
* Spiegeltest (`INIT_NSEG`) auf 1 MB / 4 MB erweitern und das Ergebnis in ein **neues Feld** `mc_nmb` der Tabelle bei EB80 schreiben.  `mc_nseg` bleibt 16: `mapinit` haelt bei jedem anderen Wert an,
  so laufen aeltere `MUTOS1M.SYS` weiter im ersten Megabyte.
* Platz: in `mutoscpa` sind einzelne Bereiche voll (`em1024.md` §3.2); vor dem Bau neu messen.
* Tests wie `test_plus_cpa_m2.py`: Auftraege von Diskette und GIDE in Segmente ueber 15, Gegenprobe ohne die neuen Bits.

### P3: Kernel adressiert 4 MB

**Erster Schritt (Inhaber 2026-12-27): Kerneltext der EM1024 von Block 15 nach Block 1**, noch auf 1 MB, eigener Commit.  Ab Block 2 ist dann alles ein zusammenhaengender Bereich
fuer Prozesse, Overlays und Cache (keine zusaetzlichen Seiten).  `mapinit.s` (Kopierziel, Befehlseintraege), `UCLICK0` hinter den Text, `startup`-Ausnahmen, `/dev/mem`/`ps`/`pstat`/`kstat`
und die Tests auf `em:F0000` nachziehen.  Abnahme: Befehlsholen aus Block 1, Block 15 als Prozessspeicher (rot mit dem alten Kernel); kregress Stufe 2 `em1024`, Fixpunkt, Zufallsspeicher,
Warmstart; `em256`-Kernel bytegleich.  Text und u-Seite muessen in 64 KB passen (heute rund 10 von 16 Seiten).

* **Seitennummer mit 10 Bit:** Bit 8 und 9 stehen in Bit 3 und 4 des Schutzbytes, nicht im Rahmenbyte.  An einer Stelle zusammensetzen (Makro in C, Routine in Assembler).
  Stellen (*gelesen*): `mapinit.s` `mresume`, `mcopyseg`, `mclrseg`, `uwin`, `mpeek`, `mpoke`; `ureg.c` `sureg`, `ovtab`, `ovfill`; `rk.c` `physrd`/`physwr`.
  Besonders `_ovfast`: zaehlt die Seite mit `incb rh1` hoch, der Uebertrag ueber Seite 255 geht dort verloren; `ovtab` packt die erste Seite in 8 Bit.
* **Groesse feststellen:** der Kernel prueft selbst (Schreiben ueber Seite 256, Lesen ueber Seite 0) und vergleicht mit `mc_nmb`.  Widerspruch (z. B. RAM-Platine mit Standard-GAL, oder ein aelterer Lader):
  Meldung und 1 MB.
* `startup` (`machdep.c`): alle vorhandenen Seiten in `coremap` (Klicks bis 4000H, passt in 16 Bit); `CMAPSIZ` anpassen.  Laengeres Loeschen beim Start messen (*gerechnet* rund 5 s bei 4 MHz).
* `/dev/mem` bis Segment 63; Exporttabelle neue Version, `ps` und `pstat` nachziehen.
* Tests: Prozesse mit zusammen ueber 1 MB, jede Seite mit eigenem Muster (Spiegelung faellt auf), Swap, `physio` und Overlays oberhalb 1 MB, Diskette und Platte.
  Gegenproben: Kernel ohne die oberen Seitenbits und ohne Uebertrag in `_ovfast` muessen rot sein.

### P4: Tabellen

* `NPROC` (Vorschlag 150), `NTEXT`, `SMAPSIZ`, `MAXUPRC`, `inode`/`file` nach Messung.
* **Platz in Segment 0** ist die Grenze.  Vorschlag: `NBUF` senken (je Puffer rund 536 B), sobald P5 die Trefferquote traegt; Reihenfolge deshalb P5 messen, dann P4 festlegen.  Zweite Reserve: `seg0_studie.md` Nr. 5.
* Lasttest: mehr als 50 Prozesse gleichzeitig; die lineare Suche in `proc[]` (`swtch`, `wakeup`, `sched`) dabei messen.

### P5: Plattencache im Zusatzspeicher

**Entschieden (Inhaber 2026-12-27):** zweiter Cache unter dem V7-Puffercache (Write-through), nicht der 2BSD-Weg (Pufferinhalte selbst in den oberen Speicher).  Der Cache gilt fuer jede `EM1024` mit Mapper,
auch 1 MB; dort ist der feste Anteil in der ersten Stufe (C5) kleiner als die Haelfte und wird unter Last gemessen.

* Bloecke zu 512 B in eigenen Seiten; Verzeichnis (Geraet, Block) **ebenfalls im Zusatzspeicher** (gelesen ueber `mpeek`), Segment 0 braucht nur wenige Worte.  Satzassoziativ ueber Geraet und Block.
* Einbau an einer Stelle, im Blockweg zwischen `bio.c` und dem Treiber `rk`: Lesetreffer ohne Auftrag an den U880, Schreiben in Cache **und** Platte.  Swap wird nicht gepuffert.
* Verwerfen: beim letzten Schliessen eines Blockgeraets, bei `mount`/`umount`, rohem Schreiben und Formatieren.  **Wichtig:** ein gewechseltes Diskettenmedium darf keine alten Bloecke liefern
  (bei 48 Puffern faellt das kaum auf, bei Megabytes sicher).  Ob ein Medienwechsel ohne `umount` erkennbar ist, ist zu klaeren; sonst werden Disketten ausser der Wurzel nicht ueber den Schluss hinaus gehalten.
* Groesse: zuerst fest (Vorschlag: die Haelfte des freien Speichers).  Danach **dynamisch**: scheitert eine Speicherzuteilung an `coremap`, gibt der Cache Seiten zurueck (write-through: nur verwerfen).
  Damit gehoert dem Cache alles, was die Prozesse nicht brauchen, auch auf 1 MB.
* Messen mit `tools/plus/messung.py` (L1, L2, L4, L5), Diskette und Platte.  Erwartung (*Annahme*): grosser Gewinn auf Diskette (L1 7 179 s gegen 1 970 s auf Platte, `em1024.md` §9.2), kleiner auf der Platte.

### P6: EMTEST (gewuenscht in `offen.md`, unabhaengig vom Kernel)

Speicherpruefung ueber 4 MB von beiden Prozessoren, Groessenanzeige, Faelle fuer MA20/MA21; die Stufe „Takt“ kennt beide Stellungen von JP401.

### P7: Abnahme

kregress Stufe 3 (`--referenz em1024`) je einmal 1 MB/4 MHz und 4 MB/8 MHz, Stufe 2 fuer die zwei uebrigen Paarungen; `em256` Stufe 3; Selbstbau-Fixpunkt; Diskettenbau bytegleich;
Start mit Zufallsspeicher.  `KREG_PAD` und Sollwerte (`mem = ...`) nachziehen.

## 5. Reihenfolge

P1 -> Emulator (§3) -> P2 -> P3 -> P5 (fest) -> P4 -> P5 (dynamisch) -> P6 -> P7.  Nach P3 ist „ganzer Speicher fuer Prozesse“ erreicht, nach P5 „ganzer Speicher nutzbar“.

Vor Plan 70 steht laut `naechste_schritte.md` der Fehler in `sleep`/`longjmp` der libc; er ist davon unabhaengig.  Plan 69 (Jobsteuerung) und Plan 70 beruehren beide `slp.c` und `struct proc`:
nacheinander, nicht parallel.

## 6. Risiken

* Nichts an Hardware geprueft; bei 8 MHz sind die Reserven der Platine knapp (`takt8.md`).
* Der Cache ist neuer Code im Datenweg: ein Fehler verfaelscht Dateien.  Deshalb write-through, abschaltbar zur Gegenprobe, `fsck` nach jedem Lasttest.
* Segment 0: reicht der Platz fuer P4 nicht, bleiben die Puffer- oder Prozesszahl klein; die Alternative (Tabellen in den Zusatzspeicher) ist ein eigener Umbau.
