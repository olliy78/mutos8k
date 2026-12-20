# Plan 54d: Das BSS-Lage-Problem des Swap-Lasttests (`mutos-plus`)

Stand 2026-12-10, **erledigt** (§4).  Befund und Verdacht: `mutos-plus/doc/gastbau.md` §16 (dort die Messtabelle).  Aussagen sind *gemessen*, *abgeleitet* oder *Annahme*.

## 1. Ziel

Die **Ursache** finden, warum der Swap-Lasttest (`test_plus_cpa_k65.py::test_wurzel_format0/1`) von der Lage der BSS-Objekte abhaengt, und sie **beheben**, so dass der Kernel unabhaengig von der BSS-Lage besteht.  Die Kerneluntergrenze `gastbau.py`-Warnung bei BSS-Beginn != 8FD8H darf danach entfallen.

## 2. Vorgehen (Vorschlag)

1. **Reproduktion:** `mutos-plus/disks/gebaut/mutos_1216.plus-k9-5` (haengt) und `.plus-k9-5b`/`.plus-f4` (besteht); Test oder ein kleines Gastprogramm, das das Haengen schnell ausloest (kuerzer als `test_plus_cpa_k65`).
2. **Haltezustand untersuchen:** `k1520dbg` (nur auf Kopien, `--rw` nie auf `disks/`): `runq`, `proc[]` (Zustand, `p_link`), `runrun`, `swapmap`, `curpri`; welche Verkettung ist falsch?
3. **Schreibzugriffsueberwachung** auf die betroffenen Woerter (`runq`, ...) im hangenden Kernel: wer schreibt wann falsch?  Vergleich mit dem bestehenden Kernel an denselben Programmpunkten.
4. **Ursache** im Quelltext (`mutos-plus/kernel/c`, Vergleich mit dem Original unter `mutos8000/kernel/asm/ref`, V7-Quelle `original/unix-v7`, und `main`): Feldueberlauf, falsche Adresse, Zeiger auf Mailbox/Tabelle, 16-KB-Fenstergrenze, Alignment.
5. **Behebung** nur unter `-DPLUSCFG` (der Rundlauf ohne den Schalter muss bytegleich bleiben) -- ausser die Ursache steckt im Original (dann zusaetzlich Eintrag in `doc/system/bekannte_fehler.md` auf `main`, ueber einen eigenen temporaeren Worktree wie bei F7, nie `git add -A`).
6. **Nachweis:** der urspruengliche haengende Bau (`-k9-5`, BSS 8FD8H ohne Umstellung) besteht mit dem Fix; Layoutvarianten (BSS +16 B, +32 B, +2 B) bestehen; Suite und Fixpunkt.

## 3. Randbedingungen

* Quellen auch auf `main` pruefen (Rekonstruktion der Originalquellen).  Kernel-C ist K&R wie `cc` der MUTOS-Toolchain.
* Kernelkennzeichenkette `MUTOS-PLUS 1.0 2` bei `023EH` und die Pruefungen in `build.py --check` / `gastbau.py` bleiben.
* Speicherregeln: BSS-Ende < `D266H` (`cfreelist`); `cfree` bei `D590H`; Mailbox `D532H`; EM-Tabelle `EB80H`.

## 4. Status (2026-12-10): erledigt

* **Ursache (*gemessen*):** kein Speicherfehler, sondern ein latenter Fehler in `wakeup()` (`mutos-plus/kernel/c/slp.c`, gleich UNIX V7): `setrun()` ruft fuer einen ausgelagerten Prozess `wakeup(&runout)`; faellt `&runout` in dieselbe Hash-Kette wie der geweckte Kanal, nimmt dieses innere `wakeup` den Swapper heraus, der gerade der Vorgaenger `q` der aeusseren Schleife ist, und die aeussere schreibt danach in dessen `runq`-Zeiger -- alle lauffaehigen Prozesse dahinter sind verloren.  Die BSS-Lage entscheidet nur ueber die Kollision von `runout` mit dem Pipe-Kanal der wartenden Kinder.  Messung und Ableitung der Tabelle aus `gastbau.md` §16: `mutos-plus/doc/gastbau.md` §17.1.
* **Ausgeschlossen (*gemessen*):** fremde Schreiber auf `runq` (nur `setrq`/`swtch` schreiben), Mailbox D532H, EM-Tabelle EB80H, `cfree`, 16-KB-Grenzen.
* **Behebung:** `wakeup` sucht nach jedem `setrun` wieder vom Kopf der Kette (nur `-DPLUSCFG`, `slp.o`); `bss.s` wieder in Originalreihenfolge; `fdpad` 184 B (BSS 8FD8H = die frueher haengende Lage); `gastbau.py` ohne BSS-Warnung und ohne 9000H-Grenze (§17.2).
* **Nachweis:** §17.3 in `gastbau.md` (Varianten, Suite, Fixpunkt, Rundlauf, `build.py --check`).
* **Original:** Eintrag F8 in `doc/system/bekannte_fehler.md` auf `main` (Commit auf dem Zweig `doku-f8-wakeup`, noch nicht in `main` gefuehrt).
