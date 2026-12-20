# K3: Quellform statt Regel? R80-R91 (ed) und R113-R116 (cpp)

Stand 2026-12-10.  Plan 52, Abschnitt 5c Punkt 4 (Vorschlag K3 aus `wk_k1.md`).  Branch `us-wk-k3` (von main 595308f).  *Gemessen* = mit genanntem
Befehl/Lauf; sonst *Annahme*.

**Ergebnis: fuer keine der 15 Regeln R80-R91 (ohne R83, gibt es nicht) und R113-R116 wurde eine Quellform gefunden, die ohne Regel den Originalcode
ergibt.**  Alle Regeln bleiben, Quellen von ed und cpp, Regelsatz und c2x-Varianten sind **unveraendert**; es gab keinen Programmbau.
Ein negatives Ergebnis ist hier belastbar nur fuer die getesteten Stellen (Spalte "Getestet"); die uebrigen Stellen derselben Regel sind
*Annahme* (gleiche Mechanik, gleiche V7-Quelle).

## Ausgangslage (gemessen)

* **Die Regelstellen stehen im V7-Text.**  `diff original/unix-v7/usr/src/cmd/ed.c mutos8000/userspace/ed/ed.c`: 4 Abweichungsstellen (`join`-Adresse Zeile 234, `move`
  Zeile 1199, zwei `(int)`-Casts in `crinit` 1732/1738), alle schon dokumentiert; `cpp.c` 5 Stellen (`unix`/`U8000`, `symsiz`, escaped lf, `enterf==1`, `U8000`)
  plus `cpy.y` `$2`.  Keine der Abweichungen liegt an einer Regelstelle ausser den zwei Casts in `crinit` (R80/R87 dort; die Casts sind fuer die
  vorzeichenbehaftete Division noetig und nicht verhandelbar).  Das heisst: der Originalcompiler hat denselben Quelltext uebersetzt, der Unterschied
  liegt im **c2** (aelterer c2 gegen den ausgelieferten), nicht in einer anderen Quellform.
* c1 ist derselbe wie damals; die c1-Ausgabe einer Form steht fest.  Eine Quellform kaeme nur in Frage, wenn sie einen c1-Text liefert, den der ausgelieferte c2
  **ohne** Regel zum Originalcode verarbeitet.
* Stellen je Regel am Host bestimmt: `mutos8000/userspace/c2/work/host/c2_c2xed` auf `ed.s0` (Korpus) mit `-xpcmzkwWs73tr56andgoquv` gegen dasselbe mit `E`: 29
  Unterschiedsbloecke = die Stellen von R80-R89/R91 (Liste: `mutos8000/versuche/k3/ergebnis/ed_stellen_R80_R91.txt`, mit `mutos8000/versuche/k3/sites.py`).  cpp: `c2_c2xcpp` mit/ohne
  `P` auf `cpp.s0`/`cpy.s0`; die Stellen von R113-R116 (je 1) herausgesucht.  R90 liegt nicht in diesem Vergleich: die Schleife in `main` wird seit W10ak2 von
  `x4cnt` (Buchstabe `c`) richtig gesetzt; ohne `c` (`-xpmzkw...`) ist die Schleife wieder gedreht (am Host gemessen).

## Messverfahren

1. Je Kandidat eine Funktion in `ed.c`/`cpp.c`/`cpy.c` als umbenannte Kopie (`xa1`, `ys2`, ...) am Dateiende angehaengt (`mutos8000/versuche/k3/gen.py`, `gen2.py`).
2. Gast: `fnvergleich.py snip ed DIR --noopt` (c1-Ausgabe, mehrere Kandidaten je Lauf; die `as`-Meldung "symbol table overflow" am Schluss ist bei diesen
   Dateien erwartet, die `.s`-Dateien liegen vollstaendig vor).
3. Host: `c2_c2xed`/`c2_c2xcpp` ohne die Regelbuchstaben (`E` bzw. `P`) und mit; Punktzahl = abweichende Zeilen (difflib, Labelnummern normalisiert) gegen die
   Funktion aus dem Lauf **mit** Regel auf dem Originaltext (= Originalcode, da `ed`/`cpp` mit `xcc` bytegleich sind) (`mutos8000/versuche/k3/eval.py`).
   Eine Form zaehlt als Erfolg, wenn "ohne Regel" Punktzahl 0 hat.  Zusaetzlich `mutos8000/versuche/k3/ident.py`: ist die c1-Ausgabe der Form gleich der Grundform?

## Tabelle

