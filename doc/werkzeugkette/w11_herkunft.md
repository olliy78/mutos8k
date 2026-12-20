# W11: Herkunft der Z8000-Werkzeugkette (Stand 2026-12-17)

Frage (Plan 52, 6b): Woher stammt die Z8000-Portierung von `cc`, `cpp`, `c0`, `c1`, `c2`, `as`, `ld`, `ar` in MUTOS 8000?
Vergleichsmaterial: die WEGA-Werkzeugkette **lcc** (`WEGA/contrib/lcc`, lokaler Klon ausserhalb des Repositorys, Repo OlliL/P8000;
README dort: Ursprung "Akademie der Wissenschaften Berlin, ZKI") sowie `original/unix-v7`, `original/sys3`.
Nichts davon ist ins Repository kopiert; genannt werden nur Zahlen und Namen.  Alle Werte *gemessen* mit
`tools/herkunft/w11_vergleich.py` (Unterbefehle `funcs`, `strs`, `optab`; Kopf der Datei erklaert den Aufruf), Quellseite MUTOS = `userspace/<prog>/`
(rekonstruiert, durch Rundlauf an den Originalbinaries abgesichert, damit tragen Funktionsnamen und Reihenfolge teils *Annahme*-Namen, die Zeichenketten und Tabellen nicht).
Torsten Hippe kommt in diesem Befund nicht vor und wird nie als Autor genannt.

Kurzurteil: **keine direkte Abstammung von lcc.**  Es gibt aber zwei klare Verwandtschaften: `cpp` ist ein System-III-naher V7-Zweig;
`c2` und seine Mnemonik-/Opcode-Tabelle haben mit lcc-`lpopt` eine **gemeinsame Z8000-Vorlage**, die weder V7 noch System III ist.

## Verwandtschaftstabelle

| Pass | gegen V7 | gegen lcc (WEGA) | Urteil |
|---|---|---|---|
| `cc` | 10/10 Funktionen, gleiche Reihenfolge; Zeichenketten 9 von 20 gemeinsam, Rest sind MUTOS-Pfade/Meldungen | `lcc.c` 13 Funktionen (+`stralloc mkpname getXpass`), nur 1 gemeinsame Zeichenkette; eigene Temp-/Pfadnamen, 5 Temp-Dateien, Namen `lcpp ccom lcopt lld` | **unabhaengig** (beide V7-`cc`-Linie; lcc stark umgeschrieben) |
| `cpp` | 25/25 Funktionen, 68/69 Zeichenketten; `diff -w` 22 Zeilen | 24/25 Funktionen gleich, gleiche Reihenfolge; lcc-Text ist System III Rel. 6.0 (`ex_blank`, `sav_passcom`), 2496 `diff -w`-Zeilen | **gemeinsame Familie System III/V7**, MUTOS = aelterer Stand, lcc spaeter |
| `c0` | 111/113 Zeichenketten (nur `No character constant`, `names %.8s and %.8s conflict` neu) | lcc-Frontend ist PCC (`cgram.y`, `scan.c`, `pftn.c`), 3 gemeinsame Funktionsnamen (`lookup convert block`, Allerweltsnamen), 24/113 Zeichenketten | **unabhaengig** |
| `c1` | V7-`c1` (c10-c13, `match`, `optim`, `cvopt`-Tabellen); 66/185 Zeichenketten gemeinsam, Rest Z8000-Ausgabe | PCC (`reader.c match.c table.c local2.c`, Tabellen in `stin`), 6 Allerwelts-Namen, 10/185 Zeichenketten | **unabhaengig** |
| `c2` | V7-Geruest (42 gemeinsame Funktionsnamen), aber Befehlstabelle, Opcode-Nummern und Ausgabe neu | gleiche 42 V7-Namen, gleiche Reihenfolge; **optab-Folge und Opcode-Nummern in weiten Teilen gleich** (unten) | **gemeinsame Z8000-Vorlage** (Staerke: wahrscheinlich, siehe Nachmessung) |
| `as` | kein V7 (yacc/PLZ-ASM) | lcc liefert **keinen** `as` mit; ruft `as -u -o <Datei>` (wie MUTOS-`cc`); der native WEGA-`as` ist ebenfalls PLZ/ASM | **gleiche Assemblersprache**, Quelle nicht vergleichbar |
| `ld` | V7-`ld` (32 Funktionen gleich), Z8000-Zusatz `CALLR`-Pruefung (2 neue Meldungen) | `lld.c`: COFF-Linker, 41 Funktionen, nur 9 gemeinsame Zeichenketten, `CALLR` fehlt | **unabhaengig** |
| `ar` | Text gleich V7 (`diff -w` 0 Zeilen) | 33/33 Funktionen gleich, 12 Zeilen Differenz (`tmpnam` -> `Tmpnam`) | V7, **ohne Aussage** |

