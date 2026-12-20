# Optimierter Kernelbau (Plan 62): Messungen

## §1 Groessenbestand und Kandidaten (AP O0, 2026-12-12)

Alles *gemessen* auf dem Host, soweit nicht anders gekennzeichnet.

### 1.1 Grundlage und Wiederholung

* **Kernelkorpus** `tests/data/hostc2/kernel_plus.tar.gz` (41 KB): c1-Ausgabe (`cc -S`) aller 30 C-Module des Plus-Kernels mit den `-D`-Schaltern aus
  `mk1`/`Makefile`, ein Gastlauf (486 s), Quellstand in `ORIGIN`, Schalter in `FLAGS`.  Neu erzeugen: `tools/plus/kopt_korpus.py`.
* **Zaehlwerkzeug** `tools/plus/kopt_zaehlen.py` (Host-c2 + Laengenmodell; `--funktionen`, `--stellen KANDIDAT`); Tests `tests/test_plus_kopt.py`.
* **Pruefung gegen den gebauten Kernel** (`--binaer mutos-plus/disks/gebaut/mutos_1216.plus-f5`): alle 230 `call csv` liegen an der berechneten Adresse, Text + Daten
  36 824 B wie gemessen (35 036 + 1 788), dahinter nur Nullen bis 36 864.
* **Eine Abweichung Host-c2 / Gast-c2:** der `djnz`-Entscheid haengt am Haldeninhalt (Fehler F6, auch ohne die Behebung am Host nicht nachbildbar).
  Drei Schleifen (`bio` L83, `rdwri` L49, `subr` L47) haben im Gast `dec; jr ne`, der Host schreibt `djnz` (6 B); das Werkzeug stellt sie nach
  (`GAST_OHNE_DJNZ`, gemessen am Kernel).

### 1.2 Bestand je Modul (Byte, wie heute gebaut)

| Modul | Text | Daten | Modul | Text | Daten |
|---|---|---|---|---|---|
| `tty2` | 4314 | 196 | `subr` | 996 | 24 |
| `sys1` | 2708 | 12 | `rdwri` | 992 | 0 |
| `bio` | 2392 | 30 | `tty` | 888 | 0 |
| `slp` | 2086 | 52 | `pipe` | 842 | 0 |
| `dev0` | 1946 | 78 | `fio` | 796 | 10 |
| `low` (Asm) | 1676 | 12 | `nami` | 794 | 0 |
| `iget` | 1538 | 52 | `trap` | 704 | 278 |
| `sig` | 1512 | 44 | `main` | 558 | 32 |
| `rk` | 1478 | 0 | `clock` | 522 | 0 |
| `alloc` | 1450 | 64 | `machdep` | 434 | 14 |
| `sys4` | 1438 | 0 | `prf` | 432 | 66 |
| `lp` | 1418 | 0 | `text` | 424 | 18 |
| `sys2` | 1146 | 0 | `malloc` | 342 | 14 |
| `sys3` | 1100 | 0 | `ureg` | 102 | 0 |
| `conf` | 0 | 352 | `sysent` | 0 | 256 |
| `daten` | 0 | 184 | `shim` (Asm) | 8 | 0 |

**Summe Text 35 036, Daten 1 788, BSS 16 780** (vollstaendig in `bss.s`, keine statische BSS in Modulen).

* Groesste Funktionen: `ttyinpu` 916, `getxfil` 812, `exece` 778, `namei` 768, `ttiocco` 742, `trap` 688, `bmap` 616, `newproc` 596, `fdintr` 590,
  `fdstart` 574 (234 C-Funktionen, die 15 groessten zusammen 9 560 B).
* BSS: Puffer 20 x 512 (`_buffers` + `LB1E0` + `LB7FE` = 10 240), `_inode` 3 700, `cfree` liegt ausserhalb; `_buf` 480, `_file` 400, `_ttyt` 240,
  `_cf_a464` 180, `_conlog` 128, `_slpque` 128.
* Daten: `conf` 352 + `sysent` 256 (Tabellen), `trap` 278, `tty2` 196, `daten` 184 (davon **`fdpad` 140 B ohne Zweck**).
* Texte: 45 Zeichenketten, 676 B; Dubletten 15 B, keine teilbaren Suffixe.
* Ausrichtungsluecken: 8 B (je 1 B am Datenende von acht Modulen); keine ungeraden BSS-Felder.
* Felder mit unklarem Zweck: `_cf_a464` (180 B, nur ueber die Tabelle in `conf.c:89` adressiert), `_conlog` (128 B, Konsolenprotokoll in `tty.c`).
  `bufcount[NBUF]` aus Plan 62 §3.1 **ist nicht im Kernel** (`io_info` steht unter `#ifdef DISKMON`).
* Strukturfelder (Fuellbytes in `proc`, `inode` ...) sind nicht untersucht.

### 1.3 Rangliste der Kandidaten

Gezaehlt auf der c2-Ausgabe, mit `dev0` durch c2 (heute ohne `-O`, eigener Posten).  "Byte" = Textersparnis, jeder Posten fuer sich.

| Rang | Kandidat | Zahl | Byte | Studie | Risiko / Bedingung |
|---|---|---|---|---|---|
| 1 | `dev0` mit `-O` bauen (nur Makefile/`mk1`) | 1 Modul | **330** | -- | c2 entfernt wiederholte Befehle: Gerätezugriffe im Diff pruefen |
| 2 | Quelle: leere/minimale Funktionen und ihre Aufrufe (O2) | 12 Fkt., 18 Aufrufe | **216** | ~250-300 | keins; Aufrufe ohne Argumentauswertung gerechnet (Untergrenze) |
| 3 | Quelle: `fdpad` | 1 | **140** | 140 | keins (nur Waechter der F8-Lage) |
| 4 | A2 + A3 totes `inc r15` (vor `cret`, nach `panic`) | 193 | **386** | 336 | gering |
| 5 | A4 gemeinsames `jp cret` (nur `s`) | 158 | **316** | 270 | gering; +6 Takte |
| 6 | B2 `calr` im Modul | 194 | **388** | 380 | `as`-Probe noetig |
| 7 | B1 Blatt ohne Rahmen (r4..r7), ohne die Stummel aus Rang 2 | 34 | **204** | 145-190 | mittel; -113 Takte je Aufruf |
| 8 | A5 Bittest + A6 Zeichentest | 45 + 17 | **270** | 414 | Lebendigkeitspruefung Pflicht |
| 9 | A8 Stapelbereinigung zusammenlegen | 43 | **86** | 104 | erst nach Messung des Kernelstapels |
| -- | A1 `jp` -> `jr` | 3 | 6 | 176 | **entfaellt** |
| -- | A7 Sprung auf Sprung | 0 | 0 | ~26 | **entfaellt** |
| -- | B2 modulueber. (Linker) | 90 | 180 | 246 | nicht lohnend (neue Relokation) |

Ueberschneidung: 30 der A4-Stellen liegen in Blattfunktionen (B1 macht daraus `ret`), also gemeinsam 60 B weniger.
Summe Rang 1-8 nach Abzug: **rund 2,2 KB** (Text + Daten heute 36,8 KB, ~6 %), davon Quelle/Bauweise (Rang 1-3) ~0,7 KB.

### 1.4 Abweichungen von der Studie (`kopt_studie.md`)

Die Studie zaehlte am Original bzw. an der Rueckuebersetzung des Plus-Kernels (88 % erreicht).

* **A1 (88 -> 3):** die uebrigen `jp` stehen fast alle in `dev0`, das **ohne `-O`** gebaut wird (97 der 99 kuerzbaren im Zustand wie gebaut).  Der
  ausgelieferte c2 kuerzt also praktisch vollstaendig; eine Regel lohnt nicht.  Dasselbe gilt fuer A7 (alle 12 Ketten in `dev0`).
* **A5 (57/258 -> 45/202):** die Studie zaehlte alle Muster (45 + 12 = 57); bei den 12 ist das Register noch lebend oder nicht beweisbar tot
  (auch `cret`, weil `r2` der Rueckgabewert sein kann).
* **A6 (39/156 -> 17/68):** bei 23 Stellen lebt das Register.  Typisch: c2 hat im Folgevergleich das zweite `xorb rh2,rh2` schon entfernt und
  verlaesst sich auf `rh2 = 0` (z. B. `clock`, `fdintr`) -- eine Regel ohne Lebendigkeitspruefung waere **falsch**.
* **A2/A3/A4 (mehr):** die Studie erreichte nur 88 % des Codes.
* **B1 (24-31 -> 39-44):** ebenso; ausserdem zaehlen leere Funktionen als Blatt (10 davon gehen besser an der Quelle weg).
* **B2 modulueber.:** 284 Aufrufe insgesamt in Reichweite (Studie 278).
* **Stummel:** 10 leere + 2 minimale Funktionen ohne genommene Adresse (`nulldev`, `nullsys`, `nodev` stehen in Tabellen und bleiben).

### 1.5 Empfehlung

1. **Ohne Compilerarbeit zuerst** (O2): `dev0` mit `-O` (330 B), `fdpad` (140 B), Stummel (~220 B).  Zusammen ~0,7 KB.
2. **c2-Regeln** in dieser Reihenfolge (O4): totes `inc r15` (A2/A3) -> gemeinsames `jp cret` (A4) -> `calr` modulintern (B2, nach `as`-Probe)
   -> Bit-/Zeichentest (A5/A6, eine Lebendigkeitsanalyse) -> Blattfunktionen (B1, auch fuer Profil `p`).  A8 zuletzt, nach der Stapelmessung.
   A1 und A7 streichen.
3. **c0/c1 (§3.4, O7) ist nicht noetig:** alle Posten liegen in c2, Quelle oder Makefile; der einzige groessere Rest (Aufrufsequenz) ist mit den
   Registerargumenten verworfen (Plan 62 §9).
