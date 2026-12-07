# W7w: `encode` von `as` befehlsgleich (Plan 52 Abschnitt 5c Punkt 2)

Stand 2026-12-07, Branch `us-wk-w7w` (von `us-wk-w7v`, nicht gemergt).  Vorgaenger `wk_w7v.md`.  Alles *gemessen*, soweit nicht als *Annahme* markiert.

## Befund: `encode` ist im Original nicht optimiert
* Original 1C0C..2DAC: ein einziges `JR` -- und das liegt schon in `setcon` (2DBC).  `encode` beginnt mit `JP L2DA4` (Prolog am Funktionsende),
  hat Sprung-auf-Sprung (`JP L1F22` / `L1F22: JP L29DA`), keine zusammengelegten Schwaenze: das ist reine c1-Ausgabe.  `setcon` dahinter ist optimiert.
* *Annahme* zur Ursache: der ausgelieferte c2 lief an `encode` aus dem Speicher ("C Optimizer: out of space", exit 1; schon unsere Rekonstruktion braucht
  mit c2 61K, `userspace/c2/c20.c`), und `cc` nahm dann die unoptimierte Ausgabe (`userspace/cc/cc.c`: `callsys(pass2)` fehlgeschlagen -> `assource = tmp5`).
  Da das fuer ein ganzes Modul gilt, steht `encode` allein in seinem Modul.
* Umsetzung: `as_code.c` enthaelt nur noch `cwp/rwp/cws/rws` und `encode` und traegt in `link.txt` die Marke `noopt`; `setcon` .. `fatal` stehen in
  der neuen Datei `as_emit.c` (normal mit `-O`/xcc).  Der c2x-Schalter `S` (W10z, nur fuer `as_code`) wird damit fuer `as` nicht mehr gebraucht; er bleibt drin.

## Quellformen in `encode` (unoptimiert sieht man jede Anweisung)
* erster `switch (cls = mn->mc_cls)`: das Original laedt die Klasse neu; letzter `case` (51/97) ohne `break`.
* Pass 0: `case 119` fehlte (Tabelle 69B4 reicht bis 119 -> 1E04); `case 11, 12, 22, 23, 51, 97, 98` stehen an `len1` selbst (Tabelleneintrag 1D8E), kein `goto`.
* innerer `switch` bei L1FC2: letzter `case` ohne `break`.
* Operand Typ 1: `lv &= 15;` (Schnipsel im Gast: nur diese Form laedt `lv` nach RR0; `lv = 15 & lv` und `lv = lv & 15` geben `and r2,_lv`).
* totes `error("no code")` nach dem letzten `break` (Original 2C48); Schleife am Ende `for (...; g90ca++, rwp++, cwp++)`; explizites `return;` am Ende.
* `"*ATDB"[g90d0]` ist im Original kein Literal: alle vier Stellen (`encode`, dreimal `asmdir`) lesen 68DC.  Neu `char segch[] = "*ATDB";` am Anfang
  von `as_misc.c` (Name *Annahme*; ob es `as_lex` abschliesst oder `as_misc` eroeffnet, ist am Abbild nicht zu unterscheiden).

## Messung (`bau as --xcc --libc alt`, 471 s; `vergleich as --ist neu_x`)
| | W7v | jetzt | Original |
|---|---|---|---|
| text | 21290 | 22246 | 22092 |
| data | 13708 | 13700 | 13706 |
| bss | 17724 | 17724 | 17744 |
| Byte an gleicher Stelle | -- | 6564 | 35798 |

`fnvergleich.py diff as 1C0C 1C1E` (nach `relist as 1C1E 2DBE`): keine Abweichung, 4512 = 4512 B.  Die Zahl "matching" von `vergleich` (4620/5891) ist fuer
`encode` zu niedrig: die erzeugte Karte des Baus findet die Bloecke hinter unbedingten Spruengen nicht (DW-Zeilen).  Dafuer neu `fnvergleich.py relist`.

## Offen
1. Funktion 31EC (64 B) fehlt im Bau; sie hat ein eigenes "*ATDB" (6BF8) und liest `errfile` (6BC8) -- erklaert data -6 B.
2. 0AA8 (+20 B), 13C8 (Blocklage), `mkpair` (`and r3,#%FFFF`), Funktionen ab 2DCC, bss -20 B, libc-Teil (`wk_w7v.md`).
