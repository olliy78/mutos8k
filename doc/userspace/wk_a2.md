# A2 (Plan 59): Schnittstelle `adb` <-> MUTOS-Kernel gemessen, Header und Funktionen angeglichen

Stand 2026-12-09, Branch `us-adb-a2` (von main `e8206c8`).  Alles *gemessen* (Beleg angegeben), sonst *Annahme*.
Quellen der Messung: Kernel `mutos8000/kernel/c/{sig,trap,sys1,machdep}.c`, `mutos8000/kernel/h/{user,param,reg,proc}.h`, `mutos8000/kernel/conf/sysent.c`, `mutos8000/kernel/asm/ref/{low,daten}.s`;
adb-Listing `mutos8000/userspace/adb/adb.lst` (Adressen des Originals), Originalabbild `work/adb.raw`; `include/a.out.h` und `include/signal.h` der Diskette `usr`
(gelesen mit `uspace.platte_holen`, d. h. `k1520disktool get`).

## 1. Ergebnis in Kuerze

* Alle Schnittstellenwerte des Listings sind am Kernel belegt (Tabelle 2); keine offen ausser den unter 6 genannten.  Die vorlaeufigen Werte aus A1 (`reglist`-Offsets, `USIZE 4`, Klick 256) haben sich **bestaetigt**.
* **Breakpoint** `BPT = 0x7C06` (privilegierter Befehl, Kernel `trap` Fall `2+USER` -> `SIGTRC`); a.out-Magics `E807/E811/E805` (nicht `E707`), `setsym` kennt kein `0410`/Rundung, Datenabbild immer ab 0.
* **Registerlage** = Wortindex vom Ende des 0x400-Byte-`u`-Blocks: `r0..r7 -13..-6, sp -5, ps -3, pc -1`; `r8..r14 -23..-17` (von `csv` am Eingang von `trap()` gerettet).  Kernel-`regloc[]` bestaetigt es.
* **Funktionen angeglichen:** `findroutine` (neu: Z8000-`CALL`-Erkennung), `runpcs` (SINGLE-Zweig), `execbkpt`, `setbp`, `readregs`, `printregs`, `setsym`, `setcor`, `main` (Option `-m`, `magic` unsigned).
  **G-Funktionen 64 -> 73 von 85** (+8 `opset`-Platzhalter), Befehle gleich (Funktionen des Originals, `opset` mit 967 Befehlen als 0) 4716 -> **4837 von 5992**, ohne `opset` 4716/5025 (93,9 %) -> **4837/5025 (96,3 %)**.
  Modul `runpcs` 11 von 11 G, `setup` 4 von 4, `findfn` 1 von 1.
* 2 Gastbauten (Normalbau `bau adb`, 372 s und 392 s), keiner schlug fehl.

## 2. Schnittstellenwerte mit Beleg

### 2.1 `ptrace` (Systemruf 26)