4. *Zu pruefen (Annahme):* `dev0` ist der Rohfloppy-Treiber; ob der Plus-Kernel ihn unter `mutoscpa` braucht, ist offen (`abweichungen.md` F4 nennt
   schon `fdioctl` "ohne Gegenstelle").  Ganz entfernt waeren es ~1,6 KB Text (mit `-O`) -- eine Entscheidung des Projektinhabers, unter dem
   UDOS-Start mit `mutos_io` wird der Treiber vermutlich gebraucht.

*Nachtrag 2026-12-16 (Plan 62 O2):* Rang 1 (`dev0` mit `-O`) und Rang 2 (Stummel, mit den toten Textpfaden darum 714 statt 216 B) sind umgesetzt, dazu zwei weitere Posten (`newproc`, `lpsgtty`): §3.
Die Zahlen dieses Abschnitts sind der Stand davor (Referenz `plus-u3`); die neu gezaehlte Tabelle steht in §3.6.

## §2 Laufzeitprofil (AP O1, 2026-12-15)

Alles *gemessen*, soweit nicht als *Annahme* gekennzeichnet.  Gemessen wird am Plus-Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-f5` (36 864 B, sha256 `b56361b4...94a7`;
derselbe wie in §1; der Selbstbau unten liefert ihn bitgleich zurueck).

### 2.1 Verfahren

* **Der Emulator zaehlt echt.** `k1520dbg` hat im U8001-Kontext `cover on|off|report FILE` (`../a5120emu/tools/k1520dbg.cpp:3772`): je ausgefuehrtem Befehl ein Zaehler,
  Zeilen `SS:OOOO S|N Zaehler` (S = Systembetrieb, N = Normalbetrieb).  Die vorhandenen Abdeckungslaeufe (`mutos8000/kernel/abdeckung/`, `tools/kernel/lauf.py`) werten davon nur die
  Menge der Adressen aus; hier werden die Zaehler summiert.  Keine Emulatoraenderung noetig, kein Abtasten (Sampling) noetig.
  **Zaehleinheit sind Befehle, nicht Takte** (`cover` kennt keine Takte); Zeitanteile koennen davon abweichen (*Annahme*, siehe 2.5).
* **Werkzeug** `tools/plus/kopt_profil.py` (Tests `tests/test_plus_kopt_profil.py`): baut die Funktionskarte des Kernels aus dem Laengenmodell von `kopt_zaehlen.py`
  (265 Symbole: alle C-Funktionen; in `low`/`shim` jede Marke, die kein reines `Lxxxx`-Sprungziel ist; die Vektortabelle ab 0000 heisst `_vectors`; geprueft gegen die 230 `call csv`
  der Binaerdatei) und ordnet jede Befehlsadresse (Segment 0, S, unter dem Textende 35 036) der Funktion zu, deren Start am naechsten darunter liegt.
  Die Last laeuft unveraendert ueber die vorhandenen Skriptbauer (`cpa_lauf`/`gastlauf`); das Werkzeug umhuellt nur `gastlauf.skript` im eigenen Prozess:
  `cpu u8000; cover on; cpu zve1` hinter der Anmeldung (`keys root`), am Ende `cpu u8000; cover off; cover report DATEI`.  **Gezaehlt wird also ab der Anmeldung, nicht der Boot.**
* **Lasten** (Plan 61 M1 gibt es noch nicht, Plan 62 §5):
  * **Stufe 1** des Plan 60 (Job `s1`, ein Boot, alle Tests der Stufe 1): `python3 -I tools/plus/kopt_profil.py lauf --last s1 --kernel mutos-plus/disks/gebaut/mutos_1216.plus-f5 --arbeit DIR` (253 s Wanduhr).
  * **Kernel-Selbstbau** im Gast (`gastbau.bauen`, vmake, alle 30 Module `cc -O`, `as`, `lk`) unter dem Plus-Kernel: `... lauf --last bau ...` (1084 s Wanduhr);
    der gebaute `mutos_1216` ist bitgleich mit dem Messkernel (sha256 oben).
  * Auswertung: `python3 -I tools/plus/kopt_profil.py auswerten cover_s1.txt --binaer mutos-plus/disks/gebaut/mutos_1216.plus-f5 [--alle]`.
    Volle Listen beider Laeufe (alle getroffenen Funktionen): `tests/data/kopt_profil/profil_s1.txt`, `profil_bau.txt` (Rohberichte, je 0,4 MB, nicht eingecheckt).

### 2.2 Umfang der Last

| Last | Befehle im Kerneltext (S) | Befehle im Anwenderbetrieb (N) | Kernelanteil | getroffene Funktionen |
|---|---|---|---|---|
| Stufe 1 | 54 375 547 | 20 672 720 | 72,5 % | 199 von 265 |
| Selbstbau | 132 437 988 | 582 118 082 | 18,5 % | 171 von 265 |

Der Selbstbau ist eine Anwenderlast (Compiler); der Kernel nimmt dort 18,5 % der Befehle.  Stufe 1 ist eine Testlast (viele kurze Prozesse, `mmread`-Tests), sie ist kernellastiger als
Alltagsbetrieb (*Annahme*).  Die Rangfolge ist trotzdem in beiden Lasten fast gleich (2.3).

### 2.3 Rangliste der 20 heissesten Funktionen

Anteil = Befehle der Funktion / alle Befehle im Kerneltext der jeweiligen Last.  Sortiert nach dem Mittel beider Anteile (beide Lasten zaehlen gleich viel; Summe der Zaehler waere vom Selbstbau beherrscht).

| Rang | Funktion | Modul | Byte | Stufe 1 | Selbstbau | Mittel |
|---|---|---|---|---|---|---|
| 1 | `_trapent` | low | 234 | 9,54 % | 11,92 % | 10,73 % |
| 2 | `_bcopy` | subr | 38 | 9,99 % | 7,19 % | 8,59 % |
| 3 | `_spl1` (*) | low | 26 | 7,14 % | 7,96 % | 7,55 % |
| 4 | `_clock` | clock | 522 | 5,40 % | 7,42 % | 6,41 % |
| 5 | `csv` | low | 14 | 6,15 % | 6,52 % | 6,34 % |
| 6 | `cret` | low | 14 | 5,12 % | 5,44 % | 5,28 % |
| 7 | `_spl0` (*) | low | 26 | 4,10 % | 4,29 % | 4,20 % |
| 8 | `_getblk` | bio | 268 | 3,11 % | 4,81 % | 3,96 % |
| 9 | `_swtch` | slp | 254 | 3,98 % | 3,89 % | 3,94 % |
| 10 | `_namei` | nami | 768 | 4,00 % | 2,79 % | 3,39 % |
| 11 | `_splx` | low | 12 | 2,55 % | 3,03 % | 2,79 % |
| 12 | `_trap` | trap | 688 | 2,36 % | 1,61 % | 1,98 % |
| 13 | `_clrbuf` | bio | 40 | 1,51 % | 2,09 % | 1,80 % |
| 14 | `_iget` | iget | 328 | 1,99 % | 1,41 % | 1,70 % |
| 15 | `_suword` | low | 66 | 2,06 % | 1,10 % | 1,58 % |
| 16 | `_passc` | subr | 94 | 1,90 % | 1,05 % | 1,48 % |
| 17 | `_idle` | low | 14 | 1,29 % | 1,41 % | 1,35 % |
| 18 | `_mapstar` | bio | 84 | 1,10 % | 1,58 % | 1,34 % |
| 19 | `_fuword` | low | 46 | 1,75 % | 0,63 % | 1,19 % |
| 20 | `_readi` | rdwri | 412 | 1,10 % | 1,25 % | 1,18 % |

Die 20 zusammen: 77,3 % (Stufe 1) bzw. 78,9 % (Selbstbau; dort andere Zusammensetzung: `_incore` 1,31 %, `_rdwr`/`_iomove` statt `_fuword`/`_suword`).  90 % aller Kernelbefehle liegen in
38 (Stufe 1) bzw. 35 (Selbstbau) Funktionen.

(*) **Zuordnung der `spl`-Familie:** `_spl4..7` springen in den Rumpf hinter `_spl1` (`low.s`: `_spl1: ldk r1,#1` und dann das gemeinsame `L049A`), `_spl0` hat einen eigenen.  Die Befehle
des gemeinsamen Rumpfes (8 je Aufruf) stehen deshalb bei `_spl1`, obwohl `_spl1` selbst nur 2 098 (Stufe 1) bzw. 6 657 Mal gerufen wird.  Zusammen `_spl*` (0,1,4..7, ohne `_splx`):
Stufe 1 14,7 %, Selbstbau 16,2 % (einschl. `_splx`: je 2,5 bis 3 % mehr, die Summe liegt also bei rund 17 bis 19 %).

### 2.4 Aufrufhaeufigkeit `csv` / `cret`

Gezaehlt als Ausfuehrungen des ersten Befehls der Marke (`csv` von `call csv`, `cret` von `jp cret`).

| Last | `csv` | `cret` | Befehle je Aufruf | Anteil an allen Kernelbefehlen |
|---|---|---|---|---|
| Stufe 1 | 557 096 | 556 890 | 6,0 / 5,0 | 6,15 % + 5,12 % = **11,3 %** |
| Selbstbau | 1 440 012 | 1 439 803 | 6,0 / 5,0 | 6,52 % + 5,44 % = **12,0 %** |

`csv`/`cret` verbrauchen also rund **jeden neunten Kernelbefehl**; je Kernelfunktionsaufruf 11 Befehle Rahmen.  Je `_clock`-Tick (99 852 in Stufe 1, 323 772 im Selbstbau) kommen 5,6 bzw. 4,4 `csv`-Aufrufe.  Befehle sind keine Takte: `csv` rettet r8..r14 mit einem `ldm` und `cret` stellt sie wieder her, ihr Zeitanteil ist wahrscheinlich hoeher als der Befehlsanteil (*Annahme*, nicht gemessen).

