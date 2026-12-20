# W7w: `as` mit xcc bytegleich (Plan 52 Abschnitt 5c Punkt 2)

Stand 2026-12-09, Branch `us-wk-w7w` (von `us-wk-w7v`, nicht gemergt).  Vorgaenger `wk_w7v.md`.  Alles *gemessen*, soweit nicht als *Annahme* markiert.

**Ergebnis: `bau as --xcc --libc alt` ist BYTEGLEICH (35798 von 35798 B; text 22092, data 13706, bss 17744), `--check as` OK, `as` in
`XCC_GLEICH` (54 Programme; offen nur `adb`).**  Der Weg in 15 Schritten:
| Schritte | Inhalt |
|---|---|
| 1-4 | `encode` ist unoptimierte c1-Ausgabe (eigenes `noopt`-Modul); Modulgrenzen aus der Datenlage; `exprdo`, `secdir`, `yylex`; c2-Regeln fuer as aus (`C2_AUS`) |
| 5-8 | Quellformen ab 13C8/2DCC; `tabmsg` (448A, nie aufgerufen) = die fehlenden 26 B Daten; `as_hash.c` optimiert; BSS: ld legt Commons nach erster Begegnung, dann das `.bss` jedes Moduls (BSS-Block nach `as_y.c`, `static` Puffer D0F0/D0FA) |
| 9-11 | c2-Analyse; Variante `c2xas` (Buchstabe `D`); **c2 auf dem Host** (`doc/werkzeugkette/hostc2.md`); Hypothesen zu `codemove()`/ivloop verworfen |
| 12-14 | `inlist`, `iniput`, `cmp8`, `input`, `secsel`, `stpush`, `inibyte`, `opclass`, `labsym` als Quellformen; `fnvergleich.py fdiff` |
| 13 | c2xas-Regeln `D` fuer `yylex`, `cpool` (Blocklage) und `mkpair` (`and r3,#%FFFF`), eng an die Stellen gebunden |
| 15 | `as_dir.c` war zwei Module (neu `as_ini.c`), `zl0`, `stderr` in `as_y.c`, Format in `as_code.c`, `kwlook`, `symdump` (goto-Form) -- bytegleich |

Lehren: `sizes` vergleicht nur Laengen -- gleich lange Abweichungen zeigt erst `fdiff` (Schritt 13 hatte "Rest nur Daten" behauptet, falsch);
Berichte von Agenten mit `fdiff`/Bytevergleich nachpruefen.  c1 legt String-Literale ans Modulende und Sprungtabellen an ihre Stelle: die
Datenlage verraet Modulgrenzen.  Ein `return`/`goto` vor einer Marke entscheidet, welchen Block c2s `codemove()` verschiebt.


## Befund: `encode` ist im Original nicht optimiert
* Original 1C0C..2DAC: ein einziges `JR` -- und das liegt schon in `setcon` (2DBC).  `encode` beginnt mit `JP L2DA4` (Prolog am Funktionsende),
  hat Sprung-auf-Sprung (`JP L1F22` / `L1F22: JP L29DA`), keine zusammengelegten Schwaenze: das ist reine c1-Ausgabe.  `setcon` dahinter ist optimiert.
* *Annahme* zur Ursache: der ausgelieferte c2 lief an `encode` aus dem Speicher ("C Optimizer: out of space", exit 1; schon unsere Rekonstruktion braucht
  mit c2 61K, `mutos8000/userspace/c2/c20.c`), und `cc` nahm dann die unoptimierte Ausgabe (`mutos8000/userspace/cc/cc.c`: `callsys(pass2)` fehlgeschlagen -> `assource = tmp5`).
  Da das fuer ein ganzes Modul gilt, steht `encode` allein in seinem Modul.
* Umsetzung: `as_code.c` enthaelt nur noch `cwp/rwp/cws/rws` und `encode` und traegt in `link.txt` die Marke `noopt`; `setcon` .. `fatal` stehen in
  der neuen Datei `as_emit.c` (normal mit `-O`/xcc).  Der c2x-Schalter `S` (W10z, nur fuer `as_code`) wird damit fuer `as` nicht mehr gebraucht; er bleibt drin.

## Quellformen in `encode` (unoptimiert sieht man jede Anweisung)
* erster `switch (cls = mn->mc_cls)`: das Original laedt die Klasse neu; letzter `case` (51/97) ohne `break`.
* Pass 0: `case 119` fehlte (Tabelle 69B4 reicht bis 119 -> 1E04); `case 11, 12, 22, 23, 51, 97, 98` stehen an `len1` selbst (Tabelleneintrag 1D8E), kein `goto`.
* innerer `switch` bei L1FC2: letzter `case` ohne `break`.
* Operand Typ 1: `lv &= 15;` (Schnipsel im Gast: nur diese Form laedt `lv` nach RR0; `lv = 15 & lv` und `lv = lv & 15` geben `and r2,_lv`).
* totes `error("no code")` nach dem letzten `break` (Original 2C48); Schleife am Ende `for (...; g90ca++, rwp++, cwp++)`; explizites `return;` am Ende.
* `"*ATDB"[g90d0]` ist im Original kein Literal: alle vier Stellen (`encode`, dreimal `asmdir`) lesen 68DC.  Neu `char segch[] = "*ATDB";` am Anfang
  von `as_misc.c` (Name *Annahme*; ob es `as_lex` abschliesst oder `as_misc` eroeffnet, ist am Abbild nicht zu unterscheiden).

## Messung (`bau as --xcc --libc alt`, 471 s; `vergleich as --ist neu_x`)
| | W7v | jetzt | Original |
|---|---|---|---|
| text | 21290 | 22246 | 22092 |
| data | 13708 | 13700 | 13706 |
| bss | 17724 | 17724 | 17744 |
| Byte an gleicher Stelle | -- | 6564 | 35798 |

`fnvergleich.py diff as 1C0C 1C1E` (nach `relist as 1C1E 2DBE`): keine Abweichung, 4512 = 4512 B.  Die Zahl "matching" von `vergleich` (4620/5891) ist fuer
`encode` zu niedrig: die erzeugte Karte des Baus findet die Bloecke hinter unbedingten Spruengen nicht (DW-Zeilen).  Dafuer neu `fnvergleich.py relist`.

## Zweiter Schritt: Modulgrenzen aus der Datenlage, Funktion 31EC
* Regel (am eigenen Bau *gemessen*): c1 legt Sprungtabellen an ihrer Stelle in den Datenteil, String-Literale gesammelt ans Modulende.
* Original: `lstfile/errfile/obtab` (6BC6), Tabelle von `owrite` (6BEE), "*ATDB" (6BF8), "asm.out" (6BFE), Tabelle von `exprdo` (6C06), dann der
  Stringblock 6C0C.. mit den Strings von `symdef` (2E00) bis `symdump` in Funktionsfolge.  Also ist **setcon .. symdump EIN Modul** (jetzt `as_main.c`,
  vorher `as_emit.c`, `as_main.c`, Anfang von `as_expr.c`), und "*ATDB"/"asm.out" sind benannte Felder (`segch2`, `defout`; Namen *Annahme*).
