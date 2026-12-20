# W10an: das Programm c2 selbst mit `xcc` (Teilergebnis: alle c2-Regeln aus, adrlen wie Original, 3 Funktionen offen)

Stand 2026-11-29.  Plan 52, W10, Schritt 5.  Vorgaenger: `wk_w10am2.md` (cpp bytegleich, Variante `c2xhz`).  Branch `us-wk-w10an`.

**Ergebnis (gemessen): `bau c2 --xcc --libc alt` ist noch NICHT bytegleich** (18964 B gegen 18960 B Original; Text 16964 gegen 16976 B).
Der Bau ist aber deutlich naeher am Original als der Ausgang (Text 16956, 28 Bloecke; `c2` steht daher nicht in `XCC_GLEICH`):
* **Hauptbefund: fuer das Programm c2 muss man KEINE Regel anwenden.**  Die c2-Quelle (`c20.c`+`c21.c`) durch den ausgelieferten c2 (`cc -O`, kein c2x-Schalter) ergibt
  fast genau den Code des Originals; jede Hostregel (R1, R2, R3, R4, R10, R32 ...) machte es schlechter.  `C2_AUS["c2"]` ist deshalb jetzt der ganze Regelsatz
  (R1-R133).  Damit baut `bau c2 --xcc` jedes Modul mit dem einfachen `cc -O` (`xcc per module: plain cc -O for c20.c c21.c`); die Variante `c2xhz` und `hzins()` werden
  fuer c2 nicht mehr gebraucht (sie stehen noch in `PROGRAMM_VARIANTE`, ohne Wirkung).
* Eine Quellkorrektur: `adrlen` (c21.c) in einer Bedingung statt dreier `if` -> Funktion `2510` ist jetzt befehlsgleich.
* Offen sind **drei Funktionen** des Moduls c21: `addsob` (Sprungstumpf), `toofar` (+2 B, Polaritaet des Rueckgabeblocks), `equop` (-14 B, das Original vergleicht `op`/`subop` zweimal).

## Ausgangslage (gemessen)
`bau c2 --xcc --libc alt` mit `c2xhz` (alter Stand, Flags `pcmzkwWs3t46andgoquv` fuer c20 und c21; 194 s):

| | Original | Bau vorher |
|---|---|---|
| Datei / Text / Daten / BSS | 18960 / 16976 / 1984 / 3296 | 18956 / 16956 / 1984 / 3296 |
| Befehle (eigener Code) | 4717 | 4644, passend 4609, **28 Bloecke** (`vergleich`, mit `c2_kanon`) |
| Bytes gleich an derselben Stelle | | 3593 |

`neu_x.bin` war **byteidentisch zum alten `neu_c2.bin`** (Hostmodell, `--c2emu`): der xcc-Weg tut dasselbe wie das Modell.  Die Modelllage ist also die Ausgangslage;
`xccgap` meldet fuer c2 keine Luecke (`c2 multi(2) ready`) -- die Regeln waren vorhanden, aber fuer dieses Programm falsch gewaehlt.
Module: c20 hat nach dem Umstellen keinen Unterschied mehr; alle Reste liegen in c21 (Funktionen ab 21BE).

## Messweg
`vergleich` zaehlt Bloecke nach `c2_kanon` (haelt Modellunterschiede heraus) und zeigt an der Abbildung des Hostmodells vorbei; fuer die Analyse wurde deshalb die **Mnemonikfolge**
der Befehlsfolge des Originals (`mutos8000/userspace/c2/c2.lst`, eigener Code ab 0030) mit der Ausgabe des c2 (`c2gegen lauf c2 --c2x BIN`: `c20.s`/`c21.s` = ausgelieferter c2, `.sn` = c2x mit Flags)
verglichen (`difflib`, `jr`/`jp` gleichgesetzt, `ldk` = `ld`, `@SP`-Ziele getrennt) -- die Gegenprobe aus `wk_w10am2.md` ohne Bau, 1-2 min je Lauf.  Die Hostwerkzeuge dafuer sind Wegwerfskripte
(nicht im Repository); die Zahlen unten sind mit ihnen gemessen.

