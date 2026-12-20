# W10aq: c2 mit `xcc` BYTEGLEICH (toofar, equop, addsob und findrand in c21.c)

Stand 2026-12-03.  Plan 52, W10, Schritt 5.  Vorgaenger: `wk_w10an.md`.  Branch `us-wk-w10aq`.

**Ergebnis (gemessen): `pipeline.py bau c2 --xcc --libc alt` ist BYTEGLEICH** zum ausgelieferten c2 (18960/18960 B, `vergleich c2 --ist neu_x`: `BYTE-IDENTICAL`;
`cmp` gegen `c2.orig`: 0 Unterschiede; 183 s).  `c2` steht jetzt in `XCC_GLEICH` (43 Programme).  Es sind nur Quellformen in `c21.c` geaendert, keine c2-Regel.

## Befunde je Funktion (Verfahren: Kleinmodule im Gast, cpp/c0/c1/c2 des ausgelieferten Systems, Mnemonikfolge gegen `c2.lst`)
Wichtigster Ansatz: nicht neue Regeln suchen, sondern den c1-Eingabetext so aendern, dass der ausgelieferte c2 (`xjump`/`codemove`) die Bloecke wie das Original legt.

1. **toofar (23E4)**: Schleife als `for (p = p->forw; p != 0 && p != p1; p = p->forw) len += ilen(p); return(len >= 254);` (Test im Schleifenkopf statt `for(;;)` mit `return` im Rumpf).
   Der gemeinsame Block `ldk r2,#1 ; jr` bleibt dann beim `return(1)` des `flag`-Zweiges, `cp r11,#254 ; jr ge` springt dorthin -- wie im Original.  Von 9 Formen gleich: nur diese (`t4`); die in W10an probierten `for(;;)`-Formen sind es nicht.
2. **equop (258C)**: das Original hat im Text **zwei hintereinanderstehende gleiche Pruefungen** `if (p1->op!=p2->op || p1->subop!=p2->subop) return(0);`.  Die Quelle in `c21.c` hat sie jetzt zweimal
   (Mnemonikfolge des Kleinmoduls `e7` gleich dem Original, 0 Unterschiedsbereiche; die vier Formen der W10an und sieben weitere ergeben den Doppelvergleich nicht).  *Annahme*: Herkunft der Doppelung im Original-Quelltext ungeklaert (V7 und System III haben eine Pruefung); gemessen ist nur, dass erst der doppelte Text den Code des Originals gibt.
3. **addsob (21BE)**: das Original legt den Sprungstumpf `jr L22FC` hinter den Block `case COM/INC/DEC/NEG` (nach dem `jr L2326`), die Tabelleneintraege der inneren `switch` zeigen direkt auf `L22FC`.
   Mit einem ausdruecklichen `goto com;` am Ende der inneren `switch` (Marke `com:` vor dem `if (equstr...)` des COM-Blocks) statt des Durchfallens liegt der Stumpf dort (Kleinmodul `a5`); die Formen `a1`-`a4`, `a6` (verbundene Bedingung, `p1 = p1->forw` getrennt, leere Anweisung, `break`, Zeigerkonstante) aendern nichts.
4. **findrand (2AF2)** -- *nicht im Auftrag genannt, aber offen*: W10an hat `jr`/`jp` im Mnemonikvergleich gleichgesetzt; die Bytevergleiche der Funktion zeigten, dass das gemeinsame `jp cret` im Bau hinter `return(j)` statt hinter `return(i)` lag (126 B anders).
   Quelle: `if (j > i && rsz[j] == rsz[i]) return(j); return(-1);` statt zweier `if ... return(-1)` (Kleinmodul `f4`).

## Aenderungen
* `mutos8000/userspace/c2/c21.c`: toofar, equop, addsob, findrand wie oben (Kommentare im Quelltext).
* `tools/userspace/pipeline.py`: `c2` in `XCC_GLEICH`; `tests/test_userspace_pipeline.py`: 43 statt 42.
* `tools/userspace/c2gegen.py` `C2_BASE_REV` = `516e7b1`, `mutos8000/userspace/c2/tokens.md5` neu (Standard-Tokenstrom von `c21.c` aendert sich; `c20.c` unveraendert `f52f21b0...`, `c21.c` jetzt `db0f37eb...`).
  Begruendung: der Normalbau (`bau c2` ohne c2x) und alle c2x-Varianten benutzen `c21.c`; der einfache Bau wird dadurch dem Original gleich, die Aenderungen sind verhaltensgleiche Umformungen (zweite Pruefung ist redundant, `goto` = Durchfallen, `&&` = zwei `if`).