* Tabelle von `secdir` (6E40) steht vor dem String von `prmsg` (6E4A): `symout` .. `clsini` gehoeren zum Modul `as_dir.c` (Grenze zwischen 3988 und 3A9C *Annahme*).
* 31EC = `tracel(s)`, im Original nie aufgerufen: mit `yydebug` (65BE) gibt es Segmentbuchstabe, Ortszaehler und Text auf `errfile` aus.
* Messung (`bau as --xcc --libc alt`, 482 s bei Last ~6 durch einen parallelen Emulator; der erste Versuch lief in die 20-min-Grenze, ohne Haenger):
  `fnvergleich sizes` zeigt 31BA+31EC = 114 B gleich; text 22310, data 13738 (Original 22092 / 13706); 4659/5891 Befehle "matching" (vorher 4620).
* data ist jetzt 32 B zu gross: "unimplemented operation in exprdo" und " unimplmented ASSDIR" stehen in unserer Quelle je zweimal (zwei `error`-Aufrufe),
  im Original je einmal mit einem einzigen Verweis (6DAD, 6EEC).  Das war schon vorher so (die fehlenden 6 B verdeckten es).
* Hinweis: die xcc-Buchstabenwahl je Modul liest `work/bau/neu_s/*.s` aus dem letzten Normalbau; fuer das neue `as_main.c` ist das der alte Text
  (Ergebnis: plain `cc -O`).  Die Groessen der verschobenen Funktionen sind unveraendert; ein Normalbau `bau as` frischt neu_s auf.

## Dritter Schritt: `exprdo` und `secdir`
Weg: Schnipsel im Gast (ausgelieferter c2, wie fuer `as_main.c`), Vergleich mit einer normalisierten Befehlsfolge des Originals
(Hilfsskript im Sitzungsverzeichnis, nicht eingecheckt), dann Gesamtbau.
* `exprdo` (3620, 548 B) jetzt GLEICH.  Der Fall `0x3D3B` war falsch abgelesen: c1 verteilt den `switch` per `op % 3` (Tabelle 6C06 mit drei Ketten,
  verglichen wird `op / 3`); Kette 1 hat `0x1469` -> `0x1469*3+1 = 0x3D3C` = `'<='`.  Mit dem falschen Wert waehlte c1 vier Ketten.
  Dazu: ein gemeinsamer `error`-Aufruf fuer unaer und binaer (binaere Faelle mit `goto out`), Fallfolge wie die Bloecke des Originals
  (`<`, `<=`, `>`, `>=`, `=`, `+`, `-`, 0x11E, 0x11F, `*`, `/`, 0x121, 0x123, 0x122, 0x120), unaeres Minus als `*= -1` (`MULTL #-1`).
* `secdir` (3B78): im Schnipsel befehlsgleich (119/119).  Ein `error` als erster Fall des zweiten `switch` (`default: bad:`), der erste `switch` erreicht ihn mit
  `default: goto bad` (c2 lenkt den Tabelleneintrag um) und hat keine Anweisung hinter sich, daher legt c2 die Vergleichskette direkt hinter die Tabelle;
  Rumpffolge 4, 5, 2; die Namensschleife springt direkt zum Buchstaben-`switch`; nur `if (*(p = yytext + 8))` laedt das Byte zuerst (vier Formen probiert).
* Gesamtbau (507 s): text 22310, data 13680, 7264 von 35798 Byte an gleicher Stelle, 4713/5891 matching.  data ist jetzt 26 B zu klein.
* Rest in `secdir`: `TEST R10` statt `TEST R13` -- die c2x-Regel R5 (`ld rA,rB ; test rB` -> `test rA`) feuert, der alte c2 nicht.  Scan aller Original-Listings
  (Quelle `rB` >= r8): R5 gefeuert in c2 und sh (davor `INC`/`JR`), stehen geblieben in as 3B7C und c0 2E7A (davor `ld rB,MEM`).  Vorschlag: Ausnahme
  "rB >= r8 und der Befehl davor laedt rB aus dem Speicher" -- c2x-Aenderung, braucht Neubau von c2x und Gegenprobe der G-Programme.

## Vierter Schritt: `yylex` (0AA8) und die c2-Regeln fuer `as`
* **Regeln:** Scan von `as.lst`: das Muster `xorb ; cp ; jr cc ; xorb` (R3/R10/R32 behalten das zweite xorb) kommt sechsmal vor, das Original entfernt es
  JEDES Mal.  R5 widerspricht dem Original an drei Stellen (`test r13` in `secdir`, `test r3` und `ld yytchar,r3` in `yylex`).  Neu in `C2_AUS["as"]`:
  R3, R10, R32, R5.  Folge: kein `as`-Modul hat mehr eine Regelstelle, `as` wird ganz mit dem ausgelieferten c2 gebaut (wie c1).  `secdir` dadurch GLEICH.
* **Quellformen in `yylex`** (Schnipsel im Gast, Folge des Originals normalisiert verglichen):
  `if ((e = escchar()) == 512)` (4x, das Original vergleicht r2, nicht die Zelle), `while ((e = escchar()) != 512)`, `switch (g8d06) { case 258: }`
  (das Original laedt g8d06 nach r2), `ch = *s++;` als eigene Anweisung und `if (!(cls[ch] & 4))` (nur diese Form gibt `bit @r2,#2` und haelt `ch` in rl3),
  `if (yylval = sp = (struct sym *)symget(6))` zweimal (ohne `(int)`: nur so bleibt die Kopie `ld r2,r13` des Originals).
* `snip --xcc` in `fnvergleich.py` (Schnipsel mit den c2x-Buchstaben des Programms).
* Gesamtbau (413 s): 4756/5891 matching, text 22294, data 13680, 7198 Byte an gleicher Stelle.  `yylex` 2188 statt 2184 B.
* Rest in `yylex` (4 B): im inneren `switch` von `case 65` legt der ausgelieferte c2 den `default` hinter die Vergleichskette, das Original den Rumpf
  von `'R'/'r'`.  Vier Quellformen (Fallfolge, `default` zuerst, `default` hinter dem `switch`) geben alle dieselbe Lage: *Annahme* Verhalten des
  aelteren c2, also ein c2x-Punkt.