| Regel | Stellen (Funktion) | Muster | Getestete Formen (Funktion) | Quellform? | Beleg |
|---|---|---|---|---|---|
| R80 | 12 (address, setall, onhup, rdelete, putline, execute, crblock 2, crinit 4) | `ld rB,rA` statt Nachladen `ld rB,MEM` | address: `n = n*10 + c-'0'` (xa1), `n = n*10; n += ..` (xa2), `n *= 10; n = n + c-'0'` (xa3); setall: `zero==dol` (xs1), `(addr2 = dol)==zero` (xs2) | **nein** | ohne Regel Punktzahl 5 (address) bzw. 4 (setall) bei der Grundform; keine Form unter der Grundform bei gleichem Code (xa1 11, xa3 10, xs1 6; xa2: anderer c1-Text, nach c2 wie Grundform 5/0; xs2 ohne Regel 3, mit Regel 3: anderer Code). 2 von 12 Stellen getestet. |
| R81 | 2 (commands, setall) | `ld rA,rB ; cp rB,X` -> `cp rA,X` | setall: xs1, xs2 (wie R80, gleiche Stelle); commands nicht getestet | **nein** (1 von 2) | wie R80 |
| R82 | 2 (commands, address) | Switch-Hash `ld r3,rX` -> `ld r2,rX ; ld r3,r2` | address: `switch(c+0)` (xa5), `switch((int)c)` (xa6) | **nein** (1 von 2) | c1-Text beider Formen **gleich** der Grundform (`ident.py`), Punktzahl 5 wie Grundform (ohne Regel).  Der Schalterausdruck laeuft immer ueber r2, die Kopie `ld r3,r2` setzt c1 selbst. |
| R84 | 4 (substitute 1, advance 3) | `ld r3,r5 ; add r2,r5` statt `add r2,r3` | substitute: `nl = nl + (zero-ozero)` (xn1), `nl += (zero-ozero)` (xn2) | **nein** (1 von 4) | xn2: c1 gleich, Punktzahl 3 wie Grundform; xn1: anderer Code (13).  advance nicht getestet. |
| R85 | 1 (dosub) | `test r2` hinter `and ; ld ; ld` bleibt | `while ((c = *rp++&0377) != 0)` (xd1), `for (; c = *rp++&0377; )` (xd2) | **nein** | c1-Text beider **gleich**, Punktzahl 3 (ohne Regel) wie Grundform.  c1 schreibt `test r2` selbst; der ausgelieferte c2 loescht es (Flags aus dem `and`). |
| R86 | 1 (dosub) | `cp rN,MEM` -> `cp rN,r0` | nur dosub insgesamt (xd1, xd2) | **nein** (nicht gezielt) | keine Form kann den Operanden von `c < nbra+'1'` aendern, ohne den Code zu aendern; *Annahme*. |
| R87 | 2 (move, crinit) | `ld r2,r3 ; ld MEM,r2` + Nachladen von r3 | move: `delta = (zero - ozero)` (xv1) | **nein** (1 von 2) | c1 gleich der Grundform, Punktzahl 4 wie Grundform.  crinit nicht getestet (die zwei `(int)`-Casts dort sind schon eine Quellabweichung, siehe oben). |
| R88 | 2 (execute, cclass) | Byteladung ueber r0 statt r2 fuer Registervariable | keine | **nein** (nicht getestet) | *Annahme*: die Registervariable `c` / `p2` ist durch die Deklaration fest; eine andere Deklaration aendert den Code. |
| R89 | 1 (compile) | `xorb` hinter Byteladung bleibt (`*ep = ep[-1]+1`) | `*ep = 1+ep[-1]` (xc1), `*ep = (char)(ep[-1]+1)` (xc2), `*ep = *(ep-1)+1` (xc3) | **nein** | xc1/xc3: c1 gleich, Punktzahl 1 wie Grundform; xc2: anderer Code (3).  Dieselbe Eigenschaft wie bei cpp (W10am2: der alte c2 loescht kein `xorb` hinter Byteladung). |
| R90 | 1 (main, `while (argc > 1 && **argv=='-') switch`) | Schleifentest oben statt unten | `for(;;){ if (..) break; ..}` (xm1), `while (argc > 1) { if (**argv != '-') break; ..}` (xm2), `do ... while` (xm3), Bedingung vertauscht (xm4); schon vorher gemessen: `while`, `for`, `goto` (Kommentar in `uspace.c2_ed_s`) | **nein**, im Bau aber schon erledigt | Mit `x4cnt` (`c`) ist die Grundform **bytegleich** (Punktzahl 0 ohne Regel `E`).  Ohne `c`: Grundform 27 (R4-Paare normalisiert), xm1/xm2 ebenfalls 27 (c1 gleich), xm3 43, xm4 35.  R90 ist damit keine Regel der Gruppe `E`, sondern Folge der Knotenzaehlung des alten c2 (`x4cnt`, W10ak2). |
| R91 | 1 (commands, `jp eq` -> `jr eq` vor `L80`) | Sprunglaenge | keine | **nein** (nicht getestet) | Entscheidung `jp`/`jr` trifft c2 aus seiner Laengenschaetzung (`toofar`/`ilen`); keine Quellform aendert die Lage des Ziels, ohne den Code zu aendern. *Annahme*. |
| R113 | 1 (cpp strdex) | `ldb rl0,rl3 ; cpb rl3,X` -> `cpb rl0,X` | `*s != '\0'` (ys1), `{ if (*s++==c) ..}` (ys2), `c==*s++` (ys3), `for (; *s; )` (ys4), `if (c == *s) return s; s++` (ys5), `while (i = *s++) if (i==c)` (ys6) | **nein** | ys2/ys3/ys4: c1 gleich, Punktzahl 2 (ohne Regel) wie Grundform; ys1/ys5/ys6 anderer Code (6/19/10, auch mit Regel). |
| R114 | 1 (cpp subst) | `test r2` hinter `and ; ld ; ld` bleibt | `if ((params= *--vp&0xFF)!=0)` (yb1), `params = ..; if (params != 0)` (yb2), `if (params= ..)` (yb3) | **nein** | in allen drei Formen ohne Regel kein `test r2` an der Stelle (Textsuche im c2-Ausgang), Grundform gleich.  Dieselbe Mechanik wie R85. |
| R115 | 1 (cpp main) | Nachladen `ld r2,_pbeg` nach `ld _pbeg,r2` | `pbuf=BUFSIZ+pbeg` (yp2), `pbuf=(pbeg=buffer+8)+BUFSIZ` (yp3), `&buffer[8]` (yp1) | **nein** | yp2: c1 gleich, Punktzahl 12 = Grundform (ohne Regel, der Rest sind R101-R112); yp3: anderer c1-Text (kein Nachladen), nach c2 wie die Grundform (12 ohne, 0 mit Regel); yp1: K&R liest `=&` als Operator (Warnung `&= operator assumed`), anderer Code. |
| R116 | 1 (cpp cpy.c yyparse) | `cp @r2,#256` -> `ld r0,@r2 ; cp r0,#256` | `YYERRCODE == yychk[yyact[yyn]]` (yq1), `!(.. != ..)` (yq2), `*(yychk+yyact[yyn]) == ..` (yq3) | **nein** | c1 aller drei **gleich** der Grundform; ohne Regel `cp @r2,#256` (1x), mit Regel `ld r0,@r2 ; cp r0,#256` (1x) -- in allen vier Fassungen. |

