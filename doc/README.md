# Dokumentation -- Wegweiser

Alles ist Deutsch, soweit nicht anders vermerkt.  Aussagen sind als *gemessen/belegt* oder *vermutet* gekennzeichnet.
Verweise auf `k1520emu: <pfad>` zeigen in das Emulatorprojekt (`~/projects/a5120emu`, Nachbarordner), das hier nicht kopiert wird.

## Reihenfolge zum Einlesen

1. `../README.md`, `../CLAUDE.md` -- Ziel, Stand, Aufbau, Arbeitsregeln.
2. `plan/39_mutos8000.md` -- das System: Bootkette, Disketten, Dateisystem, Bedienung im Emulator (Entwurf 39, groesstes Dokument).
3. `herkunft/geschichte.md` und `herkunft/README.md` -- Geschichte, Ueberlieferung und Herkunft des Codes; Plan dazu: `plan/42_unix_herkunft.md`.
4. [`from_scratch/README.md`](from_scratch/README.md) -- **MUTOS 8000 from Scratch**: Baubuch im Stil von "Linux from Scratch" (Diskettensatz -> 55 Programme und Kernel im Gast -> MKERN -> Boot -> eigene Systemdisketten).
5. `system/befund.md`, `plan/41_kernel.md` -- erster Befund zum Kernel-Abbild, Konzept und Stand des Kernel-Rueckbaus (APs K0..K11).
6. `plan/40_mutos_io.md` + `mutos_io/` -- die U880-Seite.
7. `userspace/README.md` -- Stand der Userspace-Programme und der Werkzeugkette, mit den Plaenen
   `plan/44_userspace_cmd.md`, `plan/52_werkzeugkette.md`, `plan/59_adb.md`.
8. `werkzeugkette/` und `kernel/` -- Einzelheiten, bei Bedarf.

## MUTOS-plus

Das weiterentwickelte System hat eine eigene Dokumentation unter `../mutos-plus/doc/`.  Einstieg:
[`../mutos-plus/README.md`](../mutos-plus/README.md), fuer Anwender [`neuerungen.md`](../mutos-plus/doc/neuerungen.md), Stand und naechste Schritte
[`naechste_schritte.md`](../mutos-plus/doc/naechste_schritte.md).  Dort liegen auch die Plaene 45, 47-51, 53-58 und 60-65 (`../mutos-plus/doc/plan/`).

## Verzeichnisse

| Ordner | Inhalt |
|--------|--------|
| `plan/` | Entwuerfe 39 (System), 40 (`mutos_io`), 41 (Kernel), 42 (Herkunft), 43 (Kernel bytegleich aus C), 44 (Userspace-Rueckbau), 52 (Werkzeugkette), 59 (`adb`), 66 (Umbau des Repositorys): Ziele, Stand, Entscheidungen |
| `herkunft/` | `geschichte.md` (MUTOS-Familie, ueberlieferte Disketten), Herkunft je Kernelmodul (V7/System III/WEGA-Vergleich), `rundlauf.md` (Quelle -> Werkzeugkette -> Bytes), `README.md` (Gesamtbericht) |
| `system/` | `befund.md` -- erster Befund zum Kernel-Abbild; `bekannte_fehler.md` -- latente Fehler im Originalcode (in `mutos8000/` erhalten, in `mutos-plus/` behoben) |
| `kernel/` | `kernel_struktur.md` (Laufabdeckung, Funktionen), `kernel_namen.md` (Namen, Tabellen), `header_belegstand.md` (Header), `c_rueckbau.md` (C-Rueckbau, Abweichungen), `linkbau.md` (Neubinden aus Modulen), `gesamtbau.md` (+`gesamtbau_adressen.txt`; Selbstbau und Boot) |
| `mutos_io/` | `analyse.md` (Semantik der U880-Seite), `bauanleitung.md`, `merkposten.md` (Festlegungen mit Waechtern) |
| `werkzeugkette/` | `k1_cc_im_gast.md` (cc/as/ld im Gast), `as_dialekt.md`, `objformat.md` (a.out/Archiv; `libc_signaturen.txt`), `make.md` (unser `make`), `hostc2.md` (c2 als Host-Programm: Experimente, Korpus, Arbeitsweise Quellform/c2x-Regel), `w11_herkunft.md` (Herkunft/Verwandtschaft der Werkzeuge, Vergleich mit WEGA-lcc) |
| `referenz/` | Kopien aus dem Emulatorprojekt: `a5120_16.md` (EM256/U8001), `em1024.md` (1-MB-Modul), `udos_diskettenformat.md`. Original und Pflege bleiben im Emulator (`k1520emu: doc/design/17_a5120_16.md`, `k1520emu: doc/design/42_*`, `k1520emu: doc/udos_diskettenformat.md`) |
| `userspace/` | `README.md` (Stand, Herkunftstabellen, Stolpersteine, c2-Gegenprobe), `pipeline.md` (Rueckbau-Pipeline), je Arbeitspaket ein Dokument: `cmd_*` (Originalprogramme, Plan 44), `erg_e0.md`/`erg_e3a.md` (Rahmen und `yacc`; die uebrigen V7-Ergaenzungen: `../mutos-plus/doc/userspace/`), `wk_*` (Werkzeugkette, Plan 52), dazu `sh.md`, `init.md`, `libc_alt.md` u. a. |
| `from_scratch/` | **MUTOS 8000 from Scratch** (Deutsch): Baubuch, Schritt fuer Schritt vom Diskettensatz zum selbstgebauten System; `README.md` = Inhaltsverzeichnis, je Kapitel/Phase eine Datei (Voraussetzungen, Diskettensatz, Grundtechniken, Phasen 1-8, Pruefen, `w9c.py alles`, Anhang, Systemdisketten) |
| (Diskettenbau) | steht in `../tools/disks/README.md`, die Ergaenzungsdisketten in `../mutos-plus/doc/userspace/erg_e6.md` |

## Werkzeuge

Bauen/Testen: `./mk help`.  Werkzeug-Beschreibungen: `../tools/disks/README.md` (Diskettenbau), `../mutos8000/mutos_io/README.md`,
`../mutos8000/userspace/make/README.md`.  Userspace: `../tools/userspace/pipeline.py` (Rueckbau gegen ein Original, `userspace/pipeline.md`),
`erg.py` (V7-Ergaenzungen ohne Original, `userspace/erg_e0.md`), `libc_alt.py` (Bibliotheksstand der Originalprogramme),
`c2gegen.py`/`c2layout.py` (Gegenprobe mit dem echten c2, `userspace/wk_w5e.md`), `cvopt_z8k.py` (c1-Codetabellen, `userspace/wk_w6.md`),
`wk_w8.py` (`libc.a` je Glied, `userspace/wk_w8.md`).  Der Emulator selbst: `k1520emu: tools/k1520dbg.md`, `k1520emu: tools/k1520disktool.md`,
`k1520emu: doc/merkposten/disktool.md` (MUTOS-Dateisystem im DiskTool).
