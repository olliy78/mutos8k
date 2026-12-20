# 5.4 Phase 4: Gruppenbau der 48 Programme

## Warum

48 der 55 Programme sind klein genug, dass ein Gast-Boot **mehrere** hintereinander baut.  Eine **Gruppe** ist eine Arbeitsdiskette G mit
den Quellen, Headern und `libc_alt`-Quellen von einem bis sechs Programmen **derselben c2x-Variante**.  Ein Boot pro Gruppe
spart die Bootzeit (ca. 30 s) und die Diskettenwechsel.  Die Gruppen (3.6) wurden so gepackt, dass jedes Programm nach dem Link
seine Quellen und Objekte wegleert und der Platz fuer das naechste frei ist.

`xcc` und `c2x` kommen **nur** aus den Gastbauten der Phasen 1 und 2: sie wandern per `cat` in die 0755-Platzhalter auf G.

## Disketten

| Laufwerk | Diskette |
|---|---|
| A | `usr`; wechselnd X0 (xcc), V (Variante), `usr` |
| B | G = `gruppe_TAG.hfe` |
| C | `root` (Original) |

## Befehle

Boot und die vier Zeilen aus 4.1 mit B = G; dann (Quelle `gruppe_befehle`):

```
/etc/umount /dev/rk0
```
> A: X0 (Phase 1)
```
/etc/mount /dev/rk0 /mnt;cat /mnt/o/xcc >/tmp/xcc;/etc/umount /dev/rk0
```
> A: V (die Variante dieser Gruppe, Tabelle in 3.6)
```
/etc/mount /dev/rk0 /mnt;cat /mnt/o/c2 >/tmp/c2x;/etc/umount /dev/rk0
```
> A: `usr`
```
/etc/mount /dev/rk0 /usr;sh /tmp/bau PROG1 PROG2 ..
```

`PROG..` sind die Programme der Gruppe, z. B. Gruppe `ca2`: `sh /tmp/bau cp df echo hex kill ln`.  Danach `sync`.

Jedes `NAME/mk` beginnt mit `sh /tmp/NAME/mklib` (Phase 3) und leert nach dem Link Quellen, Archiv und Objekte.  Die
Befehlszeile eines Moduls ist (aus `mk_script`, hier fuer ein Programm aus einer Quelle `NAME.c`):

```
/tmp/xcc -O -s -X<Buchstaben> -I/tmp/NAME -o o/NAME /tmp/NAME/NAME.c /tmp/NAME/libc_alt0.a >>o/NAME.err 2>&1
```

(`<Buchstaben>` kommen aus `pipeline.xcc_einstellung`.)  Programme mit mehreren Modulen uebersetzen jedes Modul mit `-c` und
linken zum Schluss mit `cc -s -o o/NAME a.o b.o ... libc_alt0.a`.  Programme ab 20000 Byte Quelle (z. B. `ed`) laufen
**durchgangsweise** (`cpp`, `c0`, `c1`, `c2x`, `as`) mit Leeren nach jedem Durchgang:

```
/usr/lib/cpp -I/tmp/NAME /tmp/NAME/NAME.c t.i >>o/NAME.err 2>&1
/usr/lib/c0 t.i t.1 t.2 >>o/NAME.err 2>&1
>t.i
/usr/lib/c1 t.1 t.2 t.5 >>o/NAME.err 2>&1
>t.1
>t.2
/tmp/c2x -x<Buchstaben> t.5 t.3 >>o/NAME.err 2>&1
>t.5
/usr/bin/as -u -o NAME.o t.3 >>o/NAME.err 2>&1
>t.3
```

Bei Modulen eines mehrteiligen Programms wird der Quelltext nach `cpp` geleert (`>/tmp/NAME/M.c`, frei fuer die Spitze von `c1`/`c2`); bei Einzeldatei-Programmen entfaellt diese Zeile und `NAME.o` wird nach dem Link geleert.

## Erwartet

Keine Ausgabe auf dem Schirm; Fehlermeldungen der Uebersetzer stehen in `o/NAME.err`.  Ergebnis `o/NAME` auf G.
**Dauer** (gemessen): ein Gruppenlauf 90 s bis 13 min (W9c2c); `tar` 758 s, weil je Mitglied ein `ar r` (64 Glieder); W9c2d nennt
5-20 min je Gruppe.  Wand je Gruppe im Volllauf 261-1244 s (8.2).

## Pruefen

Im Gast, je Programm: `ls -l /tmp/o/NAME /tmp/o/NAME.err` -- Groesse wie das Original (Liste unten, Originale in 6.2), `.err` leer.
Byteweise: Kapitel 6.  Wirtweg: `python3 -I tools/userspace/w9c.py vergleich lauf_gruppe_TAG/work.hfe NAME..`.

Emulator (eine Gruppe):

```
python3 -I tools/userspace/w9c.py gruppe TAG XCC_DISK VAR_DISK PROG..
```

mit `XCC_DISK` = Ergebnisdiskette von Phase 1, `VAR_DISK` = Ergebnisdiskette der Variante.

## Gemessene Ergebnisse (W9c2c/W9c2d)

Alle 48 Programme sind **BYTE-IDENTICAL**; darunter `cat 4088, date 5774, init 4978, mount 4288, stty 5830, sync 132, umount 4112,
login 9920, ls 8260, getty 1166, cmp 4656, dcheck 4514, icheck 6542, dd 7296, mkfs 8406, od 5552, pr 8310, ar 10050, nm 6028,
passwd 9140, ps 7846, cc 6536, convert 4602, ld 10726, ed 11472, tar 17000` (Byte).

## Stolpersteine (gemessene Fehlschlaege)

* `login ls ...` mit **6 Programmen** auf G (64 KB frei): `no space`, login/ls ohne Ergebnis.  Daher `login` und `ls` eigene
  Gruppen; `login` in der falschen Gruppe lieferte 11316 B (falsch, Archiv zu gross durch Platzmangel), allein 9920 B gleich.
* `tar`: `Premature EOF` im Archiv -> `mklib` haengt Glied fuer Glied an (5.3).
* Debugger-Fehler **nur im Emulator**: bei vier Gruppen (`ca2 ca3 cb2 cb3`) erreichte `gscreen "ENDE4"` das Zyklenlimit
  `frist=20e9`; Nachlauf mit `frist=60e9` (8.3).
