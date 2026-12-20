# W10ao: c1 mit `xcc` -- R48 und R62 in `c2x` (Variante `c2xc1`); c1 bleibt NICHT bytegleich

Stand 2026-11-29.  Plan 52, W10.  Vorgaenger: `wk_w10an.md`, `wk_w10u.md` (Luecke c1: R48(1), R62(1)).  Branch `us-wk-w10ao`.

**Ergebnis (gemessen):**
* **`bau c1 --xcc --libc alt` ist nicht bytegleich** (Text 30106 gegen 30176 B Original; 7069 von 7970 Befehlen gleich, 86 Differenzbloecke).  Vorher (ohne R48/R62): 7065 gleich, 89 Bloecke.
  `c1` steht daher **nicht** in `XCC_GLEICH`.
* **Die Annahme des Auftrags (c1 fehlen nur R48 und R62) trifft nicht zu.**  `xccgap` zaehlt nur Regeln des *Hostmodells* ohne c2x-Buchstaben; es sagt nichts darueber, ob die c1-*Quelle* schon das Original ergibt.
  Die c1-Rekonstruktion (`wk_w6.md`, Teil 15: "7057/7970 Befehle, 90 Bloecke") ist noch in Arbeit: der gleiche Stand zeigt sich unveraendert im xcc-Bau (7065 vor, 7069 nach R48/R62).  Der Normalbau mit Hostmodell
  liegt auf demselben Niveau; die Reste sind Quell-/Layoutstellen, keine fehlenden Regeln (Abschnitt Reststellen).
* **R48 und R62 sind in c2x** (Buchstabe `1`, neue Variante `c2xc1`): beide Stellen sind im xcc-Bau weg (3 Bloecke weniger, 4 Befehle mehr gleich); `cmp` (R62) ist im Modellvergleich (`xpush`) gleich.

## Befund: die zwei Stellen (gemessen mit `c2_emu_s` auf `neu_s/*.s`, alle Regeln ausser R48/R62 aus)
* **R62** in `c11.c` (Hostzeile 2760): `pop r2,@SP ; L: ld r13,r3 ; ld r2,r13` -> `ld r2,r3 ; ld r13,r2 ; ld r2,r13`.  Der ausgelieferte c2 verwirft die tote Kopie `ld r2,r3` (Verbindungsstelle des `getc`-Makros), der aeltere c2 behielt sie (gleiche Stelle wie in `cmp`).
* **R48** in `c12.c` (Hostzeile 323): `ld -E(FP),r2 ; pop r0,@SP ; cp r2,r0 ; jr lt L ; ld r0,r2 ; cp r2,-10(FP)` -> `ld r0,-E(FP) ; cp r0,-10(FP)` (der aeltere c2 laedt die gerade gespeicherte Variable neu; `icheck` hat dieselbe Form).
Beide Regeln feuern im Modell je **genau einmal** in c1; sonst feuern sie nur in `cmp` (R62) und `icheck` (R48).

## Aenderungen
1. `mutos8000/userspace/c2/c20.c`, Block `#ifdef C2X_C1` (neue Gruppe, nur Variante `c2xc1`): Tabelle `xc1t` (zwei Fenster fuer die vorhandene Mustermaschine `xmt`/`xm`, wie `xcvt`) und `xc1pass()` als letzter Pass vor `output()`;
   Schalter `1` in `xparse` (Bit `XRC1` = 0x10 in `xfl3`, `c2.h`), Aufruf in `main`.  Wie `E`/`P` wird der Buchstabe in anderen Varianten **nicht** abgelehnt (kein `xdeny`), damit deren Quelltext/Binaer unveraendert bleibt.
   Kein Haldenzugriff ausser `copy()`/`xins()` (wie die uebrigen Gruppen).  Eigenes Modul war nicht noetig: `as` meldete **kein** `symbol table overflow` (c2xc1 ist kleiner als c2xcv).