### 2.5 Befund und Abweichungen von den Annahmen des Plans (Plan 62 §3.3)

1. **Trapeintritt, `clock`, Prioritaetsstufen** sind die Spitze, wie vermutet: `_trapent` + `_trap` 11,9 % / 13,5 %, `_clock` 5,4 % / 7,4 %, `spl`-Familie rund 17 bis 19 %.
   `_clock` laeuft 99 852 Mal in 253 s Wanduhr: knapp 30 Befehle je Tick, das ist der Takt der Uhr, nicht Arbeit.
2. **`resume` ist kein Hotspot** (0,33 % bzw. 0,57 %; 8 972 / 37 481 Aufrufe), anders als §3.3 erwartet (Annahme "kopiert je Prozesswechsel 2 KB"): das Kopieren geschieht in `_copyseg` (0,83 % / 0,51 %) und
   `_bcopy`.  *Offen (Annahme):* ob `copyseg` Blockbefehle nutzt; dann waere der Zeitanteil deutlich hoeher als der Befehlsanteil.
3. **`_bcopy` ist die zweitheisseste Funktion** (10 % / 7,2 %): 36 000 bzw. 62 929 Aufrufe zu je rund 151 Befehlen (Blockkopie in der Schleife).  Es ist die erwartete Blockkopie; eine Neufassung mit Blockbefehl
   (`ldir`-Entsprechung der Z8001) waere der groesste Einzelgewinn an Befehlen (*Annahme*: Takte je Wort pruefen).
4. **`copyin`/`copyout`/`iomove`** liegen niedrig (`copyin` 0,01 %, `copyout` 0,14 % / 0,38 %, `iomove` 0,75 % / 1,48 %); die tty-Funktionen (`ttyinpu`, `ttyoutp`, `ttread`) unter 0,25 %: unter der Last sind
   sie keine Kandidaten (die Last tippt wenig; ein Terminal-Lastprofil fehlt, das ist Plan 61 M1).
5. **`getblk`** (3,1 % / 4,8 %, plus `_incore` 1,3 % im Selbstbau, `_clrbuf` 1,5 % / 2,1 %) bestaetigt die Vermutung "lineare Suche" als echten Kandidaten.
6. **Idle:** `_idle` (1,3 %) zaehlt nur Befehle; die Zeit im `halt` ist unsichtbar.  Wartezeit des Gastes geht damit nicht in die Anteile ein.
7. **Grenzen:** zwei Lasten, beide ohne Terminalverkehr und ohne Plattentreiber der U880-Seite im Blick (nur U8001 gezaehlt); Befehlsanteile, keine Takte; die Karte ordnet gemeinsame Rumpfe (spl) der vorderen Marke zu.
   Wanduhrzeit der zaehlenden Laeufe: Stufe 1 253 s (Plan 60: "~3 Min."), Selbstbau 1084 s (`gastbau.md`: 852 s ohne Zaehler) -- `cover` kostet also bis rund ein Viertel.

**Nachtrag 2026-12-16 (Plan 64 U2):** der Kernel hat mit dem Gleitkomma-Emulator (`fpemu.s`, Haken in `trap.c` mit `-DPLUSCFG`) ein Modul und einen Haken mehr.  Der Korpus (`tests/data/hostc2/kernel_plus.tar.gz`) wurde neu
erzeugt (`kopt_korpus.py`, 30 Module, Gast 533 s), Referenzkernel der Tests ist seit Plan 64 U3 `mutos-plus/disks/gebaut/mutos_1216.plus-u3` (38 912 B, Text + Daten 38 688 B = 9720H, sha256 `54d3dfc0...0088`, nicht eingecheckt; bei U2 war es `plus-u2`, 37 722 B):
das Laengenmodell trifft wieder alle 230 `call csv`.  Die Zahlen oben (36 864 B, `plus-f5`) sind der Stand davor.

## §3 Quelleinsparungen (AP O2, 2026-12-16)

Alles *gemessen*, soweit nicht anders gekennzeichnet.  Bezug: Referenzkernel `mutos-plus/disks/gebaut/mutos_1216.plus-u3` (Text + Daten 38 688 B = 9720H, BSS-Ende D8AC, Reserve 3 210 B).
Ergebnis: Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-o2` (37 888 B, sha256 `978b421c...c34f`, nicht eingecheckt), **Text + Daten 37 472 B = 9260H, BSS 9260..D3EC, Reserve bis E536
4 426 B** (**-1 216 B**).  Jeder Schritt wurde einzeln im Gast gebaut (`gastbau.py bauen`, je ein Quellstand unter `work/o2/s*`, Logs `work/o2/b*.log`):

| Stand | Text + Daten | Ersparnis | Log |
|---|---|---|---|
| `plus-u3` (Bezug) | 38 688 B | -- | `mutos-plus/doc/speicher_seg0.md` §8 |
| A: `dev0` mit `-O` | 38 358 B (95D6) | **330 B** | `work/o2/bA.log` |
| B: A + Stummel und tote Textpfade + `overlay` in `getxfile` | 37 644 B (930C) | **714 B** | `work/o2/bAB.log` |
| D: B + doppelte u-Kopie in `newproc` | 37 588 B (92D4) | **56 B** | `work/o2/bABD.log` |
| L: D + `lpsgtty` | 37 472 B (9260) | **116 B** | `work/o2/bF.log` |

Das Laengenmodell von `kopt_zaehlen.py` (neuer Korpus, 30 Module, Gast 533 s) trifft den Kernel auf das Byte (37 472) und alle 218 `call csv`.  Alle Aenderungen stehen unter
`-DPLUSCFG` (neu auch in `fio sig lp sys4 text ureg` in `mk1`/`Makefile`); ohne den Schalter ist der Quelltext unveraendert (Vorverarbeitung mit `gcc -E -P` vor/nach der
Aenderung fuer alle 12 geaenderten Dateien ohne Leerzeilen gleich; der Rundlauf des Originalbaus bleibt damit bytegleich).

### 3.1 A: `dev0` mit `-O` (330 B)

`mutos-plus/kernel/asm/mk1`: `cc -O -DPLUSCFG` statt `cc -DPLUSCFG` (der Originalkernel baute `dev0` ohne `-O`, der Rundlauf `OHNE_O=1` bleibt).  `dev0.o` 2 024 -> 1 694 B (Modell, Korpus).
**Pruefung der Geraetezugriffe** (Host-c2 auf der c1-Ausgabe, `tests/test_plus_o2.py::test_dev0_postfachzugriffe_mit_und_ohne_O`):
`dev0` kennt keine Ein-/Ausgabebefehle und keine festen Adressen; es spricht den U880 nur ueber das Postfach `fdmbx` (`struct rkmbx`, Zeiger `mp`) an, der Anstoss ist der
Aufruf `mapalloc(mp, 6)` in `fdstart`.  Es gibt **keine Warteschleife auf ein Postfachfeld** (Warten nur ueber `sleep`/`iowait` auf Pufferflaggen, Kernelspeicher).  Befund im Unterschied
der c2-Ausgaben mit/ohne `-O`:
* `fdopen`, `fdintr`: die Folge aller Zugriffe ueber den Postfachzeiger (Laden und Speichern, Offsets, Reihenfolge) ist **identisch**; c2 entfernt dort nur Wiederholungen von Registerladungen (`xorb rh2,rh2`) und kuerzt Spruenge.
* `fdstart`: alle Ladevorgaenge identisch; von den Speicherungen nach `mb_cnt` (+8) entfallen nur Wiederholungen, weil c2 die Enden der beiden Seek-Pfade zusammenlegt (`L9002`): **jeder Pfad schreibt `mb_cnt` genau einmal**.
  Die Anstossfolge am Ende ist unveraendert und zuletzt: `mb_cmd = 6`, `mb_unit`, `mb_dir`, `mb_stat = 0`, dann `push 6; push mp; call mapalloc; inc SP,#4`.
* `fdadj` liest das Register des Aufrufers (`mp` ist nicht zugewiesen, Kommentar in `dev0.c`): c2 aendert die Registerzuteilung nicht (c1), beide Fassungen lesen r12 = `bp` von `fdintr`; die Funktion wird nie erreicht (`fdintr` ohne Aufrufer).
* Ob der Treiber im Plus-Kernel ueberhaupt gebraucht wird, entscheidet ein anderes Paket (der Hinweis bleibt: er ist im Lauf nie erreicht, `dev0.c` Kopf); faellt er weg, entfaellt auch dieser Gewinn (330 B der 1 694 B).
* **Nicht geprueft:** ein Gastlauf, der `/dev/fd0` tatsaechlich oeffnet (kein Test des Regressionssatzes tut das; unter `mutoscpa` gibt es keine Gegenstelle fuer das Rohfloppy-Postfach).  Der Beleg ist der Befund im Assembler.

### 3.2 B: Stummel, tote Textpfade, `overlay` (714 B)

Gestrichen unter `-DPLUSCFG` (je Stelle `#ifndef PLUSCFG` mit Kommentar; alle Aufrufstellen mit, sonst bleibt der Binder ohne Funktion):

* **12 Stummel** (Funktionsrumpf, Modell): `kstub` 2, `sureg` 2, `expand` 8, `grow` 10, `xalloc` 12, `xstub1`/`xstub2`/`xlock`/`xunlock`/`xccdec`/`xumount`/`xrele` je 8 = **90 B**.
  Stehen bleiben `nulldev`, `nodev`, `nullsys` (Adressen in `conf.c`/`sysent.c`).  `grow()` lieferte immer 0: in `trap()` (Fall 9+USER) fuehrten damit beide Wege zu `SIGSEG`; es bleibt der Aufruf
  `backup(u.u_ar0)` (= `sigret`, Nebenwirkung), die Abfrage entfaellt; in `sendsig` war der Wert unbenutzt.
