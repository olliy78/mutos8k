# W10am: cpp mit `xcc` fast bytegleich (c2x-Gruppe `C2X_CPP`, Buchstabe `P`, Variante `c2xcpp`)

Stand 2026-11-29.  Plan 52, W10.  Vorgaenger: `wk_w10al2.md` (Variante als eigenes Modul), `wk_w10ak2.md` (R4-Fenster), `wk_w2.md` (R101-R112 im Hostmodell).  Branch `us-wk-w10am`.

**Ergebnis (gemessen): `bau cpp --xcc --libc alt` von 53 auf 1 Differenzblock der Eigencode-Auswertung (Text 13198 statt 13202 B, vorher 13050; 3322 von 3323 Befehlen
gleich, vorher 3195).  Die Auswertung `vergleich` blendet `xorb rhN,rhN` aus ("c2 model"); die Befehlsfolge-Gegenprobe (`difflib` ueber Original- und Bauliste) zeigt darueber
hinaus fuenf Reststellen (vier `xorb`, ein `cp @r2`), s. Abschnitt Reste.  Nicht bytegleich, aber der Rest ist auf vier Muster eingegrenzt.**
Drei Dinge haben die Bloecke erklaert: (1) die Modellregeln R101-R109, R111, R112 laufen jetzt knotenweise in c2x, R102 **vor** dem Optimierer; (2) eine Quellabweichung
(`putc('\n',fout)` in `dodef`, V7-Text) -- 3 Bloecke Schleifenlage; (3) R2 ist fuer cpp aus (Modell: `xorb`-Zaehlung 142 = Original).

## Analyse (Host, vor dem Bau)
Modell `c2_cpp_s` auf `mutos8000/userspace/c2/work/gegen/cpp/{cpp,cpy}.s` (Ausgabe des ausgelieferten c2): 44 Stellen in cpp.s (R101 13x, R102 24x, R103, R104 3x, R105-R107, R110-R112 je 1x) und 5 in
cpy.s (R107, R108 2x, R109); das ist, was c2x ohne die Gruppe nicht kann.  Zuordnung der 53 Bloecke des Ausgangsberichts (`vergleich cpp --ist neu_x`), Adressen im Originalabbild:

| Muster (Original gegen c2x ohne Gruppe) | Regel | Bloecke (Adresse) | Status |
|---|---|---|---|
| `ld r2,rV ; ld M1,r2 ; ld M2,r2` statt `ld M1,rV ; ld M2,rV` (`outp = inp = p`) | R101 | 0128, 05FE, 0888, 0A3A, 0ADC, 1332, 1392, 1810, 190C, 194C, 1994, 1414 | behoben |
| Bytekonstante ueber Register, `ldk/ld r3,#k ; ldb @r2,rl3` (24 Stellen), auch `ld r2,#k ; ldb B+C,rl2` | R102 | 0480, 04C4, 04EE, 04FA, 0576, 05B0, 05DA, 0FEE, 10BE, 1196, 1340, 1418, 1448, 1464, 146C, 15CE, 19D2, 1A38, 1A64, 1B08 | behoben |
| gemeinsamer Schwanz `ldb @r2,rl3` (comjump), davon `jr ge` statt `jp ge` | R102 frueh | 027C, 0298, 05E8 (0194 `JR GE`) | behoben durch R102 **vor** dem Optimierer |
| `inc rV ; ldk/ld rT,#k ; ldb @r2,rlT` mit neu geladenem `r2` | R104 | 04E6, 05D2 | behoben |
| `add r2,r3` -> `add r2,r2` (Schalter auf Zeichen) | R103 | 0328 | behoben |
| `cp r2,X` statt `cp rV,X` | R105 | 0710 | behoben |
| `test r2` statt `test rV` | R106 / R112 | 1608, 1EBE | behoben |
| `ld r2,r0` (Wert aus r0), `ld r0,r2` bei Rahmenvariable | R107 | 0194, 24EE, 24F8 | behoben |
| `ld r3,r4 ; sub r2,r3` | R108 | 249A, 24B8 | behoben |
| `ld r2,r9` statt `r13` | R109 | 24A6 | behoben |
| `ld r3,r10` (Hash) | R111 | 15A8 | behoben |
| Schleifenlage `JR L ; LDB RL2,1(R13) ; ... ; JR NZ,L` und `XORB RH2,RH2` in `dodef` | Quelle | 0F06, 0F6E, 0F84 | behoben: im Original steht in `dodef` `{putc('\n',fout); continue;}` ("disgusting trick for newlines"), die Quelle hatte nur `continue` |
| `cpb rl0,..` statt `cpb rl3,..` (strdex) | **R113 neu** | 1A14 | behoben (1 Stelle) |
| `test r2` vor `jp eq` (ed-Regel R85, hier mit `jp`) | **R114 neu** | 17A2 | behoben (1 Stelle) |
| `ld r2,_pbeg` nach der Speicherung, vor `add r2,#k` | **R115 neu** | 1F0A | behoben (1 Stelle) |

