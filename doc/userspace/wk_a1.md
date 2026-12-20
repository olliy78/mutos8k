# A1 (Plan 59): Quellgeruest und Funktionsvergleich `adb`

Stand 2026-12-09, Branch `us-adb-a1`.  Alles *gemessen* (Befehl angegeben), sonst *Annahme*.  Vorlage: A0 (`wk_a0.md`: Karte, Funktionsliste, Datengliederung).

## 1. Ergebnis in Kuerze

* `bau adb` (Normalbau, `cc -O`, Standard-libc der Diskette) **uebersetzt und bindet**: 15 Module + Platzhalter-`opset`, text 17984, data 2262, bss 3092 (Original 21490 / 6264 / 3116; `opset` fehlt: 3358 B Code, 3984 B Daten).
  Der eigene Code (ohne libc) ist 16150 B gross (0000-3F16), das Original ohne `opset` 16298 B; das libc-Glied ist mit 1834 B gleich lang.
* **64 von 85 gepaarten Funktionen sind befehlsgleich (G)**, 21 weichen ab (A), 8 `opset`-Funktionen sind Platzhalter.  Befehle gleich: **4716 von 5992** (Funktionen des Originals, darin `opset` mit 967 Befehlen,
  ohne `opset`: 4716 von 5025 = 93,9 %).  *Befehlsgleich* heisst: gleiche Folge der Befehle, Sprung- und Aufrufziele sowie Adressoperanden (Daten, Funktionsadressen) maskiert (`fnvergleich.py key`).
* Der xcc-Bau (`bau adb --xcc`) uebersetzt, **bindet aber nicht**: die xcc-Platte hat statt `libc.a` nur ein Glied und verlangt `--libc alt`; fuer `adb` gibt es noch kein `libc_alt` (siehe 5).

## 2. Bauweg

* Quellen `mutos8000/userspace/adb/*.c *.h` aus `original/unix-v7/usr/src/cmd/adb/` (15 Module in V7-Linkreihenfolge, `dummy.c` nicht), Reihenfolge in `link.txt`.  Ohne `-i` (das Original ist `flag 1`), ohne `noopt`.
* `PROGRAMME["adb"]` (`tools/userspace/pipeline.py`): Quelle `mutos8000/userspace/adb`, Header flach daneben auf `/mnt`: die eigenen `defs.h mac.h machine.h mode.h` und
  `mutos8000/kernel/h/{types,param,dir,reg,user}.h` (die MUTOS-`/usr/include` hat kein `sys/param.h`, `dir.h`, `reg.h`, `user.h`) sowie V7-`setjmp.h` (wie `sh`).  `defs.h` bindet sie als `"param.h"` usw. ein.
* Befehl: `K1520EMU=/home/olliy/projects/a5120emu timeout -k 30 1500 python3 -I tools/userspace/pipeline.py bau adb [--variante NAME]` (ca. 6 min Wanduhr, 4 Sitzungen parallel), dann
  `pipeline.py vergleich adb --ist NAME` (erzeugt `work/bau/NAME_a/NAME.lst`) und `FNV_VAR=NAME python3 -I tools/userspace/fnvergleich.py tabelle adb` (diese Tabelle).
* Neu in `tools/userspace/fnvergleich.py`: Befehl `tabelle PROG [MODUL]` (Paarung nach Reihenfolge ueber `v7zuordnung.txt`; das Modul ohne Partner, hier `opset`, wird ausgelassen und die Funktionen davor/dahinter
  werden der Reihe nach gepaart), Umgebungsvariable `FNV_VAR` (Variantenname, Vorgabe `neu_x`), Ursprungslisting auch aus `mutos8000/userspace/PROG/PROG.lst`, Maske fuer Funktionsadressen als Direktwerte.
