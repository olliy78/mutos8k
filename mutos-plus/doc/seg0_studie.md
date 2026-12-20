# Segment 0: dev0-Pruefung und Studie weiterer Einsparungen (Plan 62, Entscheidung des Projektinhabers 2026-12-16)

Stand 2026-12-16.  Bezug: `doc/plan/62_kernel_optimierung.md` §7 (Entscheidung), `mutos-plus/doc/kopt.md` §1.3, `mutos-plus/doc/speicher_seg0.md` §8 (Reserve nach Plan 64: 3 210 B).
Referenzkernel: `mutos-plus/disks/gebaut/mutos_1216.plus-u3` (sha256 `54d3dfc0...0088`, Text + Daten 38 688 B = 9720H, BSS bis D8AC); der Bau aus dem Quellstand `65d732f` liefert ihn **bitgleich**
zurueck (`mutos-plus/versuche/seg0/bau_variante.py base`, gemessen 2026-12-16).  Kennzeichnung: *gemessen* (mit Lauf/Befehl), *abgeleitet* (aus Quelle gelesen), *Annahme*, *Schaetzung*.
**Es wurde nichts am Kernel geaendert**; Messvarianten entstehen aus einer Kopie des Quellstands (`git archive`) im Arbeitsordner `work/seg0studie/` und werden nicht eingecheckt.

## 0. Kurzfassung

* **dev0 (Rohfloppy-Treiber) wird weder unter CP/A noch unter dem UDOS-Start gebraucht.**  Kein Geraeteknoten dafuer liegt auf einer ausgelieferten oder gebauten Diskette, kein Programm,
  kein Test und kein Werkzeug des Repositorys oeffnet ihn; jeder Zugriff endet heute mit einem Ein-/Ausgabefehler oder liefert 0 Byte (CP/A: Status `C1` von der
  Gegenstelle; UDOS: Status `F7`, die Hardware am Port 1CH gibt es am A5120.16 nicht) und kostet ein paar Sekunden bis Minuten Gastzeit (nur `icheck`: +216 s unter CP/A).  Ohne den Treiber bleibt das System gleich (Messvariante: Stufe 2, 63 Tests, 0 Abweichungen, §1.5),
  nur ein `open` auf Major 0 / cdev 10 liefert sofort `cannot open` (ENXIO).  **Empfehlung: entfernen** (`-DPLUSCFG`-Zweig, Quelle bleibt), Gewinn **2 092 B** in Text + Daten + BSS + fester Block (gemessen 2 038 B + 54 B abgeleitet),
  Reserve 3 210 B -> 5 302 B.  Nur `-O` fuer dev0 bringt dagegen 330 B (Plan 62 Rang 1).
* **Teil B:** ohne funktionale Einschraenkung bleiben rund **+2,7 KB** mit kleinem Aufwand (dev0 2,1 KB, Textabelle 180 B, zweiter Drucker-Platz 168 B, `conlog` 148 B, `slpque` 64 B) und
  **+1,0 KB** (Init-Code als zwei Puffer weiterverwenden, Aufwand mittel); darueber folgen i_addr-Packung (~0,65 KB), Aufruf-Abstraktion (<= 0,63 KB, *Modell*) und -- nur nach Plan 61 --
  die Verlagerung der Puffer (10 KB) ist **nur auf der EM1024** (Emulator, Plan 61) moeglich; auf der echten EM256 bleiben sie in Segment 0, weil ein Prozess ein ganzes Segment belegt und nur drei zur Verfuegung stehen.  Tabellengroessen haben Luft (gemessen: proc 13/30, inode 12/50, file 10/50, text 0/15), sie zu verkleinern waere aber eine
  Einschraenkung (Grenzen sind sichtbar: ENFILE, Fork-Fehler, Stufe-2-Tests `gr*`).  Rangliste in §2.4.

## 1. Teil A: braucht der Plus-Kernel dev0?

### 1.1 Was dev0 ist (*abgeleitet* aus `mutos-plus/kernel/c/dev0.c`, `doc/herkunft/dev0.md`)

