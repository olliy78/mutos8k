# 5.8 Phase 8: von der neuen Ladediskette booten und pruefen

## Warum

Byteidentitaet des Kernels ist der Beweis; **Booten** ist die Gegenprobe, dass die Datei auf der Ladediskette
tatsaechlich der Kernel ist, den `LOAD16` laedt, und dass MUTOS damit arbeitet.  (Ein im Gast gebauter Kernel, der bytegleich
zum Original ist, ist vom Original nicht zu unterscheiden; das Booten prueft den **Transportweg** MKERN.)

## Disketten

| Laufwerk | Diskette |
|---|---|
| A | die Ladediskette mit dem von MKERN geschriebenen `mutos_1216` |
| B, C | zuerst leer (T aus B nehmen, 2.3); ab der Bedienmaske wie in 4.1: `usr` in A, eine Arbeitsdiskette in B, `root` in C |

## Befehle

Gast neu starten (die Ladediskette allein in A) und wie in 4.1 booten:

```
BOOT MUTOS
r
root
```

`BOOT MUTOS` laedt `mutos_1216` (36 KB) ueber `LOAD16` in den EM-Speicher und startet `mutos_io` auf dem U880.  Ab der
Bedienmaske Disketten wie in 4.1.

## Erwartet

`mem = 196608`, `single user login:`, `MUTOS 8000 V.1.0`, Prompt `#` (doc/plan/39_mutos8000.md A2).

## Pruefen

**Von Hand** (*abgeleitet*, ohne `cmd`-Programme): nach `/etc/mount /dev/rk0 /usr` und `PATH=/bin:/usr/bin:.`

```
ls -l /
date
(ls /etc | cat)
```

jeweils ohne Fehler.  Zum Uebersetzen: auf einer eingehaengten Arbeitsdiskette `cd /tmp`, eine Quelle mit `cat >t2.c`
eintippen (Ende mit Ctrl-D) und

```
cc t2.c; a.out
```

(`t2.c` aus dem Boot-Test: eine Schleife `s += i` fuer `i = 1..100` mit `printf("summe = %d\n", s)`; erwartet `summe = 5050`).

**Automatisch** (die 11 Arbeitstests von `gesamtbau.boot_pruefen`, gemessen **11 von 11 ok**; `ps` kommt von `cmd`):

| Test | Befehl |
|---|---|
| b1 | `ls -l /` |
| b2 | `(ls /etc | cat)` |
| b3 | `(cat t.c | cat | cat)` |
| b4 | `cc -c t.c` |
| b5 | `ls -l t.o` |
| b6 | `date` |
| b7 | `(cat t.c >/tmp/e1; cat /tmp/e1; ls -l /tmp/e1)` |
| b8 | `(cc t2.c; a.out; a.out | cat)` |
| b9 | `(cc -O -c prf.c; ls -l prf.o)` |
| b10 | `ps` |
| b11 | `(ls -l /dev/lp; cat t.c >/dev/lp && ls -l t.c; cat t.c t.c t.c t.c >/dev/lp && ls -l t.c)` |

b10: `ps` liest die Kerneltabelle ueber `/dev/mem`; falsche Spalten dort, wo die Tabelle auf Text/Daten zeigt, sind erwartet.
b11: der Drucker ist `cdevsw[5]`; der Emulator zeigt kein Papier, der Test heisst: `open/write/close` kehrt zurueck, kein Fehler, kein Haengen.

Emulator, mit der von MKERN beschriebenen Ladediskette:

```
python3 -I mutos8000/mutos_io/mkern/pruefen.py alles KERN --boot            # schreiben, MKERN, Rueckvergleich, BOOT MUTOS + 11 Tests
python3 -I tools/kernel/kbau.py boot O_KERN_DATEI ARBEITSORDNER   # nur Wirtweg: vergleichen und mit DiskTool-Ladediskette booten
```

**Dauer** (gemessen): Boot-Test 101..105 s.  Ergebnis in beiden Faellen (Original-Kernel, im Gast gebauter Kernel, Kernel mit
37352 B): 11/11.

## Abschluss

Damit ist der Weg geschlossen: Diskettensatz -> Werkzeuge im Gast -> 55 Programme im Gast -> Kernel im Gast -> MKERN -> Boot.
Was dabei **nicht** im Gast geschieht, steht in 8.4.
