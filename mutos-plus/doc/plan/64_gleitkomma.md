# Plan 64: Gleitkomma fuer MUTOS 8000 (`mutos-plus`)

Stand 2026-12-17: **abgeschlossen** (U1-U6 fertig).  Gilt nur im Branch `mutos-plus` (Plan 47 §2: Codeaenderung erlaubt, jede mit Test, der ohne sie rot ist; Kernel: Plan 60 Stufen 1-3).

## 1. Auftrag (Projektinhaber 2026-12-15)

MUTOS soll Gleitkomma rechnen koennen; gebraucht fuer `awk` und weitere V7-Programme, die heute nicht laufen (`random`, `units`, `bas`, `libm`,
`dc`/`bc` mit Bruechen; Plan 56 "Befund Gleitkomma").  **Einen Z8070 gibt es nicht und wird es in diesem Rechner nie geben.**  Die Umsetzung muss daher
**nicht Z8070-kompatibel** sein: sie muss nur dafuer sorgen, dass Programme Gleitkomma nutzen koennen.  Massstab ist, was die Werkzeugkette erzeugt
(`c1`, `as`) und die vorhandene libc erwartet (`ecvt`, `atof`, `fltpr`, `modf`, `ldexp`, `frexp`), nicht das Z8070-Handbuch.

## 2. Ausgangslage (*gemessen*, Fundstellen)

* Hardware/Emulator: keine EPU.  Ein EPA-Befehl loest den Trap "extended instruction" aus (gesicherter PC zeigt aufs zweite Wort,
  `doc/referenz/a5120_16.md` S2/S3); der Kernel macht daraus `SIGINS` (`mutos-plus/kernel/c/trap.c`, Fall `1+USER`; nur die Probe `F009` wird ueberlesen).