Die Zuordnung der R101-/R102-Bloecke zu einzelnen Adressen ist aus dem Muster des Berichts abgelesen (*Annahme* bei den wenigen Bloecken, in denen eine Adresse zwei Regeln beruehrt, z. B. 04E6).
R110 (`jr L81` -> `jp L81` an einer Stelle von `cotoken`) gehoert **nicht** zu c2x: dort entscheidet die Lage (R102 frueh): gemessen im echten Bau gleich dem Original.  Das Modell macht den
Sprung weiter, `xpush` (s. u.) laesst ihn aus.

## Quellform
`mutos8000/userspace/cpp/cpp.c` `dodef`: `if (*pin=='\\' && pin[1]=='\n') {putc('\n',fout); continue;}	/* disgusting trick for newlines */` (V7-Text; die Rekonstruktion hatte `continue` ohne `putc`).
Beleg: die Befehlsfolge des Originals (`ldb rl2,1(r13) ; xorb ; cp r2,#%A ; jr nz ; ... call _flsbuf`).  Messung: `bau cpp --xcc` 53 -> 6 Bloecke (R102 frueh) -> 4 (Quelle, R113-R115-Stand
noch nicht gebaut) -> Text 13158 -> 13198 mit R113-R115 und R2 aus.  Der Normalbau (`--c2emu`) ist damit **nicht schlechter** (s. Abnahme).
Die Quelle hat jetzt nur noch die drei in `wk_w2.md` genannten Abweichungen.

## Aenderungen
1. `mutos8000/userspace/c2/c2x_cpp/c23.c` (neu, eigenes Modul nur in `c2xcpp`; Grund wie bei `c22.c`: `c20.c` hat keinen Platz in der Symboltabelle von `as`): `xqpass()` = knotenweise Fassung von `c2_cpp_s`
   (R101-R109, R111-R115, gleiche Bedingungen und Reihenfolge), `xqpre()` = R102 auf der **Eingabe** jeder Funktion (`ldb DST,#k` wird zu `ldk/ld rT,#k ; ldb DST,rlT`, T = 3 bei `r2` im Ziel, sonst 2),
   so dass `comjump`, `shortjmp` und `codemove` den Zustand des alten c2 sehen; die Gruppe `xqpass` macht R102 danach nur noch fuer die Doppelladung (Doppelte werden weggelassen, wie im Modell).
   Kurze Funktionen (eine je Regel, `jr` reicht 254 B), keine neuen `alloc`-Folgen ausser `copy()` des neuen Operandentexts und `xins()`.
2. `c20.c`: Buchstabe `P` in `xparse` (setzt `XRCP` in `xfl3`, nur mit `C2X_CPP`), Aufruf `xqpre()` hinter `input()`, `xqpass()` hinter `xedpass()`; `c2.h`: `XRCP 0x8`.  Alles unter `#ifdef C2X_CPP`.
3. `c2gegen.py`: `VARIANTEN["c2xcpp"] = (C2X, C2X_CPP)`, `GRUPPENBUCHSTABEN["C2X_CPP"] = "P"`, `PROGRAMM_VARIANTE["cpp"] = "c2xcpp"`, `FLAGBUCHSTABE["R101"] = "P"`; `var()` kopiert `c2x_cpp/c23.c` als `c23.c`
   (nur dort); `xpush` wendet fuer cpp `c2_cpp_s(.., r110=False)` an.  `xcc.REGELN` + `R101`, `pipeline.C2_NUR_CPP = {R101}` (fuer jedes andere Programm aus).
   **`C2_AUS["cpp"] = {R42, R2}`**: R2 (spaete Loeschung eines toten `xorb`) ist fuer cpp aus; gemessen: `xorb`-Zaehlung im Eigencode des Originals 142 = Modell ohne R2 (mit R2: 125).
4. `uspace.c2_cpp_s(s, r110=True)`: neue Regeln **R113** (`ldb rl0,rlN ; cpb rlN,X` -> `cpb rl0,X`), **R114** (`and rX,#k ; ld rN,rX ; ld MEM,rN ; jr|jp eq|ne` -> `test rN` davor), **R115**
   (`ld r2,#ADDR ; ld _M,r2 ; add r2,#k` -> `ld r2,_M` hinter dem Speichern).  Je 1 Stelle (cpp), also schwache Belege wie bei R80-R91.  Die Regeln stehen ohne eigenen Buchstaben unter `P`.