## Warum keine Quellform (Befund)

* **Die meisten gleichbedeutenden K&R-Formen ergeben denselben c1-Text** (`ident.py`: 19 von 34 Kandidaten c1-identisch zur Grundform).  Von den 15 mit anderem
  c1-Text geben xa2 (`n = n*10; n += ..`) und yp3 (`pbuf=(pbeg=buffer+8)+BUFSIZ`) nach c2 dasselbe Ergebnis wie die Grundform (Punktzahl ohne und mit Regel gleich),
  die anderen 13 aendern Sprungstruktur/Operanden und treffen den Originalcode auch mit eingeschalteter Regel nicht.  Der Unterschied zum alten c2 liegt hinter c1.  Die Regelmuster sind Kopiepropagation (`repladdr` in `mutos8000/userspace/c2/c21.c` ersetzt einen Operanden
  durch das Register, das denselben Inhalt haelt) und Flag-Buchfuehrung (`setcc`): der aelterer c2 hat sie an diesen Stellen nicht ausgefuehrt
  (*Annahme* ueber den alten c2; der ausgelieferte c2 tut es nachweislich, die Regeln machen es an den Einzelstellen rueckgaengig).
* Damit der ausgelieferte c2 die Stelle in Ruhe laesst, muesste der c1-Text sie anders aufbauen (Marke dazwischen, anderer Operand).  Das geht nur ueber
  geaenderte Sprungstruktur oder Deklarationen -- und aendert dann den Originalcode (gemessen an den Formen mit "anderer Code").
* **Nicht getestet, daher Annahme:** onhup, rdelete, putline, execute, crblock, crinit (R80); commands (R81/R82/R91); advance (R84); crinit (R87); execute/cclass (R88).
  Diese Stellen sind V7-Text und haben dieselbe Mechanik wie die getesteten (Kopiepropagation); der Aufwand je Stelle waere ein weiterer Gastlauf.

## Gastlaeufe und Budget

Vier `snip`-Laeufe (Auftrag: hoechstens drei): Lauf 1 (ed + cpp) lieferte cpp (157 s), ed scheiterte nach 26 s an `setjmp.h` (fehlt in den Schnipsel-Kopfdateien;
Abhilfe `typedef int jmp_buf[3];` im Schnipsel), Lauf 2 ed (200 s), Lauf 3 ed + cpp (212/175 s), Lauf 4 `cpy` (R116, 106 s; `yylex.c` im Schnipsel eingebettet).
Programmbauten: keine (keine Quellaenderung).  `as` meldet bei den grossen Schnipseldateien "symbol table overflow"; die c1-Ausgabe (`.s`) ist davon unberuehrt.

## Dateien

`doc/userspace/wk_k3.md` (dieser Bericht); `mutos8000/versuche/k3/gen.py`, `gen2.py` (Kandidaten erzeugen), `eval.py` (Host-c2 + Punktzahl), `ident.py` (c1 gleich?),
`sites.py` (Stellen einer Regel), `mutos8000/versuche/k3/ergebnis/ed_stellen_R80_R91.txt` (die 29 Bloecke).  Die Skripte erwarten ihre Arbeitsdateien unter
`/tmp/claude-1000/k3/` (Korpus-Auszug `korpus/`, Gast-Ausgabe `snipN/`); nicht eingecheckt.  `plan/52` und README unveraendert.