## Fuenfter Schritt: 13C8 und die Funktionen ab 2DCC
Schnipsel im Gast (normalisierte Befehlsfolge gegen das Original), dann Gesamtbau (395 s):
* `plzlook`: `UNPUT(*--p)` ausgeschrieben, der else-Zweig endet mit `goto l145a` -- nur so legt c2 ihn hinter das `return` (0 Abweichungen im Schnipsel).
* `inlist`: das Original hat die Schleife gedreht (Test unten); keine von fuenf Quellformen bringt den ausgelieferten c2 dazu -- c2x-Punkt.
* `symdef` GLEICH: `switch (t = g8d06)` (Kopie in r11), Fallfolge 5, 32, 6, 7.  `passini` GLEICH: `a = (unsigned)16` (das Original
  nullt mit `xor r2,r2` statt `exts`), vierte Summe `a + (b << 1) + c`.
* `main`/`args` GLEICH: `if (**argv != 0)` gibt `testb @r3` wie im Original.
* `symout`: `if ((rec.or_x = sp->s_x) == -1)`.  `upname`/`upstr`: `register unsigned c` (Vergleiche `ugt`/`c`), Registerfolge wie im Original.
* `cpool`: `return;` statt `return (c)` (r2 haelt noch das -1 von `input()`), Fallfolge `'\n'`, default, `'!'`; Rest (Lage des
  Ueberlaufblocks vor `cret`) ist Blocklage, c2x-Punkt.
* **`nodeset` (43C6) gehoert zu `as_dir.c`:** im Original optimiert, seine Sprungtabelle 6F7A liegt vor den Strings von `as_dir` (6F82); in
  `as_tab.c` (noopt) war sie unoptimiert.  Nach der Verschiebung GLEICH.
* Messung: 4858/5891 matching (vorher 4756), text 22230, data 13680, 9623 von 35798 Byte an gleicher Stelle.
* Beobachtung (*Annahme* Verhalten des aelteren c2): an vier Stellen des optimierten Originals steht nach einem Aufruf ein `jr` auf den
  unmittelbar folgenden Befehl (30FA in `owrite` nach `fatal()`, 4116 in `iniput` nach `error()`, 44E2, 497A).

## Sechster Schritt: die Gruppe ab 448A (`as_tab.c` / `as_hash.c`)
* **448A = `tabmsg`:** eine nie aufgerufene Fehlerausgabe (wie `error()`, aber nach Listing oder stderr, ohne Zaehler), unoptimiert; ihre drei
  Strings bei 8A52 sind genau die 26 fehlenden Datenbytes.  Ergaenzt in `as_tab.c` (Name *Annahme*).  data jetzt gleich (13706).
* **hashfind..symget sind im Original optimiert** (JR, Prolog inline), nur `tabmsg` nicht: eigenes Modul `as_hash.c` hinter `as_tab.c` (noopt).
* Quellformen (Schnipsel): `register char c; if (c = *p++) { h <<= 4; h += c; }` in `hashfind`/`hashins` (char: die Erweiterung laeuft ueber r3
  wie im Original); `symget`: `if (!(sp = hashfind(yytext, 0)))` und die Pruefung auf 0x102/0x128 als `switch` mit zwei Faellen (r2 einmal geladen).
* `owrite`: `big:` und `default:` stehen IM `switch` -- das `jr` auf den Folgebefehl hinter `fatal()` ist der Sprung zum break-Label, hinter dem c1
  die Verteilung anhaengt (gilt auch fuer 497A in `symget`; die Beobachtung aus dem fuenften Schritt ist damit Quellform, kein c2-Verhalten).
* R42 (`test MEM`) fuer as aus: das Original behaelt `ld -14(fp),r3 ; test r3` in `hashfind`.
* Messung (419 s): **text 22092 = Original**, data 13706 = Original, bss 17724 (Original 17744); 20392 von 35798 Byte an gleicher Stelle;
  5011/5891 matching.  Abweichende Funktionen: `yylex` (+4), `inlist` (-6), 1AB6 `mkpair` (+4), `cpool` (+2), `iniput` (-4), libc-Teil.

## Siebter Schritt: BSS-Reihenfolge und `iniput`
* **BSS:** ld legt die Common-Symbole in der Reihenfolge ab, in der es ihnen zuerst begegnet.  Mit den Definitionen in `as_tab.c` (spaet in der
  Linkfolge) landeten `g8d14`, `g8d22`, `yycnt`, `yyskip` hinter spaeter deklarierten (gemessen: `g8d22` bei 9036 statt 8D22, `yycnt`/`yyskip`
  hinter `lflag`).  Der Block steht jetzt in `as_y.c` (erstes Modul) hinter `yyv`: alle BSS-Adressen bis `environ` (D0EE) liegen wie im
  Original (bis auf den Versatz aus text).  Die fehlenden 20 B bss liegen HINTER `environ`, also im libc-Teil.
* `iniput`: Fehlerzweig zuerst (`if (gccba-- == 0) { ... } else if (g9048 > 4) ...`); im Schnipsel 14 statt 20 abweichende Zeilen.  Rest:
  das Original legt den `gccba`-Testblock nach dem Cross-Jump hinter `cret` (Spruenge werden dadurch `jp`, 500 statt 494 B).  Zwei weitere
  Formen (`if (a) ... else`, fruehes `return`) aendern nichts: c2x-Punkt.
* Messung (389 s): text 22090 (-2), data 13706 = Original, bss 17724; 5521/5891 matching (vorher 5011).

## Achter Schritt: die 20 B bss hinter `environ`
* `libc_alt/as.members`: `filbuf bss=D104:14` (das statische `smallbuf[20]`), `malloc bss=D118`, `cerror bss=D124`.  Davor, zwischen `environ`
  (D0EE) und D104, liegen D0F0 und D0FA: die beiden 10-B-Puffer von as (Modulname in `passini`, Namenspuffer in `symdump`), die unsere Quelle
  bisher als feste Adressen ansprach, ohne sie zu reservieren.
* Gemessene Regel von ld: zuerst alle Common-Symbole (Reihenfolge der ersten Begegnung), dann das eigene `.bss` jedes Moduls in Linkreihenfolge.
  Die beiden Puffer sind also `static` in einem as-Modul: `static char modname[10], symnbuf[10];` in `as_main.c` (Namen *Annahme*).
* Messung (406 s): **bss 17744 = Original**, data 13706 = Original, text 22090 (-2); alle BSS-Adressen um -2 verschoben (nur der text-Versatz);
  5526/5891 matching.

## Neunter Schritt: Analyse der c2x-Punkte (Host, kein Bau)
* `mkpair`: fuenf Quellformen (`0177777L`, `65535L`, `x = x & 0xFFFFL`, `(unsigned)`-Formen) geben nie `ldl ; xor r2,r2 ; ldl`; der alte c2 loeschte
  das `and r3,#%FFFF` (Wort-`and` mit lauter Einsen).  Regelkandidat, nur fuer as.
