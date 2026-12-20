# Plan 59: `adb` rekonstruieren (letztes der 55 Programme)

Stand 2026-12-09.  Auftrag des Projektinhabers: adb planen und selbstaendig umsetzen, je Arbeitspaket ein Agent wie bei `as` (W7).
Gilt auf `main` (bytegleiche Rekonstruktion).  Vorgaenger: Plan 44 Stufe 5 (`doc/userspace/cmd_s5.md` §3), Plan 52 §5c Punkt 3.

## 1. Ausgangslage (gemessen 2026-11-17, `cmd_s5.md` §3)

* Diskette `bin`, Datei `adb`: 27770 B, text 21490, data 6264, bss 3116, `flag 1` (I und D nicht getrennt).
* Karte: 1312 Einstiege, 103 `call csv`-Funktionen, 21 libc-Glieder; Ueberlappung 28, 19 Marken mitten im Befehl
  (Tabellen und Sprungtabellen im Text) -- `--check adb` FAIL, es gibt noch keine `karte_extra.txt`.
* In `mutos8000/userspace/adb/` liegen nur `adb.lst`, `adb.namen`, `adb.strings`, `k.txt`.
* Zeichenketten: 149 von 381 identisch mit V7 (`message.c` vollstaendig bis auf die Versionszeile `VERSION MUTOS8000  DATE 1985 May 29 16:37:44`),
  232 neu: Z8000-Mnemonik-Tabellen (~6 KB Daten), Hex-Operandformate, `kein code %x` (deutsch), Registernamen `r10`..`r13`, Systemaufrufnamen.
* *Annahme:* V7-nah sind `access command expr findfn input main message output pcs sym`; MUTOS-Eigenbau sind `opset.c` (Z8000-Disassembler),
  `machine.h`/`defs.h`, `print.c`, `runpcs.c`, `setup.c`, Formate in `format.c`.  V7-Quelle: `original/unix-v7/usr/src/cmd/adb/` (3244 Zeilen).
* **Korrektur nach A0 (gemessen, `wk_a0.md`):** nur `opset` ist Eigenbau (3358 B Code, 3984 B Daten: Befehlstabelle 136x10 B, FPU-Tabelle 27,
  Operandtabelle 52, Systemrufnamen 64); `print`, `runpcs`, `setup`, `format` folgen der V7-Gliederung mit Hex-/Fliesskomma-Aenderungen.
  Module in V7-Linkreihenfolge access command expr findfn format input main message opset output pcs print runpcs setup sym; `message` reine Daten.
* Groesse vergleichbar mit `as` (text 22092), das 23 Pakete brauchte (W7a-W7w).  *Schaetzung:* 8-12 Pakete, weil Werkzeuge und Erfahrung
  aus W6n/W7w vorhanden sind (`hostc2.py`, `fnvergleich.py fdiff/relist/snip`, c2x-Varianten).

## 2. Ziel

`adb` mit xcc bytegleich (`bau adb --xcc ...`, `vergleich`), Eintrag in `XCC_GLEICH` -> **55 von 55**.  Zwischenziel: funktional gleich
(Gasttest: Kern- und Binaerdateien ansehen, `$m`, `?i`-Disassembly gegen das Original).

## 3. Arbeitspakete

| AP | Inhalt | Abnahme | Gastlaeufe |
|----|--------|---------|------------|
| A0 | Karte reparieren: Tabellen/Sprungtabellen im Text als `karte_extra.txt`; Funktionsliste mit Adressen und Groesse; libc-Glieder; Modulgrenzen aus Daten- und Zeichenkettenlage (Reihenfolge der Literale je Modul); Zuordnung Funktion -> V7-Funktion (`v7zuordnung.txt` wie bei as) | `pipeline.py --check adb` gruen; `wk_a0.md` mit Modulliste | keine |
| A1 | V7-Module als Geruest unter `mutos8000/userspace/adb/`, Maschinenteile als Platzhalter; einzelne V7-Module mit `cc -O` bauen und je Funktion gegen das Original vergleichen (welche sind schon befehlsgleich) | Tabelle G/A je Funktion; Geruest bindet (`link.txt`) | 1-2 |
| A2 | Kernel-Schnittstelle messen: `ptrace`-Anfragen und Wortadressen, Registerlage im Trap-Frame, `user`-Offsets (`mutos8000/kernel/c`, `mutos8000/kernel/h`, Kernel-Listing); Ergebnis `defs.h`/`machine.h`/`mode.h` | Dokument mit Messwerten; Header erklaeren alle Konstanten im adb-Listing | 0-1 |
| A3 | V7-nahe Module angleichen (access command expr findfn input main message output pcs sym) | je Modul befehlsgleich | 2-4 |
| A4 | `opset.c` Daten: Mnemonik- und Operandtabellen bytegleich an Originaladresse | data an gleicher Stelle (`fdiff`) | 1-2 |
| A5 | `opset.c` Dekoder (Z8000-Disassembler) | befehlsgleich | 2-4 |
| A6 | MUTOS-eigene Teile `print`, `runpcs`, `setup`, `format` | befehlsgleich | 2-3 |
| A7 | Bau mit xcc, Abgleich bis bytegleich; c2x-Regeln nur falls noetig (vorher mit `hostc2.py` pruefen); Funktionstest im Gast gegen das Original | `bau adb --xcc`, `vergleich` 27770/27770; `XCC_GLEICH` 55 | 2-4 |

