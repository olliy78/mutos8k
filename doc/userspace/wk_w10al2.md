# W10al2: ed mit `xcc` bytegleich (c2x-Gruppe `C2X_ED`, Buchstabe `E`, Variante `c2xed`)

Stand 2026-11-29.  Plan 52, W10.  Vorgaenger: `wk_w10al.md` (Teil 1), `wk_w10ak2.md` (ed-Befund).  Branch `us-wk-w10al2`.

**Ergebnis (gemessen): `bau ed --xcc --libc alt` ist BYTE-IDENTICAL (11456 von 11456 B, Text 11222, Befehle 3212 von 3212, 0 Differenzbloecke; vorher 35 Bloecke, Text 11178).
Alle 35 Bloecke sind erklaert und behoben: 29 durch die ed-Regeln R80-R89/R91 des Hostmodells (`uspace.c2_ed_s`), die jetzt knotenweise in c2x laufen, 6 sind Folgen der
44 B Textdifferenz (Adressen) und verschwinden mit ihr.  Die 40 bisher gleichen Programme: siehe Abschnitt Abnahme.**

## Analyse (Host, vor dem Bau)
Eingabe: `mutos8000/userspace/c2/work/gegen/ed/ed.s` (Ausgabe des ausgelieferten c2 auf dem c1-Text von ed), Modell `c2_emu_s(..., ed=True)` gegen `ed=False` (nur allgemeine Regeln = das,
was c2x ohne die neue Gruppe liefert).  Der Unterschied sind genau die Hunks von R80-R91; jeder der 35 Bloecke des Berichts (`vergleich ed --ist neu_x`, vor der Aenderung) gehoert dazu:

| Block (Adresse im Original) | Muster | Regel | Status |
|---|---|---|---|
| 020A, 06F6 | Schalter-Hash `ld r3,rX ; xor r2,r2 ; div ; ex` -> `ld r2,rX ; ld r3,r2 ; ...` (Registerkopie) | R82 (2 Stellen) | behoben (gemessen) |
| 0444, 0888 (zusammen mit R80) | `ld rA,rB ; cp rB,X` -> `cp rA,X` | R81 (2) | behoben |
| 068A, 0888, 0A90, 101C, 1188, 1CBE, 214C, 2150, 22BA, 22BE, 2476, 2490 | Original laedt aus dem Speicher (`LD R2,B+40E`, `LD R11,%0004(R14)`, `LDL RR6,%FFD6(R14)`), c2x nahm das Register | R80 (12) | behoben |
| 163E, 1E56, 1EA6, 1EF0 | `ld r3,r5 \| div rr4,#k ; add\|sub r2,r5` -> `... r2,r3` | R84 (4) | behoben |
| 17B0 | `and ; ld rN,rX ; ld MEM,rN ; jr eq` -> `test rN` vor dem Sprung (geloeschtes `TEST R2`) | R85 (1) | behoben |
| 17E2 | `cp rN,MEM` waehrend r0 MEM haelt -> `cp rN,r0` | R86 (1) | behoben |
| 18E2+18EC, 247E+248C | `div ; ld MEM,r3` -> `ld r2,r3 ; ld MEM,r2`, naechstes Lesen von r3 laedt neu (je 2 Bloecke) | R87 (2 Stellen) | behoben |
| 1CF2, 1FD4 | `ldb rl2,X ; [xorb] ; ld rV,r2` (V = r8..r13) -> ueber r0 mit `xorb rh0` | R88 (2) | behoben |
| 1BE8 | `ldb rlN,X ; inc rN ; ldb Y,rlN`: `xorb rhN` bleibt (geloeschtes `XORB RH2,RH2`) | R89 (1) | behoben |
| 064E | `JP Z` statt `JR Z` (EOF-Fall von `commands()`) | R91 (1) | behoben |
| 123A, 124E, 12E0, 12E6 (je `PUSH @R15,#addr`), 15EA, 1EE4 (`OUT`-Fehldeutung der Karte) | Adressen, Folge der 44 B Textdifferenz | -- | verschwinden mit R80-R91 |
| main(), Schleife `while (..) switch` | Test oben statt gedreht (R90) | x4cnt (W10ak2) | im Bau schon richtig (kein Block in den 35) |

Quellform (V7-Text in `mutos8000/userspace/ed/`): nicht untersucht ueber das hinaus, was `doc/userspace/cmd_s3b6.md` festhielt (3 Quellabweichungen, schon in der Quelle).  Annahme: R80-R91 sind Modell
des alten c2 mit schwachen Belegen (1-2 Stellen je Regel), keine Quellform erklaert sie; ein Quelltest haette je einen 8-Minuten-Gastbau gekostet.  Offen, falls man die Regeln loswerden will.