* `inlist` (`snip --noopt` = c1-Ausgabe, neu in `fnvergleich.py`): c1 liefert `... cp r0,v ; jp ne L7 ; ldk r2,#1 ; jp L3 ; L7: jp L5 ; L4: ...`.
  Der ausgelieferte c2 lenkt in `iterate()` zuerst `jp ne L7` auf L5 um; `decref()` loescht L7 SOFORT, und beim folgenden `jp L3` faellt `jp L5` als
  unerreichbarer Code weg -- `codemove()`/ivloop findet danach kein Schleifenende mehr, die Schleife bleibt ungedreht (und c2 propagiert `r3`:
  `ld r0,r3 ; cp r3,v`, daher 42 statt 48 B).  Das Original ist gedreht: der aeltere c2 hat den Ruecksprung lange genug behalten (*Annahme*:
  andere Reihenfolge oder spaeteres Loeschen der Marke).
* *Annahme*, ungeprueft: die Blocklagen in `cpool`, `iniput` und `yylex` (Testblock hinter `cret`, Einsprung von oben) sind dieselbe
  Schleifendrehung bzw. Codeverschiebung in `codemove()` unter dieser anderen Reihenfolge.  Pruefung braucht eine c2x-Variante (`c2gegen.py var`,
  Bau im Gast, `lauf as --c2x`), je Versuch geschaetzt 20-30 min.

## Zehnter Schritt: c2x-Variante `c2xas` (Buchstabe `D`), Hypothese "Marke spaeter loeschen"
* **Aenderung:** neue Gruppe `C2X_AS`, Variante `c2xas` (`c2gegen.py var c2xas`), Laufzeitbuchstabe `D` (`XRAS` = 0x400 in `xfl3`; `D` war frei).  Alles unter `#ifdef C2X_AS`;
  `tokcheck` gruen (Standard-c2 tokengleich).  `mutos8000/userspace/c2/c2x_as/c27.c` (eigenes Modul, `c20.c`/`c21.c` haben keinen Platz in der `as`-Symboltabelle): `xadecr()` (Loeschen in
  `refcount()`) und `xaslate()`.  In `c21.c` `decref()`: unter `-xD` senkt eine Marke mit `refc <= 1`, hinter der ein `JMP`/`JBR` steht (zweite Form; die erste Form
  hielt JEDE Marke), nur `refc` und bleibt stehen.  `refcount()` loescht unreferenzierte Marken am Anfang des naechsten Durchlaufs (`xadecr`), und `xaslate()` loescht sie nach `rmove()` vor dem
  Schleifentest `while (nchange)` (sonst bleibt der tote Code hinter der Marke im Ergebnis stehen: gemessen als `jr L2` hinter `jp cret`, erster Bau).  `nrlab` zaehlt weiter beim Loeschen.
* Hilfen: `fnvergleich.py snip --xcc` erzeugt jetzt auch das `.s` mit xcc (vorher lief der zweite Aufruf `cc -S` mit dem ausgelieferten c2 -- die frueheren `snip --xcc`-`.s` waren
  also c2-Texte, die Binaries aber xcc; fuer `as` ohne Regelstellen kein Unterschied).  Umgebung `XCC_C2X_VAR=c2xas XCC_EXTRA_LETTERS=D` waehlt Variante und Buchstaben (`pipeline.xcc_einstellung`).
* **Messung (abweichende Zeilen je Funktion, normalisiert gegen das Original; ausgeliefertes c2 / `c2xas -xD`):** `inlist` 16 / **9**; `cpool` 20 / 20; `iniput` 14 / 14; `yylex` 60 / **90**.
  `inlist` ist jetzt eine gedrehte Schleife wie im Original (`ld r0,@r2 ; cp r0,v` statt `ld r0,r3 ; cp r3,v`, kein `jp` auf den Schleifenkopf), aber die Lage ist anders:
  das Original legt den ganzen Test (`ld r2,p ; ld r3,@r2 ; test r3 ; jp nz Lbody ; jp L4`) ans Ende und springt oben mit `test p ; jp nz Lbody` in den Rumpf; `c2xas` laesst den Test oben stehen und
  verschiebt den Rumpf (`jp ne L9000`).  `cpool`: gleiche Zahl, aber ANDERE Abweichungen (der Ueberlaufblock wandert, die Ordnung bleibt falsch); `iniput`: Ausgabe unveraendert; `yylex`: schlechter.
* **Ergebnis:** die Hypothese "spaeter loeschen" ist fuer `inlist` *teilweise* richtig (die Drehung kommt), erklaert aber weder die Lage der Schleifenteile noch `cpool`/`iniput`/`yylex`.
  Der aeltere c2 hat `codemove()`/ivloop offenbar auch anders gebaut (Test ans Ende kopieren statt Block vertauschen) -- *Annahme*, ungeprueft.  `c2xas` ist deshalb NICHT fuer den `as`-Bau
  freigegeben (`PROGRAMM_VARIANTE` unveraendert).
* Regression (gemessen): `c2xas` OHNE `D` gibt fuer `inlist`, `cpool`, `iniput`, `yylex` ein `.s` byteweise gleich dem des Grund-c2x (Schnipsel, `cmp`).  Dazu `c2gegen.py lauf as --c2x c2xas_c2.bin --kurz --null`:
  `as_lex` (15601 B) `sn` IDENTICAL zu `s`; die Zeile "no-flag run DIFFERS" desselben Laufs ist ungeklaert (ohne Schalter ist `sn` ohnehin der Nulllauf; *Annahme*: Auswertungsartefakt von `--kurz`);
  der Lauf wurde nach 1531 s fuer `as_lex` (as ist gross, ca. 25 min je Modul) vor `as_misc` abgebrochen, die uebrigen as-Module sind nicht gemessen.
* Budget: 3 Baeue von `c2xas` (Bau 1: ohne Vorab-Loeschen vor dem Schleifentest, toter Code bleibt; Bau 2: mit `xaslate` vor dem Test; Bau 3: nur Marken vor `jp`), je 5-6 min wall clock (Bild 23378 / 23388 / 23426 B gegen 23226 B der Grundvariante).

## Elfter Schritt: Host-Versuche an `codemove()`/ivloop; `inlist` ist eine Quellform, `mkpair`-Regel (D)
Alles auf dem Host (`hostc2.py`), ein Gastlauf nur fuer die c1-Ausgaben.
* **c1-Ausgaben:** `fnvergleich.py snip as DIR --noopt` mit `as_dir.c` und `as_misc.c` (90 s Wanduhr fuer `as_dir`, 61 s fuer `as_misc`) -> `mutos8000/userspace/c2/work/gegen/as/as_dir.s0`, `as_misc.s0` (`work/` ist nicht eingecheckt).
  Gemessen: der Host-Standard-c2 auf `as_lex/as_dir/as_misc.s0` liefert fuer ALLE Funktionen (11 + 24 + 14) dieselbe normalisierte Befehlsfolge wie `neu_x.keep.as_*.s`.
