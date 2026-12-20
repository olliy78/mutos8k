# W9c1: Diskettensatz fuer den Wiederaufbau im Gast, erster Schritt (Plan 52)

Stand 2026-12-10, Branch `us-wk-w9c1` (aus `main` a61e242).  Alles *gemessen* (`K1520EMU=/home/olliy/projects/a5120emu`), soweit nicht als *Annahme* markiert.

Ziel (Eigentuemer): ein Diskettensatz, aus dem sich das System **im Gast** neu bauen laesst (LFS-Stil); der Host baut die Disketten einmal, legt sie ein und tippt nur die Oberbefehle.  W9a/W9b trieben jeden Bau noch vom Host (xcc, c2x, libc_alt, Header, Quellen auf frischer Plattenkopie, Kommandozeilen aus `uspace.gast_bauen`).

## 1. Randbedingungen (gemessen)

* **Laufwerke: vier** (`k1520dbg.md`: "die K5122 hat vier"; `--laufwerke K5601,K5601,K5601,K5601`), im Gast `/dev/rk0..3` = A..D.  Beim Bau belegt: **A = `/tmp`** (leere Diskette; die Wurzel ist zu klein fuer die cc-Zwischendateien, Wurzel hat 40 KB frei), **B = `/usr`**, **C = Wurzel** (rk2, auch Swap), **D = `/mnt`** = *eine* Diskette des Satzes.  Es ist also **immer nur eine Diskette des Satzes** eingehaengt; eine zweite (z.B. getrenntes `bauwz` neben `quell`) hat keinen Platz.  Die Bootdiskette ist nur beim Laden in A und wird dort ausgeworfen.
* **Diskettenwechsel im laufenden Gast geht** (Messung `sw/`: Gast `cd /; /etc/umount /dev/rk3`, Debugger `eject D`, `mount D abbild udos_ss77`, Gast `/etc/mount /dev/rk3 /mnt`, `ls /mnt` zeigt den Inhalt der zweiten Diskette; `umount` ohne laufende Zugriffe liefert keinen Fehler).  Der Wechsel braucht also Debugger-Skriptzeilen zwischen den Gastbefehlen (`gast_as.dbg_skript` kennt sie noch nicht; Aufgabe fuer W9c2).
* **Diskette 26x128 MFM** (`mutos8k_26x128_mfm`, ein Laufwerkstyp K5601, einseitig 77 Spuren): **494 Bloecke zu 512 B**, ca. **250 KB brutto**.  Nutzbar je nach Inodezahl (`disktool create --inodes N`, `info`): 8 Inodes 245 KB frei, **152 Inodes (Vorgabe) 236 KB**, 304 Inodes 227 KB, 600 Inodes 208 KB (16 Inodes je Block).  Die Originaldisketten haben 40 (usr), 56 (cmd), 104 (root) Inodes.  Das Format 8x512 (608 Bloecke, 307 KB; `rkstrategy` begrenzt auf 0x260 = 608) existiert (`mutos8k_ss77_8x512`), ist hier **nicht** benutzt (nicht gemessen im Bau).
* **usr hat 4 KB frei**: ein c2x (23-34 KB) passt dort nicht hin (`xcc_usr` ersetzte deshalb libc.a durch ein Ein-Glied-Archiv).  Wir lassen `/usr` **unveraendert** (Original-Abbild): xcc und c2x kommen von D.
* **Auf Wurzel + usr fehlen `cp rm echo chmod mkdir cmp`** (liegen auf `cmd`): Wurzel hat nur `cat date login ls sh stty sync`, usr nur `cc as ld`.  Folgen: (a) Dateien in der Gastshell nur per `cat a >b` kopierbar, und **eine so neu angelegte Datei ist nicht ausfuehrbar** (kein `chmod`); (b) Aufraeumen nur durch Leeren (`>datei`), nicht durch `rm` (die Pipeline rief `rm -f *.o` ins Leere); (c) **die V7-`sh` kennt keine `#`-Kommentare** (`syntax error ... '(' unexpected`), Skripte nutzen `: 'text'`.
* `xcc` hat den Pfad des c2x-Durchgangs fest als `char pass2x[20] = "/usr/lib/c2x"` (`mutos8000/userspace/cc/cc.c`); `-t` o.ae. gibt es nicht.

