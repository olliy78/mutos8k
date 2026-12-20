# 3. Der Diskettensatz

## 3.1 Warum ein Satz

Der Gast hat kein `cp`, `rm`, `mkdir`, `chmod`, `echo`, `cmp` (sie liegen auf `cmd`, nicht auf `root`/`usr`), und die
Arbeitsdiskette fasst nur **228 KB**.  Quellen, Werkzeuge und Zwischendateien passen also nie zugleich auf eine Diskette.
Der Satz ist die Antwort: ein **Quellsatz**, der vorab auf dem Wirt gepackt wird -- LFS' "Tarballs herunterladen".  Alles,
was danach geschieht, laeuft im Gast.

Das ist der **einzige** Schritt dieses Buchs, der auf dem Wirt stattfindet (neben dem Vergleich am Ende und dem
einmaligen Einrichten von `MKERN`, 5.7).  Die Disketten enthalten ausschliesslich eingecheckte Quellen und
Skripte und die *selbst gebauten* Werkzeuge der vorigen Phasen; keine Binaries vom Wirt (ausser den Originalen `ar` aus
`cmd`, siehe 3.4).

## 3.2 Format und Zahlen (gemessen)

* Format **26x128 MFM** (`mutos8k_26x128_mfm`, `udos_ss77`), einseitig, 77 Spuren: **494 Bloecke zu 512 B**, rund
  250 KB brutto.  Eine frische Arbeitsdiskette mit ca. 60 Inodes hat **228 KB frei**; 152 Inodes (Vorgabe) 236 KB.
  Je 16 Inodes ein Block (die Inode-Tabelle kostet 2 KB je 64 Inodes).
* Die Originale haben: `usr` 24 Dateien, 239 KB belegt, **4 KB frei**; `cmd` 36 Dateien, **29 KB frei**; `root` 37 Dateien,
  **40 KB frei** (`k1520disktool info`).
* Alle Quelldateien tragen **mtime 1987-01-01** (`536457600`), uid/gid 0, Modi 0644 (Daten), 0755 (Programme,
  Verzeichnisse).  Grund: ein `make`-Bau wuerde sonst durch die 2026-Zeitstempel immer neu bauen.  Fuer die
  `sh`-Skripte dieses Buchs ist das Datum ohne Belang.

## 3.3 Wie eine Diskette entsteht (`hfe_bauen`, `w9c.py`)

Alle Disketten des Satzes entstehen in `w9c.py` mit demselben Ablauf:

```
k1520disktool create IMG --fs mutos8k_26x128_mfm --inodes N
k1520disktool put    IMG ORDNER                      # der Ordner wird allein genommen, sein Inhalt landet in /
k1520disktool attr   IMG DATEI --mode M --uid 0 --gid 0 --mtime 536457600     # je Datei; Verzeichnisse mit 0755
k1520disktool check  IMG                             # muss "ohne Befund" melden
```

Die Inodezahl ist **grosszuegig**: `inodes_fuer(d, temps)` = Dateien + Verzeichnisse + `temps` (Platz fuer `cc`-Zwischendateien
und Objekte), bei Programmen mit `libc_alt` `60 + 3 x Glieder` (je Glied `.s`, `.err`, `.o`).  Zu knappe Inodes zeigen sich
im Gast als `Can't create temp` / `Write error on temp` (8.3).

Die Erzeugung ist **nicht ein eigener Befehl**: jeder Job von `w9c.py` baut zuerst die Disketten, die er braucht, und startet
dann den Gast (Kapitel 7).  Sie liegen danach im Arbeitsordner (`--work DIR`, Vorgabe `mutos8000/userspace/w9c/work`).  Ein reines
"nur Disketten bauen" gibt es fuer den Vollsatz **nicht**; fuer einzelne Programme ohne Gastlauf:

```
python3 -I tools/userspace/w9c.py plan   [--programme a,b]     # nur Wirt: Platzbedarf je Programm (siehe unten)
python3 -I tools/userspace/w9c.py gruppen                      # nur Wirt: Schaetzung der Gruppenpackung
python3 -I tools/userspace/w9c.py alles --liste                # nur Wirt: die Jobtabelle (3.5), startet nichts
python3 -I tools/userspace/w9c.py bau --libgast --programme ls,echo   # nur Wirt: Arbeitsdisketten arbeitg_NAME.hfe (braucht work/xcc_gast)
```

