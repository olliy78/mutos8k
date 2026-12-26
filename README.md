# mutos8k -- MUTOS 8000 erforschen, dokumentieren, wieder bauen

**MUTOS 8000** ist das UNIX-V7-Derivat für den robotron **A5120.16**: einen Bürocomputer A5120 (U880) mit Zusatzkarten, auf denen ein
**U8001** (Z8001) mit bis zu 256 KB Speicher den UNIX-Kernel fährt, während der U880 Disketten, Konsole und Drucker bedient.
Überliefert sind nur Disketten mit Binärdateien, keine Quellen.

Dieses Projekt hat die Quellen des Systems **rekonstruiert**: Der Kernel, die 55 Programme der Systemdisketten und die C-Bibliothek
entstehen unter MUTOS selbst wieder, **byteidentisch** mit den Originalen.  Alle Messungen stammen aus dem Emulator, auf echter Hardware ist noch nichts gelaufen.

| Du willst ... | Einstieg |
|---|---|
| das System selbst bauen, Schritt für Schritt | **[MUTOS 8000 from Scratch](doc/from_scratch/README.md)** |
| das weiterentwickelte System kennenlernen | **[MUTOS-plus](mutos-plus/README.md)**, Überblick: [Neuerungen](mutos-plus/doc/neuerungen.md) |
| wissen, woher MUTOS 8000 kommt | [Geschichte und Überlieferung](doc/herkunft/geschichte.md), [Herkunft des Codes](doc/herkunft/README.md) |
| MUTOS 8000 starten und bedienen | [Leitfaden, Teil A](doc/plan/39_mutos8000.md) |
| in der Dokumentation etwas finden | [Wegweiser](doc/README.md) |

## Stand der Rekonstruktion

Bytegleich heißt: ganze Datei, Byte für Byte.  Kernel, Programme und Bibliothek entstehen dabei im MUTOS-Gast, ohne Nacharbeit auf dem Host
(gemessen 2026-12-12, `crt0.o` und `mcrt0.o` 2026-12-15).

| Teil | Ergebnis |
|---|---|
| Kernel `mutos_1216` | bytegleich (36 352 Byte), alle 230 C-Funktionen aus C; der selbst gebaute Kernel bootet |
| Programme der Disketten `root`, `cmd`, `bin`, `usr` | **55 von 55** bytegleich, einschließlich der Werkzeugkette `cc cpp c0 c1 c2 as ld` und `adb` |
| `libc.a`, `crt0.o`, `mcrt0.o` | bytegleich (140 Glieder) |
| `mutos_io` (U880-Seite) | kommentierte Assemblerquelle, baut bytegleich |
| Systemdisketten | `root usr cmd bin cc1 cc2` entstehen im Gast aus leeren Disketten |
| nicht rekonstruiert | `nroff`; das UDOS der Ladediskette bleibt Original |

### Was die Bytegleichheit beweist und was nicht

* Sie beweist, dass die Quelle mit der hier benutzten Werkzeugkette genau die Originalbytes ergibt.  Sie beweist **nicht**, dass die Quelle
  dem verlorenen Originaltext gleicht: Namen, Kommentare und manche Schreibweise sind Annahmen und als solche markiert.
* Die Originale wurden mit einem **älteren Stand** des Optimierers `c2` gebaut als dem ausgelieferten.  Dieser Stand fehlt.  Das Projekt bildet
  ihn mit Varianten des rekonstruierten `c2` nach (`c2x`, gesteuert von `xcc`); viele der Regeln sind nur an wenigen Stellen belegt.
* Für `libc.a`, `crt0.o` und `mcrt0.o` gilt dasselbe beim Assembler (Variante `asx`).  Die Regel für `crt0.o`/`mcrt0.o` ist eine Annahme aus nur zwei Belegen.
* Der Bibliotheksteil der Programme stammt überwiegend aus dem Originalabbild (`libc_alt`) und sagt nichts über die Herkunft aus.

Einzelheiten: [`doc/userspace/README.md`](doc/userspace/README.md), [`doc/plan/52_werkzeugkette.md`](doc/plan/52_werkzeugkette.md).

## Herkunft in Kürze

* **Der Kernel gehört zur Linie von UNIX V7, nicht zu System III** (gemessen).  Nächster bekannter Verwandter ist eine stark veränderte V7-Variante
  aus dem TUHS-Archiv (`Torsten_Hippe_v7`; der Sammler ist nicht der Urheber).  Ob MUTOS direkt von ihr abstammt oder beide eine gemeinsame Vorlage haben, ist nicht entscheidbar.
