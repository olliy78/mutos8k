# A4 (Plan 59): die Daten von `opset` bytegleich an Originaladresse

Stand 2026-12-09, Branch `us-adb-a4` (von main 3c7f368).  Vorgaenger `wk_a0.md` (Datengliederung), `wk_a2.md` (Systemrufe), `wk_a3.md`.  *Gemessen* (Befehl angegeben), sonst *Annahme*.

## 1. Ergebnis

* **data 6264 B und bss 3116 B des Baus sind gleich dem Original** (Kopf von `bau/neu_x.bin`: text 18536, data 6264, bss 3116; Original 21490 / 6264 / 3116).
  Messung: `bau adb --xcc --libc alt` (Bau `neu_x`, 421 s), `pipeline.py vergleich adb --ist neu_x`.
* **Datenteil Wort fuer Wort gegen das Original** (Skript im Scratchpad, nicht im Repository): von 3132 Woertern sind **2719 gleich**, **376 weichen um genau 0B8A ab** (= 2954 = 21490 - 18536, der Textunterschied: Zeigerworte auf Zeichenketten und Daten), und **37 sind Zeiger auf Code** (die Schalttabellen 5F42 [5], 65FC [12], 6614 [2], 6618 [18]; ihre Ziele liegen im Platzhalter-Code).  Keine andere Abweichung.  Im `opset`-Bereich 585A-67E9 (3984 B): 273 Zeigerworte mit Delta 0B8A (209 Namenszeiger der Befehls-/Registertabellen + 64 Systemrufnamen), 37 Schalttabellenworte, **alle anderen 1682 Worte gleich**.
* `fnvergleich.py tabelle adb` (FNV_VAR=neu_x): **85 von 85 Funktionen ausserhalb `opset` G**, 5025/5025 Befehle; **Relokationstest: ein einziges Delta, `0B8A x1310`** in den Funktionen.  Die Deltas 1C5E/1C6A/1C74 aus A3 sind weg: Code, Daten und bss hinter `opset` liegen jetzt bis auf die Textverschiebung des fehlenden Dekoders richtig (die 12 B Commons vor `digitptr` und der 10-B-Puffer vor `ctime` sind da).
* Eine Werkzeugaenderung: `fnvergleich.py entfalschen` kannte nur ein einwortiges `DW` vor einem falschen Einstieg; neu auch zweiwortig (`DW %1602,%FFFF` = Anfang von `ADDL RR2,#FFFFFFFC`, `printtrace` +3A9E).  Ohne die Aenderung stand `printtrace` auf `A` (588/589, Listing-Artefakt des neuen Layouts).
* Gastbauten: **1** (`bau adb --xcc --libc alt`, 421 s).  Der erste Versuch brach vor dem Gast ab (`c2xc0_c2.bin` fehlte im frischen Worktree), zaehlt nicht.

## 2. Befund: `opset` sind zwei Module (gemessen)

Der Zeichenkettenpool eines Moduls liegt **hinter seinen Daten und Schalttabellen** (c0 schreibt die Literale in eine eigene Datei, c1 haengt sie ans Ende; wie bei `as`, `wk_w7d.md`).  In `opset` liegt aber der Operandtabelle 62F4 *hinter* einem Pool:

