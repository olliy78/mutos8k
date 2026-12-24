# M8KBOOT konfigurieren und MUTOS starten: Bedienung (Plan 54, K1-K8; Diskettentypen K9.2, Kennzeichenkette K9.3, Typ 2 am Originalkernel K9.4, `uname` K9.5)

Stand 2026-12-09, Branch `mutos-plus`.  Gesammelte Anleitung; Technik, Messwerte und Tests stehen in `mutos-plus/doc/cpa.md` (Verweise je Abschnitt),
Abweichungen in `mutos-plus/doc/abweichungen.md` (Zeilen K1-K8).  Alles *gemessen* nur im Emulator, **nicht auf echter Hardware**.

## 1. Ablauf

1. Bootdiskette (CP/A, `M8KBOOT.COM`, `M8KCFG.COM`, `MUTOS.SYS`) bauen: `python3 -I tools/plus/cpa_disk.py diskette --arbeit DIR [--kernel DATEI]` (`cpa.md` §2).
2. Unter CP/A `M8KCFG` (bzw. `M8KCFG B:`, wenn `M8KBOOT.COM` im Laufwerk B: liegt) aufrufen, Fragen beantworten, `Save? (Y/N)` mit `Y`.
   Return allein behaelt den Wert.  Ohne `M8KCFG` gelten die Standardwerte = bisheriges Verhalten.
3. `M8KBOOT` aufrufen: laedt `MUTOS.SYS` in den EM, schiebt das eingebettete `mutoscpa`-Abbild nach 9000H und springt dorthin.
4. Bedienmaske (oder Autostart), Wurzelpruefung (K8), dann startet der U8001.
   **`M8KBOOT WAIT`** zaehlt vorher 5 s herunter (`MUTOS starts in 5 s, any key cancels`); eine beliebige Taste fuehrt nach CP/A zurueck, ohne dass etwas geladen wurde.  `WAIT` muss das erste Argument sein (`WAIT K`: danach nur der Kernel).
5. Nach dem Herunterfahren geht der Rechner in HALT; ein Rueckweg nach CP/A besteht nur bei Ladefehlern.

## 2. Parameter von `M8KCFG` (Patch-Block, `cpa.md` §6)

