# Plan 51: Festplatte (GIDE) fuer MUTOS

Stand 2026-12-22, auf `main` (frueher Zweig `plus-rtc-gide`); P1 (§3c), P2/P3 (§5), P4 (§6), P5 (§7) und P6 (§9) erledigt (§3c **berichtigt die Groesse auf 16 000 Bloecke**); kregress Stufe 3 gruen (`kregress.md`, letzter Abschnitt).  Hervorgegangen aus Plan 46 Teil B (auf `main` geloescht in `5738a8e`); setzt Plan 48 und Plan 49 voraus.  **Reihenfolge (2026-12-18):** nach Plan 50 (RTC), vor Plan 61 (EM1024).

## 1. Ausgangslage

* **GIDE im CP/A** (`k1520emu: doc/merkposten/gide_cpa.md`): Treiber fest im BIOS, Plattenformat nach Heiko Poppe, **8 Laufwerke zu je 8 MB** (bei der fertigen Emulator-Diskette mit 2 Floppys C: bis J:; bei der **4-Floppy-Variante von Plan 48 E: bis L:**, *gemessen* `mutos-plus/doc/cpa/c1_8_vier_floppy.md` §4; 256 MB Abbild,
  500 Spuren x 16 x 63 Sektoren); bootet mit Lade-ROM UL4 auch ohne Diskette von der Platte.  Unvertraeglich mit dem Kingstener-Format (`gidn`).
* **Emulator:** GIDE-Karte, ATA-Platte und RTC umgesetzt (`k1520emu: doc/design/50_gun_gide.md`, G2-G6); fertige formatierte Platte `k1520emu: disks/a5120_cpa_gide/`.
* Der fruehere Ansatz aus Plan 46 (Raw-Modus in `mutos_io` am Controller vorbei, weil UDOS keine Platte kennt) **entfaellt**: ueber das CP/A-BIOS ist jedes
  GIDE-Laufwerk wie eine Diskette ansprechbar (Plan 48 §3.1).
* 8 MB = 16 384 Bloecke zu 512 B: passt in die 16-Bit-Blocknummer von `mutos_io` und in die V7-Grenzen (abgeleitet).
* Kernel und Werkzeuge: Grenzen wie in Plan 49 §1 (Einheiten < 4, feste Groesse, Tabellen von `icheck`/`ncheck`/`dcheck`).

## 2. Ziel

MUTOS-Dateisysteme auf GIDE-Laufwerken: zuerst als zusaetzliche einhaengbare Dateisysteme, danach **Wurzel und Swap auf der Platte**, zuletzt (optional) Start ganz
ohne Diskette (CP/A bootet von der Platte, der Lader aus Plan 48 startet MUTOS von dort).

## 3. Entwurfsfragen (Empfehlung, Entscheidung in P1)

1. **Ein CP/A-Laufwerk = eine MUTOS-Einheit** (8 MB).  Groessere Dateisysteme ueber mehrere CP/A-Laufwerke sind nicht vorgesehen.
2. **Eigener Major** fuer die Platte (Diskettenweg bleibt unberuehrt) oder derselbe `rk` mit mehr Einheiten?  *Empfohlen:* derselbe `rk` mit Einheitentabelle aus
   Plan 49 B3 (Groesse je Einheit), weil der Weg in `mutos_io` gleich ist (BIOS-Laufwerk); Minor-Nummern fuer die Platteneinheiten festlegen.
3. **Belegung:** welche der 8 Laufwerke bekommt MUTOS, welche bleiben CP/A (das erste GIDE-Laufwerk -- **E:** bei der 4-Floppy-Variante, C: bei 2 Floppys -- traegt `@OS.COM` und die Werkzeuge, fuer den Plattenstart unverzichtbar).
   Ein von MUTOS belegtes Laufwerk ist fuer CP/A unbrauchbar (und umgekehrt).
