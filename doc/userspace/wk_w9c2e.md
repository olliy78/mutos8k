# W9c2e: der Kernel rein im Gast gebaut, bytegleich (Plan 52)

Stand 2026-12-11, Branch `us-wk-w9c2e` (aus `main` cbfb55d).  Alles *gemessen* (`K1520EMU=/home/olliy/projects/a5120emu`), sonst als *Annahme* markiert.
Werkzeug: `tools/kernel/kbau.py` (neu), Anbindung `tools/userspace/w9c.py kernel` und Job `kernel` in `w9c.py alles` (`--nur kernel`).

## 1. Ergebnis

* **`mutos_1216` entsteht rein im Gast bytegleich zum Original** (Host-`cmp` von `o/kern`: 16-Byte-a.out-Kopf + 36352 Byte, 0 Byte ungleich).
  Text 34650, Daten 1702 (1638 Original + 64 Null-Auffuellung `pad.s`), kein Wirt-Schritt zwischen Quelle und `ld`-Ergebnis.
* Das Ergebnis bootet (`gesamtbau.boot_pruefen`, Ladediskette per DiskTool): **11 von 11 Arbeitstests ok** (ls, cat-Ketten, `cc -c`, `cc t2.c; a.out`, `cc -O -c`, date, ps, /dev/lp).
* Zeiten: xcc 60 s, Variante c2xk 570 s (bytegleich zu `c2xk_c2.bin`), Kernel zwei Boots **405 s + 658 s Gastzeit** (Wand etwa gleich, ein Boot nach dem anderen), Boot-Test 101 s.
* Disketten: Werkzeuge X0 (xcc) und V (c2xk) aus den vorigen Phasen, dazu Arbeitsdiskette W1 + 3 Quelldisketten (Boot 1), W2 + 4 Quelldisketten (Boot 2), plus die Originale `usr` und `root`.  **Insgesamt 2 Werkzeug- + 2 Arbeits- + 7 Quelldisketten = 11 Disketten** (ohne usr/root).  Die assembler-Teile liegen auf W2.

## 2. Schritt 1: was beim heutigen Bau (`gesamtbau.py`) auf dem Wirt geschieht (gelesen und gemessen)

`gesamtbau --uebersetzen --xcc --stufe 1` (230/230, bytegleich; in dieser Sitzung neu gefahren: Text 34650/Daten 1638, `BYTEGLEICH`) tut ausserhalb des Gasts:
1. **Objekte holen und Welt vermessen** (`Welt`): Funktionsgrenzen aus Quellmarken `/* KERNEL xxxx */` und `funktionen.txt`; die **Adressen der C-Namen werden aus dem Original-Kernel gemessen** (Kernelwort minus Objektzusatz an jeder Relokationsstelle, Mehrheitsabstimmung).  Das Original ist Eingabe.
2. **Plan** je Funktion: C-Text gegen Originalbytes (Relokationsstellen maskiert) -> `GLEICH` -> aus C, sonst aus Assembler.
3. **Komposit**: die Funktionsstuecke werden aus den cc-Objekten geschnitten, jede Relokation auf den Namen der *Original-Adresse* umgeschrieben (`kernelfertig`, `komposit`, `objformat.py`).  Das Ergebnis sind Objekte, die der Gast-`cc` nie erzeugt hat.
4. **Assemblerteile aus dem Original** (`z8kdis --modul` mit `linkkarte_neu.txt`): `low`, die Datenstuecke `daNN` (alle Daten, Zeichenketten, Tabellen), `bss`, `pad`.  Die Daten kommen also vom Original-Abbild, nicht aus dem C.
5. **`tote_marken`**: Text-Patch (Regex) der Datenmodule.
6. Im Gast nur: `as -u` je Assemblerteil, `ld -s`.
7. **Nachbearbeitung auf dem Wirt:** 16-Byte-Kopf und BSS-Nullen abschneiden, auf 512 B runden (der Gast hat kein `dd` im Bau).
8. Ladediskette: `disktool rm/put` auf eine Kopie der K5601-Bootdiskette (bleibt auch jetzt auf dem Wirt, Paket MKERN).
`--natuerlich` (make im Gast) vermeidet 3 bis 5, ist aber nicht bytegleich (Datenlage, `shim`-Spruenge, Namen).

