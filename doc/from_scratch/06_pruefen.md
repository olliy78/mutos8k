# 6. Pruefen

## 6.1 Warum und was "byteidentisch" heisst

Alle Phasen enden mit einem Vergleich gegen das Original: **die ganze Datei, Byte fuer Byte, gleiche Laenge**.  Es gibt keine
Toleranz fuer "funktionsgleich"; wo etwas nur funktionsgleich ist, steht das ausdruecklich in 6.6.  Verglichen wird das **fertige
Programm** (die Datei `o/NAME`) mit der Datei auf der Originaldiskette.  Zwischenergebnisse (`.o`) sind nur dann Vergleichsgegenstand,
wenn ein Bericht es sagt.

Zwei Wege: **im Gast** (Bordmittel, Annahme) und **auf dem Wirt** (gemessen, der Beweis der Berichte).

## 6.2 Wo die Originale liegen

(`pipeline.PROGRAMME`; Diskette, Pfad)

| Diskette | Programme (Pfad) |
|---|---|
| `root` (11) | `bin/`: cat date login ls sh stty sync; `etc/`: getty init mount umount |
| `cmd` (34) | `bin/`: ar chmod chown cmp convert cp dd df echo ed hex kill ln mkdir mv nm od passwd pr ps pstat pwd rm rmdir size strip wc who; `etc/`: clri dcheck icheck mkfs mknod ncheck |
| `bin` (3) | `adb`, `mt`, `tar` (Wurzel der Diskette) |
| `usr` (7) | `bin/as bin/cc bin/ld`; `lib/c0 lib/c1 lib/c2 lib/cpp` |

## 6.3 Vergleich im Gast (Annahme, nicht erprobt)

Berichte: "Im Gast selbst steht fuer den Vergleich `cmp` zur Verfuegung (*Annahme*: gegen eine Referenzdiskette, nicht erprobt)"
(W9c2d).  Das Verfahren (*abgeleitet*): `cmp` ist ein V7-`cmp`, bei Gleichheit **keine Ausgabe**, sonst `differ: char N, line M`
bzw. `EOF on ...`.

1. Arbeitsdiskette G/W mit den Ergebnissen in B (`/tmp`), danach die Originale nacheinander in A.
2. `cmp` einmal ausfuehrbar auf die Arbeitsdiskette holen (4.5):

```
/etc/mount /dev/rk0 /mnt;cat /mnt/bin/cmp >/tmp/cmp;/mnt/bin/chmod 755 /tmp/cmp
```

   (`cmd` in A.)  Diese Zeile **ist** gleichzeitig der Vergleich der `cmd`-Programme (A = `cmd`):

```
/tmp/cmp /tmp/o/echo /mnt/bin/echo
/tmp/cmp /tmp/o/ed /mnt/bin/ed
```

3. `root`-Programme (C ist immer die Wurzel): `/tmp/cmp /tmp/o/cat /bin/cat`, `/tmp/cmp /tmp/o/init /etc/init`.
4. `usr`-Programme (A = `usr` nach `/etc/mount /dev/rk0 /usr`): `/tmp/cmp /tmp/o/cc /usr/bin/cc`, `/tmp/cmp /tmp/o/c1 /usr/lib/c1`.
5. `bin`-Programme: die Diskette `bin` in A, `/etc/mount /dev/rk0 /mnt`, `/tmp/cmp /tmp/o/tar /mnt/tar`.

Zum Vergleich von Laengen genuegt `ls -l /tmp/o/NAME`.

**Warum nur Annahme**: es wurde in keinem Bericht gelaufen.  Das `cmp` im Gast ist ausserdem das `cmp` von `cmd` -- bei
Gleichheit "keine Ausgabe" sollte man einmal mit zwei absichtlich verschiedenen Dateien gegenpruefen, bevor man dem Schweigen traut.

## 6.4 Vergleich auf dem Wirt (gemessen, der Beweis)

Der Wirt liest `o/NAME` mit dem DiskTool aus der Arbeitsdiskette und vergleicht gegen die Datei auf der Originaldiskette:

```
python3 -I tools/userspace/w9c.py vergleich ERGEBNIS.hfe NAME..
```

Ausgabe je Programm (Format aus `vergleich`):

```
echo       2168 B built,   2168 B original: BYTE-IDENTICAL
sh        18296 B built,  18296 B original: BYTE-IDENTICAL
```

bzw. `DIFFERENT (N bytes differ)` oder `NO result (see o/NAME.err)`.  Das Ende von `w9c.py alles` vergleicht alle 55 und
meldet `alles: N of 55 programs byte-identical, wall ... s (sum of guest times ... s), jobs=N` und
`not identical/missing: ...` (7).

`ERGEBNIS.hfe`: die Arbeitsdiskette nach dem Lauf (`lauf_gruppe_TAG/work.hfe`, `lauf_instage_NAME/work.hfe`).

Der **Kernel** (nur Wirt): `kbau.vergleich` vergleicht a.out-Kopf + Text + Daten mit dem Original `mutos_1216`:
`kernel: BYTE-IDENTICAL` (5.6).  Der Kopf (16 Byte) wird uebersprungen; der Kernel wurde ausserdem als 36352 Byte **byteweise gleich**
auf der UDOS-Ladediskette gefunden (5.7).

## 6.5 Die Programme der Werkzeugkette im Selbsthosting

Dass die im Gast gebauten Werkzeuge **dasselbe leisten** wie die Originale, ist der Beweis W9a/W9b (mit vom Wirt getauschten
Disketten):