Treiber fuer **Major 0** (Blockgeraet `bdevsw[0]` = `fd`) und **cdevsw[10]** (`fd` roh): ein Diskettenlaufwerk (`fdu[1]`), angesprochen ueber die Mailbox der U880-Seite (Klasse 3 = "Roh-Floppy",
`mapalloc(mp, 6)`, Zustand in `fdu` D566-Block, Nachricht `fdmbx`, Zwischenpuffer `fdbuf`).  Der Aufbau folgt einem Bandlaufwerkstreiber (V7 `tm.c`: `fdopen`, `fdclose`, `fdsub` = Kommando mit Wartezeit,
`fdstrategy`, `fdstart` mit Wiederholungen und Positionierung, `fdintr`, `fdadj` = Blocknummer nach Suchfehler, `fdread`/`fdwrite` ueber `physio`, `fdphys`); `fdioctl` (BSD-artig) ist im Plus-Kernel schon
herausgenommen (`conf.c`: `FDIOCTL nodev`, Plan 57 F4).  Der Treiber wird **ohne `-O`** gebaut (Rekonstruktion des Originals, `mk1`: `cc -DPLUSCFG`).
Einsprung von aussen: PSA-Vektor 1AH -> Stummel `L0276` in `low.s:177` (`push @r15,#_fdintr`), die Tabellenzeilen `bdevsw[0]`, `cdevsw[10]` (`mutos-plus/kernel/conf/conf.c`), nichts sonst
(`rg` ueber `kernel/`: `fdtab`, `rfdbuf`, `fdopen` ... nur dort; `rfdbuf` steht zusaetzlich als `cf_ceac` am Ende der Zeigertabelle `cf_nlist`, die `ps`/`pstat` lesen: Index 21, von keinem der beiden gelesen --
`ps.c` nutzt `nl[19]`, `nl[20]`, `pstat.c` `nl[18]`).

### 1.2 Wege in dev0 und wer sie benutzt

| Weg | Wer ruft ihn? | Beleg |
|---|---|---|
| `open` eines Blockknotens (b, 0, n) -> `fdopen`/`fdstrategy`/`fdstart` | nur ein Knoten, den jemand per `mknod` anlegt | *gemessen*: kein Knoten `fd*`/`rfd*` auf einer der 24 ausgelieferten/gebauten Disketten (`k1520disktool ls` ueber `a5120_16_MUTOS/*mutos8000*`, `mutos8000/disks/original`, `mutos-plus/disks/gebaut`; `/dev` der Wurzel: console, kmem, lp, lp0, mem, null, rk0-3, rlp, rlp0, rrk0-3, swap, tty, tty1) |
| `open` eines Zeichenknotens (c, 10, n) -> `fdread`/`fdwrite`/`physio` | ebenso | ebenso; Wurzel Typ 1 im Gast (`ls -l /dev`, `dev0_probe`) und Typ 2 (Abbild `root_8x512`) auf dem Host geprueft; die zur Testzeit gebaute Wurzel Typ 3 (WEGA-Abbild) **nicht** |
| `mount`/`umount` auf fd | nichts (Mount-Tabelle kennt nur rk) | *abgeleitet*: `mount` kennt nur Blockgeraete mit Eintrag in `bdevsw`; `mkfs /tmp/fd0 8` -> `cannot open` (§1.4) |
| `format` (Plan 57 F5) | nutzt `/dev/rrk<n>` (cdev 13) und `rkioctl`, **nicht** dev0 | *abgeleitet*: `mutos-plus/userspace/ergaenzung/format`, `conf.c` (`RKIOCTL`); `ioctl` an cdev 10 ist `nodev` |
| `dd`, `mkfs`, `fsck`/`icheck`, `mount` der Tests | alle auf `rk`/`rrk` | *gemessen*: `rg -n "rfd\|/dev/fd\|fd0"` ueber Quellen, Tests, `tools/`, `userspace/`: Treffer nur in `doc/herkunft/*`, `mutos8000/versuche/gast_h9` (H9-Experimente) und `kernel/` |
| Test `test_plus_cpa*` (203 Tests), Plan-60-Katalog (83 Tests) | kein Test oeffnet Major 0 / cdev 10 | *gemessen*: wie oben; Stufe 1-3 und `test_plus_cpa*` liefen am Kernel `plus-m0b` gruen, ohne dev0 je zu treffen (`fdintr` hat keinen Aufruf, `mutos8000/kernel/abdeckung`: "never reached in the run") |
| Interrupt `fdintr` (Vektor 1AH) | nur nach einem Klasse-3-Auftrag der U880-Seite, den nur dev0 erzeugt | *abgeleitet*; H9 V6 (`doc/herkunft/gastversuche.md`) zaehlte 0 Treffer ohne Floppyzugriff |

### 1.3 Die Gegenstelle

* **`mutoscpa` (CP/A):** Klasse 3 `ROH` ist ein **Stummel** (`mutos-plus/mutos_io/src/mutoscpa.mac:1404`): "never used in operation; STUB since C3.2".  Jede Anforderung wird sofort mit Status `C1` und Zaehler 0 beantwortet
  (`LD (IX+9),0C1H` ... `JP ENDE_WIEDER`).  Die Abweichung F4 (`abweichungen.md`) nennt `fdioctl` deshalb "ohne Gegenstelle".  *Abgeleitet*: unter CP/A kann dev0 nie etwas anderes als einen Fehler liefern.