* Gastbaeue: 4 vollstaendige (neu 358 s, neu2 364 s, zwei xcc-Versuche 203 s/383 s) plus ein xcc-Versuch, der vor dem Gast scheiterte (fehlende `xcc_c2_s.bin`/`c2x*.bin` im Worktree, aus dem Hauptbaum kopiert,
  `work/` ist nicht eingecheckt).  Das sind mehr als die zwei erlaubten: der erste xcc-Lauf scheiterte an einem Kommentarfehler in `defs.h` (selbst verursacht, schon beim Praeprozessor), der zweite an fehlendem `libc_alt`.
  Die Tabelle stammt aus Bau `neu2` (Quellen Commit `b14d982`), die Zeile `exform` aus Bau `neu` (siehe 4).

## 3. Aenderungen gegenueber V7 (alle im Quelltext mit `/* Differs from V7: ... */` markiert)

Aus A0 uebernommen: Versionszeile (`message.c`), Vorgabeformate `x`, Fliesskomma gestrichen (`no floating operations` in `expr.c` `item`, `format.c` `exform` 2x, `output.c` `printf`, `print.c` `$f`; `printfregs` gestrichen,
`ecvt` entfernt, `printdbl` mit `long` statt `double`), Hex-Formate und `%8t`/`%8m` statt `%16t`/`%16m` (`command`, `format`, `pcs`, `print`, `sym`/`machine.h` `OFFMODE "+%x"`).
Zusaetzlich aus dem Vergleich gemessen: `psymoff(var[0],ptype,"%8")` (ohne `t`, so steht es im Original 557C), `MAXPOS 72` (main speichert `#0048`), Klick 256 Byte (`<< 8` statt `<< 6` in `setcor`, `ctob(x) = x<<8`),
`struct symtab.symf` ist `char`, `hex` in `item` ist `int`, `readregs` liest 18 Register und weiter die FP-Woerter 4..0x35 (`FROFF 4`, `FRLEN 50`, nur nicht gedruckt).
Vorlaeufig (*Annahme*, A2 misst): `reglist` mit 18 Eintraegen `ps pc sp fp r13..r0` und den Offsets aus der Tabelle 68A4 (`defs.h`: `ps -3`, `pc -1`, `sp -5`, `rfp -17`, `r13 -18` .. `r0 -13`;
`fp` selbst ist in `format.c` ein Variablenname, daher `rfp`), `USIZE 4`, `corhdr[0].u_ex[0]` statt `u_exdata.ux_mag`, a.out-Kopf `TXTHDR` und V7-Magics (`0407`, `0410`) unveraendert.
`opset.c`: nur 8 Platzhalter (`printins` und Rollennamen `opnextw opclass opoperand opsign opreg opimm opcond` an den A0-Adressen), `return(0)`.

## 4. Tabelle je Funktion

Spalten: Adresse Original/Bau, Byte Original/Bau, Befehle gleich/gesamt (Funktion des Originals, `difflib`-Treffer auf den maskierten Befehlen), G = alle gleich.
`exform`: Zeile aus Bau `neu` (374 von 386); in `neu2` stand ein Versuch (nur `case 'f'`, dazu `IF c==\'F\'` vorab), der die Zahl auf 329 senkte (der Hash-Schalter bekam 8 statt 10 Faelle); der Versuch ist wieder
entfernt, `format.c` ist im Commit nach dieser Tabelle auf den Stand von `neu` zurueckgesetzt (nicht neu gebaut).

