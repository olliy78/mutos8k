# Basisbau `o` (Plan 53 B2)

Stand 2026-12-15, Branch `mutos-plus`.  Werkzeug: `tools/plus/basisbau.py`, Test `tests/test_plus_basisbau.py` (Host).  Alle Zahlen *gemessen* (Gastlaeufe).

## 1. Verfahren

* **c2 mit F1/F2/F6:** `mutos-plus/userspace/c2` (`c20.c`, `c21.c`, Behebungen im Quelltext, B1a) wird im Gast mit dem ausgelieferten `cc -O -s` gebaut
  (`basisbau.py c2`, Stufe 1), danach mit dieser Stufe-1-Datei als `/usr/lib/c2` noch einmal (Stufe 2).
  **Fixpunkt: Stufe 1 == Stufe 2** (20374 B, text/data/bss 18346/2012/3376, sha1 2900cc9bcd54; Original 16976/1984/3296).
  Verwendet wird `stage2.bin` (`<arbeit>/c2/stage2.bin`).  Gebaut in 314 s (Stufe 1) bzw. 281 s (Stufe 2).
* **Einbau:** Kopie der `usr`-Diskette, `lib/c2` per `k1520disktool rm` + `put` ersetzt (0755, mtime 1987); `gast_as.disk` zeigt fuer diesen Prozess auf die Kopie
  (derselbe Haken wie `uspace.xcc_usr`).  Dateien in `disks/` bleiben unberuehrt.
* **Programme:** `pipeline.main(["bau", NAME, ...])` je Programm (also dieselben Quellen, Header, `link.txt`, Stufenbau wie die bisherige Pipeline), Flags `-O -s`,
  **mitgelieferte `libc.a`** (`--libc disk`), kein `xcc`/`c2x`, keine Byte-Nachbildung.  Eine Gastsitzung je Programm, 4 Sitzungen parallel; ein
  fehlgeschlagenes Programm stoppt die anderen nicht.  (Mehrere Programme je Sitzung: nicht noetig, eine kleine Sitzung dauert 30-50 s.)
* Befehle:

      python3 -I tools/plus/basisbau.py c2 --arbeit DIR --stufen 2
      timeout 14400 python3 -I tools/plus/basisbau.py bauen --arbeit DIR --aus DIR/o --parallel 4
      timeout 2400 python3 -I tools/plus/laufprobe.py pruefen --bin DIR/o --arbeit DIR/probe

  `--c2 -` behaelt den ausgelieferten c2 (Vergleichslauf), `--libc alt` bindet gegen `libc_alt` (Groessenvergleich mit den Originalen).

## 2. Ergebnis

**55 von 55 Programmen gebaut** (alle von `pipeline.PROGRAMME`; `nroff` hat keine Quelle), Gesamtdauer des Baus 1 h (Wanduhr, 4 parallel; laengste: sh 1074 s,
adb 657 s, c1 632 s, as 625 s).  **Laufproben: 43 von 43 gleich** (`laufprobe pruefen`, ca. 8 min); `nroff` hat keinen Kandidaten (keine Quelle), 12 Programme
(c0 c1 c2 as cc cpp ld login getty init ps pstat) haben keine Laufprobe.  **Keine Probendifferenz.**

## 3. Groessen gegenueber dem Original

text/data/bss.  Die Mehrgroesse von rund 1340 B Text bei fast allen kleinen Programmen ist **nicht** der c2: sie kommt von der mitgelieferten `libc.a`
(*gemessen* an echo/cat/wc: mit dem ausgelieferten c2 genau dieselben Groessen wie mit unserem, 1968/166/1040, 5124/318/1652, 5172/324/1140;
mit `--libc alt` dagegen 1984, 3778, 3828 gegen Original 1986, 3782, 3836).  Die Originale sind mit der aelteren libc gebunden (Stolperstein 1 in `doc/userspace/pipeline.md`).
Bytegleiche Groesse mit dem Original haben nur `adb`, `sh`, `sync`.