## 2. Entwurf des Satzes

Aus den Randbedingungen folgt (Abweichung vom ersten Entwurf "`bauwz` + `quell1..n` gleichzeitig"): jede Diskette im Laufwerk D muss **alles** enthalten, was ihre Programme brauchen.

| Disk | Laufwerk | Inhalt |
|---|---|---|
| Original `root`, `usr` | C, B | unveraendert (kein Programm ersetzt; `/usr` wird nicht beschrieben) |
| `ausgang.hfe` | A (`/tmp`) | leere Diskette (Host erzeugt sie, `o/` vorangelegt: Gast hat kein `mkdir`); Zwischendateien von cc **und** Ergebnisse `o/NAME`, `o/NAME.err` |
| `quell1..n.hfe` | D (`/mnt`) | **Werkzeugkern** + Quellen, Header, `libc_alt0.a` und c2x-Varianten der Programme dieser Diskette |
| `bauwz.hfe` | D | nur der Werkzeugkern (`xcc`, `c2x`, `v/c2x`, `v/c2xc1`, `bau`); der Teil, den alle `quellN` gemeinsam haben (90 KB belegt, 154 KB frei); Vorlage / Pruefling, im Bau selbst nicht noetig |

Werkzeugkern (jede Diskette, Wurzelverzeichnis):

* `xcc` -- `mutos8000/userspace/cc/work/bau/xcc_c2_s.bin` (6890 B), der c2x-Pfad **binaer auf `/mnt/c2x` gesetzt** (`patch_xcc`, genau ein Treffer verlangt; *Annahme/Schuld*: fuer W9c2 xcc im Gast aus `cc.c` mit einem Makro `C2XPATH` bauen statt zu patchen).  Mode 0755; ist **nicht** im PATH, die Skripte rufen `/mnt/xcc`.
* `c2x` -- 0755-**Platzhalter** (Inhalt = eine Variante).  Das Bauskript kopiert `cat /mnt/v/VARIANTE >/mnt/c2x`; `cat` auf eine bestehende Datei behaelt den Modus 0755 (Loesung fuer "kein cp/chmod").
* `v/c2x`, `v/c2xc1`, `v/c2xld`, `v/c2xcc`, `v/c2xc0`, `v/c2xcv`, `v/c2xed`, `v/c2xcpp`, `v/c2xhz`, `v/c2xas` -- die Varianten (`mutos8000/userspace/c2/work/bau/VAR_c2.bin`, 23-34 KB, Namen <= 8 Zeichen), je Diskette nur die benoetigten.  Alle zehn zusammen ca. 260 KB: passen **nicht** auf eine Diskette, daher verteilt.
* `bau` -- `for i in $*; do sh /mnt/$i/mk; done`; `alle` -- `sh /mnt/bau <alle Programme der Diskette>`.
* `NAME/mk` -- **generiert** (`w9c.py` aus `pipeline.xcc_einstellung`, `xcc_je_modul`, `quellen_lesen`): genau die Kommandozeilen von `uspace.gast_bauen` (Einzeldatei, Einzeldatei in Stufen ab 20000 B wie `ed`, mehrteilig mit `-c` je Modul und Linken in Reihenfolge von `link.txt`), mit `/mnt/NAME` statt `/mnt` und `-o o/NAME` (`cd /tmp`).  `libc_alt0.a` und Header liegen im Programmverzeichnis.

`make` und V7-`yacc` (`mutos8000/userspace/make`, `mutos8000/userspace/ergaenzung/yacc`) sind **nicht** auf dem Satz: kein Bau der 55 Programme braucht sie (`as_y.c`, `cpy.c` liegen als erzeugte C-Dateien in den Quellen; die Pipeline ruft nirgends `make`/`yacc` im Gast).  Fuer W9c2 (Kernel mit `make`, `gesamtbau --natuerlich`) kaemen `make.bin` (19866 B) und eine `Makefile` dazu.

### Groessen (gemessen, `w9c.py plan` / `bau`)

Packung (Greedy, 205 KB Nutzdaten je Diskette, gleiche Variante zusammen; Reihenfolge der Bauphasen: Quellen-Gruppe mit Basis-`c2x`, dann die Programme mit eigener Variante):

