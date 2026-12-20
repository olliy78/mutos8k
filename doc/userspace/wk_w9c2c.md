# W9c2c: as bytegleich, Stufe 0 im Gast, c2x-Varianten im Gast, Gruppenbau (Plan 52)

Stand 2026-12-11, Branch `us-wk-w9c2c` (aus `main` 38990ae).  Alles *gemessen* (`K1520EMU=/home/olliy/projects/a5120emu`), sonst als *Annahme* markiert.
Werkzeug: `tools/userspace/w9c.py` (neu: `variante`, `gruppe`, `gruppe_dateien`, `gruppe_befehle`, `plan_variante`; `instage_lauf(p=, tag=)`).

## 1. as: Ursache und Behebung

Ursache (gemessen, `lauf.log` von W9c2b): in Stufe 3 steht `no space on dev 4/1` -- der Link lief auf der vollen Arbeitsdiskette ab und das Ergebnis wurde bei 25088/26112 B abgeschnitten.  Es fehlte also weder ein Modul noch war eine Quelle gekuerzt; auf W lagen nach dem Archivbau noch alle Mitglieds-`.o`/`.s`/`.err`-Dateien und `asm.out`.  Behebung: `mk_stufe` leert diese Dateien (`>datei`) nach `mklib` und vor dem Link.  Ergebnis: **as 35814 B BYTE-IDENTICAL**, 3 Stufen, 2 Quelldisketten, 450 s, 134 KB frei danach.

## 2. Stufe 0 und c2x-Varianten im Gast

* `w9c.py xcc`: xcc aus `cc.c` mit dem Original-`cc -O -DXCC '-DC2XPATH="/tmp/c2x"'` im Gast, **68 s**, 8248 B (= `xcc_gast` aus W9c2a).  Eigene Arbeitsdiskette X0, Ergebnis `o/xcc`.
* `w9c.py variante VAR`: c2x-Variante aus den c2-Quellen (`c2gegen.py var`) mit dem Original-`cc` und Original-`/usr/lib/c2` im Gast (2 Stufen, 1 Quelldiskette; **c2xc1 3 Stufen**, 2-Stufen-Lauf endete mit `no space`, 1556 s vertan).  Ergebnis `o/c2` auf einer Variantendiskette, verglichen mit `mutos8000/userspace/c2/work/bau/VAR_c2.bin`.

| Variante | Bytes | im Gast | Zeit |
|---|---|---|---|
| c2x | 23320 | BYTE-IDENTICAL | 412 s |
| c2xc1 | 34494 | BYTE-IDENTICAL | 561 s |
| c2xcc | 24144 | BYTE-IDENTICAL | 512 s |
| c2xcv | 24448 | BYTE-IDENTICAL | 507 s |
| c2xld | 23802 | BYTE-IDENTICAL | 477 s |
| c2xc0 | 23512 | BYTE-IDENTICAL | 433 s |
| c2xed | 28150 | BYTE-IDENTICAL | 539 s |

Eine Variante dauert 7-9 min (nicht 11-12 wie in wk_k2.md).  **Nicht gebaut** (kein Programm dieses Pakets braucht sie): c2xcpp (cpp), c2xk (Kernel, W9c2d), c2xhz (c2), c2xas (as), c2xall (nur Regression).  c2xhz/c2xas laufen in W9c2b/Abschnitt 1 noch mit der Host-Variante.

## 3. Gruppenaufbau

Laufwerke wie W9c2b: A=/usr (getauscht), B=Gruppendiskette G auf /tmp, C=root.  G enthaelt Quellen, Header und libc_alt-Quellen der Gruppe, `libar` (original `ar`; nicht `ar`, weil das Programm `ar` ein Verzeichnis `ar` auf G braucht), `bau`, je Programm `NAME/mk`, Platzhalter `xcc`/`c2x` (0755).  Befehle (`gruppe_befehle`): `umount /dev/rk0`; Tausch gegen X0; `mount ..;cat /mnt/o/xcc >/tmp/xcc;umount`; Tausch gegen Variantendiskette; `cat /mnt/o/c2 >/tmp/c2x`; Tausch gegen usr; `mount /usr; sh /tmp/bau PROG..`.  xcc und c2x kommen so **nur aus Gastbauten**.  Jedes `mk` leert Zwischendateien (Mitglieder, Archiv, Quellen) nach Gebrauch.  Ergebnisse bleiben auf G (`o/NAME`); der Host liest nur zum abschliessenden `cmp` (`w9c.py vergleich`).  Die Varianten c2xc1/-cc/-cv/-ld/-c0/-ed liefen als eigene Variantendisketten, ein Programm je Variante.