* **Totes Text-Sharing** (`p_textp` bleibt fuer immer NULL, `xalloc` ist leer und setzt weder `p_textp` noch `ITEXT`; kein anderer Ort setzt sie, `rg`): `xfree` (142 B, kehrt am ersten Test zurueck) mit den drei Aufrufen in `sys1.c`;
  in `swapin` der Block `if (xp = p->p_textp) {...}` (-114 B), in `newproc` Kopie und Zaehlen von `p_textp` (-56 B), in `sched` die Abfrage `XLOCK` (-18 B), in `access`/`unlink`/`chmod` die `ITEXT`-Pruefungen mit `xrele`
  und dem unerreichbaren `ETXTBSY` (-24/-32/-22 B), `xccdec` in `xswap` (-8 B), `xumount` in `sumount` (-8 B).  Die Struktur `proc` behaelt `p_textp` (Layout fuer `ps`/`pstat` unveraendert).
* **`getxfile`: der `overlay`-Zweig** (-138 B mit `xfree`/`xalloc`): `overlay` wird gesetzt (`= 0`) und nie geaendert; der Zweig war unerreichbar.  Rueckgabe jetzt `return(0)`.
* Aufteilung nach Funktion aus dem Modell (Summe 714 B): Rumpfe der Stummel 90, `xfree` 142, Aufrufstellen und tote Pfade in den Aufrufern 482 (`getxfile` 138, `swapin` 114, `newproc` 56, `unlink` 32, `access` 24, `main` 24, `chmod` 22, `trap` 20, `sched` 18, ...).
  Die Schaetzung des O0 (216 B fuer die Stummel allein) war eine Untergrenze: sie zaehlte nur Aufruf und Stapelbereinigung, nicht die Tests davor und die toten Zweige dahinter.

### 3.3 D: doppelte u-Kopie in `newproc` (56 B)

Die vier Segmente der u-Seite wurden im Zweig "kein Kern frei" (vor `xswap`) und im Zweig "Kern frei" (nach dem Abbild) je einmal kopiert.  Jetzt ein Block hinter `if/else`:
`rip->p_stat == SIDL` (im ersten Zweig gesetzt) unterscheidet den Auslagerungszweig fuer das folgende `xswap`.  Reihenfolge je Zweig unveraendert (Kern frei: Abbild, dann u; sonst u, dann `xswap`).
Wirkungsnachweis: Stufe 1/2 forken bei freiem Kern (jeder Test) und bei Kernmangel (Swap-Last `sw`, `sw3`, Stufe 2); bei geaendertem Zweig waeren sie rot.

### 3.4 L: `lpsgtty` (116 B)

Nichts im Kernel ruft `lpsgtty` und keine Tabelle nennt es (`cdevsw[5].d_sgtty` ist `nulldev`; Suche ueber alle Module des Korpus und die Assemblerquellen).  Die Suche nach solchen "toten" Funktionen
(Namen ohne Verweis, ausser dem eigenen) fand sonst nur `xstub1`/`xstub2`.

### 3.5 Nachweis

* Host: `tests/test_plus_o2.py` (Makefile-Schalter, Stummel nicht im Korpus und kein Aufruf, `nulldev`/`nodev`/`nullsys` bleiben, Text + Daten <= 37 472 B, `dev0`-Zugriffe);
  `tests/test_plus_kopt.py`, `test_plus_kopt_profil.py` auf `plus-o2` umgestellt (Korpus neu, 218 `call csv`, `ohne_o` 0).
* Regression: siehe `mutos-plus/doc/speicher_seg0.md` §9.
* Nicht geaendert: Layout von `proc`, `inode`, `user`, `file` (`ps`/`pstat`/`uname` laufen unveraendert).
* Beim Zaehlen neu: Korpusstand und Zahlen von §1 sind der Stand vor O2; die Rangliste fuer O3/O4 mit dem O2-Kernel steht in §3.6.

### 3.6 Vorbereitung O3/O4 (neu gezaehlt am O2-Kernel)

`python3 -I tools/plus/kopt_zaehlen.py [--stellen KANDIDAT]` auf dem neuen Korpus (Text + Daten 37 472 B; alle 30 Module laufen jetzt durch c2, `ohne_o` 0).  Vorher in Klammern (Stand §1.3, `plus-u3`):

| Kandidat | Stellen | Byte | vorher |
|---|---|---|---|
| A2 totes `inc r15` vor `cret` | 179 | 358 | 181 / 362 |
| A3 `inc SP` hinter `panic` | 12 | 24 | 12 / 24 |
| A4 gemeinsames `jp cret` (nur Profil `s`) | 147 | 294 | 158 / 316 |
| B2 `calr` im Modul | 191 | 382 | 194 / 388 |
| A5 Bittest + A6 Zeichentest | 42 + 18 | 188 + 72 = 260 | 45 + 17 / 270 |
| B1 Blatt ohne Rahmen (r4..r7; r6/r7) | 33 (28) | 198 (168) | 34 / 204 |
| A8 Stapelbereinigung zusammenlegen | 41 | 82 | 43 / 86 |
| A1 `jp` -> `jr`, A7 | 3, 0 | 6, 0 | entfallen |

Die Stummel (B1-Blaetter ohne Rahmen) sind weg, die Ueberschneidung A4/B1 bleibt (rund 60 B).  Summe A2-B1 nach Abzug der Ueberschneidung **rund 1,45 KB** (ohne A8), mit A8 1,5 KB (vorher 2,2 KB bei Rang 1-8 einschliesslich der in O2 umgesetzten Posten); die c2-Posten selbst hat O2 nicht angetastet, nur die Stellen in gestrichenem Code entfernt.

Werkzeuge: `tools/plus/kopt_zaehlen.py` (Laengenmodell, `--stellen`, `--binaer` prueft gegen den Gastkernel), Host-c2 `tools/userspace/hostc2.py` (`bauen --variante NAME`, `lauf`, `vergleich --gegen plain`),
c2-Quellen `mutos-plus/userspace/c2/` (`c20.c`, `c21.c`, Regelmodule `c2x_*/`), Varianten in `tools/userspace/c2gegen.py` `VARIANTEN` (`c2xk` = Kernel K1-K6; `c2xkopt` gibt es noch nicht), `xcc` (`tools/userspace/xcc.py`, Buchstaben je Modul),
Laufzeitprofil `tools/plus/kopt_profil.py` (§2), Studie mit den Regelentwuerfen `mutos-plus/doc/kopt_studie.md`.  Vorschlag fuer die Reihenfolge (O3: Variante `c2xkopt` ohne Regel, F1/F2/F6, `xcc` im Kernelbau, Profilschalter in `gastbau.py`; O4: je eine Regel, je Regel Host-Korpus, Gastbau, Stufe 1+2):
1. A2/A3 (totes `inc r15`; 191 Stellen, 382 B; einfachste Regel, Lebendigkeit: `r15` wird nach `cret` nicht gelesen, nach `panic` kein Rueckkehrweg),
2. A4 (nur Profil `s`; 147 Stellen, 294 B; +6 Takte je Rueckkehr, Entscheidung des Projektinhabers 2026-12-12),
3. B2 `calr` im Modul (191 Stellen, 382 B; vorher `as`-Probe, ob `calr` fuer alle Entfernungen gebildet wird),
4. A5/A6 (260 B; eine Lebendigkeitspruefung, `eq/ne/vorzeichenlos`; 35 Stellen mit lebendem Register bleiben unberuehrt),
5. B1 (198 B, mittel; -113 Takte je Aufruf, auch fuer Profil `p`), A8 zuletzt nach der Messung des Kernelstapels (Reserve 128..200 B, `speicher_seg0.md` §3).

## §4 Werkzeugkette und Regeln A2/A3, A5/A6, A4, B1 (AP O3/O4, 2026-12-17; Gastabnahme in §4.6)

Stand: Host fertig und getestet; die Gastabnahme (Bau, Stufe 1+2, Messlauf) steht in §4.6.

### 4.1 O3: Variante `c2xkopt`, `xcc` im Kernelbau, Profilschalter