| Adresse O/B | Modul:Funktion | Byte O/B | Befehle | G/A | Ursache der Abweichung (gemessen am `fnvergleich diff`, sonst *Annahme*) |
|---|---|---|---|---|---|
| 0030/0030 | access.c:put | 30/30 | 8/8 | G |  |
| 004E/004E | access.c:get | 36/30 | 8/10 | A | Original hat 2 Byte mehr Lokale (Ergebnis in einer Lokalvariablen `w`), V7 gibt `access()` direkt zurueck |
| 0072/006C | access.c:chkget | 30/30 | 9/9 | G |  |
| 0090/008A | access.c:access | 386/390 | 127/128 | A | Lokalvariablen `w`/`w1` in anderer Reihenfolge (1 Befehl) |
| 0212/0210 | access.c:chkmap | 122/122 | 44/44 | G |  |
| 028C/028A | access.c:within | 30/30 | 10/10 | G |  |
| 02AA/02A8 | command.c:command | 1460/1436 | 415/428 | A | Original setzt/loescht ein initialisiertes Flag `L5406` um die Schleifen, V7-Text kennt es nicht; Schleifenform bei `=`/`w` |
| 085E/0844 | expr.c:expr | 316/316 | 101/101 | G |  |
| 099A/0980 | expr.c:term | 214/214 | 72/72 | G |  |
| 0A70/0A56 | expr.c:item | 1018/976 | 279/322 | A | Fliesskomma-Zweig im Original nicht einfach gestrichen (Zahlenpfad `0B8A..0C36` anders: weitere Lokale/Flags); `hex` ist `int` (schon angeglichen) |
| 0E6A/0E26 | expr.c:readsym | 62/62 | 22/22 | G |  |
| 0EA8/0E64 | expr.c:lookupsym | 82/82 | 29/29 | G |  |
| 0EFA/0EB6 | expr.c:hexdigit | 50/50 | 17/17 | G |  |
| 0F2C/0EE8 | expr.c:convdig | 72/72 | 25/25 | G |  |
| 0F74/0F30 | expr.c:digit | 32/32 | 11/11 | G |  |
| 0F94/0F50 | expr.c:letter | 50/50 | 17/17 | G |  |
| 0FC6/0F82 | expr.c:symchar | 88/88 | 32/32 | G |  |
| 101E/0FDA | expr.c:varchk | 62/62 | 20/20 | G |  |
| 105C/1018 | expr.c:chkloc | 66/66 | 20/20 | G |  |
| 109E/105A | expr.c:eqsym | 102/102 | 38/38 | G |  |
| 1104/10C0 | findfn.c:findroutine | 316/340 | 54/97 | A | PDP-11-spezifisch (`jsr`-Erkennung); Original ist Z8000-Eigenbau, V7-Text nur Platzhalter (54 von 97 Befehlen zufaellig gleich) |
| 1240/1214 | format.c:scanform | 340/340 | 103/103 | G |  |
| 1394/1362 | format.c:exform | 1274/1238 | 374/386 (Bau 1) | A | Original prueft `c=='F'` gleich nach dem Holen von `wx` (String 5556) und hat 10 statt 8 Faelle im Hash-Schalter; ausserdem `SRL #8` statt `AND` in 4 Stellen (`w>>8` ohne Maske) |
| 188E/184A | format.c:unox | 212/212 | 63/65 | A | c2-Form: Original `inc sp,#8 ; ld @sp,#16` (aelteres c2, Regel R1), `cc -O` gibt `inc sp,#10 ; push` -- mit xcc zu pruefen |
| 1962/191E | format.c:printesc | 92/92 | 26/26 | G |  |
| 19BE/197A | format.c:inkdot | 56/56 | 17/17 | G |  |
| 19F6/19B2 | input.c:eol | 32/32 | 11/11 | G |  |
| 1A16/19D2 | input.c:rdc | 30/30 | 9/9 | G |  |
| 1A34/19F0 | input.c:readchar | 146/146 | 47/47 | G |  |
| 1AC6/1A82 | input.c:nextchar | 38/38 | 13/13 | G |  |
| 1AEC/1AA8 | input.c:quotchar | 40/40 | 13/13 | G |  |
| 1B14/1AD0 | input.c:getformat | 104/96 | 31/40 | A | Original hat eine Lokale mehr (`DEC R15,#2`) und andere Schleifenform am Ende (`CLRB @R2` hinter der Schleife) |
| 1B7C/1B30 | main.c:round | 38/38 | 10/10 | G |  |
| 1BA2/1B56 | main.c:chkerr | 30/30 | 9/9 | G |  |
| 1BC0/1B74 | main.c:error | 42/38 | 10/11 | A | Original loescht vor `iclose` eine Variable (`CLR L67EC`); V7-Text hat das nicht |
| 1BEA/1B9A | main.c:fault | 46/46 | 14/14 | G |  |
| 1C18/1BC8 | main.c:main | 482/450 | 115/135 | A | Argumentschleife `-w`/`-m` als Schleifeninversion (Original `CP R13,#1 ; JP LE`); `maxfile` `XOR` statt `EXTS`; Schleifenform |
| 1DFA/1D8A | main.c:done | 22/22 | 6/6 | G |  |
| 1E10 | opset.c:printins | 670/- | 0/188 | A | Platzhalter (A4/A5) |
| 20AE | opset.c:opnextw | 38/- | 0/12 | A | Platzhalter (A4/A5) |
| 20D4 | opset.c:opclass | 1272/- | 0/336 | A | Platzhalter (A4/A5) |
| 25CC | opset.c:opoperand | 910/- | 0/288 | A | Platzhalter (A4/A5) |
| 295A | opset.c:opsign | 36/- | 0/11 | A | Platzhalter (A4/A5) |
| 297E | opset.c:opreg | 146/- | 0/41 | A | Platzhalter (A4/A5) |
| 2A10 | opset.c:opimm | 160/- | 0/47 | A | Platzhalter (A4/A5) |
| 2AB0 | opset.c:opcond | 126/- | 0/44 | A | Platzhalter (A4/A5) |
| 2B2E/1DF0 | output.c:eqstr | 48/48 | 20/20 | G |  |
| 2B5E/1E20 | output.c:length | 40/40 | 13/13 | G |  |
| 2B86/1E48 | output.c:printc | 300/300 | 90/90 | G |  |
| 2CB2/1F74 | output.c:charpos | 16/16 | 4/4 | G |  |
| 2CC2/1F84 | output.c:flushbuf | 28/28 | 8/8 | G |  |
| 2CDE/1FA0 | output.c:printf | 692/722 | 162/219 | A | Original hat 4 Byte mehr Lokale (`decpt`/`rptr` bleiben deklariert?), sonst gleich (alle Lokalen um 2 verschoben) |
| 2F92/2272 | output.c:printdate | 84/84 | 32/32 | G |  |
| 2FE6/22C6 | output.c:prints | 22/22 | 6/6 | G |  |
| 2FFC/22DC | output.c:newline | 18/18 | 5/5 | G |  |
| 300E/22EE | output.c:convert | 72/72 | 25/25 | G |  |
| 3056/2336 | output.c:printnum | 148/148 | 55/55 | G |  |
| 30EA/23CA | output.c:printoct | 238/238 | 71/71 | G |  |
| 31D8/24B8 | output.c:printdbl | 382/312 | 78/118 | A | Eigenbau: Original rechnet mit `long` (DIVL/MULTL) statt `double`, hat eine 128er Zaehlergrenze (`FFBE` = 0x80) und Vorzeichenkorrektur der Reste; V7 `L_REAL` hier durch `L_INT` ersetzt |
| 3356/25F0 | output.c:iclose | 28/28 | 8/8 | G |  |
| 3372/260C | output.c:oclose | 36/36 | 9/9 | G |  |
| 3396/2630 | output.c:endline | 28/28 | 8/8 | G |  |
| 33B2/264C | pcs.c:subpcs | 548/548 | 170/170 | G |  |
| 35D6/2870 | print.c:printtrace | 1962/1938 | 579/589 | A | kleine Abweichungen (579 von 589): Frame-/Registerzugriffe der `a`/`A`-Faelle (`04767` PDP-11-Befehle), Offsets `r4`/`r5` |
| 3D80/3002 | print.c:printmap | 186/186 | 59/59 | G |  |
| 3E3A/30BC | print.c:printregs | 98/100 | 29/31 | A | Schleife endet im Original am Nullzeiger der Tabelle (`TEST @R13`) statt `p < &reglist[18]` |
| 3E9C/3120 | print.c:getreg | 68/68 | 22/25 | A | Schleife endet im Original an `*p->rname` statt `p < &reglist[18]` |
| 3EE0/3164 | print.c:printpc | 82/82 | 25/25 | G |  |
| 3F32/31B6 | print.c:sigprint | 28/28 | 8/8 | G |  |
| 3F4E/31D2 | runpcs.c:getsig | 32/32 | 10/10 | G |  |
| 3F6E/31F2 | runpcs.c:runpcs | 354/266 | 80/103 | A | Original hat 4 statt 2 Byte Lokale und behandelt `runmode==SINGLE` (9) vor der Schleife: `scanbkpt(endhdr[pc])` gefunden -> `runmode=CONTIN` (7) und ein Flag `=1` (*Annahme* zur Absicht); V7 hat das nicht |
| 40D0/32FC | runpcs.c:endpcs | 72/72 | 20/20 | G |  |
| 4118/3344 | runpcs.c:setup | 194/194 | 56/56 | G |  |
| 41DA/3406 | runpcs.c:execbkpt | 122/118 | 33/35 | A | Original ruft nach `bpwait(); chkerr()` noch `readregs()`; Haltepunktbefehl `BPT` ist `0x7C06` statt `03` (2 Befehle) |
| 4254/347C | runpcs.c:doexec | 300/300 | 95/95 | G |  |
| 4380/35A8 | runpcs.c:scanbkpt | 38/38 | 13/13 | G |  |
| 43A6/35CE | runpcs.c:delbp | 50/50 | 16/16 | G |  |
| 43D8/3600 | runpcs.c:setbp | 108/108 | 32/33 | A | `BPT` = `0x7C06` statt `03` (1 Befehl; mit `defs.h` zu aendern) |
| 4444/366C | runpcs.c:bpwait | 218/218 | 65/65 | G |  |
| 451E/3746 | runpcs.c:readregs | 142/142 | 48/49 | A | Zaehlschleife der FP-Woerter im Original unsigned (`JR C`, `i` ist `POS`?), hier `JR LT` (1 Befehl) |
| 45AC/37D4 | setup.c:setsym | 526/554 | 145/159 | A | a.out-Kopf des Gastes (Kopf 8 Worte, Magic E807/E707 statt 0405/0407/0410) -- A2 |
| 47BA/39FE | setup.c:setcor | 246/256 | 60/70 | A | Kernel-`user`-Struktur: Original nimmt `stksiz` aus `endhdr[-5]` (gespeicherter SP) und Magic E807/E707 (A2) |
| 48B0/3AFE | setup.c:create | 60/60 | 19/19 | G |  |
| 48EC/3B3A | setup.c:getfile | 100/100 | 33/33 | G |  |
| 4950/3B9E | sym.c:longseek | 38/38 | 12/12 | G |  |
| 4976/3BC4 | sym.c:valpr | 70/70 | 21/21 | G |  |
| 49BC/3C0A | sym.c:localsym | 132/132 | 40/40 | G |  |
| 4A40/3C8E | sym.c:psymoff | 96/96 | 29/29 | G |  |
| 4AA0/3CEE | sym.c:findsym | 218/218 | 67/67 | G |  |
| 4B7A/3DC8 | sym.c:nextsym | 88/88 | 28/28 | G |  |
| 4BD2/3E20 | sym.c:symset | 78/78 | 23/23 | G |  |
| 4C20/3E6E | sym.c:symget | 90/90 | 28/28 | G |  |
| 4C7A/3EC8 | sym.c:symread | 92/92 | 28/28 | G |  |

