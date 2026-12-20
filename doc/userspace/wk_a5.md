# A5 (Plan 59): der Z8000-Disassembler von `adb` (`opset`) rekonstruiert -- adb bytegleich

Stand 2026-12-09, Branch `us-adb-a5` (von main bd9ec46).  Vorgaenger `wk_a4.md` (Daten, zwei Module), `wk_a3.md`, `wk_a1b.md`, `wk_a0.md`.  *Gemessen* (Befehl angegeben), sonst *Annahme*.

## 1. Ergebnis

* **Alle 8 `opset`-Funktionen sind befehlsgleich, und der gebaute `adb` ist byteidentisch mit dem Original**: `pipeline.py vergleich adb --ist neu_x` meldet
  `bytes 27754 of 27754 equal at the same offset => BYTE-IDENTICAL` (text 21490, data 6264, bss 3116), `cmp mutos8000/userspace/adb/work/bau/neu_x.bin mutos8000/userspace/adb/work/adb.orig` ohne Ausgabe (27770 B inkl. Kopf).
  Bau: `bau adb --xcc --libc alt` (532 s).  *(A4: 18536 B Text, 27754 - 3358 = Luecke; jetzt 21490.)*
* `fnvergleich.py tabelle adb -` (neuer Schalter `-`: alle 93 Funktionen gepaart, kein Platzhaltermodul mehr): 92 von 93 `G`, **5989 von 5992 Befehlen**; die einzige `A`-Funktion ist `printins`
  (185/188) -- ein **Listing-Artefakt**: der Code hinter `JR L207E` (Zweige `case 3` des FPU-Schalters, nur ueber die Schalttabelle erreicht) steht im Bau-Listing als `DW`, weil die Karte des Baus ihn nicht als Code kennt
  (`relist adb 1E10 20AE` laesst 2 Luecken).  Die Bytes sind gleich: `fnvergleich.py fdiff adb` -> `total 0` (Befehle an gleichen Adressen), **Relokationstest ohne ein einziges abweichendes Wort** (die Liste ist leer).
* Host-c2 (`c2fnvgl.py`, 0 abweichende Zeilen je Funktion, bevor ein Bau lief): alle 8 Funktionen 0 (bei `opclass` zeigt das Werkzeug 4 Zeilen `AND R2,#ADDR` gegen `AND R2,#-16384`: Normalisierung des Operanden `#C000`, kein Unterschied).
* Gastlaeufe: **3 Gastbauten** (`bau adb --xcc --libc alt`: 502 s, 532 s, 646 s; der dritte Lauf bestaetigt die Gleichheit mit den eingecheckten Quellen nach einer reinen Kommentaraenderung, `cmp` ohne Unterschied) und **2 `cc -s`-Laeufe** (c1-Ausgabe, 84 s bzw. 6 Dateien in 3 min): der erste mit allen acht Funktionen, der zweite mit vier Varianten von `opoperand`.
  Der erste Bau war bis auf **ein Byte** gleich (Offset 2A33, Sprungweite im `JR LE` von `opimm`), der zweite ist gleich.
* Aenderungen an Werkzeugen: `fnvergleich.py tabelle PROG -` (siehe oben).  `XCC_GLEICH` und `plan/59`, `README` bleiben der Hauptsitzung (A7).

## 2. Die acht Funktionen

Alle Namen sind Rollennamen (Originalnamen unbekannt, *Annahme*), 8-Zeichen-Grenze eingehalten.  Quellen: `mutos8000/userspace/adb/opset.c` (Tabellen und `printins`), `mutos8000/userspace/adb/opset2.c` (Operandtabelle, Systemrufnamen, Hilfsfunktionen).

| Adresse | Byte | Befehle | Funktion | Stand | Aufgabe |
|---|---|---|---|---|---|
| 1E10 | 670 | 188 | `printins(f,idsp,ins)` | G (Host-c2 0, Bau gleich) | sucht das Befehlswort in `optab` (Maske/Muster), FPU-Escape, Mnemonik, Suffixe, ruft `opclass` |
| 20AE | 38 | 12 | `opnextw()` | G | naechstes Befehlswort holen: `opoff += 2; return chkget(inkdot(opoff - 2), ISP)` |
| 20D4 | 1272 | 336 | `opclass(cls,sz,space,f)` | G | Operandklasse -> Modi und Feldmasken der zwei Operanden, ruft `opoperand` (ein- bis dreimal) |
| 25CC | 910 | 288 | `opoperand(sz,mode,mask,wide)` | G | gibt einen Operanden aus (18 Modi) |
| 295A | 36 | 11 | `opsign(x)` | G | druckt `-` bei negativem Wert, liefert den Betrag |
| 297E | 146 | 41 | `opreg(r,sz)` | G | Registername: `SP`/`FP`, `r%d`, `rr%d`, `rq%d`, `rh%d`/`rl%d` |
| 2A10 | 160 | 47 | `opimm(mask,sz,w,n)` | G | Sofortoperand `#%x` / `#` + `psymoff` |
| 2AB0 | 126 | 44 | `opcond(x)` | G | Flagnamen `C Z S V` (Bits 7..4), mit Komma |

