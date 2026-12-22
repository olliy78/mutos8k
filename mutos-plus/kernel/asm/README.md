# mutos-plus/kernel/asm -- Quellen des Selbstbaus (Branch `mutos-plus`)

Plan 47 P1.3.  Diese Dateien sind die **nicht-C-Teile** des natuerlichen Kernelbaus (`tools/kernel/gesamtbau.py`, `nat_quellen`);
die C-Quellen und Header liegen weiter in `mutos-plus/kernel/c`, `mutos-plus/kernel/conf`, `mutos-plus/kernel/h`.  Erzeugt am 2026-11-16 **einmalig** aus dem
Original-Abbild `mutos_1216` und den Objekten von P1.1 (`/tmp/mplus/p1_1/obj/`) durch `tools/plus/extrahieren.py` (Aufteilung auf zwei
Quelldisketten durch `tools/plus/basis.py`).  **Ab jetzt von Hand gepflegt**; `extrahieren.py` bleibt nur als Herkunftsbeleg
(`extrahieren.py --force --ziel <Wegwerfordner>` erzeugte am 2026-11-16 dieselben Bytes; seit P1.4 nicht mehr: `abs.o` -> `abs.s`, `bss.s`, `Makefile` sind von Hand geaendert).

| Datei | Inhalt | Herkunft |
|-------|--------|----------|
| `low.s` | Assemblerteil `low` (Vektoren, Trap-Eintritt, Start; Text 0000..0674 + Daten bis 875A) | z8kdis des Originals, Modul `low` |
| `shim.s` | Hilfsroutinen, die der Gast-`cc` erwartet | `gesamtbau.SHIM` |
| `fpemu.s` | Gleitkomma-Emulator (Plan 64 U2, `fpemu(rp, ip)` aus `trap.c` unter `-DPLUSCFG`; Bewegungen, Vergleich, `fldctl`, `fsetmode`; U3 folgt), 1002 B Text | Plan 64, neu geschrieben (Modell `tools/plus/fpmodell.py`) |
| `daten.c` | initialisierte Daten des Kernels (P2.2; ersetzt `dn0.s`..`dn3.s`): `regloc[8]`, `max_proc = &proc[2]`, `icode[26]` + `szicode`, `cf_8c94` (4), `conptr = conlog`, `nlp` (1); Werte aus den `dn*.s`, Originaladressen im Kommentar.  `icode` als `char`-Array mit Bytewerten (Maschinencode) und Zeichen fuer `"/etc/init"` -- sauber ausdrueckbar, kein Sonderweg.  Linkreihenfolge wie vorher (hinter `sysent.o`, vor `bss.o`) | `dn0`..`dn3` des z8kdis-Auszugs |
| `bss.s` | BSS als echter BSS-Abschnitt (`$SECTION BSS_B` ... `$SDEFAULT`, `G _name A[%n B]`; ab P1.4, vorher Nullen im Datenabschnitt); seit K6.1 ohne `_cfree` | z8kdis, Modul `bss`; plus `_nested` (unten) |
| `abs.s` | die absoluten Symbole (seit Plan 61 M0b `_cfreeli` E536 ... `_mapbusy` E854, `_cfree` E860..EB70, dazu `_rkmbox` E802, `_nofault`/`_nofhdl`/`_fpcell` E846..E84A, `_absend` E856; vorher D266..D8A0; `_u` FC00), je Symbol `$ABS %adr` / `G` / `_name L` / `_name:` (ab P1.4; ersetzt das Objekt `abs.o` von `gesamtbau.nat_abs`) | Symbole und Werte des alten `abs.o` (`objformat.py nm`) |
| `mk1` | Makefile fuer Diskette 1 (C-Dateien `alloc`..`sig`, `sys3`, `text` ohne die von `mk2`) | `basis.aufteilen` |
| `mk2` | Makefile fuer Diskette 2 (`machdep`, `main`, `rk` und die Assemblerquellen `low shim fpemu bss abs`) | Plan 51 P5 |
| `Makefile` | Makefile fuer Diskette 3 (Rest, `daten.c`, bindet `lk`; Standardziel `mutos_1216` = `lk` ohne Kopf per zwei `dd`-Aufrufe, auf 512 B aufgefuellt) | `basis.aufteilen`, P1.4 |

Alle Dateien sind reines ASCII.  Der `as` kennt `! ... !`-Kommentare (`doc/werkzeugkette/as_dialekt.md`), die Quellen
tragen aber (bis auf die Zeile zu `_nested`) keine; die Erklaerungen stehen hier.

## Aufteilung auf drei Quelldisketten (seit Plan 51 P5)