## Belege je Pass

**`c2` (Hauptbefund).**
* Funktionsliste: `funcs mutos8000/userspace/c2/c20.c,mutos8000/userspace/c2/c21.c <lcc>/cmd/c2/c20.c,<lcc>/cmd/c2/c21.c` -> 42 gemeinsame Namen, Reihenfolge gleich.
  Allein beweist das nichts: beide stammen vom V7-`c2`, dessen Funktionen es ebenfalls alle gibt (V7 `c20.c/c21.c` -> dieselben 42).
  Beide haben `reducelit`/`movedat` (PDP-11-Gleitkomma/Daten) gestrichen -- erwartbar bei jeder Z8000-Portierung.
* **Mnemonikfolge** der `optab` (Bedingungssprungzeilen und `$`-Direktiven ausgenommen): `w11_vergleich.py optab mutos8000/userspace/c2/c20.c <lcc>/cmd/c2/c20.c original/unix-v7/usr/src/cmd/c/c20.c`
  -> laengste gemeinsame Teilfolge MUTOS/lcc **32** (von 45/53), MUTOS/V7 und lcc/V7 je nur **10**.  Gemeinsam ist die Folge
  `djnz  E|{  ld ldk ldir lddr  clr com inc dec neg test sra sla exts cp add sub or and set res bit mult  [MUTOS: mul ldil cpfx cpzx setmode resmode ldctl]  div ex pop push srl sll sdl sda xor`.
  V7 hat dort `bit bic bis mul ash xor ...` in anderer Ordnung.  Die gleiche Einfuegestelle von `ldk ldir lddr` hinter `ld` und die Reihe `set res bit mult div ex pop push` sprechen gegen Zufall.
  MUTOS hat gegenueber der gemeinsamen Folge sieben Eintraege **zugefuegt** (`mul ldil cpfx cpzx setmode resmode ldctl`) -- MUTOS-Zweig juenger oder lcc-Zweig gekuerzt (*Annahme*, keine Richtung belegbar).
* **Opcode-Nummern** (`c2.h`): `CBR 2`, `JMP 4`, `JSW 5`, `LABEL 6`, `DLABEL 7` in beiden Fassungen; V7 hat `CBR 2 JMP 3 LABEL 4 DLABEL 5 JSW 9`.  `regp[34]` in lcc, 36/38 Register-Slots in MUTOS (V7: 14).
  Struktur `struct node` (`op subop forw back ref labno code refc`) und `struct optab {opstring, opcode}` gleich (aber V7 hat sie auch).
* **Unterschiede** (spricht gegen Kopie, fuer getrennte Weiterentwicklung): Sprungmnemonik `jr`/`jp cc` (MUTOS) gegen `jpr cc` (lcc); Funktionskopf `E` gegen `{`;
  Abschnitte `$SECTION c_p/c_d`, `$CODE`, `$SDEFAULT` gegen `.psec .data .code`; Fehlertexte `C2: can't find %s` gegen `lpopt: can't find %s`;
  Signaturen `dest(as,sz,flt)`, `findrand(as,sz,flt)`, `savereg(ai,as,sz,np)`, `toofar(p,flag)` (MUTOS) gegen `dest(as,at)`, `findrand(as,at)`, `savereg(ai,as,at,ap)`, `toofar(ap)` (lcc);
  lcc-Debugstrings (`elim 1..17`, `dddflg`), die es in MUTOS nicht gibt.
* Statistikzeilen (`%d jumps to jumps`, `%d common seqs before jmp's`, `%d sob's added`) in beiden = V7-Text.
* Bewertung: gemeinsamer Vorfahre ist ein **Z8000-c2 mit `djnz`/`ld`/`test`/`mult`-Mnemonik und den obigen Opcodes** zwischen V7 und beiden.  Wer ihn schrieb, ist **nicht belegt**.
  *Annahme* (Plan 52 6b): Zilog-ZEUS-V7-Werkzeugkette -- stuetzt sich nur auf die Einordnung des Projektinhabers (2026-11-18); ein ZEUS-Quelltext liegt nicht vor.