A4 kann vor A3 laufen; A2 vor A6.  Grosse Pakete werden bei Bedarf geteilt (A3a, A3b ...).

## 4. Regeln fuer die Agenten

Wie Plan 52 §4 (Worktree, Branch `us-adb-<ap>`, `K1520EMU=/home/olliy/projects/a5120emu`, Werkzeuge nur ueber `tools/userspace/pipeline.py`
und `tools/emu.py`, nie pushen).  Zusaetzlich:

* **ein Agent zugleich**, Modell Sonnet; je Agent ein AP oder ein Teil davon, hoechstens die genannte Zahl Gastbauten.
* Gastbau im Hintergrund mit `timeout -k 30 <2x Dauer>`, warten nur auf die eigene PID (`tail --pid`), nie mit `sleep`/`pgrep`-Schleifen.
* Kopfkommentare: V7-Text `/* Differs from V7: ... */`, Eigenbau `/* Not V7: reconstructed from the MUTOS binary (listing address ...) */`; Code Englisch, ASCII.
* Messen vor Behaupten: "Rest ist nur Daten" erst nach `fnvergleich.py fdiff`/Bytevergleich.
* Doku je AP `doc/userspace/wk_<ap>.md` (Deutsch, gemessen/Annahme); diese Datei und `README.md` aktualisiert nur die Hauptsitzung.
* Bericht: Stand (Befehle/Byte gleich), Herkunft je Datei, Regeln/Varianten, Commits, offene Punkte, naechster Schritt.

## 5. Stand

| AP | Stand |
|----|-------|
| A0 | **erledigt** 2026-12-09 (`wk_a0.md`, Merge us-adb-a0): `--check adb` OK (0 Ueberlappungen), 93 Funktionen, 85 V7-nah, 8 eigen (alle in `opset`); Module in V7-Linkreihenfolge; Datengliederung |
| A1 | **erledigt** 2026-12-09 (`wk_a1.md`, Merge us-adb-a1): V7-Geruest baut und bindet (`bau adb`, text 17984/data 2262/bss 3092, opset Platzhalter); 64 von 85 Funktionen befehlsgleich, 4716/5025 Befehle ohne opset (93,9 %); `--xcc` bindet nicht (kein `libc_alt` fuer adb) -> neues AP **A1b**; 4 statt 2 Gastbauten (Eigenfehler `defs.h`, fehlende xcc-Binaries im Worktree) |
| A2 | **erledigt** 2026-12-09 (`wk_a2.md`, Merge us-adb-a2): ptrace (Ruf 26, kein I-Raum), BPT 7C06, a.out-Magics E807/E811/E805, Registerlage im u-Block, Klick 256, Kernbildaufbau belegt; 73 von 85 Funktionen G, 4837/5025 Befehle ohne opset (96,3 %); `runpcs`, `setup`, `findfn` ganz G; 2 Gastbauten |
| A1b | **erledigt** 2026-12-09 (`wk_a1b.md`, Merge us-adb-a1b): `libc_alt` fuer adb (22 Glieder, libc-Bereich bis auf Relokationen gleich), `bau adb --xcc --libc alt` bindet (text 18034); Original mit c2 OHNE Regeln gebaut (`C2_AUS["adb"]` = alle); xcc-Stand = A2-Stand 73/85; `fnvergleich tabelle` bereinigt falsche Einspruenge |
| A3 | **erledigt** 2026-12-09 (`wk_a3.md`, Merge us-adb-a3): alle 85 Funktionen ausserhalb opset befehlsgleich (5025/5025), Relokationstest: jedes abweichende Wort nur Verschiebung durch fehlendes opset; unox braucht R130 (c2xc0 `-Xb`, nur format.c); bss-Rest 22 B = opset-Variablen (6F5A..6F65, Puffer 7834); neue Datenworte `hexpfx` 67EC, `findflg` 5406 |
| A4 | **erledigt** 2026-12-09 (`wk_a4.md`, Merge us-adb-a4): data 6264 und bss 3116 = Original; Datenwoerter gleich bis auf Zeiger (Delta 0B8A = fehlender opset-Code) und Schalttabellen; opset sind ZWEI Module (`opset.c`: Tabellen + printins, `opset2.c`: Operandtabelle, Systemrufnamen, 7 Hilfsfunktionen); Befehlstabelle 137 Eintraege; 1 Gastbau |
| A5 | **erledigt** 2026-12-09 (`wk_a5.md`, Merge us-adb-a5): alle 8 opset-Funktionen befehlsgleich; **adb mit xcc BYTEGLEICH** (`vergleich adb --ist neu_x`: 27754/27754, `cmp` gegen `adb.orig` gleich); `op_len` ist Groessencode; 3 Gastbauten |
| A6 | entfaellt: `print`, `runpcs`, `setup`, `format` waren V7-nah und sind in A2/A3 erledigt |
| A7 | **erledigt** 2026-12-09 (Hauptsitzung): frischer Bau auf main nach `holen adb` (sha1 a9c3657b...), `bau adb --xcc --libc alt` 658 s, `vergleich adb --ist neu_x`: 27754/27754 BYTE-IDENTICAL; adb in `XCC_GLEICH` -> **55 von 55** |