Summe 3358 B, 967 Befehle.

## 3. Geklaerte Fragen aus A4/A3

* **Einheit von `op_len`**: sie ist **keine Laenge**, sondern ein **Groessencode**, der unveraendert an `opclass`/`opoperand` und von dort an `opreg` und `opimm` geht (`op_len` heisst im Quelltext weiter so; im Kommentar steht die Deutung):
  1 Byte, 2 Wort, 3 Langwort, 5 Quad (`opreg` druckt `r`, `rr`, `rq`, `rl/rh` nach diesem Code), 4 = Byte oder Wort je nach Bit 8 des Befehlsworts (`printins`: `b` anhaengen, Code 1, sonst 2),
  6 = Gleitkomma: Groesse aus dem Tiefnibble des zweiten Worts (0 und 4 -> 7 ohne Suffix, 1 -> 8 mit `s`, 3 -> 9 mit `d`), 7 = ohne Groesse.  `opoff` zaehlt die Bytes des Befehls (Start 2, +2 je Wort).
* **`hexpfx`** (output.c) wird in `printins` **gesetzt** (1 am Anfang) und **geloescht** (0 am Ende; `error()` loescht es ebenfalls, A3); `opoperand` Modus 4 (absolute Adresse) loescht es um den `psymoff`-Aufruf und setzt es wieder.
  Folge: `printdbl` schreibt in Ausgaben des Disassemblers `%` statt `#` vor Hexzahlen; die Mnemonik-Formate (`#%x`) tragen das `#` selbst.  Am Ende setzt `printins` auch `dotinc = opoff` (Befehlslaenge in Bytes fuer das naechste `dot`).
* **Die sechs Commons** (A4): `opmode` (Adressart fuer `psymoff`: 7 = `DSYM`, bei jp/call/ldr 2 = `ISYM`), `opspace` (das Argument `idsp` von `printins`, nicht ein Puffer), `opoff`, `opseen` (zweites Wort in `opcur` gueltig), `opins` (erstes Wort, `unsigned`), `opcur` (zweites Wort, `unsigned`).
  `unsigned` ist gemessen: Rechtsschiebungen sind `SRL`/`SDL`, der Vergleich `(opins & 0xF) < 8` ist `JR NC`.  `opbuf[10]` (7834) ist eine `static char`-Puffer fuer verkuerzte Namen von Blockbefehlen (`outi` -> `oti` + `r`, `soutd` -> `sotd` + `r`).
* **`SC #n` mit Systemrufnamen**: Klasse 0x5F (`sc`) hat in der Operandtabelle den Modus 14; `opoperand` druckt `systab[w & 0xFF].sy_name` (Namen aus A4).  Die Argumentzahl `sy_nargs` liest der Disassembler nicht (*Annahme*: von `printtrace`/anderen Teilen ungenutzt oder Rest der V7-Tabelle).

## 4. Aufbau des Dekoders

### 4.1 Operandtabelle und Modi
`struct opnd { od_class; od_w[4] }` (62F4): `od_w[0]`, `od_w[1]` = **Modus** des ersten und zweiten Operanden, `od_w[2]`, `od_w[3]` = **Feldmaske** (0xF0, 0xF, 0xF00, 0xC, 0xFFFF/-1 = der Operand ist das naechste Befehlswort, 0 = nicht benutzt).  Ein Modus -1 oder -2 setzt `opclass` aus dem Befehlswort ein.
Modi von `opoperand` (`switch (mode)`, Faelle 1..18, Quelltextreihenfolge wie im Original, die Tabelle 6618 hat 18 Eintraege):