**`cpp`.**
* `funcs mutos8000/userspace/cpp/cpp.c,mutos8000/userspace/cpp/yylex.c <V7>/cpp.c,<V7>/yylex.c`: 25/25, gleiche Reihenfolge; ebenso gegen `sys3/cmd/cc/pdp11` und `sys3/cmd/cc/vax/cpp`.
* Abweichungen MUTOS gegen V7 (`diff -w` 22 Zeilen in `cpp.c`, 3 in `cpy.y`): `cpy.y` `-$2 !$2 ~$2` (V7: `$1`); `dodef` `putc('\n',fout)` bei `\`+Zeilenende; `enterf==1` statt `enterf>0`;
  `symsiz 500` (V7: 400 fuer pdp11); `stsym("U8000")` statt `pdp11`.  **Diese drei Stellen stehen so im System-III-`cpp`** (`sys3/cmd/cc/pdp11/cpp.c` Zeilen 674, 842; `cpy.y` `$2`; `diff -w` MUTOS/Sys3 122 Zeilen, davon `ERRFORM`/`LINEFORM`/`#line`-Behandlung und `PWB` nicht in MUTOS).
  MUTOS-`cpp` ist also V7-`cpp` plus System-III-Fehlerkorrekturen (aelterer Zwischenstand, *Annahme*: vor Rel. 2.2, da `#line`-Zusatz fehlt).
* lcc-`cpp`: `cpy.y` `$2` und `enterf == 1` wie System III; `dodef` aber ohne `putc` -- ein `\`+Zeilenende wird zu einem Leerzeichen (`ex_blank`, `sav_passcom`, `cpp.c` Zeile 1211ff.), `symsiz` 500/2000,
  Zeichenketten `bad file for #line`, `Unexpected EOF in comment`, Release-String `~(#)C rel 6.0`; Praedefinition `u8k` statt `U8000`.  lcc folgt dem **spaeteren** System-III-`cpp`; MUTOS hat die `putc`-Fassung (Stand System III Rel. 2.2 und davor) und die Z8000-Praedefinition `U8000`.
* Bewertung: gleiche Familie (V7 -> System III), keine Z8000-spezifische Gemeinsamkeit (Praedefinition verschieden).  Kein Beleg fuer gemeinsame Vorlage ueber System III hinaus.

**`c0`/`c1`.**  Unabhaengig von lcc: lcc benutzt PCC (`cgram.y`, `trees.c`, `pftn.c`; Befehlsmuster in `stin`/`table.c`, 3088 Zeilen), MUTOS-`c1` das V7-`c1` mit `cvopt`-Tabellen (`doc/userspace/wk_w6.md`).
Aufrufkonvention: MUTOS-`c1` erzeugt `call csv` / `jp cret` (V7-Rahmenroutinen, Argumente auf dem Stack, Registervariablen r13..r8, `FP` = r14 nichtsegmentiert);
lcc-`u8k` hat kein `csv`/`cret` (0 Treffer), Rahmen mit `ldm @SP,r8,#6`, `FP := rr12`, Argumente in Registern, segmentiert (`.seg`).
Das Z8000-Backend entstand damit in MUTOS und lcc **getrennt**.

**`as` / Dialekt.**  MUTOS-`as` = Zilog `PLZ/ASM` (`doc/werkzeugkette/as_dialekt.md`).  Der lcc-Compiler schreibt dagegen einen anderen Dialekt (`.seg`, `fp := r13`, `.psec data`, `.code`, `~L1`-Ausdruecke, `jpr`), der
einen eigenen Assembler voraussetzt, und ruft ihn als `as -u -o` (dieselben Schalter wie `mutos8000/userspace/cc/cc.c` Zeile 286).  Im uebrigen WEGA-Baum (`src/lib/libc/**/*.s`, Stand "09/12/83", `87wega3.2`) steht
**PLZ/ASM** (`crt0 module`, `procedure`/`entry`/`end`, `$SECTION signal_b`, `$SDEFAULT`, `$NONSEGMENTED`, `%hex`-Zahlen) -- dieselbe Sprache und dieselbe Abschnittsbenennung `<modul>_b`/`_d` wie in MUTOS-`libc`.
Das ist eine gemeinsame **Assemblersprache** (Zilog), keine gemeinsame Assemblerquelle (der WEGA-`as` liegt nicht im Klon).  Bedingungsnamen: MUTOS-Quellen `z/nz`, WEGA-libc `eq/ult`; der `as` kennt beide.
libc: 127 der 143 Dateinamen von `mutos8000/userspace/libc` stehen auch in `WEGA/src/lib/libc` -- aber 139 auch in V7-libc; ohne Aussage.

**`ld`/`ar`/Objektformat.**  MUTOS: PDP-11-artiges a.out (Magic `E807`, Relokationswort je Wort, `doc/werkzeugkette/objformat.md`).  lcc-`lld`: COFF (`S_MAGIC`, `scnhdr`, Adressraum 0/2000_0000/4000_0000 segmentiert).  Verschieden.
MUTOS-`ld` = V7-`ld` + Z8000-Relokationsart `CALLR` (Prueftexte `CALLR : illegal destination/out of range`), `diff -w` gegen V7 186 Zeilen.

## Nachmessung der Opcode-Nummern (2026-12-17)