## Aenderungen
1. `mutos8000/userspace/c2/c2x_ed/c22.c` (neu, **eigenes Modul**, nur in der Variante `c2xed`): `xedpass()` = knotenweise Fassung von `c2_ed_s` (R80-R89, R91; gleiche Bedingungen, gleiche Reihenfolge).
   Zustand des Modells (`mir`) = `xemm[32]`/`xemo[32]`: Slot 0-15 Wort-Register, 16-31 Long-Paare, Text des Speicheroperanden und Herkunft (Laden/Speichern/Bytespeichern).  Je Regel eine kurze
   Funktion (`xe82`, `xe84`, `xe85`, `xecp` = R86+R81, `xe88`, `xe89`, `xe87`, `xeld` = R80 samt Buchfuehrung, `xewrt`); keine neue Allokation ausser `copy()` des neuen Operandentexts und `xins()`
   (Knoten) an den Regelstellen.
2. `c20.c`: Buchstabe `E` in `xparse` (setzt `XRED` in `xfl3`, nur mit `C2X_ED`), Aufruf `xedpass()` hinter `xcvpass()` in `main`; `c2.h`: `XRED 0x4`.  **Alles unter `#ifdef C2X_ED`**: die Token von
   `c20.c`/`c21.c` aller sechs bisherigen Varianten und des Standard-c2 sind unveraendert (gemessen: `cpp -P`-Tokenstrom gegen Stand cdd41fc, 8 Faelle gleich; nur `c2xed` weicht ab).
3. `c2gegen.py`: `VARIANTEN["c2xed"] = (C2X, C2X_ED)`, `GRUPPENBUCHSTABEN["C2X_ED"] = "E"`, `PROGRAMM_VARIANTE["ed"] = "c2xed"`, `FLAGBUCHSTABE["R80"] = "E"`; `var()` kopiert `c2x_ed/c22.c` (mit den `#define`-Zeilen)
   als `c22.c` in das Variantenverzeichnis (nur dort).  `xcc.REGELN` + `R80`, `pipeline.C2_NUR_ED = {R80}` (fuer jedes andere Programm aus), `XCC_GLEICH` + `ed` (41 Programme).
4. **Kein `xdeny` fuer `E` in den anderen Varianten.**  Ein Schutz in allen anderen c2x-Binaries haette deren Quelle (und Bild) geaendert (+Bytes) und alle sechs neu bauen lassen; der Schutz steht
   nur auf dem Host (`pipeline.xcc_einstellung`: Buchstabe der Programmflags muss in `variante_erlaubt` stehen, `E` nur fuer `c2xed`).  Ein anderes c2x ignoriert `-xE` stillschweigend (kein Fehler).
   `tests/test_c2x_varianten.py` kennt das (`KEIN_XDENY`).
5. Host-Tests: `tests/test_c2x_ed.py` (+ `tests/c2x_ed_harness.c`): der **echte** C-Text von `xedpass` wird aus `c22.c` geschnitten, mit gcc gegen eine Knotenliste uebersetzt und auf `ed.s` angewandt;
   Ergebnis == Modell `c2_ed_s` ausser dem R90-Block (springt ohne `work/gegen/ed/ed.s` an).  `tests/test_c2x_varianten.py`, `tests/test_userspace_pipeline.py` (41 Programme) angepasst.

## Gemessene Stolpersteine beim Bau von `c2xed` (3 Fehlschlaege, 4. Bau gut)
* Bau 1 (alles in `c20.c`): `fatal error: symbol table overflow` in `c20.o` (`as` hat 849 Symbolzellen; `c20.s` zaehlte 603 Marken + 137 `_`-Namen).  Gleiche Grenze wie bei `c2xall`+`C2X_CV` (W10ak).
  Abhilfe: eigenes Modul `c22.c` (der Linkschritt nimmt alle `.c` des Verzeichnisses).
* Bau 2 und 3 (`c22.c`): Stufe `--c2emu` meldet `line: N. ILLEGAL VALUE` (`jr` zu weit).  Ursache (am `.s` gemessen): `ldb rl2,@r13 ; xorb rh2,rh2 ; cp r2,#%1 ; jp ne L` (= `if (p->op == CBRS && <lange Kette>)`) trifft
  die Modellregel R77 (nur fuer `ps` gedacht: `jp ne` -> `jr ne`), obwohl das `jp` wegen der langen Kette (310 B) richtig war.  Abhilfe: die Pruefung `p->op == CBRS` steht in einer kleinen Funktion
  (`xe85`), die lange Kette in `xe85b`; Host-Abschaetzung der `jr`-Spannen (Port von `ilen()`) zeigte nur diese eine Stelle.
* Die `jr`-Grenze (254 B) bleibt ein Risiko fuer jede kuenftige Aenderung von `c22.c`: Funktionen kurz halten.