* **Werkzeug:** `tools/userspace/c2fnvgl.py X.s FUNC|all [--show]` (normalisiert wie `fnvergleich.py`, Original aus `mutos8000/userspace/as/work/as.lst`; Zahl = Zeilen nur im Original + Zeilen nur im Bau,
  difflib).  Ausgangswerte Host-Standard-c2 / `c2xas -x<as-Buchstaben>`: `inlist` 16, `cpool` 20, `iniput` 16, `mkpair` 1, `yylex` 62 (die 60/14 aus dem Zehnten Schritt zaehlten anders; hier einheitlich).
* **Protokoll der c2-Hypothesen** (Zahlen `inlist/cpool/iniput/yylex`, Grund 16/20/16/62; mkpair blieb 1 ausser wo vermerkt; der Versuchsstand ist als `mutos8000/userspace/c2/c2x_as/versuch_codemove.patch` aufgehoben,
  Hypothesen waehlbar ueber Zusatzbuchstaben, nicht tokcheck-gruen und nicht eingecheckt als Quelle):
  1. Marke spaeter loeschen (Zehnter Schritt, zweite Form): 9/20/16/92.
  2. 1 + kein Blockverschieben in `codemove()` (nur ivloop): 4/23/31/66, mkpair 48 -- das Blockverschieben wird gebraucht; `inlist` 4 ist die gedrehte Form, aber der Block `xor r2,r2 ; jr ret` liegt hinten statt vorn.
  3. `xjump()` weglassen: 16/20/16/63.
  4. `codemove()` vor `xjump()`: 16/20/16/62 (kein Einfluss).
  5. nur Blockverschieben, kein ivloop: 16/38/18/94.
  6. kein Umlenken von `CBR`-Zielen (nur `JBR/JMP`) in `iterate()`: 9/20/16/105 (Drehung kommt, `yylex` viel schlechter).
  7. `xjump()+codemove()` am Anfang statt am Ende des Schleifenkoerpers von `iterate()`: Hang/Schrott (17/60/158/665).
  Keine Fassung trifft alle vier; die besten (1, 6) verbessern nur `inlist`.  Spur zu 1: `decref` behaelt die Marke, ivloop dreht (`jp L166` an den Kopf), aber der zweite `codemove()` auf dem
  neuen `jp L166` (Ziel steht hinter `jp cret`, Blockverschieben) schiebt den Testblock sofort wieder vor den Rumpf zurueck.
* **Befund (gemessen): `inlist` ist keine c2-, sondern eine Quellform.**  Mit der Quelle `if (p == 0) return (0); while (*p) if (*p++ == v) return (1); return (0);` liefert der
  AUSGELIEFERTE Host-Standard-c2 (und c2x mit den as-Buchstaben) die Funktion mit **0 abweichenden Zeilen** (der Testblock hinten, `test p ; jr nz Ltest ; xor ; jr ret`, und das zweite `xor r2,r2 ; jr ret`
  am Ende wird, *Annahme* nach dem Befund, per `xjump()` zu `jr L1480`).  Die c1-Ausgabe dazu ist von Hand nach dem c1-Schema von `as_lex.s0` geschrieben (*Annahme*: c1 liefert `test p ; jp ne L4 ; xor r2,r2 ; jp L3 ; L4:` fuer
  `if (p == 0) return (0);`) -- nicht gegen echtes c1 geprueft.  Vorschlag: `inlist` in `as_lex.c` so schreiben und im naechsten `as`-Bau pruefen (`vergleich as --ist neu_x`).
  Das macht die Annahme "alter c2" fuer `inlist` unnoetig; fuer `cpool`, `iniput`, `yylex` ist offen, ob auch sie Quellformen sind (gleiche Blockfolge-Symptome: Block am Ende hinter `jp cret`).
* **`mkpair` (D):** Regel `xasand()` in `c2x_as/c27.c`, Aufruf in `c20.c` vor `addsob()` unter `-xD`: `xor rM,rM ; and r(M+1),#%FFFF ; ldl X,rrM` -> ohne das `and`.  Gemessen: `mkpair` 1 -> 0 abweichende Zeilen
  (-4 B); das Muster `and rN,#%FFFF` kommt in allen `.s0` unter `work/gegen` nur einmal vor (`as_misc`, `rg -c`); `hostc2.py vergleich --variante c2xas --flags=-xD --gegen plain`: 71/71 gleich (D aendert die anderen 70 Paare nicht).
  Der Standard-c2 und `c2xas` ohne Buchstaben: 71/71 gleich Standard (`vergleich --variante c2xas --gegen plain`), `tokcheck` gruen.  Die Gast-Uebersetzung von `c27.c` ist nicht gemessen (nur Host).
  Der Zehnte-Schritt-Code (Marken spaeter loeschen) ist aus `c20.c`/`c21.c`/`c27.c` entfernt (Commit dc71c8c) -- Buchstabe D bedeutet jetzt nur die `mkpair`-Regel.
* Naechster Schritt (Vorschlag): `inlist` als Quellform bauen und messen; danach `cpool`/`iniput`/`yylex` auf Quellformen mit `goto`/Schleifen untersuchen (handgeschriebene c1-Ausgabe + Host-c2 + `c2fnvgl.py`
  ist in Sekunden messbar), erst dann wieder am c2.

## Zwoelfter Schritt: `inlist` und `iniput` sind Quellformen (gemessen mit echter c1-Ausgabe)
Zwei Gastlaeufe `snip --noopt` (c1-Ausgabe, je ca. 2-3 min), dann Host-c2 (`mutos8000/userspace/c2/work/host/c2`) + `c2fnvgl.py`; ein Gesamtbau.
* **`inlist` 16 -> 0:** `if (p == 0) return (0); while (*p) if (*p++ == v) return (1); return (0);` mit ECHTER c1-Ausgabe (der Vorschlag aus dem Elften Schritt war nur mit handgeschriebener c1-Ausgabe gemessen).
  Auch `if (!p)` gibt 0; die `for (; *p; p++)`-Form 11.  Uebernommen in `as_lex.c`.  Das `inlist`-Problem war also KEIN c2-Verhalten.
* **`iniput` 16 -> 0:** die Blocklage des Originals (Test von `gccba` HINTER `cret`, die Meldung "longer then long" VOR dem Hauptteil, `jr gt` rueckwaerts darauf) ist eine goto-Form:
  `if (a == 0) error(..); else goto tst; return; lng: error(longer); goto done; rest: if (g9048 > 4) goto lng; else { ... } done: *a = -1; return; tst: if (gccba-- != 0) goto rest; gccba = 0; error(more); goto done;`.
  Gemessen (Schnipsel): erste Form (`rest:` mit `if (g9048 > 4) error(..); else`, ohne `lng`) 4 Zeilen (`cp g9048,#4 ; jp le` statt `jp gt`), mit `lng` davor 0 (drei Schreibweisen: `{`-Block, `else {`, `if (1) {`);
  die Form mit frueher Pruefung und `none:` am Ende (`if (gccba-- == 0) goto none;`) 22.  Uebernommen in `as_dir.c` (Form `else {`).
  Merkregel: ein c2-Blockverschieben, das im Original NICHT passiert ist, laesst sich oft durch ein Label VOR der Sprungstelle (Rueckwaertssprung) und Blockende ohne `jp` am Ziel erzwingen.