Gemessen: `#define NAME ZAHL` aus `mutos8000/userspace/c2/c2.h` (MUTOS), lcc `cmd/c2/c2.h` (WEGA) und `original/unix-v7/usr/src/cmd/c/c2.h` (V7) ausgezogen und je Namen verglichen
(129 / 71 / 64 Namen; MUTOS hat viele Schalter-Namen `XR*` der c2x-Gruppen, die ausser Betracht bleiben).

| Name | V7 | MUTOS | WEGA |
|---|---|---|---|
| CBR | 2 | 2 | 2 |
| JMP | 3 | 4 | 4 |
| JSW | 9 | 5 | 5 |
| LABEL / DLABEL | 4 / 5 | 6 / 7 | 6 / 7 |
| EROU | 7 | 8 | 9 |
| CLR ... SUB (12 Namen) | 11-22 | 11-22 | 12-23 |
| MUL, DIV, XOR | 26, 27, 29 | 26, 27, 29 | 27, 28, 30 |

* **Gemeinsamer Kopf:** MUTOS und WEGA ordnen die Kopfnummern gegenueber V7 gleich um (JMP 4, JSW von 9 auf 5, LABEL/DLABEL 6/7, Platz 3 frei bzw. MUTOS `JBR`).  Das ist der staerkste Beleg fuer eine gemeinsame Z8000-Zwischenstufe, aber klein (5 Nummern).
* **Rest weicht ab:** von 57 gemeinsamen Namen stimmen nur 12 in der Nummer ueberein; Bedingungsspruenge (`JLE JGE JHI` ...) und Datenblock (`BIT CODE DATA BSS`) liegen verschieden.
* **Abstand zu V7:** MUTOS = V7 in 33 von 51 gemeinsamen Namen, WEGA nur 5 von 44 (Block CLR..DIV in WEGA um 1 verschoben, `LD`=11 eingeschoben).  **Hinweis (Annahme):** MUTOS steht V7 naeher, lcc-`lpopt` hat sich weiter entwickelt; das spricht eher fuer "Zwischenstufe -> MUTOS" mit wenig Aenderung, ist aber kein Beweis fuer die Ableitungsrichtung.
* **Abstufung:** die Zahl "32 gemeinsame optab-Eintraege" des ersten Laufs (`tools/herkunft/w11_vergleich.py optab`) ist nicht neu nachgerechnet; die Mnemonikfolge kann zum Teil der natuerlichen Handbuchreihenfolge folgen (nicht geprueft).  Daher ist "gemeinsame Vorlage" **wahrscheinlich (Opcode-Kopf), nicht bewiesen**.  Unabhaengige Entwicklung nur nach Handbuch erklaert den gleichen Umbau des Kopfes schlecht, weil ein Handbuch keine internen Nummern festlegt.

## Ehrliches Fazit

* **Gemeinsame Vorlage (wahrscheinlich):** `c2` -- gleicher Umbau des Opcode-Kopfes gegenueber V7 (gemessen), Mnemonikfolge als schwaecheres Indiz; MUTOS und lcc-`lpopt` gehen vermutlich auf einen gemeinsamen Z8000-c2 zurueck.  Nicht bewiesen; Urheber unbekannt.
* **Gleiche Familie, keine Z8000-Gemeinsamkeit:** `cpp` (System-III-/V7-`cpp`), `ar`, `cc` (V7-`cc`).
* **Unabhaengig:** `c0`, `c1`, `ld`, Objektformat, Aufrufkonvention.  Das Z8000-Codegeneratorwissen wurde fuer MUTOS nicht aus lcc/PCC uebernommen.
* **Unklar:** wer die gemeinsame c2-Vorlage schrieb (Zilog/ZEUS? Annahme, nicht belegt); ob MUTOS `c0`/`c1` aus einer Zilog-V7-Linie stammen (V7-nah, aber ohne Vergleichsquelle); Richtung der Ableitung bei `c2` (MUTOS hat 7 Eintraege mehr in der optab).
* **Offen:** Vergleich mit einer ZEUS-V7- oder Zilog-Z8000-C-Quelle (nicht beschaffbar); Vergleich der Mnemonik-/Codeausgabe von lcc und MUTOS an einem gemeinsamen C-Beispiel (braeuchte Gastlauf bzw. lcc-Binary); WEGA-`as`-Binary/Zeichenketten, falls verfuegbar.
* Grenzen: Funktionsnamen der MUTOS-Seite sind teils *Annahme*-Namen (rekonstruiert); Zeichenkettenvergleiche zaehlen nur Literale >= 4 Zeichen; die System-III-Zweigordnung beim `cpp` stuetzt sich auf `original/sys3` (pdp11/vax), nicht auf einen Z8000-System-III-Stand.