### Summe je Modul (Bau `neu2`; `format` Befehle aus `neu`)

access 4 von 6 G, command 0 von 1, expr 12 von 13, findfn 0 von 1, format 3 von 5, input 5 von 6, main 4 von 6, output 14 von 16, pcs 1 von 1, print 3 von 6, runpcs 7 von 11, setup 2 von 4,
sym 9 von 9, opset 0 von 8 (Platzhalter).  Zusammen 64 von 85 + 8.

Befehle gleich je Modul (von gesamt): access 206/209, command 415/428, expr 683/726, findfn 54/97, format 583/597, input 124/133, main 164/185, output 594/691, pcs 170/170, print 722/737, runpcs 468/495, setup 257/281, sym 276/276.

## 5. Befunde, die der Erwartung (A0) widersprechen

* A0 stufte 71 Funktionen als *gleich* ein (gleiche Zeichenketten): davon sind nur **64 von 85 wirklich befehlsgleich**; nicht gleich trotz V7-Text: `get`, `access`, `unox`, `getformat`, `error`, `main` (Lokalvariablen, Schleifenform, c2-Form),
  `printdbl` (Original rechnet mit `long`, nicht mit `double`: eigene Fassung), `findroutine` (V7 dekodiert PDP-11-`jsr`; im Original Z8000-Eigenbau, nur 54 von 97 Befehlen zufaellig gleich).
