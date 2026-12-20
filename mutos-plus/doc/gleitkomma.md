# Gleitkomma fuer MUTOS (Plan 64): Studie S1-S4

Stand 2026-12-15 (Branch `mutos-plus`).  Plan: `doc/plan/64_gleitkomma.md`.  Auftrag und Vorgaben des Projektinhabers: Plan 64 §1 und §3a (Weg K gesetzt, Funktion vor Tempo, knapper Speicher,
Kern vermutlich Assembler, nicht Z8070-kompatibel).  Kennzeichnung: *gemessen* (Befehl/Lauf genannt), *abgeleitet* (aus Quelltext gelesen), *Annahme*.
Werkzeug und Belege: `tools/plus/fpbefehle.py` (Dekodierer der EPA-Worte), `tests/test_plus_fpbefehle.py`, Messdaten `tests/data/gleitkomma/` (`as_mess.txt`: 215 Formen, wie sie der
**Gast-`as`** uebersetzt; `libc_epa.txt`: alle 109 EPA-Befehle der ausgelieferten `libc.a`).  Gastlaeufe dieser Studie: `tools/kernel/gast_as.py` (`gast_befehle`), Arbeitsordner ausserhalb des Repos.

## 0. Ergebnis in Kuerze

* **Befehlsumfang:** 13 Grundbefehle (`fld fadd fsub fmul fdiv fneg fclr fcpfx fcpzx fldil fldiq fldctl fsetmode`), rund **30 Formen** (60-70 Kodierungen mit den drei Speicheradressarten `@Rn`, `DA`, `x(Rn)`), werden von `c1`, `libc.a`
  und dem `c1`-eigenen `atof` tatsaechlich benutzt (§1.3).  Der `as` kennt darueber hinaus rund 25 weitere (`fabs fint fsqr fcp fremstep fcpf fcpz fldtl fldtq fldbcd fldm fsettrap frestrap`
  und die CPU-Registerformen), die kein Uebersetzer und keine Bibliotheksfunktion erzeugt.
* **Format:** `double` = IEEE-754 binary64, big endian, Vorzeichen/Exponent im ersten Wort (*gemessen* an `atof`-Konstanten, `frexp`/`ldexp`, `c1`-Konstanten).  `float` = 4 Byte (`sizeof` *gemessen*),
  Einzelformat dort nur *Annahme* (IEEE binary32).  Register `f0..f6` (7 benutzt; 8 genuegen), jedes muss 8 Byte (`double`) verlustfrei halten.
* **`c1`-Absturz:** *bestaetigt*.  `c1` stirbt an `SIGINS` beim ersten EPA-Befehl seines **eigenen `atof`** (`57DA`, `fldd f0,<Konstante>`), den es fuer jede Dezimalkonstante ruft (§3).
  Eine Emulation behebt den Absturz.
* **Empfehlung:** Weg K, Kern in Assembler (Rechenwerk), Verteiler in C **oder** Assembler (Entscheidung §4.9), **etwa 1,3-1,8 KB** Kernelcode, Register gepackt als IEEE-Doppelwort in `u_fparea`,
  Rundung zum Naechsten, Ueberlauf/Division durch 0 -> `SIGFPT`, Unterlauf -> 0.  **Etwa 0,5-3,5 ms je emulierten Befehl** (*Annahme*).  Passt in die Reserve von 5 210 B (Segment 0).

## 1. Befehlsumfang (S1)

### 1.1 Quellen und Methode

1. **Mnemonics und Zweitwort-Tabelle des `as`:** `mutos-plus/userspace/as/as_tabd.h` (Zeilen `CPL` .. `CPDR` und `FSETTRAP ..`; je Zeile Klasse 101..119, Operandenarten, Zweitwort), Kodierung `encode()` in
   `mutos-plus/userspace/as/as_code.c`, `opclass()` in `as_misc.c`.
2. **Gast-`as` als Messgeraet:** jede Form des `as` wurde im Gast uebersetzt und die Objektworte gelesen (`as_mess.txt`: 215 Zeilen, davon 207 mit Dekodierung, alle stimmen mit dem Dekodierer ueberein;
   nicht dekodiert: `fsettrap`, `frestrap` (Ausnahmemaske im Zweitwort), `fldm` (Zahl der Register)).
3. **`c1`:** Probeprogramme (`cc -S`, ohne Dezimalkonstanten, wegen §3): Rechnen, Vergleiche, `++`/`+=`, Umwandlungen `int`/`long`/`unsigned`/`char`/`float`, Felder, Zeiger, Aufrufe mit `double`-Argumenten
   und -Ergebnis.  Die Befehlstexte, die `c1` ausgibt, stehen im Abschnitt 1.3 (Spalte "c1").  *Grenze:* eine Aufzaehlung aus den Schablonen von `c1` (`table_z8k.s`, Zeichenketten mit Kuerzelzeichen)
   ist nicht gemacht; die Probe ist ein Stichprobenbeleg, kein Beweis der Vollstaendigkeit.  Die Operatornamen `fadd fsub fmul fdiv` kommen aus der Befehlstabelle (`instab`) und sind
   in den Probeausgaben alle vier belegt.
4. **Ausgelieferte `libc.a`:** `fltpr ecvt gcvt modf frexp ldexp atof doscan` (z8kdis-Codeverfolgung; 109 Stellen: `atof` 44, `ecvt` 45, `fltpr` 6, `modf` 5, `doscan` 4, `gcvt` 2, `ldexp` 2, `frexp` 1;
   die 59 Stellen aus `doc/userspace/wk_w4.md` sind `fltpr ecvt modf gcvt frexp`).  Dazu `mutos-plus/userspace/c1/atof.s` (das `atof` im `c1`, 42 Stellen).

### 1.2 Kodierung (gemessen am Gast-`as`, Aufbau aus `as_code.c`)

Zwei Befehlsworte, bei `mem = X/DA` ein drittes (Verschiebung/Adresse; Programme sind nichtsegmentiert, eine Adresse = 1 Wort).

* **Erstwort** `w0 = B << 8 | a << 4 | b`.  `B`: `0E/0F` Operand `@Rn`, `4E/4F` direkt (`DA`, `a = 0`) oder indiziert (`X`, `a` = Indexregister), `8E/8F` Register.
  `E` = EPU-intern (nur `f`-Register), `F` = Datenuebertragung.
* **Zweitwort** `w1 = Klasse | Funktion << 4 | Groesse | R << 8`: Klasse `8000` (Laden/Wandeln/Negieren), `4000` (Rechnen, Vergleichen), `C000` (Steuerung), `0000`;
  Funktion `0` fld, `8` fadd, `9` fsub/fneg, `A` fdiv, `B` fmul, `1` fcp, `2` fcpx/fldi, `4` fldt; **Groesse** `1` = einfach (S/L), `3` = doppelt (D/Q), `4` = unbezeichnet, `0` bei Register-Register
  (dort entscheidet der Registerinhalt); `R` (Bits 11..8) = zweiter Operand (`f`-Register bei Speicherformen, CPU-Register bei `8F`).

| Form | `w0` | `w1` | Beispiel (gemessen) |
|---|---|---|---|
| `f,f` (Register-Register) | `8E` `a 4`, `a` = Ziel | Funktion `\| fs<<8`, Groesse 0 | `fadd f1,f2` = `8E14 4280`; `fld f1,f2` = `8E14 8200`; `fsub f0,f1` = `8E04 4190` |
| `f,@Rn` / `@Rn,f` | `0F` `n 4` (Laden) / `0F` `n C` (Speichern) | Funktion\|Groesse `\| f<<8` | `fldd f3,@r4` = `0F44 8303`; `fldd @r4,f1` = `0F4C 8103` |
| `f,DA` / `DA,f` | `4F04` / `4F0C` | wie oben, `w2` = Adresse | `fldd f5,%30` = `4F04 8503 0030` |
| `f,x(Rn)` / `x(Rn),f` | `4F` `n 4` / `4F` `n C` | wie oben, `w2` = Verschiebung | `fldd f0,%FFEC(r14)` = `4FE4 8003 FFEC` |
| `f,Rn` / `Rn,f` (CPU-Register; Wandlung) | `8F` `f 8` (Laden) / `8F` `f 0` (Speichern) | Funktion\|Groesse `\| Rn<<8` | `fldil f1,rr4` = `8F18 8421`; `fldil rr4,f1` = `8F10 8421`; `fldiq f1,rq4` = `8F18 8423` |
| `fcpf/fcpfx f,f`, `fcpz/fcpzx f` | `8E` `a 0` | `4010`/`4020` `\| fs<<8`; `0010`/`0020` | `fcpfx f1,f2` = `8E10 4220`; `fcpzx f1` = `8E10 0020` |
| `fclr f` | `8E` `a 4` | `0000` | `fclr f3` = `8E34 0000` |
| `fldctl rr,user` / `user,rr` | `8F50` / `8F58` | `C001 \| Rn<<8` | `fldctl rr0,user` = `8F50 C001` |
| `fsetmode rn/rz/rp/rm` | `8E04` | `C640 \| m` (`rn` 0, `rz` 2, `rp` 4, `rm` 6) | `fsetmode rz` = `8E04 C642` |

Saved-PC-Befund (*gemessen*, Kern von `r1` und `c1`, §3): die Hardware sichert den PC **auf das zweite Wort**; `trap()` addiert im Fall `1+USER` zwei, so dass der Rahmen
auf das Ende des **Zweiwortbefehls** zeigt.  Bei Dreiwortformen (`X`/`DA`) steht der Rahmen-PC auf dem Adresswort: der Emulator muss ihn um 2 weiter setzen.
Es gibt **keine** Einwort-EPA-Befehle; `F009` (Gleitkomma-Probe, `trap.c`) ist kein EPA-Befehl (anderer Erstwort-Byte) und bleibt unberuehrt.

### 1.3 Welche Befehle vorkommen (Mussmenge) und was sie bewirken

"c1" = in den Gast-`cc -S`-Proben erzeugt; "libc" = in der ausgelieferten `libc.a`/`c1`-`atof` gefunden (Anzahl der Stellen in `libc_epa.txt` ohne `c1`-atof).  `m` = `@Rn`, `DA` oder `x(Rn)`.
Bedeutung (*abgeleitet* aus Namen, Aufrufstellen, Algorithmen von `ecvt`/`atof`/`fltpr`; nicht aus einem Z8070-Handbuch):

