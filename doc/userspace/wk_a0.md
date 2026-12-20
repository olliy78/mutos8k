# A0 (Plan 59): Triage des Debuggers `adb`

Programm: Diskette `bin`, Pfad `adb` (27770 B; text 21490 = 0x53F2, data 6264, bss 3116; Abbild ohne Kopf 27754 B = 0x6C6A, `flag 1`).  V7-Vorlage: `original/unix-v7/usr/src/cmd/adb/`.
Messwerkzeuge: `pipeline.py karte/--check adb`, `z8kdis` (Karte, `--pruefen`) und Host-Skripte im Scratchpad (nicht im Repository): eine Kopie von `z8kdis.h`, die bei jeder Ueberlappung die Adressen nennt;
die Funktionsliste/Zuordnung ueber `tools/userspace/wk_w0.py` mit von Hand gesetzter Dateiliste; die Datenauswertung (Verweis je Zeichenkette auf die Funktion).  Alles *gemessen*, ausser wo *Annahme* steht.  Kein Gastlauf.

## 1. Karte sauber (gemessen)

`python3 -I tools/userspace/pipeline.py --check adb` -> `adb: text 21490 data 6264, 123 functions, 21 libc names; OK` (vorher FAIL: Ueberlappung 28, nicht kanonisch 3, Marken mitten im Befehl 19).
`karte adb --ablegen`: `Einstiege 1213, ungueltig 0, Ueberlappung 0, nicht kanonisch 0, Marken mitten im Befehl 0`; Code **21490 B = der ganze Text** (6677 Befehle); `z8kdis --karte k.txt --pruefen adb.raw`: 27754 Bytes, **0 abweichend**.
Neu: `mutos8000/userspace/adb/karte_extra.txt` (27 `ohne`, 5 `code`, 8 `dwc`); `k.txt`, `adb.lst` neu erzeugt.

* **27 `ohne`** (falsche Einstiege aus `--vorschlaege`): 18 Konstanten/Datenwoerter, die in die Mitte eines Befehls fallen (`1C08 2032 2102 210C 225E 2578 2800 2900 3220 3538 3644 382E 3878 3920 3A00 3F20 40A0 41E2`);
  7 Einstiege 2 Byte hinter einem 4-Byte-Befehl (`PUSH @R15,%0004(R14)` u. a.: das zweite Wort wurde als Opcode gelesen: `1500 2400 2846 3820 3A20 3700 2A00`); `1F80` (Mitte von `INC %FFEA(R14),#1`) und `2062` (Mitte von `LD %FFF2(R14),#9` bei `2060`).
  Regel wie bei `as` (W7a): die hoehere der beiden Adressen ist der falsche Einstieg; belegt durch Rundlauf und 0 Ueberlappungen, nicht durch Lesen jeder Stelle (*Annahme* fuer die Einzelfaelle).
* **8 `dwc`** fuer die Schalttabellen im Datenteil (`LD R1,Lxxxx(Rn)` + `JP @R1`; Bereichsschalter k+1 Eintraege, Hash-Schalter `DIV RR2,#n` n Eintraege): `5538` (10, `exform` 14E0), `5F42` (5, `printins` 2038),
  `65FC` (12, 2210), `6614` (2, 2336), `6618` (18, 26AC), `67F0` (53, `printf` 2DAC), `6876` (3, `subpcs` 33C4), `6910` (8, `printtrace` 35EE).  Die uebrigen `JP @R1` stehen in `csv` (53E2).
* **5 `code`** fuer toten Code im Text: `2060` (Befehl, den das falsche `2062` verdeckte; Ziel der Tabelle 5F42), `206C` (`JR` hinter `JR`), `5226` (uebersprungenes Wort hinter `JR` in `fork`), `52CE` (ungerufenes libc-`_brk`),
  `5324` (totes `CALR` in `signal`).  Danach hat der Text 0 Byte Nicht-Code; unerreicht bleiben nur 6050 B im Datenteil (Zeichenketten, Tabellen).