| Frage | Bedeutung | Standard | Paket |
|---|---|---|---|
| Kernel file name | Name der Kerneldatei (8.3) | `MUTOS.SYS` | K1/K2 |
| Load drive | Laufwerk mit der Kerneldatei, `*` = aktuelles | `*` | K1/K2 |
| Unit n drive (0..3) | CP/A-Laufwerk je MUTOS-Einheit; nicht festgelegt = die Bedienmaske fragt; ein Laufwerk nie fuer zwei Einheiten | nicht festgelegt | K3 |
| Autostart | `Y`: ohne Bedienmaske starten (nicht festgelegte Einheiten bekommen den Vorschlag der Maske, `cpa.md` §6) | aus | K3 |
| Unit n type | Diskettentyp der Einheit: 1 = 26x128, 2 = 8x512 einseitig, 3 = WEGA 9x512 doppelseitig 80 Zylinder, 720 KB (Abschnitt 3) | 1 | K6.6, K9.2 |
| Unit n hard disk drive (4..7) | CP/A-Laufwerk (A..P) der Platteneinheit `rk4`..`rk7`, `-` = keine; der Typ 4 (GIDE, 16 000 Bloecke) folgt aus der Antwort; ein Laufwerk nie fuer zwei Einheiten.  Vorgesehen F: bis I: (`plan/51_festplatte.md` §3c).  **Nicht das erste GIDE-Laufwerk (E:, Systemspuren) eintragen:** `M8KCFG` nimmt es an, `mutoscpa` weist erst den Zugriff ab (`EIO`) | keine | Plan 51 |
| Root unit | Einheit mit Wurzel und Swap: `2` = Diskette, `4`..`7` = Platteneinheit, der oben ein Laufwerk zugeordnet ist (Abschnitt 4a); braucht einen Kernel mit Faehigkeit 4 | 2 | Plan 51 P5 |
| Printer data bits / parity / stop bits | Leitung des Druckers (SIO A32 B) | 7O2 | K4 |
| tty1 baud / data bits / parity | Leitung von tty1 (SIO A33 A, V.24, X6); Baudrate haengt an der Bruecke W1:7 der K8025 (*Annahme*) | 9600 7O1 | K4 |
| tty1 handshake (N/R=RTS+CTS) | `R`: Hardware-Flusssteuerung an X6: der Sender wartet auf CTS, `mutoscpa` nimmt RTS bei 384 Zeichen im Empfangsring zurueck und setzt es bei 128 wieder.  Noetig fuer Dateien ueber `cu` (`seriell.md` §3.3); die Gegenstelle muss CTS (V.106), DSR (V.107) **und** DCD (V.109) liefern, sonst steht die Leitung (`/CTSA` = V106 und V107, `/DCDA` = V109 und V107; *abgeleitet* aus dem Emulatorentwurf).  tty2 (IFSS) hat keine Steuerleitungen, deshalb keine Frage.  Fuer Binaerdaten dazu 8 Datenbits, Paritaet `N` | `N` (aus) | Plan 65 L4 |
| tty2 baud / data bits / parity | Leitung von tty2 (SIO A33 B, IFSS, X5; Terminal); Baudrate nur mit der Wickelverbindung X8-X9 (CTC A34 Kanal 1, Port 59H), sonst gilt der Takt der ZRE-CTC K0 (*Annahme* aus dem Emulatorentwurf; im Emulator ist `taktquelle` = CTC A34 K1 einzustellen, Messung `tests/test_plus_cpa_l2.py`) | 9600 7O1 | Plan 65 L2 |
| Use the real time clock | `Y`: der `mutos-plus`-Kernel uebernimmt beim Start die Zeit der RTC 72421 (GIDE-Karte, Port D5H) unveraendert, und `date` stellt sie mit; `N`: Zeit aus dem Superblock der Wurzel, die RTC bleibt unberuehrt.  Der Original-Kernel beachtet die Einstellung nicht | aus | Plan 50 |

Der Abbildname (Bytes 19..29) ist seit K7 reserviert; `MUTOSIO.IMG` wird nicht mehr gelesen.  Alte Bloecke (Laenge 31/40) bleiben gueltig, `M8KCFG` schreibt Laenge 51.

## 3. Diskettentypen und Kernel (K6, K9.2, `cpa.md` §10-§13, §16)

Eine Einheit hat **einen festen Typ**; die eingelegte Diskette muss dazu passen (sonst `EIO` beim Zugriff, bei der Wurzel die Wechselschleife von Abschnitt 4).  Einen Typ 0 gibt es nicht (ein Block mit 0 wird von `M8KBOOT` und `M8KCFG` abgewiesen).

| Typ | Diskette | Wurzel: Dateisystem bis / Swap | Kernel |
|---|---|---|---|
| 1 | 26x128 einseitig (Original-MUTOS-Disketten) | 250 / 250 + 244 | jeder (Original und `mutos-plus`) |
| 2 | 8x512 einseitig (608 Bloecke; z. B. `DISK-ROOT`) | 352 / 352 + 256 | jeder: als Wurzel (Einheit 2) patcht `M8KBOOT` beim Laden `swplo`/`nswap` des **Original-Kernels** auf 352/256 (K9.4); der `mutos-plus`-Kernel stellt sie selbst ein |
| 3 | WEGA 9x512 doppelseitig, 80 Zylinder, 720 KB (1440 Bloecke), nur in 5,25-Zoll-Laufwerken B:/C: (nicht im 8-Zoll-Laufwerk, Plan 58) | 1026 / 1026 + 414 | nur `mutos-plus`: Datendiskette Faehigkeit 1, Wurzel Faehigkeit 2 |