| Befehl | Formen | c1 | libc | Wirkung |
|---|---|---|---|---|
| `fld` | `f,f` | ja | 4 | `fd = fs` (Register kopieren) |
| `fldd` / `flds` | `f,m`  `m,f` | ja | 66 / 1 | Laden/Speichern, 8 Byte `double` / 4 Byte `float` (Laden einfach -> doppelt, Speichern doppelt -> einfach gerundet).  Auch `@SP`: `dec SP,#8 / fldd @SP,f` rettet Register und uebergibt Argumente |
| `fadd` `fsub` `fmul` `fdiv` | `f,f` | `fadd fdiv` | `fadd fsub fmul` | `fd = fd op fs` |
| `faddd fsubd fmuld fdivd` / `fadds fmuls` | `f,m` | ja | `faddd fmuld fdivd` | `fd = fd op [m]`, Operand `double`/`float` (zu `double` erweitert) |
| `fneg` | `f,f` | -- | 2 | `fd = -fs` |
| `fnegd` / `fnegs` | `f,m` | ja | -- | `fd = -[m]` (so erzeugt es `c1` fuer `-a`: `fnegd f0,_a`) |
| `fclr` | `f` | (`c10.c:271`) | 2 | `f = 0` |
| `fcpfx` | `f,f` | ja | 3 | Vergleich `f0 - f1`, Ergebnis in die CPU-Flags (s. u.) |
| `fcpzx` | `f` | ja | 4 | Vergleich `f` mit 0, Ergebnis in die CPU-Flags |
| `fldil` | `f,rr` / `rr,f` | ja | 4 | `long` -> `double` (exakt) / `double` -> `long` nach Rundungsart; `rr` = Registerpaar |
| `fldiq` | `f,rq` / `rq,f` | -- | 2 (`modf`) | 64-Bit-Ganzzahl (`rq` = Vierfachregister) <-> `double` |
| `fldctl` | `rr,user` / `user,rr` | ja (je Umwandlung) | 4 | 32-Bit-Steuerregister `user` lesen/schreiben (nur Sichern und Zurueckschreiben des Rundungsmodus) |
| `fsetmode` | `rz` (`rn`) | ja | 2 | Rundungsart setzen; `c1` nur `rz` (Abschneiden) bei `double -> long` |

Aufruf-Muster von `c1` fuer `double -> int/long` (*gemessen*, `a2.s`): `fldctl rr0,user; fsetmode rz; fldil rr2,f0; fldctl user,rr0`; fuer `unsigned`: `xor r2,r2; fldil f0,rr2`.

**Nur der `as` kennt (nie erzeugt; Kodierung gemessen, nicht dekodiert wo angegeben):** `fabs fint fsqr` (`f,f`/`f,m`), `fcp fcpx` mit Speicher (statt `fcpfx f,f`), `fcpf fcpz`, `fremstep`, `fldtl fldtq` (Abschneiden fest),
`fldbcd`, `fldm` (`0F34 8139`, Registerzahl), `fsettrap frestrap` (`8E24 C031` ...), CPU-Registerform der Rechenbefehle (`fadd f1,r5` = `8F18 4584`).  Ein Programm, das sie benutzt, muss `SIGINS` behalten
(Vorschlag; kein Emulator-Platz dafuer) -- oder `fabs` aufnehmen (zwei Zeilen, Bit loeschen, *Annahme* Bedarf: `awk`, V7-`libm`).

**Flags nach dem Vergleich (*gemessen* an allen Folgespruengen in `c1`-Ausgabe und `libc`):** nach `fcpfx f0,f1` folgen nur `jp lt/le/gt/ge/eq/ne` bzw. `jr LT/LE/GE/Z/NZ`; nach `fcpzx f` ebenso.
Nie ein vorzeichenloser Sprung (`ult uge ule ugt`) und nie ein Test von `C`/`P/V`.  Beleg fuer die Operandenreihenfolge: `if (a < b)` ergibt `fldd f0,_a; fldd f1,_b; fcpfx f0,f1; jp ge L` -- uebersprungen wird bei `a >= b`,
also Flags wie `cp f0,f1` (`f0 - f1`).  Der Emulator liefert daher `Z = (f0 == f1)`, `S = (f0 < f1)`, `V = 0` (und `C = S`) im **gesicherten FCW** des Rahmens (`ps`, Bits 7..4 = C Z S P/V; *gemessen*: Rahmenwort `ps` im Kern, §3).
`fcpzx f` vergleicht mit 0.  Der `x`-Zusatz (Ausnahme bei "unordered") entfaellt ohne NaN.

## 2. Zahlenformat und Register (S2)

### 2.1 `double` (*gemessen*)

IEEE-754 binary64, **big endian**, Wortreihenfolge Vorzeichen/Exponent zuerst, Bias 1023, 52 Bit Bruchteil, verstecktes Bit:

* `atof`-Konstanten (`mutos-plus/userspace/libc/atof.s`, Daten `D0..D18`): `D0` = `4340 0000 0000 0000` (2^53), `D8` = `4024 ...` (10,0), `D10` = `3FF0 ...` (1,0), `D18` = `4014 ...` (5,0).
* `c1`-Ausgabe `y = 2` (Gast): `L6000: WV %4000;WV %0;WV %0;WV %0`; `+1`/`++`: `WV %3FF0;...` (1,0).  `c1` selbst (`ltod`, `outfp`, `doc/userspace/wk_w6.md`): 4 Worte, "Vorzeichen, 11 Bit Exponent mit Bias 1023".
* `frexp` und `ldexp` (`libc`-Disassemblierung): `frexp` schneidet den 11-Bit-Exponenten aus Bits 14..4 des ersten Wortes (`srl r0,#4`, Bias `3FE`), erkennt `exp == 0` als Denormal (und normalisiert dann mit `addl/adc`);
  `ldexp` baut `2^n` mit `(n + 3FF) << 4` im ersten Wort und multipliziert mit `fmuld`; bei Ueberlauf (`> 7FF`) laedt es das Wort `7FF0` = **Unendlich**.  Beide setzen also IEEE-Bitbild voraus.
* `sizeof` (Gast, `s1.c`): `float` 4, `double` 8, `long` 4, `int` 2 (`4 8 4 2`).

`float`: 4 Byte; `flds`/`fadds`/`fmuls` ... benennen das Einzelformat.  Welches Bitbild, ist **nicht gemessen** (kein Programm der Auslieferung legt ein `float` an).  *Annahme:* IEEE binary32, big endian
(wie `double`).  **Befund `c1` (gemessen, `c.c`):** `float f = 1;` legt 8 Byte (`WV %3FF0;WV %0;WV %0;WV %0`) fuer eine 4-Byte-Variable ab; ein `float`-Anfangswert ist damit ein falsches Bitbild
(`doinit`: "Gleitkomma immer 4 Worte", `doc/userspace/wk_w6.md`).  Fehler in `c1`, nicht in der Emulation; `double`-Variablen sind unbetroffen.

Argumente und Ergebnis (*gemessen*, `a3.s`/`b1.s`): `double` auf dem Stapel zu 8 Byte (`dec SP,#8; fldd @SP,f0`), `float`-Argumente werden als `double` uebergeben, Ergebnis immer `double` in `f0`.

### 2.2 Register

* `c1` benutzt `f0..f6`: `f0` Ausdruck/Ergebnis, `f1..f6` Zwischenwerte (`c11.c`: `(FLOAT||DOUBLE)&&r>=7` ist ein Fehler; `isfloat`/`preg` geben `f%d`).  `f0` beim Aufruf: `nfloat` zaehlt lebende Register,
  die vor `call` mit `dec SP,#8; fldd @SP,f%d` gerettet und danach zurueckgeholt werden (`c10.c:299/338`).  Folge: **jedes `f`-Register muss einen `double` verlustfrei halten** (8 Byte genuegen; Z8070-Erweitertformat unnoetig).
* Vorschlag: **8 Register `f0..f7`** (3-Bit-Feld reicht; das Feld ist 4 Bit breit, `f8..f15` -> `SIGINS`).
* `fldctl`/`user`: ein 32-Bit-Steuerregister (Nummer 5).  `c1` rettet es mit `fldctl rr0,user`, setzt `fsetmode rz`, wandelt und schreibt es zurueck; der Inhalt muss nur den Rundungsmodus rundreisen.
  Vorschlag: `user` = 32-Bit-Zelle, Modus in den untersten 4 Bit (wie die `fsetmode`-Operanden `rn 0 rz 2`).

### 2.3 `u_fparea`, `savfp`, `restfp` (*abgeleitet* aus Quelltext, *gemessen* in `mutos-plus/doc/speicher_seg0.md` §3)

* `u_fpsaved` bei `u+15A`, `u_fparea` ab `u+15C` (`mutos-plus/kernel/h/user.h`), nominell `0x3FC-0x15C` = 672 Byte, **aber** das Ende teilt sich mit dem **Kernelstapel** (waechst von `FFFF` abwaerts):
  frei benutzbar sind die ersten **0x90 = 144 Byte** (`sig.c:391` fuehrt `[u_fparea, +0x90)` als Gleitkommabereich; der Kernel nullt sie, Stapel hoechstens 332 B tief, gemessen).
* `savfp`/`restfp` (`mutos-plus/kernel/asm/low.s`, Zeilen 319-326): **Stumpf** (`test _fpcell; jr` bzw. `ret`), speichern nichts; `trap()` setzt `u_fpsaved = 0`, `restfp` nur bei `u_fpsaved != 0`.  Wirkungslos (kein Gleitkomma-Befehl im Kernel).
* Bei einer Emulation lebt der Zustand **in `u`**: `f0..f7` (8 x 8 B = 64 B) + `user` (4 B) + 4 B Reserve = **72 B < 144 B**.  Ein Prozess-Wechsel braucht kein Retten (das `u` geht mit dem Prozess);
  `fork` kopiert es mit, `exec` muss es nullen (neuer Schritt, nicht vorhanden).  `savfp`/`restfp` bleiben Stumpfe.

## 3. Der Absturz von `c1` an Dezimalkonstanten (S3)

Gastlauf `2026-12-15` (Original-Boot, `gast_as.gast_befehle`; Skripte und Rohdaten im Arbeitsordner, nicht im Repo):

1. `cc -S` mit `double y; main(){ y = 2.5; }`: **`Fatal error in /usr/lib/c1`**, leere `.s`.  Kontrolle `y = 2;`: uebersetzt (`fldd f0,L6000` mit `WV %4000;...`).  Der Unterschied ist die **Konstante mit Dezimalpunkt**:
   nur sie laeuft durch `atof` (`c11.c` `getree`: `FCON` -> `atof(numbuf,&fp->fvalue)`), die ganzzahlige geht ueber `ltod`.
2. Schritt fuer Schritt (`cpp`, `c0`, dann `/usr/lib/c1 y.t1 y.t2 y.s`): die Shell meldet **`Illegal instruction - core dumped`**; `core` 40 192 B.  Das Ausnahmeprotokoll des U8001 (`k1520dbg`, `trap clear` vor, `trap` nach dem Lauf)
   zaehlt **`EPA 1`** (genau ein Trap "extended instruction"; daneben SC und VI) -- `c1` stirbt am ersten EPA-Befehl.
3. **Wo:** der Kernrahmen im Speicherabzug (`u_ar0` bei `u+104`; Rahmen `r0..r7, sp, xx, ps, pcseg, pc`) enthaelt `pcseg = 0300`, `pc = 57DE`, `ps = 1020`.  `trap()` hat `pc` schon um 2 erhoeht (Fall `1+USER`), der gesicherte PC war `57DC`
   (zweites Wort), der Befehl beginnt bei `57DA` und ist dreiwortig (`57DA..57DE`).  `mutos-plus/userspace/c1/atof.s` (Abbild des `c1`-eigenen `atof`, Anfang `57CE`, `wk_w6.md`) hat bei Versatz `0C` die Worte `4F04 8003 888E` =
   **`fldd f0,<D0>`** (Konstante 2^53), `57CE + 0C = 57DA`.  Der erste Gleitkommabefehl von `atof`, das `c1` fuer jede Dezimalkonstante ruft.
4. **Kontrolle** an einem uebersetzten Programm (`double a; int i; i = 3; a = i; ...`): ebenfalls `Illegal instruction - core dumped` und `EPA 1`; Rahmen `pcseg = 0100`, `pc = 48`, der Befehl bei `44` ist `8F08 8221` = `fldil f0,rr2`
   (`r3 = 3`, `rr2 = 3` im Rahmen).  Der Mechanismus (`1+USER` -> `SIGINS`) ist damit am Rahmen belegt, nicht nur aus dem Quelltext.