## 3. Wie der Gastbau das ohne Wirt-Schritte schafft

Natuerlicher Bau mit festen Quellen: 29 C-Module (`xcc -O -XK -c`, dev0 ohne `-O`) werden in der **Originalreihenfolge** (`LINK` in `kbau.py`) mit den Assemblerquellen `mutos8000/kernel/asm/nat/*.s` gebunden.  Gemessene Grundlage: Das Datenlayout des Originals ist die Aneinanderreihung der Objektdaten in Linkreihenfolge (conf, main, trap, ... dev0); nur 5 kleine Stuecke (`regloc`, 12-Byte-Tabelle bei 88D4, `proctop`-Wert, `icode`/`szicode`, `conptr`/`nlp`) definiert keine C-Datei: sie stehen als Assemblermodule `dn0..dn4` an ihrer Stelle in der Reihenfolge.
* `mutos8000/kernel/asm/nat/` (eingecheckte **Quellen**, erzeugt einmalig mit `kbau.py gen --objekte DIR` aus dem Original-Abbild, nicht Teil des Baus): `low.s` (Handassembler mit C-Namen; `_save` = `savu`, `_backup` = 040E), `dn0..4.s`, `abs.s` (absolute Symbole: `u` = FC00, Postfach/Puffer ab D256 **und alle BSS-Variablen 8DC0..D256** als `$ABS`-Marken, im Gast-`as` gemessen: Typ N_ABS|N_EXT), `pad.s` (64 Nullbytes, damit die Datei 36352 B lang wird).
* BSS als absolute Symbole statt Nulldaten: ein Modul mit Nullfeldern machte `bss.o` 36 KB und die Datei 18 KB laenger (Arbeitsdiskette voll, `o/kern` abgeschnitten, gemessen).
* Namensabgleich ueber `-D` (`DEFS`: `usrseg=usegm` bei bio/rk, `mchinit=ttyinit` bei machdep, `cf_a620=ipc cf_a628=buffers cf_ceac=rfdbuf` bei conf).

**Quelltext-Korrekturen (Gewinn aus dem Bytevergleich, nur dem Original angeglichen, Text der Funktionen unveraendert):**
* `trap.c`: `int nested = 0;` (liegt im Original in den Daten, nicht in der BSS) und **eine** Zeichenkette `partxt[] = "parity during "` fuer beide Meldungen (Original hat eine Kopie vor der Sprungtabelle).
* `malloc.c`: `panic("map overflow")` ohne `\n` (die frueher dokumentierte Annahme "Kernelstring hat den Zeilenumbruch" stimmt nicht: 8AE4 = `map overflow\0\0`, gemessen); `dev0.c`: `printf("tmintr")` ohne `\n` (Original `tmintr\0\0`; ob das Original `printf` oder `panic` aufruft, hat der Bytevergleich bestaetigt: Text bytegleich).
* `timeout` von `subr.c` nach `clock.c` (im Original liegt `timeout` bei 2A4C hinter `clock`; in `subr.c` verschob es alles dahinter um 0x88 -- 1957 ungleiche Bytes aus dieser einen Ursache).
* Die Adresse von `backup` ist 040E (nicht 3630, `adressen.txt` irrt: `_backup 3630`); `save` ist `savu` (0614).  Die Host-Pipeline `gesamtbau.py` nutzt weiter `adressen.txt` (unveraendert, hier nicht angefasst).
**Nicht neu gefahren:** der Wirt-Weg `gesamtbau.py --stufe 1` mit den geaenderten Quellen (trap/malloc/dev0/clock/subr); `pytest -m "not gast"` ist gruen.

## 4. Bedienerablauf (zwei Boots, Konvention wie wk_w9c2d: A = /dev/rk0 wechselt, B = Arbeitsdiskette auf /tmp, C = root)