* **`mutosio` (UDOS-Start):** Klasse 3 `ROH` (`mutos8000/mutos_io/src/mutosio.mac:1078`) ist ausgefuehrt, schreibt aber einen Kommandoblock bei 01B5H (liegt "am A5120 im UDOS-Nukleus") und startet den Port 1CH (am
  A5120 unbelegt; "Vermutlich Rest einer anderen Floppy-Hardware"; "im Betrieb NIE benutzt").  Gemessen im Original (H9 V6, `gastversuche.md`): ein Auftrag je `dd`, `C2` nach Zeitablauf, dann `F7`,
  Konsole `tm0: bn = 0 0 old er = F7 err stat = F7`, kein Haenger.

### 1.4 Messung heute (*gemessen*, 2026-12-16, Kernel `plus-u3`, `mutos-plus/versuche/seg0/dev0_probe.py cpa|udos`)

Die Knoten wurden im Gast mit `mknod /tmp/fd0 b 0 0` und `mknod /tmp/rfd0 c 10 0` angelegt (die Befehle gibt es nur auf der Befehlsdiskette).  Zeiten sind Unterschiede des Gast-`date` zwischen zwei Befehlen
und **enthalten den festen Anteil des Testrahmens** (Tippen, Warten auf die Endemarke: 45..80 s Gastzeit je Befehl, auch bei einem sofort scheiternden Befehl, siehe Spalte "ohne dev0"); nur der Unterschied zaehlt.
"Ohne dev0" ist die Messvariante aus §1.5.

| Befehl | CP/A mit dev0 (Status `C1`) | CP/A ohne dev0 | UDOS mit dev0 (Status `F7`) | UDOS ohne dev0 |
|---|---|---|---|---|
| `dd if=/tmp/rfd0 bs=512 count=1` (roh lesen) | `read: I/O error`, 0 Saetze, 84 s | `cannot open: /tmp/rfd0`, 81 s | 0 Saetze (kein Fehlertext, `read` = 0), 63 s | `cannot open`, 63 s |
| `dd if=/tmp/fd0 ...` (Block lesen) | `read: I/O error`, 0 Saetze, 75 s | `cannot open: /tmp/fd0`, 72 s | 0 Saetze, 55 s | `cannot open`, 53 s |
| `dd if=/mnt/t.c of=/tmp/rfd0 ...` (roh schreiben) | `write: Bad address`, 77 s | `cannot create: /tmp/rfd0`, 73 s | `write: Bad address`, 56 s | `cannot create`, 54 s |
| `icheck /tmp/rfd0` | 1026 Zeilen `read error`, **277 s** | `cannot open`, 61 s | 1026 Zeilen `read error`, 68 s | `cannot open`, 46 s |
| `mkfs /tmp/fd0 8` | `cannot open`, 66 s | `cannot create`, 65 s | `cannot open`, 48 s | `cannot create`, 47 s |
| Konsole waehrend dessen | 143 Zeilen `tm0: bn = 0 0 old er = C1 err stat = C1` | keine | 54 Zeilen `tm0: ... er = F7 ...` | keine |
| Kontrolle `dd if=/dev/rrk0 ... count=1` | `1+0 Saetze` | gleich | `1+0 Saetze` | gleich |

Folge: **mit dev0 liefert kein Weg je Daten**; er kostet je Zugriff nur wenige Sekunden (`icheck`: 1026 fehlgeschlagene Lesungen, +216 s unter CP/A, +22 s unter UDOS) und druckt `tm0:`-Zeilen auf die Konsole.  Danach lebt der Gast
(`ps` laeuft, keine Marke fehlt; die Datei `alive` fehlt nur, weil `echo` auf diesen Disketten nicht existiert).  Ohne dev0 scheitert jedes `open` sofort.

### 1.5 Groesse und Wirkung (Messvariante `nodev0`)

`bau_variante.py nodev0`: `dev0.c` auf die leere `fdintr` (der Vektor 1AH verweist darauf) verkleinert, `bdevsw[0]`/`cdevsw[10]` als `nodev`-Zeilen, `_fdtab`/`_rfdbuf` aus `bss.s`; sonst gleicher Quellstand.

| | `plus-u3` (Basis) | `nodev0` | Unterschied |
|---|---|---|---|
| Text | 37 036 | 35 106 | **-1 930** |
| Daten | 1 652 | 1 574 | **-78** |
| BSS | 16 780 | 16 750 | **-30** (`fdtab` 6 + `rfdbuf` 24) |
| Text + Daten | 38 688 (9720H) | 36 680 (8F48H) | **-2 008** |
| BSS-Ende | D8AC | D0B6 | -2 038 |
| fester Block (`abs.s`) | 1 594 | -54 *abgeleitet* (`fdbuf` 24, `fdmbx` 14, `fdu` 16; in der Messvariante nicht umgelegt) | |
| **Reserve** (bis E536) | 3 210 | **5 248** (gemessen) / **5 302** (mit dem Block) | **+2 038 / +2 092** |

(Text -1 930 statt der 1 946 des Moduls: die leere `fdintr` bleibt, 16 B.)  Zum Vergleich: dev0 mit `-O` -330 B (Plan 62 §1.3 Rang 1), dazu `A1`/`A7` (jp -> jr) bei dev0 nochmals bis ~100 B (`kopt.md` §1.4) -- zusammen etwa 0,4 KB, ein Fuenftel.