**Annahme aus Plan 64 §2: bestaetigt.**  `c1` rechnet die Konstante mit EPA-Befehlen um und stirbt an `SIGINS`; eine Emulation behebt es.  Die 42 EPA-Stellen im `c1`-`atof` benutzen nur Befehle der Mussmenge (§1.3: `fldd fclr fcpfx fcpzx fmul fmuld fdivd fadd fld fldil fnegd`).
*Nebenbefunde zur Toolchain (nicht Teil der Emulation, `c1`-Fehler, *gemessen*):* (a) `i = a == b;` und `i = a > l;` erzeugt `fld _i,r2` (Speichern des Vergleichswerts); der Gast-`as` lehnt das ab (`illegal number or type of operands`) -- die
Zuweisung eines Gleitkomma-Vergleichs an eine Ganzzahl uebersetzt nicht; (b) `float`-Anfangswerte (§2.1).  Beide gehoeren zu Plan 63/`c1`.

## 4. Entwurf und Entscheidungsvorlage (S4)

### 4.1 Vergleich K / L / S (Vorgabe: K gesetzt; Begruendung mit Messdaten)

| | Befund |
|---|---|
| **K** Kernel | behebt den `c1`-Absturz **ohne** `c1` oder Bibliothek zu aendern (der `c1` der Auslieferung und die gebundenen Original-`c1`/`libc`-Glieder laufen unveraendert: 109 EPA-Stellen in der `libc.a`, 42 im `c1`); Einhaengepunkt klein (§4.2); kostet Platz in Segment 0 (§4.5) |
| **L** libc | jedes Programm muss die Emulation binden (1,3-1,8 KB je Programm, Platte/RAM); `SIGINS`-Handler muss den Registerrahmen des Signals veraendern (Zugriff und Rueckkehr ueber `sigret`: *Annahme*, nicht untersucht); der Original-`c1` hilft nicht (Neubau von `c1` mit Emulation noetig: `c1`-Abbild ist nur Lesequelle). Verworfen |
| **S** Softfloat | `c1`-Schablonen (`table_z8k.s` 1 211 Zeilen Datenworte) umbauen, `libc` neu schreiben; schnell, aber die groesste Aenderung (nicht rueckwaertskompatibel) und gegen die Vorgabe |

### 4.2 Einhaengepunkt

`trap.c` Fall `1+USER` (`pc += 2; if (fuword(pc-4) == 0xF009 ...) goto out; i = SIGINS`).  Vorschlag (3 Zeilen):
nach der `F009`-Probe `if ((t = fpemu(&r0, pc-4)) == 0) goto out;` (`fpemu` = Assembler/C-Verteiler, 0 = behandelt: PC und `ps`-Flags im Rahmen gesetzt; sonst `SIGFPT` bzw. `SIGINS` fuer unbekannte Befehle).
Die Rueckkehr laeuft ueber das vorhandene `out:` (`issig/psig`, `setpri`, `qswtch`); `SIGFPT` ueber `psignal` (Signal 8 `param.h`).
*Anmerkung Register:* `trapent` rettet nur `r0..r7` (+ Benutzer-SP) in den Rahmen; `r8..r14` stehen in `trap()` im `csv`-Rahmen (`csv` rettet r8..r14, 14 B) -- der Emulator liest sie von dort
(`r14` = FP fuer `x(r14)`, die haeufigste Form); die Versatzzahl ist beim Bau zu messen (U1).  Die Alternative, in `trapent` (`low.s`) vor `call @r4` zu verzweigen, haelt r8..r14 lebend, braucht aber
Signalerzeugung in Assembler; **Empfehlung: Hook in `trap.c`** (Signal- und Rueckkehrlogik bleiben in C).
Benutzerspeicher: `fuword/suword`-Familie (`low.s`, `fu`/`su` 138 B, mit `nofault`-Fangzelle); Fehlzugriff -> `SIGBUS`.

### 4.3 Vereinfachungen (Vorschlag, mit Folgen)

1. **Eine Rechenbreite, `double` gepackt:** die Register werden als **IEEE-Doppelwort in `u_fparea`** gehalten.  Dann sind `fld`, `fldd` (8 Byte), `fclr`, `fneg`, Vergleich (als Vorzeichen-Betrag-Ganzzahlvergleich, ohne NaN) reine
   Wort-/Bitoperationen (30-60 B); nur `fadd/fsub/fmul/fdiv` und die Wandlungen entpacken (53-Bit-Mantisse in einem Vierfachregister).  `float` nur beim Laden/Speichern gewandelt.
2. **Kein Denormal, keine NaN/Unendlich:** Unterlauf -> `0`; Ueberlauf, Division durch 0 und Operanden mit Exponent `7FF` -> `SIGFPT` (Signal 8).  Folge: `ldexp` mit Ueberlauf (laedt `7FF0`) liefert `SIGFPT` statt Unendlich;
   `frexp`-Denormalpfad wird nie benutzt.  (*Annahme*: so verhaelt sich auch V7 mit FP-Hardware: Signal "floating exception" `SIGFPT`, `param.h`.)
3. **Rundung der Rechenbefehle: zum Naechsten (Halbe nach oben), nicht Abschneiden.**  Kostet etwa 10 Befehle (Schutzbit addieren), spart aber sichtbare Fehler: mit Abschneiden gilt (gerechnet mit exakter Arithmetik, Python)
   `(int)(3 * (1.0/3))` = **0** (statt 1) und `0.1` zehnmal addiert = `0.9999999999999998`, `(int)(10*s)` = 9 statt 10; mit Rundung zum Naechsten 1 bzw. 1.0.  Die `ecvt`-Ziffernerzeugung (Multiplikation/Division durch 10) haeufte solche Fehler an.
4. **Rundungsart fuer Wandlungen (`fldil`/`fldiq` nach Ganzzahl):** zwei Betriebsarten `rz` (Abschneiden) und `rn`; `rp/rm` -> wie `rn` (kein Platz fuer mehr).  *Befund:* `c1` setzt vor jeder `double -> long`-Wandlung `rz`, **`modf` setzt nichts**
   (`fldiq rq0,f0`, dann `fsub`) und ist daher nur dann richtig, wenn der Grundzustand `rz` ist.  Vorschlag: **Grundzustand `rz`** (Zustand nach `exec`), dann stimmt `modf` (und `(long)` in jeder Bibliothek) ohne Aenderung.
   Grenze von `modf`: `fldiq` 64 Bit -> bei `|x| >= 2^63` Ueberlauf (`SIGFPT`).
5. **Nicht emuliert:** alles ausserhalb der Mussmenge (§1.3) -> bleibt `SIGINS`; optional `fabs` (zwei Zeilen).

### 4.4 Groesse des Emulators (*Annahme*, Schaetzung aus §1: 13 Grundbefehle, rund 30 Formen; Z8001-Befehle zaehlen, im Mittel 3 Byte)

| Baustein | Assembler | C-Verteiler + Assembler |
|---|---|---|
| Verteiler: Erst-/Zweitwort holen, Felder zerlegen, Adresse (`@R`, `DA`, `X`, `R`), PC/Flags im Rahmen | 250-300 B | 380-480 B (C, `csv/cret` 28 B gemeinsam) |
| gepackte Bewegungen: `fld fldd flds fclr fneg fnegd fcpfx fcpzx fldctl fsetmode` | 90-130 B | 120-170 B |
| `float` <-> `double` (Laden/Speichern, Rundung, Unterlauf) | 70-100 B | 70-100 B (Assembler) |
| `fldil/fldiq` beide Richtungen (Normalisieren, Abschneiden/Runden) | 150-200 B | 150-200 B |
| `fadd/fsub` (Ausrichten, 64-Bit-Addition/-Subtraktion `addl adc sbc`, Normalisieren, Runden) | 230-300 B | 230-300 B |
| `fmul` (4 x `multl` 32x32->64, obere 64 Bit, Normalisieren, Runden) | 200-260 B | 200-260 B |
| `fdiv` (53-Bit-Restdivision, 55 Durchlaeufe `subl`/`sll`) | 130-180 B | 130-180 B |
| Fehlerausgaenge (`SIGFPT`, `SIGINS`, `SIGBUS`), Klebecode | 40-70 B | 40-70 B |
| **Summe** | **1,15-1,55 KB** (~1,3 KB) | **1,35-1,8 KB** (~1,55 KB) |

Der Z8001 hat die noetigen Bausteine (`multl`, `divl`, `addl`, `adc`/`sbc`, `sll/sra/rl` auf Doppel- und Vierfachregistern); der MUTOS-`cc` kennt keinen 64-Bit-Typ, daher ist der Kern in C nicht sinnvoll.  Die Zahlen sind
Schaetzungen; **gemessen werden sie erst mit U1** (Assemblerquelle + `as`-Lauf).

### 4.5 Platz in Segment 0 und Stapel (`mutos-plus/doc/speicher_seg0.md`, Stand Plan 61 M0b)

* Reserve **D0DC..E536 = 5 210 B** (*gemessen* von Plan 61 M0b); absehbarer Bedarf der anderen Plaene **1,1-2,2 KB** (dort §4).  Mit 1,3-1,8 KB fuer Gleitkomma ergibt sich **2,4-4,0 KB**, es bleiben **~1,2-2,8 KB** frei.
  Passt, aber nicht beliebig: der Emulator darf nicht ueber 2 KB wachsen, ohne den Plattencache (Plan 61 M7, 400-800 B) zu verdraengen.
* Daten: **keine** fest Kernel-BSS-Zelle noetig (Register in `u`); Tabelle der Funktionscodes (~40 B) im Text.
* Kernelstapel: Reserve nach den Abzuegen **128-200 B** (`g2`: 332 B belegt von 532).  Der Verteiler in C nimmt `csv` (14 B) + Rahmen; `fuword`-Aufrufe ~10 B; Zwischenwerte der Arithmetik **in Registern** (`rq0..rq12` frei:
  `trapent` hat `r0..r7` gerettet), nie auf dem Stapel.  Soll-Obergrenze **~80 B** zusaetzlich -> vor U1 mit `seg0_messung.py` (Muster A5H) nachzumessen.

### 4.6 Laufzeit je Befehl (*Annahme*: U8001 4 MHz (`a5120_16.md`), 7-14 Takte je Befehl, 2-3,5 us je Befehl; nicht gemessen)

| Befehl | Befehle im Emulator (grob) | Zeit einschl. Trap-Ein-/Austritt (~0,4 ms) |
|---|---|---|
| `fld/fldd/fclr/fneg/fcp*` | 40-80 | ~0,5-0,7 ms |
| `flds`, `fldil`, `fldiq` | 100-160 | ~0,7-1 ms |
| `fadd/fsub` | 180-260 | ~1,0-1,3 ms |
| `fmul` | 200-300 | ~1,1-1,4 ms |
| `fdiv` | 800-1200 | ~3,2-4,5 ms |