## 2. Funktionen, libc, Modulgrenzen

**Funktionsliste** (`mutos8000/userspace/adb/v7zuordnung.txt`): 93 Funktionen von 0030 bis 4CC7 aus den `call csv`-Einstiegen und Aufrufzielen (`wk_w0.py zuordnung` mit V7-Dateien in Linkreihenfolge, danach von Hand korrigiert:
`2B2E`/`2B5E` sind `eqstr`/`length`, nicht `length`/-).  Davor `0000-002F` = `crt0` (48 B, `argc/argv/environ`-Anlauf; libc-Glied).

**Linkreihenfolge** (gemessen am Binary): V7 baut mit `cc -o adb -i *.o`, die Shell sortiert: `access command expr findfn format input main message opset output pcs print runpcs setup sym`.
Genau diese Reihenfolge steht im Binary; `dummy.c` ist nicht gelinkt (sonst doppelte `subpcs`/`delbp`/`endpcs`).  `message.c` hat keine Funktion, nur Daten (Abschnitt 4).  Die Funktionsfolge **innerhalb** jedes Moduls
ist die der V7-Datei.  V7 hat 90 Funktionen, 88 davon stehen im Binary; es fehlen `opset.c:branch` und `print.c:printfregs` (Fliesskomma-Register); 8 Funktionen im Binary haben kein V7-Gegenstueck (alle in `opset`).

**Klassen** (heuristisch wie W0: Zeichenketten und Aufrufform, *keine* Zeilenpruefung): *gleich* = gleiche Literale, 71 Funktionen (7962 B); *abweichend* = Literale anders (Hex statt Oktal, `%8t` statt `%16t`, Fliesskomma gestrichen),
14 Funktionen (8302 B); *eigen* = kein V7-Gegenstueck (Z8000), 8 Funktionen (3358 B).  Also **85 Funktionen V7-nah, 8 eigen**.  `printins` steht bei *eigen*: der V7-Name stimmt, der Inhalt ist ein Z8000-Dekoder.
*gleich* heisst nur "gleiche Zeichenketten und Aufrufform"; ob `cc -O` aus dem V7-Text dieselben Befehle erzeugt, klaert A1.

### Module (Code- und Datenbereiche; *gemessen* aus Funktionsfolge und Datenverweisen)

| Modul (V7-Datei) | Code | Funktionen | Daten | Herkunft |
|---|---|---|---|---|
| crt0 | 0000-002F | 1 | -- | libc-Glied |
| access | 0030-02A9 | 6 | 53F2-5405 | V7-nah |
| command | 02AA-085D | 1 | 5406-551F | V7-nah (Formate hex) |
| expr | 085E-1103 | 13 | 5520-5537 | V7-nah (ohne Fliesskomma) |
| findfn | 1104-123F | 1 | -- | V7-nah |
| format | 1240-19F5 | 5 | 5538-55EB | V7-nah (hex, ohne Fliesskomma) |
| input | 19F6-1B7B | 6 | 55EC-55ED | V7-nah |
| main | 1B7C-1E0F | 6 | 55EE-55FD | V7-nah |
| message | -- | 0 | 55FE-5859 | V7-nah (`version` geaendert) |
| opset | 1E10-2B2D | 8 | 585A-67E9 (3984 B) | **eigen** (Z8000), V7-Name `printins` |
| output | 2B2E-33B1 | 16 | 67EA-687B | V7-nah (ohne `ecvt`) |
| pcs | 33B2-35D5 | 1 | 687C-68A3 | V7-nah (`%8t`) |
| print | 35D6-3F4D | 6 | 68A4-6B3B | V7-nah (MUTOS-Registerlage, hex) |
| runpcs | 3F4E-45AB | 11 | 6B3C-6BAB | V7-nah |
| setup | 45AC-494F | 4 | 6BAC-6BD9 | V7-nah |
| sym | 4950-4CC7 | 9 | 6BDA-6BF1 | V7-nah |
| libc | 4CC8-53F1 | 21 Namen + `ctime`-Glied | 6BF2-6C69 | libc |
| BSS | -- | -- | 6C6A-7895 (3116 B) | -- |