## Abnahme
* `bau c2 --xcc --libc alt` + `vergleich c2 --ist neu_x`: **BYTE-IDENTICAL** (18960/18960 B, Text 16976, Daten 1984, BSS 3296; `cmp` gegen `c2.orig` 0 Unterschiede; 183 s).  Zwischenstand nach nur toofar+equop: Text 16976 gleich gross, 171 Bytes anders (addsob 1+42 B, findrand 126 B).
* `c2gegen.py tokcheck`: OK mit der neuen Basis `516e7b1` (`c20.c f52f21b0...`, `c21.c db0f37eb...`).
* Alle 11 c2x-Varianten (`c2x c2xld c2xcc c2xc0 c2xcv c2xed c2xcpp c2xc1 c2xk c2xhz c2xall`) aus der neuen `c21.c` neu gebaut (Bilder: c2x 23226, c2xhz 23562, c2xall 24722, c2xed 28068, c2xcpp 28490, c2xk 25854 B, die uebrigen siehe `ls`).
  **Vermerk Hauptsitzung:** mein Variantenbau-Skript hing bei `c2xall` (Gast-CPU `HALT`; `timeout 700` traf nur das Kindprogramm); die Hauptsitzung hat die Prozesse beendet und `c2xed`, `c2xcpp`, `c2xall`, `c2xk` mit `timeout -k 30 900` einzeln neu gebaut (alle ok, 03.12. 18:36-19:12).  Lehre: Gastlaeufe immer mit `timeout -k 30`.
* 65-Module-Lauf (`c2gegen lauf ... --kurz --auto --null --regeln <xcc.REGELN> --extra R3,R33,R39`; c2xall fuer die uebrigen, c2xcv convert, c2xed ed, c2xc1 cmp, c2xcpp cpp, c2xhz c2): **ohne Schalter 65/65 SAME** (gleich dem ausgelieferten c2);
  `xpush`: **63/65** gleich, abweichend wie in W10ao nur `cpp.cpp` (Zeile 259, Modellreihenfolge R102) und `ed.ed` (nur mit `--spezial` gleich; mit `--spezial` EQUAL).
  Das Programm c2 selbst: c1-Ausgabe frisch (c20 1419 s, c21 1460 s), der erste Lauf meldete `no-flag run DIFFERS` als Artefakt (Referenzdatei `/mnt/MOD.s0` fehlt ohne `--s0`); Wiederholung mit `--s0`: c20 und c21 `no-flag SAME`, `sn` = `s` IDENTICAL.
* `xccalle --nur echo,passwd,ed,ld,cc,c0,convert,tar,cpp`: **9 von 9 BYTE-IDENTICAL** (echo, passwd, ed, ld, cc, c0, convert, tar 16984, cpp 16366).
* `pytest -q -m "not gast"`: 222 gruen, 3 uebersprungen.

## Budget
Kleinmodul-Gastlaeufe 3 (16 Module toofar/equop; 4 Module equop; 14 Module addsob/findrand; je 48-170 s; Budget 15); `bau c2 --xcc` 2 (davon 1 mit den beiden ersten Aenderungen: Text gleich gross, Rest findrand/addsob; Endstand bytegleich);
c2x-Varianten einmal neu (11 Baeue, davon 4 durch die Hauptsitzung wiederholt wegen des Hangs); 65-Module-Lauf 1 (+ 1 Wiederholung des c2-Teilaufrufs mit `--s0`); `xccalle`-Stichprobe 1 (9 Programme); Fehlstart des 65-Module-Skripts (kaputte Ersetzung, sofort beendet, kein Ergebnis).

## Offen / naechster Schritt
* Herkunft des doppelten `op`/`subop`-Tests und des `goto`-artigen Aufbaus in `addsob` (vermutlich andere Quellform im Original; die jetzigen Formen sind nur durch Messung begruendet).
* Danach c1 (`C2_AUS` eigen, Plan 52 Abschnitt 5b) und `as`.