Vorbedingung: Werkzeugdiskette X0 (`o/xcc`, Phase 0) und Variantendiskette V (`o/c2` von `c2xk`, Phase 1: `w9c.py variante c2xk`).
Wieso zwei Boots: alle 29 Objekte plus Werkzeuge (34 KB) und Header (49 KB) passen nicht auf eine 228-KB-Arbeitsdiskette (gemessen: `Write error on temp` von c1 beim 14. und 20. Modul).

**Boot 1** (A usr, B = W1, C root; Boot, `r`, `root`, `/etc/mount /dev/rk0 /usr`, `/etc/mount /dev/rk1 /tmp`, `cd /tmp`, `PATH=/bin:/usr/bin:.`):
1. `/etc/umount /dev/rk0`; A: X0; `/etc/mount /dev/rk0 /mnt;cat /mnt/o/xcc >/tmp/xcc;/etc/umount /dev/rk0`; A: V; `/etc/mount /dev/rk0 /mnt;cat /mnt/o/c2 >/tmp/c2x;/etc/umount /dev/rk0`; A: usr.
2. `/etc/mount /dev/rk0 /usr;sh /tmp/kern/mk1` (Stufe 1 aus W1: tty2, nami; tty2 Durchgang fuer Durchgang).
3. Je weitere Stufe I (2..4): `/etc/umount /dev/rk0`; A: Quelldiskette I; `/etc/mount /dev/rk0 /mnt;sh /mnt/get;/etc/umount /dev/rk0`; A: usr; `/etc/mount /dev/rk0 /usr;sh /tmp/kern/mkI`.  `sync`.  Ergebnis: Objekte auf W1.
**Boot 2** (B = W2):
4. Werkzeuge wie in 1; dann Stufen 5..9 wie in 3 (`sh /tmp/kern/mk5` .. `mk9`; die letzte gibt xcc, c2x und die Header frei).
5. Objekte von Boot 1 holen: `/etc/umount /dev/rk0`; A: W1 (Ergebnisdiskette Boot 1); `/etc/mount /dev/rk0 /mnt;sh /tmp/kern/getobj;/etc/umount /dev/rk0`; A: usr.
6. Binden: `/etc/mount /dev/rk0 /usr;sh /tmp/kern/mklink` (`as -u` der 8 Assemblerteile, `ld -s -o o/kern low.o abs.o conf.o main.o dn0.o ... dev0.o pad.o`).  `sync`.  Ergebnis `/tmp/o/kern` auf W2.
Stufen (Quellgroesse <= 28 KB): `tty2 nami | bio text | sys1 dev0 | slp sig malloc | alloc sys4 iget | lp rk sys2 trap | pipe sys3 clock subr prf | fio tty main rdwri machdep | conf sysent ureg`.
**Wirt:** `python3 -I tools/userspace/w9c.py kernel X0.hfe V.hfe --work DIR [--boot]` fuehrt beides aus; `w9c.py alles --nur kernel` baut xcc, c2xk und den Kernel; der Wirt liest nur `o/kern` fuer den `cmp` (`kbau.vergleich`) und baut fuer den Boot-Test die Ladediskette (`gesamtbau.ladediskette`, DiskTool).

## 5. Offen
* **Kopf und Verlaengerung:** `o/kern` hat noch den 16-Byte-a.out-Kopf; `cmp` ueberspringt ihn.  Auf die UDOS-Bootdiskette bringen ohne Wirt: Paket MKERN (`dd bs=16 skip=1` im Gast waere moeglich, nicht erprobt).
* Ein einzelner Lauf `alles --nur kernel` mit Boot-Test wurde nicht am Stueck gefahren (Teilschritte xcc, c2xk, Kernel einzeln gemessen: Kernel 1063 s Gastzeit); Gastzeit-Zusammenzaehlung aus den Logs.
* Drei Quelldisketten-Paare lassen sich vermutlich verkleinern (Stufen sind bewusst klein, *Annahme*).
* Der Wirt-Weg `gesamtbau.py` ist nicht mit den geaenderten Kernelquellen wiederholt worden.