Ein `printf("%f")` (`ecvt`: ~6 Gleitkommabefehle je Ziffer, ~15 Ziffern) etwa 100 ms; eine Konstante in `c1` (`atof`) 50-100 ms bei einer `c1`-Gesamtlaufzeit von Minuten.  `awk` rechnet langsam (~1000 Gleitkommabefehle je Sekunde),
"Funktion vor Tempo".  **Messung vorgesehen** in U1 (Schleife mit 1000 Befehlen, Zyklenzaehler des Emulators `k1520dbg` `mark`/Zyklen).

### 4.7 Teststrategie

* **Host-Modell** (Python, `tools/plus/fpmodell.py`, U1): derselbe Algorithmus bitgenau (Entpacken, Ausrichten, Normalisieren, Runden `RN-Halbe-auf`, Unterlauf -> 0, Fehler -> `SIGFPT`); das Modell selbst gegen Python-`float`/`fractions`
  (Ergebnis des Modells == exakte Rechnung gerundet, ausser Denormal/Unendlich): Zufallswerte, Grenzfaelle (Rundungsgleichstand, Ausloeschung, Exponentengrenzen), Wandlungen `long`/`quad`.
* **Gastprogramm** (`as`-Quelle mit `WV`-Datenwoerter, damit unabhaengig vom `c1`-Fehler): Eingabevektoren (aus dem Modell) -> Befehl -> Ergebnisworte in Hex ausgeben -> Vergleich mit dem Modell (bitgenau).  Je Befehl >= 2000 Zufallspaare.
* **Rechentests gegen bekannte Werte:** `1/3`, `0.1*3`, `2^53+1`, `sqrt` per Newton (`fdiv`), Summenreihen; `(int)(3*(1.0/3)) == 1`; `modf`/`frexp`/`ldexp` (Eigenschaften `x == i + f`, `x == m * 2^e`).
* **Toolchain:** `cc -c` mit `y = 2.5` (S3) rot ohne Emulation / gruen mit; Rundlauf `c1` -> `double`-Konstanten (`WV` 4 Worte gleich dem Modell); `printf("%f %e %g")` gegen Python (Plan 63: Bindeseite `ffltpr`);
  `atof("2.5")`, `ecvt`/`gcvt`; ein `random`/`units`/`awk`-Rechenprogramm (Plan 56).
* **Regression:** Plan 60 Stufe 1/2 nach jedem Kernelschritt, Stufe 3 am Ende; kein Test ohne Wirkung (ein verdorbener Emulator, `gastbau.py bauen --var`, muss rot werden); `SIGINS`-Probe fuer nicht emulierte Befehle
  und `SIGFPT` fuer Ueberlauf/Division durch 0.  Ein Stapeltiefentest (Muster A5H) fuer den Emulatorpfad.

### 4.8 Auswirkungen auf andere Plaene

Plan 63 (`fltused`/`ffltpr`): Programme mit Gleitkomma binden die echte Ausgabe (`fltpr`, `ecvt`, `atof`) -- laeuft nur mit der Emulation.  Plan 56 (V7 vollstaendig): `awk`, `random`, `units`, `bas`, `libm`, `dc/bc`.
Plan 61 M7: Reserve-Wettbewerb (§4.5).  `c1`-Fehler (§3 Nebenbefunde) sind ein eigener Plan-63-Punkt.

### 4.9 Empfehlung und Entscheidungen fuer den Projektinhaber

**Empfehlung:** Weg K; Hook in `trap.c` (3 Zeilen); Register gepackt (IEEE-Doppelwort) in `u_fparea`, 8 Register + `user`; Rechenwerk (`fadd fsub fmul fdiv`, Wandlungen, `float`) in Assembler;
Rundung zum Naechsten; Grundzustand `rz`; Ueberlauf/Division durch 0/Unendlich -> `SIGFPT`, Unterlauf -> 0; Mussmenge §1.3, alles andere `SIGINS`.  Ablauf: **U1** Host-Modell + Tests (ohne Kernel), **U2** Assemblerquelle fuer
Bewegungen/Vergleich/Wandlung + Hook, **U3** Rechenwerk, **U4** Gasttests/`c1`-Konstante/`printf`, **U5** Stufe 3 und Doku.

**Entscheidungen:**

1. **Verteiler in C oder Assembler** (Empfehlung: **C**, wenn nach den Plaenen 61/50/51 noch >= 2,5 KB frei sind, sonst Assembler; Unterschied ~0,2 KB; C ist leichter zu testen und zu erweitern).
2. **Rundung der Rechenbefehle:** zum Naechsten (Empfehlung, §4.3 Punkt 3) oder Abschneiden (~0,1 KB kleiner, sichtbar falsch).
3. **Grundzustand der Rundungsart** `rz` (Empfehlung; `modf` stimmt ohne Aenderung) oder `rn` (dann `modf`/`libc` anpassen).
4. **Ausnahmen:** `SIGFPT` bei Ueberlauf/Division durch 0/`7FF`-Operand (Empfehlung); `ldexp` liefert bei Ueberlauf dann `SIGFPT` statt Unendlich.
5. **Umfang:** nur Mussmenge, `fabs` zusaetzlich (Empfehlung) oder auch `fint`/`fsqr` (je ~100-150 B, `sqrt` kommt sonst per Newton aus der `libm`).
6. **`float`-Einzelformat** IEEE binary32 (Annahme) -- nur wirksam bei `float`-Variablen/-Feldern; `c1`-Fehler bei `float`-Anfangswerten und bei `i = (a == b)` getrennt beheben (Plan 63).
7. **Reihenfolge/Reserve:** Gleitkomma vor oder nach Plan 61 M7 (Plattencache); beides zusammen belegt ~4 KB der 5,2 KB.
8. **Stufen:** Kernelstand je Schritt Stufe 1/2; Stufe 3 erst am Ende von U (CLAUDE.md).

Offen/nicht gemessen: Bitbild von `float`; Zeit je Befehl (Annahmen, erst U1 misst); Versatz von `r14` im `csv`-Rahmen von `trap()`; Stapelmehrbedarf des Emulatorpfads; Verhalten von `c1` bei `float`-Anfangswerten
nach der Korrektur.

## 5. Umsetzung U2 (Haken, Verteiler, Bewegungen; 2026-12-16)

Plan: `doc/plan/64_gleitkomma.md` §3b/§3c.  Quellen: `mutos-plus/kernel/asm/fpemu.s` (Assembler), Haken in `mutos-plus/kernel/c/trap.c` (`-DPLUSCFG`), Modell `tools/plus/fpmodell.py`.  Alle Zahlen *gemessen*, soweit nicht anders vermerkt.

* **Haken** (`trap.c`, Fall `1+USER`, hinter der `F009`-Probe): `if ((i = fpemu(&r0, pc-4)) == 0) goto out; break;`.  Ohne `-DPLUSCFG` ist `trap.c` unveraendert.  `fpemu` liefert 0 (erledigt:
  Rahmen-PC und Flags gesetzt, bei Dreiwortformen PC + 2 mehr) oder die Signalnummer 4 `SIGINS`, 8 `SIGFPT`, 10 `SIGBUS`; im Fehlerfall ist **nichts** geaendert.  `trap.o` wird dafuer mit `-DPLUSCFG` gebaut.
* **Rahmen von `trap()`** (`csv`: `r14` = F; argumente ab F+4): `r0..r7` bei `&r0` = F+8 (`+2n`), `r8..r14` darunter bei `&r0 - 20 + 2(n-8)` (`r14` = F = `&r0 - 8`), Benutzer-`r15` bei `&r0 + 16`,
  `ps` bei `&r0 + 20`, `pc` bei `&r0 + 24`.  Belegt durch die Gastvektoren (alle Operandenregister `r1..r14` und `@r15`-freie Formen, Vergleich mit dem Modell) und die Host-Probe (`tests/test_plus_fpemu.py`).
  `rr12..` und `rr14` (`r14`/`r15` liegen nicht nebeneinander) sind als `fldctl`-Ziel nicht zugelassen (SIGINS).
* **Zustand**: `u_fparea` ab `u+15C`: `f0..f7` (8 x 8 B, IEEE-Doppelwort, big endian) bei +0, `user` bei +64 als **`user XOR 2`** (ein genulltes `u` ist Modus `rz`; `exec` loescht schon die ersten 144 Byte,
  `fork` kopiert das ganze `u`, ein Prozesswechsel/Swap nimmt es mit), Zwischenspeicher fuer Benutzerdaten bei +72 und +80 (je 8 B).  Sonst benutzt nichts diese Bytes (`savfp`/`restfp` sind Stumpfe, `trap`
  setzt `u_fpsaved` = 0); `ptrace` darf sie schreiben.  Benutzerspeicher nur ueber `copyin`/`copyout` (nicht `fuword`: dessen Rueckgabe -1 ist von einem Datenwort nicht zu unterscheiden); vor jedem Schreiben
  wird derselbe Bereich gelesen **und mit denselben Daten zurueckgeschrieben** (Probe), damit ein Fehler nichts halb aendert.
* **Ungerade Operandenadresse** (*gemessen*, Gast `odd: ok`): ein gewoehnlicher Wortzugriff des Programms ignoriert Bit 0 (Kern `core/primitives/z8000.h`: "A0 wird von der CPU geloescht"), `copyin`/`copyout` tun dasselbe;
  der Emulator folgt dem ohne eigene Pruefung (Modell: `Speicher`).
* **Kein SIGBUS im Gast ausloesbar** (*gemessen*): ein MUTOS-Prozess hat seinen ganzen 64-KB-Bereich (`sureg` ist leer, keine Grenzen; `write(pipe, 0x8000, 2)` gelingt, ein Schreiben hinter dem Break
  landet in fremdem Speicher).  Der Pfad "fehlerhafte Benutzeradresse -> SIGBUS" ist deshalb nur auf dem Host geprueft (`copyin`/`copyout` des Harness liefern -1: 2000 Faelle je Lauf, alle gleich dem Modell).
* **Groesse**: Modul `fpemu.o` 1002 B Text; Kernel `text+data` 36 688 -> 37 722 B (**+1034 B**: 1002 B Modul, Rest 32 B der Haken in `trap.o`); BSS 935A..D4E6, **Reserve 4 176 B** (vorher 5 210 B).  Gesamt-Grenze des Plans: 2 KB
  fuer den Emulator; U3 (Rechenwerk) hat damit noch rund 1 000 B (Schaetzung in der Uebergabe).
* **Stapel** (`seg0_messung.py last --job fp`): tiefster Stand 296 B im Job `fp` (alle Wege, auch Signale); Host-Harness: der Emulator selbst braucht ab Eintritt hoechstens 30 B (14 B gerettete Register,
  Rueckkehradresse, Argumente, `copyin`/`copyout`-Aufrufe).  Der bisherige Hoechstwert 332 B (Job `g2`) bleibt, Reserve damit unveraendert mindestens 128 B.
* **Pruefung**: (1) Host: `tests/test_plus_fpemu.py` fuehrt den **echten Assemblercode** (z8kasm + Z8000-Kern des Emulatorprojekts, `tools/plus/fphost.py`, `fpharness.cpp`) mit 12 000 Zufallsfaellen gegen das Modell aus
  (Rueckgabe, FP-Zustand, `r1..r14`, `ps`, `pc`, Speicher), 3 x 20 000 Faelle in der Handprobe ohne Abweichung; alle 11 gezielten Verderbungen des Assemblers (Rundung, Vorzeichen, Grenzen, Registerabbildung, Flags) werden rot (`test_asm_flds_grenzen_gegen_modell` mit 4 000 Randfaellen deckt die `flds`-Rundung ab).  (2) Gast: Job `fp` (`kfq` + `kfq1.s`,
  `mutos-plus/userspace/kregress/src/`, Soll `tests/kregress/soll/plus/fp.txt` aus `tools/plus/fptest.py`): 2 400 + 300 Faelle mit zufaelligem Zustand, Befehlsworte als Daten (unabhaengig vom `c1`), Hash ueber FP-Zustand,
  Register, Flags und Operandenspeicher gegen das Modell, dazu `fork`, `exec`, Prozesswechsel; auf dem Kernel `mutos_1216.plus-m0b` rot.
