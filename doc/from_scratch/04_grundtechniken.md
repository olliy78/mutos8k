# 4. Grundtechniken

Dieses Kapitel erklaert die Handgriffe, aus denen jede Phase besteht.  Wer sie kennt, kann Kapitel 5 als Abfolge von
Wiederholungen lesen.

Jede **Uebergabe** (Werkzeug, Quelle, Ergebnis wandert von einer Diskette auf eine andere) hat zwei Wege:

* **Wirtweg**: `k1520disktool` auf dem Wirt.  Schnell, aber nicht "im Gast"; der Emulator ist dafuer nicht noetig.
* **Bordweg**: MUTOS-Bordmittel (`cat`, `sh`, `mount`, `umount`) plus Diskettenwechsel in Laufwerk A.  Das ist der Weg,
  den `w9c.py` in allen Laeufen fuer den Beweis geht; der Wirt liest am Ende nur noch zum `cmp`.

## 4.1 Booten (die Sitzung)

**Warum**: jede Gastsitzung beginnt gleich; nur die Arbeitsdiskette in B wechselt.

**Disketten**: zuerst nur die Ladediskette in A (B, C leer, 2.3).

**Befehle** (am UDOS-Prompt `*`):

```
BOOT MUTOS
```

`mutos_io` meldet die Bedienmaske `remove mutos8000 boot - disk` / `insert mutos8000 root - disk on rk2` /
`change / ready (r)..:`.  **Jetzt erst**: Ladediskette aus A nehmen, **`usr` in A, die Arbeitsdiskette in B, `root` in C**
einlegen, dann

```
r
root
```

(`r` an der Maske, `root` bei `single user login:`; kein Kennwort).  Danach, am Shell-Prompt `#`:

```
/etc/mount /dev/rk0 /usr
/etc/mount /dev/rk1 /tmp
cd /tmp
PATH=/bin:/usr/bin:.
```

**Erwartet**: `mem = 196608`, Anmeldung, `MUTOS 8000 V.1.0`, `#`.  Die vier Zeilen antworten nicht (nur `#`).  Das ist
genau die Eingabefolge von `dbg_skript` (`g 80000000`, `keys BOOT\sMUTOS\r`, `g 100000000`, `eject A`, `mount A ...usr`,
`mount B ...work`, `mount C ...root`, `keys r`, `keys root\r`, dann die vier Zeilen).  Die Datumsabfrage wird im
Lauf nicht beantwortet; das Datum bleibt das Standarddatum (fuer `sh`-Skriptbauten ohne Belang).

**Dauer**: Boot im Emulator ca. 8-10 s Rechenzeit; ein Job rechnet Boot + Bau.

**Am Ende jeder Sitzung** immer:

```
sync
```

und erst dann Disketten entnehmen (*abgeleitet*: vorher `cd /` und `/etc/umount /dev/rk1`, da die Shell in `/tmp` steht;
die Messung `sw/` in W9c1 benutzte `cd /; /etc/umount ...`).

**Emulator, interaktiv** (Vorlage `doc/plan/39_mutos8000.md`, Befehle des Debuggers):

```
k1520emu: tools/dev.sh tool k1520dbg --rw --em em256 --laufwerke K5601,K5601,K5601 BOOT_KOPIE.hfe
g 80000000
keys BOOT\sMUTOS\r
g 100000000
eject A
mount A USR_KOPIE.hfe udos_ss77
mount B ARBEIT.hfe udos_ss77
mount C ROOT_KOPIE.hfe udos_ss77
keys r
g 100000000
keys root\r
g 100000000
```

Fuer lange Befehle wartet der Treiber auf eine **Endmarke**: jeder Befehl wird als `BEFEHL;cat /tmp/fertigN` getippt, und der
Debugger wartet mit `gscreen "ENDEN" FRIST` auf `ENDEN`.  Von Hand genuegt der `#`-Prompt.

**Pruefen**: `ls /usr` zeigt `bin include lib ...`, `ls /tmp` den Inhalt der Arbeitsdiskette (`bau o xcc ...`).

## 4.2 Der Tausch von Laufwerk A im Boot

**Warum**: B (Arbeitsdiskette) muss eingehaengt bleiben, weil dort die Zwischendateien und Ergebnisse liegen.  Quellen,
Werkzeuge und die Originaldiskette `usr` teilen sich deshalb Laufwerk A.  Die Quelldisketten haengen **nicht** auf `/usr`
(das bliebe belegt), sondern auf **`/mnt`**, einem leeren Verzeichnis der Root-Diskette.

**Warum das geht** (gemessen W9c2b, 7 Gastlaeufe ohne Ausfall): `umount /dev/rk0` (`/usr`) funktioniert, solange nichts
auf `/usr` offen ist.  `sh`, `cat`, `mount`, `umount`, `ls` liegen auf `root` (`/bin`), brauchen `/usr` also nicht.
`/etc/mtab` wird von `umount` bereinigt und von `mount` fortgeschrieben.  **`echo` ist nicht auf `root`** (nur auf `/usr`
bzw. `cmd`).

