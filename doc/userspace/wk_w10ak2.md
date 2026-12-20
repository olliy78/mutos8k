# W10ak2: passwd mit `xcc` bytegleich (R4-Fenster in codemove); ed analysiert

Stand 2026-11-29.  Plan 52, W10.  Vorgaenger: `wk_w10ak.md`.  Branch `us-wk-w10ak2`.

**Ergebnis (gemessen): passwd mit `xcc` BYTE-IDENTICAL (9124/9124 B).  Die Ursache war nicht R38/`cmppass`, sondern die Blocklage
der Schleifenumkehr (`codemove`, ivloop).  ed bleibt abweichend (35 Bloecke, Muster anders, kein Schleifenlage-Befund mehr).
Stichprobe convert, od, tar, ld, cc, c0 mit `--xcc` weiter bytegleich; Regression ohne Schalter 65/65, `xpush` 62/65 (Rest c21, cpp, ed).**

## Ursache (gemessen am Bau, dann am Quelltext begruendet)
* `bau passwd --xcc` (W10ak-Stand) disassembliert: c2x verschiebt **alle drei** Bloecke der Kette `c>='a'&&c<='z'`, `'A'..'Z'`, `'0'..'9'`
  hinter ihre Kopfspruenge (`cp r0,#'0' ; jr ge L9006`, Block `L9006: ld r0 ; cp r0,#'9' ; jr gt ..`).  Das Original verschiebt nur die
  ersten beiden; die dritte Kette bleibt in Zeilenlage `ld r0,c ; cp r0,#'0' ; jr lt L ; cp r0,#'9' ; jr gt L` (r0 wird ohne neues
  `ld` weiterverwendet -- das war der in W10ak gemessene "R38"-Unterschied, nur ein Folgeeffekt der Blocklage).
* Mechanismus: `codemove()` (c20.c), Zweig `ivloop`, sucht ab dem Schleifenkopf hoechstens 15 Knoten weit den bedingten Sprung auf das
  Label hinter dem Blocksprung (`n = 16`).  Der Schleifentest hat 7 Knoten; die Kopfspruenge von Kette a und A kommen mit 10 bzw. 14
  Knoten hinein, der der dritten Kette mit 15 Knoten.  Der aeltere c2 hatte das `ld r0,MEM` jedes `cp MEM,#k` (R4) **von Anfang an**,
  jedes solche `cp` zaehlt also doppelt: 10, 14, 18 -> die dritte Kette liegt ausserhalb des Fensters.  c2x fuegt den Knoten erst in
  `rmove` ein, also nach den ersten `iterate`-Runden, in denen codemove schon alle drei Bloecke verschoben hat.  (Annahme: dass das
  Original-c2 den R4-Knoten schon beim Einlesen hat; gemessen ist nur, dass das Zaehlen das Original reproduziert.)
* Der Versuch aus W10ag ("R4-Knoten nicht mitzaehlen") ging in die falsche Richtung.

## Aenderungen
1. `c21.c` `x4cnt()` (nur `C2X`, nur mit Flag `c`/XR4): ein Wort-`cp MEM,#k` zaehlt als zwei Knoten; `c20.c` `codemove()` ruft sie im
   ivloop-Suchlauf (`#ifdef C2X`, ein Symbol zusaetzlich).  Ohne Flag `c` und ohne `C2X` unveraendert (`tokcheck` OK, kein-Flag-Lauf 65/65 SAME).
2. Hostmodell: `uspace.c2_r4fenster()` (aufgerufen aus `c2_emu_s`, wenn R4 aktiv) macht die Verschiebungen rueckgaengig, die der alte c2
   nicht macht (gleiche Zaehlung wie `x4cnt`) und nummeriert die Schleifenlabels `L90nn` um (jede zurueckgenommene Verschiebung verbraucht zwei Nummern).
   R69 (`jp eq L21`) prueft jetzt `jr L90nn` statt der festen Nummer `L9015`.
3. `c2gegen.py` `PROGRAMM_MODELLREGELN = {"passwd": {"R69"}}`: R69 gehoert zum `xpush`-Regelsatz von passwd (kein c2x-Buchstabe; c2x erzeugt das `jp`
   selbst ueber `toofar`).  `xpush passwd` ist damit EQUAL ohne `--extra R69`.