Jede Diskette traegt Header, `make` und ihre Makedatei; welche Quelle wohin kommt, liest `tools/plus/gastbau.py` aus `mk1` (`objs1`), `mk2` (`objs2`) und `Makefile`.
Im Gast nacheinander `(cd /tmp; /mnt/vmake -f /mnt/mk1)`, dann mit Diskettenwechsel `mk2` und `Makefile`.  Belegt 395 / 257 / 400 Bloecke, Grenze 450.
Hinweise auf `mk1` in den aelteren Abschnitten unten gelten fuer `machdep`, `main` und `rk` jetzt in `mk2`.

### Frueher: zwei Quelldisketten

Die Quellen (292 KB) passen nicht auf eine Diskette (239 KB, `mutos-plus/doc/gastbau.md` §1).  Diskette 1 = Header + `make` + `mk1` + C-Dateien
`alloc bio clock dev0 fio iget lp machdep main malloc nami pipe prf rdwri rk sig sys3`; Diskette 2 = Header + `make` + `Makefile` + `slp subr sys1 sys2
sys4 text trap tty tty2 ureg conf sysent` + `low.s bss.s shim.s dn*.s abs.o`.  Im Gast: `(cd /tmp; /mnt/make -f /mnt/mk1)`, Diskettenwechsel,
`(cd /tmp; /mnt/make -f /mnt/Makefile)`.  Die Objekte von Diskette 1 liegen dann schon in `/tmp` und haben im `Makefile` keine Regel.

## Plan 54a K6.1: `-DPLUSCFG` und `cfree` hinter dem Postfach

* `rk.o` (`mk1`) wird mit `-DPLUSCFG` gebaut: Blockgrenze je Einheit aus der Tabelle des Laders (`rkblks`, `mutos-plus/kernel/h/m8kc.h`); die Marke `M8KCFG1` ersetzt seit K9.3 die Kennzeichenkette in `low.s` (unten).
  Ohne den Schalter ist `mutos-plus/kernel/c/rk.c` die Originalfassung.  (`M8KC` selbst ist der Zeiger-Makroname im Header, daher heisst der Schalter anders.)
* Die Zeichenbloecke `cfree` (49 x 16 B) liegen seit K6.1 nicht mehr in der BSS, sondern absolut bei **E860..EB70** (`abs.s`; bis Plan 61 M0b D590..D8A0) im freien Bereich
  unter der Tabelle von `M8KBOOT` (EB80).  `start` loescht diesen Bereich nicht; `cinit` setzt nur `c_next`, die Zeichen werden vor dem Lesen geschrieben.
  Pruefung: `tools/plus/gastbau.py` (`cfree_lage`, `lk_pruefen`: BSS-Ende <= E536 = `basis.BSS_GRENZE`); die fruehere Grenze "Ende von `_cfree` <= D266" entfaellt; die Karte pruefen `tools/plus/seg0karte.py` und `tests/test_plus_seg0.py`.

## Plan 54a K6.2c: Puffer beim `mount` verwerfen

* `bio.o` und `sys3.o` (beide `mk1`) werden mit `-DPLUSCFG` gebaut: `binval(dev)` (`mutos-plus/kernel/c/bio.c`) schreibt die verzoegerten Bloecke von `dev` aus, wartet auf alle laufende E/A des Geraets
  und loest dann seine Puffer (`b_dev = NODEV`); `smount` ruft es nach der Pruefung "schon eingehaengt" und nach `d_open`, vor dem Lesen des Superblocks.  Ohne den Schalter sind beide Dateien die
  Originalfassung (Rundlauf `tools/herkunft/rundlauf.sh ... bio sys3`: 19/19 und 8/8 gleich).  Beide Regeln muessen den Schalter haben (sonst `binval` unbenutzt oder beim `ld` undefiniert).
* `sys3.o` wird seit K6.2c in `mk1` gebaut (`sys3.c` auf Diskette 1): Diskette 2 war im Fixpunktlauf (drei Disketten, mehr Markerdateien) um wenige hundert Byte zu voll.  Die Linkreihenfolge (`OBJS`) ist unveraendert.

## Plan 54a K6.5: Swap nach dem Format der Wurzel