Mnemonikvergleich Original gegen ...  (Anzahl Unterschiedsbereiche):
| c2-Ausgabe | Bereiche |
|---|---|
| alle Regeln des Modells (Stand W10am2) | 56 |
| ohne R4 | 48 |
| ohne R2 und R4 | 42 |
| **ausgelieferter c2 pur (kein Schalter)** | **12** |

## Muster (gemessen, c2xhz mit allen Flags gegen Original)
| Muster | Stellen | Befund | Zuordnung |
|---|---|---|---|
| `inc SP,#k ; push x` bleibt in c2xhz ungemischt (Flag `p` = R1) | 17-21 | das Original verschmilzt zu `inc SP,#k-2 ; ld @SP,x` (wie der ausgelieferte c2) | R1 fuer c2 aus |
| `xorb rhN,rhN` vor `ldb @rN,rlN` (R2 loescht) | 16-17 | das Original behaelt das `xorb` (wie bei cpp) | R2 fuer c2 aus |
| `ld r0,%4(FP) ; cp r0,#k` (R4) | 8 | das Original hat `cp %4(R14),#k` | R4 aus |
| `xorb` eingefuegt hinter `jr cc` (R3/R10/R32, `hzins` der Variante `c2xhz`) | 3 (22BA, 25B6, 3196) | das Original hat sie nicht | R3/R10/R32 aus |
| Blocklage in 3 Funktionen von c21 | 12 Bereiche, siehe unten | auch der ausgelieferte c2 liefert aus der Quelle eine andere Lage | Quellform / alter c2 (ungeklaert) |

## Aenderungen
1. **`pipeline.py` `C2_AUS["c2"]` = R1-R133** (alle aus).  Kommentar dort; `vergleich`: Text 16966 B, Bytes gleich 9159 (vorher 3593), Bloecke 34 (die Zahl ist nach `c2_kanon` nicht vergleichbar mit der alten).
2. **`c21.c` `adrlen`**: `if (*s == 'r' || *s == 'f' || (*s == 'S' && s[1] == 'P')) return(0);` statt zweier `if`.
   Grund: das Original prueft `*s` gegen `'r'`, `'f'`, `'S'` ohne Neuladen und behaelt das *erste* `xor r2,r2 ; jr` der Nullrueckgaben (`L251C`); der ausgelieferte c2 behaelt bei getrennten `if` das *letzte*.
   Von 7 Quellformen (`/tmp`-Kleinmodul im Gast durch cpp/c0/c1/c2) ergeben genau zwei (`||`-Kette mit eingebettetem `S && P`, mit/ohne Klammer) Befehlsgleichheit; die anderen 5 behalten 3-5 Unterschiede.
   `Not V7`-Funktion (V7 und System III haben dieselbe PDP-11-Fassung `*s=='r' ... '(' && s[1]=='r' ... '-' '('`, `diff` leer; die Z8000-Fassung ist rekonstruiert), Herkunft: **rekonstruiert** aus dem MUTOS-Binary, Kommentar im Quelltext.
   Standard-Tokenstrom von `c21.c` aendert sich: `tokcheck` neu (`C2_BASE_REV` auf den Commit `052fef1` gesetzt, `tokens.md5` aus ihm abgeleitet).  Begruendung: der Normalbau (`bau c2 --c2emu`, jetzt = einfacher Bau) wird nicht schlechter, sondern besser (siehe Abnahme).
3. `c2xhz` neu gebaut (Quelle gleich, adrlen-Aenderung).  Die uebrigen Varianten (`c2x c2xld c2xcc c2xc0 c2xcv c2xall c2xed c2xcpp`) wurden **nicht** neu gebaut: die Aenderung an `adrlen` ist ein reiner Umbau
   derselben Bedingung (Wahrheitstafel gleich, keine Nebenwirkung), die Ausgabe der Varianten bleibt gleich (65-Module-Lauf unten).  *Annahme*: voller `xccalle` waere nur noetig, wenn sich das Verhalten einer Grundvariante aenderte.