* **Eigenleistung** ist die Anpassung an die Maschine: Prozesse ohne MMU in eigenen 64-KB-Segmenten, Z8001-Kontext, Mailbox-Treiber und die U880-Seite.
* **Die Programme** sind überwiegend V7-Text.  Ausnahmen sind unter anderem `as`, `hex`, `convert`, `mt` und `ps`; `tar` folgt dem Text von System III.
* **Der `c2`** hat wahrscheinlich eine gemeinsame Z8000-Vorlage mit dem `lcc` von WEGA (P8000).
* **Zur Entstehung** gibt es nur Literaturangaben: abgeleitet aus MUTOS 1600 für den K1630, vermutlich ab 1985 ausgeliefert.

## MUTOS 8000 from Scratch

Das Baubuch **[MUTOS 8000 from Scratch](doc/from_scratch/README.md)** führt im Stil von „Linux from Scratch“ vom Diskettensatz zum selbst
gebauten System: Compiler-Varianten, Bibliothek, 55 Programme, Kernel, Ladediskette, Boot und zuletzt die Systemdisketten aus leeren Rohlingen.
Jeder Schritt nennt Disketten, Befehle, erwartete Ausgabe und Prüfung.  Ausgangspunkt ist die Werkzeugkette der Originaldisketten.

Im Emulator erledigt ein Aufruf den Bau der Programme und des Kernels samt Vergleich (gemessen: rund 2 Stunden mit 6 parallelen Gästen):

```sh
python3 -I tools/userspace/w9c.py alles --jobs 6
```

## MUTOS-plus

**[MUTOS-plus](mutos-plus/README.md)** ist das weiterentwickelte System im selben Repository.  Dort zählt die Funktion statt der Bytegleichheit,
und jede Änderung ist durch Tests abgesichert.  Fertig sind unter anderem:

* Start unter CP/A statt UDOS, mit dem Konfigurationsprogramm `M8KCFG`
* Disketten bis 720 KB und Formatieren unter MUTOS
* Gleitkomma-Emulation im Kernel und `libm`
* zwei zusätzliche Terminalleitungen mit schnellem Empfang
* viele V7-Programme, die auf den MUTOS-Disketten fehlen (`grep`, `sed`, `lex`, `make`, `fsck` ...)
* Echtzeituhr und Festplatte (GIDE), auch als Wurzel und zum Start ohne Diskette
* eigener Kernel für die 1-MB-Speicherkarte EM1024 mit Mapper: Speicher nach Bedarf, geteilter Programmtext, Overlays
* `vi`, `csh` und `hack` für die EM1024
* behobene Fehler des Originals

Alles ist nur im Emulator gemessen, nicht auf echter Hardware.  Mehr dazu:
[Neuerungen](mutos-plus/doc/neuerungen.md), [Abweichungen vom Original](mutos-plus/doc/abweichungen.md),
[nächste Schritte](mutos-plus/doc/naechste_schritte.md).

## Aufbau

| Ordner | Inhalt |
|---|---|
| `mutos8000/` | die bytegleiche Rekonstruktion: `kernel/`, `mutos_io/`, `userspace/`, `disks/`, `versuche/` |
| `mutos-plus/` | MUTOS-plus: nur, was es gegenüber `mutos8000/` ändert oder neu hat |
| [`em1024mmu/`](em1024mmu/README.md) | Teilprojekt: Speicherkarte EM1024 mit MMU |
| `doc/` | gemeinsame Dokumentation |
| `tools/`, `tests/` | gemeinsame Werkzeuge und Tests |
| `original/` | fremde Quellen zum Vergleich (UNIX V7 mit Addenda, System III, Hippe-Sammlung) |

Die Werkzeuge wählen das System über `MUTOS_SYSTEM` (`mutos8000`, Vorgabe, oder `plus`).  Erzeugbare Dateien wie Listings und
gebaute Disketten sind nicht eingecheckt.  Hintergrund: [Plan 66](doc/plan/66_umstrukturierung.md).

## Schnellstart

Maschine, Debugger, DiskTool und Disassembler kommen aus dem getrennten Emulatorprojekt **k1520emu**.  `tools/emu.py` findet es über
`K1520EMU` oder als Nachbarordner `../a5120emu`.  Ohne Emulator laufen nur die Host-Tests.

```sh
./mk test                 # schnelle Host-Tests beider Systeme
./mk gast-test            # Tests im Emulator (Minuten bis Stunden)
./mk disketten            # Disketten nach mutos8000/disks/gebaut/ bauen
./mk kernel               # Kernel im Gast bauen, vergleichen, booten (rund 1 Stunde)
./mk mutos_io             # Rundlauf der U880-Seite
```

## Lizenz

Eigene Arbeit steht unter BSD 3-Clause.  Für die Fremdquellen und die an V7 angelehnten Quellen gelten eigene Bedingungen, siehe [`LICENSE`](LICENSE).
Arbeitsregeln für Mitwirkende: [`CLAUDE.md`](CLAUDE.md).
