# K2: `xdeny` fuer alle Gruppenbuchstaben in c2x (Gastbau, Abnahme)

Stand 2026-12-10.  Plan 52, Abschnitt 5c Punkt 4, Paket K2 (Vorschlag in `wk_k1.md`).  Branch `us-wk-k2` (von main 50681ce).
*Gemessen* = mit genanntem Befehl; sonst *Annahme*.  Alle Gastlaeufe mit `K1520EMU=/home/olliy/projects/a5120emu`, `python3 -I`.

**Ergebnis:** Patch `wk_k1_xdeny.patch` ist drin (`mutos8000/userspace/c2/c20.c`), `KEIN_XDENY` ist leer.  Alle 12 c2x-Varianten sind neu gebaut;
jede lehnt die Buchstaben fremder Gruppen mit Meldung und Exit 1 ab; ohne Schalter gleich dem ausgelieferten c2; alle 55 Programme der
`XCC_GLEICH` mit `xcc` bytegleich (`xccalle`), Kernel mit `gesamtbau.py --xcc` bytegleich und bootet.

## 1. Patch

`git apply doc/userspace/wk_k1_xdeny.patch` (sauber), `c2gegen.py tokcheck`: `c20.c f52f21b0... OK`, `c21.c db0f37eb... OK` (Standardtokenstrom unveraendert).
Wirkung: `xdeny()` ist immer definiert; je `#ifndef C2X_ED/CPP/C1/K/AS` werden `E`; `P`; `1 2 B M H`; `K`; `D` abgelehnt (zusaetzlich zu den schon
abgelehnten `f h i j`, `y`, `b l`, `V`).  `tests/test_c2x_varianten.py`: `KEIN_XDENY = ()`; `pytest -q -m "not gast"` fuer `test_c2x_varianten test_c2_tokcheck
test_userspace_pipeline test_hostc2`: 23 bestanden.

## 2. Neubau aller c2x-Varianten

Es sind **12** Varianten (`VARIANTEN` in `c2gegen.py`, mit `c2xas` seit W7w), nicht 11.  Je Variante `c2gegen.py var V` und
`pipeline.py bau c2 --c2emu --libc alt --quelle V=mutos8000/userspace/c2/work/var/V` (`timeout -k 30 1000`), **je ca. 11-12 min** (nicht 6), gesamt 2 h 22 min.
Kein Bauabbruch, **kein `symbol table overflow`** (auch nicht bei `c2xed`, `c2xall`): die ED/CPP-Pruefungen mussten nicht umgelegt werden.

| Variante | vorher (B) | nachher (B) | Differenz |
|---|---|---|---|
| c2x | 23226 | 23320 | +94 |
| c2xld | 23708 | 23802 | +94 |
| c2xcc | 24048 | 24144 | +96 |
| c2xc0 | 23418 | 23512 | +94 |
| c2xcv | 24352 | 24448 | +96 |
| c2xed | 28068 | 28150 | +82 |
| c2xcpp | 28490 | 28572 | +82 |
| c2xc1 | 34434 | 34494 | +60 |
| c2xk | 25854 | 25936 | +82 |
| c2xhz | 23562 | 23656 | +94 |
| c2xas | 26022 | 26104 | +82 |
| c2xall | 24722 | 24816 | +94 |

"Vorher" = Dateien im Hauptbaum `mutos8000/userspace/c2/work/bau/*_c2.bin` bei Start.  Das Bild waechst um 60-96 B (*Annahme*: die zusaetzlichen Vergleiche in `xparse`).  Die 64-KB-Grenze wird nirgends beruehrt (alle Folgebaeue unten laufen).

## 3. Abnahme

### 3a. Fremde Buchstaben enden mit Fehler (Gast)
Skript im Gast (`/mnt/V -x<Buchstabe> c5 out`, Ausgang ueber `if ...; then ... else ... fi`, weil `echo $?` in dieser Sitzung keine Datei lieferte), Eingabe
`echo.s0` (1257 B Ausgabe des ausgelieferten c2).  Ergebnis in **allen 12 Varianten**:
* **ohne Schalter**: Ausgabe `==` Ausgabe des ausgelieferten `/usr/lib/c2`, Exit 0;
* **eigener Gruppenbuchstabe** (ld `f`, cc `y`, c0 `b`, cv `V`, ed `E`, cpp `P`, c1 `1`, k `K`, as `D`, all `f`): Exit 0 (Ausgabe 1257 B; bei cc `y` und cpp `P` 1266 bzw. 1278 B, weil die Regel greift);
* **fremde Buchstaben** je Variante drei bis fuenf (`E P 1 K D f y b V`, je nach Variante verschieden): jeweils `c2x: switch -x<c> needs a c2x variant with its rule group`, **Exit != 0**.
Beispiele: `c2x -xE`, `c2xld -xK`, `c2xcc -xP`, `c2xc0 -x1`, `c2xcv -xb`, `c2xed -xD`, `c2xcpp -xE`, `c2xc1 -xP`, `c2xk -xD`, `c2xhz -x1`, `c2xas -xK`, `c2xall -xD`.
`c2xhz` hat keine eigene Buchstabengruppe (Spaetpass ohne Schalter); dort lehnen `1 K E` ab.

