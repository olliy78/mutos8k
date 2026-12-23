# 1. Einleitung

## 1.1 Ziel

Am Ende dieses Buchs hast du

* alle **55 Programme** der Originaldisketten `root`, `cmd`, `bin` und `usr` (11 + 34 + 3 + 7) **im Gast** aus den
  rekonstruierten Quellen gebaut, und jedes ist byteidentisch mit seinem Original;
* den **Kernel** `mutos_1216` im Gast gebaut (36352 Byte, 0 Byte ungleich), ebenfalls ohne Schritt auf dem Wirt zwischen Quelle
  und `ld`-Ergebnis;
* diesen Kernel **ohne Wirt** (mit dem UDOS-Programm `MKERN`) auf die UDOS-Ladediskette gebracht und davon gebootet;
* einen eigenen Satz **Systemdisketten** aus leeren Disketten angelegt (Kapitel 9).

Der Weg ist der von Plan 52 (Werkzeugkette) und dem Selbsthosting-Beweis W9; die Berichte stehen in Kapitel 8.5.

## 1.2 Byteidentitaet als Beweisstandard

Dieses Projekt rekonstruiert, es beschreibt nicht nur.  Eine Rekonstruktion gilt als erreicht, wenn die **Originalwerkzeuge**
(`cc -O`, `as -u`, `ld -s`) aus der rekonstruierten Quelle genau die **Bytes des Originals** erzeugen.  Deshalb endet jeder
Bauschritt in diesem Buch mit einem Vergleich gegen das Original (Kapitel 6).  "Gleich" heisst: ganze Datei, Byte fuer Byte
(`cmp`, 0 Bytes ungleich).  Wer einen Schritt nachbaut und eine abweichende Laenge oder ein abweichendes Byte findet, hat
einen Befund, keinen Erfolg.

Die Berichte nennen die Klassen G (Datei bytegleich), E, A (Glieder der `libc.a`, die nur in der Symboltabelle abweichen);
im Buch zaehlt nur G fuer die Programme.  Wo etwas **nicht** G ist, steht es in 6.6.

## 1.3 Was "from scratch" hier heisst

Es faengt nicht bei null an.  Der Gast ist ein laufendes MUTOS 8000 von den Originaldisketten; dessen Werkzeuge bauen den
Rest.

| Kommt von den Originaldisketten (Ausgangspunkt) | Wird neu gebaut |
|---|---|
| Maschine, UDOS-Ladediskette mit Kernel und `mutos_io` | alle 55 Programme (auch `cc cpp c0 c1 c2 as ld`) |
| `root` (Shell `sh`, `cat`, `ls`, `mount`, `umount`, `sync`, ...) | `xcc` (Stufe 0, aus `cc.c`) |
| `usr` mit `cc cpp c0 c1 c2 as ld`, Header, `lib/libc.a` | die c2x-Varianten (aus den c2-Quellen) |
| `cmd` mit `ar`, `cmp`, `dd`, `echo`, `wc` ... | `libc_alt0.a` je Programm (`as -u` + `ar r`) |
| | der Kernel `mutos_1216` |

Das **Henne-Ei-Problem** ist damit offen benannt: die ersten Programme werden von den Originalen `cc/c0/c1/c2/as/ld`
gebaut.  Dass die *im Gast gebauten* Werkzeuge dasselbe leisten, ist der Selbsthosting-Beweis W9a/W9b: Disketten, deren
`cc cpp c0 c1 c2 as ld ar nm size strip` und 11 Root-Programme die im Gast gebauten Binaries sind, bauen **dasselbe**
(Kernel 230/230 Funktionen, `xccalle` 55/55) -- *gemessen*, aber mit vom **Wirt** getauschten Disketten (`w9.py bau`,
Kapitel 6.5).  Dasselbe gilt mit Systemdisketten, die **im Gast** aus leeren Disketten entstanden sind (*gemessen*, Kapitel 9).

Zwei Dinge bleiben bewusst Originale: der **Boot-Pfad** (U880-Seite `mutos_io`, Ladediskette) und -- fuer die Programme des Buchs -- die **`libc.a`** auf `usr`
(Glieder, die `libc_alt0.a` per `ar x` von dort uebernimmt, Kapitel 5.3); die eigene `libc.a` von Kapitel 9 ist seit W8b bytegleich.

## 1.4 Aufbau eines Schritts

Jeder Schritt dieses Buchs hat dieselben fuenf Teile:

1. **Warum** -- was der Schritt leistet und warum er so aussieht.
2. **Disketten** -- welche Diskette in welches Laufwerk kommt.
3. **Befehle** -- exakt, so wie die Werkzeuge sie tippen.
4. **Erwartet** -- Ausgabe oder Prompt, Dauer (gemessen).
5. **Pruefen** -- woran du merkst, dass der Schritt gelungen ist.

## 1.5 Wie die Zahlen zu lesen sind

Zeiten sind **Gastzeiten** des Emulators (Wanduhr eines Boots), sofern nicht "Wand" dabeisteht.  Auf der echten
A5120.16 sind sie *nicht gemessen*.  Die Zeittafel steht in 8.2.