Begruendung der Grenzen (*gemessen*): (a) die Funktionsfolge ist die V7-Dateifolge (Tabelle unten); (b) Literale und initialisierte Variablen jedes Moduls liegen zusammenhaengend in Linkreihenfolge im Datenteil
(je Zeichenkette der Verweis auf die Funktion: erste Verweise `access` 53F4, `command` 5406-5515, `expr` 5520, `format` 5538-55E8, `message` 562E.., `opset` 585A.., `output` 67EA.., `pcs` 6876.., `print` 68A4.., `runpcs` 6B3C.., `setup` 6BAC.., `sym` 6BDA..);
(c) Belege aus V7: `eqformat[128]="x"` bei 5408 und `stformat[128]="x\"= \"^i"` bei 5488 sind V7-`command.c` mit `'x'` statt `'o'`; `6BAC` = `endhdr = &corhdr[512]`, `6BAE/6BB0` = `symfil/corfil` mit `a.out`/`core` (V7-`setup.c`);
`67EE` = `printptr = printbuf` (V7-`output.c`; `6ED8` = `printbuf` im BSS).  Bei Modulen ohne eigene Literale (`findfn`, `input`, `main`) folgt die Datengrenze nur der Reihenfolge (*Annahme*); ebenso die Zuweisung von `55EC`
(ein Byte `0A`, von vielen Modulen gelesen, = `lastc = EOR`) an `input` und von `5406` (ein initialisiertes Wort) an `command`.

### libc-Glieder (gemessen, `adb.namen` + Aufrufgraph)

Erstes Glied `cuexit` bei `4CC8` (`exit` mit `fakcu` = schwaches `_cleanup`), letztes `csv` 53D6 (mit `cret` bis 53F1).  21 Namen per Signatur: `cuexit 4CC8 (14)`, `fakcu 5154 (2, weak)`, `setjmp 5156 (64, mit longjmp 5166)`,
`stty 5196 (52, mit gtty 51B0)`, `close 51CA`, `creat 51DE`, `execl 51F4`, `execv 520A`, `fork 521E`, `ioctl 5238`, `lseek 524E`, `open 5264`, `ptrace 527A`, `read 5294`, `sbrk 52AA (60, mit brk 52CE)`, `signal 52E6 (142)`,
`time 5374 (36, mit ftime 538A)`, `wait 5398`, `write 53B2`, `cerror 53C8`, `csv 53D6`.  Nicht per Signatur gefunden, aber nach Aufrufgraph und Zeichenketten sicher libc: das **`ctime`-Glied 4CD6-5153** (`ctime` 4CD6,
`localtime` 4CEE (ruft `ftime`), 4DD8, `gmtime` 4E20, `asctime` 4FBA mit `SunMonTue..`/`JanFeb..`, `dysize` 50E0, `ct_numb` 5100; die Namen von 4DD8/4E20/50E0/5100 sind *Annahme*), Daten 6BF2-6C69.
`adb` zieht weder `printf`/`doprnt` noch `str*` noch `malloc` aus der libc (eigenes `printf`/`prints` in `output`).

## 3. Funktionstabelle mit Modulzuordnung

Klasse: *gleich* / *abweichend* = V7-nah (Heuristik, s. o.), *eigen* = MUTOS-Eigenbau.  Bemerkung: Zeichenketten nur im Binary / V7-Text fehlt, "eigene Aufrufe n/m" = Zahl eigener Aufrufe Binary/V7.
"nur im Binary: `x"= "^i`" bei `command` ist der geaenderte Vorgabe-Format-Text (V7 `o"= "^i`).