2. `tools/userspace/c2gegen.py`: `VARIANTEN["c2xc1"] = (C2X, C2X_C1)`, `GRUPPENBUCHSTABEN["C2X_C1"] = "1"`, `FLAGBUCHSTABE` R48 = `1` (R62 teilt den Buchstaben), `PROGRAMM_VARIANTE` c1, cmp, icheck -> `c2xc1`.
3. `tools/userspace/pipeline.py`: `C2_NUR_C1 = {R48, R62}` und `C2_MIT_C1 = (c1, cmp, icheck)`: die beiden Regeln sind fuer alle anderen Programme aus (wie `C2_NUR_CV` u. a.); `tools/userspace/xcc.py`: `REGELN` + R48, R62.
4. Test `tests/test_c2x_varianten.py`: Marke `xc1pass()`, `KEIN_XDENY` + `C2X_C1`, Buchstabe `1` nur bei c1/cmp/icheck und nur mit Variante `c2xc1`.
Standard-c2 unveraendert (`c2gegen.py tokcheck` OK: `c20.c f52f21b0...`, `c21.c ae824f8b...`); die uebrigen Varianten sind token- und binaergleich (Quelle nur um ausgeschlossene `#ifdef C2X_C1`-Bloecke und ein `#define` in `c2.h` erweitert), deshalb **kein Neubau** der anderen Varianten.

## Messung
Bild = Text + Daten + BSS aus dem a.out-Kopf:
| Variante | Text | Daten | BSS | Bild |
|---|---|---|---|---|
| **c2xc1** (neu) | 21302 | 2266 | 2268 | **25836** (Grundvariante c2x 25460, +376 B; Datei 23584 B) |
| c2x, c2xld, c2xcc, c2xc0, c2xcv, c2xall, c2xed, c2xcpp, c2xhz | unveraendert | | | 25460 / 25942 / 26282 / 25652 / 26590 / 26956 / 30340 / 30770 / 25796 |

`bau c1 --xcc --libc alt` (Flags je c10-c12: `pmzkwWs73tr46andgoquv1`, c13 mit plain `cc -O`; 370 s):
| | Original | ohne R48/R62 | mit R48/R62 (`c2xc1`) |
|---|---|---|---|
| Text / Daten / BSS | 30176 / 5582 / 1832 | 30104 / 5582 / 1824 | 30106 / 5582 / 1824 |
| Befehle (eigener Code) | 7970 | 7220 (gleich 7065, ohne Modell 7040) | 7222 (gleich **7069**, ohne Modell 7044) |
| Differenzbloecke | | 89 | **86** |
| Bytes gleich an derselben Stelle | | 8506 | 8502 (Verschiebung der Befehle verschiebt die Gleichheit nicht zu Gunsten) |

## Reststellen (86 Bloecke; Art aus `neu_x.bericht` und `wk_w6.md` Teil 13/14, *Zuordnung teils Annahme*)
Je Art: 52 replace, 25 delete, 9 insert; 23 davon betreffen Datenadressen (`D+...`, `75B0`: Folge der **8 fehlenden BSS-Bytes** zwischen `s1` und dem BSS von `filbuf`, Herkunft ungeklaert, `wk_w6.md` Teil 13).
* **Blockplatzierung des aelteren c2** (`cexpr` 0B9E: `PUSH #D+36x ; JP`-Ketten, `cbranch` 2F6C: `JR`/`JP` und Blockfolge, `getree` 3416: Fehlerzweige) -- *Annahme*: Cross-Jump-/Blockstand des alteren c2 wie bei c2 (`wk_w10an.md`), nicht per Regel mit den vorhandenen Mustern beschreibbar; **zu klaeren**, ob c1 wie c2 mit einem c2 ohne einzelne Regeln gebaut wurde (C2_AUS["c1"] enthaelt schon R4, R5, R5T, R45).
* **`BIT`-Umsetzung fehlt im Original** (`unoptim` 494C `LD R3,@R2 ; AND R3,#%0100` statt `BIT @R2,#8`; 0186 `AND R3,#%0200` an drei Stellen): der alte c2 kennt die Umformung noch nicht -- eine c2x-Regel "kein BIT" waere moeglich (je Stelle 1), nicht Teil dieses Pakets.
* **Fremd-`atof`** (`getree` 390A: `CALL L` gegen `CALL _atof`), **Quelle** (`ispow2`/`pow2` schon angeglichen; weitere Funktionen 2228, 2CA6 (`INC R10 ; LD R9`: Registerzuteilung), 536C (long-Arithmetik) und die Funktionen mit `replace` ohne Adressbezug sind Quellabweichungen oder Registerzuteilung).
* **Gegenprobe "kein Modellregelwerk" (wie bei c2, `wk_w10an.md`; gemessen, ein Bau, `C2_AUS["c1"]` voruebergehend R1-R133, Rueckbau danach)**: alle vier Module mit plain `cc -O`: Text 30098, 7206 Befehle, **7057 gleich** (ohne Modell 7067), **86 Bloecke**, Bytes gleich am selben Ort 10307 (gegen 8502).
  Also **kein** eindeutiger Gewinn wie bei c2 (7057 < 7069 Befehle gleich, gleiche Blockzahl); die vier Regeln R4/R5/R5T/R45 in `C2_AUS` und die uebrigen Modellregeln sind fuer c1 also nicht einfach "alle falsch".  Mehr Bytes gleich bei weniger Befehlen gleich heisst: die Blocklage ist ohne Regeln naeher am Original, einzelne Befehlsformen nicht -- eine **Auswahl** der Regeln je c1-Modul waere der naechste Schritt (nicht gemessen).