* **`cpool` (20) und `yylex` (62): keine Aenderung.**  `cpool`: die goto-Form (`ovf:` hinter dem `return` des `'\n'`-Falls, `default: if (gca06 >= ..) goto ovf;`) gibt 46, mit dem Label vor dem `'\n'`-Fall 48;
  Permutation der c1-Bloecke (`nl`, `ovf`, `default`, `!`, Verteilung, Schleifenende, alle 720 Folgen der goto-Form, 120 der Inline-Form, c1-Text von Hand umgestellt, nur Host-c2) ergibt nie weniger als 34 bzw. 18
  (die Inline-Form im echten c1 gibt 20): die Lage der Original-Folge (`nl`, `ovf`, `cret`, `default`, Schleifenende, Verteilung, `!`) ist durch Umstellen der c1-Bloecke nicht erreichbar.  Beobachtung: im Original steht die Verteilung
  ungeteilt hinter dem Schleifenende und `!` folgt ihr; der ausgelieferte c2 verschiebt stattdessen den `nl`-Block hinter den ersten Vergleich (`jr ne` auf den Rest der Verteilung).
  `yylex`: `l10b8`-Code IM letzten `case` (kein `jbr` am Ende des `default`/`H`-Blocks) und `default` hinter dem `H`-Fall: das `.s` nach c2 ist BYTEGLEICH zur Grundform (diff leer) -- der ausgelieferte c2 stellt beide Formen gleich her,
  der Rest (4 B) ist also keine Quellform des inneren `switch`, sondern *Annahme* ein c2-Verhalten.
* **Gesamtbau (400 s):** text 22102 (Original 22092), data 13706 und bss 17744 gleich, 5572/5891 matching (vorher 5526), "ohne c2-Modell" 5601; abweichende Funktionen im Eigencode nur noch `yylex` (+4), `mkpair` (+4, Regel D), `cpool` (+2).
  text ist NICHT naeher am Original (22090 -> 22102), weil sich vorher `inlist` (-6) und `iniput` (-6) mit den uebrigen +10 zum Gesamtbetrag aufhoben; jetzt stimmen beide Funktionen exakt.

## Dreizehnter Schritt: c2xas-Regeln fuer `yylex`, `cpool` (Buchstabe D) und Integration in den as-Bau

Host-Entwicklung mit `hostc2.py` + `c2fnvgl.py`, dann 3 Gastbaeue von `c2xas` (Bau 1 scheiterte: die Namen `xascpool`/`xascpool2`/`xascpool3` sind auf 8 Zeichen
gleich, `xascpool multiply defined`; Fehlertext aus `work/bau/c2xas_s2/tmp.hfe` mit `k1520disktool get`; umbenannt in `xapool1..3`), 1 Gesamtbau von `as` ohne Rest (s. u.) und
einer mit; `c2xas_c2.bin` jetzt 26022 B (vorher 23426).  Alles in `mutos8000/userspace/c2/c2x_as/c27.c`, Aufrufe in `c20.c` unter `#ifdef C2X_AS` und `-xD`; `tokcheck` gruen.
* **Befund yylex (gemessen):** das Original legt das innere `switch` von case 65 in Quellordnung aus (Verteilung vorn, `default`-Block hinter dem `Q`-Block, die Schleifenkopie
  `ch = *s++` hinter dem `default`/`H`-Block), der c2 verschiebt in `codemove()` den `default`-Block hinter den ersten Sprung und dreht die Schleife.  Regel `xasmove()` (aus `codemove()`
  vor dem Verschieben aufgerufen): KEIN Verschieben, wenn das Ziel hinter `ld _g904a,#%1|4 ; jp L` steht und nicht mit `test r2` beginnt (die Verteilung bleibt beweglich).  yylex 62 -> 0.
  Danach blieb ein reiner `jr`/`jp`-Befund: das Original legt den gemeinsamen Block `Lr: jp cret` hinter `ld r2,#%24` (vier `jr` darauf), c2 laesst ihn oben stehen (vier `jp`, +8 B,
  im Gesamtbau gemessen: text 22100).  Regel `xaret()` (spaet, vor `shortjmp`): Block hinter das `jp Lr` nach `ld r2,#%24` verschieben, oben `xor r2,r2 ; jp Lr`.
* **cpool:** (a) frueh (`xapool1`, nach `refcount()` vor dem ersten `iterate`): `ld r0,_gca06 ; cp r0,#_gca06 ; jp c L ; push ; call _prmsg ; inc ; xor r2,r2 ; jp Lret ; L:` -> Ueberlaufblock
  VOR den Testblock (hinter das `jp` des `'\n'`-Falls), `jp nc` darauf; dadurch kommt `ld r2,r0` (Original) von selbst.  (b) spaet (`xapool2`): Verteilung (`jp H ; R ; D ; H: ld r2,r13 ; cp r2,#10 ; jp ne R ; N ; B ; '!'`
  -> `jp H ; N ; B ; D ; H: ... jp eq N ; R mit letztem jp ne D ; '!'`), die `'!'`-Schleife `jp eq Lout ; jp Lloop` (`xapool3`) und der `jp cret`-Block hinter den Ueberlaufblock (`xamove`).  cpool 20 -> 0, auch jr/jp.
  Diese Regeln sind Layout-Modelle EINER Stelle (Muster eng: Namen `_gca06`, `_g904a`, `r13`-Folgen), keine Quellform; 3 Regeln und 1 Hilfsfunktion `xamove`.
* **Gegenprobe (Host):** `c2xas -x<as-Buchstaben>` ohne D gibt fuer `as_lex/as_dir/as_misc.s0` BYTEGLEICH den Text des ausgelieferten c2; mit D unterscheiden sich genau `yylex`, `cpool`, `mkpair`
  (`fncmp`: alle anderen 11/24/14 Funktionen unveraendert); `hostc2.py vergleich --variante c2xas --gegen plain` 71/71, `--flags=-xD` 70/71 (nur as_lex, das einzige as-Paar).  Test:
  `tests/test_hostc2.py::test_c2xas_D_trifft_nur_mkpair_yylex_cpool_...`.
* **Integration:** `c2gegen.PROGRAMM_VARIANTE["as"] = "c2xas"`; `pipeline.AS_D_MODULE = (as_misc.c, as_lex.c, as_dir.c)`: diese Module gehen immer durch c2x mit den as-Buchstaben + `D`
  (sonst ausgelieferter c2); as_code/as_main/as_tab/as_y bleiben `cc -O` (as_code hat kein c2x; kein Heap-Problem aufgetreten).
