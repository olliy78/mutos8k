# W9c2a: drei Laufwerke, Arbeitsdiskette, c1-Machbarkeit, libc_alt und xcc im Gast (Plan 52)

Stand 2026-12-11, Branch `us-wk-w9c2a` (aus `main` aed6c13).  Alles *gemessen* (`K1520EMU=/home/olliy/projects/a5120emu`), soweit nicht als *Annahme* markiert.
Werkzeug: `tools/userspace/w9c.py` (umgebaut; die Vier-Laufwerke-Teile von W9c1 sind ersetzt).

## 1. Entscheidungen des Eigentuemers und das Dreilaufwerk-Layout (gemessen)

| Laufwerk | Gast | Inhalt |
|---|---|---|
| A | `/dev/rk0`, `/usr` | Original-`usr` (unveraendert, nur gelesen) |
| B | `/dev/rk1`, **`/tmp`** | **eine** Arbeitsdiskette (Quellen, `xcc`, `c2x`, `ar`, libc_alt-Glieder, Zwischendateien, Ergebnis `o/NAME`) |
| C | `/dev/rk2`, `/` | Original-`root` (vom Kernel festgelegt: `rootdev = swapdev = 0402`) |

* Die Reihenfolge A/B/C funktioniert ohne Aenderung: der Lader steckt in A, wird ausgeworfen, dann `mount A usr`, `mount B arbeit`, `mount C root` im Debugger, im Gast `/etc/mount /dev/rk0 /usr; /etc/mount /dev/rk1 /tmp`.  Bootet mit `--laufwerke K5601,K5601,K5601` (drei Laufwerke) ohne Befund (`sitzung()` in `w9c.py`).
* **Wie `cc` sein `/tmp` waehlt:** fest im Programm, `mutos8000/userspace/cc/cc.c`: `tmp0 = copy("/tmp/ctm0XXXXXX")`; kein Schalter, keine Umgebungsvariable.  Daher wird die Arbeitsdiskette **selbst auf `/tmp` eingehaengt** (die Zwischendateien `ctm0..5` liegen damit auf der Arbeitsdiskette).  Die Wurzel (40 KB frei) wird nie beschrieben.
* Eine frische Arbeitsdiskette (26x128 MFM, ca. 60 Inodes) hat **228 KB frei**; 152 Inodes (Vorgabe) 236 KB; je 16 Inodes ein Block.  Inodes muessen **grosszuegig** sein: `sh` hat mit zu knappen Inodes (zusaetzlich 3 Dateien je libc-Glied: `.s`, `.err`, `.o`) im Gast `Can't create temp` / `Write error on temp` geliefert (147 Dateien belegt, 66 vorgesehen + 24 + ...).  Jetzt `inodes_fuer(d, 60 + 3*Glieder)`; die Inode-Tabelle kostet 2 KB je 64 Inodes, das ist billig gegen den Fehlschlag.
* Aufbau der Arbeitsdiskette (Wurzelverzeichnis = `/tmp` im Gast): `xcc` (0755), `c2x` (0755, **die** Variante des Programms, eine Kopie; bei mehreren Varianten `v/VAR` + Platzhalter), `ar` (Originalbinary von `cmd`, 0755), `bau` (`sh /tmp/bau NAME..`), `fertig1..8`, `fertigs` (Endmarken fuer den Debugger), `o/` (Ergebnisse), `ia/` (Quellen der A-Glieder aus `libc_alt/init`, einmal je Diskette), `NAME/` (Quellen, Header, `mk`, `mklib`, `s/` mit den G-Gliedern).  Ablauf: `sh /tmp/bau NAME` -> `mklib` (libc_alt) -> `mk` (xcc/cc je Modul, Link).
* **Kein Binaerpatch mehr:** `xcc` wird im Gast gebaut (Abschnitt 4).

## 2. c1 (schwerster Fall): passt **nicht** auf eine Arbeitsdiskette (gemessen); in drei Stufen bytegleich

