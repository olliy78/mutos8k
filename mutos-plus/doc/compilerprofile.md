# Compilerprofile und Programmgroessen (Plan 53 B0)

Stand 2026-12-12, Branch `mutos-plus`.  AP B0 aus `doc/plan/53_fehlerbereinigung.md` §5: Bestand und **erste Fassung der Profiltabelle (alle `o`)**.
Fehlerliste und Bauwege: `mutos-plus/doc/fehler.md`.  Aussagen sind *gemessen* (mit Befehl), *abgeleitet* (mit Fundstelle) oder *Annahme*;
*nicht gemessen* steht mit Grund da, wo eine Messung ohne Gastlauf nicht moeglich war.  Es wurde **kein Gastlauf** gemacht.

## 1. Profile (aus Plan 53 §3, unveraendert uebernommen)

| Profil | Inhalt | Wann |
|---|---|---|
| `o` Standard | `cc -O` mit unserem c2 mit Fehlerbehebungen F1, F2, F6 (ohne Buchstaben = Verhalten des ausgelieferten c2) | Vorgabe |
| `s` Groesse | `o` + Groessenregeln (Plan 62 O4) | nahe der 64-KB-Grenze oder Tabellenprogramme |
| `p` Geschwindigkeit | `o` + Geschwindigkeitsregeln (Plan 62 O6), nur gemessen heisse Module | haeufig/lange laufende Programme |
| `n` ohne `-O` | kein Optimierer | nur mit Grund |

Abweichung vom Standard nur mit Messung (Groesse, Laufzeit oder konkretes Limit).  Jede Zuordnung steht hier mit Grund, Messwert, Datum.

**Erste Fassung (B0): alle Programme `o`.**  Dabei ist zu beachten (*gemessen*, `mutos-plus/doc/fehler.md` §3): der **heutige** Bauweg auf `mutos-plus` ist noch nicht `o`.
Die 55 Originalprogramme werden mit `xcc` + `c2x` und programmgebundenen Regelbuchstaben bytegleich zum Original gebaut (Nachbildung der aelteren c2-Staende, `pipeline.XCC_GLEICH`);
die Ergaenzungen mit dem **ausgelieferten** `cc -O -s` (ausgelieferter c2).  Profil `o` heisst erst nach B1 (Fehlerbehebungen im c2) und B2 (Basisbau `o` im Gast) etwas;
die Spalte "Profil" ist bis dahin der **Sollwert**, nicht der Ist-Bauweg.  Ausnahmen, die schon heute ohne `-O` gebaut werden (Profil `n`, mit Grund): `as_y.c`, `as_code.c`, `as_tab.c` (`as`), `lex`, `bc`, `dc` (Ergaenzungen).

## 2. Bezugswert der 64-KB-Grenze (*abgeleitet*, nicht im Gast ausgereizt)

`mutos-plus/kernel/c/sys1.c` `getxfile`: `ts = btoc(text)`, `ds = btoc(data + bss)`, `ss = btoc(nargc + ns) + 5` (SSIZE = 5 Klicks); `mutos-plus/kernel/c/ureg.c` `estabur`: Erfolg genau dann, wenn
`ts + ds + ss <= 256` (Klick = 256 B).  Es gibt kein getrenntes I/D (`doc/userspace/exp_ldi.md`).  Die Tabelle nennt daher

* **Summe** = Text + Daten + BSS in Byte,
* **Abstand** = 65536 - 256*(btoc(Text) + btoc(Daten+BSS)) - 5*256 = was bis zur Grenze fuer **Halde (`sbrk`) und tieferen Stapel** bleibt, ohne Kommandozeilenargumente (jeder Argumentklick verkleinert es),
* **Marke** `<4 KB` = Kandidat B5, `<8 KB` = beobachten.

Die Abstandsrechnung ist **statisch**.  Programme, die zur Laufzeit viel Halde nehmen (`c2`, `c2x`, `sort`, `yacc`, `as`-Eingaben), sind damit nicht erfasst; Halde je Programm ist *nicht gemessen*
(braucht Gastlaeufe; einzige vorhandene Messung: `c2 -` liefert `61K` Haldenspitze fuer `as_code`, `doc/userspace/wk_w10w.md` 2a).  Seit Plan 53 B1b lehnt `sbreak()` ein Wachsen ueber (SP - 512 B) mit `ENOMEM` ab (F5 behoben); vorher zeigte sich die Kollision als Absturz oder Haenger.  *Gemessen* (B1b): `c2` auf `as_code` erreicht `63K core` (Break `FB02`, SP `FF5C`).

