# W9c2b: Stufenbau in EINEM Gast-Boot, Quelldisketten im Laufwerk A getauscht (Plan 52)

Stand 2026-12-11, Branch `us-wk-w9c2b` (aus `main` 581e7c8).  Alles *gemessen* (`K1520EMU=/home/olliy/projects/a5120emu`), soweit nicht als *Annahme* markiert.
Werkzeug: `tools/userspace/w9c.py` (`instage`, `STAGEN`, `mk_stufe`, `instage_dateien`, `instage_befehle`, `dbg_skript` mit `("swap", IMAGE)`).

## 1. Verfahren, wie es der Bediener ausfuehrt

Laufwerke: A = `/dev/rk0` (abwechselnd `usr` und Quelldiskette), B = Arbeitsdiskette W auf `/tmp` (bleibt drin), C = root.  Auf W liegen: `xcc`, `c2x`, `ar`, `bau`, Header, die Quellen der **Stufe 1**, die Skripte `NAME/mk1..mkN`, `NAME/mklib`, leere Verzeichnisplatzhalter (`NAME/KEEP`, `NAME/s/KEEP`, `ia/KEEP`; der Gast hat kein `mkdir`).  Jede weitere Stufe hat eine Quelldiskette `srcI` (Quellen der Stufe, bei der letzten zusaetzlich die libc_alt-Quellen `NAME/s/*.s`, `ia/*.s`) und das Skript `get` (`cat /mnt/PFAD >/tmp/PFAD`).

Je Stufe I >= 2 (Gast tippt, Debugger tauscht):

1. Gast: `sh /tmp/NAME/mk<I-1>;/etc/umount /dev/rk0` (letzte Zeile der vorigen Stufe: `/usr` freigeben).
2. Debugger: `eject A`, Quelldiskette I in A einlegen.
3. Gast: `/etc/mount /dev/rk0 /mnt;sh /mnt/get;/etc/umount /dev/rk0` (`/mnt` ist ein leeres Verzeichnis der root-Diskette).
4. Debugger: `eject A`, `usr` wieder in A einlegen.
5. Gast: `/etc/mount /dev/rk0 /usr;sh /tmp/NAME/mkI`.

Am Ende liegt `o/NAME` auf W.  Die Objekte verlassen den Gast nie; der Host liest nur das Ergebnis.  Die Tauschzeilen erzeugt `dbg_skript`, ein Bediener tut dasselbe von Hand (Diskette wechseln, Befehl tippen).

## 2. Befunde zum Tausch (gemessen: Sonde `swap` + alle Laeufe unten)

* `umount /dev/rk0` (`/usr`) geht, solange nichts auf `/usr` offen ist: `sh`, `cat`, `mount`, `umount`, `ls` laufen von root (`/bin`: cat date login ls sh stty sync; `echo` ist **nicht** auf root, nur auf `/usr`).  Kein `busy`.
* `/etc/mtab` wird von `umount` bereinigt und von `mount` fortgeschrieben (Zustand nach der Runde wie vorher); die Mount-Tabelle stoert nicht.
* Quelldiskette auf `/mnt` (root-Verzeichnis, leer) statt auf `/usr`: kein Grund, `/usr` zu belegen; Wiedereinhaengen der `usr`-Diskette danach klappt (`ls /usr` zeigt bin/include/lib).
* Zuverlaessigkeit: der Tausch lief in 7 Gastlaeufen (Sonde, sh, c1 x2, c2, c2z, as x2) mit 1-2 Tauschpaaren je Lauf ohne einen Ausfall.  Die Tippzeilen bleiben unter ca. 200 Zeichen (Tty-Grenze); die Arbeit steckt in den Skripten auf der Diskette.
* **Abschneiden gibt Bloecke frei** (`>datei`): sh Stufe 1 hatte 117 KB frei vor dem Lauf und **137 KB nach** dem Lauf, obwohl 20 Objekte (79 KB) und das Archiv neu auf W liegen; c1 107 KB -> 117 KB frei.

## 3. Ergebnisse (alle ein Boot, zwischen den Stufen keine Hostaktion ausser dem Diskettentausch)

| Programm | Stufen | Quelldisketten | Gastzeit | Ergebnis |
|---|---|---|---|---|
| sh | 2 (10+10 Module) | 1 | 624 s | 18296 B **BYTE-IDENTICAL** |
| c1 | 3 (c10 c12 / c11 c13 / atof.s table_z8k.s + Link + libc_alt) | 2 | 442 s | 35774 B **BYTE-IDENTICAL** |
| c2 | 3 (c20 / c21 / Link + libc_alt) | 2 | 265 s | 18976 B **BYTE-IDENTICAL** |
| c2 | 2 (c20 / c21 + Link + libc_alt) | 1 | 260 s | 18976 B **BYTE-IDENTICAL** |
| as | 3 | 2 | 454 s | 25088 B (26112 B mit `W9C_HEAVY_AB=30000`), Original 35814 B: **nicht gleich** (s. u.) |