4. **Swap:** eigene Einheit auf der Platte (`swapdev`, `swplo`, `nswap`), entlastet die Wurzel.
5. **Werkzeuge:** `icheck`, `ncheck`, `dcheck` sind fuer 16 384 Bloecke zu klein (gemessen fuer Disketten, Plan 49 §1); `fsck` stammt aus dem V7-Addendaband, ist zulaessig und vorhanden (Plan 56 A1, `mutos-plus/userspace/ergaenzung/fsck`; Entscheidung 2026-12-07, Text berichtigt 2026-12-18).
6. **Pufferzahl** `NBUF` und Speicher: messen, ob 20 Puffer bei Plattenbetrieb genuegen.

## 3a. Vorgaben des Projektinhabers (2026-12-17)

* **Viel auf der U880-Seite:** CP/A bringt GIDE- und RTC-Unterstuetzung mit; der Plattenzugriff laeuft ueber das BIOS in `mutoscpa`, die Kernelseite bleibt schlank
  (bestaetigt §1/§3.2: derselbe Weg wie bei den Disketten).
* **Die Platte bzw. eine Partition ist ein Blockgeraet** (mit Rohgeraet wie `rk`/`rrk`).
* **Mehrere Partitionen an den Kernel uebergeben** (zu pruefen): z. B. eine CP/A-Startpartition, `/`, Swap und `/usr` oder `/home` -- je Partition ein CP/A-Laufwerk
  (8 MB, §3.1) und eine MUTOS-Einheit.  Belegung und Minor-Plan in P1.
* Ziel der Folgeplaene: **EM1024 + RTC + GIDE**; der Speicher in Segment 0 (nach Plan 62 O2 und Plan 65 L1 rund 6,5 KB Reserve, *Schaetzung*) gilt als ausreichend.

## 3b. Entscheidungen des Projektinhabers (2026-12-18)

* **Geraet (§3.2):** derselbe `rk` mit mehr Einheiten (Disketten 0..3, Plattenpartitionen ab 4); die Tabelle von `M8KBOOT` bei EB80 (`mutos-plus/kernel/h/m8kc.h`) waechst von 4 auf 8 Eintraege (Platz in P1 pruefen).
* **Laufwerkstyp:** eine GIDE-Partition bekommt einen eigenen Typ wie die Disketten (`mu_fmt` 4 = GIDE 8 MB, 16 384 Bloecke); `M8KBOOT` traegt Typ und Blockzahl (`mu_blks`) ein, `mutoscpa` rechnet
  Bloecke in Sektoren des CP/A-Laufwerks um, der Kernel sieht nur die Blockzahl (`rkblks`).  Ein spaeterer GIDE-Treiber mit groesseren Partitionen bekommt einen neuen Typ, ohne Kernelaenderung,
  solange die Einheit <= 65 535 Bloecke hat (`mu_blks` 16 Bit, knapp 32 MB).
* **Zuordnung** MUTOS-Einheit -> CP/A-Laufwerk frei ueber `M8KCFG`, wie bei den Disketten.
* **Swap hinter dem Wurzeldateisystem** (kein eigenes Laufwerk), wie bei den Disketten ueber `swapcfg` nach dem Typ der Wurzel.  Groesse etwa **1 MB (2048 Bloecke)**: V7 lagert ganze
  Prozessabbilder aus, aber nur in ihrer tatsaechlichen Groesse (Daten + Stapel + u, gemeinsamer Text einmal), keine Seiten; die Disketten haben 244/256/414 Bloecke (122..207 KB).
  Typ-4-Wurzel damit *Vorschlag*: Dateisystem 14 336 Bloecke, `swplo` 14336, `nswap` 2048 (in P1 festlegen).

* **Belegung (2026-12-18):** `rk` mit 8 Einheiten -- 0..3 Disketten, 4..7 Plattenpartitionen.  **Erste Partition: `/` + Swap** (vollstaendiges System wie auf den Disketten,
  ~7 MB Dateisystem; Compiler, `nroff`, Bibliotheken bleiben an ihren V7-Pfaden `/lib`, `/usr/lib`, weil `cc`/`nroff` sie fest kennen).  **Zweite Partition: `/usr2`** (Zusatz- und eigene
  Programme, `/usr2/bin` im `PATH` ueber `.profile`), fest eingehaengt in `/etc/rc`.  Mindestens zwei weitere Partitionen frei nach Wunsch, von Hand eingehaengt (z. B. `/usr/src`,
  `/usr/doc`, `/mnt`).  Kein `/var` (V7: Spool und Protokolle unter `/usr`).