5. Kein `xdeny` fuer `P` in den anderen Varianten (wie bei `E`, `wk_w10al2.md` Aenderung 4); Schutz auf dem Host (`pipeline.xcc_einstellung`).
6. Host-Tests: `tests/test_c2x_cpp.py` (+ `tests/c2x_cpp_harness.c`): der **echte** C-Text von `xqpass` aus `c23.c`, mit gcc gegen eine Knotenliste uebersetzt, ergibt auf `cpp.s`/`cpy.s` den Text des Modells `c2_cpp_s`
   (ausser der einen R110-Stelle).  `xqpre` ist host-seitig nicht testbar (haengt am Optimierer, nur im Gast).  `tests/test_c2x_varianten.py` kennt `P`.

## Messung
Bild = Text + Daten + BSS aus dem a.out-Kopf (Byte):
| Variante | Text | Daten | BSS | Bild |
|---|---|---|---|---|
| c2x (Grund, unveraendert) | 21056 | 2136 | 2268 | 25460 |
| c2xld / c2xcc / c2xc0 / c2xcv / c2xall / c2xed (unveraendert) | -- | -- | -- | 25942 / 26282 / 25652 / 26590 / 26956 / 30340 |
| **c2xcpp** (neu) | 25838 | 2422 | 2316 | **30576** |
`c2xcpp` ist 5116 B groesser als die Grundvariante (Gruppe + 26 Funktionen), Datei 28276 B.  Die Binaries der uebrigen Varianten wurden **nicht neu gebaut**: `c2gegen.py tokcheck` OK
(c20.c f52f21b0..., c21.c b23c00a0...: Tokenstrom ohne Schalter unveraendert), die Aenderungen stehen unter `#ifdef C2X_CPP`.

## Abnahme (gemessen)
* `bau cpp --xcc --libc alt` + `vergleich cpp --ist neu_x`: **vorher** (c2x Grundvariante, `-XpcmzkwWs73tr56eandgoquv`) Text 13050 statt 13202 B, 1264 von 16366 B gleich, 3195 von 3323 Befehlen, **53 Bloecke**;
  **nachher** (`c2xcpp`, `-XpcmkwWs73tr56eandgoquvP`, ohne `z`) Text **13198**, 5193 von 16366 B gleich (erste Abweichung 0021, danach verschoben), **3322 von 3323 Befehlen, 1 Block**
  (`~0F84 delete XORB RH2,RH2`, in Wirklichkeit die `xorb`-Stellen der Resttabelle); Zwischenstaende: nur Gruppe 10 Bloecke (Text 13106), + R102 frueh 6 (13100), + Quelle 4 (13158), + R113-R115, R2 aus: 1 (13198).
* Normalbau `bau cpp --c2emu --libc alt` (Hostmodell, Quelle mit `putc`, R2 aus, R113-R115): Text 13210 (vorher 13112), 3298 von 3323 Befehlen (vorher 3268), **8 Bloecke (vorher 13)** -- nicht schlechter (ein zusaetzlicher Gastbau, nicht im Budget der Auftragsliste).
* Bild `c2xcpp`: 30576 B (Text 25838, Daten 2422, BSS 2316); die uebrigen Varianten unveraendert (Tabelle Messung).  `tokcheck` OK.
* 65-Module-Lauf (`c2gegen lauf ... --kurz --s0 --auto --null`, c2xall fuer alle ausser convert = c2xcv, ed = c2xed, cpp = c2xcpp; 4 Teilaufrufe, 55 min): **ohne Schalter 65/65 SAME**; `xpush --extra R3,R33,R39`:
  **62/65**, abweichend c21 (spaete `xorb`-Einfuegung), ed (Modell ohne R80-R91, wie in W10al2) und cpp (Zeile 259: das Modell hat `jp ge L34`, c2x `jr ge L34` -- c2x sieht R102 frueh, das Modell erst hinterher; der echte Bau mit `jr` stimmt
  mit dem Original, Befund 0194).  Das Ziel 63/65 ist nicht erreicht: cpp ist das Modell einer Reihenfolge, die c2x jetzt umgekehrt hat; `cpy` ist EQUAL.