| Wert | Messung | Beleg |
|---|---|---|
| Rufnummer, Argumente | 26, **4 Argumente in der Reihenfolge Anfrage, pid, Adresse, Daten** (V7-libc tauscht sie); Rueckgabe = erster Rueckgabewert (R4) | `sysent.c` 26 = `4, 0, ptrace`; `mutos8000/kernel/c/sig.c ptrace`; Listing `_ptrace` 527A: `LDM R0,%0004(R14),#4 ; CLR %7894 ; SC #1A ; JP C,cerror ; LD R2,R4` (`%7894` = `errno`) |
| Anfragen | `SETTRC 0, RIUSER 1, RDUSER 2, RUREGS 3, WIUSER 4, WDUSER 5, WUREGS 6, CONTIN 7, EXIT 8, SINGLE 9` (alle wie V7) | `procxmt` `case 0..9` in `sig.c`; Aufrufe in `runpcs.c`/`access.c`: `PUSH #0004` (WIUSER) 41F6, `#0009` (SINGLE) 421A, `#0008` (EXIT) 40E6, `#0003` (RUREGS) 455E |
| Adressierung I/D | **kein getrennter I-Raum**: 1 und 2 lesen dasselbe Wort (`fuword`), 4 und 5 schreiben dasselbe Wort; 4 macht zusaetzlich das Text-Segment beschreibbar (`estabur ..6`) und setzt `XWRIT` | `sig.c procxmt` (`case 1`/`case 2` laufen zusammen, Kommentar "MUTOS: no separate I and D space") |
| Adressbreite, Wortigkeit | Adresse 16 Bit (`int`), Datum 16-Bit-Wort; Leseanfrage liefert das Wort ab der geraden Adresse; `adb` liest bei ungerader Adresse das Wort bei `adr&~01` und das naechste (`access.c`) | `sig.c ptrace`: `int addr` ("16-bit user addresses"); Listing `access` 0090: `ptrace(pmode,pid,shorten(adr&~01),value)` |
| `RUREGS 3`/`WUREGS 6` | Lesen/Schreiben des `u`-Blocks bei **Byte**-Offset `< 0x400` (`((int*)&u)[i>>1]`); Schreiben nur auf die 16 Register (`regloc[]`), das Statuswort `ar0[10]` (Kernel loescht 0x4800, setzt 0x1000) und `u_fparea` | `procxmt` `case 3`/`case 6`; adb ruft mit `2*(512+roffs)` (Listing `readregs` 4528..454E: `SLA #1`, `ADD #0200`; `command` 079A) |
| `CONTIN 7` / `SINGLE 9` | Adresse = neuer PC, ausser sie ist 1; Datum = zuzustellendes Signal; `SINGLE` setzt zusaetzlich Bit 0x0800 im gesicherten Statuswort (`ar0[10] |= 0x800`), der Trace-Trap (`trap` Fall `3+USER`) loescht es wieder und meldet `SIGTRC` | `procxmt` `case 9`/`case 7`; `trap.c` `case 3+USER`; adb `runpcs`: `ptrace(runmode,pid,userpc,execsig)`, `userpc=1` = "dort weiter" |
| Anhalten / Status | gestoppter Prozess liefert `wait`-Status `(Signal<<8)|0177`; Kern: Bit 0200 | `sys1.c` wait: `(fsig(p)<<8)|0177`; `sig.c psig`: `n += 0200` bei `core()`; adb `bpwait` (`stat&0177 != 0177`, `stat>>8`, `stat&0200`) unveraendert V7 |

### 2.2 Breakpoint

| Wert | Messung | Beleg |
|---|---|---|
| `BPT` | **0x7C06**: privilegierter Befehl im Benutzermodus; Kernel `trap` `case 2+USER`: `ident == 0x7C06 -> SIGTRC` (0x7C04 -> `SIGEMT`, 0x7C05 -> `SIGIOT`) | `trap.c`; Listing `setbp` 4402 und `execbkpt` 4230: `PUSH @R15,#%7C06` als Datum des `WIUSER` |
| gesicherter PC | adb sucht den Haltepunkt bei **PC-2**; der Kernel aendert den PC bei diesem Trap nicht | Listing `runpcs` 4000..4008 (`DEC R3,#2 ; scanbkpt`); `trap.c` (kein `pc +=`) -- *Annahme:* die Z8001 sichert den PC hinter dem Befehl; nur durch adb belegt, nicht am Emulator geprueft |
| Einzelschritt ueber Haltepunkt | steht der PC auf einem Haltepunkt, setzt `runpcs` den Lauf als `CONTIN` fort (und danach wieder `SINGLE`), damit der `BPT`-Befehl nicht als Schritt ausgefuehrt wird | Listing `runpcs` 3FAE..3FCE, 40A2..40AC |

### 2.3 Registerlage (Wortindex relativ zum **Ende** des 0x400-Byte-Blocks `u`; Byte-Offset fuer `ptrace` = `2*(512+Index)`)

Kernel (`trap(dev, ident, r0..r7, sp, xx, ps, pcseg, pc)`, `u_ar0 = &r0`; `trap.c` Kopf, `sig.c` `procxmt`: `u_ar0[10]` = Statuswort, `u_ar0[12]` = PC, `u_ar0[8]` = SP):

