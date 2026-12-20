# 5.7 Phase 7: der Kernel auf die UDOS-Ladediskette (MKERN)

## Warum

Der Kernel liegt auf der Ladediskette als **UDOS-Datei** `mutos_1216` (Typ P, 36352 Byte).  UDOS ist ein anderes Betriebssystem
mit anderem Dateisystem; MUTOS kann die Datei nicht schreiben.  Bisher legte sie der **Wirt** mit dem DiskTool auf die
Ladediskette (`gesamtbau.ladediskette`).  `MKERN` macht das **ohne Wirt**:

1. **MUTOS-Seite**: `dd` schreibt einen Kopfblock und den Kernel **roh** (ohne Dateisystem) auf eine leere Diskette im
   Laufwerk B, die **Transferdiskette** T (Format v1).
2. **UDOS-Seite**: `MKERN` (ein 2048 Byte grosses UDOS-Programm, Quelle `mutos8000/mutos_io/mkern/src/mkern.mac`) liest T, loescht das alte
   `mutos_1216`, legt ueber die **normalen UDOS-Dateiaufrufe** ein neues an (UDOS verkettet und fuehrt die Belegungskarte
   selbst), liest die neue Datei zurueck, **vergleicht** sie mit T und meldet Laenge und 16-Bit-Pruefsumme.

Warum eine rohe Transferdiskette: so braucht MKERN kein MUTOS-Dateisystem lesen, nur eine feste Blockabbildung (mit
`mutosio.mac` `BLOCK_START`/`SEKTOR_*` abgeleitet; gemessen: fehlerfrei gelesen).

## Das Transferformat v1 (Festlegung des Eigentuemers)

| Bereich | Inhalt |
|---|---|
| MUTOS-Block 0 (512 B) | ASCII `MKRN 1 <Kernellaenge dezimal in Byte>`, Rest NUL |
| ab Block 1 (Byte 512) | der Kernel, genau die Bytes der UDOS-Datei (**kein** a.out-Kopf), bis zum Blockende aufgefuellt |
| Pruefsumme | **keine** in Version 1 |

Block 0 wird streng gelesen: `MKRN`, Leerzeichen, Version `1` (jede andere bricht ab), Leerzeichen, dann (beliebig viele
Leerzeichen, weil `wc -c` seine Zahl auffuellt; gemessen: `MKRN 1   36352\n`) die Laenge 1..65535, dann NUL/LF/CR/Leerzeichen.
Laenge 0, mehr als 65535 oder Muell: Abbruch **vor** jeder Aenderung der Ladediskette.

## 5.7.0 MKERN einmal installieren (einziger Wirt-Schritt)

`MKERN` muss einmal als UDOS-Datei auf die Ladediskette (Kopie!).  `mutos8000/mutos_io/mkern/mkern.bin` ist **eingecheckt**; neu bauen
muss man nur bei geaenderter Quelle:

```
python3 -I mutos8000/mutos_io/mkern/build.py            # M80 + LINKMT -> mutos8000/mutos_io/mkern/mkern.bin (2048 B); CPA_TOOLS=<Pfad>
python3 -I mutos8000/mutos_io/mkern/build.py --check    # 0 gleich, 1 verschieden, 77 ohne Werkzeugkette (gemessen: "passt zur Quelle (2048 Bytes)")
```

Auf die Ladediskette (die Datei muss `MKERN` heissen: erst als `MKERN` anlegen):

```
cp mutos8000/mutos_io/mkern/mkern.bin ORDNER/MKERN
k1520disktool put BOOT_KOPIE.hfe ORDNER/MKERN --type P --entry 0x4000 --segment 4000+0800 --mem 4000:5FFF:0080
```

`--entry` ist **dezimal, ausser mit `0x`**; `--segment` und `--mem` hex (`4000+0800` = Ladeadresse 4000H + 2048 Byte).
Danach liegt `MKERN` auf der Ladediskette, und ab jetzt braucht ein neuer Kernel keinen Wirt mehr.

**Bordweg**: es gibt keinen dokumentierten.  Eine UDOS-Diskette mit `MKERN` weiterzugeben und mit dem UDOS-Befehl `COPY`
auf die Ladediskette zu kopieren, ist *Annahme* (`COPY` wurde in den Spuren beobachtet, `COPY LOAD16 TST1`, aber nicht fuer MKERN benutzt).

## 5.7.1 MUTOS-Seite: die Transferdiskette schreiben

### Disketten

| Laufwerk | Diskette |
|---|---|
| A | **Datendiskette D** (als `/usr` eingehaengt): `bin/dd bin/echo bin/wc bin/cat bin/od bin/ls` (0755, aus `cmd`) und `kern` (`o/kern`, mit 16-Byte-Kopf) |
| B | **leere** Diskette T, **nicht eingehaengt** |
| C | `root` |

