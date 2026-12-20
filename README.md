# mutos8k -- MUTOS 8000 erforschen, dokumentieren, wieder bauen

MUTOS 8000 ist das UNIX-V7-Derivat für den robotron **A5120.16**: einen A5120 (U880) mit der Erweiterungskarte
EM064/EM256, auf der ein **U8001** (Z8001) den UNIX-Kernel fährt, während der U880 mit `mutos_io` Disketten,
Konsole und Drucker bedient.

Dieses Projekt sammelt alles, um das System zu verstehen und aus Quellen wieder zu bauen:

* **Kernel** `mutos_1216`: vollständig disassembliert, in Module zerlegt und mit den Original-Werkzeugen
  bytegleich neu gebunden; 218 von 230 Funktionen (95 %) bytegleich aus C zurückgewonnen, mit dem c2-Modell (`gesamtbau.py --c2modell`, Regeln K1-K6) alle 230.
  **MUTOS baut seinen Kernel selbst** (`make`, `cc`, `as`, `ld` im Gast) und bootet ihn.
* **`mutos_io`** (U880-Seite): rekonstruierte, kommentierte Quelle, die bytegleich zur Originaldatei baut.
* **Userspace** (Stand 2026-11-18): ein minimales System ist komplett aus Quellen baubar.
  * **47 Programme der Originaldisketten ganzdatei bytegleich**: alle 11 der Wurzeldiskette (`init`, `sh`, `login`, `getty`, `mount` ...), alle 34 übrigen der
    `cmd`-Diskette (u. a. `cp`, `rm`, `ed`, `ar`, `ps`, `mkfs`; `hex`, `convert`, `mt` sind kein V7 und aus dem Binary rekonstruiert) und von der `bin`-Diskette
    `mt`, `tar`; `adb` ist nicht rekonstruiert.  Gast-Regression aller 47 nach der letzten Zusammenführung: alle gleich (2026-11-17).
  * **Werkzeugkette** (Plan 52): `cc`, `ld`, `c0` bytegleich; `c2` 98 % befehlsgleich (Rest Blockanordnung), `cpp` bis auf 13 Blöcke; `c1` in Arbeit
    (Codetabellen bytegleich), `as` offen; `libc.a` je Glied 111 von 140 bytegleich.  Dazu ein eigenes `make`, a.out- und Archivformat dokumentiert.
  * **38 V7-Ergänzungen** (Programme, die auf den Disketten fehlen: `grep`, `sort`, `find`, `diff`, `yacc`, `lex`, `sed`, `m4`, `dc`, `bc`, V7-`make` ...),
    Beleg Bau + Gasttest, auf zwei Disketten `v7erg1`/`v7erg2` (Mount `/v7`).
* **Disketten**: Originalabzüge und die Werkzeuge, die daraus lauffähige Lade-, Wurzel- und Datendisketten bauen, dazu die Ergänzungsdisketten (`tools/disks/bau_alle.py --v7erg`).
* Vergleich mit den Original-Quellen von UNIX V7 (`original/unix-v7/`): läuft mit; die Userspace-Quellen sind überwiegend V7-Text mit belegten Abweichungen.