* **Vorbereitete Verzeichnisse** auf der Plattenwurzel: `/mnt/rk0` .. `/mnt/rk3` fuer die Disketten, `/usr2`, die Einhaengepunkte als leere Verzeichnisse.

* **Start (2026-12-18):** P6 (Start ohne Diskette) ist **Ziel**, nicht optional: der Emulator hat ein ROM, das direkt von der Platte startet -> Entwicklungssystem im Emulator ohne
  Diskettenwechsel (CP/A, `M8KBOOT`, Kernel auf der ersten GIDE-Partition; Wurzel = Einheit 4).  Reihenfolge P5 (Wurzel auf der Platte, Start noch von Diskette) -> P6.
  Der echte A5120.16 des Projektinhabers hat (noch) keine GIDE: fuer ihn wird zu Meilensteinen ein **Diskettensatz** erzeugt (wie heute, `tools/disks`).

## 3c. Ergebnis P1 (2026-12-22)

**Berichtigung der Groesse:** ein GIDE-Laufwerk hat **16 000 Bloecke** zu 512 B, nicht 16 384 (§1, §3.5, §3b, P4 oben sind insoweit ueberholt).  *Aus der BIOS-Quelle*
(`CPA_Workbench: src/gide_a5120/biosgipb.mac`, DPB): 500 Spuren zu 16 KB (SPT 128); erstes Laufwerk DSM 3E3H (996 x 8 KB) mit OFF 2 (Systemspuren), alle weiteren
DSM 3E7H (1 000 x 8 KB) mit OFF 0.  500 x 32 = 16 000 = 3E80H.  *Abgeleitet:*

* Alle Bloecke liegen unter 4000H: die Grenzen in `rkblks` (`<= 0x3FFF`) und `mutoscpa` (`bn >= 4000H`) genuegen, und die Formatierbloecke ab `RKFMT` (4000H) bleiben frei.
  `rkfmt` muss Einheiten >= 4 trotzdem ablehnen (eine Platte wird nicht spurweise formatiert).
* Spuren bis 499: `V_TRK` in `mutoscpa` ist 8 Bit breit und muss fuer Typ 4 auf 16 Bit wachsen (`SETTRK` nimmt beim GIDE-Laufwerk BC).
* Regel Block -> Satz fuer Typ 4: `L = 4*bn + k`, `SETTRK = L div 128`, `SETSEC = L mod 128` (0-basiert), kein Versatz (`c1_6_formate.md` §4).

**Einheiten und Minor-Nummern:**

| MUTOS | Major, Minor | Vorgabe CP/A (4 Floppys) | Typ | Zweck |
|-------|--------------|--------------------------|-----|-------|
| `rk0`..`rk3` | 4, 0..3 | A: bis D: | 1..3 | Disketten, unveraendert |
| -- | -- | **E:** | -- | bleibt CP/A: Systemspuren, `@OS.COM`, `M8KBOOT`, `MUTOS.SYS` (P6) |
| `rk4` | 4, 4 | F: | 4 | `/` und Swap |
| `rk5` | 4, 5 | G: | 4 | `/usr2` |
| `rk6`, `rk7` | 4, 6..7 | H:, I: | 4 | frei |

`rrk4`..`rrk7` mit denselben Minor-Nummern am Rohgeraet.  J: bis L: bleiben CP/A.  Die Zuordnung ist ueber `M8KCFG` aenderbar (bei der 3-Floppy-Fassung liegen alle GIDE-Buchstaben um eins tiefer).

**Wurzel auf Typ 4:** Dateisystem **13 952 Bloecke**, `swplo` 13952, `nswap` **2048** (Summe 16 000; ersetzt den Vorschlag 14 336 + 2 048).

**Tabelle `M8KC` (EB80):** 8 Eintraege = 40 B; Platz ist da (der Bereich EB80..EC00 ist 128 B gross, `speicher_seg0.md` §1, und `M8KBOOT` schreibt ihn schon ganz).  Version
bleibt 1, `mc_n` wird 8: ein aelterer Kernel begrenzt selbst auf Einheit < 4.  `mc_res`: Bit 0 = RTC benutzen (Plan 50); das hoehere Byte = Einheit der Wurzel, 0 = wie bisher (`rk2`).

