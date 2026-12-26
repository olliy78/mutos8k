# MUTOS-plus

Das weiterentwickelte MUTOS 8000: Kernel komplett im Gast aus eingecheckten Quellen gebaut, CP/A-Port von `mutos_io`,
größere Datenträger, Echtzeituhr, Festplatte, EM1024, serielle Leitungen, V7-Ergänzungen.  Maßstab ist die **Funktion**
(Gasttests, Kernel-Regressionssatz Plan 60), nicht die Bytegleichheit.  Jede Abweichung vom Original steht in
[`doc/abweichungen.md`](doc/abweichungen.md), der Gesamtplan in [`doc/plan/47_mutos_plus.md`](doc/plan/47_mutos_plus.md).

Alles läuft im Emulator, auch Festplatte, Echtzeituhr und der eigene Kernel für die EM1024 mit Mapper; auf echter Hardware ist nichts gemessen.

| Einstieg | Dokument |
|---|---|
| Was ist neu gegenüber MUTOS 8000? | [`doc/neuerungen.md`](doc/neuerungen.md) |
| Lader und Laufwerke einstellen (`M8KCFG`) | [`doc/m8kcfg_bedienung.md`](doc/m8kcfg_bedienung.md) |
| Kernel im Gast bauen | [`doc/gastbau.md`](doc/gastbau.md) |
| Kernel für die EM1024: Speicher, Programmformate, Messungen | [`doc/em1024.md`](doc/em1024.md), [`doc/plan/68_prozessspeicher.md`](doc/plan/68_prozessspeicher.md) |
| Stand und nächste Schritte | [`doc/naechste_schritte.md`](doc/naechste_schritte.md) |
| Das Original: Überblick, Baubuch, Geschichte | [`../README.md`](../README.md), [MUTOS 8000 from Scratch](../doc/from_scratch/README.md), [Geschichte](../doc/herkunft/geschichte.md) |

## Was hier liegt -- und was nicht

Hier liegt nur, was plus gegenüber [`../mutos8000/`](../mutos8000) **ändert oder neu hat** (Plan 66):

| Ordner | Inhalt |
|---|---|
| `kernel/c`, `kernel/h`, `kernel/conf` | die geänderten Kernelquellen (ganze Komponente, nicht nur geänderte Dateien) |
| `kernel/asm` | die editierbaren Assembler- und Datenquellen des Gastbaus (logisch `kernel/plus`) |
| `mutos_io` | der CP/A-Port der U880-Seite (logisch `mutos_io/cpa`) |
| `userspace/adb as c1 c2 cc date dd ed ld libc mkfs ncheck nm ps pstat sh size strip` | geänderte Programme der Werkzeugkette und des Systems |
| `userspace/em1024` | nur für die EM1024: `ex`/`vi`, `csh`, `hack` (2.11BSD), Grundprogramme mit geteiltem Text (`e810`), Beilagen der Disketten (`m1`) |
| `userspace/ovl` | Laufzeitteil der Overlays (`ovl.o`) |
| `userspace/ergaenzung` | V7-Ergänzungen (Plan 45/56), `cu`/`uucp` (Plan 65), G-Kermit (**GPL**, nur der Ordner `gkermit/`) und die plus-Baufassung von `yacc` (Quelle in `mutos8000/`) |
| `userspace/kregress`, `libm`, `ergaenzung_abnahme` | neu in plus |
| `versuche`, `doc` | Versuche und Dokumentation von plus, Pläne 45-69 |
| `disks/gebaut`, `arbeit/` | Bauausgaben (nicht eingecheckt) |

Alles andere -- unveränderte Programme, Originaldisketten, Karten des Originalkernels -- kommt aus `mutos8000/`.

## Arbeiten mit plus

```sh
MUTOS_SYSTEM=plus python3 -I tools/plus/gastbau.py bauen ...    # Kernelbau auf der Festplatte (--diskette: alter Weg)
MUTOS_SYSTEM=plus python3 -m pytest -m "not gast"               # Host-Tests von plus (./mk test macht beide Systeme)
```

Die Werkzeuge von plus liegen gemeinsam in `tools/plus/`, die Tests in `tests/test_plus_*.py`.  Ändert plus eine bisher
unveränderte Komponente, wird sie als Ganzes nach `mutos-plus/` kopiert (`git cp` gibt es nicht: `cp -r` + `git add`) und
dann geändert; eine Kopie ohne Änderung schlägt `tests/test_pfade.py` an.