* **Kennzeichenkette des Kernels** (seit K9.3; ersetzt die Marken `M8KCFG1`/`M8KCFG2`): ein `mutos-plus`-Kernel traegt an der festen Adresse `023EH` seiner Datei (hinter der Vektortabelle) 24 Bytes `MUTOS-PLUS <Version> <Faehigkeit>`, NUL.  `M8KBOOT` liest sie aus dem ersten 4-KB-Stueck der Datei (keine Suche mehr).  **Faehigkeit 1:** Typ 3 an einer Datendiskette; **2:** dazu Typ 2 und 3 an der Wurzel (Swap nach Typ); **3:** dazu Empfang blockweise (Plan 65 L4); **4:** dazu Wurzel auf der Festplatte (Plan 51 P5).  Der heutige Plus-Kernel traegt `MUTOS-PLUS 1.0 4`.  Der Original-Kernel hat keine Kette (Faehigkeit 0): er kann Typ 1, Typ 2 an Datendisketten und (K9.4) Typ 2 an der Wurzel; Typ 3 irgendwo wird abgewiesen.  Fehlt die noetige Faehigkeit: `M8KBOOT: KERNEL CANNOT USE THIS FORMAT`, Rueckkehr nach `A>`.  **Zu neuer Kernel** (Ziffer ueber der hoechsten, die `M8KBOOT` kennt, jetzt 4) oder unbrauchbare Ziffer: `M8KBOOT: KERNEL TOO NEW`, Rueckkehr nach `A>`; Abhilfe: das `M8KBOOT.COM` verwenden, das zum Kernel gehoert, und neu konfigurieren.  Aeltere Plus-Kernel (Marken `M8KCFG1`/`M8KCFG2`, ohne Kette) zaehlen als Original-Kernel; sie sind neu zu bauen.
* **Typ 2 an der Wurzel mit dem Original-Kernel (K9.4):** der Lader prueft im Abbild, ob an `8884H`/`8888H` noch `swplo` = 250 und `nswap` = 244 stehen, und ersetzt sie nur dann durch 352/256 (die Datei auf der Diskette bleibt unveraendert).  Stehen dort andere Werte (fremder Kernel), bleibt der Kernel unberuehrt und die Wurzelpruefung (Abschnitt 4) rechnet mit 250.
* `uname` (Plan 54c K9.5, `mutos-plus/userspace/ergaenzung/uname`, Diskette `v7erg3`): als root `uname` -> `MUTOS-PLUS 1.0`, `uname -a` -> `MUTOS-PLUS 1.0 4`; das Programm liest die Kette ueber `/dev/kmem`.  Dieselbe Kette gibt der Kernel beim Start in der Zeile `mem = ...` aus (`mem = 196608 MUTOS-PLUS 1.0 4`).  Auf dem Original-Kernel: `uname: not a mutos-plus kernel`.
* **Typ 4 (GIDE)** gibt es nur an den Einheiten 4..7 und nur mit einem `mutos-plus`-Kernel ab Plan 51; ein aelterer Kernel meldet beim Oeffnen `ENXIO`.  MUTOS belegt das ganze CP/A-Laufwerk; es ist danach fuer CP/A unbrauchbar.  Anlegen: `mknod /dev/rk4 b 4 4`, `mknod /dev/rrk4 c 13 4`, `mkfs /dev/rk4 16000`.
* Typ 3 anlegen: `cpa.md` §10.5/§11 (Host: `k1520disktool create ... --fs wega_ds80_9x512 --blocks 1440`, Wurzel: `tools/disks/bau_wurzel_wega.py`, §13).  Typ 2 (8x512): `--fs mutos8k_ss77_8x512`.
* Diskettenwechsel im Betrieb: `umount`, Diskette wechseln, `mount` (§10.4, §10.6).  Eine gewechselte Diskette unter eingehaengtem Dateisystem ist ungeschuetzt.
* Eine falsche Geometrie (z. B. 8x512 in einer Typ-1-Einheit) wird seit K9.2 abgewiesen; vorher nahm "Format 0" beides an.

## 4. Pruefung der Wurzeldiskette (K8, `cpa.md` §14, Plan 54b)