* **Befunde der Gast-Werkzeugkette** (beim Bau des Testprogramms): der Gast-`as` verstuemmelt das erste globale Symbol eines Moduls, wenn ein `ldm adresse,regs` (Speichern mit Absolutadresse) davor steht
  (hier umgangen: Speichern ueber den Stapel + `ldir`); externe Symbole sind in Befehlen der EPA-Familie (`fldd f0,_sym`) nicht moeglich (Daten daher im selben Modul in BSS); `cc -O` macht aus `0x4F00 | b` das
  Ergebnis `b` (im Test `+` statt `|`).  Nicht behoben, nur umgangen.

## 6. Umsetzung U3 (Rechenwerk und Wandlungen; 2026-12-16)

Quellen: `mutos-plus/kernel/asm/fpemu.s` (jetzt 1 968 B Text), Modell `tools/plus/fpmodell.py` (`stufe=3`).  *gemessen* = mit Befehl/Lauf belegt (Host-Harness `tests/test_plus_fpemu.py`, Gastjobs `fp`/`fpa`).

* **Befehle:** `fadd fsub fmul fdiv` (Register- und Speicherformen `faddd..fdivd`, `fadds..fdivs`; `fsubs`/`fdivs` kosten keinen eigenen Code) und `fldil`/`fldiq` in beiden Richtungen.  `fabs fint fsqr` bleiben `SIGINS`
  (Entscheidung des Projektinhabers, Plan 64 3d).  Rundung der Rechenbefehle zum Naechsten, bei Gleichstand gerade; `double -> long/quad` nach `user` (`rz` schneidet ab, sonst Naechstes/gerade, `rp`/`rm` wie `rn`); Ueberlauf,
  Division durch 0, Operand mit Exponent 7FF, Ergebnis ausserhalb des Ganzzahlbereichs: `SIGFPT`; Unterlauf: +0.  Bei jedem Fehler bleibt alles unveraendert (Ziel, Speicher, `user`, Flags): der Zielwert wird erst am
  Ende geschrieben.
* **Algorithmus (derselbe wie im Modell, `tools/plus/fpmodell.py`):** `unp` zerlegt einen `double` in Vorzeichen, Exponent und Mantisse `<< 10` (64 Bit in `rq0`); `pak` normalisiert (Linksschieben), setzt das "klebrige" Bit,
  rundet mit den 11 Schutzbits, setzt Exponent und Vorzeichen zusammen und prueft den Bereich.  `fadd/fsub`: Ordnen nach Betrag, Ausrichten mit Klebebit (Verschieben, Sammeln des verlorenen Bits), 64-Bit-Addition oder -Subtraktion;
  `fmul`: 64 Schleifenschritte Schieben-und-Addieren ueber `acc:mult` (128-Bit-Produkt, obere 64 Bit + Klebebit der unteren); `fdiv`: 55 Schritte Restdivision (Quotient 54-55 Bit + Klebebit des Rests);
  `fldil/fldiq` nach `double`: Betrag, Negieren, `pak`; nach Ganzzahl: Schieben um `1085 - e` mit Rundebit und Klebebit.  Alle Rechenwege kommen mit `rq0..rq4`, `r8..r13` ohne Stapel aus (Kontext r8/r10/r11 auf dem Stapel).
* **Aenderung am Modell (nicht vom Plan gefordert, deshalb hier begruendet):** `fldil`/`fldiq` akzeptieren als Registerpaar `rr` nur gerade Nummern bis 12 und als Vierfachregister nur Vielfache von 4 bis 8; `rr14` und `rq12` sind `SIGINS`
  (wie schon `fldctl`: `r14` und `r15` liegen im Trap-Rahmen nicht nebeneinander, `r15` ist der gesicherte Benutzerstapelzeiger bei `rp+16`).  `c1` erzeugt nur `rr0/rr2` (gemessen: `a2.s`), `modf` benutzt `rq0`.  Ausserdem prueft das Modell
  die Registernummer **vor** der Umwandlung (`SIGINS` vor `SIGFPT`); vorher kam bei falscher Nummer und zugleich unmoeglicher Zahl `SIGFPT`.  Sonst ist das Modell unveraendert (Rundung, Grenzen, 7FF, Null).
* **Groesse (gemessen):** Modul 1 968 B (U2: 1 002 B), dazu der Haken 32 B: **2 000 B** Emulator (Grenze 2 048 B).  Kurzsprung/`calr`-Umstellung (`calr` statt `call`, 39 Stellen -> -78 B) und gemeinsame Sprungstummel fuer `jr` (-46 B)
  waren noetig; ohne sie waeren es 2 120 B gewesen.  Die Marken `res`, `neg`, `sc`, `shl`, `pack`, `pz` sind im Gast-`as` Befehls-/Schluesselwoerter (Fehler "syntax error" beim Kernelbau): umbenannt (`rslt ngl scx shlp pak pzr`).
* **Pruefung (gemessen):**
  * Host (`tests/test_plus_fpemu.py`, FP_STUFE=3, der echte Assemblercode auf dem Z8000-Kern, bitgleich zum Modell einschliesslich Register, `ps`, `pc`, Speicher): je Rechenbefehl 2 000 Paare der Registerform (`M.vektoren`: Gleichstand, Ausloeschung,
    Exponentengrenzen, Nullen) + 200 Faelle mit 7FF-/Denormaloperanden + 666 spaerliche Paare fuer Gleichstand und Klebebit bei `fadd`/`fsub`; je Speicherform `d` und `s` 2 000 Paare mit `@Rn`, `DA`, `x(Rn)`; `fldil`/`fldiq` 2 000 Ganzzahlen in
    Registerrichtung und ~2 000 Doubles (Gleichstaende .5, Grenzen, 7FF, Rundungsarten) in Gegenrichtung; Registergrenzen (`rr14`, `rq12`, ungerade) -> `SIGINS`.  Bei jedem `SIGFPT` ist Ziel, Speicher, `user` und Flags unveraendert (Vergleich des ganzen Zustands).
  * 12 gezielte Verderbungen des Assemblers (`test_mutanten_werden_rot`: Addition/Subtraktion, Vorzeichen bei `fsub`, Schleifenzaehler von `fmul`/`fdiv`, Quotientenbit, Klebebit beim Ausrichten und bei `fmul`/`fdiv`, Rundung bei Gleichstand,
    Negieren bei `fldil`, Gleichstand bei `fldiq`, Bereichspruefung, Rundungsart) werden alle rot.  *Nicht* verderbbar: ein Klebebit fuer Abstand >= 64 (aequivalent, das Modell rundet gleich).
  * Gast (Kernel `plus-u3`): Job `fp` 1 500 + 300 gemischte Faelle gleich dem Modell (128 s); Job `fpa` (Stufe 3 der Testreihe) 16 Gruppen zu **2 000 Faellen je Befehlsform** (vier Rechenbefehle x Register/`d`/`s` und `fldil`/`fldiq` x beide Richtungen,
    insgesamt 32 000 Faelle) gleich dem Modell (649 s Wanduhr); alle 17 Tests auf `plus-u2` rot.  `fork`, `exec` (Zustand geloescht, `user` = 2) und Prozesswechsel im Job `fp` wie bei U2.
  * Regression auf `plus-u3`: Stufe 1 26/26, Stufe 2 63/63; Stapel 332 B (`g2`) und 296 B (`fpa`).  Stufe 3 gehoert zu U5, nicht gelaufen.

## 7. Anwendung U4: Gleitkomma in echten Programmen (2026-12-16)

Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-u3` (Emulator U3), `c1` und `libc.a` wie Plan 63 (`python3 -I tools/plus/ffltpr.py c1 --arbeit work/ffltpr`: Stufe 1 mit dem ausgelieferten `c1`, Stufe 2 = Fixpunkt, `libc_ffltpr.a`).
Werkzeug und Tests: `tools/plus/fpanw.py` (Gastlauf `gast`, Modelle der V7-Bibliothek), `tests/test_plus_fpanw.py` (Host schnell, Gast `gast`), Programme `tests/data/fpanw/`.
Alle Werte *gemessen*, Laufprotokolle unter `work/fpanw/t_<name>/lauf.log` (nicht eingecheckt, `pytest -m gast` erzeugt sie neu).

### 7.1 `c1` mit Dezimalkonstanten (Punkt 1)

* **`c1` stirbt nicht mehr** (Plan 63 §1a: "Fatal error" ohne Emulation).  Die Konstanten stehen als die IEEE-Worte im Objekt: `2.5` = 4004 0000 0000 0000, `-2.5`, `0.1` = 3FB9 9999 9999 999A, `123456.789`, `1.5e10`, `1e-300`, `1e300`, im Quelltext als Anfangswert (`double d = 2.5`) wie im Ausdruck (`return 2.5; x*3.25+0.5`).
* **Erwartung = V7-`atof`** (`fpanw.v7_atof`, Algorithmus von `gen/atof.c` mit `big = 2^53`, der Konstanten D0 `4340...` des MUTOS-`atof`, nicht 2^56 wie im V7-Text): das Gastergebnis ist **bitgleich** dem Modell.  Gegen das richtig gerundete Python: gleich bis auf **`1e300` und `1e-300` (je 4 ulp daneben)** -- der Algorithmus bildet 5^n durch wiederholtes Quadrieren, das ist kein Fehler des Emulators.  `123456789012345678` liegt 1 ulp unter dem richtigen Wert (die 18. Ziffer wird wegen `fl >= 2^53` nicht mehr aufgenommen).
* **Befund beim Test (von mir in Plan 63 verursacht, jetzt behoben):** `mutos-plus/userspace/c1/atof.s` (Datenwort-Quelle des `c1`-eigenen `atof`) enthielt die **absoluten Adressen** des Originalbilds (die vier Konstanten bei 888E/8896/889E/88A6 und die Ctype-Tabelle `__ctype_+1` = 8B2B).  Sobald sich die Textgroesse des `c1` aendert (Plan 63 `fltused`: +36 B), lesen sie falsche Daten: `atof` lieferte fuer **jede** Konstante mit Dezimalpunkt 0.  Behebung: Verweise `WV D0`, `D8`, `D10`, `D18` und `WV __ctype_+%1`.  Test rot mit dem Plan-63-`c1` (alle Konstanten 0), gruen mit der Behebung.

### 7.2 Die beiden offenen `c1`-Fehler aus `fltused.md` §7 und ein dritter (Punkt 7)

| Fehler | Ursache | Behebung (alle mit `-DC1_NO_...` abschaltbar, nur fuer Tests) | Test |
|---|---|---|---|
| `i = (a == b)` mit `double`: `fld i,r2`, vom `as` abgelehnt | Vorlagenbuchstabe `V` (`c10.c`) fragt `isfloat(p)`; fuer einen Vergleichsknoten sieht `isfloat` auf die Operanden (fuer die Wahl des Vergleichs), der WERT des Vergleichs ist aber `int` | `V` setzt kein `f` fuer Knoten mit `RELAT` (`C1_NO_RELFIX`) | `test_c1_relation_als_wert_gibt_int_speicherbefehl` (ausgeliefertes `c1`: `fld`, `as`: "illegal number or type of operands"; neu: `ld`, `cc -c` still) |
| `float`-Anfangswerte als 8 Byte in eine 4-Byte-Variable | `doinit` gibt `FLOAT` wie `DOUBLE` aus (vier Worte): falscher Wert (`float f = 2.5` lieferte 4004 0000 = 2,0625) und der Nachbar (Feldelement, naechste Variable) 4 Byte zu spaet | `dtof()` (c10.c): IEEE-Single, zum Naechsten/gerade, unter dem kleinsten normalen 0, Ueberlauf Fehlermeldung; ausserdem `float x = 0` -> 2 Worte (`C1_NO_FLOATINIT`) | `test_c1_float_anfangswerte_sind_ieee_single` (rot: 9 Eintraege zu 4 Worten; gruen: 2 Worte je `float`, Werte = `struct.pack(">f")` der Modellkonstante) |
| **neu:** `printf("%d", (int)x)` druckt 0 | Tabelle `sp52` (`table.s`, Umwandlung `double -> int` als Funktionsargument) schiebt `R'` (hohes Wort des `long` aus `fldil`) statt `R+'` (niedriges); die Zuweisung `i = x` war richtig | `push @,R+'` in `mutos-plus/userspace/c1/table.s` und neu erzeugtes `table_z8k.s` (`cvopt_z8k.py uebersetzen`, +2 B) | `test_c1_cast_double_nach_int_als_argument` (rot: `x=3: 0`; gruen: 3, 6, 3, 3, 3, 3) |

