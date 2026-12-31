# Gastbau des Kernels (MUTOS-plus)

Plan: `doc/plan/47_mutos_plus.md` §7.  Arbeitsordner der Messungen: `/tmp/mplus/<schritt>/`.

## 0. Gastlauf mit Diskettenwechsel (`tools/plus/gastlauf.py`, P1.0)

`lauf(arbeit, disketten, befehle, rueck, boot_hfe=None, ausfuehrbar=(), frist=...)`: `disketten` = Liste von `{name: bytes}` (je Eintrag eine
26x128-MFM-Quelldiskette, Disk 0 wird als D/`/mnt` eingelegt); `befehle` = Shellbefehle oder `("wechsel", i)`.  Der Wechsel macht im Gast
`cd /; /etc/umount /dev/rk3`, im Debugger `eject D` + `mount D d<i>.hfe`, im Gast `/etc/mount /dev/rk3 /mnt; cd /mnt`.  Jeder Schritt endet mit einer
Marke (`cat fertigN`); die Marken des Umhaengens liegen auf A (`/tmp`), alle anderen auf jeder Quelldiskette.  Dateien bekommen mtime 1987.
Ohne Emulator: `Fehlt` bzw. Exit 77 (`python3 -I tools/plus/gastlauf.py [arbeit]` fuehrt die Probe aus).

Probe (gemessen 2026-11-16, Arbeitsordner `/tmp/mplus/p1_0/`, 26 s Wanduhr): Disk 1 `a.txt`, Disk 2 `b.txt`; `cat a.txt >/tmp/a`, Wechsel,
`cat b.txt >/tmp/b`, `ls /mnt >/tmp/l` -> `/tmp/a` = `AAA`, `/tmp/b` = `BBB`, `/tmp/l` = `b.txt fertig1..fertig5` (ohne `a.txt`).  **Abnahme erreicht.**
Das Umhaengen im laufenden Gast (Debugger `eject`/`mount` nach `umount`) funktioniert ohne Zusatzmassnahmen.

## 1. Ausgangsmessung des natuerlichen Baus

**Stand 2026-11-16: BLOCKIERT (P1.1 nicht abgenommen).**  Das Uebersetzen im Gast gelingt, der natuerliche Bau scheitert aber vor dem
Gast-`make`, weil die Quelldiskette D (`/mnt`) die heutigen Quellen nicht mehr fasst.

Befehl (gemessen, 2026-11-16):
`python3 tools/kernel/gesamtbau.py --arbeit /tmp/mplus/p1_1 --uebersetzen --natuerlich --boot >/tmp/mplus/p1_1.log 2>&1`

* `--uebersetzen`: sechs parallele Gastlaeufe (`cc -O -c`), ca. 5 Min. Wanduhr, 30 Objekte in `/tmp/mplus/p1_1/obj/` (gemessen).
* `natuerlicher Bau: 60 Dateien, 291861 Byte` (Log); im Arbeitsordner `gast_nat/q/` 65 Dateien, 312 414 Byte inkl. `fertig*`-Marken.
* `gast_as.gast_befehle` -> `k1520disktool put quelle.hfe ...` bricht ab: `Fehler: Kein Platz mehr auf dem Datentraeger`
  (Abbruch bei `sys1.c`; Log `/tmp/mplus/p1_1.log`, `RuntimeError: put:` in `gast_as.py:203`).
* Kapazitaet einer leeren `mutos8k_26x128_mfm`-Diskette: **239 KB frei** (`k1520disktool ls <leer.hfe> -l`, gemessen).  Bedarf: 291 861 B Nutzdaten
  (ohne Blockrundung; `mutos-plus/kernel/c`+`mutos-plus/kernel/conf` allein 228 239 B, `mutos-plus/kernel/h` 48 682 B).
* Ursache (abgeleitet): `doc/kernel/gesamtbau.md` nennt fuer den Lauf vom 2026-10-28 "Quellen+Header 172 KB".  Seitdem sind die C-Quellen und Header
  durch Plan 43 (Kommentare, bytegleiche Umformungen) und die Hippe-Angleichung gewachsen (`git diff --stat 01e126b..HEAD -- mutos-plus/kernel/c mutos-plus/kernel/h mutos-plus/kernel/conf`:
  53 Dateien, +5475/-2370 Zeilen; z. B. `tty2.c` 16 076 -> 23 239 B).
* Folge: Messwerte (Text/Daten/BSS, b1..b11, sha256 von `lk`/`mutos_1216.nat`) liegen **nicht** vor.

Nicht behoben, weil die Abhilfe Dateien von `main` betrifft (Plan 47 §6 Regel 2): `tools/kernel/gesamtbau.py` (`nat_quellen`) / `gast_as.py` (`gast_befehle`)
legen alles auf eine 239-KB-Diskette.  Moegliche Wege (Empfehlung: erster):
1. Neues Hostwerkzeug unter `tools/plus/`, das `nat_quellen` importiert und die Quellen **ohne Kommentare/Leerraum** auf D legt (der Kernel aendert sich
   dadurch nicht; Pruefung: Objekte bytegleich zu `/tmp/mplus/p1_1/obj/`).  Reicht rechnerisch nur, wenn der Rest unter 239 KB faellt (Annahme, ungemessen).
2. Aufteilen auf zwei Disketten (D und eine weitere); alle vier Laufwerke sind aber belegt (A `/tmp`, B `/usr`, C Wurzel, D `/mnt`).
3. Eine groessere Diskette fuer D (`--blocks`/anderes `--fs`), sofern der Emulator ein passendes Format fuer `rk3` kennt (ungeprueft).

### 1.1 Zweiter Versuch mit Diskettenwechsel (`tools/plus/basis.py`, gemessen 2026-11-16)

Aufruf: `python3 -I tools/plus/basis.py --boot` (Objekte aus `/tmp/mplus/p1_1/obj/`, `nat_quellen` auf zwei Quelldisketten verteilt, Gastlauf mit `gastlauf.lauf`).
* Disk 1: 41 Dateien, 184 852 B (Header, `make`, `mk1`, C-Dateien `alloc`..`sig`); Disk 2: 46 Dateien, 197 015 B (Header, `make`, `Makefile`, `slp`..`sysent`,
  `low/bss/shim/dn*.s`, `abs.o`).  Beide passen.
* Lauf 1 (907 s): `ld:bss.o: output error` -- A (`/tmp`) voll.  `bss.o` besteht aus 35 948 B Nullen (BSS als Daten), `lk` 53 864 B, dazu Zwischendateien von `ld`.
* Lauf 2: `bss.o` nach `/mnt` -> `no space on dev 4/3`.
* Lauf 3 (1028 s, Log `/tmp/mplus/p1_1_basis3.log`): `as -u -o /bss.o` auf die **Wurzel** (40 KB frei) -> `make` und `ld` laufen durch.
  `lk`: text 34 652, data 19 196, **bss 2**; sha256 `8dce008cf1605283c8b94e12a6b82a4436f221394aa6a81d131398aff7a6d60d`.
  Kernel Text+Daten 36 290 B (Original 36 288), BSS 8DC2..D258 -> `basis.py` bricht mit "BSS reaches over the mailbox" ab; kein Boot.