**Einzeldiskette (A=/usr, B=Arbeit, C=Wurzel), alle Quellen auf einer Diskette:** Datenmenge 178 KB (Quellen 118 KB, `c2x` 34 KB, `libc_alt0.a`, `xcc` 8 KB, Header), **55 KB frei**.  Lauf 166 s, `o/c1.err`: `c_ : line: 1898. syntax error ... illegal --totab-- in PASS1 ... error exit from assembler`, `ld:c10.o: cannot open`; kein Ergebnis.  Ursache (Sonde): der `as` bekam eine abgeschnittene Assemblerdatei (Diskette voll).

**Messung des Spitzenbedarfs** (`c10.c`, 32385 B, Durchgangsweise mit `ls -l` nach jedem Durchgang, Dateien `ci`/`c1`/`c2`/`c5`/`c3`):

| nach | Groesse der Temp-Dateien |
|---|---|
| cpp | `ci` 25939 B |
| c0 | `c1` 42396 + `c2` 5122 B (`ci` leer gemacht) |
| c1 | `c5` 52362 B |
| c2x -XB | `c5` 52362 + `c3` 48730 B = **101 KB Spitze** |
| as | `c3` 48730 + `c10.o` 28284 B |

(Spitze also rund das 3,1fache der Quelle; `c11.c` hat 44594 B Assembler, Spitze ca. 90 KB *abgeleitet*.)  Fehlbetrag auf der Einzeldiskette: **mindestens 101 - 55 = 46 KB** fuer `c10` allein, dazu die anwachsenden Objekte (c10.o 28, c11.o 27, c12.o 17, c13.o 6 KB).

**Abhilfen in der Reihenfolge des Eigentuemers:**
1. **Diskettenwechsel/Aufteilung der Quellen: reicht.**  `STUFEN["c1"]` in `w9c.py`, drei Arbeitsdisketten nacheinander (je ein Gastlauf mit Neustart):

| Stufe | Inhalt | frei vorher | frei nachher | Gastzeit |
|---|---|---|---|---|
| 1 | `c10.c c12.c` (+ `xcc`, `c2x`, `c1.h`) | 130 KB | 137 KB | 210 s |
| 2 | `c11.c c13.c` (nur `cc`, kein `c2x`) + Objekte aus 1 | 138 KB | 139 KB | 168 s |
| 3 | `atof.s table_z8k.s`, libc_alt-Glieder, `ar`, Link + Objekte aus 1, 2 | 67 KB | 111 KB | 115 s |

   Jedes Modul schneidet seine Quelle nach dem Uebersetzen auf Laenge 0 (`>datei`, der Gast hat kein `rm`), Objekte bleiben.  **c1: 35774 B, BYTE-IDENTICAL** mit dem Original (`cmp`, 0 abweichende Bytes), libc_alt0.a in Stufe 3 im Gast gebaut.  Zwei Stufen reichen *rechnerisch* nicht (Stufe 2 waere 236 KB gegen 228 KB, *Annahme*: nicht gemessen).
2. Weniger Inodes: bringt nichts (Inode-Tabelle ca. 2-5 KB); nicht probiert.
3. Viertes Laufwerk: **nicht noetig** fuer c1.

**Preis der Aufteilung:** die Objekte muessen von Stufe zu Stufe getragen werden.  Im Gast geht das nicht (es ist immer nur eine Arbeitsdiskette eingehaengt, die Wurzel hat 40 KB frei), also tut es der **Host** zwischen den Gastlaeufen (`disktool get` der `*.o`, `put` auf die naechste Arbeitsdiskette, `stufen_lauf`).  Die Stufendisketten sind damit nicht mehr "einmal vorab gebaut", sondern Stufe 2 und 3 entstehen aus dem Ergebnis der Vorstufe.  Der im Gast nutzbare Mittelweg waere nur ein 4. Laufwerk (Quellen auf `/mnt`, Objekte auf `/tmp`, wie W9c1) fuer diese fuenf Programme (Abschnitt 5).  Ein Wechsel im selben Boot (`umount`, `eject`, `mount`) ist laut `wk_w9c1.md` machbar, hilft hier aber nicht, weil dabei die Objekte der ersten Diskette verloren gehen.

