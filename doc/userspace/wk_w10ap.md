# W10ap: Kernelregeln K1-K6 als c2x-Gruppe `C2X_K` (Buchstabe `K`, Variante `c2xk`)

Stand 2026-12-02.  Plan 52, W10.  Vorgaenger: `wk_w10ao.md`, `wk_w10al2.md`; Kernelmodell: `doc/plan/43_c_nachbau.md` Abschnitt 15.  Branch `us-wk-w10ap`.

**Ergebnis (gemessen):** Die sieben Kernelmodule mit Modellregeln (malloc, sys1, tty2, rdwri, alloc, subr, lp; 12 Funktionen) bauen im Gast mit `xcc -O -XK` und `c2xk`
**ohne Host-Patch**: das erzeugte `.s` ist fuer alle sieben Module **textgleich** zur Ausgabe des Hostmodells `c2_modell.anwenden` (auf das `.s` des ausgelieferten c2),
und die Objekte sind gegen `mutos_1216` (`vergleich.py`) **bytegleich: malloc 2/2, sys1 8/8, tty2 20/20, rdwri 5/5, alloc 7/7, subr 7/7, lp 8/8** -- darunter alle 12 Regelfunktionen.

## Pruefkriterium (Schritt 1, gelesen und gemessen)
* Heutiger Kernelbau: `gesamtbau.py --uebersetzen --c2modell --stufe 1 --boot` = Gast `cc -O -S`/`-c` aller Module, dann `c2_modell.objekte_ersetzen` (Host schreibt die `.s` der 7 Module um, Gast-`as -u`, Objekte ersetzt),
  Ergebnis laut Plan 43 Abschnitt 15: 230/230 Funktionen, Gesamtkernel BYTEGLEICH 36352 B.  Ohne Modell 218/230.  **Pruefkriterium daher: bytegleich zum Original `mutos_1216`**, und (Zwischenstufe) `.s` gleich Modellausgabe.
* Regeln und Stellen (`RULES`/`MODULE` in `tools/kernel/c2_modell.py`): K1 mfree, malloc, exece, ttyretype, ttread, ttioccomm; K2 malloc, readi; K3 alloc, ialloc, bmap (3); K4 lpintr; K5 ttioccomm (2); K6 ttyinput.
  Summe **17** Stellen (nicht 19 wie im Plan-43-Text, der sich verzaehlt; gemessen im Test).
* K6 bildet einen **Fehler des Originals** nach (`doc/herkunft/tty2.md`: `t_xstate ^= XPAGE` ohne Laden von r2).  Die Regel ist so nachgebildet und im Code kommentiert; ein Kernel mit `-xK` hat den Fehler des Originals, ein Kernel ohne `-xK` nicht.
* Herkunft: Die Regeln sind Modell eines aelteren c2; Quelle-Vergleich V7/System III betrifft den Kernel-C-Text (nicht diese Regeln) und wurde hier nicht neu untersucht (*keine neue Herkunftsaussage*).

## Aenderungen
1. `mutos8000/userspace/c2/c2x_k/c25.c` (neu, **eigenes Modul**, wie c22/c23/c24; nur Variante `c2xk`): `xkpass()` mit `xk1`..`xk6` knotenweise.  Bindung an die zwoelf Funktionen: der Pass erkennt die Funktion am Kommentarknoten `~~name:`.
   c2 uebergibt eine Einheit am Ende des *naechsten* `E`; der Kommentar der laufenden Funktion steht am Ende der vorigen Einheit.  Deshalb merkt `xkpass` die Regelbits aus den letzten Knoten der Einheit (`xkmask`) fuer die naechste Einheit.
   Je Funktion nur die Regeln des Modells, je Regel genau die Muster des Modells (K4 einmal je Funktion, K5 einmal).