## Offene Funktionen (gemessen: Mnemonikvergleich und Funktionsgroessen)
Funktionsgroessen gegen das Original (nach der Aenderung): nur zwei weichen ab -- `23E4 toofar` 108 B (Original 106) und `258C equop` 100 B (Original 114); `21BE addsob` ist gleich gross, aber eine Sprungstelle liegt anders.
Alle uebrigen 50 Funktionen des eigenen Codes sind gleich gross, Befehlsfolge laut Mnemonikvergleich gleich (ausser den vom `vergleich` fehlgelesenen Sprungtabellen -- Zeilen `DW`/`AND R11,%5E08(R3)` im Bau sind das Disassembler-Artefakt von Wort-Tabellen).
1. **toofar** (Z8000-Eigenbau, `toofar(ap, flag)`; V7/System III: `toofar(p)` mit `len < 128`): das Original legt `return(1)` des `flag`-Zweiges vor den Ausgangsblock und springt aus `cp r11,#254 ; jr ge` dorthin
   (`JR GE,L2418 ; XOR R2,R2 ; JP cret`); der ausgelieferte c2 macht aus derselben Quelle `jr lt L ; ldk r2,#1` (Rueckgabeblock am Ende).  Sechs Quellformen (`if (len >= 254) return(1); return(0)` in/nach der Schleife, Ternaer, `break`+`return`, `if (len < 254) return(0); return(1)` in/nach der Schleife)
   liefern keine Befehlsgleichheit (2-3 Bereiche); der Ternaer ergibt die richtige Polaritaet, aber die Ausgangsblocklage nach der Schleife.
2. **equop** (V7 und System III gleich, unsere Quelle gleich V7): das Original hat **zwei** aufeinanderfolgende Vergleiche `LDB RL0,@R10 ; CPB RL0,@R13 ; JR NZ ; LDB RL0,1(R10) ; CPB RL0,1(R13) ; JR NZ` (258C und 25C2, 14 B mehr als unser Bau); das erste endet in `JR Z,L25C2`.
   Der ausgelieferte c2 aus V7-Text erzeugt nur einen.  Vier Quellformen (getrennte `if` fuer `op`/`subop`, `for(;;)`-Schleife, `cp1==0`-Zweig als `return(cp1==cp2)` oder verschachtelt) bringen die zweite Pruefung nicht hervor.
   Der Unterschied ist damit **ungeklaert**; er ist keine Blocklage, sondern Code im Original, den V7 nicht ergibt (*Annahme*: andere Quelle oder doppelte Auswertung durch den alten c0/c1, der c2 baute).
3. **addsob** (`21BE`): die innere `switch(p1->subop)`-Sprungtabelle (`JNE/JGT/JHI ... JGE/JLT/JLO/default`) hat im Original einen Stumpf `JR L22FC` hinter `JR L2326` (`2324`); der Bau legt den Stumpf an den Blockanfang.
   Vier Quellformen (ohne `default`, `default: break;`, ohne `case JGE/JLT/JLO`, ohne `if (p == 0) return;`) aendern daran nichts.
4. Aus `vergleich` sichtbar, aber **kein** Unterschied im Code: Zeilen `AND R13,%5E08(R3)` bei 08FE/2760/2A12 (Wort-Tabellen im gebauten Abbild, Disassembler `karte` fuer das gebaute Abbild kennt sie nicht); sie verschwinden mit `--karte-extra-beide` nicht, weil die Lage verschoben ist.

## Versuche, die nichts brachten (gemessen, im Bericht festgehalten, nicht im Code)
* Laufzeitschalter in `iterate`/`codemove` (c2xhz-Zusatz, Buchstaben `X` = kein `xjump`, `Y` = kein Blockverschieben, `Z` = keine Schleifenumkehr): je Buchstabe allein, ohne weitere Schalter, gegen 12 Bereiche des reinen c2: `X` 32, `Y` 88, `Z` 122 Bereiche -- alle schlechter.  Wieder entfernt (Quelle `git checkout`).
  Schluss: der ausgelieferte c2 arbeitet an allen anderen Funktionen wie der alte c2; die drei Reste sind Quell-/Compilerstand-Unterschiede, keine allgemeine Reihenfolge der Durchlaeufe.