* Die **V7-Gliederung traegt weiter**: mit dem blossen Format-Austausch sind `pcs` (1/1), `sym` (9/9), `output` (14/16) und `expr` (12/13) fast vollstaendig befehlsgleich.
* `printf`/`exform`/`item` zeigen, dass das Streichen des Fliesskommas nicht nur Zeilen entfernt: der Hash-Schalter von `exform` hat 10 Faelle (Tabelle 5538, `DIV RR2,#10`), das Original prueft `c=='F'` vorab (String 5556),
  `printf` behaelt 4 Byte Lokale (`decpt`/`rptr` deklariert?).
* **c2-Form:** nur `unox` zeigt bisher eine Stelle der aelteren c2-Form (`inc sp,#8 ; ld @sp,#16`, R1); die Pruefung der xcc-Regeln steht aus, weil der xcc-Bau ohne `libc_alt` nicht bindet.

## 6. Empfehlung

1. **A2 zuerst, klein:** `BPT = 0x7C06` (Original `PUSH #7C06` in `setbp` und `execbkpt`, beide Abweichungen sofort weg), a.out-Kopf und Magics (E807/E707, `setsym` 145/159, `setcor` 60/70), `user`-Offsets, ptrace-Registerlage
   (heute nur aus `reglist` abgeleitet); danach `defs.h`/`machine.h` ohne Vorlaeufigkeitsvermerk.