Fehlschlaege auf dem Weg: (a) `login ls ...` mit 6 Programmen auf G (64 KB frei): `no space`, login/ls ohne Ergebnis -- danach login/ls getrennt; login einzeln in der Gruppe `login ls` 11316 B (falsch, Archiv zu gross durch Platzmangel), allein 9920 B gleich.  (b) `ar` als Datei und Verzeichnis kollidierten (`IsADirectoryError`).  (c) tar: `Premature EOF` im Archiv (64 Mitglieder, Archiv + Objekte passten nicht zweimal): `mklib` haengt jetzt Mitglied fuer Mitglied an und leert das `.o` sofort.  (d) c0 (6 Module, 80 KB): nur ueber den Stufenfluss (2 Stufen).

## 4. Ergebnis

| Programm(e) | Diskette / Lauf | Stufen | Bytes | G |
|---|---|---|---|---|
| cat 4088, date 5774, init 4978 | r1 (c2x) | 1 | je = Original | ja |
| mount 4288, stty 5830, sync 132, umount 4112 | r2 (c2x) | 1 | gleich | ja |
| login 9920 | r4 | 1 | gleich | ja |
| ls 8260 | r3 | 1 | gleich | ja |
| getty 1166, cmp 4656, dcheck 4514, icheck 6542 | c1a (c2xc1) | 1 | gleich | ja |
| dd 7296, mkfs 8406 | c1b (c2xc1) | 1 | gleich | ja |
| cp df echo hex kill ln | ca2 | 1 | gleich | ja |
| mkdir mknod mt mv ncheck | ca3 | 1 | gleich | ja |
| od 5552, pr 8310 | cb1 | 1 | gleich | ja |
| pstat pwd rm rmdir | cb2 | 1 | gleich | ja |
| size strip wc who | cb3 | 1 | gleich | ja |
| ar 10050 | cc1 | 1 | gleich | ja |
| chmod chown clri | cc2 | 1 | gleich | ja |
| nm 6028, passwd 9140 | cc3, cc4 | 1 | gleich | ja |
| ps 7846 | ps | 1 | gleich | ja |
| cc 6536 / convert 4602 / ld 10726 / ed 11472 | je eigene Variante c2xcc/-cv/-ld/-ed | 1 | gleich | ja |
| tar 17000 | tar2 | 1 | gleich | ja |
| c0 26826 | instage (Stufenfluss, **xcc/c2x vom Host**) | 2 | gleich | nein |
| sh 18296, c1 35774, c2 18976 | W9c2b (xcc/c2x vom Host) | 2-3 | gleich | nein |
| as 35814 | instage (xcc vom Host, c2xas vom Host) | 3 | gleich | nein |

Zaehlung: **53 von 55 bytegleich im Gast gebaut**; davon **48 rein gastseitig** (xcc und c2x aus Gastbauten, G ja), 5 (c0, sh, c1, c2, as) mit xcc/c2x vom Host.  Gruppenlaeufe 90 s-13 min (tar 758 s, weil je Mitglied ein `ar r`).

## 5. Rest

* **cpp, adb** noch nicht gebaut (cpp: 2 Module, braucht c2xcpp; adb: 16 Module, c2xc0, Stufenfluss `STAGEN`).
* c0, sh, c1, c2, as auf guest-only umstellen: Stufenfluss soll xcc/c2x aus X0/Variantendisketten holen (`get` wie `gruppe_befehle`); c2xhz/c2xas im Gast bauen.  Verteilung auf eine Gruppendiskette je Variante liegt als `gruppe_dateien` bereit.
* Die Variantendisketten wurden je Programm neu gebaut; eine gemeinsame Diskette fuer mehrere Varianten (cat nach `v/VAR`) ist nicht erprobt.
* `tools/userspace/w9c.py --check` nicht neu gelaufen (*Annahme*: unveraendert).

## 6. W9c2d (Kernel)

Quellen/Header/`c2xk`-Variante/Assembler-Referenz auf Quelldisketten verteilen (`mutos8000/kernel/c` 249 KB, *Annahme* 4-5 Disketten); c2xk im Gast bauen (Verfahren wie Abschnitt 2); Objekte bleiben auf G, bei Platzmangel zweite Arbeitsdiskette mit Uebergabe per `cat` (Abschnitt 3); Mitglied-fuer-Mitglied-Archiv und `>`-Leeren uebernehmen.