* `xccalle`: **cpp ist nicht G** (Resttabelle) und steht deshalb **nicht** in `XCC_GLEICH`.  Stichprobe `xccalle --nur echo,passwd,ed,ld,cc,c0,convert,tar` (c2x, c2xed, c2xld, c2xcc, c2xc0, c2xcv, c2x je Programm):
  **8 von 8 BYTE-IDENTICAL** (echo 2152, passwd 9124, ed 11456, ld 10710, cc 6520, c0 26810, convert 4586, tar 16984), 2 h-Gesamtlauf nicht wiederholt: kein Binary der Grundvarianten wurde veraendert (Tokenstrom gleich).
* `pytest -q -m "not gast"`: 217 gruen, 1 rot (`test_bau_alle_kennt_genau_die_fertigen_disketten`: Worktree ohne `mutos8000/disks/gebaut`, Umgebung), 4 uebersprungen.

## Reste (gemessen an der Befehlsfolge, nicht von `vergleich` gezaehlt)
Gegenprobe: `difflib` ueber normalisierte Befehlsfolgen von Original (`mutos8000/userspace/cpp/work/cpp_v.lst`) und Bau (`work/bau/neu_x_a/neu_x.lst`; Adressen/Marken ausgeblendet).  Eigencode:
| Stelle (Original) | Muster | Vermutung (*Annahme*) |
|---|---|---|
| 0E8E, 0FB4 | `xorb ; cp r2,#k ; jr z L ; [test M ; jr z L ;] xorb rh2,rh2 ; add r2,#_toktyp` -- im Original steht der zweite `xorb`, c2x laesst ihn weg | R3/R10/R32 (`hzkeep`, c21.c) verlangen ein `cp` unmittelbar vor dem `jr cc`; hier steht ein `test` (0FB4) bzw. eine Kette (0E8E).  Eine Stelle fuer eine cpp-Regel R116 (Wiedereinfuegen des `xorb` nach `jr cc` vor `add rN`) oder eine Erweiterung von `hzkeep` (Grundvariante -> Neubau aller Varianten) |
| 16CE | `ldb rl2,M ; xorb rh2,rh2 ; ldb @r11,rl2 ; ldb rl2,N ; xorb rh2,rh2 ; ldb @r12,rl2` -- der zweite `xorb` fehlt im Bau | wie R7-Familie: Original loescht ein bereits bekanntes `rh2` nicht |
| 2094 | `xorb rh3,rh3 ; cp r3,#k ; jr c L ; xorb rh3,rh3 ; cp r3,#k ; jr nz L` | R32-Muster (verkettete Zeichenbereichspruefung), das Modell zaehlt hier 0 Stellen |
| 249E | Original `ld r0,@r2 ; cp r0,#k`, Bau `cp @r2,#k` (cpy.c, yyparse) | R4 (`cp MEM,#k`) fuer die Form `@rN`; 1 Stelle |
Das sind vier `xorb` (8 B) und ein `cp` (2 B); dazu kommt ein Unterschied von 3 Worten in der letzten Sprungtabelle (Original 12, Bau 15 Worte bei 26C4; *nicht untersucht*) und die 3 Bloecke des
`libc`-Teils (unveraendert aus `libc_alt`, 4 vor und 3 nach dem Lauf, kein c2x-Befund).

## Budget
c2x-Baeue: 3 (c2xcpp v1: nur `xqpass`; v2: + `xqpre`; v3: + R113-R115), alle ohne Fehlschlag (kein Symboltabellenueberlauf, kein `jr`-Fehler).  `cpp --xcc`: 5 (Ausgang 53 Bloecke; v1 10; v2 6; + Quelle 4; Endstand 1).  Ein
Einzel-`lauf cpp` (2 Module, 1 Minute) zur Textdiagnose zusaetzlich; Gesamtlauf 65 Module 1; `xccalle` 1 (Stichprobe 8 Programme statt 41, s. Abnahme); Normalbau cpp 1 zusaetzlich.

## Offen
* Die vier `xorb`-Stellen und `cp @r2` (Tabelle oben): cpp-Regeln R116-R119 oder Aenderung der Grundvariante; erst dann kann cpp in `XCC_GLEICH`.
* Die Tabelle bei 26C4 (3 Worte mehr im Bau): Quelle (`yylex.c`/`cpy.c`) oder c1 pruefen.
* `xpush cpp` zeigt Unterschiede zum Hostmodell, weil R102 jetzt vor dem Optimierer arbeitet (Modell: dahinter); der echte Bau stimmt besser mit dem Original als das Modell.
* R101-R115 sind Modellregeln mit 1-24 Stellen je Regel; R113-R115 haben je eine Stelle.