2. **`libc_alt` fuer `adb` anlegen** (`libc_alt.py members adb`, `bau adb`; Glieder 4CC8..53F1 plus `ctime`-Glied 4CD6), sonst ist kein xcc-Bau und kein Bytevergleich (A7) moeglich.  Das ist unabhaengig von A3 und sollte frueh laufen (ein kurzer Gastlauf).
3. **A3 in dieser Reihenfolge** (Zahl der noetigen Aenderungen klein, Befehle schon fast gleich): `runpcs` (`execbkpt` + `readregs` + `BPT`, dann `runpcs` mit `SINGLE`-Zweig), `print` (`getreg`/`printregs`-Schleifenende, `printtrace`),
   `access` (`get`: Lokale; `access`: Reihenfolge `w`/`w1`), `main` (`error`: `CLR L67EC`, Argumentschleife), `input` (`getformat`), `expr` (`item`), `format` (`exform`: `c=='F'`, 10 Faelle), `command` (Flag `L5406`),
   `output` (`printf`-Lokale; `printdbl` als Eigenbau getrennt).  `findroutine` (Z8000-Erkennung von `CALL`) und `printdbl` brauchen den Listingtext als Vorlage (kein V7-Text).
4. **A4/A5** (`opset`) unveraendert wie im Plan; die 967 Befehle und 3984 B Daten sind der Hauptteil der Luecke (16 % der Befehle, 64 % der Daten).
5. Vor jedem Gastbau mit `gcc -E` auf den Quellen und Kommentarpaar-Zaehlung pruefen (der Kommentarfehler in `defs.h` kostete einen Lauf).

## 7. Nicht geprueft

* Kein Gasttest des gebauten `adb` (Start, Disassembly): `opset` ist Platzhalter.
* Die Ursachenspalte ist aus dem Befehls-`diff` abgeleitet; ob die genannte Quellform das Original ergibt, zeigt erst A3 (Bau je Aenderung).
* xcc-Bau: nur Uebersetzen, nicht gebunden; keine Aussage ueber c2x-Buchstaben fuer `adb` (`xcc_einstellung` gab `-XpcmzkwWs73tr546eandgoquv`, d. h. alle allgemeinen Regeln, ohne `adb`-eigene Auswahl).
* `bss` 3092 gegen 3116: Unterschied 24 B nicht aufgeklaert (Platzhalter `opset` hat keine Variablen; *Annahme*: Zaehler/Puffer in `opset`).