*Eine Beobachtung, die sich als Fehlalarm erwies:* `long`-Verschiebungen um 16 oder mehr Stellen (`(long)x << 19`) liefern mit diesem `cc` falsche Ergebnisse (gemessen: `4 << 19` ergab `4 << 16`); `dtof` rechnet deshalb nur mit 16-Bit-Woertern.  Nicht weiter untersucht.

Selbstbau: `ffltpr.py c1`: Stufe 1 (ausgeliefertes `c1`) 37 580 B, Stufe 2 = Stufe 3 **bytegleich 36 188 B** (Text 30 506), **Fixpunkt gruen**; `mutos-plus/userspace/c1/table.s`: `cvopt_z8k.py pruefen` (Bild == Tabelle) ist durch die Behebung absichtlich nicht mehr gleich (nur mit dem Arbeitsbild `c1.raw`, ohne dieses uebersprungen).

### 7.3 `printf %f %e %g` (Punkt 2)

`pf.c`: 46 Werte (0, -0, +-1, Halbe, 1/3, 12345.6789, 99.9996, 1e5..1e16, 123456789012345678, 1e-5..1e-300, 2.2e-308, 2^52, 2^53+1, 2^32, 9.2e18 ...) mal 15 Formate (`%f %e %g %.0f %.2f %.10f %12.3f %-12.3f %012.3f %.0e %.3e %.12e %.1g %.3g %.12g`) = 690 Ausgaben; die Werte kommen als rohe Worte (kein `c1`-Weg dazwischen).
* **Gast == V7-Modell (`fpanw.v7_format`: `ecvt.c`, `gcvt.c`, `fltpr.s` mit denselben IEEE-Operationen in Python): 690 von 690 gleich.**  Eine einzige Abweichung des Modells vom MUTOS-`fltpr`: dessen `pscien` schreibt den Exponenten richtig dreistellig (`e-300`), das V7-PDP-Original `:`/`N`.
* **Gast gegen das richtig gerundete C-`printf` (Python)** -- 503 gleich, der Rest erklaert (`fpanw.klasse`, kein "unerklaert"):
  * 157 **Stil** (gleiche Zahl, V7-Schreibweise): `%g` ohne fuehrende Null (`.1`, `.25`), `1.e+05` statt `100000`, `5.e+00` bei `%.0e` (der Punkt steht auch bei Genauigkeit 0).
  * 11 **Rundung**: `ecvt` addiert 5 hinter der letzten Stelle, Gleichstaende gehen **nach oben** (dezimale Halbe: `%.0f` von 0.5, 2.5 gibt `1`, `3` statt `0`, `2`; `0.125 %.2f` gibt `0.13`); Python rundet den exakten Binaerwert (halbe zur geraden).  Nie mehr als eine Einheit der letzten Stelle.
  * 7 **Ziffern hinter der 15..17. Stelle**: die Ziffern entstehen durch wiederholtes Multiplizieren mit 10 (`123456789012345678.0` gibt `...670`, richtig `...680`); gilt fuer alles ab etwa 1e16.
  * 12 **`%g` mit Exponent >= 100**: `gcvt` schreibt zwei Zeichen `decpt/10+'0'`, `decpt%10+'0'` (`1.e-:0` fuer 1e-100, `1.e-N0` fuer 1e-300); `%e` dagegen richtig.
* **Werte ab 2^63 gar nicht**: `1e22`, `6.02e23`, `1e100`, `1e300`, `1.8e308`, `9.3e18`, `-1e19`: `ecvt` ruft `modf`, das ab 2^63 `SIGFPT` bekommt (Kernabzug).  Nur festgehalten, Behebung U6 (`test_libc_modf_ab_2hoch63_gibt_sigfpt_bekannt_bis_u6` wird dann absichtlich rot).
* Ein langer `%f` (>= etwa 1e120) wuerde den 134-Byte-Puffer von `doprnt` ueberlaufen; wegen `modf` unerreichbar.
* Rot ohne Emulator: derselbe `pf` auf `plus-m0b` gibt keine einzige Zeile (`SIGINS`): `test_ohne_emulator_kernel_m0b_stirbt_printf_mit_sigins`.

### 7.4 `atof ecvt fcvt gcvt modf frexp ldexp` (Punkt 3)

`lib.c`: 125 Faelle, je einer in einem `fork`-Kind (`alarm(40)`); Gast == Modell fuer **alle 143 Ausgabezeilen** (`fpanw.lib_erwartet`, V7-Modelle plus die gemessenen Abweichungen von C):
* `atof`: 28 Texte (Vorzeichen, Leerzeichen, `.5`, `5.`, `1E3`, `+3.25e2`, `abc` -> 0, 1e300, 1e-300, 18 Ziffern, `1.7976931348623157e308` -> `SIGFPT` wegen 5^n-Ueberlauf).
* `modf`: richtig bis 2^63; **`modf(2^63)`, `2^64`, `1e22`, `1e300`: `SIGFPT` (Status 88)** wie gefordert nur festgehalten; `modf(-2^63)` geht (passt in 64 Bit).  Der Bruchteil einer Null ist `+0` (`modf(-0.0)`, `modf(-2^62)`: Python `-0.0`; Regel "eine errechnete Null ist +0").
* `frexp`: richtig, **`frexp(-0.0)` kehrt nie zurueck** (Fehler der Bibliothek, nicht des Emulators: `frexp.s` prueft `TESTL RR2` auf das ganze Wort einschliesslich Vorzeichen, normalisiert dann endlos); `frexp(+0.0)` geht.
* `ldexp`: richtig im normalen Bereich; `ldexp(1,1024)` -> `SIGFPT`; **kein Unterlauftest**: `ldexp(1,-1023)` gibt 0, `ldexp(1,-1100)` ein Wort mit uebergelaufenem Exponentenfeld (`FB30 0000 ...`, negativ und riesig statt 0).
* `ecvt/fcvt/gcvt`: 18 + 15 Faelle gleich dem V7-Modell (Ziffern, `decpt`, Vorzeichen), u. a. `fcvt(0.5, 0)`, Uebertrag `99.99 -> 100`, `(1e-300, 8)`.

### 7.5 Prozesse (Punkt 4)

* **Drei Programme zugleich, `fork` + `exec`** (`fpz`): der Elternprozess rechnet `sum(0)`, drei per `fork`+`execl` gestartete Kinder `sum(1..3)` (je 1500 Schritte `s = s + i*y/(i+k)`: `fldil fmul fdiv fadd`, zeitgeteilt); alle vier Ergebnisse **bitgleich Python** (`fpanw.fpz_summe`).
* **Swap mit lebenden FP-Registern** (`fsw`, `fsw1.s`): vier Kinder mit je 12 KB Daten laden `f0..f7` mit eigenem Muster (`ldf`), blockieren in `read` auf einer Pipe und werden vom Elternprozess nacheinander freigegeben; danach `stf` und Vergleich: `children 4 good 4 bad 0`.  **Dass wirklich ausgelagert wurde**: (a) `ps` waehrend des Wartens: zwei der Kinder `slp inode` **ohne `*`** (nicht im Kern); (b) die Plattenanforderungen des Kernels (Postfach-Log, `swap_last.anfragen`): **86 Swap-Schreib- und 82 Swap-Lese-Anforderungen** im Auslagerungsbereich (Bloecke 250..482); damit stimmen die Register nach Aus- und Einlagerung (`u` samt `u_fparea` wandert mit).  Mehr als vier Kinder: auf der Wurzel Typ 1 (244 Swapbloecke) bleibt die Maschine stehen -- auch **ohne** Gleitkomma (Kontrolle `-DNOFP`: gleiches Verhalten, `kregress_katalog.py`: "8 children halt the machine there"), kein Fehler des Emulators.

### 7.6 Signale (Punkt 5)

`fpsig.c`, jeder Fall in einem Kind mit `alarm(60)`:

| Fall | gemessen |
|---|---|
| Division durch 0, kein Handler | Status 0x88: von `SIGFPT` (8) getoetet, Kernabzug |
| Handler (`signal(8, h)`) ruft `exit(7)` | wird aufgerufen, Status 0x700 |
| Handler **kehrt zurueck** | der Handler wird einmal aufgerufen, danach laeuft das Programm **hinter** dem fehlerhaften Befehl weiter (die Division wird nicht wiederholt, das Ziel bleibt unveraendert); Status 0x100 (das `exit(1)` hinter der Division) |
| Handler `longjmp` ins Hauptprogramm, 3 mal | geht; 3 Aufrufe, `setjmp` liefert 1, danach normaler Ablauf (Status 0x500) |
| gewoehnliches `setjmp`/`longjmp` (kein FP, kein Signal), 3 mal | geht (`back i i+1`) |
| `longjmp` aus dem Handler eines gewoehnlichen Signals (`SIGINT` per `kill`), 3 mal | geht |
| `SIGINT`-Handler kehrt zurueck, waehrend ein `double`-Ausdruck in einer Schleife laeuft | Ergebnis richtig (`x == 3`, ein Aufruf) |

Die "Schleife mit zufaelligem `r14`", die der U2-Agent im libc-`longjmp` sah, trat **nicht** auf: der libc-`longjmp` laeuft die `r14`-Kette bis zum gesicherten Rahmen ab (`setjmp.s`), das ging in allen drei `longjmp`-Faellen.  *Annahme* zur U2-Beobachtung: ein `longjmp` auf einen Rahmen, der nicht auf der aktuellen Kette liegt (anderer Aufrufweg), laeuft dort ueber die Kette hinaus; nicht gemessen.

### 7.7 Zeit (Punkt 6)