## 3. Messung

*Gemessen* 2026-12-12 mit `python3 -I tools/plus/groessen.py --md` (nur Host: liest die a.out-Koepfe aus `k1520disktool get` der Original-Disketten des Emulatorprojekts, aus `userspace/ergaenzung/*/fertig/*.bin`, `mutos8000/userspace/make/make.bin`,
`mutos-plus/userspace/kregress/fertig/*.bin` und den lokalen Werkzeugbauten unter `mutos-plus/userspace/c2/work/bau`, `mutos-plus/userspace/cc/work/bau`).  Kopf: `magic text data bss syms entry unused flag` (`doc/userspace/pipeline.md`).
Die Groessen der 55 Originale gelten auch fuer den Bau auf `mutos-plus`: er ist bytegleich (`pipeline.py xccalle` 55/55, `doc/userspace/wk_w9b.md`; *nicht* neu im Gast wiederholt).
`nroff` (Diskette `nroff`) hat keine Quelle hier.  Die Diskette `cc1`/`cc2` tragen ausserdem aeltere/andere Staende von `cc as ld ed nm c0 c1 c2 cpp` (`ls`, *nicht vermessen*).

## 3a. Tabellen

### Originalprogramme der MUTOS-Disketten (nach Abstand aufsteigend)

| Programm | Disk | Text / Daten / BSS (B) | Summe | Abstand (B) | Marke | Profil | Bauweg auf mutos-plus | Funktionstest | Limit mit Beleg |
|---|---|---|---|---|---|---|---|---|---|
| as | usr | 22092 / 13706 / 17744 | 53542 | 10496 |  | o | xcc c2xas -XmkwWs76andgoquv; noopt: as_y.c,as_code.c,as_tab.c; libc alt | ja: Arbeitstest b4, Fixpunkt | symbol table overflow ab ~1500 lokalen Marken je Unterprogramm, overflow of __constk__ ab ~3000 Konstanten (werkzeugkette/as_dialekt.md); as_y.c, as_code.c, as_tab.c ohne -O (mutos-plus/userspace/as/link.txt) |
| nroff | nroff | 34600 / 5222 / 7642 | 47464 | 16384 |  | o | keine Quelle | nein: kein Quelltext, kein Test |  |
| ld | usr | 9686 / 1024 / 35924 | 46634 | 17408 |  | o | xcc c2xld -XpcmzkwW73t546eandgoquvfhij; libc alt | ja: Arbeitstest b8, Fixpunkt |  |
| c0 | usr | 23614 / 3196 / 12074 | 38884 | 25088 |  | o | xcc c2xc0 -Xbl; libc alt | ja: ueber cc (b4,b8, Fixpunkt) | HSHSIZ 420 (wk_w4.md) |
| c1 | usr | 30176 / 5582 / 1832 | 37590 | 26624 |  | o | xcc c2xc1 ohne -X; libc alt | ja: ueber cc (b4,b8, Fixpunkt) | im Original-Bau ohne c2-Regeln (wk_w10an.md); keine Groessengrenze gemessen |
| cpp | usr | 13202 / 3164 / 17780 | 34146 | 29952 |  | o | xcc c2xcpp -XpcmkwWs73tr56eandgoquvP; libc alt | ja: ueber cc (b4, Fixpunkt) | symsiz 500 (Abweichung von V7, wk_w2.md) |
| ncheck | cmd | 4650 / 412 / 25770 | 30832 | 33024 |  | o | xcc c2x Std-Satz; libc alt | ja: k63/k64 (Ausgabe gegen Host-Erwartung) | HSIZE 1103 (test_plus_cpa_k64) |
| adb | bin | 21490 / 6264 / 3116 | 30870 | 33280 |  | o | xcc c2xc0 -Xb; libc alt | nein: Plan 59: Vergleich gegen Original, Bytegleichheit |  |
| tar | bin | 14798 / 2186 / 5832 | 22816 | 41216 |  | o | xcc c2x -Xv; libc alt | nein |  |
| ps | cmd | 6722 / 1108 / 14732 | 22562 | 41472 |  | o | xcc c2x -Xuv; libc alt | ja: Arbeitstest b10, k65 |  |
| c2 | usr | 16976 / 1984 / 3296 | 22256 | 41728 |  | o | xcc c2xhz ohne -X; libc alt | ja: Arbeitstest b9 (cc -O, Groesse prf.o 1600 B), Fixpunkt | Halde 61K bei as_code mit `c2 -` (wk_w10w.md 2a): bei 64 KB Segment ~4,5 KB Reserve zur Spitze; F5 (sbreak ohne Pruefung) |
| sh | root | 16746 / 1534 / 330 | 18610 | 45312 |  | o | xcc c2xc1 -XH; Quelle v7fix; libc alt | ja: Arbeitstests b2,b3 (Pipes), alle Plan-60-Jobs laufen unter sh |  |
| pr | cmd | 7796 / 498 / 8618 | 16912 | 47104 |  | o | xcc c2x Std+T; libc alt | nein |  |
| ed | cmd | 11222 / 234 / 4900 | 16356 | 47616 |  | o | xcc c2xed -XpcmzkwWs73tr56andgoquvE; libc alt | nein |  |
| login | root | 8468 / 1436 / 2878 | 12782 | 51200 |  | o | xcc c2x Std-Satz; libc alt | ja: Anmeldung root im io-Test C3.4 (Boot bis #) |  |
| passwd | cmd | 7546 / 1578 / 3382 | 12506 | 51456 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| icheck | cmd | 5758 / 768 / 5788 | 12314 | 51712 |  | o | xcc c2xc1 Std+12; libc alt | ja: k63/k64, kregress |  |
| ls | root | 7540 / 704 / 3840 | 12084 | 51968 |  | o | xcc c2x Std-Satz; libc alt | ja: Arbeitstests b1,b5,b7 |  |
| ar | cmd | 8148 / 1886 / 1764 | 11798 | 52224 |  | o | xcc c2x Std-Satz; libc alt | nur indirekt: Test ranlib (erg) ruft ar r / ar t |  |
| mkfs | cmd | 7714 / 676 / 2684 | 11074 | 52736 |  | o | xcc c2xc1 Std+M; libc alt | ja: test_plus_cpa_k63 (mkfs im Gast), k64 (Prototyp, 128-Block-Grenze) | 128-Block-Grenze (test_plus_cpa_k64) |
| dcheck | cmd | 4074 / 424 / 5734 | 10232 | 53760 |  | o | xcc c2xc1 Std+12; libc alt | ja: k63/k64, kregress |  |
| cc | usr | 5902 / 618 / 2660 | 9180 | 54784 |  | o | xcc c2xcc -Xy; libc alt | ja: Arbeitstests b4,b8,b9, Selbstbau-Fixpunkt |  |
| who | cmd | 6198 / 448 / 1690 | 8336 | 55552 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| dd | cmd | 5284 / 1996 / 1128 | 8408 | 55552 |  | o | xcc c2xc1 -XpcmzkwWs7tr546eandgoquv12; libc alt | ja: kregress raw (Rohgeraet) |  |
| mv | cmd | 5690 / 1130 / 1262 | 8082 | 55808 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| pstat | cmd | 5500 / 1350 / 1062 | 7912 | 56064 |  | o | xcc c2x -Xuv; libc alt | ja: Arbeitstest pp (pi, pf schwach), k65 |  |
| init | root | 4610 / 352 / 2340 | 7302 | 56576 |  | o | xcc c2x Std-Satz; libc alt | ja: Boot bis login: (test_plus_cpa_io C3.3, kregress BOOT) |  |
| nm | cmd | 5574 / 438 / 1124 | 7136 | 56832 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| chown | cmd | 4386 / 1120 / 1628 | 7134 | 56832 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| stty | root | 4652 / 1162 / 1054 | 6868 | 57088 |  | o | xcc c2x Std-Satz; libc alt | nein: kein Test (io-Test C3.4 prueft die Tastenzeichen des Treibers, nicht das Programm) |  |
| date | root | 5144 / 614 / 1106 | 6864 | 57088 |  | o | xcc c2x Std-Satz; libc alt | schwach: Arbeitstest b6 nur 'nicht leer'; k63 setzt das Datum mit date und liest es nicht zurueck |  |
| rm | cmd | 5226 / 540 / 1110 | 6876 | 57088 |  | o | xcc c2x -XmzkwWs73tr46eandgoquv; libc alt | ja: k63 (Dateien loeschen, df danach) |  |
| od | cmd | 5218 / 318 / 1100 | 6636 | 57344 |  | o | xcc c2x -XpcmzkwWs7tr546eandgoquv; libc alt | nur indirekt: als Hilfsmittel in den Tests col/tabs (erg), Ausgabe wird verglichen |  |
| convert | cmd | 4182 / 404 / 2138 | 6724 | 57344 |  | o | xcc c2xcv -XpcmkwWs73tr546eandgoquvV; libc alt | nein |  |
| mount | root | 3302 / 970 / 2064 | 6336 | 57856 |  | o | xcc c2x Std-Satz; libc alt | ja: kregress kmount, test_plus_cpa_k62b/k62c/k63 |  |
| umount | root | 3112 / 984 / 2064 | 6160 | 57856 |  | o | xcc c2x Std-Satz; libc alt | ja: kregress kmount, test_plus_cpa_k62b/k62c/k63 |  |
| cmp | cmd | 4154 / 486 / 1074 | 5714 | 58112 |  | o | xcc c2xc1 Std+12; libc alt | ja: kregress (Plattenvergleiche m1/raw) |  |
| cat | root | 3782 / 290 / 1572 | 5644 | 58368 |  | o | xcc c2x Std-Satz; libc alt | ja: Arbeitstests b3,b7; kregress |  |
| ln | cmd | 3304 / 1010 / 1040 | 5354 | 58624 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| rmdir | cmd | 3630 / 514 / 1040 | 5184 | 58624 |  | o | xcc c2x Std-Satz; libc alt | ja: test_plus_cpa_k63 (Verzeichnisse anlegen/entfernen) |  |
| hex | cmd | 3994 / 316 / 1188 | 5498 | 58624 |  | o | xcc c2x -XpcmkwWs73tr546eandgoquv; libc alt | nein |  |
| mt | bin | 3232 / 1094 / 1048 | 5374 | 58624 |  | o | xcc c2x ohne -X; libc alt | nein: kein Bandgeraet im Emulator |  |
| cp | cmd | 3188 / 388 / 1612 | 5188 | 58880 |  | o | xcc c2x Std-Satz; libc alt | nur indirekt: Hilfswerkzeug in kregress (mount, raw, Wechselplatten), Ergebnis wird ausgewertet |  |
| pwd | cmd | 3134 / 310 / 1630 | 5074 | 58880 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| wc | cmd | 3836 / 296 / 1060 | 5192 | 58880 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| size | cmd | 3714 / 334 / 1060 | 5108 | 58880 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| clri | cmd | 3206 / 352 / 1554 | 5112 | 58880 |  | o | xcc c2x Std-Satz; libc alt | ja: test_plus_cpa_k64 (clri + icheck -s) |  |
| df | cmd | 3170 / 376 / 1554 | 5100 | 58880 |  | o | xcc c2x -XmzkwWs73tr546eandgoquv; libc alt | ja: k63/k64 (Blockzahl gegen Host) |  |
| strip | cmd | 3602 / 412 / 1102 | 5116 | 58880 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| kill | cmd | 2850 / 942 / 1040 | 4832 | 59136 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| mkdir | cmd | 3562 / 372 / 1080 | 5014 | 59136 |  | o | xcc c2x Std-Satz; libc alt | ja: test_plus_cpa_k63 |  |
| mknod | cmd | 2964 / 974 / 1040 | 4978 | 59136 |  | o | xcc c2x Std-Satz; libc alt | nein: k64 benutzt mknod() als Systemaufruf, nicht das Programm |  |
| chmod | cmd | 3326 / 368 / 1074 | 4768 | 59392 |  | o | xcc c2x Std-Satz; libc alt | nein |  |
| echo | cmd | 1986 / 166 / 1040 | 3192 | 60928 |  | o | xcc c2x Std-Satz; libc alt | ja: kregress (m1), k63/k64 Marken |  |
| getty | root | 940 / 210 / 38 | 1188 | 62976 |  | o | xcc c2xc1 Std+12; libc alt | ja: Boot bis login: (test_plus_cpa_io C3.3) |  |
| sync | root | 114 / 2 / 2 | 118 | 63744 |  | o | xcc c2x Std-Satz; libc alt | schwach: in fast allen Tests benutzt, Wirkung (Schreiben) nur indirekt (k62/k63 lesen zurueck) |  |

### Ergaenzungen unter userspace/ergaenzung (nur mutos-plus; nach Abstand aufsteigend)

| Programm | Text / Daten / BSS (B) | Summe | Abstand (B) | Marke | Profil | Bauweg | Funktionstest | Limit mit Beleg |
|---|---|---|---|---|---|---|---|---|
| yacc | 24214 / 4324 / 28192 | 56730 | 7168 | <8 KB | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) | nur Klasse SMALL (300 Zustaende, 200 Produktionen, 127 Terminale), groessere Grammatiken: out of space (erg_e3a.md, README E3) |
| fgrep | 6738 / 564 / 49182 | 56484 | 7424 | <8 KB | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) | BSS 49182 B gemessen (Ursache nicht untersucht) |
| egrep | 9820 / 1454 / 31506 | 42780 | 21248 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| lex | 29468 / 6936 / 4832 | 41236 | 22784 |  | n | Gast cc -DSMALL -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) | ohne -O (Abbruch nach 18e9 Zyklen; erg_e3d.md), -DSMALL |
| sed | 14792 / 1322 / 22682 | 38796 | 25344 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| dc | 31728 / 1430 / 3220 | 36378 | 27648 |  | n | Gast cc -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) | ohne -O (Zyklusgrenze; erg_e3c.md), in 3 Dateien geteilt (as-Grenze) |
| vmake | 18672 / 3718 / 6430 | 28820 | 35328 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) | kennt $(X:.c=.o) nicht (erg_e3b.md) |
| m4 | 13162 / 2312 / 10826 | 26300 | 37632 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| bc | 11442 / 5068 / 9502 | 26012 | 38144 |  | n | Gast cc -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) | ohne -O (c2 bricht ab; erg_e3c.md), MEMSIZE 4000 |
| fsck | 16126 / 2574 / 3638 | 22338 | 41728 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) | in 3 Dateien geteilt, Rohlesen hoechstens 8 Bloecke (README Plan 56) |
| quot | 9984 / 726 / 11344 | 22054 | 41984 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| ranlib | 6814 / 468 / 9662 | 16944 | 47104 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| lpd | 10214 / 2524 / 2576 | 15314 | 48896 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| diff3 | 7660 / 436 / 6218 | 14314 | 49920 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| find | 10472 / 1080 / 2250 | 13802 | 50176 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test), schwach: Erwartung = Gastausgabe, von Hand gegen das Handbuch geprueft |  |
| sort | 10206 / 1626 / 2214 | 14046 | 50176 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| deroff | 11514 / 404 / 1872 | 13790 | 50432 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| newgrp | 7884 / 1964 / 3578 | 13426 | 50688 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| diff | 10574 / 578 / 1236 | 12388 | 51456 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| expr | 8796 / 1772 / 1866 | 12434 | 51456 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| format | 5052 / 1364 / 5728 | 12144 | 51968 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| du | 5306 / 446 / 5662 | 11414 | 52736 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test), schwach: nur Dateizweig |  |
| su | 7378 / 1214 / 2854 | 11446 | 52736 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| wall | 5834 / 384 / 5190 | 11408 | 52736 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| lpr | 8184 / 1012 / 1918 | 11114 | 52992 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| cb | 7158 / 416 / 2612 | 10186 | 54016 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| file | 7398 / 1054 / 1656 | 10108 | 54016 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test), schwach: erkennt keine Z8000-Programme (V7-Magic) |  |
| grep | 7044 / 624 / 2230 | 9898 | 54016 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| tsort | 8062 / 716 / 1140 | 9918 | 54016 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| join | 7088 / 396 / 2420 | 9904 | 54272 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| col | 6438 / 348 / 2474 | 9260 | 54528 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| uniq | 5576 / 442 / 3150 | 9168 | 54784 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| diffh | 6916 / 620 / 1278 | 8814 | 55040 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test), schwach: diff -h im Gast nicht testbar |  |
| chgrp | 5708 / 1144 / 1898 | 8750 | 55296 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| crypt | 6088 / 356 / 1960 | 8404 | 55552 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| write | 6578 / 606 / 1276 | 8460 | 55552 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| look | 5774 / 464 / 1698 | 7936 | 56064 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test), schwach: ohne /usr/dict/words |  |
| time | 5532 / 1086 / 1168 | 7786 | 56320 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test), schwach: nur Aufruf und Exitstatus |  |
| nice | 5194 / 998 / 1166 | 7358 | 56576 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test), schwach: nur Aufruf und Exitstatus |  |
| cal | 4898 / 538 / 1552 | 6988 | 56832 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| checkeq | 5546 / 564 / 1142 | 7252 | 56832 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| comm | 5674 / 360 / 1156 | 7190 | 56832 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| split | 5284 / 322 / 1250 | 6856 | 57088 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| rev | 4844 / 292 / 1398 | 6534 | 57600 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| sum | 4922 / 330 / 1140 | 6392 | 57600 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| mesg | 4530 / 348 / 1184 | 6062 | 58112 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test), schwach: stderr auf /dev/console |  |
| sleep | 4368 / 294 / 1166 | 5828 | 58112 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| tail | 1692 / 58 / 4132 | 5882 | 58112 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) | tail -2 ohne Schlusszeilenumbruch: drei Zeilen (offen, README) |
| tty | 4406 / 292 / 1152 | 5850 | 58112 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test), schwach: nur ohne Terminal getestet |  |
| touch | 4314 / 322 / 1120 | 5756 | 58368 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| yes | 3898 / 274 / 1120 | 5292 | 58624 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| tr | 2970 / 176 / 1840 | 4986 | 59136 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| tabs | 2986 / 304 / 1040 | 4330 | 59648 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| makekey | 1324 / 842 / 1134 | 3300 | 60672 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| basename | 1972 / 166 / 1040 | 3178 | 60928 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| test | 2712 / 146 / 12 | 2870 | 61184 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| tee | 1158 / 66 / 1070 | 2294 | 61696 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |
| uname | 720 / 106 / 30 | 856 | 63232 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test), schwach: Erwartung auf plus abweichend (BEKANNT_PLUS) |  |
| update | 486 / 30 / 46 | 562 | 63488 |  | o | Gast cc -O -s (ausgelieferter c2, libc.a der Diskette) | ja (erg.py test) |  |

