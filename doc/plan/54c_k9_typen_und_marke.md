# Plan 54c (K9): Diskettentypen 1/2/3, feste Aufteilung je Typ, Kernelmarke mit Version, `uname`

Stand 2026-12-09, Branch `mutos-plus`.  Entscheidungen des Projektinhabers (2026-12-09) sind als solche gekennzeichnet; *gemessen* = im Emulator gemessen, *abgeleitet* = aus Quellen/Rechnung, *offen* = vor der Umsetzung zu messen.
Voraussetzung: Plan 58 abgeschlossen (gleiche Dateien).  Danach Plan 57 (braucht die Typliste).  Vorgaenger: Plan 54, 54a, 54b (`doc/plus/m8kcfg_bedienung.md`).

## 1. Diskettentypen (Entscheidung)

Es gibt keinen Typ 0.  Neue Nummerierung (ersetzt die Format-IDs 0/1; **keine Versionserhoehung** des Patch-Blocks: der alte Stand wurde nie ausgeliefert, vorhandene Bootdisketten sind neu zu bauen):

| Typ | Geometrie | Blocks | Dateisystem der Wurzel | Swap (`swplo`/`nswap`) |
|---|---|---|---|---|
| 1 | 26x128x77, einseitig (Spur 0 wie Spur 1..76) | 494 | bis 250 | 250 / 244 (wie heute) |
| 2 | 8x512x77, einseitig (Spur 0 26x128, Spur 1..76 8x512) | 608 | bis 352 | 352 / 256 |
| 3 | 9x512x160 (WEGA, doppelseitig, 80 Zylinder) | 1440 | bis 1026 | 1026 / 414 |
| 4 ff. | GIDE und weitere | | | |