## Messung
Bild = Text + Daten + BSS aus dem a.out-Kopf, Byte (W10ak in Klammern).
| Variante | Text | Daten | BSS | Bild |
|---|---|---|---|---|
| c2x | 21056 | 2136 | 2268 | 25460 (25356) |
| c2xcv | 21994 | 2328 | 2268 | 26590 (26486) |
| c2xld | 21310 | 2364 | 2268 | 25942 (25838) |
| c2xcc | 21810 | 2204 | 2268 | 26282 (26178) |
| c2xc0 | 21074 | 2310 | 2268 | 25652 (25548) |
| c2xall | 22082 | 2606 | 2268 | 26956 (26852) |

+104 B je Variante.  c2xall baut weiterhin (kein `as`-Symboltabellenueberlauf durch das eine neue Symbol).

## Abnahme (gemessen)
* `bau X --xcc --libc alt` + `vergleich X --ist neu_x`: **passwd** 9124/9124, **convert** 4586/4586, **od** 5536/5536, **tar** 16984/16984,
  **ld** 10710/10710, **cc** 6520/6520, **c0** 26810/26810, alle BYTE-IDENTICAL (passwd: Text 7546, Daten 1578, BSS 3382, wie das Original).
* 65-Module-Lauf (c2xall, convert getrennt mit c2xcv): ohne Schalter **65/65 SAME**; `xpush --extra R3,R33,R39` (R69 jetzt fest fuer passwd)
  **62/65**: c21, cpp, ed.  Das Ziel "63/65" war nicht erreichbar: es standen schon in W10ak genau diese drei aus, passwd war dort nur mit
  `--extra R69` gleich.  Die drei sind jetzt: c21 (spaete `xorb`-Einfuegung), cpp und ed (Schleifenlage im *Modell*, s. u.).
* `tokcheck` OK; `pytest -q -m "not gast"`: 214 gruen, 1 rot (`test_bau_alle_kennt_genau_die_fertigen_disketten`, Umgebung: Worktree ohne `mutos8000/disks/gebaut`).

## ed (Befund, nicht behoben)
`bau ed --xcc --libc alt` (W10ak-c2x und c2x mit der Korrektur: identisch): Text 11178 statt 11222 B, 3167 von 3212 Befehlen gleich,
**35 Differenzbloecke** (`vergleich ed --ist neu_x`, `mutos8000/userspace/ed/work/bau/neu_x.bericht`).  Die Korrektur aendert an ed nichts:
Es ist **nicht** das passwd-Muster.  Die Schleifenlage (`jr L8`) stimmt im Bau mit dem Original (kein Block betrifft Sprung-/Labellage);
die `xpush`-Abweichung ed Zeile 141 liegt daher am Modell (`c2_ed_s`/R4-Fenster stimmt dort nicht), nicht an c2x.  Die 35 Bloecke sind:
* ca. 13x Registerkopie: Original `ld r2,r12 ; ld r3,r2`, c2x `ld r3,r12` (auch `ADD R2,R3` gegen `ADD R2,R5`, 01A8, 0674, 15B2, 18C2, 1D7A, 22F6),
* ca. 12x Original laedt aus dem Speicher (`LD R2,B+40E`, `LD R2,%FFF2(R14)`, `LD R11,%0004(R14)`), c2x nimmt ein Register,
* 3x Zeichen-/Schleifenindex (`OUT @R4,R0` gegen `SLA R4,#1 ; ADD R4,#B+1280`, 15EA, 1EE4), 1x `JR Z` gegen `JP Z` (064E),
  je 1x geloeschtes `TEST R2` (17B0) und `XORB RH2,RH2` (1BE8), 4x Adresse `#%2B96` gegen `#%2B6A` (Folge der 44 B Textdifferenz).
Das sind die zu W10ag genannten letterlosen ed-Regeln (Kopierweiterleitung, `--spezial`) und weitere Stellen ohne Regel; ihr Nachbau ist ein
eigener Schritt (Plan: je Regel Stelle messen, dann c2x-Gruppe `C2X_ED`).

## Budget
c2x-Baeue: 6 (c2x, c2xld, c2xcc, c2xc0, c2xcv, c2xall; je einmal).  65-Module-Lauf 1 (+ convert getrennt).  Einzellaeufe passwd 1 (c2gegen lauf).
xcc-Baeue: passwd 3 (zwei vor, einer nach der Korrektur), ed 2, convert/od/tar/ld/cc/c0 je 1.

## Offen
* ed: 35 Bloecke (oben), `C2X_ED`-Gruppe; Modell `c2_ed_s` an der Schleifenlage (xpush Zeile 141) pruefen.
* c21 (spaete `xorb`-Einfuegung), cpp (R101-R112) wie in W10ak.
* Annahme zu pruefen: ob weitere Programme mit Flag `c` ein Kettenfenster haben; im 65-Modul-`xpush` fiel keines auf.