**`sh` ist der kleinere Beleg derselben Abhilfe:** Einzeldiskette (Quellen 54,6 KB, 77 KB frei) liess mit voller Platte 3 von 20 Modulen scheitern (`Binary expression botch`, `Write error on temp`): die 20 Objekte allein sind 79 KB (Faktor 1,45 der Quelle).  In zwei Stufen (20 Module + `xcc`/`c2x`: 107 KB frei -> 84 KB; Link mit libc_alt im Gast: 89 KB -> 133 KB frei; 532 s + 92 s) **sh 18296 B BYTE-IDENTICAL**.  *Nicht gemessen:* ob `sh` auf einer Diskette ginge, wenn schon die Module truncating und die libc-Quellen erst am Ende da waeren (Rechnung `w9c.py plan`: 199 KB, ginge).

## 3. libc_alt im Gast gebaut (gemessen: ls, sh)

`lib_dateien()`: je Glied der Datei `userspace/libc_alt/NAME.members` in Archivreihenfolge

* `src=G`: `as -u NAME/s/M.s` (Luecken-Glied, Quelle `userspace/libc_alt/NAME/M.s`),
* `src=A`: `as -u ia/M.s` (die aus `init` rueckgebaute Quelle `mutos8000/userspace/libc_alt/init/M.s`, **einmal je Diskette** in `ia/`; sonst waeren es 892 KB statt 26 KB ueber alle Programme),
* `src=S`: `ar x /usr/lib/libc.a M.o` (Glied der mitgelieferten libc auf `/usr`; wird nicht neu gebaut, auch `libc_alt.py bau` nimmt dieses Objekt),

dann `ar r ../libc_alt0.a M1.o M2.o ...` mit dem **Original-`ar`** (aus `cmd`, 0755 auf der Arbeitsdiskette).  Gemessen:

| Programm | Gastzeit (nur Bibliothek) | Glieder | Ergebnis |
|---|---|---|---|
| ls | 96 s | 34 (8 S, 21 A, 5 G) | alle 34 Glieder **gleich** dem Host-Archiv `mutos8000/userspace/libc_alt/ls/libc_alt.a`, gleiche Reihenfolge; Gesamtdatei 17730 B = 17730 B, **nur die Zeitstempelfelder der Archivkoepfe** (je Glied 5 Bytes, 170 Bytes) weichen ab (Gast-Datum statt `0x1F02A970`) |
| sh | 100 s | 29 (11 S, 18 A, 0 G) | ebenso, 3820 B = 3820 B, 145 Bytes Zeitstempel |

* **Erster Versuch (aus den eigenen `.s` des Programms fuer *alle* Glieder, ohne `init`/`libc.a`)**: 18 von 34 Gliedern bei `ls` (13 von 29 bei `sh`) wichen ab (teils auch die Laenge): die aus dem Programmabbild gewonnenen `.s` der A- und S-Glieder uebersetzen sich nicht zum gleichen Objekt wie die Glieder von `init`/`libc.a`.  Deshalb die Dreiteilung oben.
* **Programm danach**: `ls` (8260 B) und `echo` (2168 B) mit im Gast gebautem Archiv, Gast-`xcc`, ganzer Lauf `sh /tmp/bau ls`: **BYTE-IDENTICAL** (135 s bzw. 89 s inkl. Boot); `sh` (18296 B) in zwei Stufen **BYTE-IDENTICAL** (Abschnitt 2).  Der Linker liest den Archivkopf nicht, die Zeitstempel sind also ohne Wirkung.
* Fehlschlaege auf dem Weg: `Can't create temp` (Inodes, s. o.); `bad directory` bei Programmen ohne G-Glied (`sh`): das Verzeichnis `NAME/s` muss existieren (Platzhalter `KEEP`; der Gast hat kein `mkdir`).

## 4. `xcc` im Gast gebaut (gemessen)