* **15 Disketten `quell1..15`** fuer alle 55 Programme (Datenmenge 88-211 KB, 27-151 KB frei):
  quell1 `echo rm wc cat df size chmod chown clri ln`; quell2 `mkdir mknod rmdir pwd kill who stty umount mount`; quell3 `init login ls hex pstat mv`; quell4 `ncheck nm ar cp date strip od`; quell5 `pr ps tar passwd mt sync`; quell6 `as`; quell7 `c0`; quell8 `adb`; quell9 `cmp dd dcheck icheck mkfs getty`; quell10 `sh`; quell11 `c1`; quell12 `cc cpp`; quell13 `convert ed`; quell14 `c2`; quell15 `ld`.
* Die Masse sind die **libc_alt-Archive**: 55 Archive, zusammen 651 KB (Gesamtmenge Quellen+Header+libc_alt 1,57 MB); je Programm 0,3-30 KB.  Die c2x-Varianten verteilen sich ueber die Disketten (Kopien).
* Kernel (nicht Teil von W9c1): `mutos8000/kernel/c` 249 KB + `mutos8000/kernel/h` 49 KB + c2xk (25 KB) + Assembler-Referenz: mindestens **zwei bis drei weitere Disketten**, Bau ueber `gesamtbau.py` (W9c2).

Die vier Beweisprogramme: `echo ls` -> `quell1`, `sh cc` -> `quell2` (Probe-Satz mit `--programme echo,ls,sh,cc`; 90 KB bzw. 193 KB belegt).

## 3. Werkzeug

    python3 -I tools/userspace/w9c.py plan  [--programme a,b]           # Packung und Groessen (nur Host)
    python3 -I tools/userspace/w9c.py bau   [--programme a,b] --work D  # quell*.hfe bauwz.hfe ausgang.hfe (fasst disks/ nie an)
    python3 -I tools/userspace/w9c.py lauf  D/quell1.hfe echo ls --work D   # bootet Original root/usr + quell + ausgang, tippt `sh /mnt/bau echo ls`
    python3 -I tools/userspace/w9c.py vergleich D/lauf_echo_ls/tmp.hfe echo ls   # o/NAME gegen die Originaldisketten
    python3 -I tools/userspace/w9c.py --check                           # Selbsttest (Skripterzeugung, xcc-Patch, Diskettenbau, disktool check); Exit 77 ohne Emulator

* Quelltext-mtimes 1987-01-01 (`attr --mtime 536457600` auf jeder Datei und jedem Verzeichnis), Modi 0644/0755, uid/gid 0.  Gast-Datum bleibt das Standarddatum des Laufs (Bau mit `sh`-Skripten braucht es nicht; erst ein `make`-Bau braeuchte 1987).
* `lauf` nutzt `gast_as.gast_befehle(quelle_hfe=...)`; die Hakenfunktion ersetzt die dort erzeugte leere tmp-Diskette durch `ausgang.hfe` (mit `o/`).  Es ist **ein** Gastbefehl, `cd /mnt;sh /mnt/bau PROG..`.
* Alle 15 Disketten des Vollsatzes bauen in 167 s und bestehen `disktool check` (`mutos8000/userspace/w9c/work` bzw. `--work`).

## 4. Beweis im Gast (Original root/usr, nur Oberbefehle getippt)

Gastsequenz (Debugger-Skript wie `gast_as.dbg_skript`): Boot, `/etc/mount /dev/rk1 /usr`, `rk3 /mnt`, `rk0 /tmp`, `cd /mnt`, `PATH=/bin:/usr/bin:.`, dann je Lauf **ein** Befehl:

    sh /mnt/bau echo ls          # quell1
    sh /mnt/bau sh cc            # quell2

Ergebnisse (Extraktion `o/NAME` aus `ausgang.hfe`, `cmp` gegen das Original auf den Originaldisketten):

| Programm | Diskette | Gast-Laufzeit (Boot + Bau + sync) | gebaut / Original | Ergebnis |
|---|---|---|---|---|
| `echo`, `ls` | quell1 | 103 s zusammen | 2168 / 2168 B, 8260 / 8260 B | **BYTE-IDENTICAL** |
| `sh` (v7fix-Quelle), `cc` | quell2 | 828 s zusammen | 18296 / 18296 B, 6536 / 6536 B | **BYTE-IDENTICAL** |