### Eigenbau und Werkzeughilfen

| Programm | Art | Text / Daten / BSS (B) | Summe | Abstand (B) | Marke | Bemerkung |
|---|---|---|---|---|---|---|
| c2xc1 | lokal | 30160 / 4318 / 2452 | 36930 | 27136 |  | userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md) |
| c2xcpp | lokal | 26110 / 2446 / 2316 | 30872 | 33280 |  | userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md) |
| c2xed | lokal | 25750 / 2384 / 2316 | 30450 | 33536 |  | userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md) |
| c2xas | lokal | 23832 / 2256 / 2268 | 28356 | 35584 |  | userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md) |
| c2xk | lokal | 23556 / 2364 / 2268 | 28188 | 35584 |  | userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md) |
| c2xcv | lokal | 22104 / 2328 / 2268 | 26700 | 37376 |  | userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md) |
| c2xcc | lokal | 21924 / 2204 / 2268 | 26396 | 37632 |  | userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md) |
| c2xld | lokal | 21422 / 2364 / 2268 | 26054 | 37888 |  | userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md) |
| c2xhz | lokal | 21504 / 2136 / 2268 | 25908 | 38144 |  | userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md) |
| c2x | lokal | 21168 / 2136 / 2268 | 25572 | 38400 |  | userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md) |
| c2xc0 | lokal | 21186 / 2310 / 2268 | 25764 | 38400 |  | userspace/*/work/bau (git-ignoriert, nicht eingecheckt); Laufzeit-Halde nicht gemessen (as_code ist der Engpass, wk_w10w.md) |
| make | eigen | 12340 / 934 / 1268 | 14542 | 49408 |  | mutos8000/userspace/make/make.bin, Eigenbau; Funktionstest mutos8000/userspace/make/test (Arbeitstest, nicht in pytest) |
| xcc | lokal | 6206 / 668 / 2702 | 9576 | 54272 |  | mutos-plus/userspace/cc/work/bau/xcc_c2_s.bin (lokal); Wrapper, kein Heap-Problem erwartet (Annahme) |

### Kernel-Testprogramme mutos-plus/userspace/kregress (Plan 60)

14 Programme (kmem kfa kfs kraw kfb kdev kproc kpipe kboot kfull kgr kmount ksig kfork); kleinster Abstand 36608 B (kmem), groesster Summe 27400 B.  Sie sind selbst Tests, kein Profilkandidat.


## 4. Kandidaten nahe an der Grenze

* **Statisch unter 4 KB Abstand: keiner** (*gemessen*).  Kleinster Abstand der Programme: `yacc` 7168 B (Summe 56730 B), `fgrep` 7424 B (56484 B), dann `as` 10496 B (53542 B), `nroff` 16384 B, `ld` 17408 B.
  Beide `<8 KB`-Programme sind Ergaenzungen (nur `mutos-plus`); von den Originalen ist `as` das engste.
* `yacc`: Groessenklasse SMALL ist schon die Verkleinerung (MEDIUM = 78314 B, ueber 64 KB, `erg_e3a.md`); der gemessene Wert 56730 B weicht von `README.md` Z. "56 714 B" um 16 B ab (*Annahme*: dort ohne Kopf gezaehlt; nicht geklaert).
* **Dynamisch engstes Werkzeug: `c2` und die `c2x`-Varianten.**  Mit dem Original-`c2` erreicht `as_code.s0` 61K Halde (Spitze) im 64-KB-Segment, die `c2x`-Bilder sind statisch 3,3 bis 14,7 KB groesser als `c2` (Summen: `c2x` 25572 ... `c2xc1` 36930 B gegen `c2` 22256 B);
  der Fehler F5 zeigte sich dort schon einmal (`wk_w10w.md`).  Die heutigen c2x-Bauten laufen (as bytegleich mit `c2xas`), die **aktuelle Haldenspitze von `c2xas` auf `as_code.s0` ist nicht gemessen** (Gastlauf `c2x -` auf der c1-Ausgabe, c1 fuer `as_code` ~25 min).  Das ist der wichtigste offene Messwert fuer B5.
  `c2xc1` ist mit 36930 B Summe das groesste c2x-Bild; es baut `c1 cmp icheck dcheck dd getty mkfs sh` und wurde nicht auf Haldenspitze gemessen.
* Zu Plan 53 §2.2 "`c2x`: Bild 27 138 B (wk_w10af.md)": lokal liegt **kein** c2x-Bild mit dieser Groesse (Dateien 23320 ... 34494 B, Summen s. Tabelle); der Wert stammt vermutlich von einem fruehen Stand (*Annahme*, nicht nachgeprueft).
* Kernelnahe Testprogramme (`mutos-plus/userspace/kregress`): groesstes ist `kmem` (Summe 27400 B); keine Kandidaten.

## 5. Bekannte Limits (Plan 53 §2.2) mit Beleg und Stand

| Limit | Beleg | Stand/Bemerkung |
|---|---|---|
| 64 KB je Prozess, kein getrenntes I/D | `mutos-plus/kernel/c/sys1.c`, `ureg.c` (gelesen); `doc/userspace/exp_ldi.md` (gemessen: E811 nimmt der Kernel nicht) | oben in der Tabelle als Abstand |
| `yacc` nur SMALL (300 Zustaende, 200 Produktionen, 127 Terminale) | `erg_e3a.md`, `README.md` E3 | Abstand 7168 B: frei werdender Platz (Profil `s`) koennte das heben, **eigene Entscheidung** (Plan 53 §3 Regel 4) |
| `as`: `symbol table overflow` ab ~1500 lokalen Marken je Unterprogramm; `overflow of __constk__` ab ~3000 Konstanten | `doc/werkzeugkette/as_dialekt.md`; getroffen in `wk_w10af.md`, `wk_k1.md`, `wk_k3.md` | betrifft Bau grosser c2x-Varianten und Schnipseldateien, nicht die Laufzeit der Programme; Grund fuer `noopt` bei `as_y.c`/`as_code.c`/`as_tab.c` ist ein anderer (c2 haengt bei > ~10 KB initialisierter Daten je Modul, `wk_w7e.md`; `encode` ist im Original unoptimiert, `wk_w7w.md`) |
| `c2x`: vier Regelgruppen zusammen sprengen die Symboltabelle von `as` | `c2gegen.VARIANTEN`, `c2xall` | Grund fuer zwoelf getrennte Varianten (je Programm eine) |
| Heap gegen Stapel ohne Pruefung (F5) | `mutos-plus/kernel/c/sys1.c` `sbreak` (gelesen: keine Pruefung); `wk_w10w.md` | offen, B1; Regressionstest nicht vorhanden (`mutos-plus/doc/kregress.md` §6.5: ausdruecklich nicht getestet) |
| `dc`, `bc`, `lex` nur ohne `-O` | `erg_e3c.md`, `erg_e3d.md` | Profil `n` mit Grund; Ursache im ausgelieferten c2 (Zyklusgrenze/Abbruch) |
| Gast-`/tmp`-Platte voll bei grossen Quellen (Stufenbau ab 20000 B) | `doc/userspace/pipeline.md` | betrifft den Bau, nicht die Programmgroesse |

## 6. Programme ohne Funktionstest (Eingabe fuer B2)

"Funktionstest" heisst: ein Gasttest, der das Programm ausfuehrt und die Ausgabe/Wirkung auswertet.  Die Bytegleichheit zum Original (`xccalle`) gilt hier **nicht** als Funktionstest: sie bricht mit Profil `s`/`p` weg (Plan 53 §1 Ziel 3).
Grundlage ist eine Durchsicht der Tests (`tests/test_plus_cpa_*.py`, `tools/plus/kregress_katalog.py`, `tools/plus/gastbau.py`, `userspace/ergaenzung/*/test`, `mutos8000/userspace/make/test`) auf Aufrufe des Programms; *abgeleitet* (rg nach dem Namen, Treffer von Hand geprueft), nicht durch Lauf bestaetigt.

**Stand B2 Schritt 2 (2026-12-12):** 44 der 56 Programme haben eine Laufprobe (`mutos-plus/doc/laufprobe.md` §3); damit sind alle Luecken der B0-Liste
geschlossen: `chmod kill ln wc size pwd mknod who mv nm strip chown pr ar od cp date sync` (Schritt 1) sowie `passwd ed hex convert mt tar adb
stty nroff` und die nur indirekt oder ohne tauschbares Binary getesteten `cat echo ls cmp dd mkdir rm rmdir sh mkfs icheck dcheck ncheck clri df
mount umount` (Schritt 2).  Ohne Probe, mit anderem Test: `ps pstat` (kregress `b10 pp pi pf`, k65), `login init getty` (Boot-Test),
`cc c0 c1 c2 cpp as ld` (Selbstbau-Fixpunkt, Arbeitstests; Begruendung `laufprobe.md` §3a).  Die Spalte "Funktionstest" der Tabellen oben ist der
Stand B0.  `mt` ist nur bis zum `ioctl` pruefbar (kein Bandgeraet).

**Ergaenzungen:** alle 59 `userspace/ergaenzung/*` haben `test/befehle.sh` + `erwartet.txt` (`erg.py test`, `tests/test_erg.py`); schwach: `tty` (nur ohne Terminal), `time` und `nice` (nur Aufruf/Exitstatus), `look` (ohne Woerterbuch), `find` (Erwartung = Gastausgabe), `du` (nur Dateizweig), `diffh` (nicht testbar), `file` (keine Z8000-Programme).  `erg.py stand`: alle 59 Bauten `aktuell` (*gemessen* 2026-12-12; sagt nichts ueber den Testerfolg, den kein Lauf hier bestaetigt).
**Werkzeugkette:** `cc c0 c1 c2 as ld cpp` laufen im Test `cc -c`/`cc -O` (b4, b8, b9) und im Selbstbau-Fixpunkt (`test_plus_selbstbau.py -k lang`); es gibt **keinen** Test, der eine einzelne Stufe (z. B. `c2` allein gegen Soll-Ausgabe) pruefte -- Ausnahme Host: `tests/test_hostc2.py`, `test_c2x_*.py` (c2/c2x am Korpus).  `xcc` und `c2x` sind nur ueber Bytegleichheit (`xccalle`) belegt.
**Eigenbau `make`:** Arbeitstest `mutos8000/userspace/make/test` (README "Gast-Bau und Pruefung"), nicht in pytest.

## 7. Weiche Abweichungen vom Plan-Text

1. Plan 53 §3 nennt das Standardprofil `o` "unser c2 mit Fehlerbehebungen"; **heute** (B1 offen) baut kein Programm so (Ist siehe §1 und `fehler.md` §3).  Die Spalte "Profil" ist Sollwert.
2. "Abstand zur 64-KB-Grenze": der Plan nennt keinen Bezugswert; hier statisch aus `getxfile`/`estabur` abgeleitet (Klickrundung, 5 Stapelklicks, ohne Argumente).  Eine Laufzeitprobe ("groesstes ladbares Programm", Plan 60 §3 MEM) steht aus.
3. Plan 53 §2.2 nennt `c2x` 27 138 B; lokal nicht reproduzierbar (§4).
4. Die Tabelle fuehrt nur 55 Originale + `nroff`; der Plan spricht von "Userspace der MUTOS-Disketten" -- `mt`, `adb`, `tar` (Diskette `bin`) sind dabei; Programme der Disketten `cc1`/`cc2` sind Doppelstaende (nicht vermessen).
5. "Funktionstest vorhanden" ist hier dreiwertig (ja / schwach-indirekt / nein), nicht zweiwertig.
6. Die Laufzeithalde (dynamischer Abstand) ist nicht gemessen; ohne sie sagt "kein Kandidat unter 4 KB" nur etwas ueber die statische Groesse.
