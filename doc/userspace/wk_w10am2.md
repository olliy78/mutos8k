# W10am2: cpp mit `xcc` BYTEGLEICH, c21 im Einfuegepass (`c2xcpp`, neue Variante `c2xhz`)

Stand 2026-11-29.  Plan 52, W10.  Vorgaenger: `wk_w10am.md` (5 Reststellen), `wk_w10ag.md` (c21: spaete `xorb`-Einfuegung).  Branch `us-wk-w10am2`.

**Ergebnis (gemessen):**
* **`bau cpp --xcc --libc alt` ist BYTEGLEICH**: 16366 von 16366 B (Text 13202 = Original; vorher 13198, 5193 B gleich).  cpp steht jetzt in `XCC_GLEICH` (42 Programme).
* **c21 (Modul von c2) ist gegen das Hostmodell gleich** (`xpush`, 3 Zeilen `-xorb` behoben); `xpush` insgesamt **63/65** (vorher 62/65).  Offen: `cpp.cpp` (Modell-Reihenfolge R102) und `ed.ed` (wie in W10al2).
* **Die cpp-`xorb`-Stellen und c21 haben NICHT denselben Mechanismus** (Abschnitt Befund); deshalb zwei getrennte Loesungen, **beide ohne Aenderung der Grundvariante** `c2x` -- kein Neubau der uebrigen Varianten, kein voller `xccalle` noetig (Begruendung unten).

## Befund (gemessen)

Messweg: statt jedes Mal cpp im Gast zu bauen (3-4 min) wurde die Befehlsfolge von `cpp.sn`/`cpy.sn` (Ausgabe von c2x, `c2gegen lauf cpp --kurz --s0 --auto`, ca. 1 min) mit der
Befehlsfolge des Originals (`mutos8000/userspace/cpp/cpp.lst`, Mnemonics ueber `difflib`) verglichen -- das ist die Gegenprobe aus `wk_w10am.md` ohne Bau, und sie lieferte die Reste
vollstaendig (vier `xorb` + eine Zeile `cp`, danach null Stellen ausser den bekannten Layout-Stellen der Schleifenlage).

### cpp: der alte c2 loescht kein `xorb` hinter einer Byteladung
* c1-Ausgabe von cpp + cpy hat **143** `xorb rhN,rhN`; das Original (Eigencode, 0000-26CC) hat **142**; c2x vorher **138**, nachher **142**.  Der alte c2, mit dem cpp entstand, hat also fast **gar keine** Loeschung eines `xorb` durch
  "hohe Haelfte bekannt Null" -- das ausgelieferte c2 loescht hinter `ldb rlN,..` (Zweig `rsz[r]=='l' && rsz[RT1]=='h' && cregs[r]=="#0"` in `rmove`), und die R3/R7/R10/R32-Schalter (`hzkeep`) holen davon nur die Faelle zurueck, in denen das `xorb`
  vor `cp`/`add`/`jr` steht.  Die vier Reststellen sind **vier Spielarten derselben Ursache**:
  * 0E8E, 2094: drittes Glied einer Vergleichskette (`hzkeep` schliesst es aus, Bedingung `q->back->back->back != CBR`), 0FB4: ein `test M ; jr z` zwischen `jr` und `add`, 16CE: `ldb rl2,M ; xorb ; ldb @r11,rl2 ; ldb rl2,N ; xorb` ohne jeden Sprung.
  Ein Muster in `hzkeep` haette alle vier getrennt abdecken muessen; die Ursache ist einfacher.
* Die Dubletten-`ldb` (`ldb rl2,@r13` wiederholt) loescht der alte c2 weiterhin, nur das folgende `xorb` bleibt -- das gilt in der c1-Ausgabe (`cpp.s0`) fuer alle vier Stellen.

### c21: anderer Mechanismus (Einfuegung erst nach der Sprungoptimierung)
* Die drei Stellen (Modell Zeilen 1457, 1920, 3340): in der c1-Ausgabe steht **kein** `xorb` hinter dem `jr cc` (`ldb rl2,1(r12) ; xorb ; jp L180`, `L180: cp r2,#8 ; jp ugt ; add r2,r2`).  Das Muster
  `xorb ; cp ; jr cc ; add|jr` entsteht erst, wenn die Sprungoptimierung den Block in den Sprung kopiert; `hzkeep` entscheidet im `rmove`, davor.  Das ist der R3/R10-Fall des Hostmodells (Text nach dem
  Optimierer) und nicht der von cpp.  Gemeinsame Loesung nicht moeglich: der Spaetpass kann 16CE (kein `jr`) und 0FB4 (`test` dazwischen) nicht, der `ldb`-Zweig kann die c21-Stellen nicht (dort fehlt das `xorb` in der Eingabe).

