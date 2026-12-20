# Plan 54c (K9): Diskettentypen 1/2/3, feste Aufteilung je Typ, Kernelmarke mit Version, `uname`

Stand 2026-12-09, Branch `mutos-plus`; **alle Pakete K9.1..K9.5 erledigt** (§6..§8).  Entscheidungen des Projektinhabers (2026-12-09) sind als solche gekennzeichnet; *gemessen* = im Emulator gemessen, *abgeleitet* = aus Quellen/Rechnung, *offen* = vor der Umsetzung zu messen.
Voraussetzung: Plan 58 abgeschlossen (gleiche Dateien).  Danach Plan 57 (braucht die Typliste).  Vorgaenger: Plan 54, 54a, 54b (`mutos-plus/doc/m8kcfg_bedienung.md`).

## 1. Diskettentypen (Entscheidung)

Es gibt keinen Typ 0.  Neue Nummerierung (ersetzt die Format-IDs 0/1; **keine Versionserhoehung** des Patch-Blocks: der alte Stand wurde nie ausgeliefert, vorhandene Bootdisketten sind neu zu bauen):

| Typ | Geometrie | Blocks | Dateisystem der Wurzel | Swap (`swplo`/`nswap`) |
|---|---|---|---|---|
| 1 | 26x128x77, einseitig (Spur 0 wie Spur 1..76) | 494 | bis 250 | 250 / 244 (wie heute) |
| 2 | 8x512x77, einseitig (Spur 0 26x128, Spur 1..76 8x512) | 608 | bis 352 | 352 / 256 |
| 3 | 9x512x160 (WEGA, doppelseitig, 80 Zylinder) | 1440 | bis 1026 | 1026 / 414 |
| 4 ff. | GIDE und weitere | | | |