`plan` nennt (Modell, ausgefuehrt bei der Abfassung), welche Programme nicht auf eine Arbeitsdiskette passen: `c2` 338 KB,
`c1` 322 KB, `as` 293 KB, `cpp` 242 KB, `adb` 241 KB (je gegen 228 KB, Spalte "STAGES").  `c0` (220 KB) und `sh` (201 KB)
stehen im Modell noch als "single disk"; **gemessen** reichte der Platz fuer beide nicht (`sh` auf einer Diskette: 3 von
20 Modulen scheiterten mit `Binary expression botch`/`Write error on temp`; `c0` lief nur im Stufenfluss).  Alle sieben sind
die **Stufenprogramme** (5.5).  `bau` ist der aeltere Einzeldisketten-Weg (W9c2a) und braucht ein vorhandenes `xcc_gast`.
Ob `plan`/`gruppen` mit den Zahlen der Berichte uebereinstimmen, ist nicht Teil dieser Pruefung; die Modellzahlen von
`gruppen` sind *Annahmen* (W9c2a 5).  Der Selbsttest `w9c.py --check` meldete bei der Abfassung dieses Buchs
`w9c check: ohne Befund` und `kbau check: 9 stages, 29 C modules, 8 asm parts`.

## 3.4 Was auf den Disketten liegt

Auf **jeder Arbeitsdiskette** (Wurzelverzeichnis = `/tmp` im Gast):

| Pfad | Inhalt |
|---|---|
| `xcc`, `c2x` | Platzhalter (0755), vor dem Bau per `cat` von den Werkzeugdisketten gefuellt (4.4) |
| `bau` | `sh /tmp/bau NAME..` = `for i in $*; do sh /tmp/$i/mk; done` |
| `NAME/` | Quellen, Header, `mk` (erzeugtes Bauskript), je nach Programm `mk1..mkN`, `mklib`, `s/` |
| `libar` | das Originalbinary `ar` von `cmd`, 0755 (heisst nicht `ar`: das Programm `ar` braucht ein Verzeichnis `ar`) |
| `ia/` | Quellen der A-Glieder (`libc_alt/init`), einmal je Diskette |
| `o/` | Ergebnisverzeichnis: `o/NAME`, `o/NAME.err` |
| `fertig1..8`, `fertigs` | Endmarken (`ENDE1` ... `ENDES`) fuer den Debugger-Treiber des Emulators; auf echter Hardware nutzlos, aber harmlos |
| `NAME/KEEP`, `ia/KEEP`, `NAME/s/KEEP` | Platzhalter fuer leere Verzeichnisse (der Gast hat kein `mkdir`) |

Auf **Quelldisketten** (`srcI`): die Quellen der Stufe I (bei der letzten Stufe auch die `libc_alt`-Quellen `NAME/s/*.s`,
`ia/*.s`) und das Skript `get`, dessen Zeilen `cat /mnt/PFAD >/tmp/PFAD` sind.

Auf **Werkzeugdisketten**: das Ergebnis `o/xcc` (Phase 1) bzw. `o/c2` (Phase 2) -- das ist ein Ergebnis eines Gastlaufs,
keine eigene Quelle.

## 3.5 Alle Disketten, geordnet nach Phase

Die Namen sind die Abbilddateien im Arbeitsordner; nach einem Lauf liegt die Diskette *mit Ergebnis* als
`lauf_<job>/work.hfe` (der Emulator arbeitet auf einer Kopie).  `VAR` = Variante, `TAG` = Gruppenkennung,
`NAME` = Programm.  Die Zahlen "Phase 0-5" stammen aus W9c2d (62 Disketten ohne `usr`/`root`), Kernel und `c2xk` aus
W9c2e bzw. abgeleitet.

| Phase | Diskette(n) | Inhalt | Laufwerk B / A im Boot |
|---|---|---|---|
| 1 | `arbeit_xcc.hfe` (X0) | `xccsrc/cc.c`, `xccsrc/mk`, `bau`; Ergebnis `o/xcc` | B = X0 |
| 2 | `instage_var_VAR_w.hfe` (V) | c2-Quellen der Variante, `c2/mk1..`; Ergebnis `o/c2` | B = V |
| 2 | `instage_var_VAR_src2.hfe` (`src3`) | Quellen weiterer Stufen, `get` | A (getauscht) |
| 4 | `gruppe_TAG.hfe` (G), 21 Stueck | Quellen/Header/libc_alt-Quellen, `libar`, `NAME/mk`; Ergebnis `o/NAME` | B = G |
| 5 | `instage_NAME_w.hfe` (W), 7 Stueck | Stufe 1, `NAME/mk1..N`, Platzhalter `xcc`, `c2x`; Ergebnis `o/NAME` | B = W |
| 5 | `instage_NAME_src2.hfe`, `src3` | Quellen der Stufen 2/3, `get` | A (getauscht) |
| 6 | `kernel1_w.hfe` (W1), `kernel1_src2..4.hfe` | Stufen 1-4 des Kernels | Boot 1 |
| 6 | `kernel2_w.hfe` (W2), `kernel2_src2..5.hfe` | Stufen 5-9, Assembler-Teile, `getobj`, `mklink`; Ergebnis `o/kern` | Boot 2 |
| 7 | Datendiskette D, Transferdiskette T, UDOS-Kopie | siehe 5.7 | |

