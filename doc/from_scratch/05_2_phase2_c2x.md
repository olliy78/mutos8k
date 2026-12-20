# 5.2 Phase 2: die c2x-Varianten

## Warum

`c2` ist der Peephole-Optimierer des MUTOS-`cc`.  Der ausgelieferte `c2` erzeugt fuer manche Programme Code, der sich vom
Original-Programmcode in Einzelheiten der Blockanordnung unterscheidet.  Das Projekt hat das mit **Regeln** (R1..R133, Plan 52)
modelliert; sie stecken in Varianten von `c2`, die `xcc -X<Buchstaben>` waehlt.  Jede Variante ist ein `c2` mit anderen
Defines, gebaut aus den c2-Quellen (`mutos8000/userspace/c2/work/var/VAR`, erzeugt von `c2gegen.py var`).

Die Varianten sind also **selbst Programme**, und sie werden im Gast gebaut -- mit dem **Original-`cc`** und dem
**Original-`/usr/lib/c2`** (also ohne `xcc`).  Ergebnis jeder Variante ist `o/c2` auf ihrer eigenen Variantendiskette V,
und es ist byteidentisch mit `mutos8000/userspace/c2/work/bau/VAR_c2.bin`.

## Welche Varianten

Die Variantenliste (`VARIANTEN` in `w9c.py`): `c2x c2xc1 c2xcc c2xcv c2xld c2xc0 c2xed c2xcpp c2xas`; dazu `c2xk` fuer den
Kernel (5.6).  Nicht gebaut: `c2xhz` (`c2` selbst wird mit dem normalen `cc -O` gebaut, nicht gebraucht), `c2xall`
(nur Regression).  Stufen: eine Variante hat meist die Module `c20.c`, `c21.c` (und weitere).  `variante_stufen` legt
`c20` und `c21` je in eine eigene Stufe, die uebrigen Module in eine dritte.  Daher: `c2x` 2 Stufen (1 Quelldiskette),
`c2xc1` und `c2xk` 3 Stufen (2 Quelldisketten; bei `c2xk` *abgeleitet* aus den drei Modulen `c20 c21 c25`; ein 2-Stufen-Lauf von `c2xc1` endete mit `no space`, 1556 s vertan);
laut W9c2d haben `c2xed c2xcpp c2xas` ebenfalls 3 Stufen.

## Disketten

Variante VAR, N Stufen:

| Laufwerk | Diskette |
|---|---|
| A | `usr`; ab Stufe 2 wechselnd die Quelldisketten `instage_var_VAR_src2.hfe` (`src3`) |
| B | V = `instage_var_VAR_w.hfe` |
| C | `root` (Original) |

## Befehle

Boot und die vier Zeilen (4.1) mit B = V; **`usr` bleibt eingehaengt** (kein Tausch von Werkzeugen noetig, es gibt kein `xcc`):

```
sh /tmp/c2/mk1
```

Fuer jede weitere Stufe `I` = 2..N (Tausch von A wie in 4.2; die Skripte der Stufe I heissen `/tmp/c2/mkI`):

```
/etc/umount /dev/rk0
```
> A: `instage_var_VAR_srcI.hfe`
```
/etc/mount /dev/rk0 /mnt;sh /mnt/get;/etc/umount /dev/rk0
```
> A: `usr`
```
/etc/mount /dev/rk0 /usr;sh /tmp/c2/mkI
```

Am Schluss `sync`.  Die letzte Stufe baut `libc_alt0.a` im Gast (Phase 3) und linkt `o/c2`.
Emulator: `python3 -I tools/userspace/w9c.py variante c2xc1` fuehrt das aus und vergleicht mit dem Wirt.

## Erwartet

Keine Ausgabe.  Ergebnis `o/c2` auf V.  **Dauer** (gemessen, W9c2c; Gastzeit):

| Variante | Bytes | Zeit |
|---|---|---|
| c2x | 23320 | 412 s |
| c2xc1 | 34494 | 561 s |
| c2xcc | 24144 | 512 s |
| c2xcv | 24448 | 507 s |
| c2xld | 23802 | 477 s |
| c2xc0 | 23512 | 433 s |
| c2xed | 28150 | 539 s |
| c2xcpp, c2xas | (W9c2d: bytegleich) | nicht einzeln aufgefuehrt |
| c2xk | (W9c2e: bytegleich zu `c2xk_c2.bin`) | 570 s |

W9c2d nennt als Spanne 8-17 min; im Volllauf (6 parallele Boots) Wand 606-1065 s je Variante.

## Pruefen

Im Gast: `ls -l /tmp/o/c2` und `ls -l /tmp/o/c2.err` (Laenge 0).  Auf dem Wirt:

```
python3 -I tools/userspace/w9c.py variante c2xc1       # baut, vergleicht o/c2 mit mutos8000/userspace/c2/work/bau/c2xc1_c2.bin
```

oder nur der Vergleich (*abgeleitet*): `k1520disktool get lauf_instage_var_c2xc1/work.hfe o/c2 --to ORDNER`, dann `cmp`
mit `mutos8000/userspace/c2/work/bau/c2xc1_c2.bin` (der Pfad kommt aus `c2gegen.c2x_bin(VAR)`).

**Wirtweg der Uebergabe**: nicht noetig; `o/c2` bleibt auf V und wird in den Phasen 4-6 per `cat` auf `/tmp/c2x` geholt (4.4).

## Stolpersteine

* Ein Quellverzeichnis `c1`/`c2` auf der Arbeitsdiskette kollidiert mit den Temp-Dateien `c1 c2 ci` des alten Skripts;
  die Durchgangsdateien heissen `t.i t.1 t.2 t.5 t.3` (4.6).
* Dauer-Faustregel: `no space`/`Premature EOF` heisst: Stufe aufteilen oder mehr leeren (8.3).