* Vor dem Kernelstart liest `mutoscpa` Block 1 der Einheit 2.  Gueltig: lesbar, `2 <= s_isize < s_fsize`, `s_nfree <= 50`, `s_fsize <= 250` (Typ 1), `<= 352` (Typ 2) bzw. `<= 1026` (Typ 3).
* Sonst Grund, Aufforderung zum Diskettenwechsel, Taste, neue Pruefung.  Kein Weiter ohne gueltige Diskette, der U8001 bleibt im Reset.
* Danach Hinweis: Wurzeldiskette nicht entfernen, sonst zerstoert der Swap das Dateisystem einer anderen Diskette.
* Die Wurzeldiskette darf im Laufwerk der Bootdiskette liegen (Wechsel vor `r` bzw. auf Aufforderung beim Autostart).
* Zweite Sicherung im Kernel (`-DPLUSCFG`, `iinit`): `panic("root fs reaches into swap")`, wenn `s_fsize > swplo`, bevor etwas geschrieben wird.
* **Grenze:** feste Werte 250/352/1026 je Typ; die Wurzel `DISK-ROOT` (8x512, `s_fsize` 352) gehoert zu Typ 2 (mit beiden Kerneln, beim Original-Kernel durch den Patch des Laders); ein auf anderes `swplo` gepatchter Kernel wird nicht erkannt.

## 4a. Wurzel auf der Festplatte (Plan 51 P5)

1. Abbild bauen: `python3 -I tools/disks/bau_wurzel_platte.py` (Wurzel auf F:, `/usr2` auf G:).
2. In `M8KCFG`: `Unit 4 hard disk drive` = `F`, `Unit 5 hard disk drive` = `G`, `Root unit` = `4`.  CP/A und `M8KBOOT` starten bei diesem Abbild von Diskette; ohne Diskette: Abschnitt 4b.
3. Die Wurzelpruefung liest dann Einheit 4 (Dateisystem hoechstens 13 952 Bloecke, dahinter 2 048 Bloecke Swap); bei einem Fehler nennt sie Grund und Laufwerk (`Check drive F:, press a key.`).
   Die Aufforderung der Bedienmaske, die Wurzeldiskette in `rk2` einzulegen, erscheint trotzdem und ist ohne Bedeutung.
4. Disketten haengt man an `/mnt/rk0`..`/mnt/rk3` ein; fuer die vierte vorher `/etc/umount /dev/rk5` (hoechstens fuenf Dateisysteme).

## 4b. Start ohne Diskette (Plan 51 P6, Emulator mit Lade-ROM UL4)

1. Abbild bauen: `python3 -I tools/disks/bau_wurzel_platte.py --startfaehig --kernel DATEI`; `M8KBOOT` ist darin fertig eingestellt.
2. Starten: `python3 -I tools/plus/start_platte.py`.  Der Emulator schreibt in das Abbild; vor dem Beenden `sync`.
3. CP/A ruft `M8KBOOT WAIT` auf.  Ohne Taste kommt MUTOS bis `login:`, mit einer Taste `E>`.  Dort lassen sich mit `M8KCFG` die Einstellungen aendern (sie gelten auch fuer den naechsten Kaltstart) und MUTOS mit `M8KBOOT` starten.
4. Neuer Kernel: Abbild neu bauen (`--ueberschreiben`, **loescht die Daten der Platte**) oder nur `MUTOS.SYS` auf E: ersetzen.

## 4c. Kernel fuer die EM1024 (Plan 61)

1. Datentraeger mit beiden Kerneln bauen: `cpa_disk.py diskette ... --kernel K --kernel-em1024 K2` oder `bau_wurzel_platte.py --startfaehig --kernel K --kernel-em1024 K2`.
2. In `M8KCFG` bei `Kernel file name` **`MUTOS1M.SYS`** eintragen und speichern; zurueck mit `MUTOS.SYS`.  Der Lader waehlt nicht selbst.
3. `M8KBOOT`.  Der Kernel meldet `mem = 917504 ... EM1024`.
* `MUTOS1M.SYS` braucht die EM1024 **mit Mapper**.  Auf jeder anderen Karte haelt er mit `EM1024 kernel: no EM1024 with mapper, halt` an: neu starten und auf `MUTOS.SYS` umstellen.
* `MUTOS.SYS` laeuft auf beiden Karten, nutzt auf der EM1024 aber nur 256 KB.
* Emulator mit Platte: `start_platte.py --em em1024+mapper` (eigene Einstellungsdatei `<BILD>.em1024.yaml`).