* **Gesamtbau `bau as --xcc --libc alt` (423 s):** text **22092 = Original**, data 13706, bss 17744 gleich; `bytes 33830 of 35798` gleich (vorher 7337 bei text 22100; 5572 -> 5616 Befehle).  Alle drei
  Blocklagen/jr-jp-Folgen sind weg (jr/jp-Folge von yylex/cpool/mkpair/iniput im Gast gleich dem Original).  **NICHT bytegleich:** die 1968 Differenzbytes sind Folgen von Daten (kein Code der c2-Stufe) -- *KORREKTUR im Vierzehnten Schritt: falsch, es gab auch echte Code-Abweichungen in gleich langen Funktionen (`sizes` vergleicht nur Laengen); neues Werkzeug `fnvergleich.py fdiff as`*:
  1. Format in `as_code.c:467`: Original `"%04x%c %04x %04x\n"` (gemessen in `as.orig`, D+156C), die Quelle hat `"%04x %c %04x %04x\n"` (+1 B).
  2. Stringreihenfolge in `symdump` (`as_main.c`): Original `0x%x..%s` / `LOCAL SYMBOLS` / `0x%x..%s` (zweites Literal, nicht zusammengefasst) / `Number of input lines`;
     unsere Quelle hat `Number of ..` in der Schleife VOR dem zweiten `0x%x`-Literal (Quellordnung): eine Form, in der das `fprintf` der Schleife textlich vor dem `Number`-fprintf steht
     (z. B. `if (p >= lim) goto done; ... done: fprintf(Number); return;`), ist der naheliegende Versuch.
  3. Die Zeigertabellen D+1370.. (Sprungtabellen `1DE4` gegen `1E24`) und die Zeichenketten dahinter folgen aus 1/2 (Verschiebung der Stringadressen).
  Das c2-Ziel (Text 22092, Blocklagen) ist damit erreicht; die Datenpunkte 1/2 sind Quellkorrekturen (je ein `snip`/Gesamtbau zum Pruefen), im Budget dieses Schritts NICHT mehr geprueft und nicht in die Quelle uebernommen.
* `XCC_GLEICH` bleibt ohne `as` (nicht bytegleich); `as` bleibt `XCC_STICHPROBE`.

## Vierzehnter Schritt: Befehlsvergleich `fdiff`, sieben Funktionen als Quellformen

Werkzeug: `fnvergleich.py fdiff as [ADDR]` (Befehle bei gleicher Adresse, Adressoperanden maskiert, `DW`-Zeilen ausgenommen; vorher `relist as 0AA8 4988`);
`c2fnvgl.py` vergleicht jetzt beliebige Funktionen (`START`-Tabelle, Ende = naechstes `call csv`).  Vorgehen: Schnipsel-Varianten, je Stapel ein Gastlauf `snip --noopt` (4 Stapel), Host-c2 (`c2_c2xas`) und Zaehlung;
zusaetzlich am Host (Sekunden): Umstellen der c1-Bloecke und Handaenderungen am c1-Text, um die gesuchte c1-Form zu erkennen.
Gesamtbau (3): 34358 von 35798 Byte gleich an gleicher Stelle (vorher 33830), text/data/bss = Original; `fdiff`: 167 -> 59 abweichende Zeilen.
* **Geloest (0 Abweichungen, gemessen im Gesamtbau):**
  `input` (09D4): das lex-Makro `input()` als EIN Ausdruck `c = ((yytchar = ...) == '\n' ? (yylineno++, yytchar) : yytchar) == EOF ? 0 : yytchar;` (beide Zweige laden `yytchar` nach r2, der c2 faltet sie).
  `cmp8` (14B0): `register char c;` (c1 maskiert dann zuerst in r3, `ld r11,r3` danach).
  `secsel` (3FB0): `register int n; register struct sect *p; p = &sectab[n]; g90d0 = n; g9046 = p->se_pc;`.
  `stpush` (3D6C): `*((int *)bufp3)++ = ...` (Zeiger laden, `inc`, speichern) und ein ausdrueckliches `return;` am Ende (c2 verschiebt den `jp cret`-Block nur, wenn vor dem Ende-Etikett ein `jbr` steht; Bau 2 ohne `return;`: 6 Zeilen).
  `inibyte` (4298): ausdrueckliches `return;` hinter `error("more initiators ...")` (der gemeinsame `call error`-Block bleibt im ersten Fehlerblock).
  `opclass` (181A): der aeussere `switch` springt nur nach `again` (hinter dem switch), `default: goto out`, `out: *r |= fl;`; die Koerper des inneren switch in der Reihenfolge 8/0x4000, 1/2, 0x40.
  `labsym` (16A0): `if (t != 0x125) goto other;` ..., gemeinsames `done: return`, dahinter `other:` mit `pass`-Pruefung und switch, `goto done`.
  Merkregel (gemessen an `stpush`, `inibyte`, `labsym`): ein ausdrueckliches `return`/`goto` vor dem Ende-Etikett aendert, welcher Block vom c2-`codemove` verschoben wird.
* **Nicht geloest:**
  `iniput` (40A4, 2 Zeilen): Original `jp L427A` (Sprung auf den `jp cret` hinter `*a = -1`), Bau `jp cret` direkt.  Ein Schnipsel mit `fin:` vor dem Schluss-`return` zaehlt 0, die Zaehlung maskiert aber `cret`; nicht im Gesamtbau geprueft.
  `kwlook` (46DA, 57 Zeilen): im Original steht der erste Block `xor r2,r2 ; jp cret` oben und die anderen `return (0)` springen darauf zurueck; der Bau verschiebt den `$`-Zweig nach oben.  Varianten mit `goto ret0` gaben 18-30, Blockumstellungen im c1-Text nie unter 16.
  `symdump`: Zeichenkettenreihenfolge und Befehlsfolge schliessen sich in allen 7 Formen aus (Zeichenketten richtig -> 14 Zeilen Blocklage falsch; Befehle richtig -> `Number` steht vor dem zweiten `0x%x`-Literal).
* **Daten:** Format `as_code.c:467` im Original `"%04x%c %04x %04x\n"` (gemessen in `as.raw`, 6BB4).  Mit der Korrektur wird `data` 13704 statt 13706 und nur 28212 Byte sind gleich (Bau 1): die Sprungtabellen von `as_dir`
  stehen im Original NACH den Zeichenketten (6F72), im Bau davor (6E4F: 26 Byte Tabellen eingeschoben).  Die Korrektur ist deshalb NICHT uebernommen (Kommentar in `as_code.c`); die Tabellenlage ist die naechste Aufgabe.
* `as` bleibt in `XCC_STICHPROBE`, nicht in `XCC_GLEICH`.