| Adresse | Bytes | Modul | V7-Funktion | Klasse | Bemerkung |
|---|---|---|---|---|---|
| 0030 | 30 | access | put | gleich |  |
| 004E | 36 | access | get | gleich |  |
| 0072 | 30 | access | chkget | gleich |  |
| 0090 | 386 | access | access | gleich |  |
| 0212 | 122 | access | chkmap | gleich |  |
| 028C | 30 | access | within | gleich |  |
| 02AA | 1460 | command | command | abweichend | Formate hex (`x"= "^i`), `:%8t` statt `:%16t` |
| 085E | 316 | expr | expr | gleich |  |
| 099A | 214 | expr | term | gleich | eigene Aufrufe 9/10 |
| 0A70 | 1018 | expr | item | abweichend | `no floating operations`; eigene Aufrufe 32/36 |
| 0E6A | 62 | expr | readsym | gleich |  |
| 0EA8 | 82 | expr | lookupsym | gleich |  |
| 0EFA | 50 | expr | hexdigit | gleich |  |
| 0F2C | 72 | expr | convdig | gleich |  |
| 0F74 | 32 | expr | digit | gleich |  |
| 0F94 | 50 | expr | letter | gleich |  |
| 0FC6 | 88 | expr | symchar | gleich |  |
| 101E | 62 | expr | varchk | gleich |  |
| 105C | 66 | expr | chkloc | gleich |  |
| 109E | 102 | expr | eqsym | gleich |  |
| 1104 | 316 | findfn | findroutine | gleich |  |
| 1240 | 340 | format | scanform | abweichend | `%.8s:%8t` statt `%16t` |
| 1394 | 1274 | format | exform | abweichend | Fliesskomma-Formate gestrichen, `%8m`, 8/16-Formate; eigene Aufrufe 28/45 |
| 188E | 212 | format | unox | gleich |  |
| 1962 | 92 | format | printesc | gleich |  |
| 19BE | 56 | format | inkdot | gleich |  |
| 19F6 | 32 | input | eol | gleich |  |
| 1A16 | 30 | input | rdc | gleich |  |
| 1A34 | 146 | input | readchar | gleich |  |
| 1AC6 | 38 | input | nextchar | gleich |  |
| 1AEC | 40 | input | quotchar | gleich |  |
| 1B14 | 104 | input | getformat | gleich |  |
| 1B7C | 38 | main | round | gleich |  |
| 1BA2 | 30 | main | chkerr | gleich |  |
| 1BC0 | 42 | main | error | gleich |  |
| 1BEA | 46 | main | fault | gleich |  |
| 1C18 | 482 | main | main | gleich | eigene Aufrufe 14/13 |
| 1DFA | 22 | main | done | gleich |  |
| 1E10 | 670 | opset | printins | eigen | V7-Name, Z8000-Rumpf (Tabellen 58D0/5E2A, Schalter 5F42) |
| 20AE | 38 | opset | - | eigen | naechstes Befehlswort holen (`inkdot`+`chkget`) |
| 20D4 | 1272 | opset | - | eigen | Operandklassen-Dekoder (ruft 25CC) |
| 25CC | 910 | opset | - | eigen | Operandausgabe (`f%d @SP @FP @r%d #%x`), Gegenstueck zu `paddr` |
| 295A | 36 | opset | - | eigen | Vorzeichen-Helfer (druckt `-`, negiert) |
| 297E | 146 | opset | - | eigen | Registername ausgeben (`r%d`, rr, rl/rh, SP/FP) |
| 2A10 | 160 | opset | - | eigen | Sofortoperand `#%x` |
| 2AB0 | 126 | opset | - | eigen | Bedingungs-/Flagnamen (7x `printc`) |
| 2B2E | 48 | output | eqstr | gleich |  |
| 2B5E | 40 | output | length | gleich |  |
| 2B86 | 300 | output | printc | gleich |  |
| 2CB2 | 16 | output | charpos | gleich |  |
| 2CC2 | 28 | output | flushbuf | gleich |  |
| 2CDE | 692 | output | printf | abweichend | `no floating operations` (kein `ecvt`); eigene Aufrufe 17/20 |
| 2F92 | 84 | output | printdate | gleich | eigene Aufrufe 1/0 (`ctime`) |
| 2FE6 | 22 | output | prints | gleich |  |
| 2FFC | 18 | output | newline | gleich |  |
| 300E | 72 | output | convert | gleich |  |
| 3056 | 148 | output | printnum | gleich |  |
| 30EA | 238 | output | printoct | gleich |  |
| 31D8 | 382 | output | printdbl | gleich |  |
| 3356 | 28 | output | iclose | gleich |  |
| 3372 | 36 | output | oclose | gleich |  |
| 3396 | 28 | output | endline | gleich |  |
| 33B2 | 548 | pcs | subpcs | abweichend | `breakpoint%8t`, `stopped at%8t` statt `%16t` |
| 35D6 | 1962 | print | printtrace | abweichend | Hex-Formate, `%8X:%8t%-8x,...`, `no floating operations` |
| 3D80 | 186 | print | printmap | abweichend | `%s%12t` fehlt |
| 3E3A | 98 | print | printregs | abweichend | `%s%8t%x%8t` statt `%o` |
| 3E9C | 68 | print | getreg | gleich |  |
| 3EE0 | 82 | print | printpc | abweichend | `:%8t` statt `:%16t` |
| 3F32 | 28 | print | sigprint | gleich |  |
| 3F4E | 32 | runpcs | getsig | gleich |  |
| 3F6E | 354 | runpcs | runpcs | abweichend | Debugtext ` continue %d %d` fehlt |
| 40D0 | 72 | runpcs | endpcs | gleich |  |
| 4118 | 194 | runpcs | setup | gleich | eigene Aufrufe 6/7 |
| 41DA | 122 | runpcs | execbkpt | abweichend | Debugtext `exbkpt: %d` fehlt |
| 4254 | 300 | runpcs | doexec | gleich | eigene Aufrufe 3/4 |
| 4380 | 38 | runpcs | scanbkpt | gleich |  |
| 43A6 | 50 | runpcs | delbp | gleich |  |
| 43D8 | 108 | runpcs | setbp | gleich |  |
| 4444 | 218 | runpcs | bpwait | gleich |  |
| 451E | 142 | runpcs | readregs | gleich |  |
| 45AC | 526 | setup | setsym | gleich | eigene Aufrufe 4/5 |
| 47BA | 246 | setup | setcor | gleich | eigene Aufrufe 2/3 |
| 48B0 | 60 | setup | create | gleich |  |
| 48EC | 100 | setup | getfile | gleich |  |
| 4950 | 38 | sym | longseek | gleich |  |
| 4976 | 70 | sym | valpr | abweichend | `+%x` statt `+%o` |
| 49BC | 132 | sym | localsym | gleich |  |
| 4A40 | 96 | sym | psymoff | abweichend | `+%x` statt `+%o` |
| 4AA0 | 218 | sym | findsym | gleich |  |
| 4B7A | 88 | sym | nextsym | gleich |  |
| 4BD2 | 78 | sym | symset | gleich |  |
| 4C20 | 90 | sym | symget | gleich |  |
| 4C7A | 92 | sym | symread | gleich | eigene Aufrufe 1/0 |