* Kernel: rettet bereits einen Gleitkommazustand je Prozess (`u_fparea`, `u_fpsaved`, `savfp`/`restfp` in `mutos-plus/kernel/asm/low.s`; ohne EPU wirkungslos).
* Compiler (Plan 56, gemessen 2026-12-07; Plan 63 §1a, 2026-12-15): `c1` erzeugt Gleitkommacode (`x*2`, `int`/`float`/`double`-Umwandlungen bauen;
  `c1` rettet bei Aufrufen `f`-Register mit `fldd`, `mutos-plus/userspace/c1/c10.c:288`), **stuerzt aber an jeder Konstanten mit Dezimalpunkt** ("Fatal error in
  /usr/lib/c1").  *Annahme:* `c1` rechnet die Konstante selbst mit EPA-Befehlen um und stirbt an `SIGINS` -- dann behebt eine Emulation auch das.
* libc: `ecvt` und `atof` enthalten EPA-Befehle (`doc/userspace/wk_w8.md` Punkt 6: als Datenwort-Quellen gefuehrt, weil der Gast-`c1` sie nicht
  uebersetzt); es gibt keinen Gleitkomma-Emulator in der libc.

## 3. Loesungswege

| Weg | Inhalt | fuer | gegen |
|---|---|---|---|
| **K** Kernel-Emulation | Trap "extended instruction" -> Emulator im Kernel interpretiert den Befehl auf `u_fparea`, PC weiter | wirkt fuer **alle** Programme ohne Neubinden, auch Original-Binaries und den vorhandenen `c1`; libc unveraendert | Kernelplatz in Segment 0 (Schaetzung 2-4 KB, *Annahme*) |
| **L** libc-Emulation | `SIGINS`-Handler wie V7 `fptrap` | kein Kernelplatz | jedes Gleitkomma-Programm muss ihn binden; braucht Zugriff auf den Registerrahmen im Signal; hilft dem Original-`c1` nicht; langsamer |
| **S** Softfloat-Aufrufe | `c1` erzeugt `call fadd` usw. statt EPA-Befehlen | schnellste Ausfuehrung, kein Trap | grosser Umbau von `c1` (Codetabellen), libc-Glieder mit EPA neu schreiben |

Entschieden: **K** (§3a).

## 3a. Vorgaben des Projektinhabers (2026-12-15) und Folgen fuer den Entwurf

* **Weg K** (Emulation im Kernel) ist gesetzt.
* **Funktion vor Geschwindigkeit:** "gut waere, wenn es ueberhaupt funktioniert"; die Laufzeit je Befehl ist zweitrangig.
* **Es muss in den knappen Speicher passen** (Segment 0; Reserve aus Plan 61 M0b).
* **C oder Assembler** ist zu entscheiden; historisch wurden solche Emulatoren meist in Assembler geschrieben (V7 PDP-11: `fptrap` in Assembler).

Folgerungen fuer S4 (*Annahme*, durch S1/S2 zu belegen):
* **Kern in Assembler.**  Die Mantisse eines `double` ist breiter als 32 Bit; der MUTOS-`cc` kennt keinen 64-Bit-Typ, C muesste Ueberlaeufe muehsam
  nachbilden (`long`-Hilfsaufrufe, `csv`/`cret` je Funktion) und waere deutlich groesser.  Der Z8001 hat dafuer passende Befehle: Vierfachregister
  `rq`, `MULTL` (32x32 -> 64), `DIVL` (64/32), `ADC`/`SBC`, `SLLL`/`SRLL`/`SDAL`.  Ein kleiner Verteiler (Befehl dekodieren, Operanden holen,
  Register in `u_fparea`) darf in C sein, wenn er dadurch nicht groesser wird -- S4 vergleicht beides mit einer Schaetzung.
* **Vereinfachungen zugunsten der Groesse** (Entscheidungsvorlage): nur eine interne Rechenbreite (`double`), `float` nur beim Laden/Speichern
  umgewandelt; kein Denormal, keine NaN/Unendlich (Unterlauf -> 0, Ueberlauf und Division durch 0 -> `SIGFPT`); eine Rundungsart (zum Naechsten
  oder Abschneiden, was kleiner ist, mit Begruendung).
* **Pruefung ohne Hardware-Referenz:** ein Host-Modell (Python) desselben Algorithmus und Formats; Gasttests vergleichen jedes Ergebnis bitgenau mit
  dem Modell, das Modell selbst wird gegen Python-`float` mit bekannter Toleranz geprueft.

## 3b. Entscheidungen des Projektinhabers (2026-12-15, nach der Studie)

1. **Alles in Assembler**, auch der Verteiler; nur der kurze Haken in `trap.c` ist C.  Gesamtgroesse **hoechstens 2 KB**.
2. Rechenbefehle runden **zum Naechsten**.  Ziel ist "bei Gleichstand zur geraden Zahl" (IEEE): dann ist jedes Ergebnis direkt mit Python-`float`
   vergleichbar; "Halbe nach oben" nur, wenn die Messung zeigt, dass es sonst nicht passt.
3. Grundzustand der Rundungsart fuer Wandlungen: `rz` (Abschneiden).
4. Ueberlauf, Division durch 0 und Operanden mit Exponent `7FF` -> `SIGFPT`; Unterlauf -> 0.
5. Umfang: nur die Mussmenge (`mutos-plus/doc/gleitkomma.md` §1.3); alles andere bleibt `SIGINS` (auch `fabs fint fsqr`).
6. Reihenfolge: **vor** dem Plattencache (Plan 61 M7).
7. Die beiden `c1`-Fehler (`i = (a == b)`, `float`-Anfangswerte) werden getrennt behoben (offene Punkte in `mutos-plus/doc/fltused.md` §7).

## 3c. Festlegungen nach U1 (2026-12-15)

1. **`user` wird im `u`-Bereich als `user XOR 2` abgelegt:** ein genullter Bereich bedeutet dann `rz`.  `exec` muss nur loeschen, und jeder Prozess mit
   genulltem `u` ist richtig vorbelegt; `fldctl` und `fsetmode` rechnen beim Lesen und Schreiben um, das Programm sieht weiter den Wert 2.
2. Exponent `7FF`: nur Rechnen und Wandeln gibt `SIGFPT`; Bewegen, Negieren, Vergleichen pruefen nicht.
3. Eine errechnete Null ist immer `+0`; Operanden mit Exponentfeld 0 gelten als 0.  `fneg` kippt nur das Vorzeichen.  Ein Ergebnis, das IEEE als Denormal
   oder gerade noch auf die kleinste normale Zahl runden wuerde, kann daher 0 sein (*gemessen*: 2 von 240 000 Zufallsrechnungen gegen den Host).
4. Ungerade Operandenadresse: der Emulator verhaelt sich wie ein gewoehnlicher Wortzugriff des Programms (in U2 messen), keine eigene Pruefung; das Modell
   wird danach angeglichen.
5. `fsubs`/`fdivs` (Operand `float`) duerfen mit, solange sie keinen eigenen Code kosten.

## 3d. `libm` und `modf` (Entscheidung des Projektinhabers 2026-12-15)

* **Der Emulator wird nicht erweitert:** die Maschinenbefehle `fabs fint fsqr` bleiben `SIGINS`.  `fabs() sqrt() floor() ceil()` kommen als C-Funktionen aus
  der V7-`libm` (`original/unix-v7/usr/src/libm`).
* **`modf` wird beim Bau der `libm` mit behoben (U6):** das MUTOS-`modf` wandelt ueber eine 64-Bit-Ganzzahl (`fldiq`) und gaebe ab `|x| >= 2^63` `SIGFPT`,
  damit auch `floor`/`ceil`.  Ab `2^52` hat ein `double` keine Nachkommastellen: dann ist der ganze Teil `x` selbst und der Bruchteil 0.

## 4. Arbeitspakete

| AP | Inhalt | Gastlauf | Abnahme |
|---|---|---|---|
| **S1** | **Befehlsumfang:** alle EPA-Befehle, die `c1` (Codetabellen `mutos-plus/userspace/c1/table_z8k.s`, `c1*.c`) und `as` (Mnemonics, Kodierung) erzeugen koennen, und alle, die in der ausgelieferten libc stehen (`ecvt atof fltpr modf ldexp frexp gcvt`, Disassemblierung); je Befehl Kodierung (beide Worte), Operanden, gemeinte Wirkung, Flags, die danach ausgewertet werden (`fcp` + Sprung?). | nein (Host) | Tabelle in `mutos-plus/doc/gleitkomma.md` §1 |
| **S2** | **Zahlenformat und Register:** Format von `float`/`double` (aus den Konstanten von `c0`/`c1`/`as`, den Daten in `atof`/`ecvt`, z. B. `1.0`, `10.0`); Zahl und Breite der `f`-Register; Groesse von `u_fparea` und was `savfp`/`restfp` dort ablegen. | nein | §2 mit Belegen |
| **S3** | **Absturz von `c1` an Konstanten:** im Gast nachstellen (`y = 2.5`), mit dem Debugger zeigen, an welchem Befehl `c1` stirbt (EPA-Trap oder anderer Fehler). | ja, kurz | §3; Annahme aus §2 bestaetigt oder widerlegt |
| **S4** | **Entwurf und Platz:** Weg K/L/S begruenden; bei K: Einhaengepunkt im Trap, Groesse des Emulators (Schaetzung aus S1), Platz in Segment 0 (nach Plan 61 M0b, `mutos-plus/doc/speicher_seg0.md`), Laufzeit je Befehl; Teststrategie (Rechentests gegen bekannte Werte, `printf("%f")`, `c1` mit `2.5`, `random`, `awk`). | nein | §4 Entscheidungsvorlage fuer den Projektinhaber |
| **U1** | **Host-Modell** `tools/plus/fpmodell.py` (bitgenau derselbe Algorithmus wie der Emulator) und Testvektoren; Modell gegen Python-`float`/`fractions` geprueft (Zufall, Rundungsgleichstand, Ausloeschung, Exponentengrenzen, Wandlungen). | nein | schneller pytest gruen |
| **U2** | **Haken, Verteiler, Bewegungen:** Haken in `trap.c` (unter `-DPLUSCFG`), Verteiler in Assembler (neues Modul in `mutos-plus/kernel/asm/`), Registersatz in `u_fparea` (bei `exec` geloescht, `fork` kopiert), `fld fldd flds fclr fneg fnegd fnegs fcpfx fcpzx fldctl fsetmode`. Vorher messen: Versatz von r8..r14 im `csv`-Rahmen von `trap()`. | ja | Gastvektoren bitgleich dem Modell; unbekannte Befehle weiter `SIGINS`; Plan 60 Stufe 1+2 |
| **U3** | **Rechenwerk:** `fadd fsub fmul fdiv` (Register- und Speicherformen, d/s) und Wandlungen `fldil fldiq`; `SIGFPT`-Faelle. | ja | wie U2, je Befehl >= 2000 Zufallspaare; ein verdorbener Emulator wird rot; Stufe 1+2 |
| **U4** | **Anwendung:** `c1` mit `y = 2.5`, `printf("%f %e %g")` (mit Plan 63), `atof`/`ecvt`/`modf`/`frexp`/`ldexp`, zwei Prozesse mit Gleitkomma zugleich, `fork`/`exec`; Laufzeit je Befehl messen. | ja | Ausgaben gleich den Sollwerten |
| **U5** | **Abschluss:** Stufe 3 mit Lagekontrolle, `test_plus_cpa*`, Doku (`gleitkomma.md`, `speicher_seg0.md`, `abweichungen.md`), Groesse und Stapeltiefe gemessen. | ja | alles gruen; Emulator <= 2 KB |
| **U6** | **`libm`:** V7-`libm` fuer MUTOS bauen (bisher blockiert, Plan 56), `modf` fuer grosse Werte beheben (§3d). | ja | Funktionen gegen Python mit angegebener Toleranz; `modf`/`floor`/`ceil` bei `2^52`, `2^63`, `1e300`, auch negativ: ohne Behebung rot, mit Behebung gruen |

Zusammenhang: Plan 63 (`fltused`/`ffltpr`) liefert die Bindeseite: Programme ohne Gleitkomma binden den Platzhalter, Programme mit Gleitkomma die echte
Ausgabe -- deren Laufzeittest (`%f` mit richtigen Ziffern) gehoert hierher.  Plan 56 (V7 vollstaendig): `awk`, `random` usw. nach U.

## 5. Stand

| AP | Stand | Datum | Commit |
|---|---|---|---|
| S1-S4 | **fertig** (Studie `mutos-plus/doc/gleitkomma.md`; Entscheidungen fuer den Inhaber in §4.9) | 2026-12-15 | siehe `git log` ("Plan 64 S1-S4") |
| U1 | **fertig** (`tools/plus/fpmodell.py`, `tests/test_plus_fpmodell.py`, 22 Tests gegen Python-`float`; Befehlsebene `step`, Vektorgeneratoren) | 2026-12-15 | siehe `git log` ("Plan 64 U1") |
| U2 | **fertig** (`mutos-plus/kernel/asm/fpemu.s` 1002 B, Haken in `trap.c`; Host-Harness gegen das Modell, Gastjob `fp` gleich dem Modell, auf dem M0b-Kernel rot; Stufe 1 und 2; Text +1034 B, Reserve 4 176 B; SIGBUS im Gast nicht ausloesbar, nur Host; Befunde in `gleitkomma.md` §5) | 2026-12-16 | siehe `git log` ("Plan 64 U2") |
| U3 | **fertig** (`fpemu.s` 1 968 B + Haken 32 B = 2 000 B, Grenze 2 048 B; Host: 2 000 und mehr Faelle je Befehlsform bitgleich zum Modell, 12 Verderbungen rot; Gast: Job `fpa` 16 Gruppen zu 2 000 Faellen gleich dem Modell, auf `plus-u2` rot; Stufe 1 und 2 gruen; Reserve 3 210 B; Aenderung am Modell in `gleitkomma.md` §6) | 2026-12-16 | siehe `git log` ("Plan 64 U3") |
| U4 | **fertig** (Befunde und Zahlen: `mutos-plus/doc/gleitkomma.md` §7; `c1` mit Dezimalkonstanten, `printf %f %e %g` gleich dem V7-Modell in 690 von 690 Ausgaben, libc-Funktionen, drei Programme zugleich, Swap mit lebenden Registern (86 Swap-Schreib-, 82 -Leseanforderungen), Signale, Zeit je Befehl, keine Kosten ohne Gleitkomma; vier `c1`-Fehler behoben, Selbstbau-Fixpunkt gruen; `modf >= 2^63`, `frexp(-0.0)`, `ldexp`-Unterlauf nur festgehalten) | 2026-12-16 | siehe `git log` ("Plan 64 U4") |
| U5 | **fertig** (2026-12-17; Kandidat `plus-u3`, 38 912 B, sha256 `54d3dfc0...0088`, Text+Daten 38 688 B, Emulator 2 000 B, Reserve 3 210 B).  **Stufe 3 mit Lagekontrolle** (`work/u5/s3c.log`, allein auf dem Rechner, 3 369 s): Kandidat 99 von 100 gruen; Lagevarianten pad2/16/64/256 je 44 Tests, 0 Abweichungen; Kontrolle `f8lage` rot (Haenger bei `la_swap`), also gefunden; `xcc` 11 von 11 bytegleich (dd/ed gegen die unveraenderten Quellen), `erg` 59 von 59; `fpa` 16 x 2 000 Faelle gleich dem Modell.  Einzige Abweichung `bau_fix`: der Baum enthaelt inzwischen Plan 62 O2, der Selbstbau liefert K1 = K2 = `978b421c...` (= `plus-o2`, "FIXPUNKT: ja"), nicht den Kandidaten `plus-u3`; siehe `kregress.md` §14.  **CP/A-Suite** auf `plus-u3`: 209 bestanden, 1 uebersprungen, 1 fehlgeschlagen (`test_plus_seg0.py::test_reserve_unberuehrt_und_postfach_umgezogen`: fordert Reserve >= 4 096 B, `plus-u3` hat 3 210 B, die Grenze des Tests mit Auffuellung ergibt 2 986 B; Absicht, wird mit Plan 65 L1 gruen).  Funde und Behebungen von U5: Fixpunkt-Marker je Diskette, xcc gegen Originalquellen, Kontrolle `f8lage` in der heutigen Lage (`kregress.md` §14) | 2026-12-17 | `80ad14f` und dieser Abschluss |
| U6 | **fertig** (`libm.a` mit 16 V7-Quellen und allen Funktionen, 268 Faelle gegen mpmath in den Toleranzen; `modf` ab 2^52 ohne `SIGFPT`, damit `floor`/`ceil`/`printf` ab 2^63; `frexp(-0.0)` und `ldexp`-Bereich repariert; `long`-Verschiebefehler des `cc` untersucht, nicht behoben; Befunde `mutos-plus/doc/gleitkomma.md` §8) | 2026-12-16 | siehe `git log` ("Plan 64 U6") |