| Modus | Ausgabe |
|---|---|
| 1 | Register `opreg(f, sz)` mit `f = (w & mask) >> n` |
| 2 | `@SP`, `@FP`, `@r%d` (indirekt) |
| 3 | Sofortwert: `opimm`; bei `sz == 3` Langwort (zwei Woerter) `#` + `psymoff` |
| 4 | absolute Adresse `psymoff(leng(w), opmode, "")` mit `hexpfx = 0` |
| 5 | indiziert `%x(FP)` / `%x(r%d)` (Betrag ueber `opsign`) |
| 6 | `r%d(#%x)` (Basis plus Sofortwert) |
| 7 | `r%d(r%d)` (Basis plus Register) |
| 8 | Bedingungscode `condnam[f]` |
| 9 | Steuerregister `ctlnam[opins & 7]` |
| 10 | Flagnamen `opcond(opins)` |
| 11 | Interruptart `vi`, `nvi`, `nvi,vi` (`opins & 3`) |
| 12 | relative Adresse: `shorten(dot) + f + opoff`, `f` mit Vorzeichen aus 12 bzw. 8 Bit (`jr`, `calr`, `djnz`: Faktor -2 bzw. 2) |
| 13 | `#%x` mit `(w & 0xF) + 1` (Zaehler von `inc`/`dec`/`ldk`/Verschiebungen) |
| 14 | Systemrufname |
| 15 | `f%d` (FPU-Register) |
| 16, 17 | FPU-Rundungsmodus, FPU-Flags (`fpnam[]`, ein Feld von 20 Namen ab 5872; A4 hatte es in zwei Felder geteilt) |
| 18 | `user` |
| sonst | `def %x` |

### 4.2 Quellformen, die das Original erst bytegleich machen (alle am Host-c2 gesucht, ein c1-Lauf fuer alle)
1. **`opclass`, Schalter ueber `((opins & 0xC000) >> 14) + (opins & 0xF)` (Faelle 2, 4, 5, 6, 10, 12, 13 -> Tabelle 65FC mit 12 Eintraegen, `SUB #2` ist der kleinste Fall)**: die gemeinsamen Enden
   (`mask1 = 0xF0` fuer 6/12/13, `mask2 = 0xF00; mode2 = 15` fuer 6/12/13, `mode1 = 15; mask1 = 0xF00` fuer 4/5) sind nur mit **`goto`** auf die Reihenfolge des Originals zu bringen: ohne `goto` behaelt c2 das Ende im *ersten* Block (`comjump`: der spaetere Block springt zurueck), das Original hat es im *letzten* Block
   (Faelle 6 und 12 springen vorwaerts, Block `mode1 = 5` liegt vor dem Anfang von Fall 13).  Vier Versuche am c1-Text (von Hand veraendert, dann Host-c2): Grundform ohne `goto` 14 abweichende Zeilen (davon 4 Normalisierungsartefakt, siehe 1), Zweige von Fall 13 vertauscht 26, letztes `break` weg 14, Fallreihenfolge umgekehrt 66; mit `goto` am c1-Text 4 (= nur das Artefakt), und die daraus geschriebene Quelle ergab im Gast-c1 dasselbe.  *Annahme*: das Original ist von Hand so geschrieben; belegt ist nur, dass diese Quellform denselben Code ergibt.
2. **`opimm`**: `v = w` steht **im Zweig `v > 0xF0` und im `else` von `if (sz == 1)`**, nicht danach (der Bau 1 war nur dort um ein Byte falsch: `JR LE` sprang hinter eine Zuweisung zu weit).
3. **`opoperand` Modus 12**: `w = shorten(dot) + f + opoff` (die Schreibweisen `(INT)dot`, `(unsigned)dot` und `w = dot; w += f; w += opoff` gehen auch; ohne Verkuerzung wertet c1 `f + opoff + dot` in anderer Reihenfolge aus).
4. **Modus 5**: `if ((t = (opins & mask) >> n) == 14)` (der Vergleich laeuft auf dem Ergebnisregister R2, nicht auf R11).
5. **Registervariablen**: in `opoperand` liegt die Variable `n` (anfangs der Parameter `wide`) in R10, nach drei Registervariablen `w` (R13), `f` (R12), `t` (R11): `register INT n = wide;` (*Annahme*: ein `register`-Parameter bekaeme R13 wie `ins` in `printins`; die Initialform `register INT n = wide;` ist die einfachste, die R10 ergibt).
   In `printins` ist `ins` ein `register`-Parameter (R13) und `p` ein Register (R12).