| Register | `u_ar0[]` | Index vom Ende | Byte-Offset im Block | Kernel-`regloc[i]` (`daten.s` 88CC) | adb `reglist` (68A4) |
|---|---|---|---|---|---|
| r0 .. r7 | 0..7 | -13 .. -6 | 0x3E6 .. 0x3F4 | 0..7 | `FFF3` (r0) .. `FFFA` (r7) |
| sp (r15) | 8 | -5 | 0x3F6 | 8 | `FFFB` |
| (Wort `xx`) | 9 | -4 | 0x3F8 | -- | nicht benutzt |
| ps (FCW) | 10 | -3 | 0x3FA | `regloc[16]` = 0x0A (Sonderfall in `procxmt`, nicht in der Schleife ueber 16) | `FFFD` |
| (Segment des PC) | 11 | -2 | 0x3FC | `regloc[17]` = 0x0B | nicht benutzt |
| pc | 12 | -1 | 0x3FE | `regloc[18]` = 0x0C | `FFFF` |
| r8 .. r13 | -10 .. -5 | -23 .. -18 | 0x3D2 .. 0x3DC | `F6..FB` | `FFE9` (r8) .. `FFEE` (r13) |
| r14 (Rahmenzeiger) | -4 | -17 | 0x3DE | `FC` | `FFEF` (`fp`) |

r8..r14 liegen nicht im Eingangsrahmen, sondern sind die von `csv` (`LDM @R15,R8,#7`, Kernel `low.s` und adb `53D6`) am Eingang von `trap()` gerettete Kopie.  Das gilt, weil `trapent` (030E) r8..r14 nicht anfasst;
`trap.c` nennt den Rahmen "dev 4, ident 6, Register ab 8" (r14-relativ) -- das passt zu `fp` = `ar0[-4]`.  Zwei Woerter (`ar0[-3]`, `ar0[9]`) und der Segmentteil des PC sind ungenutzt (*Annahme* zur Bedeutung; adb braucht sie nicht).
`reglist` hat 18 Eintraege und einen Abschlusseintrag `0,0` (68EC); `printregs` und `getreg` laufen bis zum Nullzeiger (gemessen, `printregs` `TEST @R13`, `getreg` `TESTB @R2`), `readregs` liest die 18 per Zaehler.
`USERPS`/`USERPC` (V7-Byteoffsets von PS/PC) kommen im Listing nicht vor (kein `0x3FA`/`0x3FE`); die Werte sind jetzt `2*(512-3)` und `2*(512-1)`, ungenutzt.

### 2.4 `user`-Block und Kernbild

| Wert | Messung | Beleg |
|---|---|---|
| Groesse | 0x400 Byte = `USIZE 4` Klicks zu 256 Byte; `ctob(x) = x<<8` | `sig.c core`: `u_count = 0x400`; `procxmt`: `i >= 0x400` verboten; adb `setcor` 47D4/47E6 (`#0400`), `SLL #8` bei 47F0/47FE |
| von adb gelesene Felder | **nur** `u_tsize` (+0xA8, Listing 47EC `LD R3,%7012` = `corhdr`+0xA8), `u_dsize` (+0xAA, 47FA) und `u_ex[0]` (+0x118, 488E `CP R0,%7082`) | `mutos8000/kernel/h/user.h`; `corhdr` = 6F6A.  `u_ssize` (+0xAC) wird **nicht** mehr gelesen; V7 las es fuer `stksiz` |
| `u_ar0`, `u_signal`, `u_comm` | adb liest sie nicht (Register ueber das Blockende, siehe 2.3) | kein Zugriff im Listing |
| Kernbild-Aufbau | `core()` schreibt: 0x400 Byte `u`; dann `u_dsize<<8` Byte Datensegment ab Adresse 0; dann Stack von `(gesicherter SP & 0xFF00)` bis 0x10000 | `sig.c core` (0D56): `u_base=&u,u_count=0x400`; `u_count = u_dsize<<8` ab 0; `s = u_ar0[8]&0xFF00 ; u_count = 0-s` |
| adb-Abbildung | Daten ab 0 (`datmap.b1 = 0`), `f1 = 0x400`; Stack `b2 = 0x10000 - stksiz`, `f2 = 0x400 + e1`; `stksiz = 0x10000 - (SP & 0xFF00)` | Listing `setcor` 4806..4880 (`LDL #00010000 ; endhdr[-5] & FF00 ; SUBL`) |
| Text im Kern | `u_tsize` ist 0: der Kernel faltet bei `E807` den Text in die Daten (`ex[2] += ex[1]; ex[1] = 0`), daher `txtsiz = 0` in `setcor` und `datmap.e1 = (E807 ? txtsiz : b1) + datsiz` | `sys1.c getxfile`; Listing 4832 (`CP #E807`) |
| Klick bei `u_*size` | 256 Byte | `sys1.c`: `ds = btoc(...)`, `ctod2(0x100 - (sp>>8))`; `core()`: `u_dsize<<8` |

