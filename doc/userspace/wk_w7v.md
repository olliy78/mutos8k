# W7v: `as` Richtung xcc-bytegleich -- Zwischenstand (Plan 52 Abschnitt 5c Punkt 2)

Stand 2026-12-07, Branch `us-wk-w7v` (nicht gemergt).  Vorgaenger: `wk_w7a.md`-`wk_w7u.md`, `wk_w10ac.md`.  Alles *gemessen*, soweit nicht als *Annahme* markiert.

## Stand
| | Beginn | jetzt | Original |
|---|---|---|---|
| Befehle gleich | 4140 | 4216 | 5891 |
| Differenzbloecke | 725 | 709 | 0 |
| text | 21596 | 21290 | 22092 |
| data | 13718 | 13708 | 13706 |
| bss | 17724 | 17724 | 17744 |

(text sinkt, weil die leeren yacc-Aktionen Code erzeugten, den das Original nicht hat.)

## Erledigt
* 79 leere Aktionen `{ /* action N */ }` aus `as.y` und `as_y.c` entfernt: `main` (0030) hat die Originalgroesse 2468 B.  `as_y.c` wurde von Hand angepasst, nicht neu mit Gast-yacc erzeugt
  (*ungeprueft*, ob yacc aus dem neuen `as.y` dieselbe Datei und dieselben Tabellen liefert).
* `cmp8`: Zuweisung an `d` als eigene Anweisung.  `mkopnd`: `switch (m)` statt `||`, fruehes `return` bei `g90de == 0`.  `labsym`: `switch (t)` statt zweier `if`.
* `mkpair`: `case`-Reihenfolge 1, 1024, 512; `o_val &= 0xFFFFL`.  Rest: ein `and r3,#%FFFF`, das das Original nicht hat (vier Quellformen probiert; *Annahme*: spaeter c2x-Regel).

## Offen, in dieser Reihenfolge
1. 0AA8 (Original 2184 B, gebaut 2204), 13C8 (Blocklage; 1476 wird nicht als eigene Funktion gezaehlt).
2. `encode` (1C0C): Original 4512 B, gebaut 3556 -- hier fehlt Code, nicht nur eine andere Form.
3. Funktionen ab 2DCC (`fnvergleich.py sizes as`), darunter 31EC (64 B), die im Bau fehlt.
4. Danach data +2 B, bss -20 B, libc-Teil.

## Arbeitsweg
    export K1520EMU=/home/olliy/projects/a5120emu
    USERSPACE_KEEPS=1 timeout -k 30 5400 python3 -I tools/userspace/pipeline.py bau as --xcc --libc alt     # ca. 8 min, im Hintergrund
    python3 -I tools/userspace/pipeline.py vergleich as --ist neu_x
    python3 -I tools/userspace/fnvergleich.py sizes as                     # abweichende Funktionsgroessen
    python3 -I tools/userspace/fnvergleich.py diff as 1AB6 1AC4            # Befehlsvergleich einer Funktion
    python3 -I tools/userspace/fnvergleich.py snip as <neues-Verzeichnis>  # Quellformen im Gast probieren, ca. 40 s
`work/bau/neu_x.keep.<modul>.s` enthaelt die erzeugten `.s` (Funktionsnamen an `~~name:`).  `DW`-Zeilen in der gebauten Liste sind Luecken der Disassemblerkarte, keine Codeabweichung.