## 4. Arbeitspakete

| AP | Inhalt | Abnahme |
|----|--------|---------|
| P1 | Entscheidungen §3, Minor-Plan, Laufwerksbelegung | Eintrag in diesem Plan |
| P2 | `mutos_io`: Einheiten -> GIDE-Laufwerke ueber das BIOS | Lesen/Schreiben aller Bloecke einer Platteneinheit (Muster) |
| P3 | Kernel: Einheiten und Groessen fuer die Platte, Geraeteknoten | `mkfs` auf der Platte, einhaengen, schreiben, nach Neustart lesen |
| P4 | Werkzeuge fuer 16 384 Bloecke: `fsck` auf voller Einheit pruefen; `icheck`, `dcheck`, `ncheck` anheben (Tabellengroessen; `ncheck` bleibt noetig, `fsck` nennt keine Namen); `df`, `mkfs`; `/etc/checklist` mit Plattenwurzel und `/usr2` (Plan 56 Frage 2) | Gast-Tests auf voller Platteneinheit, auch mit Schaeden (`clri`) fuer `fsck` |
| P5 | Wurzel und Swap auf der Platte, Bau einer Plattenwurzel (`tools/disks`) | Boot mit Plattenwurzel, Arbeitstests, Swap unter Last |
| P6 | Start ohne Diskette (Ziel, Emulator-ROM): CP/A von der Platte, Lader und Kernel auf E: (4-Floppy-Fassung) | Kaltstart nur mit Platte bis `login:` |

Alle Aenderungen in `mutos-plus/doc/abweichungen.md`.  Emulatorarbeiten (z. B. DiskTool fuer MUTOS-Dateisysteme in GIDE-Laufwerken) gehoeren nach `a5120emu`.

## 5. Ergebnis P2 und P3 (2026-12-22)

Alles *gemessen* im Emulator mit dem Kernel `plus-p3` (`speicher_seg0.md` §10d); an echter Hardware nichts.

* **P2 Abnahme:** alle 16 000 Bloecke von `/dev/rrk4` einzeln geschrieben und zurueckgelesen; Abgleich des Plattenabbilds ohne Abweichung (`test_plus_gide_platte.py::test_alle_bloecke`).
  Dauer in Emulatorzeit: Schreiben 1 104 s (rund 69 ms je Block), Lesen 1 029 s (rund 64 ms).
* **P3 Abnahme:** `mkfs` mit 16 000 Bloecken (rund 60 s, `isize` 5 120, `m/n` = 3 500), einhaengen, schreiben, Neustart mit demselben Abbild, lesen (`test_mkfs_und_neustart`).
* **Patch-Block:** Bytes 52..55 CP/A-Laufwerk, 56..59 Typ der Einheiten 4..7.  Fehlende Einheit in der Tabelle: Typ 0, Laufwerk FFH, 0 Bloecke.
* **Regression:** kregress Stufe 1 (26 Tests) und Stufe 2 (63 Tests) ohne Abweichung.  Stufe 3 gruen auf `plus-p5` (`kregress.md`, letzter Abschnitt).

**Offen, fuer die folgenden Pakete:**

* **Geraeteknoten** `rk4`..`rk7`/`rrk4`..`rrk7` liegen auf keiner Diskette, die Tests legen sie mit `mknod` an.  Die Tabelle in `tools/disks/wurzel_quellbaum.py` gilt auch fuer `mutos8000`; noetig ist ein Zusatz nur fuer plus (P5).
* **`NMOUNT` = 5:** Wurzel und drei Disketten belegen vier Plaetze, es bleibt einer fuer die Platte.  Mit Wurzel auf der Platte (P5) entspannt sich das, weil `/usr` und `/tmp` dort liegen.
* **Quelldisketten des Gastbaus** sind voll (449 von 450 Bloecken): vor der Kernelaenderung in P5 neu aufteilen.
* `M8KCFG` nimmt auch E: (OFF 2) an; `mutoscpa` weist erst den Zugriff ab.

## 6. Ergebnis P4 (2026-12-22)