6. **`psymoff(leng(w), ...)`**: das Langwort wird aus `unsigned` nullerweitert (`PUSH R13; PUSH #0`) -- das V7-Makro `leng` aus `defs.h`; so ist auch ein vorzeichenbehafteter `int v` in `opimm` zu erklaeren.
7. **Zeichenketten** in der Reihenfolge des Quelltexts (A4-Befund bestaetigt: `""`, `f%d`, `@SP`, ... `def %x`, dann `SP FP %d`, dann `#%x ""`), **nicht `static`**: die Tabellen aus `opset.c` werden in `opset2.c` per `extern` benutzt.
8. Die **Kommentare** im Quelltext sind englisch; die Namen (`opmode`, `opclass`, `clsa/clsb`, `m1f0`, ...) sind erfunden.

### 4.3 `printins` im Ueberblick
Tabellensuche `(opins & op_mask) == op_code` (`optab`, 137 Eintraege plus Nullsatz); der Eintrag `"f"` (Klasse 0) ist der FPU-Escape: zweites Wort holen, `fpoptab` durchsuchen (Sonderfall `fcp`/`fcpx` ohne `f`-Bit: naechster Eintrag).
Sonderfaelle: `ldctl` (Richtungsbit), `djnz`/`dbjnz` (Bit 7), Klasse 0x40 (Blockbefehle mit zweitem Wort, Wiederholungsbit -> `r` und Verkuerzung des Namens), Klassen 0xD, 0x18, 0x2D, 0x2E (`opmode = 2`), Groessencode (siehe 3) und das Suffix `b`/`s`/`d`; dann `prints(name)`, Tabulator, `opclass`.
Unbekannter Befehl: `kein code %x\n` (deutscher Text im Original), Rueckgabe 0.

## 5. Beweisstand
* Bytegleiches Abbild (siehe 1); Befehle je Funktion gleich; Relokationstest leer; Datenteil und bss gleich (aus `vergleich`: alle 27754 B).
* Der erste Bau (Quelle nach der c1-/Host-c2-Arbeit, vor der Korrektur von `opimm`): 27753/27754 B, ein Byte Sprungweite; das zeigt, dass das Verfahren (Host-c2 an der c1-Ausgabe) die Befehlsfolge trifft, die Sprungweiten aber an `fdiff`/Bytevergleich sehen muss (`c2fnvgl` normalisiert Sprungziele).

## 6. Offene Punkte
* **Gasttest**: nicht noetig fuer die Gleichheit -- `adb` ist byteidentisch mit dem Original, ein Lauf im Gast muesste dasselbe Programm mit sich vergleichen.  Ein Funktionstest des Disassemblers (`?i`) bleibt als Test der *Bedeutung* der Benennungen (Modi) denkbar, nicht der Bytes.
* **`XCC_GLEICH` / 55 von 55**: Eintrag `adb` und Dokumentation (plan/59, README) macht die Hauptsitzung; `bau adb --xcc --libc alt` + `vergleich` ist reproduzierbar (siehe 1).
* Die Deutung der Modi, Masken und der Namen ist *Annahme* aus dem Code; sie ist nicht gegen eine Z8000-Befehlsreferenz geprueft (Bytes sind der Beweis, nicht die Benennung).  Die `goto`-Form (4.2.1) ist die einzige unnatuerliche Quellform; ob das Original sie so hatte, ist offen.
* Der Kommentartext von `opset.c`/`opset2.c` wurde nach dem zweiten Bau geaendert; der dritte Bau (646 s) ist wieder byteidentisch.

## 7. Befehle
* Bau und Vergleich: `K1520EMU=/home/olliy/projects/a5120emu python3 -I tools/userspace/pipeline.py bau adb --xcc --libc alt`, dann `... pipeline.py vergleich adb --ist neu_x`.
* Tabelle: `FNV_VAR=neu_x python3 -I tools/userspace/fnvergleich.py tabelle adb -`; Befehle je Adresse: `... fnvergleich.py fdiff adb`.
* Quellformsuche: c1-Ausgabe im Gast (`cc -s`), dann am Host `mutos8000/userspace/c2/work/host/c2 IN.s OUT.s` und `c2fnvgl.py OUT.s NAME --adr HEX --prog adb --grenze 53F2` (Abschnittsnamen auf 8 Zeichen: `opoperan`).
  Der Gastlauf braucht fuer `adb` die flachen Kopfdateien (`mutos8000/kernel/h/{types,param,dir,reg,user}.h`, V7 `setjmp.h`): `fnvergleich.py snip adb` kennt sie nicht, Hilfsskript im Scratchpad (nicht im Repository).