`dd`, `echo`, `wc` liegen auf `cmd`, nicht auf `root`/`usr` (4.5); darum D.  T ist leer und wird roh beschrieben; die Messung
benutzte ein mit `k1520disktool create ... --fs mutos8k_26x128_mfm` erzeugtes leeres Abbild (auf echter Hardware: *Annahme*,
eine mit `FORM.M` des Laders formatierte Diskette).

### Wie der Kernel auf D kommt (Uebergabe, zwei Wege)

**Wirtweg** (so lief `pruefen.py`; D wird auf dem Wirt gebaut, einmalig mit den Werkzeugen):

```
k1520disktool get CMD.hfe bin/dd bin/echo bin/wc bin/cat bin/od bin/ls --to ORDNER
k1520disktool get lauf_kernel2/work.hfe o/kern --to ORDNER2
cp ORDNER2/o/kern ORDNER/kern
k1520disktool create D.hfe --fs mutos8k_26x128_mfm --inodes N
k1520disktool put D.hfe ORDNER
k1520disktool attr D.hfe bin/dd --mode 0755 --uid 0 --gid 0 --mtime 536457600       # ebenso die anderen fuenf, und kern mit 0644
```

(`pruefen.datendisk` benutzt dafuer `w9c.hfe_bauen`; `N` = Dateizahl + 8.)  D muss `kern` (36 KB), den abgeschnittenen Kern `k1` (36 KB) und die Werkzeuge aufnehmen; auf einer
frischen 26x128-Diskette (228 KB frei) ist das reichlich (*Rechnung*, nicht eigens gemessen; die Messung benutzte dieselbe Anordnung).

**Bordweg** (*abgeleitet*, so nicht gelaufen; der Tausch von A ist gemessen): am Ende des Kernelbaus (Boot 2), nach `mklink`
und `sync`, ist `o/kern` auf W2 (B).  D ist vorab wie oben mit **den Werkzeugen** und ohne `kern` gebaut (der Wirt legt `bin/*`
einmal an, 4.5):

```
/etc/umount /dev/rk0
```
> A: D
```
/etc/mount /dev/rk0 /usr
cat /tmp/o/kern >/usr/kern
sync
```

Dann die Sitzung beenden (`cd /; /etc/umount /dev/rk1`, *abgeleitet*) und eine **neue** Sitzung fuer 5.7.1 starten.  (Warum neue Sitzung:
`/dev/rrk1` wird roh geschrieben und darf nicht eingehaengt sein, und `w9c.py` kennt nur einen Tausch von A, nicht von B.)

### Befehle

Boot nach 4.1 mit **A = D, B = T, C = root**, aber nur diese Mount-Zeilen (T bleibt unmontiert, kein `/tmp`):

```
/etc/mount /dev/rk0 /usr
PATH=/bin:/usr/bin:.
```

Dann (Quelle `pruefen.schreiben`):

```
dd if=/usr/kern of=/usr/k1 bs=16 skip=1
echo "MKRN 1 `wc -c </usr/k1`" >/usr/kopf
dd if=/usr/kopf of=/dev/rrk1 count=1 conv=sync
dd if=/usr/k1 of=/dev/rrk1 seek=1 conv=sync
wc -c /usr/k1 /usr/kopf
od -c /usr/kopf
sync
```

Erste Zeile: Kopf abschneiden; zweite: Block 0 mit der Laenge; dritte: Block 0 (`conv=sync` fuellt mit NUL auf 512 B);
vierte: der Kernel ab Block 1.

### Erwartet

* `dd bs=16 skip=1` liefert genau **36352 Byte** (`wc -c`).
* Kopf: `0+1 records in` / `1+0 records out`; Kernel: `71+0 records in` / `71+0 records out`.
* `od -c /usr/kopf` zeigt `M K R N   1` , zwei Leerzeichen und `3 6 3 5 2 \n`.

**Dauer** (gemessen): 47..93 s Wanduhr fuer die Sitzung.

### Pruefen

Die drei Zahlen oben.  (Die Transferdiskette kann der Wirt auch pruefen: sie wird im naechsten Schritt von MKERN gelesen und bytegleich gefunden, 36352 B.)

## 5.7.2 UDOS-Seite: MKERN laufen lassen

### Disketten

| Laufwerk | Diskette |
|---|---|
| A | die Ladediskette (Kopie) **mit `MKERN`** (5.7.0) |
| B | T (nach dem Start eingelegt) |

### Befehle

UDOS von der Ladediskette starten (nur A bestueckt, 2.3).  Erscheint der Prompt `*` (Lader-Menue
`LOADER  M U T O S 8000  V 1.0`), T in B einlegen (Emulator: `mount B T.hfe udos_ss77`), dann

```
MKERN
```

### Erwartet

```
MKERN 1: kernel from drive B -> UDOS file mutos_1216
transfer disk: 36352 bytes
MKERN OK: mutos_1216 36352 bytes, checksum (16 bit byte sum) 30F4
```