## Aenderungen
1. **cpp, `c21.c` `rmove` (`#ifdef C2X_CPP`, nur Flag `P`/`XRCP`)**: der Zweig "`xorb` hinter Byteladung bei bekannter hoher Haelfte -> loeschen" entfaellt.  Eine Bedingung, vier Stellen.  `/* Differs from V7 ... */`, Herkunft: rekonstruiert aus dem cpp-Binary.
   Nur c2xcpp betroffen; die uebrigen Varianten sind token- und binaergleich (`tokcheck` OK: `c20.c f52f21b0...`, `c21.c b23c00a0...`).
2. **cpp, `c2x_cpp/c23.c` `xq116` = R116**: `add r2,#_ARRAY ; cp @r2,#k` -> `add r2,#_ARRAY ; ld r0,@r2 ; cp r0,#k` (cpy.c `yyparse`, `yychk[yyact[yyn]] == YYERRCODE`, 249E; 1 Stelle).  R4 laesst `cp @rN,#k` sonst
   stehen (adb 50AC, tar 3250 im Original), die Stelle ist also eine Einzelregel (Evidenz 1) wie R113-R115.  Modell `uspace.c2_cpp_s` R116 mit gleicher Bedingung, `tests/test_c2x_cpp.py` bleibt gleich (Host: c23.c gegen Modell).
3. **cpp, Quelle `cpy.y`/`cpy.c`: unaere `-`, `!`, `~` lesen `$2` (`yypvt[-0]`) wie System III** (V7 und unsere Rekonstruktion hatten `$1`, den Operator-Token -- Fehler in V7; Herkunftsbefund, korrigiert in der Hauptsitzung).  Beleg: 26AC-26C4, das Original laedt `ld r2,@r13` (Stack-Spitze), der Bau `ld r2,-2(r13)` (4 B statt 2 B): drei Cases, 3 Worte -- das war die
   "Sprungtabelle mit 3 Worten mehr" aus `wk_w10am.md`; es war **Code** (vom Disassembler als `DW` gelistet, daher von `vergleich` nicht gezaehlt), keine Tabelle.  Die Korrektur bringt die Quelle an den V7-Text zurueck (keine neue Abweichung); `$1` war in der Rekonstruktion ein Uebertragungsfehler (*Annahme*: der Wert von `'-'` bzw. `'!'` ist nie der gewollte).
4. **c21, neue Variante `c2xhz`** (`C2X_HZ`, kein Buchstabe, eigenes Modul `mutos8000/userspace/c2/c2x_hz/c24.c`, `hzins()`): Spaetpass hinter `hzpass`, nur mit den vorhandenen Buchstaben `3`/`t`/`r`: `xorb rhN ; cp rN,.. ; jr cc L ; add rN | cp rN | jr M` bekommt das zweite `xorb` hinter dem `jr cc`,
   wenn es nicht schon da ist (Bedingungen wie `hzkeep`, nur die kurzen Formen `jr cc`/`jr M`, das Hostmodell kennt kein `jp`).  `c2gegen.py`: `VARIANTEN["c2xhz"]`, `PROGRAMM_VARIANTE["c2"]`, `var()` kopiert `c24.c`.  Der erste Versuch, `hzins` in `c21.c` zu legen,
   scheiterte mit **`symbol table overflow`** von `as` (c21.o ist ausgereizt, wie c20.o), daher das eigene Modul (wie `c22.c`/`c23.c`).
5. Modell/Werkzeuge: `uspace.c2_cpp_hz` = R117 (drittes Kettenglied behaelt das `xorb`, nur fuer `xpush`, damit `cpy` gleich bleibt); `pipeline.XCC_GLEICH` + `cpp`; Tests (`test_c2x_varianten.py`: Marke `hzins()`, `test_userspace_pipeline.py`: 42 Programme).