* **Variante** `c2xkopt` = `C2X` + `C2X_KOPT` (`tools/userspace/c2gegen.py` `VARIANTEN`, Buchstabe **Q**, `GRUPPENBUCHSTABEN`); Regelmodul `mutos-plus/userspace/c2/c2x_kopt/c28.c` (eigene Datei wie `c22.c`..`c27.c`, `c2gegen.py var` kopiert es; Host-Bau `hostc2.py` `ZUSATZ`), Haken in `c20.c` (`xdeny`, Buchstabe, Aufruf `xzpass()` vor `output()`), `c2.h` `XRQ`.  Ohne `-xQ` ist `c2xkopt` der Standard-c2 mit den Fehlerbehebungen F1/F2/F6 (die stehen seit Plan 53 B1a direkt im Quelltext): Host, alle 30 Module des Kernelkorpus **byteweise gleich** dem Host-Standard-c2 (`tests/test_plus_kopt_a2.py::test_ohne_buchstabe_ist_c2xkopt_der_standard_c2`); `c2gegen.py tokcheck` weiter OK.
* **Gastbau der Variante** (gemessen 2026-12-17): `c2gegen.py var c2xkopt`, dann `pipeline.py bau c2 --c2emu --libc alt --quelle c2xkopt=mutos-plus/userspace/c2/work/var/c2xkopt` -> `c2xkopt.bin` **24 242 B**, 431 s, ohne Fehler im Bau (Log `work/o2/c2k.log`; der Nachlauf bricht am Namen `c2xkopt_c2` ab -- Variantenname + `_c2` laenger als 9 Zeichen im Pruefschritt `uspace.lauf_viele`, nur dieser Zusatztest, die `.bin` ist fertig; sie liegt als `mutos-plus/userspace/c2/work/bau/c2xkopt_c2.bin`, nicht eingecheckt).
* **Profilschalter** `tools/plus/kprofil.py` (`bauen --profil o|kopt0|kopt --arbeit DIR`): schreibt im Speicher alle `cc -O`-Zeilen von `mk1`/`Makefile` zu `xcc -X<Buchstaben> -O` um, legt `xcc` und `c2x` (= die Variante) auf eine **Kopie** der usr-Diskette (`uspace.xcc_usr`, Haken `MUTOS_USR_DISK` von `gast_as`) und ruft `gastbau.main("bauen")`.  `gastbau.py` selbst bleibt **unveraendert** (dort arbeitet der U5-Agent), der Schalter kollidiert damit nicht.  Profile: `o` (ausgeliefertes `cc -O`), `kopt0` (c2xkopt ohne Buchstaben, Abnahme O3), `kopt` (mit Q).  Host-Test `tests/test_plus_kprofil.py` (alle 30 Zeilen umgeschrieben).
* **Abnahme O3** (Kernel mit `kopt0` funktionsgleich zu `plus-o2`, Stufe 1+2, Groessenunterschied erklaert): **nicht gelaufen**.  Erwartung (*Annahme*): c2xkopt ohne Buchstaben unterscheidet sich vom ausgelieferten c2 nur dort, wo F1/F2/F6 greifen (Host: `kopt_zaehlen.py` rechnet mit dem Host-c2 und trifft den Gastkernel bis auf drei `djnz`-Schleifen, 6 B, `GAST_OHNE_DJNZ`); der Unterschied ist also null oder wenige Bytes.

### 4.2 O4: Regel A2/A3 (Buchstabe Q)

* **Regel** (Beweis im Kopfkommentar von `c28.c`): `inc SP,#n` / `add SP,#n` entfaellt, wenn **jeder** Pfad dahinter `jp cret` erreicht, bevor der Stapelzeiger benutzt oder die vom `inc` gesetzten Flags gelesen werden (`cret` laedt SP aus FP: `ld r5,r14 ... ld r15,r5`); A3: `inc SP` unmittelbar hinter `call _panic` (panic kehrt nie zurueck), nur ohne Marke dazwischen.  Pfadsuche auf der Knotenliste einer c2-Einheit; ein bedingter Sprung nur nach einem Befehl, der die Flags selbst schreibt; jeder Befehl mit SP/r15/rr14/rq12, `push`/`pop`/`call`, Sprung ueber Register/Tabelle, unbekannter Befehl, Marke fremder Einheit bricht die Suche ab (Stelle bleibt).
* **Takte vorher/nachher (A2/A3)** (Tabelle `a5120emu/core/primitives/z8000/z8k_table.h`, nichtsegmentiert; `inc r15,#n` mit n <= 16 hat die 2-Byte-Form):

| Folge | vorher | nachher |
|---|---|---|
| `call f` + `inc SP,#n` + `jp cret` (A2; `inc SP,#n` 4 Takte, `add SP,#n` 7) | 12 + 4 + 7 | 12 + 7 (**-4**, bei `add` -7) |
| `call _panic` + `inc SP,#n` (A3) | nie ausgefuehrt (`panic` kehrt nicht zurueck) | -- |

Die Regel loescht nur Befehle und fuegt keinen hinzu; jeder Pfad wird um 4 (`inc`) bzw. 7 Takte (`add`) kuerzer.
* **Zaehlung am Kernelkorpus** (Host-c2 mit `-xQ`): **190 Stellen** (179 A2 + 11 A3), **380 B** (alle `inc`, kein `add`).  Das Modell von `kopt_zaehlen.py` nennt 179 + 12; die 12. A3-Stelle (`getblk`) hat eine Marke zwischen `call _panic` und `inc` (Sprungziel, der `inc` wird ausgefuehrt) und wird zu Recht nicht gestrichen: der Modellzaehler pruefte die Marke nicht (nicht geaendert).  Die Differenz 386 (Modell inkl. Gastkorrektur der drei `djnz`) zu 380 sind diese 6 B der Korrektur.
* **Tests** (`tests/test_plus_kopt_a2.py`, 8 Tests): fuenf Handfaelle (bedingter Sprung liest die Flags -> bleibt; `test` davor -> weg; Zugriff `@SP` dahinter -> bleibt; A3 auch mit Zugriff dahinter -> weg; A3 mit Marke dazwischen -> bleibt); ganzer Korpus: mit `-xQ` entfallen **nur** `inc SP`/`add SP`-Zeilen (keine Zeile kommt hinzu), und die entfallenen Stellen sind **genau** die Stellen, die das unabhaengige Modell `pfad_nur_cret` findet (ohne die A3-Marke); **falsche Regel** `c2xkoptx` (`XZ_WRONG`: SP-Benutzung wird nicht angesehen, `call`/`push`/`pop` hinter dem Knoten werden zugelassen; nur im Host, nie im Gast gebaut) loescht mehr Stellen als das Modell erlaubt und wird vom selben Vergleich erkannt.
* **Gastbau und Stufe 1+2 mit Profil `kopt`: nicht gelaufen** (Anweisung: keine neuen Gastlaeufe).  Erwartet *(Annahme)*: Text + Daten 37 472 -> 37 092 B (-380 B), Reserve 4 426 -> 4 806 B; vom Gast zu bestaetigen.

### 4.3 O4: Regel A5/A6 (Buchstabe R; 2026-12-17, Host fertig, Gast offen)

Entscheidung des Projektinhabers 2026-12-17: alle O4-Regeln, **solange der Kernel nicht langsamer wird**; A4 (gemeinsames `jp cret`, +6 Takte) entfaellt.  Je Regel die Takte vorher/nachher (Tabelle `a5120emu/core/primitives/z8000/z8k_table.h`, Spalte nichtsegmentiert; auch im Kopfkommentar von `c28.c`):

| Folge (vorher) | Takte | nachher | Takte |
|---|---|---|---|
| `ldb rl,@r; xorb rh,rh; and r,#2^k` (IR) | 7+4+7 = 18 | `bitb @r,#k` | 8 |
| dasselbe mit `X`-Operand (`%n(r)`) | 10+4+7 = 21 | `bitb X,#k` | 11 |
| `ld r,@r; and r,#2^k` | 7+7 = 14 | `bit @r,#k` | 8 |
| `ldb rl,@r; xorb rh,rh; cp r,#k` | 7+4+7 = 18 | `cpb @r,#k` | 11 |
| dasselbe mit `X` | 10+4+7 = 21 | `cpb X,#k` | 15 |
| `ldb rl,X; xorb rh,rh; test r` | 21 | `testb X` | 12 |

Der Sprung dahinter bleibt.  Jede Stelle wird schneller (Test `test_a5_a6_zyklen_nicht_laenger`).  Nicht gestrichen wird A4; bei A2/A3 (§4.2) entfallen nur Befehle (`inc SP`, 4 Takte; `inc r15,#n`), auch das nur schneller.

* **Regel** (`c28.c`, `xzbit`): Muster wie in der Tabelle; Bedingung: das Register ist hinter dem Sprung auf **allen** Pfaden tot (ueberschrieben vor dem Lesen, `call` zerstoert r0..r7, `jp cret` nur fuer r != 2,3; ein spaeteres `cp r2` ohne eigenes `xorb`, das sich auf `rh2 = 0` verlaesst, zaehlt als Lesen der oberen Haelfte -- drei Stellen bleiben deshalb stehen), und kein Nachfolger des Sprungs liest die Flags (S, V waeren andere).  Bedingungen `eq ne` (Bit/`testb`) bzw. `eq ne ult uge ugt ule` (`cpb`: vorzeichenlos, die Nullerweiterung aendert den Vergleich nicht).
* **Zaehlung** am Kernelkorpus: **55 Stellen** (27 `bit`, 10 `bitb`, 18 `cpb`), **240 B**; zusammen mit Q 620 B.  Das Modell von `kopt_zaehlen.py` nannte 42+18 = 60 Stellen (270 B); der Unterschied: Namenskuerzung beim Zuordnen und die c2-Regel prueft die `rh2`-Abhaengigkeit strenger.  Kein `testb`-Fall im Kernel.
* **Tests** (`tests/test_plus_kopt_a2.py`): jede ersetzte Stelle liegt in der Menge des unabhaengigen Modells (`tot_nach_sprung` + `flags_frisch`); nur die Muster verschwinden (je Treffer genau ein neuer Knoten); falsche Regel `c2xkoptx` (Register ueberall "tot") ersetzt Stellen, die das Modell verbietet (u. a. die mit der `rh2`-Abhaengigkeit), und wird erkannt; Ersparnis 240/380/620 B.
* **Offen:** Gastbau (Profil `kopt`, Buchstaben `QR`; `c28.c` muss mit dem Gast-`cc` uebersetzen -- im Quelltext `register unsigned`, keine `long`), Stufe 1+2.  **B2 (`calr`)**: die `as`-Probe (Marke einer anderen Prozedur desselben Moduls als `calr`-Ziel) braucht einen Gastlauf und ist noch nicht gemacht; **B1, A8**: nicht begonnen (A8 braucht die Stapelmessung).

### 4.4 O4: Regel A4 (Buchstabe C, gemeinsames `jp cret`; 2026-12-17, Host fertig, Gast offen)