*Gemessen* im Emulator (`plus-p3`, `/dev/rrk4`; `tests/test_plus_gide_werkzeuge.py`).  Gefuellte Einheit: 1 443 Verzeichnisse, 5 063 Inodes belegt (hoechster 5 102), Daten bis Block 15 999,
eine Datei mit doppelt indirekten Bloecken, 31 Bloecke frei.  Zeiten aus `date` im Gast, einschliesslich rund 25 s Startzeit der Hilfsbefehle.

| Werkzeug | leer | gefuellt | Ergebnis gefuellt |
|---|---|---|---|
| `icheck` | 115 s | 114 s | richtig |
| `dcheck` | 90 s | 133 s | richtig |
| `df` | 78 s | 68 s | richtig |
| `ncheck` (Original) | 103 s | Abbruch nach 82 s | **`out of core-- increase HSIZE`** |
| `ncheck` (plus, `HSIZE` 2503) | 104 s | 247 s | alle Namen, gleich der Liste des Hosts |
| `fsck -n` | 105 s | 202 s | richtig bis auf den Freizaehler (unten), keine Hilfsdatei (`-t`) noetig |

* **`ncheck`:** mehr als 2 502 Verzeichnisse gehen nicht (5 119 Eintraege zu 18 Bytes passen nicht in ein Segment).
* **`fsck -y` mit Schaeden:** geloeschter, noch benannter Inode, unbenannte Datei (nach `lost+found`), falsche Linkzahl, doppelter Block, beschaedigte Freiliste und falscher Freizaehler
  werden gefunden und behoben; der zweite Lauf ist sauber, unbeschaedigte Dateien sind unveraendert.  Dauer rund 200..220 s.
* **`/etc/checklist`** fuer Wurzel auf `rk4` und `/usr2` auf `rk5` (jede Zeile mit Zeilenende, sonst entfaellt die letzte, *aus der Quelle*):

  ```
  /dev/rk4
  /dev/rrk5
  ```

  Die Wurzel steht als **Blockgeraet**: `fsck` erkennt die eingehaengte Wurzel nur an der Geraetenummer von `/`; ueber `rrk4` koennte der naechste `sync` die Reparatur ueberschreiben (*aus der Quelle*).
  Der Weg "eingehaengte Wurzel" (`BOOT UNIX (NO SYNC!)`) ist **nicht getestet**, er gehoert zu P5.

**Offen, fuer P5:**

* **`mkfs` setzt `s_tfree` um eins zu hoch** (zaehlt die Endmarke der Freiliste mit; *gemessen*, Verhalten von V7): `fsck` meldet jedes frische Dateisystem mit `FREE BLK COUNT WRONG`.
* `mkfs GERAET GROESSE` legt kein `lost+found` an; der Bau der Plattenwurzel muss es mit leeren Eintraegen anlegen.
* *Aus der Quelle, nicht getestet:* `ncheck -s` schreibt ab etwa 100 Geraete- oder Set-UID-Dateien hinter `ilist`.

## 7. Ergebnis P5 (2026-12-22)

Alles *gemessen* im Emulator mit dem Kernel `plus-p5` (`speicher_seg0.md` §10e; `tests/test_plus_gide_wurzel.py`); an echter Hardware nichts.

* **Weg der Wurzeleinheit:** `M8KCFG` fragt `Root unit (2 = floppy, 4-7)`; Patch-Block Byte 60 (0 = Einheit 2, 4..7 = Platteneinheit, nur mit Typ);
  Tabelle `M8KC`: hoeheres Byte von `mc_res`; `mutoscpa`: `CFGTAB`+30.  `swapcfg` setzt dann `rootdev`, `swapdev` und `pipedev` auf diese Einheit, `swplo` 13952, `nswap` 2048.
* **Faehigkeit 4** (`MUTOS-PLUS 1.0 4`): Wurzel auf der Platte.  Ein Kernel darunter wird abgewiesen (`KERNEL CANNOT USE THIS FORMAT`), eine ungueltige Wurzeleinheit
  mit `PATCH BLOCK INVALID (REBUILD OR RECONFIGURE)`.
