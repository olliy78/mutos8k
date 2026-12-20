# W9c2d: alle 55 Programme rein im Gast, alle Werkzeuge im Gast gebaut (Plan 52)

Stand 2026-12-11, Branch `us-wk-w9c2d` (aus `main` 03e8579).  Alles *gemessen* (`K1520EMU=/home/olliy/projects/a5120emu`), sonst als *Annahme* markiert.
Werkzeug: `tools/userspace/w9c.py` (neu: `alles`, `instage --xcc-disk --var-disk`, `STAGEN` cpp/adb, `GRUPPEN`, `VARIANTEN`).

## 1. Ergebnis

* **55 von 55 Programmen im Gast gebaut und BYTE-IDENTICAL** (Host-`cmp` gegen die Originaldisketten, `w9c.py alles`, Zeile `alles: 55 of 55`).
* **Alle Werkzeuge kommen aus Gastbauten**: `xcc` (Stufe 0) und die c2x-Varianten c2x, c2xc1, c2xcc, c2xcv, c2xld, c2xc0, c2xed sowie neu **c2xcpp** und **c2xas** -- jeweils gegen `mutos8000/userspace/c2/work/bau/VAR_c2.bin` bytegleich.  Die 5 Stufenfluss-Programme (sh, c1, c2, as, c0) und neu cpp und adb holen xcc/c2x per `cat` von den Werkzeugdisketten (kein Host-xcc/c2x mehr).
* **Nicht gebaut, mit Grund:** c2xhz (c2 wird mit dem normalen `cc -O` gebaut, `uses_xcc(c2)` ist falsch: wird nicht gebraucht); c2xk (Kernel, W9c2e); c2xall (nur Regression).
* cpp 16382 B, adb 27770 B, as 35814 B, c0 26826 B, c1 35774 B, c2 18976 B, sh 18296 B: alle gleich.  Vorlauf (3 Programme, 1361 s Wand) bestaetigte cpp/adb/c2 vorab.

## 2. Zeit und Disketten

* Volllauf `w9c.py alles --jobs 6 --neu` (6 Gast-Boots parallel auf 16 Kernen): 38 Jobs, **Summe der Gastzeiten 30157 s (8,4 h)**, Wand **5229 s (87 min)**.  Dabei scheiterten 4 Gruppen (ca2, ca3, cb2, cb3: je das letzte 1-2 Programm ohne Ergebnis, 49/55).  Ursache (gemessen, `lauf.log`): `gscreen "ENDE4"` lief in das Zyklenlimit `frist=20e9` (19,77e9 erreicht); die Gruppenbefehle brauchen mit 4-6 Programmen mehr.  Behoben: `frist=60e9` fuer Gruppen.  Nachlauf der 4 Gruppen (gleicher Arbeitsordner, fertige Jobs uebersprungen): Wand 1244 s.  **Gesamt Wandzeit ca. 6500 s (1 h 48 min)**, ein Lauf mit einem Boot nach dem anderen waere ca. 8,4 h (*Annahme*: ohne Parallelitaetseffekt auf die Gastzeit; die Gastzeit je Job lag parallel bei 1,0-1,3 x der Einzelmessung aus W9c2c).
* **62 Disketten** des Satzes (ohne die Originale `usr` und `root`, die in jedem Boot gebraucht werden): 1 + 22 + 21 + 18.  Ein Bediener braucht sie nie gleichzeitig: Werkzeuge und Ergebnisse (X0, Variantendisketten) bleiben bis zum Ende einer Phase, Gruppendisketten koennen danach geleert werden (*Annahme*, mit `mkfs` neu anlegbar, nicht gemessen).

| Phase | Diskette (Bild in `work/`) | Inhalt | Laufwerke im Boot |
|---|---|---|---|
| 0 | `arbeit_xcc` (X0) | `cc.c`, `xccsrc/mk`, `bau` -> Ergebnis `o/xcc` | A usr, B X0 (/tmp), C root |
| 1 | `instage_var_VAR_w` (VAR = Variantendiskette V_VAR) | c2-Quellen der Variante, Skripte `c2/mk1..3`; Ergebnis `o/c2` | A usr/tausch, B V_VAR |
| 1 | `instage_var_VAR_src2` (und `src3` bei c2xc1, c2xed, c2xcpp, c2xas) | Quellen weiterer Stufen, `get` | A (getauscht) |
| 2 | `gruppe_TAG` (21: r1 r2 r3 r4 c1a c1b ca2 ca3 cb1 cb2 cb3 cc1 cc2 cc3 cc4 ps gcc gcv gld ged tar2) | Quellen/Header/libc_alt-Quellen, `libar`, `NAME/mk`, Platzhalter `xcc` `c2x`; Ergebnis `o/NAME` | A usr/tausch X0, V_VAR |
| 3 | `instage_NAME_w` (sh c1 c2 as c0 cpp adb) | Stufe 1 + Skripte `mk1..N`, Platzhalter `xcc` `c2x` (c2: keine) | B = W |
| 3 | `instage_NAME_src2`, `src3` (src3: c1, c2, as, adb) | Quellen der Stufen 2/3 (letzte Stufe + libc_alt-Quellen), `get` | A (getauscht) |

Variantenzuordnung: c2x = 38 Programme; c2xc1 = cmp dd dcheck icheck mkfs getty sh c1; c2xcc = cc; c2xcv = convert; c2xld = ld; c2xc0 = c0 adb; c2xed = ed; c2xcpp = cpp; c2xas = as; c2 keine.

## 3. Bedienerablauf (Grundlage fuer "MUTOS 8000 from Scratch")