## Abnahme (gemessen)
* `bau c2 --xcc --libc alt` + `vergleich c2 --ist neu_x`: **nicht bytegleich**, 18964 B (Original 18960), Text 16964 (16976), Bytes an gleicher Stelle 9462 (vorher 3593; durch die Verschiebung der Daten um 12 B nur grobe Zahl), Funktionsgroessen bis auf toofar/equop gleich; 3 Bauten (Ausgang 194 s, C2_AUS 190 s, adrlen 183 s).
* `c2xhz`: Bild 25802 B (Text 21398, Daten 2136, BSS 2268; vorher 25796, +6).  Grundvariante `c2x` unveraendert 25460 B (nicht neu gebaut).
* 65-Module-Lauf (Kommando wie `wk_w10am2.md`, 5 Teilaufrufe, **Binaries c2xall/c2xcv/c2xed/c2xcpp aus W10am2, c2 mit dem neuen c2xhz**, Module des Programms c2 mit frisch erzeugter c1-Ausgabe ohne `--s0`): **ohne Schalter 65/65 SAME** (gleich dem ausgelieferten c2; 59 Module mit `c2xall`, convert/ed/cpp je mit der eigenen Variante, c20/c21 mit `c2xhz`); `xpush`: **63/65** gleich (Rest wie in W10am2: `cpp.cpp`, Zeile 259, Schleifenlage R102; `ed.ed` nur mit `--spezial`).
  Nebenbefund: der erste c2-Teilaufruf **ohne `--s0`** brauchte 1383 s allein fuer c20 (c1 auf `c20.c`) und lief in das Zeitlimit; seine `.sn`-Dateien waren Reste der Schalterversuche (`X/Y/Z`) und taeuschten `c21 DIFFERS` vor.  Wiederholt mit `--s0` (c1-Ausgabe aus dem ersten Lauf): c20 und c21 `no-flag SAME`, `xpush` EQUAL.
* `c2gegen.py tokcheck`: OK (`c20.c f52f21b0...`, `c21.c ae824f8b...` neu).
* `pytest -q -m "not gast"`: 217 gruen, 1 rot (`test_bau_alle_kennt_genau_die_fertigen_disketten`: Worktree ohne `mutos8000/disks/gebaut`, Umgebung), 4 uebersprungen.
* `xccalle --nur echo,passwd,ed,ld,cc,c0,convert,tar,cpp`: **9 von 9 BYTE-IDENTICAL** (echo, passwd 9124, ed 11456, ld 10710, cc 6520, c0 26810, convert 4586, tar 16984, cpp 16366); die c2x-Binaries dieser Programme sind die aus W10am2 (siehe oben).  Voller `xccalle` nicht wiederholt (keine Grundvariante im Verhalten geaendert, nur Quellumbau).

## Budget
c2x-Baeue 2 (c2xhz mit den Experimentschaltern, c2xhz endgueltig); `c2 --xcc` 3 (plus 1 Fehlstart durch ein verdoppeltes `neu_s`-Verzeichnis beim Kopieren, kein Gastlauf); 65-Module-Lauf 1 (plus Wiederholung des c2-Teilaufrufs mit `--s0`); `c2gegen lauf c2` 6 (Flags ohne R4, ohne R2/R4, `X`, `Y`, `Z`);
Kleinmodule im Gast 3 (adrlen/toofar/equop-Varianten, dann addsob-Varianten) (je ca. 40 s); Stichprobe `xccalle` 1.

## Offen / naechster Schritt
* `equop`-Doppelvergleich: ein Wort-fuer-Wort-Vergleich der Funktion 258C mit einer Quellform aus dem c1-Ausgangstext des alten Compilers waere der naechste Versuch (Annahme: Quellform `if (p1->op==p2->op && p1->subop==p2->subop) { ... }` mit Mehrfachauswertung); auch eine Quelle aus WEGA (`original/wega` enthaelt kein c2).
* `toofar`: Quellform mit `goto`/gemeinsamem Rueckgabeblock ausprobieren; die drei Funktionen zusammen sind noch 12 B Text.
* Sobald diese drei gleich sind: `c2` nach `XCC_GLEICH` (43 Programme), danach c1 (`c1` hat eigenes `C2_AUS`, Plan 52 Abschnitt 5b) und `as` (S, 1751 Befehle).