* **Abbild:** `python3 -I tools/disks/bau_wurzel_platte.py` schreibt `mutos-plus/disks/gebaut/cpa/wurzel_platte.img.gz` (nicht eingecheckt) in eine Kopie der GIDE-Platte des
  Emulators, E: bleibt CP/A.  Inhalt der Einheit 4 (F:): Disketten root, cmd, usr, nroff an ihren V7-Pfaden, V7-Ergaenzungen unter `/v7`, Geraeteknoten `rk0`..`rk7`/`rrk0`..`rrk7`,
  `/etc/rc` (leert `mtab`, haengt `/usr2` ein), `/etc/checklist` (§6), leere `/mnt/rk0`..`/mnt/rk3`, `lost+found`.  Belegt 2 360 Bloecke und 201 von 5 120 Inodes, frei 10 950 Bloecke.
  Einheit 5 (G:): leeres `/usr2`, 15 355 Bloecke frei.
* **Abnahme:** Start bis `login:` in 27,4 s Emulatorzeit, ohne Diskette in den MUTOS-Einheiten; `cc` eines kleinen Programms 21 s, `sort` von 4 000 Zeilen 97 s (Gastuhr); `make`, `nroff`, Pipes.
  Swap: 10 Kinder zu 30 000 B richtig, ihre Daten stehen im Abbild nur in den Bloecken 14065..14711.  Vier Disketten neben Wurzel und `/usr2` (`/usr2` dazu aushaengen, `NMOUNT` = 5).
  `fsck` der eingehaengten Wurzel endet mit `BOOT UNIX (NO SYNC!)`; nach dem Neustart ist sie sauber (schliesst die Luecke aus §6).
* **`mkfs` (plus):** zaehlt die Endmarke der Freiliste nicht mehr mit; `fsck` meldet frische Dateisysteme nicht mehr.
* **Regression:** kregress Stufe 1 (26 Tests) und 2 (63 Tests) ohne Abweichung, Selbstbau-Fixpunkt erreicht.  CP/A-Suite: 222 bestanden, 1 uebersprungen, 1 Fehler
  (`test_wurzel_format1`): die zusaetzliche Zeile der `M8KCFG`-Zusammenfassung schob `Unit 2 drive` aus dem 24-Zeilen-Bild; `Root unit` steht seither neben `Autostart`.
  Danach liefen nur die `M8KCFG`-Tests erneut (32 bestanden, 1 uebersprungen), die uebrige Suite nicht.

**Grenzen und Hinweise:**

* Wurzel auf den Einheiten 5..7 ist nur bis Lader und Tabelle geprueft, nicht bis `login:`.
* Die Bedienmaske verlangt auch bei Plattenwurzel die Wurzeldiskette in `rk2` (kein Platz fuer einen zweiten Text): die Zeile ist dann ohne Bedeutung.
* Von den geaenderten plus-Programmen liegen nur `date`, `ncheck`, `mkfs`, `fsck` auf der Platte; `sh`, `cc`, `dd`, `ed`, `libc` usw. sind die Originale.
* `nroff` braucht `-T1152`: `/usr/lib/term/tab37` fehlt schon auf der Originaldiskette.
* `fsck -n` auf der eingehaengten Wurzel meldet `FREE INODE COUNT WRONG`.
* CP/A haelt die Ausgabe nach einem vollen Bild bis zu einer Taste an; waehrend der Ausgabe getippte Zeichen koennen verloren gehen (mit Diskettenwurzel ebenso).

## 8. Grenztests auf Typ 4 (2026-12-22)

`tests/test_plus_gide_grenzen.py`, Gegenstueck zu `test_plus_cpa_k63.py`/`k64.py` der Datendisketten; *gemessen* im Emulator mit `plus-p5`.  Die fast vollen Dateisysteme schreibt der Host, der Gast macht das letzte Stueck.

* **Volle Einheit** (Daten und Wurzel): Schreiben bis `ENOSPC`, loeschen, neu fuellen; aeltere Dateien unveraendert, Pruefwerkzeuge sauber.  Volle Wurzel mit Swap unter Last: keine Dateidaten im Swapbereich.
* **Alle 5 120 Inodes belegt:** `creat`, `mkdir`, `mknod` enden mit `ENOSPC`, nach dem Loeschen geht es weiter.
* **`icheck -s`** repariert die beschaedigte Freiliste (teilweise und ganz volle Einheit).  Das Original-`icheck` laesst `s_tfree` dabei um eins zu hoch, wie auf den Disketten.