**Grenzen der Bytegleichheit** (Details: [`doc/userspace/README.md`](doc/userspace/README.md), Abschnitt „Stand und Aussagekraft"):

* Der ausgelieferte `c2` (Peephole-Optimierer) wird nicht ersetzt, sondern durch Musterregeln **nachgebildet**
  (Kernel K1-K6, Userspace R1-R133).  Bewiesen ist: C-Quelle + ausgelieferter Compiler + Regeln = Originalbytes; nicht, dass der alte `c2` genau so arbeitete.
  Viele Regeln greifen nur an einer Stelle und sind schwach belegt.  Gemessen ist (c2-Gegenprobe): die Originale wurden mit einem **älteren** c2-Stand gebaut
  als dem ausgelieferten; 82 von 94 Regeln bilden genau diesen Unterschied ab.
* Der libc-Teil der Programme stammt überwiegend aus dem Originalabbild (`mutos8000/userspace/libc_alt`); seine Gleichheit sagt nichts über die Herkunft aus.
* Dass die Abweichungen vom V7-Text die MUTOS-Fassung sind, ist eine Annahme; gemessen ist nur, dass dieser Text die Originalbytes erzeugt.
* `yacc` läuft nur in der Größenklasse SMALL (getrennte I&D startet im MUTOS-Kernel nicht, `doc/userspace/exp_ldi.md`).

## Herkunft des Kernels

Der Kernel ist ein Derivat von **UNIX V7** (nicht von System III).  Naechster bekannter Verwandter ist die TUHS-Sammlung `Torsten_Hippe_v7` (eine stark veraenderte V7-Variante; der Sammler ist nicht Urheber);
ob MUTOS direkt davon abstammt oder von einer gemeinsamen unbekannten Vorlage, ist nicht entscheidbar.  Eigenanteil sind die Anpassung an die A5120.16 (Speicher ohne MMU, Z8001-Kontext, Mailbox-Treiber, U880-Seite).
Mit dem Quelltext der Vorlagen sind inzwischen 218 von 230 Kernelfunktionen bytegleich aus C erzeugbar, mit dem Modell des älteren Kernel-`c2` alle 230 (Plan 43 §15).  Gesamtbericht: [`doc/herkunft/README.md`](doc/herkunft/README.md).  Lizenzlage der Fremdquellen: [`LICENSE`](LICENSE).

## Aufbau: zwei Systeme nebeneinander (Plan 66)

| Ordner | Inhalt |
|---|---|
| `mutos8000/` | die **bytegleiche Rekonstruktion** des Originals: `kernel/`, `mutos_io/`, `userspace/`, `disks/`, `versuche/` |
| `mutos-plus/` | **MUTOS-plus**, das weiterentwickelte System: nur, was es gegenüber `mutos8000/` ändert oder neu hat ([`mutos-plus/README.md`](mutos-plus/README.md)) |
| `em1024mmu/` | Teilprojekt EM1024 mit MMU (Studie, Schaltung, Versuche) |
| `tools/`, `tests/`, `doc/`, `original/` | gemeinsam: Werkzeuge, Tests, Dokumentation, Fremdquellen |

Unveränderte Programme liegen nur in `mutos8000/`; die Bauwerkzeuge von plus holen sie von dort.  Die Werkzeuge kennen
logische Pfade (`kernel/c/slp.c`, `userspace/dd/dd.c`), die `tools/pfade.py` je System auf den physischen Ort abbildet;
das System wählt die Umgebungsvariable `MUTOS_SYSTEM` (`mutos8000`, Vorgabe, oder `plus`).  Nichts in `mutos8000/` verweist
auf `mutos-plus/` (Test `tests/test_pfade.py`).  Erzeugbare Dateien (Listings, Referenzdisassembly des Kernels, libc_alt-Quellen)
sind nicht eingecheckt, die Werkzeuge erzeugen sie bei Bedarf.  Zweige gibt es nur noch für einzelne Vorhaben, die nach `main` zurückgehen.

## Voraussetzung: der Emulator daneben

Die Maschine, der Debugger, das DiskTool und die Disassembler kommen aus dem Emulatorprojekt
**k1520emu** (`~/projects/a5120emu`).  `tools/emu.py` findet es über `K1520EMU` oder als Nachbarordner
`../a5120emu`.  Ohne Emulator laufen nur die reinen Host-Tests; die Gasttests werden übersprungen.

## Schnellstart

```sh
./mk test                 # schnelle Tests beider Systeme (Formate, Rundläufe gegen eingecheckte Ergebnisse)
./mk gast-test            # Gasttests (MUTOS im Emulator, Minuten bis Stunden; im Hintergrund)
./mk disketten            # alle Disketten nach mutos8000/disks/gebaut/ bauen
./mk kernel               # Kernel im Gast bauen (Selbstbau) + Boottest
```

Wegweiser durch die Dokumentation: [`doc/README.md`](doc/README.md).  Arbeitsregeln: [`CLAUDE.md`](CLAUDE.md).