| Bereich | Inhalt |
|---|---|
| 585A | `char dbjnz[] = "dbjnz"` (6 B, Inline-Zeichenkette, nicht im Pool) |
| 5860-589A | 29 Namenszeiger: Steuerregister (8, ab 5860, erster `""`), `user` (5870), Rundungsmodi `rn rz rp rm` (5872), FPU-Flags (16, 587A) |
| 589A-58A6 | sechs `int`: `3 4 1 2 5 1` (`opclass` liest 589A und 58A0) |
| 58A6-58C6 | 16 Bedingungsnamen `f lt le ule ov mi eq ult "" ge gt ugt nov pl ne uge` |
| 58C6-5E2A | Befehlstabelle A: **137** Eintraege zu 10 B + Nullsatz (A0 zaehlte ab 58D0: 136; der erste Eintrag bei 58C6 `{0E00,3E00,0,"f",0}` ist ein Sonderfall) |
| 5E2A-5F42 | Befehlstabelle B (FPU): 27 Eintraege + Nullsatz |
| 5F42-5F4C | Schalttabelle von `printins` (5 Worte) |
| 5F4C-62E6 | Pool: die Namen der 209 Zeiger oben **in Tabellenreihenfolge, jeder Zeiger eine eigene Zeichenkette** (kein Zusammenlegen, auch `""` je Zeiger; Skriptprobe: Zeiger 1:1 lueckenlos aufeinanderfolgend, endet exakt bei 62E6) |
| 62E6-62F4 | `kein code %x\n` (Literal in `printins`) |
| --- | **Modulgrenze** (Text 1E10-20AD = `printins` gehoert zu Modul 1; 20AE-2B2D zu Modul 2) |
| 62F4-64FC | Operandtabelle: 52 Eintraege zu 10 B |
| 64FC-65FC | Systemrufnamen: 64 Paare `{Argumentzahl, Zeiger}` |
| 65FC-663C | Schalttabellen von `opclass` (12 und 2 Worte) und `opoperand` (18) |
| 663C-678C | Pool der 64 Systemrufnamen (`clearsig` ... `63`) |
| 678C-67EA | Literale der Funktionen: `""`, `f%d @SP @FP @r%d nvi,vi vi nvi #%x "" "" %x(FP) %x(r%d) r%d(# %x) r%d(r%d) def %x`, dann in `opreg` `SP FP %d`, in `opimm` `#%x ""`, dann 1 Fuellbyte (gerade Adresse) |

Folgerung: **Modul 1** = Tabellen + `printins` (Daten 585A-62F4), **Modul 2** = Operandtabelle, Systemrufnamen und die sieben Hilfsfunktionen (Daten 62F4-67EA).  Es gibt keine andere Erklaerung fuer "Pool, dann Tabelle" (c1 `pswitch`/`EOFC`: ein Modul hat genau einen Pool am Ende).  Dateinamen sind Annahme: `opset.c` und `opset2.c` (Linkreihenfolge in `link.txt`; die Originalnamen sind unbekannt; sie muessen zwischen `message` und `output` sortieren).
Die Tabellen sind **nicht `static`**: Modul 2 greift auf Modul 1 zu (Zeiger auf `ctlnam`, `condnam`: `opoperand` liest 5860, 5870, 5872, 58A6).

## 3. bss (gemessen)

* **Commons 6F5A..6F65** (6 Worte, Reihenfolge der Deklaration = Adressreihenfolge; Namen *Annahme* nach Gebrauch in `printins`): `opmode` (6F5A, 7 bzw. 2 gesetzt), `opbufp` (6F5C, Zeiger auf den Puffer), `opoff` (6F5E, +2 je Wort), `opseen` (6F60, 0/1), `opins` (6F62, das dritte `printins`-Argument?), `opcur` (6F64).  Sie stehen in Modul 1 (Commons werden in Symbolreihenfolge der ersten Nennung vergeben, `ld.c` "Assign common locations"; Modul 1 liegt vor `output`).
* **Puffer 7834..783D (10 B)**: `static char opbuf[10]` im Modul.  Begruendung (`ld.c`: `borigin = corigin + csize`): Commons zuerst, dahinter die modul-eigenen bss in Linkreihenfolge; 782E/7830 sind Commons von `sym`, 7832 das bss von `crt0`, danach der Puffer von `opset`, dann `ctime` (783E).  Ein Common waere vor `digitptr` gelandet.  Bestaetigt durch den Bau: bss 3116 und alle Worte hinter dem Puffer mit gleichem Delta.
* `hexpfx` (67EC, `output.c`) bleibt wie in A3 und wird in `printins` (A5) gesetzt.

## 4. Tabellenaufbau (Felder aus den Daten; Bedeutung *Annahme*, A5 muss sie bestaetigen)