* `machdep.o` (`mk1`) wird seit K6.5 mit `-DPLUSCFG` gebaut: `startup()` ruft vor `mfree(swapmap, nswap, 1)` / `swplo--` die Routine `swapcfg()` (`mutos-plus/kernel/c/rk.c`).
* `swapcfg` (seit Plan 54c K9.2 nach Diskettentypen; der Typ kommt aus der Tabelle, Kennung und Version werden geprueft): hat die Wurzeleinheit (minor von `rootdev`, `swapdev` gleich) Typ 3 und 1440 Bloecke, wird `swplo` = 1026 und `nswap` = 414; Typ 2 und 608 Bloecke: 352/256; sonst bleiben 250/244 aus `conf.c`.
* Marken `M8KCFG1`/`M8KCFG2` (K6.1/K9.2) sind seit K9.3 durch die Kennzeichenkette ersetzt (Faehigkeit 1 bzw. 2).  Ohne den Schalter sind `rk.c` und `machdep.c` die Originalfassung (Rundlauf 13/13 und 4/4).

## Plan 54b K8: Pruefung der Wurzel in `iinit`

* `main.o` (`mk1`) wird seit K8 mit `-DPLUSCFG` gebaut: `iinit` ruft `panic("root fs reaches into swap")`, wenn `swapdev == rootdev` und `s_fsize > swplo + 1` (`startup` hat `swplo--` schon ausgefuehrt; `s_fsize` = erster Swap-Block ist erlaubt).
* Die Pruefung steht vor `mount[0].m_bufp = cp`: das `update()` in `panic` findet nichts zu schreiben.  Ohne den Schalter ist `mutos-plus/kernel/c/main.c` die Originalfassung.

## Plan 54d: `wakeup` (`slp.o` mit `-DPLUSCFG`)

* `slp.o` (`Makefile`) wird mit `-DPLUSCFG` gebaut: `wakeup` sucht nach jedem `setrun` wieder vom Kopf der Hash-Kette, weil `setrun` ein inneres `wakeup(&runout)` auf derselben Kette ausloesen kann, das den gemerkten Vorgaenger aus der Kette nimmt (sonst wird `runq` zerschnitten, `mutos-plus/doc/gastbau.md` §17).  Ohne den Schalter ist `slp.c` die Originalfassung (Rundlauf 11 von 11).
* `bss.s` hat wieder die Reihenfolge des Originals (die Umstellung aus K9.3 war nur eine Umgehung); `fdpad` (`daten.c`, 140 B) hielt die BSS bis Plan 61 M0b bei `8FD8H`, also in der Lage, in der der Fehler vorher ausgeloest wurde; er ist entfernt (die Lagevariation der Gruppe LAGE uebernimmt die Rolle, Rest: `lagepad` 4 B).

## Plan 53 B1b: Halde gegen Stapel (`sys1.o` mit `-DPLUSCFG`)

* `sys1.o` (`Makefile`) wird mit `-DPLUSCFG` gebaut: `sbreak()` lehnt ein Wachsen ueber (Benutzer-SP `u_ar0[8]` - `BRKGAP` 0x200) mit `ENOMEM` ab (Fehler F5; das Original loescht sonst den Stapel).  Verkleinern ist immer erlaubt.  Ohne den Schalter ist `sbreak()` die Originalfassung (Rundlauf `sys1`: `sbreak` GLEICH).  Die +44 B Code sind durch Kuerzen der Fuelldatei `fdpad` (`daten.c`, 184 -> 140 B) ausgeglichen: BSS unveraendert ab 8FD8H.

## `-D`-Namensabgleiche (zwei C-Namen fuer eine Variable)

Das Original hat dieselbe Variable in verschiedenen Modulen unter verschiedenen Namen angesprochen; die C-Quellen benutzen je Datei den
ihr bekannten Namen, das Makefile gleicht per `-D` ab (aus den undefinierten Symbolen der Objekte von P1.1 abgeleitet, `nat_quellen`):

| Datei | Option | Grund |
|-------|--------|-------|
| `bio.c`, `rk.c` | `-Dusrseg=usegm` | `usrseg` in diesen Dateien ist die Variable `usegm` (BSS, erstes Symbol von `bss.s`) |
| `trap.c` | `-Dbackup=sigret` | `backup` und `sigret` sind dieselbe Routine in `low` |
| `conf.c` | `-Dcf_a620=ipc -Dcf_a628=buffers -Dcf_ceac=rfdbuf` | die Konfigurationstabelle benennt die Zeiger auf `ipc`, `buffers`, `rfdbuf` unter ihrer Adresse |

Die Spalte *Grund* ist **Annahme**; belegt ist nur: das Objekt der Datei verweist auf den ersten Namen, das Original definiert den zweiten.

## Unterschied zu `nat_quellen` (Nachtrag 2026-11-16, Punkte 4-6; Abweichung #2 in `mutos-plus/doc/abweichungen.md`)