V7-Funktionen ohne Gegenstueck im Binary: `opset.c:branch`, `print.c:printfregs`.

## 4. Datenteil (53F2-6C69; gemessen aus Listing und Abbild, Feldnamen der Tabellen sind *Annahme*)

| Bereich | Inhalt |
|---|---|
| 53F2 | Fuellwort `0000`, danach Modul `access` |
| 53F4-5405 | `not in write mode` (access) |
| 5406-5407 | ein initialisiertes Wort (command, *Annahme* Besitzer) |
| 5408-5487 / 5488-5507 | `eqformat[128]` = `"x"` / `stformat[128]` = `x"= "^i` (V7: `'o'`); 5509-551F Zeichenketten `=`, `:%8t`, `=%8t`, `:`, `%8t`, `adb\n` |
| 5520-5537 | `no floating operations` (expr, `item`) |
| 5538-554B | Hash-Schalttabelle `exform` (10 Zeiger); 554C-55E7 Zeichenketten von `scanform`/`exform`: `%.8s:%8t`, `%8m`, `:%8t`, `%-8u %-16U %-8o %-8x %-16X %-24Y %-8q %-16Q %-8o %-16O %-8d %-16D`, zweimal `no floating operations` (5556, 55C1), `/bin/sh` 55D8, `@%c` 55E8 |
| 55EC-55ED | `0A` (`lastc`, *Annahme*) |
| 55EE-55FD | `main`: `-w`, `-m`, `%s\n`, `adb\n` |
| **55FE-5859** | **message.c**: `\nVERSION MUTOS8000<TAB>DATE 1985 May 29 16:37:44\n` (55FE-562D), danach in V7-Reihenfolge die 30 `MSG`-Texte von `bad modifier` (562E) bis `bad core magic number` (5844-5859).  `MSG` ist `char[]` (`mode.h:18`): die Aufrufer schieben die Adresse (`PUSH #562E`), nicht den Inhalt einer Zeigervariablen |
| **585A-67E9** | **opset (Z8000-Disassembler)**, 3984 B, unten |
| 67EA-687B | output: `67EA/67EC` Zaehler, `67EE` `printptr = printbuf`, `67F0-6858` Schalttabelle von `printf` (53 Zeiger), `685A` `no floating operations`, `6871` `%s` u. a. |
| 687C-68A3 | pcs: `%d: killed`, `breakpoint%8t`, `stopped at%8t`, Hash-Tabelle 6876 (3 Zeiger) |
| 68A4-6B3B | print: `reglist` 68A4-68EB (Paare `{Namenszeiger, Offset}`, Namen `ps pc sp fp r13 .. r0` bei 6920-695A, Abschluss 0), `signals[]` ab 68EE (`hangup interrupt quit illegal instruction ...` 695B-6A0B), Formate 6A0C-6B35 (`? map`, `/ map`, `%8X:%8t%-8x,%-8x,%-8x`, `b1 = %-16Q` ...), `:%8t` 6B36; Schalttabelle 6910 (8) |
| 6B3C-6BAB | runpcs: Meldungen (`%s: running`, `cannot execute`, `cannot open`, `cannot create`, `cannot set breakpoint:`, ` - core dumped`) |
| 6BAC-6BD9 | setup: `endhdr = &corhdr[512]` 6BAC, `symfil` 6BAE -> `a.out` 6BB2, `corfil` 6BB0 -> `core` 6BB8, Fehlertexte |
| 6BDA-6BF1 | sym: `%.8s`, `+%x` (zweimal) |
| 6BF2-6C69 | libc `ctime`: Monatslaengen 6BF2, Zeitzonendaten, `Day Mon 00 00:00:00 1900\n`, Tag-/Monatsnamen 6C2C/6C42 |

