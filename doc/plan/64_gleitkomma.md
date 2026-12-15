# Plan 64: Gleitkomma fuer MUTOS 8000 (`mutos-plus`)

Stand 2026-12-15.  Gilt nur im Branch `mutos-plus` (Plan 47 §2: Codeaenderung erlaubt, jede mit Test, der ohne sie rot ist; Kernel: Plan 60 Stufen 1-3).

## 1. Auftrag (Projektinhaber 2026-12-15)

MUTOS soll Gleitkomma rechnen koennen; gebraucht fuer `awk` und weitere V7-Programme, die heute nicht laufen (`random`, `units`, `bas`, `libm`,
`dc`/`bc` mit Bruechen; Plan 56 "Befund Gleitkomma").  **Einen Z8070 gibt es nicht und wird es in diesem Rechner nie geben.**  Die Umsetzung muss daher
**nicht Z8070-kompatibel** sein: sie muss nur dafuer sorgen, dass Programme Gleitkomma nutzen koennen.  Massstab ist, was die Werkzeugkette erzeugt
(`c1`, `as`) und die vorhandene libc erwartet (`ecvt`, `atof`, `fltpr`, `modf`, `ldexp`, `frexp`), nicht das Z8070-Handbuch.

## 2. Ausgangslage (*gemessen*, Fundstellen)

* Hardware/Emulator: keine EPU.  Ein EPA-Befehl loest den Trap "extended instruction" aus (gesicherter PC zeigt aufs zweite Wort,
  `doc/referenz/a5120_16.md` S2/S3); der Kernel macht daraus `SIGINS` (`kernel/c/trap.c`, Fall `1+USER`; nur die Probe `F009` wird ueberlesen).
* Kernel: rettet bereits einen Gleitkommazustand je Prozess (`u_fparea`, `u_fpsaved`, `savfp`/`restfp` in `kernel/plus/low.s`; ohne EPU wirkungslos).
* Compiler (Plan 56, gemessen 2026-12-07; Plan 63 §1a, 2026-12-15): `c1` erzeugt Gleitkommacode (`x*2`, `int`/`float`/`double`-Umwandlungen bauen;
  `c1` rettet bei Aufrufen `f`-Register mit `fldd`, `userspace/c1/c10.c:288`), **stuerzt aber an jeder Konstanten mit Dezimalpunkt** ("Fatal error in
  /usr/lib/c1").  *Annahme:* `c1` rechnet die Konstante selbst mit EPA-Befehlen um und stirbt an `SIGINS` -- dann behebt eine Emulation auch das.
* libc: `ecvt` und `atof` enthalten EPA-Befehle (`doc/userspace/wk_w8.md` Punkt 6: als Datenwort-Quellen gefuehrt, weil der Gast-`c1` sie nicht
  uebersetzt); es gibt keinen Gleitkomma-Emulator in der libc.

## 3. Loesungswege

| Weg | Inhalt | fuer | gegen |
|---|---|---|---|
| **K** Kernel-Emulation | Trap "extended instruction" -> Emulator im Kernel interpretiert den Befehl auf `u_fparea`, PC weiter | wirkt fuer **alle** Programme ohne Neubinden, auch Original-Binaries und den vorhandenen `c1`; libc unveraendert | Kernelplatz in Segment 0 (Schaetzung 2-4 KB, *Annahme*) |
| **L** libc-Emulation | `SIGINS`-Handler wie V7 `fptrap` | kein Kernelplatz | jedes Gleitkomma-Programm muss ihn binden; braucht Zugriff auf den Registerrahmen im Signal; hilft dem Original-`c1` nicht; langsamer |
| **S** Softfloat-Aufrufe | `c1` erzeugt `call fadd` usw. statt EPA-Befehlen | schnellste Ausfuehrung, kein Trap | grosser Umbau von `c1` (Codetabellen), libc-Glieder mit EPA neu schreiben |

Vorschlag: **K**, Entscheidung nach der Studie (S1-S4).

## 4. Arbeitspakete

| AP | Inhalt | Gastlauf | Abnahme |
|---|---|---|---|
| **S1** | **Befehlsumfang:** alle EPA-Befehle, die `c1` (Codetabellen `userspace/c1/table_z8k.s`, `c1*.c`) und `as` (Mnemonics, Kodierung) erzeugen koennen, und alle, die in der ausgelieferten libc stehen (`ecvt atof fltpr modf ldexp frexp gcvt`, Disassemblierung); je Befehl Kodierung (beide Worte), Operanden, gemeinte Wirkung, Flags, die danach ausgewertet werden (`fcp` + Sprung?). | nein (Host) | Tabelle in `doc/plus/gleitkomma.md` §1 |
| **S2** | **Zahlenformat und Register:** Format von `float`/`double` (aus den Konstanten von `c0`/`c1`/`as`, den Daten in `atof`/`ecvt`, z. B. `1.0`, `10.0`); Zahl und Breite der `f`-Register; Groesse von `u_fparea` und was `savfp`/`restfp` dort ablegen. | nein | §2 mit Belegen |
| **S3** | **Absturz von `c1` an Konstanten:** im Gast nachstellen (`y = 2.5`), mit dem Debugger zeigen, an welchem Befehl `c1` stirbt (EPA-Trap oder anderer Fehler). | ja, kurz | §3; Annahme aus §2 bestaetigt oder widerlegt |
| **S4** | **Entwurf und Platz:** Weg K/L/S begruenden; bei K: Einhaengepunkt im Trap, Groesse des Emulators (Schaetzung aus S1), Platz in Segment 0 (nach Plan 61 M0b, `doc/plus/speicher_seg0.md`), Laufzeit je Befehl; Teststrategie (Rechentests gegen bekannte Werte, `printf("%f")`, `c1` mit `2.5`, `random`, `awk`). | nein | §4 Entscheidungsvorlage fuer den Projektinhaber |
| **U1..** | Umsetzung nach Entscheidung (eigene APs, je Befehlsgruppe ein Schritt mit Tests; Kernel: Plan 60 Stufe 1/2 je Schritt, Stufe 3 am Ende). | ja | |

Zusammenhang: Plan 63 (`fltused`/`ffltpr`) liefert die Bindeseite: Programme ohne Gleitkomma binden den Platzhalter, Programme mit Gleitkomma die echte
Ausgabe -- deren Laufzeittest (`%f` mit richtigen Ziffern) gehoert hierher.  Plan 56 (V7 vollstaendig): `awk`, `random` usw. nach U.

## 5. Stand

| AP | Stand | Datum | Commit |
|---|---|---|---|
| S1-S4 | in Arbeit (Sonnet-Agent) | 2026-12-15 | |
| U | offen (nach Entscheidung) | | |