### 2.5 a.out-Kopf, Magics, Symbole

| Wert | Messung | Beleg |
|---|---|---|
| Kopf | 8 Worte `magic text data bss syms entry unused flag` = 16 Byte (`struct exec`) | `include/a.out.h` der Diskette; Listing `setsym` 45CA..45E4 (`read(fsym,txthdr,16)`) |
| Magics | `A_MAGIC1 0xE807`, `A_MAGIC3 0xE811`, `A_MAGIC4 0xE805` (kein `A_MAGIC2`); adb akzeptiert genau diese drei (`CP #E807/#E811/#E805` 45F2..45FE) | `a.out.h`; **`E707`** (grosser 40-Byte-Kopf, Bit 8) kennt nur der Kernel (`sys1.c getxfile`), adb nicht |
| Abbildung `?` | nur `E807` hat Text und Daten in einer Karte (`e1 = symbas`, `f2 = 16`), die beiden anderen `e1 = txtsiz`, `f2 = 16 + e1`; **`b2 = datbas = 0` immer** (kein `round()`, kein `0410`-Zweig; `TXTRNDSIZ` ungenutzt) | Listing 4640..46A8 |
| Symbol | `struct nlist`: `n_name[8], n_type, n_unused, n_value` = **12 Byte**; `n_type`: `N_UNDF 0, N_ABS 1, N_TEXT 2, N_DATA 3, N_BSS 4, N_TYPE 0x1F, N_EXT 0x20`; `SYMTYPE`: Aussentest `>040` (nicht `>=041`) | `a.out.h`; Listing 4618 (`DIV #000C`), 477C (`CP #0020 ; JR GT`) |
| Symbolgroesse | Wert 16 Bit (`unsigned`); `sizeof(struct symslave)` = 4 | Listing 46E2..46E8 (`SLA #2`) |
| `-m` | Option `-m` (String 55F3, setzt Datenwort 55EE auf 1) erzwingt `magic = 0` (Datei roh, `txtmap.e1 = maxfile`) | Listing `main` 1DA8..1DBC, `setsym` 4604..460A -- Bedeutung aus dem einzigen Gebrauch abgeleitet (*Annahme*) |

### 2.6 Signale und Systemrufnummern, die adb benutzt

* Signalnamenstabelle `signals[]` (68F0, 16 Eintraege 0..15) stimmt in Nummer und Namen mit `mutos8000/kernel/h/param.h` ueberein (`SIGHUP 1 ... SIGTRM 15`, `SIGTRC 5` = "trace/BPT", `SIGSEG 11` = "memory fault").  Der Kernel kennt `NSIG 17`, also auch Signal 16; `signals[16]` waere bereits das erste Wort der Schalttabelle von `printtrace` (6910) -- *Befund:* ein Stopp mit Signal 16 druckte Muell (V7 hat dasselbe Verhalten).  `MAXSIG 20` wird nirgends benutzt.
* Systemrufe in den libc-Gliedern von adb (Listing, `SC #n`) gegen `sysent.c`: exit 1 (`cuexit` 4CD4), fork 2, read 3, write 4, open 5, close 6, wait 7, creat 8, time 13 (0x0D), break 17 (`sbrk`), seek 19 (`lseek`), ptrace 26, sig 48 (`signal` 0x30), ioctl 54 (0x36, `stty`/`gtty`), exece 59 (0x3B, `execl`/`execv`): alle gleich `sysent.c`.
* Namenstabelle des Disassemblers (`opset`, 64FC, 64 Paare Argumentzahl/Name, 0 = `clearsig`): gegen `sysent.c` verglichen: **61 von 64 gleich** (Nummer und Argumentzahl); Abweichungen nur 31 `stty` und 32 `gtty` (Kernel: `nosys`) und 40 (Tabelle "40" mit 0 Argumenten, Kernel `nosys` mit 1) -- die Namen stammen also aus der V7-Tabelle, nicht aus dem MUTOS-`sysent`.  Fuer A4/A5.