* `mutos8000/userspace/cc/cc.c` hat im `#ifdef XCC`-Teil jetzt `#ifdef C2XPATH  char pass2x[20] = C2XPATH;  #else  ... "/usr/lib/c2x" #endif`.  Ohne `-DXCC` ist der Quelltext **unveraendert** (`xcc.py tokcheck`: Token-MD5 `f68f27e7...` OK, mit `-DXCC` abweichend wie erwartet).  Das W9c1-`patch_xcc` ist entfernt.
* Gastbefehl (`xccsrc/mk`): `cc -O -s -DXCC '-DC2XPATH="/tmp/c2x"' -o o/xcc /tmp/xccsrc/cc.c` mit dem **Original-`cc`/`c2`** (kein Modell).  Gastzeit **54 s**; Ergebnis **8248 B** (`w9c.py xcc`, Ablage `mutos8000/userspace/w9c/work/xcc_gast`).  Anders als das Modellprodukt `xcc_c2_s.bin` (6890 B) ist es das Erzeugnis des echten `c2`, daher groesser; es braucht nur zu **funktionieren**.
* Beweis: `echo` (2168 B) und `ls` (8260 B), `xcc -O -s -X..` mit `/tmp/c2x`, **beide BYTE-IDENTICAL** (zuerst mit dem mitgelieferten libc_alt0.a: 36 s bzw. 60 s; dann mit Gast-libc_alt, s. o.).  Ebenso `sh` und `c1` (Abschnitt 2), also mit mehreren `-X`-Bloecken und den Varianten `c2xc1`.
* *Annahme / offen:* `xcc` wird fuer jede Diskette vom Host kopiert; im reinen Gast-Ablauf muss ein Lauf `xcc` zuerst bauen (54 s) und die Datei auf die weiteren Arbeitsdisketten bringen -- derselbe Host-Schritt wie bei den Objekten.

## 5. Schaetzung der Disketten fuer 55 Programme + libc_alt + Kernel

`python3 -I tools/userspace/w9c.py plan | gruppen` (Modell, *Annahme* ausser den Eichwerten oben): Spitzenbedarf eines Moduls = 3,6 x Quelle (gemessen 3,1 bei c10), Objekte = 1,5 x Quelle (gemessen 0,74-1,45), Ergebnis 15 KB, gemeinsam je Diskette `xcc` + `c2x` + `ar` + `ia/` (rund 100 KB), Kapazitaet 228 KB.

* **Gruppendisketten (mehrere Programme derselben `c2x`-Variante nacheinander, jedes baut nach dem Link seine Objekte/Quellen weg): 19 Disketten** fuer 50 Programme (z. B. `ar cat chmod chown`; `clri cp date df echo hex`; ...; `sh`, `cc`, `convert`, `ed`, `ld`, `c0` je allein).  Die Packung ist grob (der Platz der Quellen nach dem Bau wird nicht wiederverwendet, die Programme duerfen nur mit gleicher Variante zusammen).
* **Stufenprogramme (kein Einzelplatz): `c1` (3 Stufen gemessen), `c2` (Bedarf 337 KB; sein groesstes Modul hat 44 KB Quelle, ein `cc -c` dieses Moduls haette ca. 160 KB Temp-Spitze: **dort muss die Durchgangsfolge von Hand mit Abschneiden gefahren werden**, `mk_script` kennt sie nur fuer Einzeldateien), `as` (291 KB), `cpp` (240), `adb` (240)**: je 2-4 Stufen, *Annahme* zusammen **12 bis 14 Disketten**.
* libc_alt braucht keine eigene Diskette: die G-Quellen aller 55 Programme sind 287 KB, die A-Quellen 26 KB einmal je Diskette, die S-Glieder liegen auf `/usr`; sie sind in obigen Zahlen enthalten.
* **Summe 55 Programme: etwa 31 bis 33 Arbeitsdisketten** (W9c1 hatte 15 mit je einer Diskette fuer Quellen **und** getrenntem `/tmp`; der Preis des dritten Laufwerks ist also gut das Doppelte).  Kernel (`mutos8000/kernel/c` 249 KB + `mutos8000/kernel/h` 49 KB + `c2xk` 25 KB + Assembler-Referenz): *Annahme* 5 bis 6 weitere (je Modulgruppe eine Diskette mit Temp-Platz, Link/`as` auf der letzten); nicht gemessen.