**Was bricht ohne dev0?**  *Gemessen* an der Messvariante `nodev0` (Kernel `work/seg0studie/v_nodev0/mutos_1216`, 36 864 B, sha256 `ac418619...4cee`): Plan 60 **Stufe 2 mit 63 Tests, 0 Abweichungen** (1269 s; Jobs `s1`, `g2`, `sw`, `sw3`, `t2`, `t3`, `mem`, `fp`), Boot und Arbeitstests gruen; die Rohfloppy-Probe (§1.4) scheitert nur noch schneller (`cannot open`).  *Abgeleitet*: nichts im Repository oeffnet den Treiber (§1.2).  Nicht ausgefuehrt: Stufe 3 (Fixpunkt, LAGE) und `test_plus_cpa*` mit der Messvariante; sie zeigten bisher keinen dev0-Zugriff, und der Gewinn von 2 KB verschiebt die BSS um dieselbe Lage wie jede andere Groessenaenderung (LAGE prueft das bei der Umsetzung).

### 1.6 Optionen

1. **Behalten.**  Kosten 2,1 KB Reserve fuer einen Treiber, der auf beiden Wegen nie Daten liefert.  Nur `-O`: 330 B (Plan 62 O2, ohne Risiko ausser Geraetezugriffen im Diff).
2. **Entfernen im Plus-Kernel (alle Starts), Quelle bleibt unter `#ifndef PLUSCFG`/neuem Schalter.**  Folge: `mknod`+`open` auf Major 0 / cdev 10 liefert sofort `ENXIO` (`nodev`) statt Wartezeit
   und Fehler.  Verlust: nichts, was heute funktioniert (*gemessen*, §1.4); sollte ein A5120 mit Floppy-Hardware am Port 1CH existieren (*Annahme*: nein, H9 und `mutosio.mac` sprechen dagegen),
   brauchte der UDOS-Start den Treiber -- dafuer ein Schalter `-DFDDRV`, im Plus-Bau aus.  `mutos_io` bleibt unveraendert (Klasse 3 wird nie angefordert), `mutoscpa` auch.
3. **Nur unter CP/A entfernen.**  Das waere zwei Kernel aus einem Quellstand (CP/A- und UDOS-Variante); der Gewinn (2,1 KB) entsteht nur fuer CP/A, der Aufwand (Bau, Tests doppelt, Kennzeichen)
   ist hoeher, und der Kernel ist heute fuer beide Starts derselbe (`M8KBOOT` und UDOS laden dieselbe Datei).  Da dev0 auch unter UDOS nie Daten liefert, bringt die Trennung nichts.
4. **Schrumpfen.**  `fdstart` (574 B) und `fdintr` (590 B) sind die Wiederhol- und Fehlerlogik fuer Hardware, die es nicht gibt; ein Rest (`fdopen` liefert `ENXIO`) ist Option 2.  Ein Zwischenzustand hat
   keinen Nutzen.

**Empfehlung: Option 2.**  Gruende: gemessen kein Nutzer, kein Funktionsverlust, groesster Einzelposten (2,1 KB = 65 % der heutigen Reserve), kein Compilerrisiko, kein Geschwindigkeitseffekt, kleinster Aufwand
(Quelle: `conf.c`, `low.s`-Stummel, `bss.s`, `abs.s`; Test: Stufe 1-3 plus ein neuer Gasttest "Rohfloppy-Knoten -> `ENXIO`").  Zu beachten: die Zeile `cf_ceac`/`rfdbuf` in `cf_nlist` (nur Platzhalter) und die
Lage des festen Blocks (`BSS_GRENZE` rueckt um 54 B nach oben).

## 2. Teil B: weitere Einsparungen in Segment 0 ohne funktionale Einschraenkung

### 2.1 Bestand (*gemessen*, `plus-u3`)

| Bereich | Byte | Anteil an 64 KB | Inhalt |
|---|---|---|---|
| Text | 37 036 | 56,5 % | 235 C-Funktionen + `low`, `shim`, `fpemu` (1 968 B) |
| initialisierte Daten | 1 652 | 2,5 % | `conf` 352, `trap` 278, `sysent` 256, `tty2` 196, Zeichenketten 676, Rest Sprungtabellen |
| BSS | 16 780 | 25,6 % | Puffer 10 240 + Koepfe 480 (**63,9 % der BSS**), `inode` 3 700, `proc` 840, `file` 400, `ttyt` 240, `text` 180, `conlog` 128, `slpque` 128, `coremap`/`swapmap` je 64, `callout` 54, Rest ~200 |
| Reserve | 3 210 | 4,9 % | D8AC..E536 |
| fester Block `abs.s` | 1 594 | 2,4 % | tty/Drucker/Platte/Floppy-Nachrichten, `cfree` 784 |
| u-Slots (4 x 1 KB) + laufendes `u` | 5 120 | 7,8 % | je Slot ~144 B Fliesskommazustand, Stapel gemessen <= 332 B (`speicher_seg0.md` §3, §8) |
| Tabelle `M8KBOOT` + Luecken | 160 | 0,2 % | |