* Typ 2 hat **77 Spuren** (*abgeleitet*: Kernelgrenze 608 = 76 Spuren x 8 Blocks, Spur 0 ist die 26x128-Spur; `mutos-plus/doc/cpa.md` §10: das BIOS meldet 80 Zylinder, MUTOS nutzt 77).
* 352 = 44 Zylinder x 8 Blocks, 352 + 256 = 608: gleicher Wert wie die Wurzel `DISK-ROOT` (`s_fsize` 352).  Alle Typen teilen auf Zylindergrenzen (Typ 1: 250 ist keine, bleibt wie das Original).
* Die Werte sind **fest je Typ**, keine dynamische Aufteilung, keine zusaetzliche Tabellenspalte.  Die Format-ID in `CFGTAB`/EM-Tabelle bestimmt alles.
* `M8KCFG` bietet 1/2/3 je Einheit an (Hinweistext je Typ, 8"-Laufwerk nur Typ 1/2 nach Plan 58); der Lader lehnt Typ >= 4 ab (bisher >= 2).
* `mutoscpa` prueft die Geometrie genauer: Typ 1 nur 26x128, Typ 2 nur 8x512 einseitig (heute nimmt Format 0 beides an, Plan 54a K6.2b), Typ 3 wie bisher.  Fehler: wie K8 (Grund, Wechsel, Taste, erneut; **kein harter Abbruch**, Entscheidung).

## 2. Kernelmarke mit Versionsnummer (Entscheidung)

* Der `mutos-plus`-Kernel traegt eine **Kennzeichenkette an fester Stelle** statt der Marken `M8KCFG1`/`M8KCFG2` (die alten Plus-Kernel haben keine Bedeutung mehr).  Form (Vorschlag): `MUTOS-PLUS <Version> <Faehigkeit>`, abschliessend NUL; Faehigkeitsnummer: 1 = Typ 3 an beliebiger Einheit, 2 = Wurzel auf Typ 3, 3 = Typ 2 (Swap 352/256).
* **Feste Stelle: gemessen in K9.1 (§6): nicht in den initialisierten Daten, sondern im Text von `low` hinter der Vektortabelle, Adresse `023EH`.**  Der Datenanfang wandert mit jeder Textaenderung (Original 875AH, Plus-Kernel 8866H / 88B6H / 88DEH); Adresse = Dateioffset ist *gemessen* (§6 b).  Die folgende Zeile ist der urspruengliche Entwurf (ueberholt):
  **Feste Stelle: *offen*, zuerst zu messen.**  Die Kerneldatei ist 9000H lang (36 864 B), der Bereich `D8A0H..EB7FH` liegt dahinter (BSS, nicht in der Datei).  Die Kette muss in initialisierten Daten liegen; Ziel: erste Variable von `conf.c` (Datenanfang) bzw. Adresse aus dem Linkkarte-Lauf, Adresse = Dateioffset (*Annahme*, dass der Lader Segment 0 ab Offset 0 fuellt: die Tabelle bei EB80H beruht darauf; messen).  Die Adresse steht in `mutos-plus/kernel/h/m8kc.h`, in `m8kboot.mac` (EQU) und wird von `build.py --check` gegen die Kerneldatei geprueft.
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
| K9.1 | Messung: Adresse der Marke, Adresse = Dateioffset (8884H), Platzplan (Segmente 9000H/9400H) | Messprotokoll im Plan  **erledigt 2026-12-09 (§6)** |
| K9.2 | Typen 1/2/3 durchgaengig (Patch-Block-Deutung, `M8KCFG`, Lader, `mutoscpa`-Geometriepruefung, Kernel-Tabelle, Tests, Doku, Bootdisketten neu) | Suite gruen, `build.py --check`, Fixpunkt  **erledigt 2026-12-09 (§7)** |
| K9.3 | Marke an fester Stelle + Flag; Lader ohne Suche; Typ 2 am Plus-Kernel (`swapcfg`, `iinit`) | Boot mit Typ 1/2/3 (Wurzeln 26x128, 8x512 (`DISK-ROOT` startet), WEGA)  **erledigt 2026-12-09 (§8)** |
| K9.4 | Originalkernel: Patch von `swplo`/`nswap` bei Typ 2 | `DISK-ROOT` mit `mutos_1216` bis `login:`, Swap ab 352 gemessen; Typ 3 abgelehnt  **erledigt 2026-12-09 (§8)** |
| K9.5 | Bootmeldung + `uname`; Doku (`cpa.md`, `abweichungen.md`, `m8kcfg_bedienung.md`, `gastbau.md`) | Gasttest `uname`  **erledigt 2026-12-09 (§8)** |

Offene Punkte nach der Umsetzung: Emulatorprojekt wird erst bei einem auslieferungsfaehigen Stand mit vollstaendigem Diskettensatz aktualisiert (Entscheidung 2026-12-09); Boot-ROM der echten Maschine ist UL4 (Entscheidung).

## 6. Messprotokoll K9.1 (2026-12-09, Branch `mutos-plus`, vor K9.2)

*Gemessen* = Befehl/Test angegeben; *abgeleitet* = aus dem Gemessenen gefolgert.

**(a) Adresse der festen Kennzeichenkette.**
* Die Linkreihenfolge setzt die Daten von `low` (`mutos-plus/kernel/asm/low.s`) an den Anfang des Datenabschnitts; er beginnt hinter dem **gesamten** Text.  Gemessen am Muster `C000 03F6 0000 1000 0000` (Daten `L875A` von `low`) in den Dateien: Original `mutos_1216` 875AH (36 352 B), Plus-Kernel K6.2c 8866H, K6.5 88B6H, K8 88DEH (je 36 864 B; `M8KCFG1` bei 89D0H / 8A20H / 8A62H).  Der Datenanfang ist also **nicht fest**: "erste Variable von `conf.c`" scheidet aus (die Marke wanderte bisher mit, der Lader suchte deshalb).
* Fest ist der Text von `low`, das erste Modul: PSA/Vektortabelle `0000H..023DH` (letztes Wort `WV _cf_x88a` bei 023CH), danach `L023E` (Original und Plus-K8 stimmen bis 023BH byteweise ueberein; Unterschiede ab 023CH nur Adressen).  Die Vektoren und `start` sind in `low.s` symbolisch (`WV start`, `WV L023E` ...); ein Block Daten vor `L023E` verschiebt nur Code, den nichts ueber eine Zahl anspricht (*abgeleitet*, `rg` in `mutos-plus/kernel/asm/low.s`; der Original-Kernel bleibt unberuehrt, er hat die Marke nicht).
* **Entscheidung (Vorschlag fuer K9.3):** Kennzeichenkette an **`023EH`**, Laenge gerade (Z8000 verlangt gerade Befehlsadressen), z. B. 24 Byte mit abschliessendem NUL, in `low.s` vor `L023E`; `L023E` und alles dahinter rueckt um die Laenge.  `tests/test_plus_cpa_k61.py`-artige Pruefung gegen die Kerneldatei bleibt (feste Adresse -> Dateioffset).

**(b) Adresse = Dateioffset im EM nach dem Laden** (`tests/test_plus_cpa_k9.py::test_adresse_gleich_dateioffset`, `M8KBOOT K`, Halt vor der Freigabe des U8001, `save em:0 <laenge>`):
EM-Segment 0 ab 0000H == Kerneldatei, beide Kernel.  Original: Muster `000000FA 00F4` (`swplo`, `nswap`) genau einmal, bei **8884H / 8888H** (die Adressen von `tools/disks/mutos_patch.py` stimmen).  Plus-Kernel K8: bei **8E00H / 8E04H** (Dateioffset == Adresse; die Lage wandert mit dem Kernel).
Folge fuer K9.4: der Original-Kernel darf nur an 8884H/8888H gepatcht werden, nachdem dort die Altwerte 250/244 stehen; fuer einen Plus-Kernel gilt die Tabelle (`swapcfg`), kein Patch.

**(c) Platzplan `mutoscpa` (M80-Listing, Marken `SEG9000E`, `SEG9400E`; Messung vor und nach K9.2).**

| Bereich | Ende des Codes | frei bis zur Grenze | davor (K8) |
|---|---|---|---|
| Segment 9000H (bis 9400H) | 93CDH | **51 B** | 68 B (K9.2 braucht 17 B fuer die Typpruefung je Typ) |
| Segment 9400H (bis A400H) | A3C1H | **63 B** | 63 B |
| `CFGTAB` (A286H) | -- | 16 B (+16..+31) | 16 B |
| `M8KBOOT` Code (bis `IMGSRC` 0680H) | 0659H | **39 B** (+25 B vor dem Patch-Block) | 45 B (0653H) |

* Das Abbild (`mutoscpa.bin` 5888 B) hat 24 B Luft zu 4000H (`mutos-plus/doc/cpa.md` §9), `M8KBOOT.COM` bleibt 16 128 B.  Die 8"-Fassung (Plan 58) benutzt dasselbe Abbild und denselben Lader; sie hat bis zum BIOS 408 B (4 Floppys 152 B), nichts davon wird gebraucht.
* **Plan:** K9.3 (Plus-Kennung auswerten, Flag) braucht ein Byte in `CFGTAB`+16 (der Lader setzt es, `mutoscpa` liest es) und rund 10 B Code im Lader (Lese-Test an fester Adresse statt `SCAN`, dessen Code frei wird: rund 60 B).  K9.4 (Altwerte-Pruefung 250/244 bei 8884H/8888H, Schreiben von 352/256 bei Typ 2) braucht schaetzungsweise 40-60 B (zwei 4-Byte/2-Byte-Vergleiche, ein Schreiben, ueber den EM-Zugriff `COPYEM`/Fenster, falls der Lader es kann, sonst in `mutoscpa` ueber das EM-Fenster): am besten **im Lader** (`M8KBOOT` hat das EM-Fenster und den Kernel im Puffer; die Werte lassen sich dort vor dem Schreiben in den EM aendern, ohne Lesen aus dem EM): frei werden dort rund 60 B (`SCAN` entfaellt) + 39 B.  Segment 9400H (63 B) bleibt Reserve.

## 7. Umsetzung K9.2 (2026-12-09)

Umgesetzt wie in §1/§3, mit diesen Entscheidungen (Rest siehe `mutos-plus/doc/cpa.md` §16, `mutos-plus/doc/abweichungen.md` K9.2):
* **Typ 2 an der Wurzel braucht in K9.2 die Marke `M8KCFG2`** (der Plus-Kernel setzt 352/256 schon jetzt in `swapcfg`); der Original-Kernel wird daher abgewiesen, bis K9.4 ihn patcht.  Typ 2 an Datendisketten laeuft mit beiden Kerneln ohne Marke.
* EM-Tabelle: Blockzahl Typ 1 und 2 je 608 (nicht 494): Kernelgrenze wie bisher; Typ 1 spaeter genauer zu fassen waere eine Aenderung der Kernelgrenze (nicht Teil von K9.2).
* Meldung `UNKNOWN DISK TYPE IN PATCH BLOCK` statt `... FORMAT ...`; `KERNEL CANNOT USE THIS FORMAT` bleibt.
* 8-Zoll-Variante: Typ 3 unmoeglich (wie gemessen, Plan 58); Typ 2 im 8-Zoll-Laufwerk nicht gemessen.
* **Neue Grenze fuer K9.3 (gemessen, `mutos-plus/doc/gastbau.md` §13): Text + Daten des Kernels muessen unter 9000H bleiben**; sie liegen jetzt bei 8FC8H (56 B Spielraum, die Kennzeichenkette braucht rund 24 B).  Ein Kernel mit BSS ab 9002H (Datei 37 376 B) bestand die Arbeitstests und den Fixpunkt, liess aber den Swap-Lasttest haengen (Ursache offen).  **Vor K9.3 klaeren oder den Spielraum einhalten.**
* Platzplan §6 (c) gilt mit den dort gemessenen Zahlen (Segment 9000H nach K9.2: 51 B).

## 8. Umsetzung K9.3-K9.5 (2026-12-09)

Technik, Messwerte und Tests: `mutos-plus/doc/cpa.md` §17, `mutos-plus/doc/gastbau.md` §14, `mutos-plus/doc/abweichungen.md` K9.3-K9.5, Bedienung `mutos-plus/doc/m8kcfg_bedienung.md`.  Entscheidungen bei der Umsetzung:
* **Kette:** `MUTOS-PLUS 1.0 2` an `023EH` (24 B, NUL-aufgefuellt).  Faehigkeit: 1 = Typ 3 an Datendisketten (altes `M8KCFG1`), 2 = dazu Wurzel auf Typ 2/3 (altes `M8KCFG2`); die dritte Faehigkeit aus dem Entwurf (§2: "3 = Typ 2") entfaellt, weil `swapcfg` Typ 2 und Typ 3 in einem Schritt behandelt (minimal, wie das heutige Verhalten).
* **Flags:** `CFGTAB+16` = Faehigkeit, `CFGTAB+17` = Swap folgt dem Typ (Plus-Kernel oder gepatchter Original-Kernel); `WURZEL_PRUEFEN` rechnet bei `+17` = 0 mit 250.  Ein Kernel mit Faehigkeit 1 wird bei Typ 2 an der Wurzel abgewiesen (er stellt den Swap nicht um).
* **Platzplan (§6 c) ausgefuehrt:** der Patch liegt im Lader; Segment 9000H +6 B (45 B frei); Lader-Code 14 B frei, nachdem das Praefix `M8KBOOT: ` der Fehlertexte nach `T_PFX` gezogen wurde (-62 B).  Der erste Entwurf lief ueber den Platz vor dem Patch-Block hinaus; M80 meldet das nicht (`DEFS` negativ = Schritt zurueck) und `--check` prueft es seither.
* **Korrektur zu §6 (a):** hinter der Kette standen in `low.s` fuenf Codeadressen als Zahlen (`03F2`, `03F6`, `0462`, `0548`, `0594`); sie sind jetzt Marken (`mutos-plus/doc/cpa.md` §17.1), sonst bootet der Kernel nicht.  Der erste Bau mit der Kette tat es nicht (Sprung in Nullspeicher).
* **Kerngroesse / BSS-Lage:** Text + Daten bis 8FD8H (40 B unter 9000H).  Die "9000H-Grenze" aus K9.2 ist keine: der Swap-Lasttest haengt von den Adressen der BSS-Objekte ab (8FD8H haengt, bis auf die Umstellung von sieben Variablen in `bss.s` ans BSS-Ende, dann besteht er; Kontrolle mit K9.2-Quellen + 16 B Daten haengt ebenfalls).  Ursache nicht ermittelt, `mutos-plus/doc/cpa.md` §17.1; `gastbau.py` warnt bei anderem BSS-Beginn.
* `uname`: `uname` ohne Schalter gibt `MUTOS-PLUS 1.0`, `uname -a` die ganze Kette; die Bootmeldung gibt die ganze Kette aus.