Plattenzaehlung je Programm: W + (Stufen - 1) Quelldisketten, dazu `usr` und `root` (Lader/boot ausser Wertung).  sh 2+2, c1 3+2, c2 2+2 (kleinste gemessene Form), as 3+2.  Die c1-Aufteilung (3 Stufen) war schon in W9c2a das Minimum fuer Einzeldiskette; mit Tausch bleibt es bei 3 Disketten fuer Quellen/Arbeit statt vorher 3 Arbeitsdisketten mit Hostuebergabe.

Fehlschlag auf dem Weg (c1, erster Lauf): Stufe 2 `c_ : syntax error ... error exit from assemble` (as bekam abgeschnittene Eingabe: Diskette voll), `ld: c11.o: Premature EOF`.  Ursache: `xcc` + `c2x` (42 KB) blieben bis zur letzten Stufe auf W, Stufe 2 brauchte c11-Spitze (ca. 90 KB, *Annahme*) + c10.o/c12.o (45 KB) bei nur 107 KB.  Behoben: `xcc`/`c2x` werden nach der letzten Stufe mit xcc-Modulen abgeschnitten, der Quelltext eines Passbau-Moduls gleich nach `cpp` (spart bis 44 KB in der Spitze).  c1 danach gelaufen.

## 4. c2 (Riesenmodul 44 KB) auf drei Laufwerken

* c2 wird mit dem **normalen** `cc -O` gebaut (Flags `None`, Original-`/usr/lib/c2`), braucht also weder `xcc` noch `c2x` auf W: W hatte 162/163 KB frei vor dem Lauf.
* Durchgangsfolge mit Abschneiden (`pass_befehle`): `cpp`, `c0`, `c1`, `c2`, `as`, nach jedem Durchgang `>`Zwischendatei.  Die Temp-Dateien heissen `t.i t.1 t.2 t.5 t.3` (nicht mehr `ci c1 c2 c5 c3`, die mit den Programmverzeichnissen `/tmp/c1`, `/tmp/c2` kollidieren).
* Die Spitze von 160 KB wurde **nicht einzeln gemessen** (kein `ls` je Durchgang); gemessen ist nur: der Lauf mit 2 Stufen (c21.c erst mit der Quelldiskette 2, W 163 KB frei, davon beim Compile von c21 c20.o + 44 KB Quelle + libc_alt-Quellen belegt) laeuft durch und ist byte-gleich.  Die Quelle wird nach `cpp` abgeschnitten (Spitze = `t.5` + `t.3`).
* Damit ist c2 auf drei Laufwerken im Gast bytegleich gebaut.

## 5. as: Ablauf laeuft, Ergebnis nicht gleich (kein Befund des Verfahrens)

Alle Stufen laufen, alle `*.err` sind leer, das Archiv libc_alt0.a im Gast hat 11802 B = Host.  Das Binary ist aber nicht das Original (25088 B bzw. 26112 B gegen 35814 B; die ersten 25088 Bytes stimmen im ersten Lauf mit dem Original ueberein, ob zufaellig/Kopfbereich nicht untersucht).  `doc/userspace/wk_w10aj.md` dokumentiert fuer `as` auch auf dem Host noch 725 Differenzbloecke bzw. Bauprobleme (as_code/S-Variante, 64-KB-Segment); `as` ist also im Stufenplan **noch nicht** als bytegleich belegt, der Fehler liegt nicht im Diskettentausch (*Annahme*, nicht gegen den Host-Bau desselben Standes verglichen).  Offen: Vergleich mit dem Host-`pipeline.py bau as --xcc --libc alt` desselben Standes; `cpp` nicht versucht.

## 6. Rest fuer W9c2c und W9c2d

**W9c2c (Gruppenbau aller anderen Programme):** `STAGEN` fuer cpp (2 Stufen: cpp.c / cpy.c), adb, ed, ld, c0, cc, convert, `as` (nach Klaerung); fuer die Kleinprogramme die Gruppendisketten aus `w9c.py gruppen` (19, *Annahme*) mit `sh /tmp/bau a b c`.  Auch dort Quelldisketten tauschen statt Hostuebergabe: Eine Gruppendiskette W plus je Gruppe eine Quelldiskette erlaubt, W zu klein zu halten.  Der Bediener-Ablauf aus Abschnitt 1 genuegt; ein Skript sollte die Tippzeilen und Diskettenreihenfolge ausdrucken.  Auch `xcc` im Gast bauen (54 s) und auf W legen: `xcc` kommt noch vom Host (`xcc_gast`); in einem reinen Gastablauf Stufe 0 = `xcc` bauen auf einer eigenen Diskette, danach per `cat` auf W (analog `get`).
**W9c2d (Kernel):** Quellen/Header/`c2xk`/Assembler-Referenz auf Quelldisketten verteilen (`mutos8000/kernel/c` 249 KB: *Annahme* 4-5 Quelldisketten); Objekte bleiben auf W (Spitze Objekte des Kernels, *nicht gemessen*, evtl. zweite Arbeitsdiskette mit Objekt-Uebergabe per `cat`, wenn W zu klein: dann `cat` von W auf die Diskette in A ist moeglich, solange `usr` ausgehaengt ist).
**Offen:** Spitzenmessung je Durchgang fuer c2 (`ls -l` nach jedem Durchgang in eine Datei), `as`-Vergleich, `W9C_HEAVY_AB` als Umgebungsvariable (Diagnose) im Werkzeug.