| Programm | o (text/data/bss) | Original | Groesse | Probe gleich | s |
|---|---|---|---|---|---|
| adb | 21490/6264/3116 | 21490/6264/3116 | gleich | ja | 657 |
| ar | 9476/1914/1844 | 8148/1886/1764 | anders | ja | 115 |
| as | 23484/13734/17824 | 22092/13706/17744 | anders | keine Probe | 625 |
| c0 | 23628/3196/12074 | 23614/3196/12074 | anders | keine Probe | 489 |
| c1 | 31528/5610/1912 | 30176/5582/1832 | anders | keine Probe | 632 |
| c2 | 18346/2012/3376 | 16976/1984/3296 | anders | keine Probe | 335 |
| cat | 5124/318/1652 | 3782/290/1572 | anders | ja | 52 |
| cc | 7234/646/2740 | 5902/618/2660 | anders | keine Probe | 84 |
| chmod | 4672/396/1154 | 3326/368/1074 | anders | ja | 63 |
| chown | 5726/1148/1708 | 4386/1120/1628 | anders | ja | 51 |
| clri | 4550/380/1634 | 3206/352/1554 | anders | ja | 53 |
| cmp | 5492/514/1154 | 4154/486/1074 | anders | ja | 71 |
| convert | 5510/432/2218 | 4182/404/2138 | anders | ja | 84 |
| cp | 4534/416/1692 | 3188/388/1612 | anders | ja | 59 |
| cpp | 14440/3192/17860 | 13202/3164/17780 | anders | keine Probe | 306 |
| date | 6476/642/1186 | 5144/614/1106 | anders | ja | 67 |
| dcheck | 5430/452/5814 | 4074/424/5734 | anders | ja | 92 |
| dd | 6624/2024/1208 | 5284/1996/1128 | anders | ja | 101 |
| df | 4512/404/1634 | 3170/376/1554 | anders | ja | 63 |
| echo | 1968/166/1040 | 1986/166/1040 | anders | ja | 46 |
| ed | 11160/234/4900 | 11222/234/4900 | anders | ja | 264 |
| getty | 938/210/38 | 940/210/38 | anders | keine Probe | 70 |
| hex | 5336/344/1268 | 3994/316/1188 | anders | ja | 61 |
| icheck | 7096/796/5868 | 5758/768/5788 | anders | ja | 89 |
| init | 5972/380/2420 | 4610/352/2340 | anders | keine Probe | 77 |
| kill | 4192/970/1120 | 2850/942/1040 | anders | ja | 49 |
| ld | 11020/1052/36004 | 9686/1024/35924 | anders | keine Probe | 181 |
| ln | 4646/1038/1120 | 3304/1010/1040 | anders | ja | 52 |
| login | 9830/1464/2958 | 8468/1436/2878 | anders | keine Probe | 75 |
| ls | 8872/732/3920 | 7540/704/3840 | anders | ja | 78 |
| mkdir | 4908/400/1160 | 3562/372/1080 | anders | ja | 54 |
| mkfs | 9004/704/2764 | 7714/676/2684 | anders | ja | 106 |
| mknod | 4308/1002/1120 | 2964/974/1040 | anders | ja | 48 |
| mount | 4642/998/2144 | 3302/970/2064 | anders | ja | 51 |
| mt | 4588/1122/1128 | 3232/1094/1048 | anders | ja | 53 |
| mv | 7030/1158/1342 | 5690/1130/1262 | anders | ja | 93 |
| ncheck | 5996/440/25850 | 4650/412/25770 | anders | ja | 89 |
| nm | 6912/466/1204 | 5574/438/1124 | anders | ja | 83 |
| od | 6556/346/1180 | 5218/318/1100 | anders | ja | 90 |
| passwd | 8884/1606/3462 | 7546/1578/3382 | anders | ja | 79 |
| pr | 9128/526/8698 | 7796/498/8618 | anders | ja | 87 |
| ps | 8078/1136/14812 | 6722/1108/14732 | anders | keine Probe | 104 |
| pstat | 6856/1378/1142 | 5500/1350/1062 | anders | keine Probe | 92 |
| pwd | 4486/338/1710 | 3134/310/1630 | anders | ja | 55 |
| rm | 6574/568/1190 | 5226/540/1110 | anders | ja | 76 |
| rmdir | 4976/542/1120 | 3630/514/1040 | anders | ja | 70 |
| sh | 16746/1534/330 | 16746/1534/330 | gleich | ja | 1074 |
| size | 5056/362/1140 | 3714/334/1060 | anders | ja | 50 |
| strip | 4946/440/1182 | 3602/412/1102 | anders | ja | 68 |
| stty | 5998/1190/1134 | 4652/1162/1054 | anders | ja | 97 |
| sync | 114/2/2 | 114/2/2 | gleich | ja | 32 |
| tar | 16824/2254/5912 | 14798/2186/5832 | anders | ja | 203 |
| umount | 4456/1012/2144 | 3112/984/2064 | anders | ja | 51 |
| wc | 5172/324/1140 | 3836/296/1060 | anders | ja | 53 |
| who | 7528/476/1770 | 6198/448/1690 | anders | ja | 52 |

