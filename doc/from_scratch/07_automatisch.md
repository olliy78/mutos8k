# 7. Automatisch: `w9c.py alles` (die Emulator-Abkuerzung)

## 7.1 Warum

Kapitel 5 ist der Handbetrieb; im Emulator tippt der Treiber `w9c.py` dieselben Zeilen und tauscht die Disketten selbst
(`dbg_skript`, Debugger-Befehle `eject A`, `mount A IMAGE udos_ss77`).  `alles` fuehrt die Phasen 1 bis 6 als **Jobs** aus, mit
Abhaengigkeiten, und vergleicht am Ende alle 55 Programme auf dem Wirt.  Es ist **keine** andere Methode, sondern dieselbe,
automatisiert und parallelisiert.

## 7.2 Aufruf

```
python3 -I tools/userspace/w9c.py alles [--jobs N] [--neu] [--nur job,..] [--liste] [--work DIR]
```

| Option | Wirkung |
|---|---|
| `--jobs N` | so viele Gast-Boots **gleichzeitig** (Vorgabe 5; der Volllauf lief mit 6 auf 16 Kernen) |
| `--neu` | gespeicherten Zustand ignorieren, alles neu |
| `--nur a,b` | nur diese Jobs (plus `xcc` und die noetigen `var_*`); Namen siehe `--liste` |
| `--liste` | Jobtabelle drucken und beenden (Wirt, startet nichts) |
| `--work DIR` | Arbeitsordner (Vorgabe `mutos8000/userspace/w9c/work`), enthaelt Disketten, Zustand, Logs |

Jeder Gastlauf kopiert die Originaldisketten `usr`/`root` und die Ladediskette in den Jobordner; **`disks/` wird nie angefasst**.

`--liste` (ausgefuehrt bei der Abfassung) zeigt 40 Jobs:

```
xcc          limit  400 s
var_c2xk, var_c2x, var_c2xc1, var_c2xcc, var_c2xcv, var_c2xld, var_c2xc0, var_c2xed, var_c2xcpp, var_c2xas    limit 1800 s
gruppe_r1 gruppe_r2 gruppe_r4 gruppe_r3 gruppe_c1a gruppe_c1b gruppe_ca2 gruppe_ca3 gruppe_cb1 gruppe_cb2 gruppe_cb3
gruppe_cc1 gruppe_cc2 gruppe_cc3 gruppe_cc4 gruppe_ps gruppe_gcc gruppe_gcv gruppe_gld gruppe_ged gruppe_tar2    limit 3600 s
instage_sh instage_c1 instage_c2 instage_as instage_c0 instage_cpp instage_adb                              limit 3600 s
kernel       limit 10800 s
```

Ein Job startet, sobald die Werkzeugdisketten da sind, die er braucht (`xcc` und die passende `var_*`).  Je Job ein Log
`alles_JOB.log` und ein Eintrag in `alles_state.json` (`rc`, Sekunden, Diskette); fertige Jobs werden beim Neustart uebersprungen.  Bei
Ablauf des Limits wird die **eigene** Prozessgruppe des Jobs beendet (haengt, nicht langsam: dann in das Log schauen, 8.3).

## 7.3 Ausgabe

Je fertigem Job `JOB rc=0 SEKUNDEN HH:MM:SS`; am Ende die Vergleichszeilen aus 6.4 und

```
alles: 55 of 55 programs byte-identical, wall ... s (sum of guest times ... s), jobs=N
not identical/missing: -
```

Rueckgabewert 0 nur bei 55/55.

## 7.4 Gemessen und nicht gemessen

* Volllauf `alles --jobs 6 --neu` (W9c2d): 38 Jobs (ohne `c2xk` und `kernel`), Summe der Gastzeiten **30157 s (8,4 h)**, Wand **5229 s
  (87 min)**; vier Gruppen (`ca2 ca3 cb2 cb3`) scheiterten am Zyklenlimit `frist=20e9` des Debuggers (49/55); nach der Korrektur
  (`frist=60e9` fuer Gruppen) Nachlauf der vier Gruppen, Wand 1244 s.  **Gesamt Wand ca. 6500 s (1 h 48 min).**  Ein Lauf mit
  einem Boot nach dem anderen waere ca. 8,4 h (*Annahme*: ohne Parallelitaetseffekt; die Gastzeit je Job lag parallel bei
  1,0-1,3 x der Einzelmessung).