**opset-Daten im Einzelnen** (gemessen; Feldnamen *Annahme*):

* **585A** `dbjnz` (Zeichenkette vor den Tabellen; V7 hat sie nicht).
* **5860-58C7** Zeigertabellen auf Namen im Namensbereich: Steuerregister 5860 (`"" flags fcw refresh psapseg psap nspseg nsp`), 5870 `user`, Rundungsmodi 5872 (`rn rz rp rm`), FPU-Flags 587A (`inv fov .. un .. dz inx .. nan .. ix`),
  Zahlen 589A-58A4, **Bedingungscodes 58A6** (16 Zeiger: `f lt le ule ov mi eq ult "" ge gt ugt nov pl ne uge`).
* **58D0-5E1F Opcode-Tabelle A**: 136 Eintraege zu 10 B `{Opcode, Maske, Klasse, Namenszeiger, Laenge}` (`7A00 FFFF 005D "halt" 0002`, `7B08 FFFF 005D "mset" 0002`, ...), Nullsatz 5E20-5E29; letzte Namen `ex adc sbc rrdb rldb ld`.
* **5E2A-5F37 Tabelle B**: 27 Fliesskomma-Eintraege gleicher Form (`fsetmode fldbcd fldiq .. fadd fsub fmul fdiv fneg fcpzx`), Nullsatz 5F38-5F41.  (`adb` streicht die Fliesskomma-*Register*, die Z8000-FPU-Mnemonik bleibt.)
* **5F42-5F4B** Schalttabelle von `printins` (5 Zeiger); **5F4C-62E5** Namensbereich: Flags, Bedingungen, alle Mnemonik-Namen (`flags .. calr .. ldps ldm sdl sda ... fcpzx`).
* **62E6** `kein code %x\n` (**deutsch**, einzige deutsche Meldung).
* **62F4-64FB Operandtabelle**: 52 Eintraege zu 10 B `{Klasse 0A..5F, 4 Operandworte}` (Masken wie `FFFE 0000 00F0 0F00 007F`).
* **64FC-65FB Systemrufnamen**: 64 Paare `{Argumentzahl, Namenszeiger}` (`0 clearsig, 1 exit, 0 fork, 3 read, 3 write, 2 open ...`), Namen 663C-678C bis `chroot`, `62`, `63`.  V7 hat die Tabelle in `opset.c` (PDP-11-Systemrufe); Nummern und Namen sind die von MUTOS (`clearsig` an Stelle 0).
* **65FC-663B** Schalttabellen 65FC (12 Zeiger), 6614 (2), 6618 (18) -- Operandklassen im Dekoder `20D4`/`25CC`.
* **678D-67E9** Operandformate: `f%d @SP @FP @r%d nvi,vi nvi #%x %x(FP) %x(r%d) r%d(# %x) r%d(r%d) def %x`, `#%x` (**hexadezimal** statt V7 `%o`, `(%s)+`, `-(%s)`).