* Typ 2 hat **77 Spuren** (*abgeleitet*: Kernelgrenze 608 = 76 Spuren x 8 Blocks, Spur 0 ist die 26x128-Spur; `doc/plus/cpa.md` §10: das BIOS meldet 80 Zylinder, MUTOS nutzt 77).
* 352 = 44 Zylinder x 8 Blocks, 352 + 256 = 608: gleicher Wert wie die Wurzel `DISK-ROOT` (`s_fsize` 352).  Alle Typen teilen auf Zylindergrenzen (Typ 1: 250 ist keine, bleibt wie das Original).
* Die Werte sind **fest je Typ**, keine dynamische Aufteilung, keine zusaetzliche Tabellenspalte.  Die Format-ID in `CFGTAB`/EM-Tabelle bestimmt alles.
* `M8KCFG` bietet 1/2/3 je Einheit an (Hinweistext je Typ, 8"-Laufwerk nur Typ 1/2 nach Plan 58); der Lader lehnt Typ >= 4 ab (bisher >= 2).
* `mutoscpa` prueft die Geometrie genauer: Typ 1 nur 26x128, Typ 2 nur 8x512 einseitig (heute nimmt Format 0 beides an, Plan 54a K6.2b), Typ 3 wie bisher.  Fehler: wie K8 (Grund, Wechsel, Taste, erneut; **kein harter Abbruch**, Entscheidung).

## 2. Kernelmarke mit Versionsnummer (Entscheidung)

* Der `mutos-plus`-Kernel traegt eine **Kennzeichenkette an fester Stelle** statt der Marken `M8KCFG1`/`M8KCFG2` (die alten Plus-Kernel haben keine Bedeutung mehr).  Form (Vorschlag): `MUTOS-PLUS <Version> <Faehigkeit>`, abschliessend NUL; Faehigkeitsnummer: 1 = Typ 3 an beliebiger Einheit, 2 = Wurzel auf Typ 3, 3 = Typ 2 (Swap 352/256).
* **Feste Stelle: *offen*, zuerst zu messen.**  Die Kerneldatei ist 9000H lang (36 864 B), der Bereich `D8A0H..EB7FH` liegt dahinter (BSS, nicht in der Datei).  Die Kette muss in initialisierten Daten liegen; Ziel: erste Variable von `conf.c` (Datenanfang) bzw. Adresse aus dem Linkkarte-Lauf, Adresse = Dateioffset (*Annahme*, dass der Lader Segment 0 ab Offset 0 fuellt: die Tabelle bei EB80H beruht darauf; messen).  Die Adresse steht in `kernel/h/m8kc.h`, in `m8kboot.mac` (EQU) und wird von `build.py --check` gegen die Kerneldatei geprueft.
* Der Lader liest die Marke an der festen Adresse beim Laden (Wegfall der Suche ueber die ganze Datei, bisher +3,55 Mio. Takte bei Typ 3) und setzt ein Flag in `CFGTAB` (Plus-Kernel ja/nein, Faehigkeit); `mutoscpa` wertet das Flag aus.  Kernel ohne Marke = Originalkernel.
* Meldungen: `KERNEL CANNOT USE THIS FORMAT` bleibt, Auswahl nach Faehigkeit.

## 3. Verhalten in `mutoscpa` (nach der K8-Pruefung der Wurzel)

* **Plus-Kernel:** Format-ID steht in der Tabelle bei EB80H (wie bisher); `swapcfg` setzt `swplo`/`nswap` nach der Tabelle fuer alle drei Typen (Typ 1 250/244, Typ 2 352/256, Typ 3 1026/414).
* **Originalkernel:** Flag "kein Plus-Kernel".  `mutoscpa` prueft im EM die Altwerte `swplo` = 250 und `nswap` = 244 (Adressen 8884H und 8888H, wie `tools/disks/mutos_patch.py`, **Adresse = Dateioffset: offen, messen**) und schreibt bei Typ 2 die Werte 352/256; bei Typ 1 bleibt der Kernel unveraendert.  Typ 3 ist fuer den Originalkernel unzulaessig (Lader lehnt ab, wie heute).  Stimmen die Altwerte nicht, bleibt der Kernel unberuehrt und K8 prueft gegen 250.
* K8 prueft gegen die festen Grenzen je Typ (250 / 352 / 1026); die zweite Sicherung in `iinit` folgt der Tabelle (Typ 2: 352).
* Platz: Segment 9000H hat nach K8 68 B frei, 9400H 63 B; Patch und Typ-2-Pruefung brauchen schaetzungsweise 40-60 B.  **Platzplan vor der Umsetzung** (Reserve: die Kerneldatei kann wachsen, das Abbild nicht; Plan 57 F2 enthaelt die Speicherueberlegung).

## 4. Version beim Booten und `uname` (Entscheidung)

* Der Kernel gibt die Kennzeichenkette beim Start mit aus (`startup`, neben `mem = ...`, nur `-DPLUSCFG`), z. B. `MUTOS-PLUS 1.0`.
* Neues Programm `uname` (Plus-Programm, V7 kennt keines; **keine** Kernel-API): liest die Kennzeichenkette ueber `/dev/kmem` (cdevsw 2, Minor 1 = Kernelraum, *gemessen* in `doc/system/befund.md`) an der festen Adresse; nur als root nutzbar (Zugriffsrechte von `/dev/kmem`).  Ausgabe: Name, Version, ggf. `-a`: dazu die Faehigkeit.  C-Programm unter `userspace/ergaenzung/` (Ort wie die V7-Ergaenzungen, mit Guard), Test im Gast: `uname` gleich der Bootmeldung und gleich der Kennzeichenkette der Kerneldatei.
* Aus System III uebernimmt das **nichts** (`mutos-bleibt-v7`): Eigenentwurf, nur der Name ist angelehnt.

## 5. Pakete

| Paket | Inhalt | Abnahme |
|---|---|---|
| K9.1 | Messung: Adresse der Marke, Adresse = Dateioffset (8884H), Platzplan (Segmente 9000H/9400H) | Messprotokoll im Plan |
| K9.2 | Typen 1/2/3 durchgaengig (Patch-Block-Deutung, `M8KCFG`, Lader, `mutoscpa`-Geometriepruefung, Kernel-Tabelle, Tests, Doku, Bootdisketten neu) | Suite gruen, `build.py --check`, Fixpunkt |
| K9.3 | Marke an fester Stelle + Flag; Lader ohne Suche; Typ 2 am Plus-Kernel (`swapcfg`, `iinit`) | Boot mit Typ 1/2/3 (Wurzeln 26x128, 8x512 (`DISK-ROOT` startet), WEGA) |
| K9.4 | Originalkernel: Patch von `swplo`/`nswap` bei Typ 2 | `DISK-ROOT` mit `mutos_1216` bis `login:`, Swap ab 352 gemessen; Typ 3 abgelehnt |
| K9.5 | Bootmeldung + `uname`; Doku (`cpa.md`, `abweichungen.md`, `m8kcfg_bedienung.md`, `gastbau.md`) | Gasttest `uname` |

Offene Punkte nach der Umsetzung: Emulatorprojekt wird erst bei einem auslieferungsfaehigen Stand mit vollstaendigem Diskettensatz aktualisiert (Entscheidung 2026-12-09); Boot-ROM der echten Maschine ist UL4 (Entscheidung).