**Befund 1, behoben:** `bau_wurzel_platte.py` liess Inode 1 frei.  `mkfs` belegt ihn (`bflist`); der Kernel ueberspringt Nummern unter 2, findet einen freien Inode 1 aber immer wieder, und `ialloc()` lief endlos, sobald kein anderer Inode mehr frei war.
Der Bau belegt ihn jetzt wie `mkfs`, der Kernel ist unveraendert (`test_inode1_frei`).  **Vorher gebaute Plattenabbilder neu bauen.**

**Befund 2, bleibt (Verhalten von V7):** `wdir()` beachtet den Fehler von `writei()` nicht.  Braucht ein Verzeichnis auf einer vollen Platte einen neuen Block, scheitert das Anlegen richtig mit `ENOSPC`, der Inode bleibt aber ohne Namen belegt.
`fsck` behebt es; festgehalten als erwarteter Fehlschlag (`test_verzeichnis_voll`, `xfail`).

## 9. Ergebnis P6: Start ohne Diskette (2026-12-22)

Alles *gemessen* im Emulator (Lade-ROM UL4, GIDE an D0H, Kernel `plus-p5`; `tests/test_plus_gide_start.py`); an echter Hardware nichts.

* **Bau:** `python3 -I tools/disks/bau_wurzel_platte.py --startfaehig --kernel DATEI` -> `mutos-plus/disks/gebaut/cpa/wurzel_start.img.gz` (nicht eingecheckt, reproduzierbar).
  E: traegt zusaetzlich `@OS.COM`, `M8KBOOT.COM` (Einheit 4 = F:, 5 = G:, Wurzel 4, Autostart), `M8KCFG.COM`, `MUTOS.SYS`; die Systemspuren schreibt `SYSWRCPA` im Gast.
* **Start:** `python3 -I tools/plus/start_platte.py`.  Der Emulator **schreibt in das Abbild**; seine Einstellungen liegen daneben in `<Abbild>.yaml`, die eigene Emulatorkonfiguration bleibt unberuehrt.
* **Ablauf:** CP/A (Variante `vier-m8k` in `tools/plus/cpa_system.py`) ruft beim Kaltstart `M8KBOOT WAIT` auf: 5 s Countdown, dann Start bis `login:`; eine beliebige Taste fuehrt nach `E>`.  Nach einem Warmstart kommt kein zweiter Countdown.
* **Zeiten ab Einschalten (Maschinenzeit):** Countdown nach rund 12,9 s, `login:` nach rund 22 s; der Countdown dauert 5,09 s.
* **Lage des Wartecodes:** vor dem Abbild ist kein Platz, er liegt hinter dem eingebetteten `mutoscpa` (Marke `M8KWAIT1`, `.PHASE` am Ende von `m8kboot.mac`); `build.py` setzt ihn dorthin und `--check` prueft ihn.
  Er laeuft vor dem ersten Datei- und EM-Zugriff.  Tastenabfrage mit BDOS 11: Funktion 6 sieht eine Taste nicht, die CP/A schon gepuffert hat (*Angabe aus der Umsetzung*).
* **Diskette in A: ohne System:** das ROM geht zur Platte weiter, MUTOS startet.  Eine nach dem Start eingelegte Diskette laesst sich als `rk0` einhaengen.

**Nicht getestet:** Tastendruck in der Oberflaeche des Emulators, startfaehige CP/A-Diskette in A:, RESET (CP/A sollte den Befehl dann erneut ausfuehren, *Annahme*), Ladefehler waehrend des Kaltstartbefehls.

**Pruefung vor dem Commit:** Start 11, Grenzen 8 und 1 erwarteter Fehlschlag, Wurzel 11, Lader und Version 28 bestanden; Host-Tests plus 641, `mutos8000` 262 bestanden; CP/A-Suite `kurz` 224 bestanden, 1 uebersprungen.  Kernel unveraendert, daher kein neuer kregress-Lauf.