(Die 16-Bit-Bytesumme `30F4` gilt fuer den Original- **und** den im Gast gebauten Kernel: beide sind byteweise gleich.)
Abbruchtexte beginnen mit `ABORT:` (nichts veraendert) oder `ERROR:` (die Ladediskette hat moeglicherweise keinen vollstaendigen
Kernel; MKERN erneut starten, T bleibt unveraendert).  **Dauer**: wenige Minuten (Lesen von 71 Bloecken, Schreiben,
Rueckleseprobe); die Berichte nennen keine genauere Zahl.

### Pruefen

```
CAT
```

listet `mutos_1216`.  Auf dem Wirt (Kopie der Ladediskette `UDOS.hfe`):

```
k1520disktool get UDOS.hfe mutos_1216 --to ORDNER --fileinfo       # muss byteweise gleich o/kern ab Byte 16 sein
k1520disktool check UDOS.hfe --full                                  # "ohne Befund"
```

Die Kopffelder laut DiskTool (`--fileinfo`): Typ P, Eigenschaften -, Entry 0000, Satzlaenge 128, zweite Laenge 128, Bytes im
letzten Satz 128 (bei 37352 B: 104), LOW/HIGH/STACK `0000:CEFF:0000`, Offset 44..47 = 0 -- wie das Original.  Unterschied: das
Aenderungsdatum (`geaend`) ist `-`, wenn die Ladediskette ohne `DATE` gestartet wurde; mit gesetztem Systemdatum stempelt UDOS
selbst (das Original traegt `88`).  Die Datei liegt physisch anders (UDOS-Verkettung, Interleave 5); Inhalt und Kopf sind gleich.

## Wirtweg statt MKERN

Wer MKERN auslassen will (der Bordweg bleibt dann unbewiesen):

```
k1520disktool get UDOS.hfe mutos_1216 --to ORDNER --fileinfo
k1520disktool rm  UDOS.hfe mutos_1216
# ORDNER/mutos_1216 durch die 36352 Byte (o/kern ab Byte 16) ersetzen; ORDNER/mutos_1216.fileinfo bleibt daneben liegen
k1520disktool put UDOS.hfe ORDNER/mutos_1216
```

(Code `gesamtbau.ladediskette`: dort `get --fileinfo`, `rm`, `put`; die Dateiangaben des Originals bleiben.)

## Emulator-Abkuerzung

```
python3 -I mutos8000/mutos_io/mkern/pruefen.py alles KERN [--roh] [--pad N] [--boot]     # schreiben + MKERN + Pruefung (+ Boot-Test)
python3 -I mutos8000/mutos_io/mkern/pruefen.py schreiben KERN [--out DIR] [--pad N]       # nur 5.7.1; KERN = o/kern mit Kopf, mit --roh ohne
python3 -I mutos8000/mutos_io/mkern/pruefen.py --check                                    # nur Bauwaechter, kein Emulatorlauf
```

`pruefen.py installieren TRANSFER.hfe KERN` macht die UDOS-Seite allein (seit 2026-12-12; KERN, `--roh`, `--pad` wie bei
`schreiben`, sie geben nur das erwartete Abbild); `alles` = `schreiben` + `installieren` (8.5).  `--pad N` haengt N NUL-Bytes an (Test mit Laenge ungleich Vielfachem von 128).
Alle Abbilder in `--out` sind Kopien; `disks/` bleibt unberuehrt.

## Gemessene Faelle (W9c2f)

| Fall | Laenge | Ergebnis |
|---|---|---|
| Original-Kernel | 36352 | Summe 30F4, `get` gleich, `check --full` ohne Befund, 11/11 Boot-Tests |
| im Gast gebauter Kernel (W9c2e) | 36352 | wie oben, ausserdem gleich dem Original |
| Original + 1000 NUL | 37352 | Summe 30F4 (NUL-Bytes aendern die Bytesumme nicht), `get` gleich, 11/11 |
| Block 0 `MKRN 2 36352` | -- | `ABORT: unsupported transfer disk version (only 1)`, `mutos_1216` unveraendert |
| Block 0 `XXXX 1 36352` | -- | `ABORT: block 0 is not MKRN ...`, unveraendert |
| Block 0 `MKRN 1 0` | -- | `ABORT: bad length in block 0 ...`, unveraendert |

## Grenzen

* **Hoechstlaenge 65535 B**; der Kernel hat 36352 B.  Groessere Kerne brauchen ein Format v2.
* **Keine Pruefsumme in v1**: MKERN vergleicht die neue Datei mit T, kann aber nicht erkennen, ob MUTOS T falsch geschrieben hat.
* **Reihenfolge Loeschen -> Anlegen**: scheitert das Anlegen (z. B. Ladediskette voll), fehlt der Kernel; T bleibt, erneuter
  Lauf genuegt.  Mit einem zu grossen Kernel *nicht gemessen*.
* Laufwerk A fuer die Datei und B fuer T sind fest; Disketten mit 8 x 512 B (`K8X512`) werden nicht unterstuetzt.
* Die Aufrufcodes sind aus Spuren von `DELETE`/`COPY` und dem ZDOS-Code abgeleitet; eine Herstellerbeschreibung fehlt.