## 5. Auffaelligkeiten (gemessen)

* Das Binary hat **genau die V7-Linkreihenfolge**; keine Funktion steht ausserhalb ihres Moduls.  `dummy.c` ist nicht gelinkt.
* **Fliesskomma raus, Z8000-FPU-Namen drin**: `no floating operations` steht fuenfmal (expr 5520, format 5556 und 55C1, output 685A, print 6A31); `printfregs` fehlt, `ecvt` wird nicht gerufen; die FPU-Mnemonik (Tabelle B) bleibt.
* **Hex statt Oktal, halbe Spaltenbreite**: `%8t`/`%8m`/`%-8x` statt `%16t`/`%-16o` in `exform`, `scanform`, `printtrace`, `printregs`, `printpc`, `subpcs`; Vorgabeformate `x`.
* **Registerlage in `print`**: Registernamen `ps pc sp fp r13 .. r0` (`reglist` 68A4, Offsets negativ, `FFFD`..`FFF3`) -- das ist die Rahmenlage, die A2 messen muss.
* **Systemrufnamen/-nummern sind die von MUTOS** (`clearsig` an Stelle 0, `exece`, `ftime`, `umask`, `chroot`), nicht die V7-Tabelle.
* Die einzige deutsche Meldung ist `kein code %x\n` (62E6).
* `adb.strings` fuehrt Zeichenketten, die mit `\n` beginnen (`\nVERSION ...`), nicht als solche (Erkennung ab 3 druckbaren Zeichen am Anfang); fuer die Datenbereiche wurde daher das Abbild direkt gelesen.
* Der Eigenbau ist klein: **8 Funktionen, 3358 B Code und 3984 B Daten**, alle in `opset`; alle uebrigen Module sind V7-Gliederung mit Hex-/Fliesskomma-Aenderungen.