## 4. Befunde

* Keine Probendifferenz: weder c2-Wirkung (F1/F2/F6) noch latenter Fehler zeigt sich in den 43 Laufproben.  Das heisst nicht, dass F1/F2/F6 in diesen Programmen nichts aendern;
  die Proben sind Rauchproben (`mutos-plus/doc/laufprobe.md`).
* Groessen: ohne Wirkung des c2 auf kleine Programme (siehe 3).  Bei den grossen, mit dem Original noch vergleichbaren Programmen (libc-Anteil klein) sind unsere
  Abweichungen klein: `c0` +14 B, `ed` -62 B, `getty` -2 B, `echo` -18 B, `adb` und `sh` gleich.  Ob die Abweichung von F1/F2/F6 oder von den aelteren c2-Staenden des Originals
  (Plan 53 §2.1) kommt, ist nicht getrennt gemessen (Vergleich nur mit dem ausgelieferten c2 an echo/cat/wc: kein Unterschied).
* `c2`, `c1`, `as`, `cpp`, `ld`, `cc`, `c0` wurden hier mit der mitgelieferten libc gebaut und sind groesser als die Originale (nur Profil-`o`-Messung, nicht auf die Disketten gelegt).
* Nicht gemessen: Selbstbau-Fixpunkt der uebrigen Werkzeugkette mit diesen Binaeren (B6), Laufzeit gegen das Original.

## 5. libc mit sbrk-Behebung (Plan 53 B2a)

Stand 2026-12-15, *gemessen*.  Arbeitsordner `.../scratchpad/libc/`.

* **`libc.a`:** `basisbau.py libc`: `mutos-plus/userspace/libc/sbrk.s` im Gast mit `as -u` (Befehlszeile wie `wk_w8.py sbau`) assembliert (39 s), in die ausgelieferte `libc.a`
  an die Stelle des Glieds `sbrk.o` gesetzt (Reihenfolge, Kopfdaten, Fuellbyte nach der neuen Groesse; `libc_ersetzen`, Hosttest in `tests/test_plus_basisbau_libc.py`).
  Ergebnis 72002 B (ausgeliefert 71914 B), 140 Glieder; **einziges abweichendes Glied: `sbrk.o`** (212 -> 300 B; der Unterschied ist die Pruefung der Quelle aus Commit eb57bf8).
* **Einbau:** `usr_mit_c2(..., libc=...)` legt `lib/libc.a` auf dieselbe Kopie der usr-Diskette wie das c2 (`bauen --libc sbrk`); `disks/` unberuehrt.
* **ENOMEM ohne gesondertes Linken von `sbrk.s`:** `test_sbrk_enomem_nur_ueber_libc_a`: `ksbrk.c` mit `cc -s` nur gegen `-lc`.  Ausgelieferte libc: kein `wrap_up: -1 errno=12`;
  libc der Kopie: `plain: ok`, `wrap_up` und `wrap_down` je `-1 errno=12 break_unchanged` (bestanden, 218 s).
* **Neubau aller 55 Programme** (c2 `stage2.bin`, neue libc, 4 Sitzungen): 55 von 55 gebaut.  **Proben: `laufprobe.py pruefen`: 43 ok**, wie im ersten Lauf; die eine "FAIL"-Zeile ist `nroff`
  (keine Quelle, kein Kandidat, auch im ersten Lauf).  Kein Unterschied zum Original in den Proben.
* **Groessen:** gegenueber dem ersten Basisbau o wachsen **53 Programme um genau 26 B Text** (Data und bss gleich); `getty` und `sync` unveraendert (linken `sbrk` nicht).
  Beispiele (text): `c2` 18346 -> 18372, `sh` 16746 -> 16772, `adb` 21490 -> 21516, `echo` 1968 -> 1994.  26 B = das neue Glied (88 B groesser) minus das,
  was ld nicht braucht; die Zahl ist je Programm gleich, weil nur `sbrk` selbst sich aendert.