**Befehlstabelle** `struct opent { op_code; op_mask; op_class; op_name; op_len }` (5 Worte): Befehl passt, wenn `(Wort & op_mask) == op_code`.  Haeufigste Masken: `FE0F` 26x, `FF0F` 23x, `3E00`/`3F00` je 15x, `FF00` 12x, `FFFF` 6x (feste Befehle).  `op_len`: A: 0 (1x), 1 (5), 2 (44), 3 (21), 4 (65), 5 (1); B: 3, 5, 6, 7 (3/11/10 Eintraege).  Die Einheit ist unklar (Bytes passen fuer A: `halt` 2, `ld R,#imm` 4; ungerade Werte und 7 sprechen dagegen) -- *offen fuer A5*.
Klassencodes (`op_class`), jeweils Mnemonik der Eintraege (Reihenfolge der Tabelle):

* 0x0B `com neg test tset clr testl dab extsb ...`; 0x0C `ldk res set bit` (Sofortbit); 0x0D `jp`; 0x0E `tcc`; 0x0F `inc dec`;
* 0x14 `cpl addl subl ldl multl mult divl div` (Registerpaare/lang); 0x15 `add sub or and xor cp ld lda ...` (13 Eintraege, die Zweioperandenbefehle); 0x16 `ldl ld`; 0x17 `ldps`; 0x18 `call`; 0x19 `pushl push`; 0x1A `pop popl`;
* 0x1F `djnz`; 0x20 `ldb`; 0x21 `jr`; 0x22 `calr`;
* 0x29-0x2E Ladebefehle mit Adressierungsart: `ld ldl lda ldr ldar ldrl` (Basis-/Index-/relative Adressen);
* 0x33 `sll slll sla slal push`, 0x34 `rl rr rlc rrc`, 0x35 `ld cp`, 0x42 `sdl sda sdal sdll` (Schiebe-/Rotierbefehle);
* 0x3D/0x3E `ldm`, 0x3F `res set bit`; 0x40 `sini outi souti ind sind outd soutd ini ...`, 0x41 `cpi cpir cpd cpdr`, 0x43 `trib ... trtdrb`, 0x44 `cpsi cpsir cpsd cpsdr` (Blockbefehle);
* 0x47-0x4A `in sin out sout`; 0x51/0x52 `ldctlb ldctl`; 0x53 `mreq`; 0x5B `setflg resflg comflg`; 0x5C `di ei`; 0x5D `halt mset mres iret mbit nop`; 0x5E `ret`; 0x5F `sc`.
Tabelle B (FPU): Klassen 0x0A (16: `fldbcd fldiq fldtl fldtq fldil fabs fcp fcpx ...`), 0x10 `fldm`, 0x11 `fclr fcpz fremstep fcpzx`, 0x12 `fcpf fcpfx`, 0x1B `fsettrap frestrap`, 0x1C `fsetmode`, 0x1D `fldctl`; Masken `F0F0` 19x, `F0FF` 7x, `FFF0` 1x.

**Operandtabelle** `struct opnd { od_class; od_w[4] }` (5 Worte): Schluessel ist der Klassencode (0x0A..0x5F, 52 Eintraege, **nicht sortiert**: `0A..12 14..1D 33 34 35 3D 3E 42 1F 20 21 22 29..2E 40 41 43 44 3F 47 48 49 4A 51 52 53 5B 5C 5D 5E 5F`).  Die vier Woerter sehen aus wie Masken/Feldwerte fuer Operandfelder des Befehlsworts (Beispiele: `0B: FFFF 0000 00F0 0000`, `0C: FFFF 0003 00F0 000F`, `15: 0001 FFFF 000F 00F0`, `5F: 000E 0000 00FF 0000`): `00F0`/`000F`/`0F00` sind Registerfelder (Nibble), `FFFF`/`FFFE` "ganzes Wort/unbenutzt" (*Annahme*).  Die Deutung gehoert zu A5 (`opclass` 20D4 liest die Tabelle).