Gemessen als Zyklen der emulierten Maschine zwischen den Markern zweier Gastbefehle (Debugger-Log, `fpanw.marken_zyklen`); Umrechnung mit dem Takt **4 MHz** des U8001 (*Annahme* nach `doc/referenz/a5120_16.md`).  `fpt KIND 3000` fuehrt 3000 Schleifendurchlaeufe aus; die Differenz zweier Arten ist ein Befehl:

| Befehl (je Aufruf, einschliesslich Trap, Dekodieren, Emulation) | Zyklen | ms bei 4 MHz |
|---|---|---|
| `fldd` (laden/speichern) | 2 359 | 0,59 |
| `fldil` (int -> double; mit `ld`, `exts`) | 3 184 | 0,80 |
| `faddd` | 4 217 | 1,05 |
| `fmuld` | 7 551 | 1,89 |
| `fdivd` | 7 134 | 1,78 |
| ein `printf("%f\n")` (60 mal, im Mittel) | 409 229 | **102** |

(U-Schaetzung §4.6: 0,5-0,7 / 1,0-1,3 / 1,1-1,4 / 3,2-4,5 ms: `fmul`/`fdiv` ~ zweimal bzw. halb so teuer wie geschaetzt.)  **Programme ohne Gleitkomma: keine Kosten** -- der Haken in `trap.c` sitzt nur im Fall "extended instruction"; gemessen: dieselben Befehle (20 000 Systemaufrufe, Ganzzahlschleife, `cc -c`) auf `plus-u3` und `plus-m0b` unterscheiden sich um **weniger als 0,02 %** (Verhaeltnisse u3/m0b 1,000004, 0,999997, 1,000005, 0,999997, 1,000195; Test `test_programme_ohne_gleitkomma_kosten_keine_zeit`).

### 7.8 Nicht gemacht / offen

* Die Zeitmessung beruht auf dem Zykluszaehler des Emulators und der Annahme 4 MHz; keine Messung an der echten Maschine.
* `frexp(-0.0)`, `ldexp` ohne Unterlauftest, `modf >= 2^63` (U6), `%g` mit Exponent >= 100: Befunde, nicht behoben (Bibliothek; U6 oder spaeter).
* Mehr als vier Kinder im Swap-Test auf der Wurzel Typ 1 (Maschine bleibt stehen, vorbestehend).
* Kein Fehler in `mutos-plus/kernel/asm/fpemu.s` gefunden.

## 8. Umsetzung U6: `libm` und die Reparatur von `modf`, `frexp`, `ldexp` (2026-12-16)

Quellen: `mutos-plus/userspace/libm/` (16 V7-Quellen **unveraendert** aus `original/unix-v7/usr/src/libm`, dazu `math.h`, `errno.h`), `mutos-plus/userspace/libc/{modf,frexp,ldexp}.c` (neu, ersetzen die Datenwort-Glieder `modf.s frexp.s ldexp.s` in der Bibliothek), Werkzeug `tools/plus/libm.py bauen`, Tests `tests/test_plus_libm.py` (7 Host-, 8 Gasttests), Ausfuehrung `tools/plus/libmtest.py`.  Alles *gemessen* auf dem Kernel `plus-u3`, Laeufe unter `work/u6/` (nicht eingecheckt).

### 8.1 Archiv

* **Der Blocker aus Plan 56 ist weg**: die 16 Quellen uebersetzen mit dem `c1` aus U4 ohne Fehler (`cc -c`, ohne `-O`: das V7-`compall` nimmt `-O`; dem ausgelieferten `c2` traue ich bei Gleitkommacode nicht).  Enthalten: `sin cos tan asin acos atan atan2 sinh cosh tanh exp log log10 pow sqrt hypot cabs floor ceil fabs j0 j1 y0 y1 jn yn`; die V7-`math.h` deklariert `fmod` und `gamma`, die V7-`libm` hat keine (nicht gebaut).
* `math.h` (Plus-Fassung): `HUGE` ist `1.7e308` (V7 PDP-11: 1.7e38, `LOGHUGE 39`; hier `709`); *nicht* der groesste `double`, weil `atof` des `c1` fuer `1.7976931348623157e308` den Exponenten `7FF` (NaN) ergibt.
* **`libm.a`**: 16 Glieder in einer Reihenfolge, die der Ein-Durchlauf-`ld` braucht (Plan 63 A1: ein Glied steht **hinter** allen, die es brauchen; `libm.py ordnung`, Host-Test): `tanh tan sinh pow jn j1 j0 sin log hypot fabs exp floor asin sqrt atan`; **31 502 B** Archiv.  Davon sind aber nur **8 396 B Text und 2 008 B Daten**; der Rest (10 404 B Relokation, 10 020 B Symbole, auch alle lokalen Marken `L123`) wird beim Binden nicht in das Programm uebernommen.  Ein Programm bindet nur die Glieder, die es braucht (`sqrt.o` + `frexp.o` etwa 1,5 KB).
* Ablage: `work/u6/bau/libm.a` (und `libc_u6.a`); auf **keine** Auslieferungsdiskette.  Zum Binden: `cc -o x x.c /mnt/libm.a` oder `ld ... libm.a libc.a`.
* `libc_u6.a` = die `libc.a` aus Plan 63 mit den Gliedern `modf.o frexp.o ldexp.o` ersetzt (Reihenfolge und Kopfdaten gleich; 73 168 B, vorher 72 024 B: modf 804 B Objekt, frexp 376 B, ldexp 616 B; Text zusammen groesser als die Datenwort-Glieder).  **Programme ohne Gleitkomma bleiben bytegleich**: `p_int` mit `libc_ffltpr.a` und mit `libc_u6.a` gebunden: gleiche Datei (`test_groessen_ohne_gleitkomma`, Text/Daten/bss und Bytes gleich), denn `modf/frexp/ldexp` werden ohne Gleitkomma nicht gebunden.

### 8.2 Genauigkeit gegen mpmath (Punkt "jede Funktion")

268 Faelle (22 Funktionen, je 6-17 Argumente: Null, negativ, Naehe der Pole, grosse Argumente, Bereichsgrenzen, Fehlerfaelle), jeder in einem `fork`-Kind; Referenz mpmath mit 50 Stellen auf `double` gerundet; gemessen in ulp des genauen Werts.  Toleranzen `libmtest.toleranz` (absolut, begruendet im Quelltext); **alle Faelle innerhalb**, groesstes Verhaeltnis Fehler/Toleranz 0,79 (`sin`):

| Funktion | max. Fehler (ulp, ohne die Ausreisser unten) | Anmerkung |
|---|---|---|
| `atan` `atan2` `sqrt` `tanh` `hypot` `log10` | 0,3 - 1,7 | fast richtig gerundet |
| `log` | 5,5 | |
| `sinh` `cosh` | 8 | `exp`-Abzug |
| `jn` `yn` `y0` `y1` | 12,7 / 21,4 / 60 / 92 | absolut < 1,4e-15 |
| `tan` | 153 | Argumentreduktion (bei 100: 3,5e-14 absolut) |
| `asin` | 35,5 | verliert Stellen bei 0,999999 (absolut 8e-15) |
| `exp` | 256 (700: 3e-16 relativ x 700) | der Fehler waechst mit dem Betrag des Arguments (Rundung von `arg*log2e`) |
| `pow` | 457 (`10^300`: 9,999999999999321e299) | gleicher Grund: `exp(y*log(x))`, Fehler ~ `|y ln x|` mal 2^-52 |
| `j0` `j1` | 283 / 129 | in der Naehe der Nullstellen ist ein ulp-Mass sinnlos |
| `sin` `cos` | 4 968 / 2,2e6 | die **Ausreisser**: `sin(6.28)` (Wert -3e-3: Ausloeschung, absolut 1e-15), `sin(1e5)` (absolut 1,5e-11 = 1e-16 mal Argument: Argumentreduktion rechnet mit `modf` und der 55-Bit-Konstante), `cos(pi/2)` (Wert 6e-17, absolut 1,1e-16), `acos(0.999999)` (Wert 1,4e-3, Differenz 8e-15), `j0`/`j1` an der Nullstelle, `exp(-740)` (unter der kleinsten normalen Zahl: der Emulator hat keine Denormale: 0) |

* **Fehlerfaelle mit `errno`** (genau wie V7, gemessen): `sqrt(-1)` 0, `EDOM`; `log(0)`, `log(-1)`: `-HUGE`, `EDOM`; `log10(<=0)`: `-HUGE*log10(e)` = `-7,38e307`, `EDOM` (V7 multipliziert die Fehlerzahl von `log`); `asin/acos(|x|>1)`: 0, `EDOM`; `pow(0,0)`, `pow(0,<0)`, `pow(<0, 0.5)`: 0, `EDOM`; `y0 y1 (<=0)`, `yn(n, <=0)`: `-HUGE`, `EDOM`; `exp(>709.78)`: `ERANGE` (bis 10000 ueber `ldexp`: groesster `double`, ueber 10000 `HUGE`); `exp(<-745)`: 0; `pow` mit Ueberlauf `ERANGE`.  `fabs` ohne Fehler.
* **Nachgewiesen nicht erreichbar (V7-Verhalten)**: kein Fehler fuer `tan`-Polstelle (`1.5707963...` ist im `double` nicht der Pol).
* Gemessen ohne Befund: das V7-`libm` rechnet mit den 55 Bit Mantisse der PDP-11 gedacht (die Konstanten haben 22 Stellen), auf dem 53-Bit-`double` des Emulators ergibt das die obigen Fehler; die Algorithmen sind nicht auf IEEE zugeschnitten (z. B. `sqrt` Newton mit fester Schrittzahl, korrekt gerundet auf 0,6 ulp).

### 8.3 `modf`, `floor`, `ceil` und `printf` ab 2^63 (Punkt 2)

* **Neues `modf`** (C, `mutos-plus/userspace/libc/modf.c`): ab `|x| >= 2^52` ist der ganze Teil `x` selbst und der Bruchteil 0 (Entscheidung des Projektinhabers, Plan §3d); darunter wird die Mantisse ueber die vier 16-Bit-Woerter ohne Gleitkommabefehl abgeschnitten (`*ip`), der Bruchteil ist `x - *ip` (eine einzige Subtraktion, exakt).  Kein 64-Bit-Zwischenwert mehr, also kein `SIGFPT`.
* **Rot/gruen** (`test_modf_frexp_ldexp_repariert_gleich_dem_soll`, `..._vorher_rot`, `test_libm_floor_ceil_bei_2hoch63_...`): `modf`, `floor`, `ceil` bei `2^52`, `2^52+1`, `2^53`, `2^62`, `2^63`, `2^64`, `1e22`, `1e300`, `DBL_MAX`, je auch negativ, `0.5`, `-0.5`, `4503599627370495.5`: mit der Plan-63-Bibliothek Status 0x88 (`SIGFPT` mit Kernabzug) fuer alle Betraege >= 2^63 (und `x < -2^63`); mit der Reparatur Wert und Bruchteil gleich Python.  Eine Null als ganzer Teil behaelt das Vorzeichen (`modf(-0.5)` gibt `-0`, `modf(-0.0)` `-0`); der Bruchteil einer ganzen Zahl ist `+0`.
* **`printf` ab 2^63** (`pfb`-Faelle): `%e %g %.12e %.12g %.0e %.0f %.3f` fuer `2^63`, `9.3e18`, `-1e19`, `1e22`, `6.02214076e23`, `12345678901234567890`, `2^100`, `-2^70`, `1e30`, `1.5e45`, `7.77e60` **gleich dem V7-Modell**; vorher alle `SIGFPT`.  Grenze: der V7-`ecvt` hat 80 Byte Puffer.  Ab **79 ganzzahligen Stellen** (`1e78`, `1e100`, `1e300`, `DBL_MAX`) schreibt `ecvt` vor den Puffer, `%f` haengt NUL-Bytes an (gemessen `1e78 %.3f` = 79 Ziffern, `.`, drei NUL), `%g` schreibt den Exponenten als `:0`/`N0` (zwei Zeichen `decpt/10+'0'`); `%e` bleibt richtig.  Das war der Stand vor 8.4 (letzter Absatz): dort ist es behoben.