```
python3 -I tools/userspace/w9.py bau --work DIR    # usr_A.hfe usr_B.hfe cmd_A.hfe root_A.hfe + cmp-Tabelle
```

`w9.py` ersetzt auf Kopien die Binaries durch die Gastbauten, **nur wenn sie dem Original gleichen** (alle 11 Werkzeuge in W9a:
`cc cpp c0 c1 c2 as ld`, `ar nm size strip`; alle 11 Root-Programme in W9b).  `usr_B` hat dazu unsere `libc.a`, `crt0.o`, `mcrt0.o`.
Die Haken `MUTOS_USR_DISK`, `MUTOS_CMD_DISK`, `MUTOS_ROOT_DISK` lassen `gast_as.disk()` diese Abbilder statt der Originale
nehmen.  Ergebnis (W9b, gemessen): **`xccalle` 55/55 BYTE-IDENTICAL** mit allen drei Ersatzdisketten gleichzeitig (28 Programme 26 min,
27 weitere 1 h 35 min); Kernel 230/230, Boot-Test ok (88 s).

## 6.6 Bekannte Nicht-G-Stellen (alle gemessen)

1. **`libc.a` ist seit W8b G** (71914 B, 140 Glieder samt Koepfen; `wk_w8b.md`): `~f`-Regel des aelteren `as` als Variante `asx`, Befehlsquellen fuer die A-Glieder, Gliedtermine mit `settime` + `ar q`.  Der folgende Absatz beschreibt den Stand davor (W9a/W9b, `usr_B`).  Unsere (alt) `libc.a` B hat 70966 B statt 71914 B (-948 B, nur Symboltabellen der A-Glieder),
   140 Glieder, Reihenfolge/Namen/Kopfdaten wie das Original; **111 von 140 Gliedern sind bytegleich, 29 nicht**
   (E: Wert der `~f`-Symbole; A: `fltpr ecvt atof frexp ldexp`, Symboltabellenreihenfolge).  Der Byteunterschied der Gesamtdatei
   (~31000 B) ist durch die Verschiebung nach dem ersten kleineren Glied aufgeblaeht und nicht aussagekraeftig.
   **Wirkung auf die Programme**: keine.  Bei allen 29 Gliedern gleichen Text, Daten, BSS, normalisierte Relokation und die Menge
   der externen Symbole; nur Symboltabellenreihenfolge und `~f`-Werte weichen ab, und `ld -s` entfernt die Symbole.  Gemessen:
   `ls` (9620 B), `ed` (11410 B), `od` (6918 B), gebaut mit Original-`libc.a` und mit B-`libc.a`, sind **bytegleich**
   (W9a).  Die uebrige Aussage ist eine **Annahme**: die *Reihenfolge* der undefinierten Externen in vier A-Gliedern
   (`fltpr ecvt atof ldexp`) beeinflusst weder Auswahl noch Reihenfolge der Archivglieder im Ergebnis.
   Die Programme dieses Buchs benutzen die `libc.a` von `usr` unveraendert (`S`-Glieder) und `libc_alt0.a` aus Gast-gebauten
   Gliedern -- diese Nicht-G-Frage beruehrt den Weg des Buchs nur ueber `usr_B` (6.5).
2. **Zeitstempel der Archivglieder der im Gast gebauten `libc_alt0.a`.**  `ls`: alle 34 Glieder gleich, Gesamtdatei 17730 B =
   17730 B, aber **5 Bytes je Glied** (170 B) weichen ab: der Gast setzt sein Datum statt `0x1F02A970`.  `sh`: 145 Byte.  Ohne Wirkung
   auf das gelinkte Programm (der Linker liest den Kopf nicht); gemessen: `ls`, `sh` bytegleich.
3. **`crt0.o`, `mcrt0.o` sind seit W8c G** (200/548 B, `wk_w8c.md`; vorher je 2 Byte anders: Wert der Abschnittssymbole `BSS_B`/`crt0_s_d` bzw. `mcrt0_s_d`, Original = Gesamtgroesse, Gast-`as` = 0).  Die Regel steckt nur in der `as`-Variante `asx` und ist eine **ANNAHME**: endet ein Modul in einem benannten `$SECTION`, tragen seine Abschnittssymbole (Typ 0x1E) Text+Daten+BSS; sonst 0 (wie in allen 140 `libc`-Gliedern).  Belegt ist sie nur durch diese zwei Objekte; ein weiteres Objekt des aelteren `as` oder die Original-`crt0.s` wuerde sie bestaetigen oder widerlegen.  Der Standard-`as` ist unveraendert und bleibt bytegleich (55/55).
4. **`popen`, `system`**: der Gast-`cc` liefert sie ohne Regel R130 um 2 Byte falsch; in der `libc.a` B ueber das Host-Modell (`mbau`/`ssau`)
   gebaut (`system` G, `popen` E).  Fuer die 55 Programme belanglos (die `S`-Glieder werden nicht neu gebaut).
5. **Lauf-Einheit** (erledigt): ein einzelner Aufruf `alles` mit 55/55 plus Kernel in einem Zug ist seit 2026-12-12 gemessen (7.4, 9.13).
6. **`ecvt`/`atof` als C unuebersetzbar** (Gast-`c1` stirbt mit SIGILL); seit W8b stehen sie als Compilerausgabe-Form (`mutos8000/userspace/libc/ecvt.s`, `atof.s`) und sind G.

Weitere Offene Punkte der Berichte: 8.4.