**Systemrufnamen** `struct sysnam { sy_nargs; sy_name }`: Index = Systemrufnummer von MUTOS, 0 = `clearsig`, 1 `exit` ... 59 `exece`, 60 `umask`, 61 `chroot`; unbelegte Nummern heissen `"38" "39" "40" "45" "49".."53" "55".."58" "62" "63"` (Zahl als Text).  Die Namen stammen aus der V7-Tabelle (`wk_a2.md` 2.6: 61 von 64 stimmen mit `sysent.c` ueberein).

## 5. Platzhalter und was sie verschieben

Die acht Funktionen bleiben Platzhalter; damit die Daten stimmen, tragen sie das, was das Layout braucht:

* `printins`: `switch` mit 5 Tabellenworten (Faelle 0 und 4: Direktschalter von 0 bis 4 -> 5 Worte, `c11.c pswitch`: Bereich <= 3 x Faelle), Literal `kein code %x\n`.
* `opclass`: zwei `switch` mit 12 (Faelle 0,1,2,11) und 2 Worten (Faelle 0,1); `opoperand`: `switch` mit 18 Worten (Faelle 0-4 und 17) und die 17 Formatliterale als `printf("...")`-Rufe in der Poolreihenfolge; `opreg`, `opimm`: ihre Literale.
* Folge: Bau-Text 18536 B, Original 21490 B, Luecke 2954 B (A3: 3278; die Platzhalter sind um 324 B groesser).  Das einzige Relokationsdelta ist deshalb **0B8A** statt 0CCE/1C5E/1C6A/1C74.
* Die 37 Schalttabellenworte zeigen auf Platzhalter-Code und weichen in jedem Fall ab, bis A5 den Dekoder rekonstruiert (dann gleich bis auf die Textverschiebung).

## 6. Offene Punkte

* Meist *Annahme*: Namen aller Tabellen, Strukturfelder und der sechs Commons; die Zweiteilung in zwei Quelldateien (Originalnamen unbekannt; die Reihenfolge `opset`, `opset2` im Link ist durch Adressen belegt, nicht der Name).
* **Quellform der Tabellen**: ob die Originaltabellen `char *`-Zeiger mit Literalen (so gebaut, bytegleich bis auf Zeiger) oder Strukturen waren, ist an den Daten nicht unterscheidbar; die Schreibweise ist die einfachste, die dieselben Bytes ergibt.  Ob `ctlnam`/`usrnam` im Original ein Feld waren, ist offen (gleiche Bytes).
* Kein Gasttest des gebauten `adb`; `noopt` war fuer keines der beiden Module noetig (`c2` lief mit 3,2 KB / 2,3 KB Daten durch).
* `hexpfx` wird noch von niemandem gesetzt (A5).

## 7. Empfehlung fuer A5

1. `printins` (1E10, 670 B) und die sieben Hilfsfunktionen auf die Tabellen stuetzen: `optab`/`fpoptab` lineare Suche `(w & op_mask) == op_code`; `opclass` (20D4) mit `opndtab` (62F4) und `clsnum` (589A); die Literale und die drei Schalter stehen schon, sie duerfen beim Ersetzen der Platzhalter nicht die Reihenfolge der Literale in der Datei aendern.
2. Beim Ersetzen die Poolreihenfolge pruefen: Literale in `opset2.c` in der Reihenfolge der Funktionen `opoperand`, `opreg`, `opimm`; `kein code %x` bleibt das letzte Literal von Modul 1.
3. Pruefen mit `fnvergleich.py tabelle adb` und dem Relokationstest: sobald der Text 21490 B ergibt, muss er "kein Delta" melden; Daten dann `data 6264` ganz gleich (die 37 Schalttabellenworte gehen auf gleich, wenn die Faelle stimmen).
4. Die Einheit von `op_len` (Bytes oder Worte?) und die Bedeutung der Operandwoerter am Dekoder ablesen (Listing 20D4-25CB); die A5-Aufgabe `opoperand` (25CC) liest die Formate `f%d @SP @FP @r%d ...`.