**Befehle** (eine Runde, Quelle `get`):

```
/etc/umount /dev/rk0
```
> Diskette in A tauschen (Debugger: `eject A`, `mount A QUELLE.hfe udos_ss77`)
```
/etc/mount /dev/rk0 /mnt;sh /mnt/get;/etc/umount /dev/rk0
```
> Diskette in A tauschen (`usr` zurueck)
```
/etc/mount /dev/rk0 /usr;sh /tmp/NAME/mkI
```

**Erwartet**: keine Ausgabe (nur `#`).  Bei `busy` oder `mount: I/O error` stimmte die Reihenfolge nicht (8.3).
**Pruefen**: `ls /tmp/NAME` zeigt die uebertragenen Quellen.

Jede Tippzeile bleibt **unter ca. 200 Zeichen**: laengere Zeilen verliert die Tty (gemessen).  Die Arbeit steckt in den
Skripten auf der Diskette.

**Wirtweg** (ohne Diskettentausch): Quellen direkt auf die Arbeitsdiskette legen; so liefen die Stufenbauten in W9c2a
(`stufen`).  Beispiel (*abgeleitet* vom Muster `rm` + `put` + `attr` aus `w9.py`; Modi 0644 fuer Quellen):

```
k1520disktool put ARBEIT.hfe QUELLORDNER
k1520disktool attr ARBEIT.hfe NAME/c11.c --mode 0644 --uid 0 --gid 0 --mtime 536457600
```

Der Wirtweg ist fuer Quellen genau so gut; der Bordweg ist der Beweis, dass **nichts** vom Wirt noetig ist.  Aber der
Wirtweg hat einen Preis: Objekte **verlassen** dann den Gast und kehren zurueck (W9c2a: "Hostuebergabe"); der Bordweg
(W9c2b) fuehrt Objekte nie heraus.

## 4.3 `>datei`: Dateien leeren

**Warum**: der Gast hat kein `rm` (liegt auf `cmd`).  `>datei` schneidet die Datei auf Laenge 0 und **gibt ihre
Bloecke frei**.  Das ist das Aufraeumwerkzeug des ganzen Buchs: Quelltexte, Zwischendateien, Objekte, Werkzeuge werden
nach Gebrauch geleert.  Gemessen: `sh` Stufe 1 hatte 117 KB frei vor dem Lauf und 137 KB danach, obwohl 20 Objekte (79 KB)
und das Archiv neu auf der Diskette liegen.

```
>/tmp/NAME/datei.c
```

Die Datei bleibt als Verzeichniseintrag mit Laenge 0 bestehen (belegt eine Inode); leere `.err`-Dateien nehmen keinen Block.

**Pruefen**: `ls -l /tmp/NAME/datei.c` zeigt `0`.
**Wirtweg**: `k1520disktool rm ARBEIT.hfe NAME/datei.c` (gibt auch die Inode frei).

## 4.4 `sh script` statt Ausfuehrungsrecht; `cat` in vorhandene Platzhalter

**Warum**: eine im Gast mit `cat a >b` neu angelegte Datei ist **nicht ausfuehrbar** (kein `chmod` auf `root`/`usr`).
Skripte starten daher als `sh /tmp/NAME/mk`; sie brauchen kein Ausfuehrungsrecht.

Binaries (`xcc`, `c2x`) muessen aber ausfuehrbar sein.  Loesung: der Wirt legt beim Diskettenbau eine **Platzhalterdatei
mit Modus 0755** an; `cat quelle >platzhalter` behaelt den Modus 0755 der bestehenden Datei:

```
/etc/mount /dev/rk0 /mnt;cat /mnt/o/xcc >/tmp/xcc;/etc/umount /dev/rk0
/etc/mount /dev/rk0 /mnt;cat /mnt/o/c2 >/tmp/c2x;/etc/umount /dev/rk0
```

**Die V7-`sh` kennt keine `#`-Kommentare** (`syntax error at line 1: '(' unexpected`); die erzeugten Skripte schreiben
Kommentare als `: 'text'`.  Wer eigene Skripte schreibt, tut dasselbe.

**xcc ist nicht im PATH**: Skripte rufen `/tmp/xcc` mit vollem Pfad (sonst `xcc: not found`).

**Wirtweg**: `k1520disktool get QUELLE.hfe o/xcc --to ORDNER`, dann `rm`/`put` auf die Arbeitsdiskette und
`attr --mode 0755` (Muster `w9.py`).

## 4.5 `dd`, `echo`, `wc`, `cmp` von der `cmd`-Diskette holen

**Warum**: `root` hat nur `cat date login ls sh stty sync` (plus `mount umount init getty`), `usr` nur `cc as ld`.
Alles andere liegt auf `cmd`.  Fuer die Bauten ist das ohne Belang (die Skripte brauchen nur `cat`, `sh`, `cc`, `as`,
`ld` und das Originalbinary `ar`, das als `libar` auf den Disketten liegt).  Gebraucht werden die Programme erst fuer

