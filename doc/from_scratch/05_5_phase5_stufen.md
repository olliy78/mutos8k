# 5.5 Phase 5: Stufenprogramme (`sh c0 c1 c2 as cpp adb`)

## Warum

Diese sieben Programme brauchen mehr Platz, als eine Arbeitsdiskette hat: Quellen, Objekte und die Spitze der
Zwischendateien eines einzigen grossen Moduls (`c10.c`: 101 KB) passen nicht zusammen auf 228 KB.  Sie werden daher in
**Stufen** gebaut, **in einem Gast-Boot**: die Arbeitsdiskette W bleibt in B eingehaengt und sammelt die Objekte; ab Stufe 2
holt jedes Mal eine Quelldiskette in A die Quellen der naechsten Stufe auf W (4.2).  **Objekte verlassen den Gast nie.**
Der Wirt tauscht nur Disketten.

## Die Stufen (Code, `STAGEN`)

| Programm | Variante | Stufen und Module |
|---|---|---|
| sh | c2xc1 | 1: args blok builtin cmd ctype error expand fault io macro; 2: main msg name print service setbrk stak string word xec (Link) |
| c1 | c2xc1 | 1: c10 c12; 2: c11 c13; 3: atof.s table_z8k.s (Link) |
| c2 | keine (normaler `cc -O`) | 1: c20; 2: c21; 3: (nur Link) |
| as | c2xas | 1: as_y as_lex as_hash; 2: as_code as_main as_tab; 3: as_misc as_dir as_ini (Link) |
| c0 | c2xc0 | 1: c00 c01 c02; 2: c03 c04 c05 (Link) |
| cpp | c2xcpp | 1: cpp; 2: cpy (Link) |
| adb | c2xc0 | 1: access command expr findfn format input; 2: main message opset opset2 output; 3: pcs print runpcs setup sym (Link) |

(`c2` hat in der Messung W9c2b auch eine 2-Stufen-Form mit Quelldiskette 1: 260 s; der Code `STAGEN` hat die 3-Stufen-Form, die
W9c2d benutzt; beide bytegleich.)

Plattenzaehlung (W9c2d): Arbeitsdiskette W (7) und Quelldisketten `src2`, `src3` je nach Stufenzahl (11 Stueck: sh 1, c1 2, c2 2,
as 2, c0 1, cpp 1, adb 2) = 18.

## Disketten

| Laufwerk | Diskette |
|---|---|
| A | `usr`; wechselnd X0, V (Variante), `usr`, `srcI` |
| B | W = `instage_NAME_w.hfe` |
| C | `root` |

## Befehle (Quelle `instage_befehle`, `gast=True`)

Boot und die vier Zeilen aus 4.1 mit B = W.  **Werkzeuge holen** (entfaellt bei `c2`; dort geht es sofort mit `sh /tmp/c2/mk1`
weiter, `usr` bleibt eingehaengt):

```
/etc/umount /dev/rk0
```
> A: X0
```
/etc/mount /dev/rk0 /mnt;cat /mnt/o/xcc >/tmp/xcc;/etc/umount /dev/rk0
```
> A: V (Variante des Programms)
```
/etc/mount /dev/rk0 /mnt;cat /mnt/o/c2 >/tmp/c2x;/etc/umount /dev/rk0
```
> A: `usr`
```
/etc/mount /dev/rk0 /usr;sh /tmp/NAME/mk1
```

**Je weitere Stufe I** = 2..N:

```
/etc/umount /dev/rk0
```
> A: `instage_NAME_srcI.hfe`
```
/etc/mount /dev/rk0 /mnt;sh /mnt/get;/etc/umount /dev/rk0
```
> A: `usr`
```
/etc/mount /dev/rk0 /usr;sh /tmp/NAME/mkI
```

Danach `sync`.  Das Ergebnis `o/NAME` bleibt auf W.  Was `mkI` tut (aus `mk_stufe`):

* je Modul der Stufe: `/tmp/xcc -O -X.. -c -I/tmp/NAME /tmp/NAME/M.c >>o/NAME.err.I 2>&1` (bei `-O`-freien Modulen ohne `-O`;
  Module ab 20000 B Quelle durchgangsweise, siehe 5.4), danach das Quelle geleert: `>/tmp/NAME/M.c`;
* nach der letzten Stufe, die `xcc` braucht, werden `xcc` und `c2x` geleert (`>/tmp/xcc`, `>/tmp/c2x`): das schafft 40 KB;
* in der **letzten** Stufe: `sh /tmp/NAME/mklib` (Phase 3), danach alle Gliedobjekte/Quellen/`asm.out` leeren, dann
  `cc -s -o o/NAME M.o ... /tmp/NAME/libc_alt0.a >>o/NAME.err 2>&1`, danach die Objekte leeren.

Emulator: `python3 -I tools/userspace/w9c.py instage NAME --xcc-disk X0RESULT.hfe --var-disk VRESULT.hfe`
(fuer `c2` ohne die beiden Optionen).

## Erwartet

Keine Ausgabe.  **Dauer** (gemessen, Gastzeit): `sh` 624 s (2 Stufen), `c1` 442 s (3 Stufen), `c2` 260-265 s, `as` 450 s.
Fuer `c0`, `cpp`, `adb` nennen die Berichte keine Einzelzeit der Gastzeit (nur dass der Vorlauf mit `cpp adb c2` 1361 s Wand
brauchte); im Volllauf Wand `c0` 803 s, `cpp` 653 s, `adb` 848 s (6 parallele Boots, 8.2).
Ergebnisse (bytegleich): `sh 18296`, `c1 35774`, `c2 18976`, `as 35814`, `c0 26826`, `cpp 16382`, `adb 27770` Byte.

## Pruefen

`ls -l /tmp/o/NAME /tmp/o/NAME.err.1 ...` -- `.err.I` leer.  Dann Kapitel 6.

## Stolpersteine (gemessen)

* `c1`, erster Lauf: Stufe 2 `c_ : syntax error ... error exit from assemble`, `ld: c11.o: Premature EOF`: `xcc` und `c2x` (42 KB)
  blieben bis zur letzten Stufe liegen; behoben durch Leeren nach der letzten Stufe, die sie braucht, und Leeren des
  Quelltexts gleich nach `cpp`.
* `as`: in Stufe 3 `no space on dev 4/1`: das Ergebnis war bei 25088/26112 B abgeschnitten.  Behoben, indem vor dem Link alle
  Gliedobjekte/-quellen/`asm.out` geleert werden (5.3).  So wurde `as` 35814 B bytegleich.
* `c2`: Spitze eines Moduls (`c21.c`, 44 KB Quelle) *geschaetzt* 160 KB (W9c2a) -> durchgangsweise mit Leeren; die Spitze wurde nicht einzeln gemessen, der Lauf ist bytegleich.
* Die `ar` und `c1/c2`-Namenskollisionen (4.6).