## 3. Aenderungen am Quelltext (Commit `A2: ...`, jede mit `/* Differs from V7 ... */` bzw. Beleg im Kommentar)

* `defs.h`: Kopfkommentar a.out-/Kernbild-Aufbau; `A_MAGIC1/3/4`; `BPT 0x7C06` (war `03`); `USERPS/USERPC`; Kommentar je `ptrace`-Anfrage; `FROFF ((int *)4)` und `FRLEN 25` (war `4`/`50`, siehe 5.3); Registerblock mit Herleitung (Werte unveraendert, jetzt belegt); `USIZE`/`ctob`.  Nicht benutzte V7-Konstanten (`COREMAGIC`, `FD`, `MAXSIG`) vermerkt.
* `machine.h`: `SYMTYPE` mit `>040`; Kommentare zu `TXTHDR`, `SYMV`, `struct symtab` (nlist), `TXTRNDSIZ` (ungenutzt), `DBNAME`.  `mode.h`: gemessene Strukturgroessen (`map` 26 B, `bkpt` mit `comm` +10 und `nxtbkpt` +0x4A, `reglist` 4 B).
* `print.c`: `reglist` mit Abschluss `0,0`; `printregs` (`p->rname`) und `getreg` (`*p->rname`) laufen bis zum Nullzeiger; `$c` nimmt `endhdr[r5]` (siehe 5.1).
* `runpcs.c`: `runpcs` mit `rflag` und dem `SINGLE`-Zweig, `rc=0` im Haltepunktzweig, `runmode!=SINGLE` vor der Haltepunktauswertung; `execbkpt` ruft nach dem Schritt `readregs()`; Kommentare `readregs`.
* `setup.c`: `setsym` mit den MUTOS-Magics, `-m`-Flag, `b2 = datbas = 0` ohne `round`; `setcor` mit `stksiz = 65536L - (endhdr[sp]&0xFF00)`, `datmap.b1 = datbas = 0`, `E807` statt `0407`; `magic` ist `POS`; neu `INT mflag`.
* `main.c`: `INT mflag=0;` (Datenwort 55EE, vor allen Zeichenketten), Option `-m`; `POS magic` (Null- statt Vorzeichenerweiterung beim Speichern in `var[VARM]`, Listing 1CA4 `XOR R2,R2`).
* `findfn.c`: `findroutine` neu aus dem Listing (kein V7-Text): `CALL addr` (`5F00`), `CALL addr(Rn)`/`CALL @Rn` (`5Fn0`/`1Fn0`, Ziel aus dem vorigen `callpc`), `CALR` (`Dxxx`), Argumentzahl aus `INC R15,#n` (`A9Fn`) oder `ADD R15,#imm` (`010F`); drei Registervariablen, damit `inst` in R11 liegt.

## 4. Zahlen (`fnvergleich.py tabelle adb`, vorher = A1-Stand, Bau `neu2`/`neu`; nachher = Bau `a2b`, Quellen Commit `4d575e6`)

Befehle gleich / gesamt (Funktion des Originals), Byte Original / Bau:

| Funktion | Byte vorher -> nachher | Befehle gleich vorher -> nachher | G/A |
|---|---|---|---|
| findfn.c:findroutine | 316/340 -> 316/316 | 54/97 -> 97/97 | A -> G |
| main.c:main | 482/450 -> 482/482 | 115/135 -> 135/135 | A -> G |
| print.c:printregs | 98/100 -> 98/98 | 29/31 -> 31/31 | A -> G |
| print.c:getreg | 68/68 -> 68/72 | 22/25 -> 24/25 | A -> A (anderer Rest, 5.2) |
| print.c:printtrace | 1962/1938 -> 1962/1936 | 579/589 -> 582/589 | A -> A |
| runpcs.c:runpcs | 354/266 -> 354/354 | 80/103 -> 103/103 | A -> G |
| runpcs.c:execbkpt | 122/118 -> 122/122 | 33/35 -> 35/35 | A -> G |
| runpcs.c:setbp | 108/108 | 32/33 -> 33/33 | A -> G |
| runpcs.c:readregs | 142/142 | 48/49 -> 49/49 | A -> G |
| setup.c:setsym | 526/554 -> 526/526 | 145/159 -> 159/159 | A -> G |
| setup.c:setcor | 246/256 -> 246/246 | 60/70 -> 70/70 | A -> G |