Eine Aufteilung Stelle fuer Stelle (welche der 86 durch weitere c2x-Muster, welche durch Quelltext) wurde in diesem Paket **nicht** gemessen.

## Abnahme (gemessen)
* `c2gegen.py tokcheck`: OK.  `pytest -q -m "not gast"`: 220 gruen, 3 uebersprungen, 0 rot (`test_bau_alle_kennt_genau_die_fertigen_disketten` gruen: `mutos8000/disks/gebaut` kopiert).
* 65-Module-Lauf (`c2gegen lauf ... --kurz --s0 --auto --null`; c2xall fuer die uebrigen, c2xcv fuer convert, c2xed fuer ed, c2xc1 fuer cmp, c2xcpp fuer cpp; 46 min): **ohne Schalter 65/65 SAME** (gleich dem ausgelieferten c2); `xpush`: **63/65** gleich, abweichend wie in W10am2 nur `cpp.cpp` (Zeile 259, Modellreihenfolge R102) und `ed.ed` (nur mit `--spezial` gleich); `cmp` (R62, `c2xc1`) EQUAL.
  Der erste Lauf mit c2xall fuer cpp zeigte 62/65 (`cpy`): Fehlbedienung (cpp braucht c2xcpp, wie in W10am2); mit c2xcpp wiederholt = 63/65.
* **`lauf c1` (c2xc1 gegen Modell auf c1) nicht abgeschlossen**: der Gastlauf `c10.c` (cpp+c0+c1 von Hand) lief nach 20 min noch, abgebrochen.  Die c1-Wirkung von R48/R62 ist stattdessen am echten xcc-Bau belegt (beide Bloecke weg, +4 Befehle gleich).
* Stichprobe `pipeline.py xccalle --nur echo,passwd,ed,ld,cc,c0,convert,tar,cpp`: **9 von 9 BYTE-IDENTICAL** (echo 2152, passwd 9124, ed 11456, ld 10710, cc 6520, c0 26810, convert 4586, tar 16984, cpp 16366; 18 min).

## Budget
c2x-Baeue 1 (`c2xc1`, 297 s); `bau c1 --xcc` 3 (Ausgang, Endstand, Gegenprobe ohne Regeln; je ~6-7 min + `vergleich`); 65-Module-Lauf 1 (+ `lauf cpp` 1 mit c2xcpp, `lauf c1` abgebrochen); `xccalle`-Stichprobe 1.

## Offen
* **c1 bytegleich**: braucht die Quellrekonstruktion von `c10.c`-`c13.c` (W6, 86 Bloecke) bzw. eine Klaerung des Bauzustands des Originals (aelterer c2 mit eigenem Regelstand, wie bei c2 selbst); mit weiteren c2x-Regeln allein ist es nicht erreichbar.
* Kandidat fuer ein naechstes Paket: die Luecke zu den c2x-Bloecken vom Typ Blockplatzierung messen (Mnemonikvergleich wie `wk_w10an.md`: Original gegen plain `cc -O` ohne jede Regel -- bei c2 verbesserte genau das den Stand deutlich, c1 ist ungeprueft).
* `lauf c1` (xpush fuer c1) nachholen, sobald die c1-Gastlaeufe kuerzer sind.