## Messung (Bild = Text + Daten + BSS aus dem a.out-Kopf, Byte)
| Variante | Text | Daten | BSS | Bild |
|---|---|---|---|---|
| c2x (Grund, unveraendert) | 21056 | 2136 | 2268 | 25460 |
| c2xld / c2xcc / c2xc0 / c2xcv / c2xall (unveraendert) | -- | -- | -- | 25942 / 26282 / 25652 / 26590 / 26956 |
| **c2xed** (neu) | 25640 | 2384 | 2316 | **30340** |
Die Grundvariante und die fuenf anderen Binaries sind **nicht neu gebaut** (Quelle tokengleich, s. o.); ihre Groessen sind die aus `wk_w10ak2.md`.  `c2xed` ist 4880 B groesser als die Grundvariante (Gruppe
+ 23 Funktionen); das 64-KB-Segment reicht fuer ed (groesste Funktion), `as_code` nutzt `c2x`, nicht `c2xed`.

## Abnahme (gemessen)
* `bau ed --xcc --libc alt` + `vergleich ed --ist neu_x`: **vorher** (c2x Grundvariante, `-XpcmzkwWs73tr56andgoquv`) Text 11178 statt 11222 B, 3167 von 3212 Befehlen, **35 Bloecke**, 1001 von 11456 B gleich;
  **nachher** (`c2xed`, `-X...uvE`) **11456 von 11456 B BYTE-IDENTICAL**, Text 11222, 0 Bloecke (144-170 s je Bau).
* Bild `c2xed`: 30340 B (Text 25640, Daten 2384, BSS 2316), Datei 28040 B.  Grundvariante und die anderen fuenf Varianten: Quelle tokengleich zum Stand cdd41fc (`cpp -P` je Variante, `c20.c` und `c21.c`),
  also dieselben Binaries und Groessen wie in `wk_w10ak2.md` (25460 / 25942 / 26282 / 25652 / 26590 / 26956) -- **nicht gewachsen**.
* 65-Module-Lauf (`c2gegen lauf ... --kurz --s0 --auto --null`, c2xall fuer alle ausser convert = c2xcv und ed = c2xed): **ohne Schalter 65/65 SAME** (gleich dem ausgelieferten c2).
  `xpush --extra R3,R33,R39` (ohne `--spezial`, wie in W10ak2): **62/65**, abweichend c21 (spaete `xorb`-Einfuegung), cpp (R101-R112), ed (das Modell ohne R80-R91 kennt die ed-Regeln nicht).
  `xpush ed --spezial` (Modell mit R80-R91): **EQUAL**; der Text von c2xed und das Modell unterscheiden sich nur in den Schleifenlabelnummern (L12 gegen L9003 im Modell-R90, gemessen: gleiche
  Befehlsfolge nach Umnummerierung); `xpush --spezial` vergleicht ed deshalb jetzt nach `relabel()`.  (mkfs hat mit `--spezial` weiter seine Luecke, wie in W10ag.)
* `xccalle` (alle 41: die 40 aus W10al plus ed, dann `as`): **41 von 41 BYTE-IDENTICAL**, `as` (mit `S`) 4140 von 5891 Befehlen, 725 Bloecke -- unveraendert.  Einzelwerte: ed 11456/11456.
* `c2gegen.py tokcheck` OK (c20.c f52f21b0..., c21.c b23c00a0...).  `pytest -q -m "not gast"`: 216 gruen, 1 rot (`test_bau_alle_kennt_genau_die_fertigen_disketten`: Worktree ohne `mutos8000/disks/gebaut`, Umgebung),
  4 uebersprungen.

## Budget
c2x-Baeue: 4 (davon 3 Fehlschlaege: Symboltabelle, 2x `jr` durch R77), keine Neubaeue der anderen Varianten (Quelle tokengleich).  `ed --xcc`: 2 (Ausgang 35 Bloecke, Ergebnis 0; ein dritter Bau im `xccalle`).  65-Module-Lauf 1,
`xccalle` 1.  Zusaetzlich Host: gcc-Harness (kein Gast).

## Offen
* Der R90-Befund (Schleifenlage in `main`) haengt weiter an `x4cnt`; `xedpass` fasst ihn nicht an.
* R80-R91 sind ein Modell mit wenigen Stellen je Regel; ob eine V7-Quellform sie ersetzt, ist ungeprueft (kein Gastbau dafuer).
* `xdeny` fuer `E` fehlt in den anderen c2x-Varianten (bewusst, s. Aenderung 4); beim naechsten Neubau aller Varianten nachziehen.
* cpp (R101-R112) und c21 (spaete `xorb`-Einfuegung) wie in `wk_w10ak2.md`.