* **Gesamtlauf am Stueck** (2026-12-12, nach f278658): `alles --work .../work_voll2 --neu --jobs 6` in **einem** Aufruf:
  41 Boots, **55 von 55 Programmen bytegleich**, Kernel **BYTE-IDENTICAL** (0 Bytes Unterschied), Boot-Test ok, rc=0.
  Wand **6309 s (1 h 45 min)**, Summe der Gastzeiten 34654 s (9,6 h).  Gezaehlt mit
  `python3 -I tools/userspace/w9c_zaehlen.py WORK` (Wechsel = `eject` in `lauf.dbg`, Maschinenzeit = letztes `c-cyc` in `lauf.log`
  / 2457600 Hz):
  * **196 Diskettenwechsel**, **55,2 h Maschinenzeit** (198704 s; so lange liefe der Bau auf einem echten A5120 mit 2,4576 MHz,
    *Annahme*: Diskettenzugriffe wie im Emulator);
  * **77 physische Disketten**: 3 gemeinsame (boot, usr, root), dazu je Boot eine eigene Arbeitsdiskette (41) und die
    Quelldisketten der Stufen- und Kernelboots (33).  Von Hand braucht man weniger, weil Arbeitsdisketten nach dem Uebernehmen der
    Ergebnisse wiederverwendet werden koennen (*Annahme*, nicht gefahren);
  * nicht enthalten: Transferdiskette + MKERN (5.7) und der Boot von der neuen Ladediskette ausser dem Boot-Test in `alles`.

## 7.5 Kernel in `alles`

Bis 2026-12-12 suchte `alles` die Kerneldiskette unter `work/lauf_kernel/work.hfe`, der Kernelbau (`kbau.boot`) schreibt aber
`work/lauf_kernel1/` und `work/lauf_kernel2/`; der gebundene Kernel liegt auf der Arbeitsdiskette von Boot 2.  **Behoben** (`disk()` in
`alles` zeigt jetzt auf `lauf_kernel2`); *nicht gelaufen* seit der Korrektur.  Bis ein Lauf das bestaetigt, ist der eigene Befehl der
erprobte Weg:

```
python3 -I tools/userspace/w9c.py kernel X0RESULT.hfe VRESULT.hfe --work DIR --boot
```

der den Vergleich und den Boot-Test selbst macht (5.6).  `X0RESULT.hfe` = `DIR/lauf_xcc/work.hfe`, `VRESULT.hfe` =
`DIR/lauf_instage_var_c2xk/work.hfe`.  Die in W9c2f genannte Zahl fuer `alles --nur kernel` (3062 s) ist ungeklaert.

Seit W9d enthaelt `alles` einen weiteren Job `chgrp` (V7-Bauhilfe, 3.6); `python3 -I tools/userspace/w9c.py chgrp --work W` startet ihn einzeln.

## 7.6 Weitere Teilbefehle

```
python3 -I tools/userspace/w9c.py xcc                              # Phase 1
python3 -I tools/userspace/w9c.py variante c2xc1                   # Phase 2, eine Variante
python3 -I tools/userspace/w9c.py lib ls sh                        # Phase 3, nur libc_alt0.a
python3 -I tools/userspace/w9c.py gruppe TAG XCC_DISK VAR_DISK PROG..    # Phase 4, eine Gruppe
python3 -I tools/userspace/w9c.py instage NAME [--xcc-disk X --var-disk V]  # Phase 5, ein Stufenprogramm
python3 -I tools/userspace/w9c.py kernel XCC_DISK VAR_DISK [--boot]      # Phase 6
python3 -I tools/userspace/w9c.py vergleich ERGEBNIS.hfe NAME..          # Kapitel 6
python3 -I tools/userspace/w9c.py --check                                 # Selbsttest, Exit 77 ohne Emulator
```

Die `--help`-Ausgabe von `w9c.py` beschreibt den Dreilaufwerk-Stand (seit 2026-12-12; vorher den Entwurf von W9c1, 8.5).

## 7.7 Systemdisketten: `w9d.py` (W9d)

Nach `alles` (und `w9c.py chgrp`) legt `w9d.py` die Systemdisketten an (Kapitel 9):

```
python3 -I tools/userspace/w9d.py libc  --w9c DIR --work W      # libc.a, crt0.o, mcrt0.o im Gast
python3 -I tools/userspace/w9d.py bau   --w9c DIR --work W [--nur root,cmd]   # mkfs ... cp ... chmod/chgrp, ein Boot je Diskette
python3 -I tools/userspace/w9d.py vergleich --work W            # Wirt: Eintrag fuer Eintrag gegen die Originale
python3 -I tools/userspace/w9d.py funktion  --w9c DIR --work W  # Boot mit eigener Ladediskette + neuer Satz, cc eines kleinen Programms
python3 -I tools/userspace/w9d.py zaehlen   --work W            # Wechsel und Maschinenzeit
python3 -I tools/userspace/w9d.py plan --w9c DIR                # nur Wirt: die getippten Zeilen
```