### 3b. Regression ohne Schalter (Gast)
`c2gegen.py lauf ... --s0 --kurz --auto --null` je Programm mit **seiner** Variante (`c2x_variante`; ab K2 noetig, weil c2xall fremde Buchstaben jetzt ablehnt),
73 Module: **72 von 73 `no-flag run SAME as shipped c2`**.  Abweichend: **`sh/fault`** unter `c2xc1`: 4253 gegen 4244 B (Zeile 328: `dec r13,#1` statt `djnz`).  Das ist **nicht
durch den Patch verursacht**: der Binary vom Start (`c2xc1_c2.bin` vor K2) liefert dieselben 4253 B, die Grundvariante `c2x` (alt und neu) liefert 4244 B = gleich.
Das Modul gehoert zu den bekannten Host/Gast-Paaren (`hostc2.md`); `sh` wird mit `xcc` dennoch bytegleich (3c; *Annahme*: weil der Bau `fault` mit den
Schaltern des Programms uebersetzt).  *Annahme:* die R1-Gruppe der c1-Variante greift ohne Schalter bei `fault`; nicht weiter verfolgt.
Eine Leerdatei `gegen/c1/table_z8k.s0` (0 B, Altlast von W6) laesst den ausgelieferten c2 endlos laufen; ich habe sie in der Arbeitskopie beiseite gelegt (nicht committet).
`c2gegen.py xpush ... --regeln <xcc.REGELN> --extra R3,R33,R39` am Host auf den neuen `.sn`: **71 gleich, 2 abweichend** (`cpp.cpp` Zeile 259, Reihenfolge R102, bekannt aus K1; `sh.fault`).

### 3c. Programme mit `--xcc` (Befehl `pipeline.py xccalle`)
* Stichprobe `--nur echo,ed,cpp,c1,od,ld,as,adb,sh`: **9 von 9 BYTE-IDENTICAL** (echo 2152, ed 11456, cpp 16366, c1 35758, od 5536, ld 10710, as 35798, adb 27754, sh 18280 B, `sh` mit `--variante v7fix`).
* Rest `--nur <die uebrigen 46 der XCC_GLEICH>`: **46 von 46 BYTE-IDENTICAL**.
* Zusammen **55 von 55** (`xccalle` ueber die ganze `XCC_GLEICH`, in zwei Laeufen: ca. 1 h und 1 h 10 min).

### 3d. Kernel
`gesamtbau.py --arbeit <tmp> --uebersetzen --xcc --stufe 1 --boot`: **230 von 230 Funktionen, `Gesamt: BYTEGLEICH (0 Byte ungleich)`**, Text 34650 / Daten 1638 B = Original,
Boot-Test ok (`ls`, Pipeline, `cc -c`, ...).  Der Kernelweg nutzt `c2xk` mit `-XK`.

## 4. Ablage der neuen Binaries
Im Worktree `mutos8000/userspace/c2/work/bau/<V>_c2.bin` (nicht versioniert, `work/` ist ignoriert).  Zum Zusammenfuehren nach
`<main>/userspace/c2/work/bau/` kopieren (die Hauptsitzung erledigt das):
`c2x c2xld c2xcc c2xc0 c2xcv c2xed c2xcpp c2xc1 c2xk c2xhz c2xas c2xall` jeweils `_c2.bin`.  md5 (erste 12 Stellen):
c2x df3668cc3c84, c2xld 12fd383a85b4, c2xcc aab79e4c35ef, c2xc0 76c9cd611ee9, c2xcv e511679a71f5, c2xed 5c0b503d2212, c2xcpp 25caeaad2716,
c2xc1 1575851818ba, c2xk bd8c6d4fe37f, c2xhz f5b8a3fa1ded, c2xas b55aadcf2b05, c2xall 95e714717526.
(Die `*.bin` ohne `_c2` im selben Ordner sind Zwischenstufen und wurden nicht angefasst; die Pipeline liest nur `*_c2.bin`.)

## 5. Offen / Hinweise
* `sh/fault` unter `c2xc1` ohne Schalter 9 B groesser als der ausgelieferte c2 (vorher schon so, siehe 3b); fuer die Bytegleichheit von `sh` ohne Folgen.
* Das Variantenbauen dauert 12 min je Variante; ein Schleifenskript mit `timeout -k 30 1000` je Bau genuegt (kein Haengen beobachtet, auch `c2xall` nicht).
* Die Abnahme 65/65 aus W10aq hat inzwischen 73 Module (as-Module aus W7w, `c1/table_z8k.s0` leer ausgenommen).

## Geaenderte Dateien
`mutos8000/userspace/c2/c20.c` (Patch), `tests/test_c2x_varianten.py` (`KEIN_XDENY = ()`), `doc/userspace/wk_k2.md`.