Entscheidung des Projektinhabers (2026-12-17): A4 wird umgesetzt, **aber nicht in den heissen Modulen** `clock trap bio slp tty tty2` (O1, §2.3); eigener Buchstabe, und das Profil `kopt` (`tools/plus/kprofil.py`, `HEISS`) baut diese sechs Module mit `QR` statt `QRC`.
* **Regel** (`c28.c`, `xzcret`): c2 bearbeitet eine Funktion nach der anderen und gibt sie aus, bevor es die naechste liest.  Ein `jp cret` kann deshalb nur **rueckwaerts** zu einem fruehren springen: jedes stehenbleibende `jp cret` bekommt eine Marke (`L30000` aufwaerts, eigener Zaehler, damit die Namen der c2-Marken `L9xxx` unveraendert bleiben; Marken kosten keine Bytes), und ein spaeteres `jp cret`, dessen Anfang hoechstens 248 Byte hinter dieser Marke liegt (jr reicht -256..+254; `ilen` des c2 als Laengenmodell, 8 B Spielraum), wird `jr L` darauf.  Das Ziel ist immer selbst ein `jp cret` (**keine Ketten**).  Ein neuer Abschnitt (Daten, BSS) beendet die Folge; der Zustand (`xzlab`, `xzcar`) wird ueber die Einheiten eines c2-Laufs getragen.  Funktionsgrenzen sind kein Hindernis: `jp cret` ist in jeder Funktion dasselbe.
* **Zaehlung** (Host-c2, Kernelkorpus): **127 Stellen, 254 B** in allen Modulen; **ohne die heissen Module 90 Stellen, 180 B** (alloc 3, dev0 5, fio 5, iget 4, lp 4, machdep 2, main 1, malloc 1, pipe 5, prf 3, rdwri 3, rk 12, sig 6, subr 3, sys1 4, sys2 7, sys3 4, sys4 17, ureg 1; in den heissen Modulen waeren es bio 13, slp 4, trap 1, tty 8, tty2 11, clock 0 = 37 Stellen, 74 B, die bleiben).  Das Modell von `kopt_zaehlen.py` (A4: 147 Stellen, 294 B, **vorwaerts**, ueber Funktionen hinweg) ist nicht erreichbar, weil c2 nicht ueber die Funktionsgrenze nach vorn sieht.
* **Takte:** ein Rueckweg ueber eine umgesetzte Stelle kostet `jr` 6 + `jp cret` 7 = 13 statt `jp cret` 7, also **+6 Takte je Rueckkehr** (nur die zweite und jede weitere Rueckkehr einer Gruppe, die erste bleibt `jp`).
* **Anteil an der Laufzeit** (`python3 -I tools/plus/kopt_a4_last.py`, aus dem O1-Profil `tests/data/kopt_profil/`): das Profil hat Befehlszaehler je Funktion, **keine Aufrufzahlen und keine Zaehler je Stelle**.  Die Funktionen mit umgesetzten Stellen (ausserhalb der heissen Module) fuehren 14,2 % (Stufe 1) bzw. 12,1 % (Selbstbau) der Kernelbefehle aus.  Obere Schranke: Aufrufe <= Befehle / kuerzester Pfad, begrenzt durch die `cret`-Ausfuehrungen (556 890 bzw. 1 439 803, §2.4), je Aufruf hoechstens +6 Takte: **hoechstens 2,0 % (Stufe 1) bzw. 2,2 % (Selbstbau)** der untersten Schranke aller Kerneltakte (3 x Befehle).  Die Schranke ist gleich der Annahme, dass **jede** Rueckkehr der betroffenen Funktionen ueber eine umgesetzte Stelle geht; die tatsaechliche Zahl ist deutlich kleiner (nur 90 Stellen, nur die zweite und weitere Rueckkehr einer Gruppe), liegt aber **nicht gemessen** vor: dazu braucht es die Zaehler je Adresse (`cover report`, Gastlauf; die Rohberichte sind nicht eingecheckt).
* **Tests** (`tests/test_plus_kopt_a2.py`): nur Marken werden eingefuegt und `jp cret` durch `jr L` ersetzt (nichts anderes aendert sich); jedes `jr` liegt nach dem **exakten** Laengenmodell von `kopt_zaehlen.py` im Bereich -256..+254; jedes Ziel ist ein `jp cret` (keine Ketten); 127 Stellen/254 B, je Modul die Zahlen oben (heisse Module separat); falsche Regel `c2xkoptx` (Reichweite wird nicht geprueft) erzeugt `jr` ausser Reichweite und wird vom exakten Modell erkannt; `test_plus_kprofil.py`: die sechs heissen Module bekommen `-XQR`, alle anderen `-XQRC`.
* **Offen:** Gastbau mit Profil `kopt` und Stufe 1+2; das c2xkopt-Binary muss die Marken `L30000..` im Gast-`as` (Namen bis 8 Zeichen: `L30000` hat 6) uebersetzen; eine Messung der tatsaechlichen Aufrufzahlen je Stelle.

### 4.5 O4: Regel B1 (Buchstabe L, Blattfunktion ohne Rahmen; 2026-12-17, Host fertig, Gast offen)

* **Regel** (`c28.c`, `xzleaf`): Gilt fuer eine Funktion, deren erster Knoten `call csv` ist und deren Rumpf (bis zum `~~name:` der naechsten) kein `call`/`push`/`pop`, keinen Sprung ueber Register oder Tabelle, keinen Operanden mit SP, r14, r15 und `FP` nur als `%N(FP)` mit N >= 4 gerade (Argument; `-%N(FP)` = lokale Variable, `FP` allein = Rahmen als Wert verbieten die Umsetzung) enthaelt, deren Registervariablen r8..r13 nur als einfaches `rN` vorkommen (nie in `rrN`, `rqN`, `rlN`, `rhN`) und fuer die ebenso viele Register aus r4..r7 frei sind (im Rumpf in keiner Form genannt).  Dann: `call csv` entfaellt, jede Registervariable wird in ein freies Register umbenannt, `%N(FP)` wird `%(N-2)(r15)` (kein Rahmenzeiger: Ruecksprungadresse bei `@r15`, erstes Argument bei `2(r15)`), jedes `jp cret` wird `ret`.  Warum das richtig ist: `csv` rettet nur r8..r14, jede Funktion darf r0..r7 frei veraendern (kein Aufrufer haelt dort etwas ueber einen Aufruf, denn auch jede nicht umgesetzte C-Funktion benutzt r4..r7 fuer `long`-Ausdruecke); der Rest des Rumpfs liest und schreibt weder SP noch den Rahmen.  Test: kein Assemblermodul **ruft** (`call`) eine umgesetzte Funktion (`shim.s` `jp _ttyinit` ist ein Endsprung, Rueckkehr zum C-Aufrufer).
* **Takte:** `call csv` 12 + `csv` 60 + `jp cret` 7 + `cret` 56 = 135 -> `ret` 10: **125 Takte weniger je Aufruf**; kein Fall wird langsamer (die Argumentzugriffe `%N(r15)` kosten wie `%N(FP)`).  `csv`/`cret` sind im O1-Profil 11 % der Kernelbefehle.
* **Zaehlung** am Kernelkorpus: **33 Funktionen, 198 B**, gleich dem unabhaengigen Modell `blatt4` von `kopt_zaehlen.py` (33, 198 B; gleiche Funktionsmenge).  Betroffen u. a. `bcopy` (zweitheisseste Funktion des O1-Profils, 38 B mit `csv`), `incore`, `clrbuf`, `getf`, `suser`, `malloc`, `getuid` .. `umask`, `nosys`, `ttybit`, `estabur`.
* **Tests** (`tests/test_plus_kopt_a2.py`, `b1`): jede geaenderte Funktion ist **unabhaengig** nachgeprueft (alter Text ohne `call csv` gleich neuem Text bis auf: `jp cret` -> `ret`, `%N(FP)` -> `%(N-2)(r15)`, eine konsistente einzeln-zuordnende Umbenennung r8..r13 -> r4..r7, die kein im Rumpf benutztes Register trifft; alter Rumpf ohne Aufruf/Push/Pop/SP/lokale Variablen); Menge der Funktionen = Modell; Ersparnis 198 B; **falsche Regel** `c2xkoptx` (nimmt auch benutzte Register aus r4..r7) wird von der Einzelpruefung erkannt.
* **Gesamt** (Host-c2, Kernelkorpus, Text + Daten, vom Zustand `plus-o2`): Q 380 B, R 240 B, C 254 B (alle Module; 180 B ohne die heissen), L 198 B; zusammen mit L vor C verlieren C und L eine kleine Schnittmenge (die `jp cret` der Blattfunktionen werden `ret`): **Profil `kopt` (heisse Module ohne C) 964 B**, alle Buchstaben ueberall 1018 B.  Die Zahl der A4-Stellen im Profil `kopt` ist 73 (146 B), die Laufzeitschranke (`kopt_a4_last.py`) damit **hoechstens 1,0 %** der untersten Schranke aller Kerneltakte (Stufe 1; obere Schranke, tatsaechlicher Wert nicht gemessen).
* **Offen:** Gastbau mit Profil `kopt` (alle vier Buchstaben), Stufe 1+2 (Stufe 3 vor Auslieferung); ob `c28.c` mit dem Gast-`cc` uebersetzt; **B2** (`as`-Probe im Gast) und **A8** (Stapelmessung).

### 4.6 Gastabnahme O3/O4 (2026-12-17, Kernel `plus-kopt0`, `plus-kopt`)