Aus den Modulen (`kopt.md` §1.2): `tty2` 4 314, `sys1` 2 708, `bio` 2 392, `slp` 2 086, `dev0` 1 946, `fpemu` 1 968, `low` 1 676, `iget` 1 538, `sig` 1 512, `rk` 1 478 ... Die 15 groessten Funktionen belegen
9 560 B (`ttyinpu` 916, `getxfil` 812, `exece` 778, `namei` 768, `ttiocco` 742, `trap` 720, `bmap` 616, `newproc` 596).

### 2.2 Messung: Hoechstbelegung der Tabellen unter Last (*gemessen*, `mutos-plus/versuche/seg0/tabellen_last.py`)

Verfahren: die Tabellen (`proc`, `inode`, `file`, `text`, `coremap`, `swapmap`) werden aus dem EM-Speicher des Gastes in dichter Folge abgezogen (je Marke 6..70 Abzuege, Takt 15..150 Mio. Zyklen) und
auf dem Host ausgezaehlt (`p_stat != 0`, `i_count != 0`, `f_count != 0`, `x_iptr != 0`, belegte Eintraege der Karten).  Adressen aus dem Kernelabbild (nlist hinter dem Wort bei 023CH, BSS-Reihenfolge).

| Last | Abzuege | `proc` (30) | `inode` (50) | `file` (50) | `text` (15) | `coremap` | `swapmap` (15) |
|---|---|---|---|---|---|---|---|
| Stufe 1 (Job `s1`, alle Tests) | 156 | 13 | 11 | 6 | **0** | 1 | 1 |
| Swap-Last (Job `sw`, 12-KB-Kinder) | 42 | 9 | 11 | 7 | **0** | 1 | 1 |
| Kernel-Selbstbau (`make`, 30 Module `cc -O`, `as`, `ld`) | 350 | 7 | 12 | 10 | **0** | 0 | 3 |

* Die Last ist moderat (die Abzuege zaehlen auch Hilfsprozesse mit); **Spielraum** gegenueber der Tabellengroesse: `proc` 2,3-fach, `inode` 4-fach, `file` 5-fach.  Grenzauslastung zeigen nur die Tests `gr`/`grspace`/`grinode`
  der Stufe 2, die die Tabellen absichtlich fuellen (`ENFILE`, "Inode table overflow" sind dann die erwartete Antwort).
* **Die Texttabelle (`text[15]`, 180 B BSS) wird nie benutzt:** `exece` nimmt nur das Format `E807`/`E707` an ("MUTOS: only the plain formats", `sys1.c`), `sep` bleibt 0, `xalloc` laeuft nicht;
  `p_textp` ist immer 0 (Plan 62 O2 streicht die Aufrufe).  Alle ausgelieferten Programme tragen die Kennung `E807` (*gemessen*: Kopfbytes von `ps`, `pstat`, `dd`, `sh`, `ls`, `cat`).

### 2.3 Ideen, bewertet

Byte: *gemessen* (G), *abgeleitet* (A) oder *Schaetzung* (S).  Geschwindigkeit: Wirkung auf die heissen Pfade aus `kopt.md` §2.  "Plan 61": Abhaengigkeit von EM1024, u-Slots, Plattencache.

