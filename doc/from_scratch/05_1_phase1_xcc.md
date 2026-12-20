# 5.1 Phase 1: `xcc` (Stufe 0)

## Warum

`xcc` ist der `cc` mit der zusaetzlichen Option `-X<Buchstaben>`, die den optimierenden Durchgang durch eine
**c2x-Variante** ersetzt (`cc.c`, `#ifdef XCC`).  Fast alle Programme dieses Buchs werden mit `xcc` gebaut, weil der
ausgelieferte `c2` ihren Code nicht in jedem Fall bytegleich erzeugt; die c2x-Varianten (Phase 2) tun es.

`xcc` selbst braucht dieses Regelwerk nicht: es wird mit dem **Original-`cc -O`** und dem Original-`/usr/lib/c2` gebaut.  Es
muss nur **funktionieren**, nicht bytegleich zu etwas sein.  Es ist daher das erste Werkzeug im Satz ("Stufe 0") und das
einzige, fuer das es kein Originalbinary zum Vergleich gibt.  (Fruehere Staende patchten ein Modell-`xcc` binaer; der Patch
ist entfernt, der Pfad des c2x-Durchgangs ist jetzt das Makro `C2XPATH`; ohne `-DXCC` ist `cc.c` unveraendert,
Token-MD5-Wachter in `xcc.py tokcheck`.)

## Disketten

| Laufwerk | Diskette |
|---|---|
| A | `usr` (Original) |
| B | X0 = `arbeit_xcc.hfe` (`xccsrc/cc.c`, `xccsrc/mk`, `bau`, `o/`) |
| C | `root` (Original) |

## Befehle

Boot und die vier Zeilen aus 4.1, dann:

```
sh /tmp/bau xccsrc
```

`bau` ruft `sh /tmp/xccsrc/mk`; dessen Inhalt (aus `XCC_MK` in `w9c.py`):

```
: 'xcc built in the guest: cc.c with -DXCC and the c2x path /tmp/c2x as a compile-time macro (W9c2a)'
cd /tmp
>o/xcc.err
cc -O -s -DXCC '-DC2XPATH="/tmp/c2x"' -o o/xcc /tmp/xccsrc/cc.c >>o/xcc.err 2>&1
```

Danach `sync`.

Emulator: `python3 -I tools/userspace/w9c.py xcc` baut X0, bootet, tippt `sh /tmp/bau xccsrc` und holt `o/xcc` nach
`DIR/xcc_gast`.

## Erwartet

Keine Ausgabe, nur `#`.  **Dauer** (gemessen): 54 s (W9c2a), 68 s (W9c2c), 60 s (W9c2e); im Volllauf Wand 64-66 s.
Ergebnis: `o/xcc`, **8248 B**.  (Das Modellprodukt `xcc_c2_s.bin` aus W9c1 hatte 6890 B; das Gastprodukt ist groesser, weil
der echte `c2` es erzeugt.)

## Pruefen

```
ls -l /tmp/o/xcc /tmp/o/xcc.err
```

`o/xcc` 8248 Byte, `o/xcc.err` Laenge 0.  Mit dem ersten echten Einsatz in Phase 4 bewiesen: `echo` (2168 B) und `ls`
(8260 B), gebaut mit diesem `xcc` (`-X..` und `/tmp/c2x`), sind **BYTE-IDENTICAL** (W9c2a).

Das Ergebnis bleibt als **`o/xcc` auf X0** liegen und wird in den spaeteren Phasen per `cat` auf die Arbeitsdisketten
geholt (4.4).  **Wirtweg**: `k1520disktool get lauf_xcc/work.hfe o/xcc --to ORDNER`.