Summe: **G 64 -> 73 von 85**, Befehle gleich 4716 -> **4837** (von 5992; ohne `opset` von 5025: 93,9 % -> 96,3 %).  Je Modul (gleich/gesamt, G-Funktionen): access 206/209 (4 von 6), command 415/428 (0 von 1), expr 683/726 (12 von 13), findfn **97/97 (1 von 1)**,
format 583/597 (3 von 5), input 124/133 (5 von 6), main **184/185 (5 von 6)**, output 594/691 (14 von 16), pcs 170/170 (1 von 1), print 729/737 (4 von 6), runpcs **495/495 (11 von 11)**, setup **281/281 (4 von 4)**, sym 276/276 (9 von 9), opset 0/967 (Platzhalter).
Bau `a2b`: text 18034, data 2276, bss 3092 (A1: 17984 / 2262 / 3092; Original 21490 / 6264 / 3116; `opset` fehlt weiter).  Die 24 Byte `bss` bleiben offen (wie A1).

Die Zwischenstufe (Bau `a2`, vor `SYMTYPE`/`magic`) hatte 71 G; die beiden Aenderungen danach bringen `setsym` und `main` auf G.
*Werkzeugbefund:* `vergleich` erzeugt fuer das gebaute Abbild 4 falsche `--vorschlaege`-Einsprung-Adressen (`270A 3020 3400 45A6`: ein Konstantenwort faellt in einen Befehl), die als `DW`-Zeilen im Bau-Listing erscheinen und
Funktionen (`subpcs`, `printmap`, `runpcs:setup`, `setsym`) scheinbar zu `A` machen.  Mit `ohne`-Zeilen fuer den Bau neu analysiert (Wegwerfskript `/tmp/claude-1000/a2/fixlst.py`, nicht im Repository: `analysieren(..., extra=["ohne 270A", ...])`
und Erkennung "`DW` bei E-2 vor Einsprung E") sind die Zahlen oben sauber.  Fuer A3 sollte `fnvergleich.py tabelle` das selbst tun (siehe 7).

## 5. Befunde, die der Erwartung widersprechen

1. **`$c` benutzt `r5`, nicht den Z8000-Rahmenzeiger.**  Listing `printtrace` 3808..380E: `endhdr[-8]` (= `r5`, V7-Name); der Original-`adb` hat die V7-Zeile nicht angepasst, waehrend `item` in `expr.c` (`name.`-Syntax, Listing 0AA0: `endhdr[-17]`) `r14` nimmt.
   `$a`/`$A` haben `endhdr[r4]` (39E4 `ADD R2,#FFEE`, V7-Rest).  A1 hatte beide als `rfp` angesetzt; jetzt `r5` (`$c`).  *Annahme:* der Fehler stammt aus dem Original (der Rahmenzeiger des Z8000-C-Codes ist `r14`), er wird bytegleich mitgenommen.
2. **`getreg` bleibt `A` (24/25)**: das Original testet die Schleife mit `TESTB @R2` nach `LD R2,@R13`, `*p->rname` gibt `LDB RL3,@R2 ; XORB RH3,RH3 ; TESTB RL3` (4 Byte laenger).  *Annahme* (ungetestet, ein Gastbau noetig): die Quellform ist `p->rname[0]` (c1 nimmt bei `*(x+k)` den Zeiger erst in ein Register).
3. **`FROFF` ist ein Zeiger**: die Schleife der FP-Woerter in `readregs` vergleicht vorzeichenlos (`JR C`); das ergibt sich, wenn `FROFF` wie in V7 ein Zeigerausdruck (`&(0->fpsr)`) und `FRLEN` 25 ist (`25 + (int*)4` = 54).  Nach der Aenderung `readregs` G.
   Die Schleife liest `u`-Bytes 4..53 (jedes Wort doppelt, in `corhdr[4..53]`, wird nie gedruckt): in MUTOS gibt es dort keinen Gleitkommazustand (`u_rsav`), Rest des V7-Texts.
