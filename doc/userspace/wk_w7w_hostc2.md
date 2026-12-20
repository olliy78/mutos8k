# W7w: c2 auf dem Host (`tools/userspace/hostc2.py`) -- Erstbericht

**Aktuelle Referenz: `doc/werkzeugkette/hostc2.md`** (Korpus im Repo, Aufrufe, Arbeitsweise, Pflege).  Dieser Bericht haelt den Stand der Entstehung fest;
seit 2026-12-09 liest `vergleich` standardmaessig den eingecheckten Korpus `tests/data/hostc2/korpus.tar.gz` statt `work/gegen`.

Zweck: Experimente am rekonstruierten c2-Optimierer (`mutos8000/userspace/c2/c20.c`, `c21.c`, `c2.h`, `c2x_*/c2N.c`) ohne Gastlauf.
Die Quellen bleiben unveraendert (`c2gegen.py tokcheck` gruen); alles Noetige steht in `tools/userspace/hostc2/` und im Bauskript.

## Aufruf
```
python3 -I tools/userspace/hostc2.py bauen [--variante c2xas]        # -> mutos8000/userspace/c2/work/host/c2[_NAME]
python3 -I tools/userspace/hostc2.py lauf [--variante NAME] [-xBUCHSTABEN] IN.s OUT.s
python3 -I tools/userspace/hostc2.py vergleich [--variante NAME] [--flags=-xD] [--ext .sn] [--gegen plain|NAME]
```
`vergleich` laeuft ueber alle Paare `userspace/c2/work/gegen/*/MOD.s0` (c1-Ausgabe) und prueft gegen `MOD.s` (ausgeliefertes c2), `MOD.sn` (`--ext`) oder gegen die Ausgabe eines anderen Host-Baus (`--gegen`).
Die direkte Datei `work/host/c2_NAME` nimmt dieselben Argumente wie das Gast-c2 (`c2 [-x..] IN OUT`).
Buchstaben des Programms `as` (`c2gegen.c2x_flags`): `mkwWs76andgoquv` (+ `D` nur mit `c2xas`).

## Huelle
* `gcc -m32`, freistehend (kein 32-bit-libc auf dem Rechner): `hostc2/shim.c` (Systemaufrufe ueber `int 0x80`, stdio-Teilmenge, `sbrk` auf einer nullgefuellten Halde, `str*`), `hostc2/include/stdio.h` (ersetzt `<stdio.h>`).
  int und Zeiger sind beide 32 Bit (die Quellen casten Zeiger nach int); im Gast ist int 16 Bit.
* Uebersetzung der Kopien in `work/host/src*`: `-std=gnu89 -fno-common -fno-toplevel-reorder -fno-zero-initialized-in-bss` (Reihenfolge der Globalen aus `c2.h` wie im Gast; die mit `= 0` initialisierten `xfl*` muessen in `.data` liegen, sonst ueberschreibt der bekannte Ueberlauf von `opsetup()` um einen Eintrag hinter `ophash` das Schalterwort `xfl` -- gemessen: ohne die Option wich c2x ohne Buchstaben in 16 von 71 Paaren vom Standard ab).
* Textaenderungen nur an den Kopien (Muster in `hostc2.bauen`): (1) `int conds[] {` -> `= {` und Zeichenketten als `(int)"..."`; (2) vier Stellen, an denen der Gast Adresse 0 liest (NULL-Zeiger; *Annahme*: dort steht kein JBR/JMP, kein `c`, Operandenlaenge wie ein Operand): `iterate()` (`nonlab(p->ref)` mit `ref == 0`; `rp->back`-Schleife), `retopt()` (kein `call csv` im Abschnitt vor dem ersten `E`), `dualop()` (Sprung mit Marke, `code == 0`: Ersatztext `"0"`, damit `ilen` 4 Byte fuer `jp` ergibt; `""` und `x`/`_x`/`#1` gleich gut, `@r1` schlecht: gemessen), `equstr()` (NULL-Text wie "").

## Nachweis (gemessen)
Paare: 71 mit `.s0` und `.s` unter `work/gegen` (ohne `sess_*`).
* Standard-c2 (Host) gegen ausgeliefertes c2 (Gast): **69 gleich, 2 verschieden** (`sh/fault`, `cpp/cpy`).
* `c2x`, `c2xas`, `c2xall`, `c2xed`, `c2xhz`, `c2xc1`, `c2xld`, `c2xcc`, `c2xc0`, `c2xcv`, `c2xcpp`, `c2xk` ohne Buchstaben gegen Host-Standard-c2: je **71 gleich, 0 verschieden**.
* `c2x -xmkwWs76andgoquv` und `c2xas -x...` (ohne `D`) auf `gegen/as/as_lex.s0` == `gegen/as/as_lex.sn` == `mutos8000/userspace/as/work/bau/neu_x.keep.as_lex.s` (byteweise); mit `D` weicht ab Byte 2486 ab (erwartet, `D` ist das Experiment).
* `inlist` (Schnipsel `scratchpad/il0/i.s`, `--noopt`): Host-c2x mit den `as`-Buchstaben liefert gegenueber `inlist` in `neu_x.keep.as_lex.s` dieselben Zeilen bis auf die Markennummern (L4/L5/L3 gegen L165/L166/L164).  Mit `D`: 22 statt 14 abweichende Zeilen im reinen Zeilenvergleich (nummerngebunden, nur als Richtung zu lesen).

## Bekannte Abweichungen
1. `sh/fault` (eine Stelle): Gast macht `djnz r13,L9003`, Host `dec r13,#1 ; jr ne`.  Ursache gemessen: F6, `addsob()` liest `p->refc` des DEC-Knotens (Host 0, Etikett 1 -> kein djnz); im Gast steht dort Restinhalt der Halde des vorigen Abschnitts.  Die Halde im Host hat andere Knotengroesse (24 statt 14 Byte) und andere Zeigerbreite, der Restinhalt ist nicht nachzubilden ohne ein 16-bit-Abbild der Halde.  Fuellung der Halde mit 0x55 statt 0 aendert an den 71 Ergebnissen nichts.
2. `cpp/cpy` (drei Stellen in der yacc-Tabelle): Gast schreibt `-%2(r13)` wo die Eingabe `@r13` hat, Host laesst `@r13`.  Ursache **nicht geklaert** (*Annahme*: ebenfalls Restinhalt/Zeigerbreite).
3. Alle NULL-Lesungen der Gastseite (Punkt Huelle (2)) sind *Annahmen*; sie stuetzen sich darauf, dass 69 von 71 Paaren stimmen.

## Naechster Schritt (damals)
Wurde in W7w Schritte 11-15 umgesetzt (`doc/userspace/wk_w7w.md`): `as` bytegleich.