* den Kernel-Transfer (`dd echo wc`, 5.7) und
* den Vergleich im Gast (`cmp`, 6.3).

**Bordweg** (gemessen in `pruefen.py`): die Programme mit **Modus 0755 auf eine Datendiskette** legen (das tut der
Wirt einmalig, siehe 5.7), diese als `/usr` einhaengen:

```
/etc/mount /dev/rk0 /usr
```

`PATH=/bin:/usr/bin:.` findet dann `/usr/bin/dd`.  Die `cmd`-Diskette selbst kann ebenso in A stehen
(`/etc/mount /dev/rk0 /mnt`, Aufruf als `/mnt/bin/dd`).  Direktes Kopieren per `cat` auf `root`/`usr` geht **nicht**, weil
die Kopie nicht ausfuehrbar waere (4.4), ausser es existiert ein Platzhalter mit 0755.

**Bordweg, Variante ohne Wirt** (*abgeleitet*, nicht gelaufen): die `cmd`-Diskette hat selbst `chmod`.  Mit `cmd` in A auf
`/mnt` geht ein Programm auf die Arbeitsdiskette und wird dort ausfuehrbar:

```
/etc/mount /dev/rk0 /mnt;cat /mnt/bin/cmp >/tmp/cmp;/mnt/bin/chmod 755 /tmp/cmp;/etc/umount /dev/rk0
```

Das ist die Voraussetzung fuer den Vergleich im Gast (6.3); `/tmp/cmp` bleibt, wenn A danach gewechselt wird.

**Wirtweg**:

```
k1520disktool get CMD.hfe bin/dd bin/echo bin/wc --to ORDNER
```

**Pruefen**: `ls -l /usr/bin/dd` zeigt Modus `-rwxr-xr-x` (*abgeleitet*; `dd` ohne Argumente nicht aufrufen, es wuerde auf die Tastatur warten).

## 4.6 Die Grenzen der drei Laufwerke (alle gemessen)

* **Immer nur eine Quelldiskette** ist eingehaengt (in A, auf `/mnt`); `usr` ist dann ausgehaengt.  Zwei Quelldisketten
  zugleich gehen nicht.
* **Die Arbeitsdiskette hat 228 KB frei.**  `c1` (Spitze der Zwischendateien 101 KB bei `c10.c`) passt mit allen Quellen nicht
  auf eine Diskette: Lauf mit `c_ : line: 1898. syntax error ... error exit from assembler`, `ld: c10.o: cannot open`
  (die Diskette war voll, der Assembler bekam abgeschnittene Eingabe).  Abhilfe: **Stufen**, dazwischen Quellen tauschen
  (Kapitel 5.5), Quelltext nach `cpp`, Objekte und Archive laufend leeren (4.3).
* **Die Wurzel hat 40 KB frei** und wird nie beschrieben; `/usr` hat 4 KB frei.
* **Objekte koennen nicht von einer Arbeitsdiskette zur naechsten wandern**, weil nur *eine* Arbeitsdiskette eingehaengt ist
  und die Wurzel zu klein ist.  Darum bleibt die Arbeitsdiskette im Laufwerk B, und nur die **Quellen** wandern in
  A; beim Kernel (5.6) holt Boot 2 die Objekte von Boot 1 per `cat` aus der in A eingelegten Arbeitsdiskette von
  Boot 1 (`getobj`).
* **Keine `mkdir`, `cp`, `rm`, `chmod`, `echo`, `cmp`**: Verzeichnisse legt der Wirt vor (Platzhalter `KEEP`), Kopien macht
  `cat`, Aufraeumen macht `>datei`, Rechnen mit Inhalten macht `sh`.
* **Temp-Namen**: die Durchgangstemporaeren heissen `t.i t.1 t.2 t.5 t.3`, nicht `ci c1 c2 c5 c3`: `/tmp/c1` und
  `/tmp/c2` sind Programmverzeichnisse (gemessen: Kollision).  Aus demselben Grund heisst das Archivprogramm auf den
  Disketten `libar`.
* **Inodes**: je `libc_alt`-Glied drei Dateien (`.s`, `.err`, `.o`); zu knappe Inodes liefern `Can't create temp`.
* **`cc`-Zwischendateien liegen immer auf `/tmp`** (fest einkompiliert); die Arbeitsdiskette muss also dort haengen.
* **Das Zyklenlimit des Debuggers** (`frist`, Emulator): Gruppenbefehle brauchten mehr als die urspruenglichen `20e9`
  Zyklen; jetzt `60e9` fuer Gruppen (8.3).  Auf echter Hardware gibt es das nicht.

Ein viertes Laufwerk wuerde die Stufen sparen (W9c1: Quellen auf `/mnt`, `/tmp` getrennt), ist aber bewusst nicht Teil
des Buchs.