4. **Neue Option `-m`** (kein V7): `setsym` wertet sie als "Magic ignorieren" (*Annahme*, Bedeutung aus der Verwendung).  Sie liegt als initialisiertes Wort 55EE vor den Zeichenketten von `main` (so liegt die Datengliederung A0 schon richtig).
5. **`magic` ist im Original unsigned**; alle Vergleiche damit sind gleich, nur das Speichern in die `long` `var[VARM]` unterscheidet (`<m` zeigt `E807`, nicht `FFFFE807`).
6. **Haltepunkt und Einzelschritt:** die V7-Logik hat einen Zweig mehr (`SINGLE` auf einem Haltepunkt, 2.2); aus dem Listing, *Annahme* zur Absicht (damit ein eingesetztes `BPT` nicht als Schritt ausgefuehrt wird).
7. **Weitere, nicht Schnittstelle (fuer A3):** `printtrace` hat ein weiteres Modifizierzeichen: Fall `$x` (Hash-Bucket mit `q == 0x0F`, Listing 3C86..36E2) setzt `octal = 0` und ein zweites globales Flag (6D9C, benutzt in `item` 0BCE/0C12) auf -1; `$o` setzt `octal = -1, flag = 0`, `$d` beide 0.
   Das ist der Rest der 7 verbliebenen `printtrace`-Befehle (582/589); `command` hat das initialisierte Flag 5406 (setzen 050C, loeschen 05C8/05E2).

## 6. Offene Punkte

* Nicht am Emulator belegt (*Annahme*): dass der PC beim Trap `7C06` hinter dem Befehl steht (nur durch `adb`s `-2` belegt), die Bedeutung der Woerter `ar0[-3]`, `ar0[9]`, `ar0[11]`, und was `-m` im Betrieb tut.  **Kein Gasttest** des gebauten `adb` (Start, `?m`, Haltepunkt): `opset` ist noch Platzhalter; ein Test von `:b`/`:c`/`:s`/`$r` gegen ein laufendes Programm ist nach A5 moeglich.
* `signals[16]` (Signal 16) greift ins Leere (2.6); wie im V7-Text, im Original so belassen.
* Bau `a2b` ist 20326 Byte (Original 27770): die Luecke ist `opset` (3358 B Code, 3984 B Daten).
* Restliche `A`-Funktionen (unveraendert aus A1, nicht Schnittstelle): `get`, `access` (Lokale), `command` (Flag 5406), `item` (Zahlenpfad), `exform` (`c=='F'`, 10 Faelle), `unox` (c2-Form R1), `getformat`, `error` (`CLR L67EC`), `printf` (4 B Lokale), `printdbl` (Eigenbau, `long`), `printtrace`, `getreg`.

## 7. Empfehlung fuer A1b / A3

1. **A1b** (`libc_alt` fuer adb) ist von A2 unberuehrt und weiter noetig fuer `bau adb --xcc`; die Standardbauten der Quellen laufen.
2. **A3** in dieser Reihenfolge: (a) `getreg` mit `p->rname[0]` pruefen (ein Zeichen), (b) `printtrace`: `$x`/zweites Flag 6D9C (global `hex`, gemeinsam mit `item`), Lokalenreihenfolge der `a`/`A`-Faelle (`stat`/`dynam`/`name`),
   (c) `error` (`CLR L67EC`), `get`/`access` (Lokale `w`/`w1`), `getformat`, (d) `command` (Flag 5406) und `item`, (e) `exform`/`printf`/`unox` zuletzt (c2/xcc-abhaengig).  `printdbl` als Eigenbau aus dem Listing.
3. **Werkzeug:** `fnvergleich.py tabelle` sollte die falschen Einsprungadressen des Bau-Listings selbst entfernen (Erkennung "`DW` bei E-2 vor Einsprung E", dann `analysieren(..., extra=["ohne ..."])`), sonst erscheinen scheinbare Rueckfaelle (`subpcs`, `printmap`).
4. **A4/A5:** die Systemrufnamen-Tabelle (2.6) stimmt bis auf 31/32/40 mit dem Kernel; der Dekoder muss `SC #n` mit diesen Namen ausgeben (`clearsig` = 0).
5. Vor jedem Gastbau wieder `gcc -E` mit flachen Headern (`/tmp/.../inc/sgtty.h`, `setjmp.h` als Attrappen) und Kommentarpaar-Zaehlung: in A2 liefen beide Baeue ohne Quelltextfehler durch.