Gemessen mit `w9c.py vergleich` (ganze Datei gegen `bin/..` der Originaldiskette `root`/`usr`/`cmd`).  Original-`root`/`usr` unverletzt: `/usr` wurde nicht beschrieben, die Diskette `ausgang` ist die Ausgabe.  Die Laeufe liefen mit `timeout -k 30`, Grenzen 900 s bzw. 2400 s, nicht erreicht.  Hinweis: `libc.a` auf `/usr` blieb das Original (72 KB); `libc_alt0.a` wird davor gelinkt (wie W9a), das reicht -- anders als bei der Pipeline (Ein-Glied-Archiv) ist hier nichts ersetzt, und das Ergebnis ist trotzdem gleich.

## 5. Erste Fehlschlaege (zur Nachvollziehbarkeit)

1. `#`-Zeile im `bau`-Skript: `syntax error at line 1: '(' unexpected` (V7-`sh` ohne Kommentare) -> `: 'text'`.
2. `xcc: not found` (nicht im PATH) -> `/mnt/xcc`.
3. Beide Fehler zeigten sich innerhalb von 1 min im Gast (Protokoll `lauf.log`: Meldung der `sh`, danach `ENDE1`), danach gingen alle vier Programme im ersten Versuch durch.
4. Ein erster Wechsel-Versuch (Abschnitt 1) schlug nur an einem Fehler im Testskript fehl (Diskette nicht unter dem Namen `quelle.hfe`: `mount: I/O error`, danach `umount: Invalid argument`); `echo`/`df` gibt es im Gast ohne `cmd` nicht.  Mit richtigem Namen lief er fehlerfrei.

## 6. Was W9c2 fuer alle 55 Programme + Kernel tun muss

* **Mehrdisketten-Sitzung**: `gast_as.dbg_skript` um den Wechsel erweitern (`umount`, `eject D`, `mount D`, `/etc/mount`), damit ein Lauf `quell1..15` nacheinander baut; Ergebnisse je Diskette aus `ausgang` holen oder die Ausgangsdiskette mit wechseln (Summe der Binaries aller 55 Programme passt nicht auf eine Diskette: je Sitzungsabschnitt auslesen oder `o/` ueber mehrere `ausgang`-Disketten verteilen -- *Annahme*: Binaries je Diskette unter 150 KB; fuer die Toolchain-Disketten nachmessen).
* **Zeit**: 55 Programme etwa 2 h Gastzeit (W9b: 26 min + 1 h 35 min); ein Aufruf je Diskette, `timeout -k 30` je Diskette nach den W9b-Dauern.
* **Kernel**: Quellen (`mutos8000/kernel/c`, `mutos8000/kernel/h`, `mutos8000/kernel/conf`), c2xk, Assembler-Referenz (`mutos8000/kernel/asm/ref`), ggf. `make.bin` + Makefile auf 2-3 weiteren Disketten; Bauschritte aus `gesamtbau.py --uebersetzen --xcc --stufe 1` in `mk`-Skripte uebersetzen (je Modul-Gruppe), Link/`as` im Gast; Boot-Test mit dem Gast-Kernel.
* **xcc ohne Binaerpatch**: im Gast aus `cc.c` mit `-DXCC -DC2XPATH` bauen (c2-Modellgrenzen beachten, `xcc_c2_s.bin` ist ein Modellprodukt); oder festen Platz `/usr/lib/c2x` auf einer Ersatz-`usr` schaffen (dann waere `/usr` nicht mehr Original).
* **libc_alt** (651 KB, Hostprodukt von `libc_alt.py`): im Gast aus den libc-Quellen bauen (W7/W8-Weg, `libc.a` B), oder weiter als Hostprodukt mitliefern.  Das ist die groesste Einzelposition des Satzes.
* **Die 55 `mk` pruefen**: nur `echo ls sh cc` im Gast gelaufen (4/4 G); mehrteilige (`c0 c1 as adb cpp`) und Stufen-Programme (`ed`) sind *erzeugt* (Skripte vorhanden, Plattenpruefung ok), aber nicht gelaufen.
* `bauwz`-Idee (getrennte Werkzeugdiskette neben der Quelldiskette) ginge nur mit einem fuenften Laufwerk oder `/tmp` auf der Quelldiskette (Quellen + Zwischendateien auf 250 KB: zu eng fuer `c1`/`as`).