### Warum nicht in die Grundvariante (bewusste Wahl)
`hzins` wirkt nur auf c21 (die drei Stellen); die Grundvariante `c2x` (as, 20 Programme) bekaeme +336 B Bild, as_code liegt an der 64-KB-Grenze (F5) -- ein Risiko ohne Nutzen fuer irgendein xcc-Programm.  Die cpp-Aenderung steht nur in `c2xcpp`.
Damit bleiben `c2x c2xld c2xcc c2xc0 c2xcv c2xall c2xed` **unveraendert** (Quelle token- und binaergleich, nicht neu gebaut); das ist der Grund, warum kein Neubau aller acht Varianten und kein voller `xccalle` gebraucht wurde (Stichprobe je Variante s. Abnahme).

## Messung
Bild = Text + Daten + BSS aus dem a.out-Kopf (Byte):
| Variante | Text | Daten | BSS | Bild |
|---|---|---|---|---|
| c2x (Grund), c2xld, c2xcc, c2xc0, c2xcv, c2xall, c2xed | unveraendert | | | 25460 / 25942 / 26282 / 25652 / 26590 / 26956 / 30340 |
| **c2xcpp** (geaendert) | 26008 | 2446 | 2316 | **30770** (vorher 30576, +194) |
| **c2xhz** (neu) | 21392 | 2136 | 2268 | **25796** (Grundvariante + 336) |

## Abnahme (gemessen)
* `bau cpp --xcc --libc alt` + `vergleich cpp --ist neu_x`: **16366 von 16366 B gleich, BYTE-IDENTICAL** (header: text 13202, data 3164, bss 17780, wie das Original); Bau 199 s.
* 65-Module-Lauf (`c2gegen lauf ... --kurz --s0 --auto --null --regeln <xcc.REGELN> --extra R3,R33,R39`; c2xall fuer alle ausser convert = c2xcv, ed = c2xed, cpp = c2xcpp, c2 = c2xhz; 5 Teilaufrufe, 37 min):
  **ohne Schalter 65/65 SAME** (gleich dem ausgelieferten c2); `xpush`: **63/65** gleich; abweichend `cpp.cpp` (Zeile 259, Schleifenlage: das Modell wendet R102 hinter, c2x vor der Sprungoptimierung an, wie in `wk_w10am.md`) und `ed.ed` (nur mit `--spezial` gleich, W10al2).
  c20 und c21 EQUAL, `cpp.cpy` EQUAL (R117).
* `c2gegen.py tokcheck`: OK (`c20.c f52f21b02fdae2ae42eddeec87e3387e`, `c21.c b23c00a08787ab9eab630537f28f479d`).
* `pytest -q -m "not gast"`: 217 gruen, 1 rot (`test_bau_alle_kennt_genau_die_fertigen_disketten`: Worktree ohne `mutos8000/disks/gebaut`, Umgebung), 4 uebersprungen.
* Stichprobe je Variante (`pipeline.py xccalle --nur echo,passwd,ed,ld,cc,c0,convert,tar`; c2x, c2x, c2xed, c2xld, c2xcc, c2xc0, c2xcv, c2x): **8 von 8 BYTE-IDENTICAL** (echo 2152, passwd 9124, ed 11456, ld 10710, cc 6520, c0 26810, convert 4586, tar 16984).  Voller `xccalle` (41/42) nicht wiederholt: keine Grundvariante geaendert.

## Budget
c2x-Baeue 5 (c2xcpp mit `ldb`-Zweig; c2xcpp + R116; c2xhz mit `hzins` in c21.c = **Fehlschlag** `symbol table overflow`; c2xhz in `c24.c` zu weit gefasst (auch `jp`, `jr`-Form im Modell nicht) = Befund `xpush` 2 Zeilen; c2xhz endgueltig); `cpp --xcc` 2 (Ausgang, Endstand);
65-Module-Lauf 1; Einzelaufrufe `c2gegen lauf cpp` 3 und `lauf c2` 3 (je 1-2 min); `xccalle` Stichprobe 8 Programme statt 41.

## Offen
* `xpush cpp.cpp` zeigt Unterschiede zum Hostmodell (Reihenfolge R102, bekannt); `ed.ed` nur mit `--spezial`.
* R116 und der `ldb`-Zweig (cpp) sind Einzelregeln mit 1 bzw. 4 Stellen; der `ldb`-Zweig ist eine einzige Bedingung ("kein `xorb`-Loeschen hinter Byteladung") und wahrscheinlich die eigentliche Eigenschaft des alten cpp-c2 (Annahme, am Bau von cpp bestaetigt).
* `c2xhz` wird nur fuer das Modul c21 gebraucht; c2 selbst mit xcc zu bauen war nicht Auftrag.