* Offen: libc auf den Disketten ersetzen; Selbstbau (B6) mit diesen Binaeren.

## 6. fltused/ffltpr (Plan 63 Teil B)

Stand 2026-12-15, *gemessen*.  `basisbau.py bauen --libc ffltpr --c1 FILE`: c2 `stage2.bin`, libc `libc_ffltpr.a` (aus `libc_sbrk.a`: `fltpr.o` neu mit `fltused`, vor `doprnt.o`,
dazu `ffltpr.o`; 72112 B, 141 Glieder), `c1` Stufe 2 aus Plan 63 A (emittiert `X fltused`); beides auf einer Kopie der usr-Diskette (libc.a zuerst, dann c1).  4 Sitzungen.
Ergebnis: **55 von 55 gebaut**.  Groessen gegen den sbrk-Lauf (Abschnitt 5):

* **48 Programme: Text -1364 B** (Daten -28 B, bss -80 B): `ar as c0 c2 cat cc chmod chown clri cmp convert cp cpp date dcheck dd df hex icheck init kill ld ln login ls mkdir mkfs mknod mount mt mv ncheck nm od passwd pr ps pstat pwd rm rmdir size strip stty tar umount wc who` (Daten/bss: die Stub-Glieder haben weniger).
* **`c1`: -1342 B**: -1364 B Bibliothek, +22 B die `fltused`-Aenderung im c1-Quelltext selbst (Plan 63 A; der Vergleichslauf baute noch das alte c1).
* **unveraendert (0):** `adb echo ed getty sh sync`.  `echo ed getty sh sync` linken `printf` nicht; `adb` hat `double`-Ausdruecke (`REAL`), `c1` gibt `fltused` aus, `fltpr` bleibt (richtig).
* `c0` hatte im Original das echte `fltpr`, hat jetzt den Platzhalter (kein Gleitkomma-Ausdruck im Quelltext); die Originalgroesse von `c0` wird damit unterschritten.
* **Proben (`laufprobe.py pruefen --bin`):** 43 ok; `nroff` ohne Kandidat (wie immer).  Im ersten Gesamtlauf war `adb` rot, obwohl die Binaerdatei **bytegleich** zu der des
  sbrk-Laufs ist: `$r` haengt an einen Registerwert ein Symbol an (`_environ+#51`), sobald die Prozessnummer gross genug ist, und `adb` lief dort als letzte von zehn Proben.
  Behoben in `laufprobe.py` (`adb` beginnt immer eine neue Sitzung); dieselben zehn Proben danach 10 ok (*gemessen* 2026-12-15).

## 6. Programme mit geprueften Speicheranforderungen (Plan 53 B2a Schritt 3)

Stand 2026-12-16, *gemessen*.  `basisbau.py bauen --nur adb,dd,ed,sh --libc sbrk` (unser c2, `libc.a` mit `sbrk`-Behebung) mit den Quellen nach `mutos-plus/doc/speichermangel.md` Abschnitt 6, danach `laufprobe.py pruefen adb dd ed sh --bin ...`:
4 von 4 gebaut, **Proben 4 ok** (`adb`, `dd`, `ed`, `sh` wie im Original).

| Programm | Text vorher (Abschnitt 5) | Text jetzt | Aenderung |
|---|---|---|---|
| dd | 6650 | 6650 | 0 (`exit(0)` -> `exit(1)`) |
| ed | 11186 | 11218 | +32 |
| adb | 21516 | 21540 | +24 |
| sh | 16772 | 16836 | +64 |

Text/Data/bss jetzt: dd 6650/2024/1208, ed 11218/242/4900, adb 21540/6264/3116, sh 16836/1548/330.  Daten durch Schritt 3: `ed` +8 B, `sh` +14 B (neue Meldungstexte), `adb` und `dd` unveraendert (Unterschiede zum Original wie in Abschnitt 3 von der libc).

Die `erg`-Programme (`find`, `deroff`, `diff`, `expr`, `quot`, `tsort`, `lex`) gehoeren nicht zu den 55 Programmen des Basisbaus; ihre Staende stehen in `userspace/ergaenzung/NAME/fertig/` (neu mit der ausgelieferten Werkzeugkette, `erg.py alles` gleich dem Erwartungstext).