| # | Idee | Byte | Aufwand | Risiko | Geschwindigkeit | Plan 61 | Tests, die es zeigen |
|---|---|---|---|---|---|---|---|
| 1 | **dev0 entfernen** (§1) | **2 092** (G 2 038 + A 54) | klein (Quelle ~30 Zeilen, `bss.s`, `abs.s`) | gering | keine | keine; `abs.s`-Umlage verschiebt `BSS_GRENZE` | Stufe 1-3; neu: Knoten `fd0`/`rfd0` -> `ENXIO` sofort; `seg0karte` |
| 2 | **Init-Code als zwei Puffer weiterverwenden:** Funktionen nur fuer den Start (`main` 210, `startup` 190, `iinit` 180, `binit` 168, `swapcfg` 166, `cinit` 60, `expand`/`kstub` 10; zusammen 984 B + `icode` 26 + Texte ~40) ans Ende des Textes in **eine** Datei legen; nach `sched()`-Eintritt (die Startfunktionen kehren nie zurueck) werden die ~1 024 B als Puffer 19 und 20 an die Freiliste gehaengt statt als eigene BSS | 1 024 (A; die Summe der Startfunktionen ist *gemessen* aus dem Aufrufgraphen des Korpus) | mittel (neue Quelldatei, Linkreihenfolge, Umgang mit `swapcfg` in `rk.c`/`cinit` in `ureg.c`, 20 Koepfe bleiben) | mittel (Abfolge Start -> Freigabe; Adresse der Puffer ungerade ausgerichtet?) | keine | keine (mit M6 zaehlt die Pufferzahl neu) | Boot + Stufe 1-3; `pstat -b`/Puffertests; Lagevariation (LAGE) |
| 3 | **Texttabelle weg** (`text[15]` 180 B BSS; Plan 62 O2 streicht schon die Aufrufe) | 180 (G: nie benutzt; A: Byte) | klein | gering (`pstat -x` zeigt dann nichts; `cf_nlist[17]` bleibt Platzhalter) | keine | keine | Stufe 1-3; `pstat`-Test; neu: Format-Pruefung `exece` |
| 4 | **Zweites Druckerfeld** (`lpt[2]`, `lpbuf[2][128]`, `lpmbx[2]` im festen Block: `lpopen` lehnt Einheit 1 schon ab, `nlp = 1`) | 168 (A: 26 + 128 + 14, *Luecke im Block rueckt die Grenze*) | klein | gering; **kleine Einschraenkung:** `nlp` laesst sich nicht mehr auf 2 patchen | keine | keine | Stufe 1-3 (`lp`-Test), `seg0karte` |
| 5 | `conlog` + `conptr` (Konsolenprotokoll, 128 B + 2 B + ~20 B Code; **nie gelesen**, nur ueber `/dev/kmem` einsehbar) | ~150 (A) | klein | gering; **Entscheidung noetig:** nimmt ein Diagnosehilfsmittel weg | +1 Zeichen weniger je `putchar` | keine | `kons*`-Tests |
| 6 | `slpque` von 64 auf 32 Ketten (`SQSIZE`) | 64 (A) | klein | gering (kuerzere Hash-Tabelle, mittlere Kettenlaenge bleibt ~1 bei <= 30 Prozessen, *Annahme*) | ~0 | keine | Stufe 1-2, LAGE |
| 7 | **`i_addr` in 3 Byte je Blocknummer** (13 x 4 -> 13 x 3 je Inode, 50 Inodes; `iexpand`/`iupdat` entfallen oder schrumpfen) | ~650 (A) + ~100 Code (S) | mittel bis gross (`bmap`, `itrunc`, `iget`, `ialloc`, `maknode`, `i_rdev`, `pstat -i`) | mittel (Dateisystemkern) | leicht schneller beim Laden, `bmap` ~+10 Befehle | keine | Stufe 1-3 (`fsa`/`fsb`, `gr*`, Konsistenz `kons1/2`), `pstat -i`-Test, `fsck`/`icheck` am Ergebnis |
| 8 | **Aufruf-Abstraktion** (gleiche Befehlsfolgen mehrmals im Kernel durch `call`/`ret` auf eine gemeinsame Kopie ersetzen, c2-Regel `A9`) | <= 630 (G: Modell, ohne Frame/Flags; 62 Gruppen), S 300-400 | mittel-gross (neue c2-Regel + Lebendigkeitsanalyse) | mittel (Compilerregel) | +17 Takte je Ersatz, nicht in heissen Pfaden | keine | Host-Korpus-Test, Stufe 1-3, Fixpunkt |
| 9 | `sysent` getrennt (Anzahl-Bytes + Adresswoerter statt 64 x 4 B) | ~55 (S) | klein | gering | ~+3 Befehle je Systemaufruf | keine | Stufe 1 |
| 10 | doppelte/kuerzbare Zeichenketten | 15 (G Dubletten: `parity during` zweimal) bis ~150 (S, sichtbare Meldungen) | klein | gering; Meldungen aendern | keine | keine | `bootmsg`-Tests |
| 11 | **Puffer (`buffers` 10 240 B) in ein anderes Segment legen -- nur EM1024** (Entscheidung des Projektinhabers 2026-12-16: EM1024 gibt es nur im Emulator, auf der echten EM256 bleiben die Puffer in Segment 0).  Auf EM256 wuerde ein Anwenderprozess ein ganzes 64-KB-Segment belegen (`ps`: 64k je Prozess), von drei Segmenten (1-3) blieben zwei; schon 10 KB wegzunehmen verkleinert das Segment fuer den betroffenen Prozess auf 54 KB | bis 10 240 (EM1024) | **sehr gross** (27 Zugriffsstellen auf Pufferdaten: `alloc` 8, `main` 6, `iget` 3, `sys3` 3, `rdwri` 2, `sys1` 2, je 1 in `subr`/`nami`/`bio`; segmentierte Kopierhelfer) | **hoch** | Metadaten (Verzeichnis, Inode, Indirektblock) je Zugriff kleine Kopie, Nutzerdaten unveraendert (Segment -> Segment, wie heute Puffer -> Benutzer) | **gehoert zu Plan 61**: auf EM1024 Segment 15 neben den u-Slots; Kopierhelfer aus M7 (Plattencache, `rk.c`) wiederverwendbar; die U880-Seite kann es schon (Postfach `mb_seg`, `rk.c:308`) | Stufe 1-3 auf em1024, Selbstbau-Fixpunkt, M8-Tests |
| 12 | Tabellen verkleinern (`inode` 50 -> 32: 1 332 B, `file` 50 -> 32: 144 B, `proc` 30 -> 20: 280 B) | s. links (A) | klein | **Einschraenkung** (sichtbare Grenzen, Tests `gr*`, `pstat`) | keine | M9 misst die Hoechststaende ebenfalls | Stufe 2 (`gr*`) |
| 13 | Assembler-Neufassung der grossen C-Funktionen (`ttyinpu`, `getxfil`, `exece`, `ttiocco`, `trap`, `newproc` ...: 6 500 B) | 20-30 % davon = 1,3-1,9 KB (S, nicht gemessen) | sehr gross | hoch (Wartbarkeit, Fehler, "zurueck zu V7"-Ziel) | je nach Funktion schneller | keine | Stufe 1-3 je Funktion |
| 14 | Serielle Leitungen 1-3 weglassen (`ttyt` 3 x 60, `ttyobuf` 3 x 80, `ttyhw` 3 x 14) | 462 (A) | klein | **Einschraenkung** (Knoten `tty1` liegt auf der Wurzel; Gegenstelle im CP/A-Betrieb "nie gelaufen") | keine | keine | `kons*` |
| 15 | Rest der `M8KBOOT`-Tabelle (EB98..EBFF, 104 B) fuer Kernelobjekte | 104 (A) | klein | mittel (Test `k5` verlangt EB80..EBFF unberuehrt) | keine | M2 aendert die Tabelle ohnehin | `test_plus_cpa_k5` |