Zaehlung (gemessen W9c2d): **1 + 22 + 21 + 18 = 62** Disketten fuer Phasen 1-5 (X0; Varianten ohne `c2xk`: 9 Arbeits- und 13
Quelldisketten; 21 Gruppen; 7 Stufenprogramme mit 7 Arbeits- und 11 Quelldisketten).  Dazu kommen (*abgeleitet*) `c2xk` mit
3 Stufen = 1 + 2 Disketten und der Kernel mit 2 Arbeits- und 7 Quelldisketten, zusammen **74**; die Summe 74 hat kein Lauf
bestaetigt.  Ein Bediener braucht nie alle gleichzeitig: X0 und die Variantendisketten bleiben bis zum Ende von Phase 4/5
(und 6 fuer `c2xk`) liegen; Gruppendisketten koennen danach geleert werden (*Annahme*, mit `mkfs`, nicht gemessen).

## 3.6 Variantenzuordnung und Gruppen (Code, `alles --liste`)

c2x (38 Programme); c2xc1 = `cmp dd dcheck icheck mkfs getty sh c1`; c2xcc = `cc`; c2xcv = `convert`; c2xld = `ld`;
c2xc0 = `c0 adb`; c2xed = `ed`; c2xcpp = `cpp`; c2xas = `as`; `c2` keine (mit dem normalen `cc -O` gebaut).
Der Kernel braucht `c2xk`.

Die 21 Gruppen (je eine Arbeitsdiskette, eine Variante):

| Tag | Programme | Variante |
|---|---|---|
| r1 | cat date init | c2x |
| r2 | mount stty sync umount | c2x |
| r4 | login | c2x |
| r3 | ls | c2x |
| c1a | getty cmp dcheck icheck | c2xc1 |
| c1b | dd mkfs | c2xc1 |
| ca2 | cp df echo hex kill ln | c2x |
| ca3 | mkdir mknod mt mv ncheck | c2x |
| cb1 | od pr | c2x |
| cb2 | pstat pwd rm rmdir | c2x |
| cb3 | size strip wc who | c2x |
| cc1 | ar | c2x |
| cc2 | chmod chown clri | c2x |
| cc3 | nm | c2x |
| cc4 | passwd | c2x |
| ps | ps | c2x |
| gcc | cc | c2xcc |
| gcv | convert | c2xcv |
| gld | ld | c2xld |
| ged | ed | c2xed |
| tar2 | tar | c2x |

Zusammen 48 Programme.  Die sieben Stufenprogramme `sh c1 c2 as c0 cpp adb` ergeben die 55.

**Bauhilfe `chgrp`** (W9d, nicht Teil der 55): neben `chmod` und `chown` (Gruppe `cc2`) baut der Job `chgrp` von `w9c.py alles` das V7-`chgrp`
(`mutos8000/userspace/ergaenzung/chgrp/chgrp.c`, mit dem normalen `cc -O -s`, eigene kleine Arbeitsdiskette).  Die Originaldisketten haben es nicht; wir brauchen
es nur, um beim Anlegen der Systemdisketten die Gruppe (gid) zu setzen (Kapitel 9.7).

## 3.7 Der Systemdiskettensatz (W9d) -- Hilfsdisketten

Fuer Kapitel 9 kommen zu den Disketten dieses Kapitels hinzu (alle vom Wirt gemacht, ausser den neuen Systemdisketten):

| Diskette | Inhalt |
|---|---|
| `S0.hfe` | Quelldiskette: `proto_root` .. `proto_cc2` (Prototypen fuer `mkfs`), `vorl/` (Konfigurationsdateien aus `mutos8000/userspace/systemsatz/vorlagen/`), `include/` (Header aus `mutos8000/userspace/include/`) |
| `bootstrap_root.hfe` | Startwurzel: Kopie der Originalwurzel ohne `bin/date`, `etc/getty`, dazu die im Gast gebauten Werkzeuge `mkfs mknod mkdir cp ln chmod chgrp echo` |
| `libc_neu.hfe` | Ergebnis des libc-Auftrags: `o/libc.a`, `o/crt0.o`, `o/mcrt0.o` |
| `leer_NAME.hfe` | leere formatierte Rohlinge (`k1520disktool create ... --fs tar_ss77_26x128_leer`), werden im Gast zu `neu_NAME.hfe` |

Dazu die Ergebnisdisketten der Jobs von `w9c.py alles` als Quellen und der Job `chgrp` (`w9c.py chgrp`, V7-Bauhilfe).
