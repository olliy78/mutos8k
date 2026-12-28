# Plan 72: `m8krun`, MUTOS-Programme direkt auf dem Host

**Stand 2026-12-28.**  Auftrag (Projektinhaber 2026-12-28): Host-Bau umsetzen; das Programm heisst `m8krun`, enthaelt alle wichtigen Schnittstellen des Kernels
(auch getrennten Befehls- und Datenraum, Overlays, Gleitkomma), und das Dateisystem der Gastprogramme ist ein echtes Verzeichnis des Hosts (wie bei `cparun`),
damit es in eine Build-Pipeline passt.  In Plan 71 die Pakete H1 bis H3.

## 1. Anlass (*gemessen* 2026-12-28, Rechner durch andere Laeufe belastet)

| Kernel | Bau im Gast | Bau auf dem Host (`z8krun`, 4 Module gleichzeitig) | Ergebnis |
|---|---|---|---|
| EM256 | 909 s + 65 s Abbild | 26 s | bytegleich (`473d4e95...`) |
| EM1024 (Stand C5) | 855 s + 62 s Abbild | 35 s | bytegleich (`abf76286...`) |

`tools/userspace/z8krun.cpp` (Plan 71 A2) kann nur `E807`, rund 25 Aufrufe, kein `fork`/`exec`, keine Gleitkommabefehle.  `m8krun` loest es ab.

## 2. Entwurf

* **Ort:** `tools/m8krun/`, C++17.  Den Z8000-Kern liefert das Emulatorprojekt (ueber `K1520EMU`), er wird nicht kopiert.
* **Aufruf:** `m8krun [-r WURZEL] [-m GASTPFAD=HOSTVERZEICHNIS]... [Optionen] PROGRAMM [ARGUMENTE]`.  Der Gast sieht nur WURZEL und die eingehaengten Verzeichnisse; `..` fuehrt nicht hinaus.
  Das Arbeitsverzeichnis des Hosts ist auch das des Gasts; liegt es in keinem der Verzeichnisse, erscheint es als `/work`.  Ein-/Ausgabe und Exitstatus wie bei einem Hostprogramm.
* **Programmformate:** `E807`, `E810` (geteilter Text), `E811` (getrennte Raeume), `E831` (Overlays, `sc #80H`), mit Seitenschutz, Stapelwachstum und den Signalen des Kernels.
* **Systemaufrufe:** alle belegten Zeilen von `sysent.c`.  `fork` und `pipe` ueber die des Hosts, `exec` laedt im selben Prozess.  Was auf dem Host keinen Sinn hat (`mount`, `mknod` fuer Geraete),
  liefert den V7-Fehler; nichts wird still uebergangen.
* **Dateisystem:** Verzeichnisse lesen sich wie V7-Verzeichnisse (16-B-Eintraege), Namen gelten bis 14 Zeichen, `stat` im V7-Format, der Aufrufer ist `root`.
* **Gleitkomma:** eigene Umsetzung der Befehle, die `fpemu.s` kennt; Massstab ist `fpemu.s` selbst, im Z8000-Kern ausgefuehrt und bitgenau verglichen.
* **Reproduzierbarkeit:** feste Uhrzeit waehlbar.

## 3. Pakete

| Nr. | Inhalt | Abnahme |
|---|---|---|
| H1 | `m8krun` | Pruefprogramme laufen im Gast und unter `m8krun` mit gleicher Ausgabe; Gleitkomma bitgleich; Kernelbau mit dem Makefile des Gasts bytegleich |
| H2 | Host-Bau in `gastbau.py`, Ablage nach Pruefsumme von Quellen und Werkzeugen; Test- und Gegenprobenkernel entstehen damit | beide Kernel und alle `--var` bytegleich zum Gastbau (mindestens je einmal), Testlaufzeiten vorher und nachher |
| H3 | Host-Bau der Anwenderprogramme (`pipeline.py`, `erg.py`) | bytegleich zu den eingecheckten Programmen |

**Der Gast bleibt der Massstab:** je Kernelpaket ein Selbstbau-Fixpunkt im Gast, verglichen mit dem Host-Bau.  Laufzeittests (Boot, Last, Swap, `fsck`) laufen weiter im Emulator.