**Ursachen (abgeleitet aus Objekten und Karte, 2026-11-16):**
1. Text 34 652 statt 34 650: der Fehler des Original-`c2` in `ttyinput` kostet das Original ein Wort, unser `cc` erzeugt es (Abweichung #1, `doc/herkunft/tty2.md`).
   Seit Plan 43 ist der uebrige Text bytegleich lang; am 2026-10-28 war der natuerliche Text noch 266 B kuerzer und liess Platz.
2. `bss 2`: `int nested;` in `mutos-plus/kernel/c/trap.c` ist ein Common (2 B), das in `bss.s` keinen Namen hat (Original: 88E0); `ld` legt es hinter die BSS.
   (`_cfreeli` ist ebenfalls ein Common, wird aber von `abs.o` definiert.)
3. Die Grenze **D256 ist zu eng gezogen, die echte Grenze ist D266**: `cfree` (50 x 16 = 800 B, `mutos-plus/kernel/c/ureg.c`) liegt im Original bei CF46..D266,
   unmittelbar danach `cfreelist` (D266, erstes absolutes Symbol in `abs.o`).  `bss.s` (z8kdis bis `BSS_BIS` = D256) deklariert `_cfree` nur mit 784 B (`%310`);
   der letzte Block von `cfree` liegt auch im Original jenseits D256.  Massgeblich: Ende von `cfree` (Anfang + 800) <= D266.
4. Mit 1.-2. liegt `cfree` 4 B zu hoch und ueberschriebe `cfreelist`.  Im Original ist zwischen BSS und D266 kein Byte frei.
Folge fuer P1: die extrahierten Quellen brauchen 4 B Platz in der BSS.  Weg: Plan 47 §7 P1.3 (Nachtrag 2026-11-16).

## 1.2 Bau aus `mutos-plus/kernel/asm/` (P1.3, Vorgriff auf P1.5; gemessen 2026-11-16)

Aufruf: `python3 -I tools/plus/basis.py --plus --arbeit /tmp/mplus/p1_3` (Quellen aus `mutos-plus/kernel/asm`, `mutos-plus/kernel/c`, `mutos-plus/kernel/conf`, `mutos-plus/kernel/h`; `NCLIST` 49, `_nested` benannt,
`/bss.o` auf der Wurzel; Log `/tmp/mplus/p1_3/lauf.log`, 897 s Wanduhr, zwei Quelldisketten mit 184 852 B und 197 161 B).
* `make1.log`/`make2.log` ohne Fehler, `lk` entsteht.  `lk`: text 34 652, data 19 198, **bss 0**; sha256 `9e0681c3b0d18b39938bb4166361cd60132ef3ec53346b4ee893b4beaff0486e`.
* Text+Daten des Kernels = 34 652 + 19 198 - 17 560 (BSS-Nullen, Summe der Groessen in `bss.s` = 0x4498) = **8DC2** (36 290 B; Original 36 288 = 8DC0, +2 durch `ttyinput`).
* BSS 8DC2..D25A, `_cfree` endet bei **D258** (Grenze D266, 14 B Reserve; `basis.grenze_pruefen`), danach `_nested` D258..D25A.  Kein Boot (P1.5).
* `basis.py` brach nach dem Lauf in der Auswertung ab (bytes/str-Fehler in `bss_groessen`, danach behoben); die Zahlen oben sind aus dem gesicherten `lk` nachgerechnet.

## 2. Gastbau ohne Host-Schritt (`tools/plus/gastbau.py`, P1.4/P1.5)

Aufruf: `python3 -I tools/plus/gastbau.py alles --arbeit /tmp/mplus/p1_5b >/tmp/mplus/p1_5b.log 2>&1` (`bauen`: nur Bau + Pruefung; `boot --kernel F`: nur Boot und b1..b11).
Quellen: `mutos-plus/kernel/asm` (mk1, Makefile, `abs.s`, `bss.s`, `low.s`, `shim.s`, `dn0..3.s`), `mutos-plus/kernel/c`, `mutos-plus/kernel/conf`, `mutos-plus/kernel/h`, `make`, dazu `dd`/`cmp` von der cmd-Diskette auf Diskette 2.
Der Host prueft nur (lk-Kopf, Ende der BSS, Laenge der Kernel-Datei) und vergleicht `mutos_1216` aus dem Gast mit dem Schnitt desselben `lk`; er veraendert kein Byte.

Aenderungen gegenueber P1.3 (gemessen im selben Lauf):
* `abs.o` -> `abs.s` (`$ABS %adr` / `G` / `_name L` / `_name:`).  Pruefung: Objekt aus dem Gast-`as` (`/tmp/mplus/p1_5_abs/abs.o`, Einzelprobe) hat per `objformat.py nm` dieselben 12 Symbole,
  Typen und Werte wie das alte `abs.o` (`diff` leer; `_cfreeli` D266 ... `_u` FC00).
* `bss.s` in `$SECTION BSS_B` ... `$SDEFAULT`: `lk` meldet **text 34 652, data 1 638, bss 17 560** (vorher data 19 198, bss 0); `bss.o` ist 856 B (vorher 36 KB), `/bss.o` auf der Wurzel entfaellt.
* `dn1.s`: `_max_pro` = `WV %38+_proc` statt der Zahl A154 (der Gast-`ld` verschiebt den Zusatzwert richtig: Kernel bootet, fork/exec/pipe laufen, b1..b9, b11).
  *Nicht direkt gemessen:* der Zahlenwert im Kernel (`lk` ist gestrippt); abgeleitet: `_proc` A11E + 38 = A156 (= `&proc[2]`).
* Makefile-Standardziel `mutos_1216: lk` mit **einer Pipe** aus den zwei `dd`-Aufrufen (`dd if=lk ibs=16 skip=1 obs=512 | dd of=mutos_1216 bs=512 conv=sync`).
  Die Variante mit Zwischendatei `lk.body` (zwei getrennte Aufrufe, `werkzeug_sonden.md` Frage 4) scheiterte im ersten Lauf: `write: No space left on device` auf A
  (Objekte, `lk` und `lk.body`; `mutos_1216` kam mit 33 280 statt 36 352 B an, `ls.log` fehlte).  Die Pipe ist in P1.2 als gleichwertig gemessen.

Messwerte (2026-11-16, Arbeitsordner `/tmp/mplus/p1_5b/`, Log `/tmp/mplus/p1_5b.log`):
* `lk`: text 34 652, data 1 638, bss 17 560; sha256 `dedf3ac26e1bf9505c3bbfbc4c18d2422b07d43ef26d8404836ad2632e11d973`.
* Kernel: Text+Daten 36 290 B = **8DC2**; BSS 8DC2..**D25A**, `_cfree` endet bei **D258** (Grenze D266, 14 B Reserve).
* `mutos_1216` aus dem Gast: 36 352 B (71 x 512), sha256 `3c2c232dec59053e8bb054ff2c49d03d69ab97753acf6f3aa6dd31f121c6d44c`, **bytegleich** zum Host-Schnitt aus demselben `lk` (Kopf ab, auf 512 gerundet).
* Boot bis `#`, Arbeitstests **b1..b9 und b11 bestanden** (b8 `summe = 5050` zweimal, b9 `prf.o` 1600 B, b11 ohne Fehler).  b10 `ps`: nur die Kopfzeilen, keine Prozesszeilen
  (erwartet: `cf_proctop`/0x23C zeigen noch nach P2.3).
* Laufzeit: Gastbau 852 s (erster Lauf, gleiche Quellen bis auf das Makefile-Ziel); Gesamtlauf `alles` 15 Min. 26 s, davon Boot + Tests 79 s.
* Nebenbefund: `df` gibt es im Gast nicht; `ls.log` zeigt A mit allen Objekten, `lk` 36 306 B, `mutos_1216` 36 352 B.

**Abnahme P1.5: erreicht** (alle drei Punkte).

## 3. P2.2/P2.3: `daten.c` und Verweise (gemessen 2026-11-16, `/tmp/mplus/p2_3/`, Log `/tmp/mplus/p2_3.log`)

Aufruf: `python3 -I tools/plus/gastbau.py alles --arbeit /tmp/mplus/p2_3 >/tmp/mplus/p2_3.log 2>&1` (Gastbau 823 s, Boot + Tests 81 s).
* `dn0.s`..`dn3.s` entfallen, `mutos-plus/kernel/asm/daten.c` (Regel `daten.o`, im Link an der Stelle von `dn0..dn3`).  Keine `-D`-Namensabgleiche fuer `daten.c`; die sieben Namen
  (`regloc max_proc icode szicode cf_8c94 conptr nlp`) kollidieren mit keinem der Abgleiche (`usrseg/backup/cf_a620/cf_a628/cf_ceac`).  `icode` ist `char icode[26]` (Maschinencode als Bytewerte, Zeichenkette als Zeichen).
* `low.s`: `WV _cf_x88a` (keine Deklaration noetig: `low.s` benutzt undefinierte Namen wie `_trapent` unmittelbar, `as` macht sie extern).  `conf.c`: `cf_proctop = (struct proc *)&max_proc` (`proc.h` ist eingebunden).
* Platz: Diskette 2 209 919 B (vorher 197 161 + Aenderungen), Diskette 1 unveraendert 184 852 B; beide passen, Aufteilung unveraendert.
* `lk`: **text 34 652, data 1 638, bss 17 560** (wie P1.5b, sha256 `edf4bc8689d629cf41f5e5d5a855b5510d348198f4a974a69fb5421305918bdf`); Kernel Text+Daten 8DC2, BSS 8DC2..**D25A**, `_cfree` endet D258.
* `mutos_1216` aus dem Gast: 36 352 B, sha256 `a0e2a9c519470477e681803bce34dc7bd4e835ec5ef231e31c81405c9ed97e25`, **bytegleich** zum Host-Schnitt aus demselben `lk`.
* Vergleich mit P1.5b (`/tmp/mplus/p1_5b/mutos_1216`): **genau 4 Byte verschieden**: Offset 0x23C/0x23D (`888A` -> `8C5A`, Adresse `cf_x88a`) und 0x8C94/0x8C95 (`cf_proctop` `8A8C` -> `8D9E`, Adresse `max_proc`).  Alles andere, auch der Datenabschnitt von `daten.o`, ist bytegleich zu den `dn*.s`-Modulen (abgeleitet aus dem Vergleich; die Verschiebung des Offsets 0x8C94 ist `cf_proctop`, nicht `cf_8c94`).

## 4. Abnahme P2.2/P2.3

Boot bis `#`, **b1..b9 und b11 bestanden**, **b10 `ps` zeigt die Prozesstabelle** (vorher nur die Kopfzeilen):

```
tty owner     pid status      size cptime     command
--- -----     --- ------      ---- ------ --- -------
% -             0 SLP*runout    0k  13:20 97% system scheduler 
  ->            1 slp proc[01] 64k   0:01     /etc/init 
C -             2 slp*proc[02] 64k   0:03     -sh  
  ->           49 RUN*         64k   0:01  2% ps
```
Zeilen fuer scheduler, init, sh, ps wie in `doc/kernel/gesamtbau.md` "Stufe 1".  `pstat -p` nicht versucht (Ausbau der Testliste ist P3.1).

**Abnahme P2.2/P2.3: erreicht.**


## 5. P3.1: Arbeitstests und automatische Bewertung (gemessen 2026-11-16)

`tools/plus/gastbau.py`: `TESTS` = `gesamtbau.BOOTTEST` (b1..b11) + `pstat -p` (`pp`), `pstat -i` (`pi`), `pstat -f` (`pf`); `bewerten(name, text)` gibt die Liste der Fehlschlaege zurueck
(b1 `.profile`, b2 `init`, b3/b7 `return a + 1`, b4 leer, b5 `t.o`, b7 `e1` 35 B, b8 `summe = 5050` genau zweimal, b9 `prf.o` mit 1600 B, b10 eine Zeile mit `sh` und eine mit `ps`,
b11 `/dev/lp`, `pp` mindestens drei belegte Eintraege (Zeilen `LOC S ...` mit vierstelliger Hex-Adresse); ueberall: kein `not found`, `core`, `cannot`, `error`, `No space`).
`pi`/`pf` werden nur auf "Ausgabe vorhanden, kein Fehlertext" geprueft.  `boot_pruefen` ist nicht kopiert: `boot()` ruft `gast_as.gast_befehle` mit `TESTS` und den Dateien aus `testdateien()` auf
(`t.c`, `t2.c`, `prf.c`, alle Header, `ps`, `pstat` von der cmd-Diskette).

Aufruf: `python3 -I tools/plus/gastbau.py boot --arbeit DIR --kernel F` (Exit 1 bei einem Fehlschlag).
* Kernel P2.3 (`/tmp/mplus/p2_3/mutos_1216`, Arbeitsordner `/tmp/mplus/p3_1/neu2`, 98 s): `bewerten: no failure`.  `pstat -p`: 4 Prozesse, `proc` ab **A11E** (A11E, A13A, A156, A172), `pstat -i`: 8 Inodes, `pstat -f`: 3 offene Dateien.
* Gegenprobe Original-Kernel (`mutos_1216` aus `a5120_mutos8000_boot_udos_k5601.hfe` per `k1520disktool get`, `/tmp/mplus/p3_1/alt2`, 96 s): ebenfalls `no failure`; `proc` ab **A11C** (A11C, A138, A154, A170).  Die Bewertung ist also nicht zu streng.
* Erster Lauf beider Kernel: b9 scheiterte (`Can't find include file param.h`), weil `testdateien` die Header vergessen hatte (Fehler der Testliste, nicht des Kernels; der Lauf zeigt, dass `bewerten` das erkennt).
* `ttyinput` (Abweichung #1): *nicht ausgeloest*, *abgeleitet*: der Unterschied liegt auf dem Zweig `(c == CPAGE) && tp->t_length` (`mutos-plus/kernel/c/tty2.c:444`, Taste ^P im Nicht-RAW-Betrieb).  `t_length` ist 0, solange kein Programm
  per `TIOCSETA` (`tty2.c:283-290`) eine Seitenlaenge setzt; die Gast-Befehle bringen kein `stty` mit, es braeuchte ein eigenes C-Programm mit `ioctl`.  Der Unterschied ist zudem nur indirekt sichtbar (`t_xstate` wird von keinem
  Werkzeug angezeigt; `pstat -t` wurde nicht versucht, und der Original-Kernel rechnet mit dem alten Inhalt von `r2`).  Nicht billig, deshalb nicht gemessen.

## 6. P3.2: Fixpunkt des Selbstbaus (gemessen 2026-11-16/17)

Aufruf: `python3 -I tools/plus/gastbau.py fixpunkt --arbeit DIR` (Lauf 1: Bau mit dem Original-Kernel -> K1; Lauf 2: Boot mit K1 auf der Ladediskette, Bau -> K2, im Gast
`cmp /tmp/mutos_1216 /mnt/k1 >/tmp/cmp.log && ls -l ... >/tmp/gleich`, danach `TESTS` aus §5; der Host vergleicht K1/K2 zusaetzlich selbst).

**Abweichung vom Plan (Platz):** K1 passt weder auf Diskette 1 noch auf Diskette 2 (Versuch `/tmp/mplus/p3_2/lauf2`: `put` meldet `Kein Platz mehr auf dem Datentraeger` schon bei Diskette 1 mit 221 204 B Nutzdaten;
eine Diskette fasst wegen Indirektbloecken und Blockrundung nur etwa 230 KB).  Deshalb eine **dritte Quelldiskette** (29 Dateien, 107 672 B: `k1`, `cmp`, Header, `t.c`, `t2.c`, `prf.c`, `ps`, `pstat`):
`wechsel 2` nach dem Bau, `cmp`, `rm -f /tmp/*.o`, dann die Arbeitstests mit cwd `/mnt` auf dieser Diskette.

Messung (zwei Teilmessungen, **ein Gesamtlauf wurde nicht in einem Aufruf gemessen**):
* Lauf 1 (`/tmp/mplus/p3_2/lauf1`, Original-Kernel, 815 s): `lk` text 34 652 / data 1 638 / bss 17 560, sha256 `edf4bc86...918bdf`; K1 = 36 352 B, sha256 `a0e2a9c519470477e681803bce34dc7bd4e835ec5ef231e31c81405c9ed97e25`
  (derselbe Kernel wie P2.3 und der Host-Schnitt).
* Lauf 2 (`/tmp/mplus/p3_2b`, `fixpunkt --k1 <K1 aus Lauf 1>`, Boot mit K1, 831 s Gast + Arbeitstests): `lk` identisch (sha256 wie oben), K2 sha256 `a0e2a9c5...e97e25` = K1, **`cmp.log` 0 B, `gleich` vorhanden**
  (`-rw-rw-r-- 1 root 36352 ... /tmp/mutos_1216`), Host: K1 == K2, `bewerten: no failure` (`pstat -p` 4 Prozesse ab A11E).
* `--k1` (Lauf 1 ueberspringen) wurde nur benutzt, weil der erste Versuch von Lauf 2 am Platz scheiterte; Lauf 1 war schon fertig, die Quellen und Lauf-1-Code unveraendert.
  Der Langtest (`tests/test_plus_selbstbau.py -k lang`) ruft `fixpunkt` ohne `--k1`; er wurde **nicht** erneut gelaufen, die Messung oben ist seine Referenz.

**Abnahme P3.2: erreicht** (`cmp.log` leer, `gleich` vorhanden, K1 == K2, kein Fehlschlag bei `bewerten`).  Der neue Kernel aendert die Ausgabe von `cc`/`as`/`ld` nicht (Erwartung bestaetigt).

## 7. P3.3: Waechter und Aufrufe (2026-11-17)

* Schnell, immer: `python3 -m pytest -q tests/test_plus_selbstbau.py` (7 Tests: Makefile-Quellen vorhanden, jede C-Datei gebaut und gelinkt, keine `dn*.s`/`abs.o`, `WV _cf_x88a`, `&max_proc` im Code von `conf.c`,
  ASCII in `mutos-plus/kernel/asm` ohne README, V-Funde als erledigt, `bewerten` trennt gut/schlecht).  Der Test importiert `tools/plus/gastbau.py` (und damit das als historisch gekennzeichnete `basis.py`) nur fuer `bewerten`; `basis.py` selbst ist von veralteten Bezuegen nur durch Kennzeichnung bereinigt.
* Lang: `K1520_PLUS=1 python3 -m pytest -q tests/test_plus_selbstbau.py -k lang` (Marke `gast`, ~30 Min.; im Hintergrund starten).  Als Test gelaufen mit P3.4 (§8: gruen, 1690 s); davor war die Referenz die Messung in §6
  (Lauf 1 815 s + Lauf 2 831 s Gast; Boot + Tests je ~90 s).
* Aufrufe: `gastbau.py bauen|boot|alles|fixpunkt --arbeit DIR`.  Laufzeiten: Gastbau ~14 Min., Boot + Arbeitstests ~1,5 Min., Fixpunkt ~30 Min.

## 8. P3.4: Kernelbau mit dem V7-`make` (`vmake`) (gemessen 2026-11-17)

`tools/plus/gastbau.py` baut jetzt Standard mit `vmake` (V7-`make`, `mutos-plus/userspace/ergaenzung/vmake`, `doc/userspace/erg_e3b.md`); `--make make` waehlt den Eigenbau `mutos8000/userspace/make` weiter.
`mutos-plus/kernel/asm/Makefile` und `mk1` blieben **unveraendert** (nur der Kopfkommentar "Call in the guest"): sie nutzen nur Regeln, Makros `$(SRC)` und Befehle, keine `$(X:.c=.o)`-Ersetzung; die Pipe in der Befehlszeile von `mutos_1216`
laeuft ueber `/bin/sh -ce` (V7-`make` bei Metazeichen) ohne Befund.
* **Bereitstellung: gebaut, nicht eingecheckt.**  `vmake.bin` (22 406 B, `work/bau/`) ist Bauergebnis von `tools/userspace/erg.py bau vmake` (~200 s Gast) und liegt unter `userspace/`, das zu `main` gehoert und in `work/` nicht eingecheckt wird.
  `gastbau.make_programm()` nimmt ein vorhandenes `work/bau/vmake.bin` und ruft sonst `erg.py bau vmake` auf.  Eingecheckt wuerde 22 KB Binaerdatei doppeln, die `main` ohnehin reproduzierbar baut; Zeitbedarf nur beim ersten Mal.
  Das vorhandene `work/bau/vmake.bin` (19:30, Quellen 15.11. unveraendert, `vmake.err` leer) war aktuell und wurde benutzt (sha256 `c4dfa4f2408ab3254c979e4cf13dc9f08ddfd424a105cdc8187f237eb9b70fe7`).
* **Platz:** `vmake` ist nur 2540 B groesser als der Eigenbau (22 406 gegen 19 866 B, nicht ~9 KB); es entfaellt `make.fileinfo`.  Diskette 1: 40 Dateien, 186 723 B (vorher 184 852); Diskette 2: 44 Dateien, 211 826 B (vorher 209 919);
  beide passen (Grenze etwa 230 KB), Aufteilung unveraendert, Diskette 3 des Fixpunkts enthaelt kein `make`.
* **(a) `gastbau.py alles --arbeit /tmp/mplus/p3_4/a`:** Gastbau **753 s** (Eigenbau 823-852 s), Boot + Tests 83 s.  `lk` text 34 652 / data 1 638 / bss 17 560, sha256 `edf4bc86...918bdf` (wie P2.3);
  `mutos_1216` 36 352 B, sha256 `a0e2a9c519470477e681803bce34dc7bd4e835ec5ef231e31c81405c9ed97e25` = Kernel aus P2.3/P3.2, bytegleich zum Host-Schnitt; `bewerten: no failure`.
  Die Befehlsreihenfolge in `make1.log`/`make2.log` ist die der Abhaengigkeitsliste, die Linkreihenfolge (`$(OBJS)`) ist dadurch unveraendert.
* **(b) Langtest** `K1520_PLUS=1 python3 -m pytest -q tests/test_plus_selbstbau.py -k lang` mit `vmake`: **1 passed in 1690 s (28 Min.)**, das ist zugleich die in P3.3 offene Messung (K1 == K2, `cmp.log` leer, `gleich` vorhanden, `bewerten` fehlerfrei).

## 9. Plan 54a K6.1: Blockgrenze je Einheit (gemessen 2026-12-07)

`mutos-plus/kernel/asm/mk1` baut `rk.o` mit `-DPLUSCFG` und haengt von `m8kc.h` ab; die Quelldisketten nehmen ohnehin alle `mutos-plus/kernel/h/*.h` mit.
**Platz:** Vor K6.1 endete die BSS 14 B unter D266; der neue Code (+160 B Text, +8 B Daten) passte nicht.  `cfree` liegt deshalb jetzt absolut bei D590
(`abs.s`, Eintrag `_cfree` in `bss.s` entfernt); `lk_pruefen` prueft BSS-Ende <= D266 und `cfree` innerhalb D586..EB80.

`python3 -I tools/plus/gastbau.py alles` (Gastbau 903 s, Disketten 188 598 / 212 666 B, `bewerten: no failure` beim Boot ueber UDOS):

| | vorher (P3.4) | K6.1 |
|---|---|---|
| `lk` text / data / bss | 34 652 / 1 638 / 17 560 | 34 812 / 1 646 / 16 776 |
| Text+Daten | 8DC2H | 8E6AH |
| BSS-Ende (Grenze D266H) | D25AH | CFF2H |
| `mutos_1216` | 36 352 B, `a0e2a9c5...` | 36 864 B, `537b2648...` |

`lk` sha256 `412ccb83bdfaa81478e3e5a8d68a2e6077b445f92c5e0df3d754c1f66013f9df`.  Der Fixpunkt des Selbstbaus (§6) wurde mit diesem Stand **nicht** neu gemessen.

Abnahme ueber CP/A (`K1520_PLUS_KERNEL=<mutos_1216> python3 -m pytest tests/test_plus_cpa_k61.py`); Rohgeraet `/dev/rrkN`, ein Block, Werte = `read`-Ergebnis / `errno`,
Blocknummern am Postfach (`D53CH`) mitgeschrieben:

| Lauf | Ergebnis |
|---|---|
| Kennung bei `em:EB80` vor dem Start des U8001 geloescht | Arbeitstests `no failure`; Block 400 (Einheit 2) 512 B; Block 608 auf Einheit 0..3: `ENXIO` (6), kein Block >= 608 am Postfach |
| Patch-Block Format 1 auf Einheit 3 (1440 Bloecke) | Einheit 3, Block 1000 und 1439: stehen im Postfach, `EIO` (5) von der U880-Seite (`mutoscpa` kann Format 1 erst mit K6.2); Block 1440: `ENXIO`; Einheit 2, Block 608: `ENXIO` |

Nebenbefund: Block 607 (innerhalb der Grenze) liefert auf den 26 x 128-Disketten `EIO` -- sie enden vorher (494 Bloecke, Plan 54a §5).
Letzter Lauf: 5 bestanden (`test_plus_cpa_k61.py` und `test_plus_cpa_k5.py::test_bereich_bleibt_unberuehrt`, 12:43 min).
Seit K6.2 lehnt `mutoscpa` die 26 x 128-Quelldiskette in der Format-1-Einheit ab; Lauf (b) setzt deshalb das Formatbyte von `mutoscpa` (`CFGTAB`+8) per Debugger auf 0 (die Kerneltabelle behaelt 1440).

### 9.1 Haenger nach Block 400, 607: Tastaturlampe gegen `CONST` (behoben, gemessen 2026-12-07)

**Befund:** Nach Block 400 und dann 607 auf `/dev/rrk2` kam `mutoscpa` beim dritten Versuch nicht mehr aus dem BIOS-`READ` zurueck (ZVE1 bei D34BH).
Mit Block 607, dem Diskettenende oder dem Kernel hat das nur mittelbar zu tun:

* D34BH ist `kbdst1`, aufgerufen aus `lmpow` (`lmpout`, D425H; Listing `bios.prn` des CP/A-Baus): das BIOS wartet **ohne Zeitgrenze** auf das
  Antwortbyte der K7637 auf ein Lampenkommando.  Jede Floppy-Fehlermeldung (`RT;T,Si,Se=...`) endet mit BEL, BEL schaltet die Fehlerlampe (`crtclk`).
* Waehrend `lampen` sperrt das BIOS seine eigene 5-ms-Abfrage (`intkbd`: `CALL Z` -> `LD HL`, Opcode 21H).  `ISR_TAKT` von `mutoscpa` rief
  BIOS-`CONST` trotzdem (50 Hz) und nahm dem BIOS in seltenen Faellen das Antwortbyte weg.  Die Seltenheit erklaert die Reihenfolgeabhaengigkeit.
* Ohne `mutoscpa` nachgestellt (`mutos-plus/versuche/cpa/endtest.mac`, `ENDTEST C [I] t s ...`): Spur 94 wiederholt lesen liefert immer A=1.  200 x BEL ohne
  Interrupt laeuft durch; mit einem 1-ms-Interrupt, der `CONST`/`CONIN` ruft (`I`), haengt das BIOS in `lmpow`/`kbdst1` (dieselben PCs).
* Mit dem `mutoscpa` vor der Behebung haengt auch 60 x BEL aus einem MUTOS-Programm (Originalkernel): ein `^G` auf der Konsole genuegte.

Einordnung: Fehler in `mutoscpa` (BIOS-Tastatur an der Sperre des BIOS vorbei gelesen); die unbegrenzte Warteschleife ist eine Eigenschaft des CP/A-BIOS.
Am Emulator wurde kein Fehler gefunden.  Dass echte Hardware ebenso haengt, ist **Annahme**; UDOS mit dem Original-`mutos_io` ist nicht geprueft (anderer
Tastaturweg, kein CP/A-BIOS).

**Behebung** (`mutoscpa.mac`): `KBLOCK_SUCHEN` (Segment 9000H, am Ende von `BIOS_LINK`) sucht im BIOS die Folge `21 lo hi 36 21` mit `(hi lo) = CCH` und
merkt sich `intkbd` (E605H in diesem Bau); `TASTE_BIOS` liefert "keine Taste", solange dort 21H steht.  Wird die Folge nicht gefunden (anderes BIOS),
bleibt das alte Verhalten.  Platz: Segment 9400H +10 B (109 B frei), Segment 9000H +49 B; `CFGTAB` A24EH -> A258H; Abbild gleich gross.

**Waechter** `tests/test_plus_cpa_lampe.py` (Originalkernel, Blockfolge 400, 607, 607, 607 = 512 B, 3 x `EIO`; danach 60 x BEL; Wanduhrgrenze 900 s):
gemessen 5 Takte trafen auf die gesperrte Tastatur, 0 `CONST`-Aufrufe in der Sperre, Lauf 109 s.  Gegenprobe mit dem alten Stand: dieselbe Blockfolge
lief durch, im BEL-Teil blieb die Sperre stehen (ZVE1 D34BH, `bel done` fehlt, 36 680 Takte mit `CONST` in der Sperre).

## 10. Plan 54a K6.2c: Puffer beim `mount` verwerfen (gemessen 2026-12-08)

`bio.o` und `sys3.o` mit `-DPLUSCFG` (`binval`, `mutos-plus/doc/cpa.md` §10.6).  `python3 -I tools/plus/gastbau.py alles` (Gastbau 712 s, Boot + Tests 88 s ueber UDOS, `bewerten: no failure`):

| | K6.1 | K6.2c |
|---|---|---|
| `lk` text / data / bss | 34 812 / 1 646 / 16 776 | 34 918 / 1 646 / 16 776 |
| BSS-Ende (Grenze D266H) | CFF2H | D05CH |
| `mutos_1216` | 36 864 B, `537b2648...` | 36 864 B, `27aa2838...` |

`lk` sha256 `21321df9035e546dd311c3f57c9b96c13c34d5d32ac1ba556e07e6a0bc36aaeb`.  Ohne `-DPLUSCFG`: `tools/herkunft/rundlauf.sh DIR bio sys3` 19 von 19 und 8 von 8 gleich.

**Diskette 2 war voll:** der erste Fixpunktlauf scheiterte beim Anlegen (`Kein Platz mehr`): Lauf 2 hat drei Quelldisketten und damit mehr Markerdateien je Diskette; mit dem `sys3.c` vor K6.2c passte es noch, mit 405 B mehr nicht.
`sys3.o` steht deshalb jetzt in `mk1` (Disketten 196 678 / 206 130 B); Kernel bytegleich (unten).

**Fixpunkt** (§6; erstmals seit K6.1 neu): `gastbau.py fixpunkt --k1 <K1>` mit K1 = dem Kernel des Laufs oben (mit dem Original-Kernel gebaut, also dem Lauf 1; die Aufteilung der Disketten war dabei noch die alte).
Lauf 2 (Boot mit K1, 858 s): `cmp.log` 0 B, `gleich` vorhanden, K1 == K2 (`27aa2838...`), `bewerten: no failure`, `FIXPUNKT: ja`.  Ein Gesamtlauf in einem Aufruf wurde nicht gemessen.

## 11. Plan 54a K6.5: Swap nach dem Format der Wurzel (gemessen 2026-12-08)

`machdep.o` mit `-DPLUSCFG` (`mk1`), `swapcfg()` in `rk.c` (`mutos-plus/doc/cpa.md` §13).  `python3 -I tools/plus/gastbau.py fixpunkt --arbeit DIR` **in einem Aufruf** (beide Laeufe): Lauf 1 712 s, Lauf 2 916 s Gast.

| | K6.2c | K6.5 |
|---|---|---|
| `lk` text / data / bss | 34 918 / 1 646 / 16 776 | 34 998 / 1 654 / 16 776 |
| BSS-Ende (Grenze D266H) | D05CH | D0B4H |
| `mutos_1216` | 36 864 B, `27aa2838...` | 36 864 B, `81b9619f...` |

`lk` sha256 `c29ce360d69c63c74cb8ed1005b57d78f82571163f734ea21110eb682a790a9c`; Quelldisketten 197 520 / 206 130 B (dritte 109 013 B).
**Fixpunkt:** `cmp.log` 0 B, `gleich` vorhanden, K1 == K2 (`81b9619ffa5b8a16402dfd7ffc4e78210e19152154845f0a283ec9cbe8b26fa9`), `bewerten: no failure`, `FIXPUNKT: ja`.
Ohne `-DPLUSCFG`: `tools/herkunft/rundlauf.sh DIR machdep rk` 4 von 4 und 13 von 13 bytegleich.

## 12. Plan 54b K8: Pruefung der Wurzel in `iinit` (gemessen 2026-12-09)

`main.o` mit `-DPLUSCFG` (`mk1`), `mutos-plus/doc/cpa.md` §14.  `python3 -I tools/plus/gastbau.py fixpunkt --arbeit DIR`: Lauf 1 762 s, Lauf 2 726 s Gast.

| | K6.5 | K8 |
|---|---|---|
| `lk` text / data / bss | 34 998 / 1 654 / 16 776 | 35 038 / 1 680 / 16 776 |
| BSS-Ende (Grenze D266H) | D0B4H | D0F6H |
| `mutos_1216` | 36 864 B, `81b9619f...` | 36 864 B, `68ce2816...` |

`lk` sha256 `48a1170ecfdab9797181bdaa63a08f55d770319be88abfe4e420b6915494b0da`; Quelldisketten 198 084 / 206 130 B (dritte 109 013 B).
**Fixpunkt:** `cmp.log` 0 B, `gleich` vorhanden, K1 == K2 (`68ce2816c1f6f23214478a44ef38d056ccedb93d574269620efb9ab24d893579`), `bewerten: no failure`, `FIXPUNKT: ja`.
Ohne `-DPLUSCFG`: `tools/herkunft/rundlauf.sh DIR main` 3 von 3 bytegleich (`main`, `iinit`, `binit`).
Kopie des Kernels: `mutos-plus/disks/gebaut/mutos_1216.plus-k8` (nicht eingecheckt).

## 13. Plan 54c K9.2: Typ 2 an der Wurzel (`swapcfg`) (gemessen 2026-12-09)

`rk.o` mit `-DPLUSCFG` (`mk1`), `mutos-plus/doc/cpa.md` §16.  `python3 -I tools/plus/gastbau.py fixpunkt --arbeit DIR`.

| | K8 | K9.2, erster Bau (`rkfmt` + `swapcfg`) | K9.2, endgueltig (`swapcfg` allein) |
|---|---|---|---|
| `lk` text / data / bss | 35 038 / 1 680 / 16 776 | 35 186 / 1 680 / 16 776 | 35 128 / 1 680 / 16 776 |
| Text + Daten = Beginn der BSS | 8F6EH | **9002H** | 8FC8H |
| BSS-Ende (Grenze D266H) | D0F6H | D18AH | D150H |
| `mutos_1216` | 36 864 B, `68ce2816...` | 37 376 B, `759a03a6...` | 36 864 B, `aade376b...` |

**Befund (gemessen, nicht erklaert): Text + Daten ueber 9000H lassen den Swap-Lasttest haengen.**  Der erste Bau (`lk` 35 186 B, BSS ab 9002H, Datei 37 376 B) bestand Fixpunkt (K1 == K2) und Arbeitstests, aber `tests/test_plus_cpa_k65.py::test_wurzel_format0[*]` und `test_wurzel_format1` (acht bzw. vier Kinder zu je 12 KB mit Swap) scheiterten reproduzierbar (je Einzellauf wiederholt): `swl` kam nie zum Ende, `pstat -p` (zweiter Aufruf von `swl`) lieferte nichts; im Haltezustand (Registerauszug nach `cpu u8000`) stand der U8001 im Leerlauf (`idle`, Takt-Interrupt wird bedient), die Kinder 81..83 waren `SRUN`+`SLOAD` und untereinander verkettet, wurden aber nie ausgewaehlt (*abgeleitet*: nicht in der Laufschlange `runq`).  Der K8-Kernel (BSS ab 8F6EH) mit derselben Quelle des Tests besteht (392 s), ebenso der endgueltige Bau (BSS ab 8FC8H, 343 s).
Ursache nicht geklaert; *Vermutung* (ungeprueft): irgendeine Stelle haengt an 9000H (Dateilaenge 36 864 B, Seitengrenze des Laders, Anfang der BSS).  **Folge (K9.2): Text + Daten des Kernels bleiben unter 9000H; Spielraum jetzt 56 B.**  *Korrigiert in K9.3 (§14): auch Kernel unter 9000H haengen, es kommt auf die Lage der BSS-Objekte an.*  *Erklaert und behoben in §17 (Plan 54d): Fehler in `wakeup`; die Grenze 9000H entfaellt.*
Der endgueltige Bau liest den Typ direkt in `swapcfg` (keine Hilfsfunktion `rkfmt`): -58 B Text gegenueber dem ersten Bau.  Kopien: `mutos-plus/disks/gebaut/mutos_1216.plus-k9-2` (erster Bau), `.plus-k9-2b` (endgueltig; nicht eingecheckt).
**Fixpunkt (endgueltiger Bau):** K1 (`bauen`) wurde als Ausgangspunkt von `fixpunkt --k1` benutzt, Lauf 2 (Boot K1, Bau, `cmp` mit K1, Arbeitstests): `FIXPUNKT: ja`.  Rundlauf `rk` ohne `-DPLUSCFG`: 13 von 13 gleich.

## 14. Plan 54c K9.3: Kennzeichenkette in `low.s`, Lage der BSS (gemessen 2026-12-09)

`python3 -I tools/plus/gastbau.py bauen|fixpunkt --arbeit DIR`; Technik `mutos-plus/doc/cpa.md` §17.1.

* **Aenderungen:** `mutos-plus/kernel/asm/low.s` (24 B Kennzeichenkette bei `023EH`, fuenf bisher als Zahlen geschriebene Codeadressen werden Marken: der erste Bau bootete bis `mem = ...` und sprang dann in Nullspeicher), `rk.c` (ohne `m8kcid`/`m8kcid2`), `machdep.c` (Kette in der `mem`-Zeile), `bss.s` (sieben Variablen ans Ende).  `gastbau.pruefen` prueft jetzt die Kette bei `023EH`, bricht bei Text + Daten >= 9000H ab und warnt bei BSS-Beginn != 8FD8H.
* **Groessen:** `lk` text 35 156 / data 1668 / bss 16 776, Text + Daten = BSS-Beginn **8FD8H** (K9.2: 8FC8H; Spielraum bis 9000H 40 B), BSS-Ende D160H (Grenze D266H); `mutos_1216` 36 864 B.
* **Swap-Lasttest und BSS-Lage (Korrektur zu §13):** Text + Daten unter 9000H genuegen nicht.  Mit BSS-Beginn 8FD8H haengten `test_wurzel_format1` und `test_wurzel_format0[format0|ohne]`, ebenso eine **Kontrolle** (Quellen von K9.2 + 16 B initialisierte Daten in `daten.c`, also ohne jeden Codeunterschied); der K9.2-Kernel (8FC8H) besteht auch mit dem neuen Lader.  Nach dem Verschieben von `L8DC2`, `_runrun`, `_rootdir`, `_runq`, `_lbolt`, `_time`, `_nblkdev` (16 B) hinter `_nested` bestehen alle drei Tests (277 s und 378 s Wanduhr): alle BSS-Objekte ab `_nchrdev` liegen dann wieder an den Adressen des K9.2-Kernels.  Ursache nicht ermittelt (Tabelle in `cpa.md` §17.1); *ermittelt in §17 (Plan 54d), die Umstellung ist dort zurueckgenommen*.
* **Selbstbau-Fixpunkt** (`fixpunkt --k1 <bauen-Ergebnis>`: K1 mit dem Original-Kernel als Betriebssystem gebaut, Lauf 2: Boot K1, Bau K2, `cmp` K1 mit K2, Arbeitstests): `FIXPUNKT: ja`, `bewerten: no failure` (auch fuer die Kernel ohne die BSS-Umstellung).
* **Rundlauf ohne `-DPLUSCFG`** (`tools/herkunft/rundlauf.sh`, `rk machdep main bio sys3`): 13 von 13, 4 von 4, 3 von 3, 19 von 19, 8 von 8 bytegleich.
* Kopie des Kernels: `mutos-plus/disks/gebaut/mutos_1216.plus-k9-5b` (nicht eingecheckt; `-k9-5` ist der erste Bau mit BSS ab 8FD8H ohne Umstellung, haengt).

## 15. Plan 57 F4: `rkioctl`, `fdioctl` entfaellt, `fdpad` (2026-12-10)

Neuer Kernelcode (`rkioctl`, `rkfmt`, Zaehler `rkmnt` in `rkopen`/`rkclose`, Sonderfall in `rkstrategy`/`rkstart`; alles `-DPLUSCFG`) kostet **266 B Text** (erster Bau: text 35 422, BSS ab `90E2H`, Ende `D26EH` -- ueber `D266H`, `gastbau.py` bricht ab: "BSS reaches over cfreelist").
Platz und BSS-Lage (§13/§14, Swap-Lasttest) zugleich: `fdioctl` (426 B) entfaellt unter `-DPLUSCFG` (`dev0.c`, `conf.c`: `cdevsw[10].d_ioctl = nodev`, `dev0.o` mit `-DPLUSCFG`); text 34 996, data 1 648, BSS ab `8F24H` (nicht `8FD8H`); die Fuelldatei `char fdpad[180] = {1}` (`mutos-plus/kernel/asm/daten.c`) bringt Text + Daten wieder auf `8FD8H`.
Gemessen (`gastbau.py bauen`, 2026-12-10): `lk: text 34996 data 1828 bss 16780`, BSS `8FD8H..D164H` (Grenze `D266H`), Kerneldatei 36 864 B, Kennung `MUTOS-PLUS 1.0 2` bei `023EH`.  Swap-Lasttest (`test_plus_cpa_k65.py -k wurzel_format`, 3 Tests): bestanden (688 s).
Rundlauf ohne `-DPLUSCFG`: `rk` 13/13, `machdep` 4/4, `main` 3/3, `bio` 19/19, `sys3` 8/8, `dev0` 11/11 (`OHNE_O=1`, enthaelt `fdioctl` 426 B gleich).

## 16. Fixpunkt nach Plan 57 und das offene BSS-Problem (2026-12-10)

**Fixpunkt** (`gastbau.py fixpunkt --arbeit DIR`, Stand `1bca9f1`, Kernel mit `rkioctl`/`fdpad`): `FIXPUNKT: ja`, Exit 0 (*gemessen*, Lauf vom 2026-12-10).

### 16.1 Das Problem (*gemessen*, Ursache *nicht geklaert*)

Der Swap-Lasttest `tests/test_plus_cpa_k65.py::test_wurzel_format0[*]` / `test_wurzel_format1` (vier bzw. acht Kinder mit je 12 KB, die auslagern) haengt bei bestimmten Kernel-Bauten reproduzierbar:

* Das Programm `swl` kommt nie zum Ende; im Haltezustand (Registerauszug) steht der U8001 im Leerlauf (`idle`, der Takt-Interrupt wird bedient).
* Die Kinder sind `SRUN` + `SLOAD` und untereinander verkettet, aber **nicht in der Laufschlange `runq`** (*abgeleitet*): ein lauffaehiger Prozess ausserhalb von `runq` wird nie ausgewaehlt.
* Es haengt **nur an den Adressen der BSS-Objekte**, nicht am Code:

| Kernel | Beginn der BSS (Text + Daten) | Swap-Lasttest |
|---|---|---|
| K8 | 8F6EH | besteht |
| K9.2, erster Bau (`rkfmt` + `swapcfg`) | 9002H | haengt |
| K9.2, endgueltig (`swapcfg` allein) | 8FC8H | besteht |
| K9.3, erster Bau (Kennzeichenkette, `-k9-5`) | 8FD8H | haengt |
| Kontrolle: Quellen von K9.2 + 16 B initialisierte Daten in `daten.c`, **kein Codeunterschied** | 8FD8H | haengt |
| K9.3 mit sieben Variablen (`L8DC2`, `_runrun`, `_rootdir`, `_runq`, `_lbolt`, `_time`, `_nblkdev`) ans BSS-Ende (`-k9-5b`) | 8FD8H | besteht |
| Plan 57 F4 (`rkioctl`, `fdioctl` entfaellt, `fdpad[180]`) | 8FD8H, BSS bis D164H | besteht |

* Mit dem Verschieben der sieben Variablen liegen alle BSS-Objekte ab `_nchrdev` wieder an den Adressen des K9.2-Kernels (der besteht).  Der K9.2-Kernel besteht auch mit dem neuen Lader: der Lader ist nicht die Ursache.
* Die Kennzeichenkette und Lader/`mutoscpa`-Aenderungen sind es ebenfalls nicht (die Kontrolle ohne jeden Codeunterschied haengt).
* Die fruehere Vermutung "Text + Daten ueber 9000H" (§13) ist **widerlegt** (§14): auch Kernel unter 9000H haengen.
* Heute faengt nur `gastbau.py` die Abweichung ab: es bricht bei Text + Daten >= 9000H ab und **warnt bei BSS-Beginn != 8FD8H**.  Das ist kein Schutz vor dem Fehler, nur ein Hinweis, den Swap-Lasttest zu fahren.

### 16.2 Verdacht (*Annahme*, ungeprueft)

1. **Latenter Speicherfehler im Kernel:** irgendein Code schreibt ueber ein Array hinaus oder an eine falsche Adresse.  Im einen Layout trifft das ein harmloses Objekt, im anderen ein Objekt der Laufschlange.  Dafuer spricht: (a) die Kinder stehen auf `SRUN` ausserhalb von `runq`; (b) geholfen hat gerade das Verschieben von `_runq`, `_runrun`, `_lbolt`, `_time` u. a.; (c) 16 B zusaetzliche Daten ohne Codeaenderung genuegen zum Haengen.
2. **Kandidaten fuer die Stelle** (nur Vermutung): Swap-/Puffer-Pfad (`swbuf1`/`swbuf2`, `bio.c` `swap`), `setrq`/`sched`/`swtch` (`slp.c`), die Mailbox bei D532H (die U880-Seite schreibt in Segment 0!), die EM-Konfigurationstabelle bei EB80H, `cfree` bei D590H (K6.1b).  Die Mailbox und die Tabelle liegen ausserhalb der BSS; ein Zeiger, der durch eine verschobene BSS-Adresse falsch wird, ist denkbar.
3. **Seitengrenzen:** Lage von Objekten relativ zu 16-KB-Grenzen (`C000H`) oder zum EM-Fenster 4000H-7FFFH der U880-Seite (Puffer, die ein Fenster kreuzen).  Nicht untersucht.
4. **Original-Kernel:** ob der Fehler schon im Original steckt (dann gehoert er in `doc/system/bekannte_fehler.md` auf `main`), ist nicht untersucht.

### 16.3 Auftrag

Analyse und Behebung: Plan `doc/plan/54d_bss_problem.md`.
**Erledigt:** Ursache und Behebung in §17.

## 17. Plan 54d: Ursache des BSS-Lage-Problems ist `wakeup()`, Behebung (2026-12-10)

### 17.1 Ursache (*gemessen*)

Kein Speicherfehler: niemand schreibt an eine falsche Adresse.  Die Lage der BSS entscheidet nur, **welche Schlafkanaele in dieselbe Hash-Kette fallen** (`slp.c`: `HASH(x) = (x >> 5) & 077`, 64 Ketten `slpque[]`, verkettet ueber `p_link`, dasselbe Feld wie `runq`).

* **Fehler in `wakeup(chan)`** (`mutos-plus/kernel/c/slp.c`, Original `19A8`, gleich UNIX V7): die Schleife merkt sich den Vorgaenger `q` und ruft fuer jeden Treffer `setrun(p)`.  Ist `p` ausgelagert und `runout` gesetzt, ruft `setrun` seinerseits `wakeup(&runout)`.  Liegt `&runout` in **derselben Kette**, nimmt dieses innere `wakeup` den Swapper (Prozess 0) aus der Kette und haengt ihn in `runq`.  War der Swapper das `q` der aeusseren Schleife, schreibt deren naechster Treffer `q->p_link = p->p_link` in den `runq`-Zeiger des Swappers: alles, was in `runq` hinter ihm stand, ist abgehaengt.  Diese Prozesse sind `SRUN` + `SLOAD`, `swtch` findet sie nie wieder, `sched` (nur nicht geladene) auch nicht -- Leerlauf.
* **Ausloesung im Swap-Lasttest:** die Kinder von `swl` warten auf der Pipe (Kanal `ip+2`), der Swapper schlaeft auf `runout`.  Im Kernel `-k9-5` (BSS ab 8FD8H) liegt `runout` bei 8FF0H (Kette 63) und der Pipe-Kanal der Kinder ebenfalls in Kette 63 (*abgeleitet*: Inode-Eintrag 46 bei 9FDEH, `ip+2` = 9FE0H).
* **Messung** (Kernel `-k9-5`, Ablauf wie `test_wurzel_format0[format0]`, Debugger-Schreibueberwachung ab `swl` auf `runq` 8FE0H, `usegm`, die `p_link`-Felder von `proc[0..8]` und `slpque` D0DEH..D15DH; deterministisch, zweimal gleich): bei Takt 4 214 335 405 schlaeft der Swapper (`A334`) als Kopf von Kette 63 vor den Kindern `A3F8`, `A3DC`, `A3C0` und `A3A4`.  Das Schreiben der Pipe weckt die Kinder: `A334.p_link := A3DC`, `A3C0`, `A3A4` (Entfernen hinter `q` = Swapper, PC 4C7EH), `setrq` je Kind (`runq` = `A3F8`, `A3DC`, `A3C0`); dann das innere `wakeup(&runout)`: `slpque[63] := A3A4` (PC 4C74H), `setrq(A334)` (`A334.p_link := A3C0`, `runq := A334`); danach schreibt die aeussere Schleife fuer `A3A4` **`A334.p_link := 0`** (PC 4C7EH, `q` ist noch der Swapper).  Ab hier enthaelt `runq` nur noch Swapper -> `A3A4` -> ...; die Kinder 81..83 (`A3C0` -> `A3DC` -> `A3F8`, `SRUN` + `SLOAD`) haengen ausserhalb.  Haltebild nach 2*10^9 Takten: `runq` = 0, `runout` = 1, Swapper schlaeft auf `runout`, U8001 in `idle`.
* **Kein anderer Schreiber:** `runq` schreiben im ganzen Lauf nur `setrq` (PC 4CF2H) und `swtch` (50E4H).  Mailbox, EM-Tabelle, `cfree`, 16-KB-Grenzen spielen keine Rolle (Verdacht aus §16.2 widerlegt).
* **Warum die Messtabelle aus §16 so aussieht** (*abgeleitet* aus den Adressen, Inode-Eintrag 46 angenommen wie gemessen): `runout` / Pipe-Kanal -- K8 8F86H/9F76H (Ketten 60/59, besteht); K9.2 endgueltig 8FE0H/9FD0H (63/62, besteht); K9.2 erster Bau 901AH/A00AH (0/0, haengt); K9.3 und Kontrolle 8FF0H/9FE0H (63/63, haengt); K9.3 mit Umstellung (`-k9-5b`) und F4: `runout` 8FE0H (63), Inodes wie K9.2 (62, besteht).  Das Verschieben der sieben Variablen hat also nur die Kollision aufgeloest.  Die Aufrufe von `swl` ohne die vorausgehenden Arbeitstests bestehen auch mit `-k9-5` (anderer Inode-Eintrag der Pipe, gemessen: `swl 4` allein 43 s, nach den Arbeitstests ohne `swv` 130 s).
* **Im Original:** `runout` 8DD8H und der Pipe-Kanal des Inode-Eintrags 46 (9DC8H) liegen beide in Kette 46 (*abgeleitet*, nicht ausgeloest).  Eintrag F8 in `doc/system/bekannte_fehler.md` (auf `main`, Zweig `doku-f8-wakeup`).

### 17.2 Behebung

* `mutos-plus/kernel/c/slp.c`, `wakeup`, nur `-DPLUSCFG`: nach `setrun(p)` beginnt die Suche wieder am Kopf der Kette (`p = slpque[i]; q = NULL;`) statt bei `sp`.  So macht es 4BSD (`goto restart`).  Jeder Neubeginn folgt auf ein Entfernen, die Schleife endet also.  `slp.o` wird mit `-DPLUSCFG` uebersetzt (`mutos-plus/kernel/asm/Makefile`); Text -4 B (34 992).
* Die Umstellung der sieben BSS-Variablen aus K9.3 (§14) ist zurueckgenommen: `bss.s` hat wieder die Reihenfolge des Originals (`_rkmnt` am Ende).  `fdpad` 180 -> **184 B**, damit die BSS wie im haengenden `-k9-5` bei 8FD8H beginnt: der Kernel selbst liegt damit in der Kollisionslage und ist sein eigener Waechter.
* `tools/plus/gastbau.py`: Warnung "BSS-Beginn != 8FD8H" und Abbruch "Text + Daten >= 9000H" entfallen (beides war Symptom dieses Fehlers); geprueft wird weiter das BSS-Ende gegen `cfreelist` (D266H).  Schneller Waechter `tests/test_plus_selbstbau.py::test_54d_wakeup_neu_von_vorn`.

### 17.3 Nachweis (*gemessen* 2026-12-10)

Bau je Variante mit `gastbau.bauen` (Quellstand dieses Abschnitts, nur `fdpad` auf der Quelldiskette geaendert), Swap-Lasttest `K1520_PLUS_KERNEL=<Kernel> pytest tests/test_plus_cpa_k65.py -k wurzel_format` (3 Tests: `test_wurzel_format1`, `test_wurzel_format0[format0|ohne]`; sechs Laeufe parallel, je rund 22 Min. Wanduhr):

| Variante | `fdpad` | BSS-Beginn..Ende | Kerneldatei | Swap-Lasttest |
|---|---|---|---|---|
| ohne Fix (`slp.o` ohne `-DPLUSCFG`), sonst wie unten | 180 | 8FD8H..D164H | 36 864 B | **haengt** (alle 3 gescheitert: `swl` endet nie, `swl.log` fehlt; 2478 s) |
| **mit Fix** (eingecheckter Stand) | 184 | 8FD8H..D164H | 36 864 B, `fb5e0d40...` | 3 bestanden |
| mit Fix, BSS +2 B | 186 | 8FDAH..D166H | 36 864 B | 3 bestanden |
| mit Fix, BSS +16 B | 200 | 8FE8H..D174H | 36 864 B | 3 bestanden |
| mit Fix, BSS +32 B | 216 | 8FF8H..D184H | 36 864 B | 3 bestanden |
| mit Fix, BSS +64 B (ueber 9000H) | 248 | 9018H..D1A4H | 37 376 B | 3 bestanden |

* **Suite** mit dem eingecheckten Stand (`K1520_PLUS_KERNEL` = Kernel `fb5e0d40...`, `tests/test_plus_cpa*.py` in fuenf parallelen Gruppen): k9 + k8 + k61 **48 bestanden** (1693 s); k65 + k66 + acht **32 bestanden** (2015 s); k62 + k62b + k62c + k63 + k64 **19 bestanden** (3617 s); k3 + k4 + k5 + lader + io + f1 + f5 **79 bestanden** (2666 s); cpa + quelle + lampe + lang + lauf + disk + export + system **24 bestanden, 1 uebersprungen** (`test_plus_cpa_lang`, braucht `K1520_PLUS=1`; 639 s).
* **Selbstbau-Fixpunkt** (`gastbau.py fixpunkt`, beide Laeufe, 1326 s + 1144 s Gast): K1 = K2 = `lk` `efb1d890...`, `mutos_1216` `fb5e0d40...` (gleich dem Variantenbau mit `fdpad` 184), `bewerten: no failure`, `FIXPUNKT: ja`.
* **Rundlauf ohne `-DPLUSCFG`** (`tools/herkunft/rundlauf.sh DIR slp`): 11 von 11 Funktionen bytegleich (`wakeup` 136 B).  Die anderen Kernelquellen sind unveraendert.
* `K1520_PLUS_KERNEL=<Kernel> python3 -I mutos-plus/mutos_io/build.py --check`: gruen.  Schnelle Tests `tests/test_plus_selbstbau.py`: 11 bestanden.
* Kopie des Kernels: `mutos-plus/disks/gebaut/mutos_1216.plus-54d` (nicht eingecheckt).
* *Nicht gemessen:* echte Hardware; der Fehler im ausgelieferten `mutos_1216` (nur abgeleitet, §17.1).

## 18. Plan 64 U5: Fixpunkt-Lauf 2 und Kollisionslage (2026-12-17)

* **Quelldisketten im Fixpunkt (`gastlauf.lauf`):** die Markerdateien `fertigN` liegen nur noch auf der Diskette, bei der der Schritt laeuft (`markierungen`), nicht auf allen: Lauf 2 hat 36 Schritte; bei Disketten von 220 KB (Diskette 2 mit
  `fpemu.s`) liess der Block- und Inodeverbrauch von 36 Markern das Kopieren scheitern ("Kein Platz mehr auf dem Datentraeger", `work/u5/s3/bau/job.log`).  Marker je Diskette jetzt 1 / 3 / 17.
* **Kollisionslage F8 (§17) mit dem Emulator im Kernel:** die Lage haengt von Text+Daten und `bss.s` ab (`gastbau.lage_kollision`, Kette von `runout` und `inode[46]+2`).  Mit Text+Daten 9720 trifft die Kontrolle `f8lage`
  (Original-`wakeup`, +4 B, `KREG_PAD=0`) die Lage BSS 9724: beide in Kette 57; `plus-u3` selbst (BSS 9720) liegt ebenfalls in 57/57 -- und besteht nur wegen der Behebung in `wakeup`.  Gemessen: ohne Behebung `la_swap` Haenger (`work/u5/f8la`).
  Der Bau der Kontrolle prueft die Kollision (`FAILURE ... F8 cannot show`), damit eine tote Kontrolle auffaellt.  Einzelheiten `mutos-plus/doc/kregress.md` §14.

## 19. Plan 51 P5: drei Quelldisketten (2026-12-22)

* Die zwei Quelldisketten waren voll (449 und 447 von 450 Bloecken).  Neu ist `mutos-plus/kernel/asm/mk2`: `machdep`, `main`, `rk` (vorher `mk1`) und die Assemblerquellen (vorher `Makefile`).
  Belegt sind jetzt 395 / 257 / 400 Bloecke.  Logs: `make1.log`, `make2.log`, `make3.log`; die Testdiskette des Fixpunkts ist die vierte.
* **Umbau ohne Wirkung auf den Kernel** (*gemessen*): vor jeder Kernelaenderung ergab der Bau `plus-p3` bytegleich (`7c42cdb3...`).
* **Fixpunkt** mit P5: K1 = K2 = `plus-p5` (`a1f3d4c1...`), `bewerten: no failure`.
* `tools/plus/basis.py --plus` ruft nur noch `gastbau.py bauen` auf.

## 20. Plan 67 H1 bis H3: Bau auf der Festplatte ist Vorgabe (2026-12-23)

* **Aufruf:** `gastbau.py bauen|alles|fixpunkt --arbeit DIR` baut auf der GIDE-Platte; `--diskette` nimmt den Weg der §§2 bis 19 (noetig fuer `--k1`, fuer ein
  Compilerprofil und ohne CP/M-Werkzeugkette).  Die Python-Funktion `bauen()` bleibt der Diskettenbau, `bauen_platte()` ist der neue Weg.
* **Gastlauf** (`tools/plus/hdrun.py`): Hostdateien in ein frisch gebautes Abbild, Start ueber CP/A und `M8KBOOT`, alle Befehle in **einem** Skript, Ergebnisse aus `/tmp`
  des Abbilds.  Fehler eines Befehls, Haenger und Zeitueberschreitung brechen mit `HdRunError` ab (Gegentests in `tests/test_plus_hdrun.py`).
* **Ein Makefile:** `einzel_makefile` setzt es im Speicher aus `mk1`, `mk2` und `Makefile` zusammen; die drei bleiben die einzige Quelle.
* **Baukernel:** `--baukernel`, Vorgabe `mutos-plus/disks/gebaut/mutos_1216.plus-p11` (seit 2026-12-31; davor `plus-p6`) (nicht eingecheckt), nie der gerade gebaute.  Fehlt er, bricht der Bau mit Hinweis auf
  `--diskette` ab, ohne stillen Wechsel.  Nach einem Merge mit neuem Kernel ist die Vorgabe (`hdrun.BAUKERNEL`) nachzuziehen.
  *Gemessen* 2026-12-31 (Plan 73 AP 0): auf `plus-p11` entstehen im Gast `plus-p11` (`e5a5198e...`) und `plus-m16-em1024` (`41f9e3e8...`) bytegleich.
* **Bytegleich** (*gemessen*, `work/p67/`): ohne Schalter `a1f3d4c1...` (= `plus-p5`), `--var f8lage` `d720eb28...`, jeweils Platte = Diskette.  Fixpunkt auf beiden Wegen ja.
  Auf der Platte vergleicht der Host K1 und K2; die Arbeitstests auf K1 laufen danach von Diskette.
* **Dauer** (*gemessen*, je ein Lauf nacheinander, Rechner durch fremde Prozesse belastet, Last bis 9; die Wanduhr ist also nur ein Anhaltspunkt):

| Weg | Wanduhr gesamt | Maschinenzeit |
|-----|----------------|---------------|
| Diskette | 1 279 s | 7 011 s |
| Platte | 1 145 s | 2 182 s |

  Der Diskettenbau laeuft dabei auf dem Originalkernel, der Plattenbau auf `plus-p5`.  Unter 4 bis 6 parallelen Bauen: 2 675 bis 2 829 s gegen 1 501 bis 1 602 s.
  Ohne die Fremdlast, mit drei GIDE-Tests daneben: Platte 606 s (560 s Gast, 46 s Abbild; `work/p67/end/alles.log`); ein Diskettenbau unter gleichen Bedingungen ist nicht gemessen.
  Ein 256-MB-Abbild auspacken kostet 1,4 s, einpacken 0,7 bis 2,1 s.
* **Vor jedem Merge mit Kernel- oder Bauaenderung ein Bau mit `--diskette`**, byteweise verglichen: sonst prueft sich der Plattenweg nur selbst.
  Zuletzt *gemessen* (Plan 68 M3b, 2026-12-26): EM256 `fe216f6c...` und EM1024 `0ae4b65c...`, beide bytegleich zum Plattenbau.
* **Laufwerk A ist fuer den EM1024-Kernel zu klein:** Objekte, `lk` und `mutos_1216` passen seit Plan 68 nicht mehr zusammen auf die Diskette (`write: No space left on device`, Datei nach 30 720 B zu
  Ende).  `bau_befehle()` leert deshalb nach dem Binden die Objekte mit `cat /dev/null >DATEI`; `: >DATEI` tut in der MUTOS-Shell nichts (*gemessen*).
* **Weiter auf Diskette:** `kprofil.py` (das Profil ist eine usr-Diskette), `kopt_profil.py` und `mutos-plus/versuche/seg0/` (eigene Ladediskette).
* **Programme** (H4): `pipeline.py` und `erg.py` bauen mit `--hd` auf der Platte, mehrere in einer Sitzung, bytegleich; Vorgabe bleibt dort die Diskette (Messwerte und Gruende: `plan/67_bau_auf_festplatte.md` §7, §8).

## 21. Plan 61 T4: Bauziel `--ziel` (2026-12-24)

`gastbau.py bauen --ziel em256|em1024` (Vorgabe `em256`, bytegleich zum Bau ohne die Option).  `em1024`: `-DEM1024` auf jeder `cc`-Zeile, Modul `mapinit`,
`abs.s`/`bss.s` von `seg0karte.py` je Ziel.  `seg0karte.py` erzeugt `abs.s` jetzt bei jedem Bau aus `param.h` (Schalter und Slotbasis `_uslot`); die
eingecheckte Datei ist die des `em256` (`tests/test_plus_schalter.py`).  Einzelheiten: `em1024.md` §6.

## 22. Plan 61 T5: EM1024-Bau (2026-12-24)

`--ziel em1024` erzeugt `abs.s`/`bss.s` mit den Tabellen unterhalb der Textlaenge (`em1024.md` §7) und linkt `asm/mapinit.s`.
*Gemessen* (Emulator `daacf324`): Platte = `--diskette` in beiden Zielen: ohne Schalter `c65972150dee` = `plus-p6` (36 352 B), `em1024`
`85134ac4099a` (36 864 B).  Starten: `MUTOS_EM=em1024+mapper`.  Neue Variante `--var slot4` (nur mit `--ziel em1024`): Kontrolle mit 4 Slots.

## 23. Plan 61 T7: EM1024-Kernel booten und Fixpunkt, `--em`, `--param` (2026-12-24)

* `boot`, `alles` und `fixpunkt` gehen jetzt auch mit `--ziel em1024`: gebootet wird auf `em1024+mapper`.  `fixpunkt`: K1 entsteht auf
  `--baukernel` (Vorgabe `plus-p6`, `em256`), K2 auf K1; verlangt K1 = K2 und die Meldung `mem = ... EM1024` auf dem Bildschirm des zweiten
  Laufs, danach die Arbeitstests auf K1.  Nur auf der Platte (`--diskette` wird abgewiesen).
* `--em BOARD` (nur Platte): Karte des Gastes, auf der `--baukernel` laeuft.  Ein EM1024-Kernel als Baukernel braucht `em1024+mapper`, auch um den
  EM256-Kernel zu bauen: `bauen --baukernel K1 --em em1024+mapper` (muss `plus-p6` ergeben).
* `--param NAME=WERT` (nur `--ziel em1024`, mehrfach): anderer Wert im EM1024-Zweig von `param.h` (Messbaue); der Baum bleibt unveraendert.
* `--var swapseg|physseg|f9`: Gegenproben der Lasttests.  Sie aendern eine Zeile nur in der Kopie auf der Quelldiskette (`QUELL_VARIANTEN`).
* Behoben: `hdrun.programm_cache()` brach seit T6 in einem frischen Baum ab (`ps`/`pstat` sind eingecheckt und hinterlassen keine Datei), und
  jeder Lauf baute vorher die uebrigen Programme neu im Gast.

## 24. Plan 72 H2: Host-Bau `--host` (2026-12-29)

* `bauen --host [--ziel ..] [--var ..] [--param ..]` baut dieselben Quellen mit demselben Makefile und denselben Werkzeugen unter `m8krun` (rund 20 bis 40 s) und prueft wie der Gastbau.
  Ohne Emulatorprojekt Status 77; nie ersatzweise ein Gastbau.
* **Ablage:** fertige Kernel liegen nach Pruefsumme (Ziel, Quellen, Gastwurzel, `m8krun` samt Z8000-Kern, `hostbau.py`) unter `work/kernelablage` (`tools/plus/kernelablage.py`).
  Ort `MUTOS_KERNELABLAGE`, Grenze `MUTOS_ABLAGE_MB` (200), aus mit `--ohne-ablage` oder `MUTOS_ABLAGE=0`, leeren mit `gastbau.py ablage --leeren`.
  `MUTOS_HOSTBAU_PARALLEL` (4): Module gleichzeitig.  Gleichzeitige Bauten brauchen je einen eigenen Prozess.
* **Tests** bauen Kernel und Testprogramme ueber `tests/kernbau.py`; `MUTOS_GASTBAU=1` erzwingt den Gast.  Die LAGE-Varianten von kregress Stufe 3 entstehen ebenso.
* **Massstab bleibt der Gast:** `fixpunkt` vergleicht `lk` und Kernel mit einem frischen Host-Bau ohne Ablage; der `--diskette`-Vergleich vor einem Merge bleibt.

## 25. Plan 72 H3: Host-Bau der Anwenderprogramme (2026-12-29)

* `pipeline.py bau`, `erg.py bau`, `erg_yacc.py`, `vmake_gram.py`, `ovbau.py`, `e810bau.py` und die libc-Kette (`basisbau.py`, `libcbau.py`, `libm.py`, `ecvtfix.py`, `ffltpr.py`) fuehren dieselben
  Befehle wie im Gast unter `m8krun` aus (`uspace.befehle_lauf`, `platte_lauf`).  Vorgabe bei MUTOS-plus; mutos8000 baut im Gast, ausser mit `--host`; `MUTOS_GASTBAU=1` erzwingt den Gast.
* Die Gastwurzel entsteht aus den Platten, die `gast_as.disk()` liefert, also mit denselben ersetzten Werkzeugen (c2, c1, `libc.a`, xcc); der Weg `--hd` nimmt die gelieferte Kette wie das Festplattenabbild.
* Ohne Emulatorprojekt Status 77, nie ersatzweise ein Gastbau.  Programmtests laufen weiter im Gast.
* **Seit Plan 71 A3 verschieden:** `pipeline.py bau` ohne `--hd` bindet die ausgelieferte `libc.a`, mit `--hd` die neue.  Das gilt im Gast wie auf dem Host.

## 26. Diskettenbau des EM1024-Kernels: Platz beim Binden (Plan 71, 2026-12-30)

* Mit der Jobsteuerung passen Objekte und `lk` (54 KB) nicht mehr zusammen auf Laufwerk A: `ld:bss.o: output error`, `lk` um 2,5 KB zu kurz.  `rk.o` und `sys1.o` liegen beim Binden jetzt auf der
  Root-Diskette (40 KB frei); die Schritte stehen im Skript `binde` auf der dritten Quelldiskette (`gastbau.binde_skript`), das beim ersten Fehler endet.
* `pruefen()` erkennt ein abgeschnittenes `lk` am Kopf; vorher endete ein solcher Bau mit Status 0, weil Kernel und Vergleichsschnitt aus derselben kurzen Datei stammten.