Konvention: A = `/dev/rk0` (wechselt), B = `/dev/rk1` = Arbeitsdiskette auf `/tmp`, C = root.  Die Zeilen sind das, was `dbg_skript`/`instage_befehle`/`gruppe_befehle` tippen; der Debugger-Tausch `eject A` + Einlegen entspricht dem Diskettenwechsel von Hand.  Jede Zeile bleibt unter ca. 200 Zeichen; nach jedem Befehl auf die Eingabeaufforderung warten.

**Boot (jede Sitzung):** root und usr einlegen (A usr, B Arbeitsdiskette, C root), `BOOT MUTOS`, `r`, `root`; dann
`/etc/mount /dev/rk0 /usr`, `/etc/mount /dev/rk1 /tmp`, `cd /tmp`, `PATH=/bin:/usr/bin:.`.  Am Ende jeder Sitzung `sync`.

**Phase 0 (xcc):** B = X0.  `sh /tmp/bau xccsrc` (ca. 1 min).  Ergebnis `/tmp/o/xcc` bleibt auf X0.

**Phase 1 (je Variante VAR):** B = V_VAR; Stufe 1: `sh /tmp/c2/mk1`.  Je weitere Stufe I: `sh /tmp/c2/mk<I-1>` ist schon gelaufen, dann
`/etc/umount /dev/rk0` -> A: Quelldiskette I einlegen -> `/etc/mount /dev/rk0 /mnt;sh /mnt/get;/etc/umount /dev/rk0` -> A: usr zurueck -> `/etc/mount /dev/rk0 /usr;sh /tmp/c2/mkI`.  Ergebnis `/tmp/o/c2` bleibt auf V_VAR.  (Die Variante wird mit dem Original-`cc` und `/usr/lib/c2` gebaut, ohne xcc.)  Dauer 8-17 min.

**Phase 2 (Gruppe TAG, Variante VAR):** B = `gruppe_TAG`.  Uebergabe der Werkzeuge **an Bord per `cat`**:
`/etc/umount /dev/rk0` -> A: X0 -> `/etc/mount /dev/rk0 /mnt;cat /mnt/o/xcc >/tmp/xcc;/etc/umount /dev/rk0` -> A: V_VAR -> `/etc/mount /dev/rk0 /mnt;cat /mnt/o/c2 >/tmp/c2x;/etc/umount /dev/rk0` -> A: usr -> `/etc/mount /dev/rk0 /usr;sh /tmp/bau PROG1 PROG2 ..`.
(`cat` in die vorhandene Platzhalterdatei behaelt Modus 0755; der Gast hat kein `cp`/`chmod`.)  Ergebnisse `/tmp/o/NAME` bleiben auf der Gruppendiskette.  5-20 min je Gruppe.

**Phase 3 (Stufenprogramme NAME):** B = `instage_NAME_w`.  Werkzeuge wie in Phase 2 per `cat` holen (entfaellt fuer c2), dann `/etc/mount /dev/rk0 /usr;sh /tmp/NAME/mk1`; weitere Stufen wie in Phase 1 mit `NAME/mkI` und den Quelldisketten `srcI`.  Das Ergebnis `o/NAME` bleibt auf W.  Die Objekte verlassen den Gast nie.

**Uebergaben an Bord:** Werkzeuge und Quellen laufen immer ueber `cat` von einer in A eingehaengten Diskette (`/mnt`) auf die Arbeitsdiskette `/tmp`; die Fertigprogramme (`o/NAME`) liegen am Ende auf den Arbeitsdisketten.  Auf die Systemdiskette gelangen sie, indem man eine Ergebnisdiskette in A einhaengt und `cat /tmp/o/NAME >/usr/bin/NAME` bzw. `/bin/NAME` tippt (*Annahme*, so nicht gelaufen; der Host-`cmp` liest die Ergebnisse mit dem DiskTool).

**Vergleich (nur Host):** `python3 -I tools/userspace/w9c.py vergleich ERGEBNIS.hfe NAME..` bzw. am Ende von `alles`.  Im Gast selbst steht fuer den Vergleich `cmp` zur Verfuegung (*Annahme*: gegen eine Referenzdiskette, nicht erprobt).

## 4. Treiber `w9c.py alles`

`python3 -I tools/userspace/w9c.py alles [--jobs N] [--neu] [--nur job,..] [--liste] --work DIR`: Reihenfolge xcc -> 9 Varianten -> 21 Gruppen und 7 Stufenprogramme (ein Job startet, sobald seine Werkzeugdisketten da sind) -> Host-`cmp` aller 55.  Zustand in `DIR/alles_state.json` (fertige Jobs werden uebersprungen), je Job `alles_JOB.log`, Limit je Job (Variante 1800 s, Gruppe 3600 s, Stufenprogramm 3600 s), bei Ablauf wird die Prozessgruppe des Jobs (nur eigene) beendet.  Ausgabe `alles: N of 55 ... wall ... s`.

## 5. Offen

* Kein Lauf als einzelner Aufruf mit 55/55: der Volllauf (49/55) und der Nachlauf der 4 Gruppen (55/55) liefen im selben Arbeitsordner; die Aenderung war nur `frist` und das Gruppenlimit.
* Kernel (c2xk, Quell-/Objektdisketten) in W9c2e.
* Eine gemeinsame Diskette fuer mehrere Varianten (`v/VAR`) ist weiter nicht erprobt; die Diskettenzahl (62) liesse sich damit senken (*Annahme*).
* Aufraeumen/Wiederverwenden der Gruppendisketten nicht gemessen.