## 6. Empfehlung fuer A1 (*Annahme*, begruendet)

1. **Geruest in Linkreihenfolge** unter `mutos8000/userspace/adb/` (`access command expr findfn format input main message opset output pcs print runpcs setup sym`, kein `dummy`), je Datei aus dem V7-Text, Abweichungen mit `/* Differs from V7: ... */`;
   `opset.c` zunaechst als Platzhalter (8 Funktionen + Tabellen).  **`message.c` ist der leichteste erste Schritt**: reine Daten, Reihenfolge und Texte sind bekannt (V7-Text mit geaendertem `version`, 55FE-5859, 30 `MSG`).
2. **Zuerst die 71 Funktionen der Klasse *gleich*** je Modul mit `cc -O` bauen und gegen die Karte vergleichen (`fnvergleich.py`): `access`, `input`, `main`, `findfn`, `output` (ohne `printf`), `sym`, `setup`, `runpcs` sind die besten Kandidaten (kleine Funktionen, wenig Formattext).
3. **Danach die 14 abweichenden** (Hex-Formate, `%8t`, `no floating operations`): `exform` (1274 B), `printtrace` (1962 B), `printf` (692 B) sind die dicken.  `printtrace`/`reglist` brauchen die Registerlage aus A2.
4. **`opset.c` zuletzt** (A4 Daten, A5 Dekoder): Tabellen A/B/Operand/Systemrufe liegen als `{Opcode, Maske, Klasse, Name, Laenge}`-Reihen fest (Abschnitt 4); die Namen stehen in einem Block 5F4C-62E5.  Der Compiler legt Literale
   in Auftretensreihenfolge ab; die Tabellen mit Zeichenkettenzeigern sind also als Initialisierer mit Literalen in Tabellenreihenfolge zu schreiben, die Namenszeiger zeigen dann auf diesen Block (zu pruefen).
5. **Vorsicht:** (a) `-i` (getrennte I&D) ist im MUTOS-Kernel nicht lauffaehig (`exp_ldi.md`); das Original ist `flag 1`, also ohne `-i` bauen.  (b) V7-`defs.h`/`mac.h` sind Makros (`IF/THEN/FI` u. a.) und gehen durch das `cpp` des Gastes;
   `L_INT` ist `long` (4 B).  (c) Schalttabellen: Hash-Schalter bei 2/3/8/10 Faellen, Bereichsschalter bei 5/12/18/53; Tabellengroesse und -lage haengen an der `switch`-Reihenfolge der Quelle, mit der ersten Funktion nachpruefen.
   (d) Der ausgelieferte `c2` haengt bei Modulen mit mehr als ~10 KB initialisierter Daten (as); `opset` hat nur 4 KB, `message`/`print` weniger, `noopt` je Modul dort wohl nicht noetig (*Annahme*).

## 7. Nicht geprueft

* Keine Funktion Zeile fuer Zeile mit dem V7-Text verglichen (A1); *gleich* = Literale und Aufrufform.
* Die Namen der `opset`-Hilfsfunktionen sind Rollenbeschreibungen, keine Quellnamen; die Feldnamen der Tabellen sind geraten.
* Die Zuordnung der Daten von `findfn`, `input`, `main` und die von `55EC`, `5406` folgt aus der Reihenfolge, nicht aus einem eigenen Literal.
* Kein Gastlauf: das Verhalten von `adb` im Gast wurde nicht ausprobiert.
* Die Host-Hilfsskripte (z8kdis-Kopie mit Ueberlappungsausgabe, Datenauswertung) liegen im Scratchpad und nicht im Repository.