Zusatzposten **nur EM1024** (gehoeren zu Plan 61, kein Gewinn auf der echten EM256): Pufferdaten (Nr. 11, 10 240 B, dazu M6: 7 weitere Puffer waeren dann ebenfalls aus Segment 0); u-Slots nach Segment 15 (M3/M4: 4 096 B in EC00..FBFF, schon eingeplant).

Verworfen (mit Grund): **Init-Code ueberlappt mit den BSS-Feldern** ohne Verwertung als Puffer (die Datei ginge bis an die Stelle, die Reserve wuerde nicht groesser); **u-Slots in die Anwendersegmente (EM256)**
(ein Prozess belegt ein ganzes Segment, ps zeigt 64k: 1 KB weniger = Einschraenkung; auf EM1024 erledigt Plan 61 M3/M4: 4 KB gewonnen); **Fliesskommaemulator auslagern**
(2 000 B; ein Aufruf aus Segment 0 in ein anderes Segment braucht segmentierten Moduswechsel im nichtsegmentierten Kernel); **`ptrace`/`procxmt`/`core`** (736 + 226 B): `adb` (Plan 59) und Speicherabzuege sind Funktion;
**Gemeinsame Mailbox-Startroutine** (`rkstart` 140, `lpxfer` 80, `ttxfer` 74: ~50-80 B, S, Zeitverhalten der Mailbox): lohnt nicht.

### 2.4 Rangliste

**A. Echte EM256 (das Zielgeraet) -- ohne funktionale Einschraenkung, Gewinn je Aufwand:**

1. **dev0 entfernen** -- 2 092 B, klein, gering.  *Sofort.*
2. **Texttabelle** -- 180 B, klein, gering.  Zusammen mit Plan 62 O2 (Aufrufe) in einem Schritt.
3. **Zweites Druckerfeld** -- 168 B, klein, gering (leichte Konfigurationseinschraenkung `nlp`).
4. **`slpque` 32** -- 64 B; **Dubletten** 15 B: Kleinkram, in denselben Bau.
5. **Init-Code als Puffer** -- 1 024 B, mittel, mittel.  Lohnt, wenn die Reserve nach Plan 61 M3-M7 wieder knapp wird.  **Entscheidung Projektinhaber 2026-12-18: vorgemerkt, nicht umgesetzt** (Reserve 7,6 KB reichte fuer EM1024+RTC+GIDE; nach Plan 65 L4 7,1 KB, Abstand zum geschaetzten Bedarf rund 0,6 KB); bei Platzmangel die erste Wahl (mehr Gewinn, kleineres Risiko als Nr. 6).
6. **`i_addr` in 3 Byte** -- ~750 B, mittel-gross, mittel.  Nur wenn Platz weiter fehlt (Dateisystemkern).  **Entscheidung Projektinhaber 2026-12-18: vorgemerkt, nicht umgesetzt**; letzte Reserve (Dateisystemkern: zusaetzlich `fsck`/`icheck` am Ergebnis noetig).
7. **Aufruf-Abstraktion** -- 300-630 B, mittel-gross, mittel; als c2-Regel im Rahmen Plan 62 O4 mit pruefbar (Korpus).
8. **`conlog`** -- ~150 B (128 B Ring + `conptr` + ~20 B Code in `tty.c` `putchar`).  **Entscheidung Projektinhaber 2026-12-18: bleibt** (Diagnosehilfe: die letzten ~128 Zeichen Kernelausgabe stehen nach einem Haenger im Speicherabzug, nuetzlich fuer RTC/GIDE/EM1024).  Als Reduzierungsmoeglichkeit vorgemerkt: wird die Reserve knapp, ein Schalter wie in Plan 65 L1 (`param.h`, Ring und Kopierzeile unter `#ifdef`).