2. `c20.c`: Buchstabe `K` in `xparse` (Bit `XRK` = 0x20 in `xfl3`, `c2.h`), Aufruf `xkpass()` vor `xedpass()`; alles unter `#ifdef C2X_K`.  Kein `xdeny` fuer `K` in den anderen Varianten (wie E/P/1).
3. `tools/userspace/c2gegen.py`: `VARIANTEN["c2xk"]`, `GRUPPENBUCHSTABEN["C2X_K"]="K"`, `var()` kopiert `c2x_k/c25.c`.  Kein Programm bekommt `K` (`tests/test_c2x_varianten.py` angepasst).
4. `tools/kernel/gast_lauf.sh`: Umgebung `XCC_BIN`, `C2X_BIN`, `XCC_FLAGS` (Standard `K`) installiert xcc + c2x auf einer Kopie der usr-Diskette (`tools/kernel/xcc_installieren.py`, nutzt `uspace.xcc_usr`) und ruft `xcc -O -XK` statt `cc -O`.
   `tools/kernel/gesamtbau.py --xcc` setzt diese Umgebung (ersetzt `--c2modell`).  Der heutige Weg (`--c2modell`) ist unveraendert.
5. Tests: `tests/test_c2x_k.py` + `tests/c2x_k_harness.c`: der echte C-Text von `xkpass` (gcc, Knotenliste, einheitenweise wie c2) ueber die `.s` der 7 Module (`tests/data/kernel_c2s/*O.s`, `cc -O -S` im Gast) == `c2_modell.anwenden`, 17 Stellen; zweiter Test: ohne die zwoelf Funktionsnamen aendert der Pass nichts.

## Messung
Bild = Text + Daten + BSS (a.out-Kopf): **c2xk 23462 + 2364 + 2268 = 28094 B** (Datei 25842 B); Grundvariante c2x 25460, c2xed 30340 (Datei 28040).  c2xk +2634 B ueber der Grundvariante.
`as` meldete **kein** `symbol table overflow` (eigenes Modul c25.c genuegt).  Bau 1347 s.
Gastlauf Kernelmodule: plain `cc -O -S/-c` der 7 Module (Referenz) und `xcc -O -XK -S/-c` (je ein Lauf); `err_*` leer.

## Abnahme
* `c2gegen.py tokcheck` OK.  Die sieben anderen Varianten (c2x, c2xall-Gruppen, CV, ED, C1, CPP, HZ): `cpp -P`-Tokenstrom von `c20.c`/`c21.c` gegen HEAD **gleich** (14 Vergleiche) -> gleiche Binaries wie in W10ao, **kein Neubau, kein 65-Module-Lauf, keine xccalle-Stichprobe** noetig (Budget nicht verbraucht; *Schluss aus Tokengleichheit, nicht neu gemessen*).
* `pytest -q -m "not gast"`: 222 gruen, 3 uebersprungen.
* Kernel-Rundlauf: der Weg `--c2modell` ist unveraendert; der Ganzkernelbau mit `--xcc` (alle 27 Module mit `xcc -XK`) wurde **nicht** gefahren (Budget; die uebrigen 20 Module haben keine Regelfunktion, `-xK` fasst sie nicht an, aber c2x ohne Schalter ist fuer Kernelmodule nur fuer die 7 gemessen).

## Budget
c2x-Bau 1 (c2xk, kein Fehlschlag), Kernelgastlaeufe 2 (Referenz plain, xcc), keine Userspace-Laeufe.

## Offen
* Ganzkernelbau `gesamtbau.py --uebersetzen --xcc --stufe 1 --boot` (230/230 und Boot) -- Option vorhanden, nicht gelaufen.
* Die 20 Module ohne Regelfunktion mit c2x ohne Regel gegen den ausgelieferten c2 pruefen (sollte gleich sein, nicht gemessen).
* `c2xk_c2.bin` liegt (ignoriert) in `mutos8000/userspace/c2/work/bau/`; nach dem Merge ins Hauptverzeichnis kopieren.

## Nachtrag Hauptsitzung (2026-12-02, gemessen): Ganzkernelbau mit xcc
`timeout 7200 python3 -I tools/kernel/gesamtbau.py --arbeit <scratch>/kxcc --uebersetzen --xcc --stufe 1 --boot`: alle C-Module in sechs
Gastlaeufen mit `xcc -O -XK -c` (29 verschiedene `xcc`-Aufrufe in `g1..g6.log`), kein Host-Patch.  Ergebnis: **230 von 230 C-Funktionen,
Text 34650 / Daten 1638 B wie das Original, Kernel Gesamt BYTEGLEICH (0 Byte ungleich)**; Boot + Arbeitstests (date, cat, cc, cc -O, ps, /dev/lp) ok.
Damit gilt auch fuer die 20 Module ohne Regelfunktion: c2x mit `-xK` = ausgelieferter Kernel-c2.