## 6. Was W9c2b tun muss

1. **Mehrstufiger Ablauf mit Hostschritt** in eine Sitzung fassen (`stufen_lauf` fuer `c1` und `sh` ist das Vorbild), fuer `c2`/`as`/`cpp`/`adb` die Stufen festlegen und messen; fuer das Riesenmodul von `c2` die Durchgangsfolge (`cpp`, `c0`, `c1`, `c2x`, `as`) mit Abschneiden in `mk_script` einbauen (nach Vorbild der `stufen`-Variante fuer Einzeldateien, deren Name `c1`/`c2`/`ci` mit Programmen `c1`/`c2` kollidiert: Quellverzeichnis `c1` blockiert die Datei `c1`, in der Sonde gemessen -- Quellverzeichnisse umbenennen).
2. **Mehrdisketten-Ablauf**: `w9c.py` baut bisher je Programm eine Diskette (`bau --libgast`); Gruppen (`gruppen`) in den Gastablauf (`sh /tmp/bau a b c`) und die Gruppenbildung in `bauen` einbauen; Ergebnisse (`o/NAME`) je Diskette holen und gegen die Originale pruefen (`vergleich`).
3. Die Gesamtzeit (55 Programme ~ 2 h W9b + je Diskette ca. 30 s Boot, bei ca. 32 Disketten etwa 20 min) und `timeout -k 30` je Diskette.
4. Entscheiden, ob **ein viertes Laufwerk** fuer die fuenf Stufenprogramme erlaubt ist (spart die Host-Uebergabe der Objekte); sonst bleibt der Hostschritt Teil des Verfahrens.
5. Kernel: Quellen/Header/`c2xk`/Assembler-Referenz auf Arbeitsdisketten mit Temp-Platz verteilen, `gesamtbau`-Schritte als `mk` (noch nicht gemessen).
6. Nachpruefen: alle 55 `mklib`/`mk` (nur `echo ls sh c1` plus Bibliothek fuer `ls sh` im Gast gelaufen); die Programme mit nur `libc_alt`-Gliedern ohne G (`sh`) laufen ueber `KEEP`.

## 7. Werkzeug (Kurzfassung)

    python3 -I tools/userspace/w9c.py xcc                      # Gast: xcc aus cc.c bauen -> work/xcc_gast
    python3 -I tools/userspace/w9c.py bau --libgast --programme ls,echo   # Arbeitsdisketten (libc_alt im Gast)
    python3 -I tools/userspace/w9c.py lauf work/arbeitg_ls.hfe ls         # ein Gastlauf, `sh /tmp/bau ls`
    python3 -I tools/userspace/w9c.py vergleich work/lauf_arbeitg_ls/work.hfe ls
    python3 -I tools/userspace/w9c.py stufen c1                # Stufenbau ueber mehrere Disketten (c1, sh)
    python3 -I tools/userspace/w9c.py lib ls sh                # nur libc_alt0.a im Gast, Glied fuer Glied gegen den Host
    python3 -I tools/userspace/w9c.py plan | gruppen           # Bedarf und Gruppenbildung (Schaetzung)
    python3 -I tools/userspace/w9c.py --check                  # Selbsttest (Exit 77 ohne Emulator)

Alle Laeufe mit den Original-Abbildern `root`/`usr` als Kopien (`--rw` nur auf Kopien); die Gastlaeufe dieses Pakets: xcc 54 s, echo 36/89 s, ls 60/135 s, c1 (Einzel, gescheitert) 166 s, c1 (3 Stufen) 210+168+115 s, sh (Einzel, gescheitert) 471 s, sh (2 Stufen) 532+92 s; Grenzen `timeout -k 30` 900 bis 2700 s nie erreicht.
