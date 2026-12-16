# Optimierter Kernelbau (Plan 62): Messungen

## §1 Groessenbestand und Kandidaten (AP O0, 2026-12-12)

Alles *gemessen* auf dem Host, soweit nicht anders gekennzeichnet.

### 1.1 Grundlage und Wiederholung

* **Kernelkorpus** `tests/data/hostc2/kernel_plus.tar.gz` (41 KB): c1-Ausgabe (`cc -S`) aller 30 C-Module des Plus-Kernels mit den `-D`-Schaltern aus
  `mk1`/`Makefile`, ein Gastlauf (486 s), Quellstand in `ORIGIN`, Schalter in `FLAGS`.  Neu erzeugen: `tools/plus/kopt_korpus.py`.
* **Zaehlwerkzeug** `tools/plus/kopt_zaehlen.py` (Host-c2 + Laengenmodell; `--funktionen`, `--stellen KANDIDAT`); Tests `tests/test_plus_kopt.py`.
* **Pruefung gegen den gebauten Kernel** (`--binaer disks/gebaut/mutos_1216.plus-f5`): alle 230 `call csv` liegen an der berechneten Adresse, Text + Daten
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

## §2 Laufzeitprofil (AP O1, 2026-12-15)

Alles *gemessen*, soweit nicht als *Annahme* gekennzeichnet.  Gemessen wird am Plus-Kernel `disks/gebaut/mutos_1216.plus-f5` (36 864 B, sha256 `b56361b4...94a7`;
derselbe wie in §1; der Selbstbau unten liefert ihn bitgleich zurueck).

### 2.1 Verfahren

* **Der Emulator zaehlt echt.** `k1520dbg` hat im U8001-Kontext `cover on|off|report FILE` (`../a5120emu/tools/k1520dbg.cpp:3772`): je ausgefuehrtem Befehl ein Zaehler,
  Zeilen `SS:OOOO S|N Zaehler` (S = Systembetrieb, N = Normalbetrieb).  Die vorhandenen Abdeckungslaeufe (`kernel/abdeckung/`, `tools/kernel/lauf.py`) werten davon nur die
  Menge der Adressen aus; hier werden die Zaehler summiert.  Keine Emulatoraenderung noetig, kein Abtasten (Sampling) noetig.
  **Zaehleinheit sind Befehle, nicht Takte** (`cover` kennt keine Takte); Zeitanteile koennen davon abweichen (*Annahme*, siehe 2.5).
* **Werkzeug** `tools/plus/kopt_profil.py` (Tests `tests/test_plus_kopt_profil.py`): baut die Funktionskarte des Kernels aus dem Laengenmodell von `kopt_zaehlen.py`
  (265 Symbole: alle C-Funktionen; in `low`/`shim` jede Marke, die kein reines `Lxxxx`-Sprungziel ist; die Vektortabelle ab 0000 heisst `_vectors`; geprueft gegen die 230 `call csv`
  der Binaerdatei) und ordnet jede Befehlsadresse (Segment 0, S, unter dem Textende 35 036) der Funktion zu, deren Start am naechsten darunter liegt.
  Die Last laeuft unveraendert ueber die vorhandenen Skriptbauer (`cpa_lauf`/`gastlauf`); das Werkzeug umhuellt nur `gastlauf.skript` im eigenen Prozess:
  `cpu u8000; cover on; cpu zve1` hinter der Anmeldung (`keys root`), am Ende `cpu u8000; cover off; cover report DATEI`.  **Gezaehlt wird also ab der Anmeldung, nicht der Boot.**
* **Lasten** (Plan 61 M1 gibt es noch nicht, Plan 62 §5):
  * **Stufe 1** des Plan 60 (Job `s1`, ein Boot, alle Tests der Stufe 1): `python3 -I tools/plus/kopt_profil.py lauf --last s1 --kernel disks/gebaut/mutos_1216.plus-f5 --arbeit DIR` (253 s Wanduhr).
  * **Kernel-Selbstbau** im Gast (`gastbau.bauen`, vmake, alle 30 Module `cc -O`, `as`, `lk`) unter dem Plus-Kernel: `... lauf --last bau ...` (1084 s Wanduhr);
    der gebaute `mutos_1216` ist bitgleich mit dem Messkernel (sha256 oben).
  * Auswertung: `python3 -I tools/plus/kopt_profil.py auswerten cover_s1.txt --binaer disks/gebaut/mutos_1216.plus-f5 [--alle]`.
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
erzeugt (`kopt_korpus.py`, 30 Module, Gast 533 s), Referenzkernel der Tests ist seit Plan 64 U3 `disks/gebaut/mutos_1216.plus-u3` (38 912 B, Text + Daten 38 688 B = 9720H, sha256 `54d3dfc0...0088`, nicht eingecheckt; bei U2 war es `plus-u2`, 37 722 B):
das Laengenmodell trifft wieder alle 230 `call csv`.  Die Zahlen oben (36 864 B, `plus-f5`) sind der Stand davor.