Alles *gemessen* im Gast (Arbeitsordner `work/o2/`, Logs dort).  Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-kopt0` (37 888 B, sha256 `f8113deb...d895`) und `plus-kopt` (36 864 B, sha256 `543fb629...a4e0`), nicht eingecheckt.

* **`c2xkopt` im Gast gebaut** (`pipeline.py bau c2 --quelle c2xkopt=...`, `work/o2/c2k2.log`): der Gast-`cc` uebersetzt `c28.c` (alle vier Regeln), `c2xkopt.bin` **29 210 B** (vorher mit nur Q: 24 242 B), Selbstbau-Fixpunkt der Stufen 0..2 des Pipeline-Laufs; 492 s.  Der Zusatztest `lauf_viele` bricht weiter am Namen `c2xkopt_c2` ab (> 9 Zeichen), die `.bin` ist fertig.
* **O3-Abnahme, Profil `kopt0`** (`kprofil.py bauen --profil kopt0`, `work/o2/k0.log`): Bau fehlerfrei, Text + Daten **37 466 B** (925A), BSS 925A..D3E6.  Gegen `plus-o2` (37 472 B): **-6 B**, erklaert: `c2xkopt` enthaelt die Fehlerbehebung F6; die Host-Rechnung (`GAST_OHNE_DJNZ`) hatte drei Schleifen (`bio` L83, `rdwri` L49, `subr` L47), in denen der ausgelieferte Gast-c2 `dec; jr ne` statt `djnz` schreibt (6 B laenger); c2xkopt schreibt dort `djnz`.  Das Laengenmodell des Hosts sagte 37 466 voraus -- genau getroffen.  **Stufe 1/2 fuer `plus-kopt0` selbst wurde nicht gefahren** (nur Bau und ein Messlauf Stufe 1 mit `cover`, der durchlief); die funktionale Abnahme von O3 ist damit nur indirekt ueber `plus-kopt` belegt, nicht fuer `kopt0` allein.
* **Profil `kopt`** (`work/o2/k1.log`): Gast-`cc` und Gast-`as` uebersetzen und assemblieren **alle** neuen Formen (Marken `L30000..`, `bit`/`bitb`/`cpb`, `ret` statt `jp cret`, `%N(r15)`), keine Meldung.  Text + Daten **36 502 B** (8E96), BSS 8E96..D022 (Grenze E536), **Reserve 5 396 B** (Host-Vorhersage 36 502 -- exakt).  Gegen `plus-o2` -970 B, gegen `plus-kopt0` -964 B.  Laengenmodell gegen den Gastkernel: 185 von 185 `call csv`.
* **Stufe 1** (`plus-kopt`): 26 Tests, **0 Abweichungen**, 253 s (`work/o2/k1s1.log`).  **Stufe 2**: 63 Tests, **0 Abweichungen**, 568 s (`work/o2/k1s2.log`).  Stufe 3 nicht gelaufen.
* **A4 gemessen** (`tools/plus/kopt_a4_messung.py`, Messlauf Stufe 1 mit `cover` auf `plus-kopt`, `work/o2/cov/cover_s1.txt`): 73 umgesetzte Stellen (146 B); **94 559 Ausfuehrungen** eines umgesetzten `jr` bei 463 376 `cret`-Ausfuehrungen = **20,4 % der Rueckkehren** laufen ueber eine umgesetzte Stelle (der Anteil ist hoch, weil die Rueckkehr-Gruppen in den kleinen Funktionen der nicht heissen Module liegen); **zusaetzliche Takte 567 354 = 0,13 % der Kernel-Takte** (Kerneltakte = Summe Zaehler x Takte je Befehl aus der Tabelle des Emulators, Mittel 8,34 Takte je Befehl; 6 Befehlsarten ohne Tabellenzeile -- `out`, `di`, `ei`, `ldctl`, `rl`, `rr`, zusammen rund 5 % der Ausfuehrungen -- zaehlen 10 Takte).  Die frueher angegebene Schranke (1,0 bis 2,2 %) war sehr grob; der gemessene Wert ist 8x kleiner.
* **Gesamtwirkung der Regeln auf die Laufzeit** (gleiche Last Stufe 1, Takte nach dem Modell): `plus-kopt0` 448,6 Mio. Kerneltakte (53,6 Mio. Befehle, 556 540 `cret`), `plus-kopt` **436,1 Mio.** (52,3 Mio. Befehle, 463 376 `cret`): **-2,8 %**, der Kernel wird also nicht langsamer, sondern schneller (B1 spart 93 000 `csv`/`cret`-Paare, A2/A5/A6 Befehle; A4 kostet 0,13 %).  Beide Laeufe tragen ihre eigene Schwankung der Last (Takt, Plattenablauf); wie gross sie zwischen zwei Laeufen desselben Kernels ist, ist **nicht gemessen**, der Wert gilt daher als Groessenordnung.
* **B2 (`calr`), `as`-Probe** (`tools/plus/kopt_asprobe.py`, `work/o2/asprobe2.log`): der Gast-`as` uebersetzt `calr _f` auf ein **globales Etikett einer anderen Prozedur desselben Moduls** (`alloc`: 6 Aufrufe, `sys4`: 2); der Text des Objekts wird je `calr` um **genau 2 B** kuerzer (1450 -> 1438 B bzw. 1384 -> 1380 B), Daten gleich, keine Meldung; die Objektdatei schrumpft je Aufruf um 4 B, weil der Relokationseintrag des `call` entfaellt.  Eine Gegenprobe ausserhalb der Reichweite (> 4 KB) fand in den beiden Modulen keinen Aufruf und fehlt.  **Folge fuer die c2-Regel:** c2 gibt jede Funktion aus, bevor es die naechste liest; eine Regel kann die Entfernung nur zu **bereits ausgegebenen** (rueckwaerts liegenden) Funktionen kennen (laufender Zaehler wie bei A4), nicht zu spaeteren.  Das Modell (194 Stellen, 388 B) zaehlte beide Richtungen; erreichbar ist nur ein Teil (nicht gezaehlt).  B2 ist nicht umgesetzt.
* **Nicht gelaufen:** Stufe 3, Stufe 1/2 fuer `plus-kopt0`, Messlauf mit dem Selbstbau als Last, Gegenprobe `calr` ausserhalb der Reichweite, A8 (Stapelmessung).

### 4.7 O4 abgeschlossen auf den L1-Quellen (2026-12-17/18): B2, A8, Gesamtkernel

Grundlage: die Quellen nach Plan 65 L1 (Schalter `FDDRV`/`NLP`/`NTTY` aus, `dev0` im Plus-Bau leer), neuer Korpus (`kopt_korpus.py`, 30 Module, `dev0` ohne Funktionen), Referenz `plus-l1o` (Profil `o`, 35 840 B, Text + Daten **35 780 B** = 8BC4, BSS 8BC4..CD14, Grenze E672).  Die Zahlen der Abschnitte 4.1..4.6 gelten fuer den Stand davor; neu gezaehlt (Host-c2, Korpus):

| Regel | Buchstabe | Stellen | Byte | vorher (§4.2..4.5) |
|---|---|---|---|---|
| A2/A3 totes `inc SP` | Q | 185 | 370 | 190 / 380 |
| A5/A6 Bit-/Byte-Vergleich | R | 50 | 220 | 55 / 240 |
| A4 gemeinsames `jp cret` (alle Module / ohne heisse) | C | 122 / 85 | 244 / 170 | 127 / 90 |
| B1 Blattfunktion | L | 32 | 192 | 33 / 198 |
| B2 `calr` rueckwaerts | N | 52 | 104 | neu |
| A8 Stapelbereinigung | U | 37 Zusammenlegungen hinter den anderen Regeln (48 allein) | 74 (96 allein) | neu |

Kernel mit Profil `kopt` (`QRCLNU`, heisse Module `QRLNU`): Host-Rechnung 1 096 B; **Gast `plus-l1kopt`: Text + Daten 34 678 B (8776), -1 102 B** gegen `plus-l1o` (die 6 B Unterschied zur Host-Rechnung: F6 `djnz`, §4.6), BSS 8776..C8C6, **Reserve bis E672: 7 596 B** (Profil `o`: 6 494 B).  Der Gast-`cc` uebersetzt `c28.c` mit allen sechs Regeln (`c2xkopt.bin` 30 168 B), Gast-`as` nimmt alle Formen an (`work/o2/c/bk.log`).  Laengenmodell gegen den Gastkernel: 176 von 176 `call csv`.

* **B2** (`xzcalr`, Buchstabe N): ein `call _f`, dessen Ziel eine **schon ausgegebene** Funktion desselben Moduls ist und im Abstand <= 3 500 B liegt, wird `calr _f`.  Rueckwaerts: von 191 lokalen Aufrufen sind 52..53 rueckwaerts, **alle in Reichweite** (der groesste Abstand im Korpus liegt weit unter 4 KB); 138 gehen vorwaerts und bleiben `call`.  Takte: `call` (DA) 12 -> `calr` 10 (Tabelle, nichtsegmentiert), 2 B weniger je Stelle.  Tests: nur `call _f` -> `calr _f` aendert sich; die Stellen sind genau die des unabhaengigen Modells (Ziel vor dem Aufruf, exakter Abstand); Reichweitengrenze (1 000 B nah: `calr`, 5 200 B fern: bleibt `call`); Vorwaertsaufruf bleibt `call`; falsche Regel `c2xkoptx` (Reichweite nicht geprueft) wandelt den fernen Aufruf und wird erkannt.
* **A8** (`xzmerge`, Buchstabe U; `xfl3` hat kein freies Bit mehr, deshalb die eigene Zelle `xzuflag`): zwei `inc SP,#a` / `inc SP,#b` im selben Grundblock (kein Label, kein Sprung, kein Zugriff auf SP/r15 ausser `push @SP,X`) werden zu `inc SP,#(a+b)` hinter dem zweiten, Summe <= 16 (2-Byte-Form).  Takte: je Zusammenlegung ein `inc SP` (4 Takte) weniger, 2 B weniger.  Kosten: der Kernelstapel liegt zwischen den beiden Aufrufen bis 16 B tiefer.  Tests: nur `inc SP`-Zeilen werden geloescht oder veraendert, die Summe stimmt; Handfaelle (Marke, Zugriff auf SP, Summe > 16 bleiben; Summe 16 wird zusammengelegt); falsche Regel (SP-Zugriff beendet den Block nicht) wird erkannt.
* **Stapel** (`seg0_messung.py last`, Abzug nach jedem Befehl): Job `g2` auf `plus-l1kopt` **330 B**, Job `fp` **330 B**, auf `plus-l1o` (Job `g2`) ebenfalls **330 B**.  Mit B1 (weniger Rahmen) und A8 (tiefer um bis 16 B) ist der Hoechstwert also **unveraendert**; verfuegbar bleiben 532 B (Reserve 202 B).  Die Stapelwache FDEC..FE6B sprach nie an (0 Schreibzugriffe mit anderem Wert).  Der Messer meldet Exit 1, weil die Schreibwache D8A0..EB7F noch die Zone vor Plan 65 L1 ueberwacht (dort liegt jetzt der feste Block): die Treffer sind erwartet und kein Befund.
* **Regression** auf `plus-l1kopt` (Soll `plus`): Stufe 1 26 Tests, Stufe 2 63 Tests, **je eine Abweichung `pp`** (`pstat -p`, Spalte TI/`p_time` 0xD statt 0xC in der Zeile des Swappers).  Dieselbe Abweichung zeigt der L1-Agent auf `plus-o2` und im Profil `o`; sie ist ein zeitabhaengiger Wert der Referenz, kein Befund der Regeln (alle anderen Tests, auch `sw`/`sw3`, `g2`, `fp`, gleich).  Logs `work/o2/c/s1.log`, `s2.log`.
* **Messlaeufe** (`kopt_a4_messung.py`, `cover`): Stufe 1 auf `plus-l1kopt`: 52,4 Mio. Kernelbefehle, 437,0 Mio. Takte (Tabellenmodell); Selbstbau: 129,4 Mio. Befehle, 1 101,4 Mio. Takte.  **A4:** 94 669 bzw. 226 242 Ausfuehrungen umgesetzter `jr` (20,4 % bzw. 18,2 % der `cret`), zusaetzlich 568 014 bzw. 1 357 452 Takte = **0,130 % bzw. 0,123 %** der Kerneltakte.  **B1:** die 32 umgesetzten Blattfunktionen wurden 94 884 (Stufe 1) bzw. 217 643 Mal (Selbstbau) aufgerufen: je 125 Takte weniger = 11,9 bzw. 27,2 Mio. Takte = **-2,7 % bzw. -2,5 %** der Kerneltakte.  B2, A2, A5/A6 und A8 sparen je Ausfuehrung 2..7 Takte; ihr Anteil ist hier nicht einzeln gemessen.
* **Selbstbau als gleiche Arbeit** (`cover` auf `plus-l1o` und `plus-l1kopt`, Last `kopt_profil.py lauf --last bau`, `work/o2/c/cbo` und `cb`): Kernelbefehle **134,63 Mio. -> 129,44 Mio. (-3,9 %)**, `cret`-Ausfuehrungen 1 241 194 auf `kopt`.  Takte konnten fuer `plus-l1o` nicht aus der Karte gerechnet werden (das Laengenmodell des Host-c2 trifft den mit dem ausgelieferten c2 gebauten Kernel nur an 20 von 208 `call csv`: andere Befehlswahl), die Befehlszahl ist die belastbare Messgroesse; mit B1 (-2,5 % Takte) und dem Mehrpreis von A4 (+0,12 %) liegt die Takteinsparung in derselben Groessenordnung.  Die Last ist ein vollstaendiger Selbstbau; Schwankung zwischen zwei Laeufen nicht gemessen.