*Entscheidung Projektinhaber 2026-12-18:* `%f` bei Werten ab 1e79 gibt die fuehrenden Ziffern ohne Groessenordnung aus -- so belassen (kein Umbau von `fltpr`/`doprnt`; `%e`/`%g` sind richtig).

### 8.4 `frexp` und `ldexp` (Punkt 3)

* **`frexp`** (C, `frexp.c`): Exponentenfeld 0 -> Null (Ergebnis `x`, Exponent 0), sonst Mantisse aus den Woertern; `frexp(-0.0)` kehrt zurueck (vorher `SIGALRM` nach 40 s, Endlosschleife der Normalisierung).  Alle 30 Werte (auch `2^63`, `1e300`, `DBL_MAX`) gleich `math.frexp`.
* **`ldexp`** (C, `ldexp.c`): Ergebnisexponent <= 0: Unterlauf gibt `+0` (V7 `ldexp11.s`: Null; der Emulator kennt keine Denormale und keine Null mit Vorzeichen als Ergebnis: `ldexp(-1, -1100)` gibt `+0`); Ergebnisexponent >= 7FF: **`errno = ERANGE`, Ergebnis `+-` groesster `double`** (V7 `ldexp11.s`: `HUGE`, `ERANGE`; hier der groesste `double`, weil `HUGE` aus `math.h` nicht in die libc gehoert); `ldexp(0, n)` = 0.  Vorher: Ueberlauf `SIGFPT`, Unterlauf ein Exponentenfeld, das ueberlaeuft (`ldexp(1,-1100)` gab `FB30 0000 ...`).
* **Rot/gruen**: 20 Paare (`LD_PAARE`: `n = 0, +-10, 1023, 1024, -1022, -1023, -1100, 2000, +-30000`, Nullen, `1e300` mal 2^10, 1.5 mal 2^1024): neu alle gleich dem Modell; alt 7 Abweichungen (Status 0x88 bei Ueberlauf, falsches Exponentenfeld, Vorzeichen der Null).
* `errno` nach `ldexp`: `ERANGE` (34) nur bei Ueberlauf, sonst unveraendert.

* **`ecvt`/`fcvt` ohne Pufferueberlauf** (C, `mutos-plus/userspace/libc/ecvt.c`, `gcvt.c`; Bau `python3 -I tools/plus/ecvtfix.py bauen` -> `work/ecvt/bau/libc_ecvt.a` = `libc_u6.a` mit den Gliedern `ecvt.o` 2 568 B und `gcvt.o` 1 608 B ersetzt): **Ursache** ist die V7-Schleife `*--p1 = ...` ab `&buf[80]`: sie sammelt die ganzzahligen Ziffern rueckwaerts im Puffer; ab 80 Stellen (V7 prueft das nicht) laeuft `p1` vor `buf` (gemessen ab `1e79`; die 79 Stellen von `1e78` passen gerade, dort fehlen nur die NUL-Bytes unten).  Der Ziffernstring ist ausserdem kein `%f`-Problem allein: `fltpr` (`pfloat`) druckt `decpt` Zeichen und danach `ndigit` weitere aus dem String, ohne nach dem NUL zu sehen, in den 134-B-Puffer von `doprnt`.  **Behebung** (kleinste richtige): Ziffern in ein lokales Feld `tmp[320]` (`DBL_MAX` hat 309 Stellen), davon nur die fuehrenden `NDIG-1` (79) in `buf`; `ecvt` (`eflag` 1) behaelt das wahre `decpt`.  Fuer `fcvt` ohne weiteres Eingreifen wuerde `decpt` Zeichen gedruckt, die nicht im Puffer stehen; deshalb wird bei mehr als 17 ganzzahligen Stellen (jede weitere ist Rauschen der 53-Bit-Mantisse) und `decpt+ndigit > 79` auf `max(17, 79-ndigit)` fuehrende Ziffern gekuerzt und `decpt` gleich gesetzt: **`%f` von `1e78 ... DBL_MAX` druckt die fuehrenden Ziffern (76 bei `%.3f`, 79 bei `%.0f`), aber nicht die Groessenordnung** (`1e300` erscheint als 79-stellige Zahl); bewusst, weil `fltpr` und der Puffer von `doprnt` nichts anderes zulassen (Aenderung an `fltpr.s`/`doprnt.s` waere ein Eingriff in Datenwort-Quellen).  Spaetere BSD-Fassungen begrenzen `ndigit` auf den Puffer und geben den Rest auf; eine eigene Erkennung wie hier nutzen sie nicht (nicht gemessen, aus der Erinnerung).  Unter 17 Stellen und fuer `decpt+ndigit <= 79` ist alles wie vorher.
* **`%g`/`gcvt` mit dreistelligem Exponenten** (eigener, kleiner Fehler in `gcvt.c`, nicht in `fltpr`): V7 schreibt immer zwei Zeichen `decpt/10+'0'`, `decpt%10+'0'`; ab Exponent 100 kam `:0` (100..109) oder `N0` (300).  Das traf auch `1e-100`, `1e-300` (die alten Modelle in `fpanw.py` bildeten das ab).  Behoben: dritte Ziffer `decpt/100+'0'`.  `%e` (`fltpr`) war immer richtig.
* **Rot/gruen** (`tests/test_plus_ecvt.py`, Gast, 14 Werte in je 7 Formaten und `ecvt`/`fcvt` direkt, jeder Wert in einem `fork`-Kind): `0`, `1.5`, `1e10`, `2^63`, `1e-300`, `12345.6789`, `1e-100`, `1e70` unveraendert gegenueber der alten Bibliothek (ausser `%g` von `1e-100`/`1e-300`); `1e78`, `1e79`, `1e100`, `1e300`, `DBL_MAX`, `-1e200` gleich dem Modell `ecvtfix.cvt_neu` (kein NUL, `1e100` -> `1.e+100`); alte Bibliothek: NUL-Bytes, `:0`, bei `1e100` ein String mit Ziffern an falscher Stelle.  Smoke: `pf.c` (46 Werte, 15 Formate, Plan 64 U4) mit der neuen Bibliothek gleich dem V7-Modell.

### 8.5 Die Verschiebung eines `long` um 16 oder mehr (Punkt 4)

Gemessen (Quelle `tools/plus/fpanw.py shl_quelle`, 155 Verschiebungen, alt und neu): **ein Fehler, in beiden `c1`** (dem ausgelieferten und dem aus Plan 63/64), und nur eine Form:

| Form | Ergebnis |
|---|---|
| `long << Konstante`, Zaehler 1..16 | richtig |
| `long << Konstante`, Zaehler **17..31** | **falsch**: wie `<< 16` (`0x12345678 << 17` gibt `0x56780000`) |
| `long >> Konstante` (vorzeichenbehaftet) 1..31 | richtig |
| `long << Variable`, `>> Variable` 1..31 | richtig |
| `1L << Konstante` (beide Operanden Konstanten, vom `c1` gefaltet) 1..31 | richtig |
| `unsigned long` | gibt es in diesem `cc` nicht ("Misplaced 'long'") |

**Ursache** (leicht zu sehen): `mutos-plus/userspace/c1/c12.c`, Funktion `optim`, Fall `LSHIFT/RSHIFT/ASLSH/ASRSH`: `/* Not V7: shift counts are clamped (a long count <= 32 is still cut at 16) */ if (tree->type==LONG && tree->tr2->value>32) ... = 32; else if (tree->tr2->value>16) ... = 16;` -- die `else if` gilt auch fuer `LONG` mit Zaehler 17..32; der Kommentar beschreibt das Verhalten des **Originals** (aus dem Bild rekonstruiert), es ist also ein Fehler der Hersteller-`c1`, den die Rekonstruktion treu uebernommen hat.  Die Rechtsverschiebung ist nicht betroffen, weil sie vorher als negative Linksverschiebung ankommt (Zaehler < 0).  Der erzeugte Befehl ist `slal rr2,#%10`.  **Betroffener Code im Repository: keiner gefunden.**  Gesucht (Quellen `kernel/`, `userspace/` ohne `libc_alt` und `work`): Zaehler 17..31 als Zahl (`<< 17` ...): nur `1L<<24`, `1L<<16`, `1L<<30` (`adb/main.c`, `libm/sqrt.c`): Konstantenfaltung, richtig; `<< BSHIFT` (9), `<< TYLEN`, `<< HALFLONG` (16): im sicheren Bereich.  Nicht durchsucht: Makros, deren Zaehler erst nach der Auswertung 17+ wird.

**Behoben (2026-12-18, Plan 64 U6 Punkt 4).**  `c12.c`: die Kappung auf 16 gilt nur noch fuer Nicht-`long` (`else if (tree->type!=LONG && tree->tr2->value>16)`), unter dem Schalter `C1_NO_SHLFIX` (`-DC1_NO_SHLFIX` = alter Text, wie `C1_NO_RELFIX`/`C1_NO_FLOATINIT`, nur fuer Tests).  Ein `long`-Zaehler 17..32 bleibt, einer ueber 32 wird auf 32 gekappt (wie vorher).  Randwerte *gemessen* (Quelle `fpanw.shl_quelle`, 164 Zeilen): `lv << 16` richtig (schon vorher), `lv << 32`, `<< 33`, `<< 40` gleich 0 und `lvn >> 32`, `>> 40` gleich `0xFFFFFFFF` (die ganze Zahl herausgeschoben; `<< 32` gab mit dem alten `c1` noch `0x56780000`, `<< 33` und mehr waren schon richtig, weil sie den ersten Zweig der Kappung nahmen); `int << 15/16/17` und `int >> 17` unveraendert richtig (Kappung auf 16 fuer `int` bleibt).
Beleg `tests/test_plus_c1shift.py` (Gast, ~4 min): Programm mit `long << c` fuer c = 1..31 (darunter 1, 15, 16, 17, 24, 31), `>> c`, `1L << c`, Variablenzaehler, Zaehler 32/33/40 und `int`-Schiebungen; mit dem **ausgelieferten** `c1` rot (genau 16 von 164 Zeilen falsch: `Lc 17..31` und `E32`), mit dem neuen `c1` (`ffltpr.py c1 --arbeit work/c1shift`, Stufe 2) gruen (164 von 164).  Selbstbau-Fixpunkt des `c1` (Stufe 2 == Stufe 3, 36 196 B) gehalten.  **Kernel unveraendert** (*gemessen*): `gastbau.py bauen` mit dem neuen `c1` auf der usr-Diskette gibt sha256 `9f834eaf...9456` (= `plus-l1kopt`), Text+Daten 34 678 B.  Ausgelieferte Programme: nicht neu gebaut; die Quellensuche oben fand keine betroffene Verschiebung.