## 5. Bekannte Grenzen (gesamt)

* Nichts an echter Hardware gemessen.
* Das 8-Zoll-Laufwerk kennt nur die Typen 1 und 2 (Plan 58; Typ 2 im 8-Zoll-Laufwerk nicht gemessen, nur Typ 1).  Formatieren unter MUTOS: Abschnitt 6.
* Kernelgroesse: `MUTOS.SYS` hoechstens 471 Records (`OVER 58 KB`); das eingebettete Abbild kann nur noch wenige Bytes wachsen (`cpa.md` §9).
* Emulatorprojekt (`a5120emu`): auf das neue `M8KBOOT.COM` noch nicht abgestimmt; `MUTOSIO.IMG` bleibt im Archiv (K7 offen).
* Weitere Typ-3-Grenzen: `cpa.md` §10.3, §12.3.

## 6. Disketten unter MUTOS formatieren (Plan 57, `format`)

Voraussetzung: `mutos-plus`-Kernel mit `rkioctl` (Kennzeichenkette `MUTOS-PLUS 1.0 2` aus der Fassung mit Formatier-`ioctl`), `mutoscpa` aus dem gleichen Stand (`M8KBOOT.COM` neu bauen) und das Programm `format` (Diskette `v7erg3`).  Alles *gemessen* nur im Emulator.

1. Der **Typ der Einheit** kommt aus `M8KCFG` (Abschnitt 2/3): `format` formatiert die Diskette im Laufwerk dieser MUTOS-Einheit in genau diesem Typ: Typ 1 = 77 Spuren je 26x128; Typ 2 = Spur 0 26x128 mit Etikett (`ERMAP`, `VOL1MUTOS`), Spuren 1..76 je 8x512; Typ 3 = WEGA, 80 Zylinder x 2 Seiten je 9x512.  Die Aufzeichnung (FM am 8-Zoll-Laufwerk, sonst MFM) folgt dem Laufwerk.  Die Einheit darf **nicht eingehaengt** und nicht die Wurzel sein (`ENXIO`; Wurzel = Einheit 2, auch Swap und Pipe).
2. `format [-y] [-b Bloecke] /dev/rrkN` (N = MUTOS-Einheit; nur der Eigentuemer des Geraets): ohne `-y` Rueckfrage, dann Fortschritt je Spur und ein Pruefleselauf (Typ 1/2: die ersten 494 Bloecke, Typ 3: alle 1440; Typ 2 voll mit `-b 608`); Fehler: Spurnummer und Grund.  Mehrere Zeilen Ausgabe auf dem Bildschirm kollidieren mit eingetippten Zeichen, wenn die Ausgabe nicht umgeleitet ist (`2>f`).
3. Danach `mkfs /dev/rrkN <Bloecke>` (Typ 1: 494, Typ 2: 608, Typ 3: 1440; die Wurzel behaelt ihre 250/352/1026-Grenze) und `mount /dev/rkN /mnt` ohne Neustart.  Das Dateisystem der formatierten Diskette liest auch das Original-MUTOS und der DiskTool des Emulators.
4. Dauer *gemessen* (Emulator): rund 1,7 Mio. Maschinentakte je Spur (0,7 s bei 2,4576 MHz, davon etwa zwei Umdrehungen; Index zu Index 0,42 Mio. Takte), 77 Spuren also rund 130 Mio. Takte (53 s Maschinenzeit); der Emulator rechnet dafuer 10-30 s Wanduhr; der Pruefleselauf dauert laenger (Typ 2 mit `-b 608` insgesamt rund 500 s Wanduhr).  Grenzen: kein Schutz gegen ein leeres Laufwerk (die Spur wartet auf den Index), Zeitverhalten auf echter Hardware unbekannt, nur der Pruefleselauf zeigt, ob eine Spur wirklich vor dem zweiten Index fertig wurde.