Summe Nr. 1-4 (ohne Compilerarbeit): **~2,5 KB**; mit Nr. 5 **~3,5 KB**; mit Nr. 6-7 **~4,5-5 KB**.  Die Reserve von 3 210 B stiege auf rund 5,7 KB (nur 1-4) bzw. 6,7 KB (mit 5), zusaetzlich zu den Plan-62-Posten
(c2-Regeln A2-A6, B1, B2: ~2,2 KB).  **Nicht empfohlen** (Einschraenkung): Tabellen verkleinern (Nr. 12), serielle Leitungen (Nr. 14), Assembler-Neufassung (Nr. 13, Aufwand/Risiko), `sysent`-Trennung (Nr. 9, 55 B), `M8KBOOT`-Tabellenrest (Nr. 15).
**Auf der EM256 gibt es keinen Weg, Puffer oder Tabellen aus Segment 0 zu nehmen**, ohne einem Anwenderprozess Speicher zu nehmen (Nr. 11, §2.3).

**B. Nur EM1024 (Emulator, Plan 61):**

1. u-Slots nach Segment 15: 4 096 B (M3/M4, eingeplant; Plan 61 M6 nutzt EC00..FBFF danach fuer 7 Puffer).
2. **Pufferdaten nach Segment 15** (Nr. 11): bis 10 240 B, sehr gross, hoch; erst nach M7 sinnvoll (Kopierhelfer, Messrahmen M1), eigener Folgeplan; Wirkung nur im Emulator.

### 2.5 Nicht gemessen / Annahmen

* Die **Hoechststaende** stammen aus drei Lasten (Stufe 1, Swap-Last, Selbstbau); es fehlen die Lastprofile L3-L6 von Plan 61 M1 (viele gleichzeitige `cc`, Pipelines, Terminalverkehr).  Die Tabellenbelegung unter
  solcher Last kann hoeher liegen; Nr. 12 darf ohne M9 nicht umgesetzt werden.
* Aufwand und Risiko der Ideen 2, 7, 8, 11, 13 sind **Schaetzungen**; keine davon wurde gebaut.  Idee 2: ob `ld` die Startfunktionen hinter `daten.o` zusammenhaengend ablegt (Linkreihenfolge), ist ungeprueft;
  die Gesamtgroesse 1 010..1 056 B liegt knapp ueber 1 024 B (zwei Puffer), Rest sonst nur ein Puffer (512 B).
* Idee 8 ist ein **Modell** (`mutos-plus/versuche/seg0/seg0_analyse.py gleich`): gleiche Befehlsfolgen ohne Rahmenzugriffe, Lebendigkeit von Flags und Registern nicht geprueft; die Zahl ist eine Obergrenze.
* Die **Wirkung auf die Geschwindigkeit** ist nur nach Lage der Funktion in `kopt.md` §2 beurteilt, nicht gemessen.
* `pstat -x`/`ps` lesen den Kernel ueber `/dev/kmem`: jede Aenderung an Tabellenlage (Ideen 3, 7) braucht einen Lauf von `ps`/`pstat` (Stufe-1-Tests `ps_*`, `pstat_*`); nicht ausprobiert.
* Zwei Kernel (Option 3 in §1.6) wurden nicht gebaut.
* Am `nodev0`-Kernel lief Stufe 2 (CP/A) und die Probe unter CP/A und UDOS; Stufe 3 und `test_plus_cpa*` nicht.

### 2.6 Werkzeuge (nicht Teil des Kernels, `mutos-plus/versuche/seg0/`)

* `dev0_probe.py cpa|udos` -- Pfade in dev0 im Gast (§1.4).
* `bau_variante.py base|nodev0 --rev REV` -- Bau eines Quellstands (ohne Arbeitsbaum) bzw. der Messvariante ohne dev0 im Gast.
* `tabellen_last.py last s1|sw|bau` / `auswerten DIR` -- Tabellenhoechststaende (§2.2).
* `seg0_analyse.py tot|gleich` -- unreferenzierte Funktionen (`_max` 26 B, `_lpsgtty` 116 B -- beide schon Plan 62 O2) und wiederholte Befehlsfolgen (§2.3 Nr. 8).