Diff gegenueber der Ausgabe von `nat_quellen` (gemessen 2026-11-16, `diff` der Arbeitsordner `/tmp/mplus/p1_3/ref/` und `mutos-plus/kernel/asm/`):
* `bss.s`: zwei Zeilen mehr (Kommentar und `G _nested A[%2 B]`).  `int nested;` in `trap.c` war im Original bei 88E0 benannt; hier war es ein Common, das `ld`
  hinter die BSS legte (`lk` meldete bss 2).  Mit dem Namen meldet `lk` bss 0.  `_cfree` bleibt `%310` = 784 B = 49 Bloecke (siehe `NCLIST`).
* `mutos-plus/kernel/c/ureg.c`: `NCLIST` 50 -> 49 (nur diese Zeile und Kommentare).  Grund: der Kernel ist 4 B zu gross (Text +2 durch `ttyinput` ohne c2-Fehler,
  `nested` +2); die BSS darf nicht ueber D266 (`cfreelist`) reichen.  Mit 49 Bloecken endet `cfree` 12 B unter D266.
  `cfree[]` ist eine Common-Variable, `bss.s` gibt ihr nur Platz und Namen; die Laenge in `bss.s` entspricht `NCLIST*16` (784), nicht dem
  Originalwert 800 (`%320`) -- ein Block weniger fuer tty und Drucker.
* `Makefile`: Kopfkommentar englisch; die Regeln der ersten Haelfte stehen in `mk1`.  (Das Provisorium `/bss.o` auf der Wurzel entfiel mit P1.4:
  `bss.o` ist jetzt ein echter BSS-Abschnitt ohne Nullen und liegt wieder auf A.)
* Sonst (low, shim, dn0, dn2, dn3) bytegleich zu `nat_quellen`.
* P1.4: `abs.o` -> `abs.s`; `bss.s` in `$SECTION BSS_B`; `dn1.s` `max_proc` als Verweis; `Makefile` mit Ziel `mutos_1216`.

Die BSS-Grenzpruefung bis K6.1 (Ende von `_cfree` <= D266, nicht D256) stand in `tools/plus/basis.py` (`grenze_pruefen`); seither gilt `gastbau.lk_pruefen`.

* P2.2/P2.3: `dn0.s`..`dn3.s` -> `daten.c`; `low.s` Wort bei 0x23C = `WV _cf_x88a`; `conf.c` `cf_proctop = &max_proc`.  Gegenueber P1.5b sind im Kernel genau 4 Byte anders (`gastbau.md` §3).

## Plan 54c K9.3/K9.5: Kennzeichenkette an fester Adresse

* `low.s` traegt hinter der Vektortabelle (letztes Wort `WV _cf_x88a` bei `023CH`) bei **`023EH`** 24 Bytes: `MUTOS-PLUS <Version> <Faehigkeit>`, NUL-aufgefuellt (heute `MUTOS-PLUS 1.0 2`).  Die Stelle liegt im Text des ersten Moduls und ist daher unabhaengig von Aenderungen im Rest des Kernels fest (Adresse = Dateioffset, gemessen in K9.1); `L023E` und alles dahinter ruecken um 24 Bytes; Verweise in `low.s` sind symbolisch -- auch die fuenf Codeadressen, die vorher als Zahlen im Text standen (`L03F2`, `L03F6`, `L0462`, `L0548`, `L0594`, `mutos-plus/doc/cpa.md` §17.1); `tests/test_plus_selbstbau.py` wacht darueber.
* Faehigkeit: 1 = Typ 3 an jeder Einheit, 2 = dazu Wurzel auf Typ 2/3 (`swapcfg`).  Beim Aendern der Kette Adresse in `mutos-plus/kernel/h/m8kc.h` (`M8KID`), `m8kboot.mac` (`KENNAD`) und `low.s` zusammen halten: `python3 -I mutos-plus/mutos_io/build.py --check` prueft sie gegeneinander (mit `K1520_PLUS_KERNEL=<Datei>` auch gegen die Kerneldatei), `tools/plus/gastbau.py` prueft jeden Bau.
* `startup` (`machdep.c`, `-DPLUSCFG`) gibt die Kette beim Start in der Zeile `mem = ...` aus (eine zweite Zeile bricht den Boot unter CP/A ab, `mutos-plus/doc/cpa.md` §17.3), `uname` (`mutos-plus/userspace/ergaenzung/uname`) liest sie ueber `/dev/kmem`.
* Die fruehere Grenze "Text + Daten unter `9000H`" entfaellt mit Plan 54d (die Haenger waren der `wakeup`-Fehler, `mutos-plus/doc/gastbau.md` §17); es gilt nur noch BSS-Ende <= `E536H` (bis Plan 61 M0b `D266H`).
