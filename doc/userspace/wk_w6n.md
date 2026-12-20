# W6n: c1 mit xcc bytegleich (Plan 52 Abschnitt 5c Punkt 1)

Stand 2026-12-07, Branch `us-wk-w6n`.  Vorgaenger: `wk_w6.md`, `wk_w10ao.md`.  Alles *gemessen* (Gast-Laeufe), soweit nicht als *Annahme* markiert.

## Ergebnis
`pipeline.py bau c1 --xcc --libc alt` ergibt **35758 von 35758 Byte gleich** (text 30176, data 5582, bss 1832) -- `vergleich c1 --ist neu_x`: BYTE-IDENTICAL.
c1 steht in `XCC_GLEICH` (53 von 55 Programmen; offen as, adb).  Die neun c2xc1-Programme (cmp icheck dcheck dd getty mkfs sh mt sync) sind nach den Aenderungen weiter bytegleich; `pytest -m "not gast"`: 225 gruen.

## Befunde
* **c1 wurde wie c2 selbst vom ausgelieferten c2 ohne jede Regel gebaut** (`wk_w10an.md`).  `C2_AUS["c1"]` = R1-R133; die Modellregeln R2/R7/R32/R62 machten c1 schlechter.
  R62 hat jetzt einen eigenen c2x-Buchstaben `2` (cmp, icheck, dcheck), `1` bleibt fuer die uebrigen Stellen der Gruppe c2xc1.
* **Die Blocklage kommt aus Quellformen, nicht aus dem c2** (wie bei c2, W10aq).  Gefunden mit Quellschnipseln im Gast (`cc -O -S`) gegen die Originalliste:
  `bitnum` (positive Bedingung, `return(-1)` am Ende), `bitop` (case-Reihenfolge AND ASAND OR ASOR), `getree` `case PROG` (`if (yf0==0) {...; break;} fptail(); break;`),
  `cbranch` (`if (type==CHAR && k>7) ; else {...}` -- der leere Zweig laesst den Rohtext `jle L1 ; jbr L2 ; L1:` entstehen, den `codemove` vor der Sprungumkehr verschiebt),
  `sort` (`register intch, t;`), `outfp` (vier Einzelwoerter `p->fvalue.intx[0..3]` statt EPA-Form).  `isn` startet mit 6000 (nicht 10000).
* **c1 hat sein eigenes `atof`** (57CE-5A3F, 626 B), nicht das Glied des ausgelieferten `libc.a`; `mutos8000/userspace/c1/atof.s` ist der Originaltext als Datenworte (*kein* Quelltext mit diesen Befehlen bekannt).
  Dazu 8 B BSS in einer eigenen `$SECTION BSS_B` im Modul (als Common `X ... A[%8 B]` landete es vor den anderen Commons -- gemessen, falsche Lage).
* **Zwei c2x-Stellen** (Gruppe c2xc1, Buchstabe `B`, `c26.c`): (1) `unoptim` (4970): der aeltere c1 erzeugt `ld r3,@r2 ; and r3,#%100` statt `bit @r2,#8` (nur c12 mit `-XB`);
  (2) `ftol` (2064): `xor r10,r10` steht hinter `ld r2,%4(FP)` (nur c10 mit `-XB`; vier Quellformen im Gast ergaben die Reihenfolge nicht -- *Ursache offen*, daher als c2x-Regel).
  c11/c13 werden mit schlichtem `cc -O` gebaut (`xcc_je_modul`).
* `USERSPACE_KEEPS=1` (neu in `uspace.lauf_viele`) behaelt die `.s` je Modul (`neu_x.keep.cNN.s`) fuer Befehlsvergleiche.  Vergleichswerkzeug je Funktion: `tools/userspace/fnvergleich.py` (nachtraeglich aus den Wegwerfskripten dieser Arbeit zusammengefasst).

## Offen
* `ftol`: Quellform unbekannt (c2x-Regel Nr. 14 in `c26.c` als Ersatz).
* `atof.s` bleibt Datenworte; as (W7) und adb sind die zwei uebrigen Programme.