## Fuenfzehnter Schritt: Datenlage, `kwlook`, `iniput`, `symdump` -- `as` BYTEGLEICH (35798 von 35798)

Gesamtbau (3), `bau as --xcc --libc alt`: text 22092, data 13706, bss 17744, **35798 von 35798 Byte gleich**, `fnvergleich.py fdiff as`: 0 Zeilen (vorher 34358).  Alles *gemessen*.
* **Ursache der Datenabweichung (gemessen, `as.raw` gegen Bau, `difflib` ueber den Datenteil):** `as_dir.c` war im Original ZWEI Module.  Das Original hat hinter `secdir`-Tabelle (6E40) ein Wort 0 (6E48),
  dann den Zeichenpool von `symout`..`inibeg` (bis `overflow of __constk__`, 6F64), dann ein Pad-Byte, `zl1` (long 0), die Sprungtabellen von `iniput`/`inibyte`/`nodeset` (6F6A..6F81) und erst DANACH die
  Zeichen von `iniput`..`nodeset` (6F82 `'?' not supported`).  c1 legt Zeichenketten gesammelt ans MODULENDE; ein Modul kann diese Reihenfolge nicht erzeugen.  Neu: `as_ini.c` (ab `long zl1`: `iniput`, `inibyte`,
  `textsec`, `labtyp`, `nodeset`), `link.txt`: `as_dir.c as_ini.c`.  `AS_D_MODULE` bleibt (`cpool` liegt in `as_dir.c`).
* **`zl0`:** das Wort 0 bei 6E48 ist KEIN Literal `""` (die Zeichenketten fangen erst bei 6E4A an, mit `%s \n`): `outbyte` schreibt `&zl0` (`int zl0 = 0;` vor `outbyte`), nicht `""`.
* **`as_code.c:467`:** Format `"%04x%c %04x %04x\n"` (Original 6BB4) uebernommen; mit der Modulteilung stimmt die Tabellenlage und data bleibt 13706.
* **`as_y.c`:** die vier `yydebug`-`fprintf` schreiben nach `stderr` (Original `PUSH #8B42` = `_iob` + 16, `as_lex` benutzt dasselbe `%10+__iob`), nicht `stdout` (8B3A).  Die Kommentarbehauptung "stdout" (W10ac) war falsch.
* **Sprungtabellen in `encode` (`as_code.c`):** im Original zeigt der Tabellen-`default` auf ein `break` (1DE4 bzw. 1CE4: `jp` auf das Ende), im Bau auf das Ende (1E24 bzw. 1D52).  Erstes Switch (Laengenpass):
  `default:` vor dem `break` der Gruppe `len1`.  Zweites Switch (`case 51/97`): `default: ;` hinter dem `if` -- `default: break;` gab +4 Byte (c0 haengt hinter das Switch-Statement ohnehin ein `branch(brklab)`; Bau 2 mit `break;`: text +4).
  Ausserdem Reihenfolge der Kettenzuweisungen: `g9278 = g9276 = 0` (Original speichert 9276 zuerst), `g8d0e = g8d0c = 0` in `inifin` (Original 8D0C zuerst).
* **`opclass`:** `default: return;` statt `goto out` (Original `JR L1874` = der `jp cret`, nicht der OR von FL); die Befehlsfolge war gleich, nur das Sprungziel wich ab (fdiff maskiert Sprungziele < 4800 nicht, c2fnvgl normalisiert sie -- das war der Grund, warum es bei 0 Zeilen blieb).
* **`kwlook` (46DA), 0 Abweichungen:** Quellform mit EINEM `return (0)` (Marke `ret0:` im ersten `if`-Block) und `goto ret0` fuer alle anderen Fehlschlaege (gemessen: 17 -> 0 am Host mit c2xas); dazu die c1-Reihenfolge der Original-Bloecke:
  Klassenkette (`p >= ctab1` -> `goto chain`), kw-Zweig, `ct1`, `mn`, danach `chain:` (`p < ctab2` -> `ct1`, `p >= mnem` -> `mn`) und `dollar:` am Ende.  Varianten ohne diese Blockreihenfolge (alle `goto ret0` bei alter Reihenfolge) gaben 26.
* **`iniput` (40A4):** `goto fin;` statt des ersten `return;` und `fin: return;` hinter `*a = -1;` -> `JP L427A` wie im Original (der Gesamtbau bestaetigt, das Schnipsel-Ergebnis des Vierzehnten Schritts maskierte `cret`).
* **`symdump` (38B6):** die Widerspruchsfrage (Zeichenketten `0x%x`#2 vor `Number`, Block `Number`/`return` VOR dem Schleifenkoerper) loest eine Goto-Form: Koerper textlich zuerst, Ende `goto test;`, `test: if ((char *)++p < gc79e + 16) goto loop;`, danach `fprintf(Number)`.
  Der Koerper endet dann mit einem `jbr`, der Befehl vor dem Testetikett ist ein Sprung, also verschiebt `codemove()` den Testblock samt `Number`-Aufruf und `return` an den Eintrittssprung (statt `ivloop` die Schleife umzukehren).
  Gemessen am Host (c2 serienmaessig, c1-Text von `as_main`): `while`/`for(;;)`-Formen 14 Zeilen, Goto-Form 0 (Hand-c1-Texte A-F; nur die Form mit Eintrittssprung und Rueckspung auf dasselbe Testetikett gab 0).
* Verbrauch: 4 Schnipsel-Gastlaeufe, 3 Gesamtbauten (413 s, 413 s, 420 s); Bau 1 (35687/35798) zeigte noch `symdump`, `stderr`, die Tabellen-Defaults und die Kettenzuweisungen; Bau 2 (text +4) den `default: break;`-Fehler.
* `as` ist jetzt in `pipeline.XCC_GLEICH` (54 Programme, `XCC_STICHPROBE` leer), `tests/test_userspace_pipeline.py` angepasst; `pipeline.py --check as` OK, `pytest tests/test_hostc2.py tests/test_c2x_varianten.py tests/test_userspace_pipeline.py`: 20 passed, 1 skipped.

## Offen
1. Merge des Zweigs `us-wk-w7w` nach main (Entscheidung des Eigentuemers).
2. `adb` (letztes der 55 Programme ohne xcc-Bytegleichheit), Plan 52 Abschnitt 5c.
3. Die c2xas-Regeln `D` (Schritt 13) sind Lage-Modelle je einer Stelle, keine allgemeine Erklaerung des aelteren c2 (*Annahme*: dessen
   Blockanordnung wich ab; die Hypothesen der Schritte 10-11 erklaeren sie nicht).  Werkzeug fuer eine spaetere Klaerung: `doc/werkzeugkette/hostc2.md`.

Erledigte Punkte der frueheren Offen-Liste: alle (Schritte 12-15).