### 4.8 O8: Pruefwerkzeuge (2026-12-18)

* **`pstat -p`, Spalte TI** (`tools/plus/kregress.py`, Normalisierung `pstat_p`): TI ist `p_time`, die Sekunden im Kern (`clock.c` zaehlt einmal je Sekunde, Obergrenze 127 = 7F).  Lang lebende Prozesse (0, 1, 2) zeigen 7F, der junge `pstat`-Prozess einen vom Ablauf abhaengigen Wert (Referenz 0xC, andere Laeufe 0xD; *gemessen* an `plus-o2`, `plus-l1o`, `plus-l1kopt`).  Jetzt wird jeder TI-Wert ausser 7F zu `<TI>` (Ist **und** Soll, das Soll wird beim Vergleich ebenso maskiert; die Referenzdatei `tests/kregress/soll/original/pp.txt` ist **nicht** neu aufgenommen).  Alle anderen Spalten bleiben im Vergleich (Host-Test `test_pp_alle_anderen_spalten_bleiben_im_vergleich`: jede Spalte ausser LOC, TI, CP, PI > 2 und von Null verschiedenes WCH/LINK/TEXT aendert bei einer Aenderung den Text; Gegenprobe der maskierten).  Ein fester Prozess, der die gesaettigte 7F nicht mehr zeigt, faellt auf (aus `7F` wird `<TI>`, der Text weicht von der Referenz ab); verdeckt wird nur der Wert eines jungen Prozesses, dessen Zeit vom Ablauf abhaengt.
* **`seg0_messung.py last`**: der Standardbereich der Schreibwache folgt jetzt dem Layout: vom BSS-Ende des Kernels (Ende von Text + Daten aus der Kerneldatei, + Summe von `bss.s`) bis `seg0karte.block_start - 1`; `--von/--bis` ueberschreiben (Kernel mit `-DKREG_PAD=n` braucht `--von`).  Pruefung an den vier Kerneln `plus-u3`, `plus-o2`, `plus-l1o`, `plus-l1kopt` (BSS-Ende aus den Baulogs: CD14, C8C6 gleich).  Host-Test `test_messung_standardbereich_folgt_dem_layout`.
* **Standardbau mit Profil `kopt`**: `mutos-plus/kernel/asm/Makefile` und `mk1` rufen `xcc -X<Buchstaben> -O` (QRCLNU; `clock trap bio slp tty tty2` QRLNU).  `xcc` und `c2xkopt` kommen als geprueft eingecheckte Binaerdateien `mutos-plus/userspace/cc/fertig/xcc.bin` und `mutos-plus/userspace/c2/fertig/c2xkopt.bin` (je `.quelle` = Hash der Quellen; `kprofil.py` bricht ab, wenn sie aelter sind als `cc.c` bzw. `c20.c c21.c c2.h c2x_kopt/c28.c`); `gastbau.py bauen` legt beide auf eine Kopie der usr-Diskette.  Neu bauen: `c2gegen.py var c2xkopt`, `pipeline.py bau c2 --c2emu --libc alt --quelle c2xkopt=mutos-plus/userspace/c2/work/var/c2xkopt --arbeit DIR`, `.bin` nach `mutos-plus/userspace/c2/work/bau/c2xkopt_c2.bin`, dann `kprofil.py fertig`.  Vergleichsbauten: `kprofil.py bauen --profil o|kopt0`.
* **Abnahme des Standardbaus** (*gemessen* 2026-12-18): `python3 -I tools/plus/gastbau.py bauen --arbeit DIR` ohne weitere Optionen (`work/o2/d0.log`) baut Text + Daten 34 678 B (8776), BSS 8776..C8C6, Kernel 34 816 B, **sha256 `9f834eaf...9456` = `plus-l1kopt` bitgleich** (`cmp` leer).  **Selbstbau-Fixpunkt** `gastbau.py fixpunkt` (K1 = dieser Standardbau, Lauf 2 bootet K1 und baut mit `xcc`/`c2xkopt` im Gast neu, `work/o2/fix3.log`): **K1 == K2** (sha256 gleich, `cmp.log` leer), alle Arbeitstests b1..b11, pp, pi, pf bestanden: `FIXPUNKT: ja`.  Lauf 1 des Fixpunkts wurde durch den eben gemessenen Standardbau ersetzt (`--k1`), nicht zweimal gefahren.
* **Zwei Folgen der kleinen usr-Diskette** (4 KB frei): (1) die Kopie traegt xcc + c2xkopt und ein Ein-Glied-`libc.a` (`uspace.xcc_usr`); sie gilt nur fuer die Bausitzung (`gastbau.bauen` setzt `MUTOS_USR_DISK` nur dort), Boot und Arbeitstests von `alles` sehen die ausgelieferte Diskette.  (2) Im Fixpunkt-Lauf 2 laufen die Arbeitstests in derselben Sitzung wie der Bau: b8 (`cc t2.c` mit `printf`) braucht das echte `libc.a`.  Es liegt auf der dritten Diskette und ersetzt nach dem Bau (`/mnt/rm`, `/mnt/cp` ebenfalls dort; `rm` und `cp` sind in der Sitzung nicht im Suchpfad, ein `rm -f /tmp/*.o` davor lief bisher ohne Wirkung -- "rm: not found" -- und laeuft jetzt).
* **Stufe 1 und 2 auf dem Standardbau** (`work/o2/p1.log`, `p2.log`, Kernel = `plus-l1kopt`): Stufe 1 **26 Tests, 0 Abweichungen** (216 s), Stufe 2 **63 Tests, 0 Abweichungen** (535 s); die `pp`-Abweichung der Regeln-Laeufe ist mit der TI-Maskierung weg.  Stufe 3 steht beim Koordinator.

### 4.9 O8: Regel fuer neue Kernelmodule (Entscheidung 2026-12-18)

Jedes C-Modul des Kernelbaus wird mit `xcc -XQRCLNU -O` uebersetzt; Module mit Interrupt- oder Zeichenpfad mit `xcc -XQRLNU -O` (ohne A4, das +6 Takte je
Ruecksprung kostet).  Heute sind das `clock trap bio slp tty tty2`.  Wer ein Modul anlegt, ordnet es ein und traegt es bei Bedarf in `HEISS` ein.
Waechter: `tests/test_plus_selbstbau.py::test_kernelmodule_folgen_der_profilregel` (rot bei `cc` ohne `xcc`, bei A4 in einem heissen und ohne A4 in einem normalen Modul).
