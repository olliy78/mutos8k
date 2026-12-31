# Plan 71: Fahrplan nach Plan 68

**Abgeschlossen 2026-12-31 (M2, Tag `plus-m16`); weiter mit `73_medien_installation.md`.**  **Stand 2026-12-27.**  Auftrag (Projektinhaber 2026-12-27): die Pakete nacheinander selbstaendig mit Agenten abarbeiten, mit Abnahme- und Regressionstests, jedes abgeschlossene Paket committen.
Dieses Dokument fuehrt Reihenfolge und Stand; Inhalt der Pakete steht in den genannten Plaenen.

## 1. Entscheidungen (vom Ausfuehrenden getroffen, aenderbar)

* Plan 70: transparenter Plattencache (write-through), keine RAM-Disk.
* Plan 69 nach Plan 70, nur EM1024-Kernel.
* Bestaetigt und erweitert (Inhaber 2026-12-28): selbstaendig bis einschliesslich Paket E, Zwischenergebnisse committen, Agenten mit Sonnet 5.6, `m8krun` wo es hilft, nach einem Tokenlimit
  selbstaendig weiter.  Reihenfolge: C5 (Abnahme), H2 und C6 nebeneinander, C7, C8, D, D2, H3, E; unabhaengige Pakete duerfen nebeneinander in eigenen Worktrees laufen.
* Commits auf `plus-plattenbau`; **kein Push** ohne Auftrag (Ausnahme: M1, §5).  Emulatorarbeit auf eigenem Zweig in `a5120emu`, ebenfalls ohne Push.

## 2. Regeln je Paket

* Je Aenderung ein Test, der ohne sie rot ist (Gegenprobe).
* Kernelaenderung: kregress Stufe 1 laufend, Stufe 2 vor dem Commit (beide Kernel, soweit betroffen); Stufe 3 und Diskettenbau im Bytevergleich am Ende von A und von C, D.
* Programm-, libc- oder Compileraenderung: Gasttest des Verhaltens, Neubau der betroffenen Programme, Smoke-Test gegen das bisherige Binaerprogramm; bei libc/c1 zusaetzlich Selbstbau-Fixpunkt des Kernels.
* Uebersprungene Tests zaehlen nicht als gruen und werden genannt.
* **Jeder Nachweis nur einmal** (Inhaber 2026-12-30).  Ein Gastergebnis gilt fuer den Kernel mit seinem sha256 und wird fuer denselben Kernel nicht wiederholt, auch nicht in einem anderen Zweig oder nach einem Merge,
  solange Kernel, Testprogramme und Sollwerte gleich sind.  Im Zweig laufen die eigenen neuen Tests, die direkt betroffenen und kregress Stufe 1.  Stufe 2 und 3, Selbstbau, Diskettenbau und `./mk test` laufen
  einmal am zusammengefuehrten Stand mehrerer Pakete; Stufe 3 enthaelt Stufe 2 und den Fixpunkt.  Wird dort etwas rot, wird im Zweig gesucht.  (Ersetzt "Stufe 2 vor dem Commit" oben.)
* **Gearbeitet wird auf der Festplatte, nicht von Diskette** (Inhaber 2026-12-30).  Auf der Platte liegt immer das aktuelle `c2`, das auch den Assembler uebersetzt (`test_plus_c2_as.py`).
  Die Aufteilung der Disketten und der Installationsmedien fuer die Platte wird erst geplant, wenn MUTOS-plus einen brauchbaren Stand hat; bis dahin ist Platzmangel auf einer Diskette kein Fehler.

* **Tests und Messungen hauptsaechlich auf der Festplatte** (Inhaber 2026-12-31): Diskettenlaeufe sind im Emulator sehr langsam.  Neue Gasttests und Messungen starten von der Festplatte (Wurzel, `/tmp` und Swap dort).
  Von Diskette laeuft nur, was die Diskette selbst betrifft: Start, Formate, Diskettentreiber und Medienwechsel, Swap auf der Diskettenwurzel, dazu der Vergleichsbau `--diskette` vor einem Merge.

## 3. Pakete und Stand

| Nr. | Paket | Abnahme (Kern) | Stand |
|---|---|---|---|
| A1 | libc: `setjmp`/`longjmp`, `sleep`, `times`/`EFAULT` | SP und Register nach Ruecksprung, `sleep` unter Signalen, mit und ohne Overlays | **erledigt 2026-12-27** (`test_plus_libc_a1.py`, beide Kernel); wirkt erst nach dem Neubinden in A3 |
| A2 | `c1`: Funktionsergebnis als Faktor/Dividend | Testprogramm aller Formen; betroffene Programme im Codevergleich | **erledigt 2026-12-27** (`test_plus_c1call.py`); neu zu bauen in A3: `c1`, `ls`, `adb`, `uucico`, `hack` |
| A3 | Plan 53 B3-B6: `libc.a`, `c1`, `libm`, einmal neu binden | Plan 53; Fixpunkt | **erledigt 2026-12-27** (`test_plus_a3.py`; Kernel beider Ziele bytegleich).  Aus Plan 53 offen: B2a Schritt 3, B3, B4, B5, Rest von B6.  `--diskette`-Vergleichsbau am Ende von Block A: entfaellt, Kernel unveraendert |
| B | Reste Plan 68: FM-Fassungen `m1erg*`; `ld` `internal error`; `cc` nennt das Signal; `sigret`/`ptrace` im EM256 | je ein Test | **erledigt 2026-12-27** (`test_plus_b71.py`, `test_plus_m4.py`, FM in `test_plus_em1024_medien.py`); EM256-Kernel jetzt `plus-p8` |
| C1 | Plan 70 P1: 8 MHz | kregress Stufe 2 beider Kernel mit `--em-mhz 8` | **erledigt 2026-12-27** (`test_plus_takt8.py`); Kernel `plus-p9`, `plus-m8-em1024` |
| C2 | Plan 70 §3: Emulator, Karte `EM` mit 4 MB | Geraetetests in `a5120emu`, Vergleich mit dem Netzmodell | **erledigt 2026-12-27** (`a5120emu`, Branch `plan71-em4mb`, `--em em1024+mapper+4m`; 4702 ctest-Faelle gruen ohne P8000/WEGA).  Gepusht 2026-12-28 ohne den Testlauf des `pre-push`-Hooks (Inhaber: Regression nach C8).  **Nach C8 nachholen:** volle Regression in `a5120emu`, vor einem Merge dort `tools/dev.sh test-merge`  **Seit 2026-12-30 in `main` von `a5120emu`** (`0ce9963c`, durch den Inhaber); `plan71-em4mb` wird nicht mehr gebraucht |
| C3 | Plan 70 P2: U880 mit 64 Segmenten | `test_plus_cpa_m2.py` erweitert, CP/A-Suite `voll` | **erledigt 2026-12-27** (nur Emulator) |
| C4 | Plan 70 P3: Kernel adressiert 4 MB; Tabellen (`proc`, `coremap`, `swapmap`) in die Luecke unter der Textlaenge | Muster je Seite ueber 1 MB; Gegenproben; Reserve in Segment 0 und Zeit fuer `exec`/Overlay-Wechsel auf 1 MB vorher und nachher | **Schritt 1 erledigt 2026-12-27** (Kerneltext in Block 1, `em1024.md` §25, Kernel `plus-m9-em1024`); **Schritt 2 erledigt 2026-12-28** (10-Bit-Seitennummern, `em1024.md` §26, Kernel `plus-m10-em1024`) |
| C5 | Plan 70 P5: fester Cache | Datenvergleich, `fsck`, Mediumwechsel, Messung | **erledigt 2026-12-28** (`em1024.md` §27, `test_plus_em1024_cache.py`, Kernel `plus-m11-em1024`) |
| H1 | Plan 72: `m8krun`, MUTOS-Programme auf dem Host (Inhaber 2026-12-28) | Plan 72 §3 | **erledigt 2026-12-28** (`tools/m8krun/README.md`, `test_plus_m8krun.py`, Zweig `plan72-m8krun`) |
| H2 | Plan 72: Host-Bau in `gastbau.py`, Test- und Gegenprobenkernel daraus | Plan 72 §3; bytegleich zum Gastbau | **erledigt 2026-12-29** (Plan 72 §5; nicht jede `--var` im Gast gegengebaut) |
| H3 | Plan 72: Anwenderprogramme auf dem Host bauen | Plan 72 §3 | **erledigt 2026-12-29** (Plan 72 §6) |
| C6 | Plan 70 P4, verkleinert (Inhaber 2026-12-27): `NPROC` bleibt 50, `MAXUPRC` 15 -> `NPROC` (beide Kernel, keine eigene Grenze je Benutzer; der letzte Platz bleibt root); `NMOUNT` 5 -> 10 (beide Kernel; Inhaber: 8 Einheiten); Speicher- und Swapliste nach der Obergrenze bemessen (EM256 `MAPSIZ` 16 -> 32 fuer beide, EM1024 `SMAPSIZ` 60 -> 180) und in `mfree` statt `panic("map overflow")` warnen und die kleinste Luecke verwerfen; sonst nur die Tabellen vergroessern, die unter Last zuerst voll sind | ein Benutzer ohne uid 0 fuellt die Tabelle bis auf den letzten Platz, dann `EAGAIN`; root kann noch `kill` starten; kuenstlich volle Liste: Warnung statt `panic` (rot mit dem alten Kernel) | **erledigt 2026-12-29** (`em1024.md` §28, `test_plus_c6.py`, Kernel `plus-p10`, `plus-m12-em1024`) |
| C7 | Plan 70 P5: dynamischer Cache; ist er zu klein oder trifft er zu selten, legt der Kernel keine neuen Bloecke ab (C5 auf 1 MB: L1 +1,2 %, L2 +1,5 %; *geschaetzt* lohnt er ab rund 25 % Treffern) | Speicherdruck: Cache gibt Seiten zurueck; auf 1 MB keine der Lasten L1 bis L5 messbar langsamer als ohne Cache | **erledigt 2026-12-30** (`em1024.md` §29, `test_plus_c7.py`, Kernel `plus-m13-em1024`); eine Last (12 `cc`, Festplatte, 1 MB) rund 4 % langsamer: C7b |
| C7b | Cache auf 1 MB bei viel Speicherdruck (Inhaber 2026-12-29, niedrige Prioritaet, neben den anderen Paketen): L3 mit 12 `cc` auf der Platte 142 s gegen 137 bis 139 s ohne Cache, auf Diskette 519 s gegen 392 s mit dem festen Cache aus C5; *Vermutung:* Wachsen und Schrumpfen pendeln | Messung L3, Rest nicht langsamer; neuer Kernel braucht die Abnahme erneut | **fertig 2026-12-30** (`em1024.md` §29.1, `test_plus_c7.py`, Kernel `plus-m15-em1024`), zusammengefuehrt: Mindestgroesse 28 Seiten, die weicht, wenn nicht ausgelagert werden kann; Platte 128 s, schneller als ohne Cache (139 s); Diskette 485 statt 519 s, fester Cache (392 s) nicht erreicht.  Abgenommen 2026-12-31 mit `plus-m16-em1024` (S1) |
| C8 | Plan 70 P6/P7: EMTEST, Abnahme | Plan 70 §4 | **erledigt 2026-12-30** (`kregress.md`, letzter Abschnitt) |
| M1 | Merge nach `main`, erster Meilenstein (Inhaber 2026-12-29), Ablauf §5 | C8 gruen: Stufe 3 beider Kernel, `--diskette` bytegleich, Emulator-Regression; Tests am Stand mit `main` | **erledigt 2026-12-30** (§5) |
| D | Plan 69 J0 bis J5: Jobsteuerung | Plan 69 §4 | **J0 bis J4 erledigt 2026-12-30** (Plan 69, `test_plus_d_jobs.py`, `test_plus_jobs_csh.py`), zusammengefuehrt; **J5 (Auslieferung) mit E3b fertig 2026-12-30**, kregress Stufe 3 gruen 2026-12-31 (S1) |
| S1 | Scheduler: bei gleicher Prioritaet kommt der am laengsten wartende Prozess dran, beide Kernel (Inhaber 2026-12-31, vor M2) | kregress `fair` rot mit `plus-m15-em1024`; neue Abnahme beider Kernel, darin auch die fuer C7b, D und E | **eingebaut 2026-12-31** (Kernel `plus-p11`, `plus-m16-em1024`; `--var lifo` ergibt bytegleich die Vorgaenger; `abweichungen.md`, `kregress.md`); **abgenommen 2026-12-31** (`kregress.md`) |
| T1 | kregress von der Festplatte (Inhaber 2026-12-31): die Sitzungen `s1`, `um`, `fair`, `mm`, `mem`, `exec`, `fp`, `fpa`, `la`, `g2` starten von der GIDE-Platte statt von einer Typ-1-Diskette; auf Diskette bleiben die Pruefungen aus §2 | gleiche Testergebnisse wie von Diskette, wo sie nicht vom Medium abhaengen (Sollwerte mit Begruendung); verdorbene Kernel werden weiter rot; Laufzeit vorher und nachher | **erledigt 2026-12-31** (`kregress.md`, letzter Abschnitt; `g2` bleibt auf Diskette; `s1` 4567 -> 1670, `la` 4534 -> 1317 Mio. Takte) |
| D2 | EM1024: Pufferzahl beim Start bemessen (Inhaber 2026-12-28), nach C7 und D: der Kernel legt so viele V7-Puffer an, wie unter `etext` in Segment 0 noch passen (`NBUF` wird Variable, Untergrenze 48; je Puffer 536 B, *geschaetzt* rund 13 mehr); Tabellen fuer C6 und D gehen vor | `ce_nbuf` = gerechnete Zahl, `fsck` nach Last, Messung gegen 48 Puffer; ohne messbaren Gewinn auf der Festplatte entfaellt es | **entfallen 2026-12-31**: 59 Puffer (mehr passen nicht, danach 212 B Reserve) gegen 48, 1 MB, Festplatte, *gemessen*: L2 80,4 gegen 80,2 s, L4 46,6 gegen 46,3 s, L5 97,3 gegen 100,2 s (je 1 Lauf), L3 mit 12 `cc` 131,8 gegen 129,7 s (Laeufe mit 48 streuen um 5,8 s).  Schreibauftraege rund 13 bis 18 % weniger, ohne Wirkung auf die Zeit.  Diskette L3: 417 (1 Lauf) gegen 483 s, zaehlt nach §2 nicht |
| E | Plan 56 Reste, Plan 55, `sbrk` ab 32 KB mit Neubinden | dort | **E1 erledigt 2026-12-29** (20 kleine Programme, Plan 56 §4, Diskette v7erg7; `accton`/`sa`, `dmesg`, `bas` entfallen); **E2 erledigt 2026-12-29** (`awk`, `tbl`, `neqn`, `spell`, `lint` ..., `man`; Plan 55 §6, Plan 56 §4); **E3a fertig 2026-12-30** (`test_plus_e3a.py`; `c1`, `c2`, `sbrk`, `cc -p`); **E3b fertig 2026-12-30** (`test_plus_e3b.py`, `abweichungen.md`: libc mit Jobsteuerung, `c2` F9, `nroff`, alles neu gebunden), beide zusammengefuehrt; Plattenabbild `wurzel_start_2026-12-31_m16.img.gz`; `./mk test` am gemeinsamen Stand gruen 2026-12-31 (mutos8000 626, plus 1328 bestanden) |

Nicht Teil: echte Hardware, Plan 62 O5-O7 (nur bei Platzmangel).

## 4. Offene Befunde

* **`c1` (E2, 2026-12-29):** nach einer float-nach-int-Umwandlung weiter oben in der Datei falsches Register: `ld r4,r2; pop r2,@SP; exts rr2` statt `ld r3,r2`.  Trifft auch
  `p += strlen(p)` und `x.fp = popen()`; Beispiel (`f1() { int m; m = gf(1); }  f2() { float u; int t; if (t == 1) u = (float) strlen(gs(t)); else u = 2.0; gf(u); }`).
  Ausserdem `extern int x; char *p = "In"; int x;` -> "syntax error" in `as`.  Beide **vor dem Neubinden in E3** beheben, betroffene Programme im Codevergleich suchen.
* **`c2` (E2):** Endlosschleife bei einem Initialisierer mit 777 Eintraegen (776 gehen); eine zerstoerte `switch`-Tabelle in `tbl/tu.c` (umgangen: ohne `-O`; nicht eingegrenzt).
* **`nroff` auf der EM1024 (E2):** SIGSEGV bei Seiten ueber ein Blatt (Lesen bei D7F5H, pc 6318H, auch unter `m8krun` ohne `--em256`); auf der EM256 unauffaellig.  **Behoben mit E3b** (Binaerpatch, `abweichungen.md`).
* **`cc -p` bindet nicht (E2):** `mcount.o` und `mcrt0.o` definieren beide `countbas`; in E3 beheben.
* **`sbrk` ab 32 KB am Stueck** (2026-12-28): das Argument ist `int`; seit Plan 53 B2a liefert `sbrk(n)` mit n >= 32768 bei kleinem Break `ENOMEM` statt zu wachsen, seit A3 in der ausgelieferten `libc.a`.
  *Gemessen* an `test_plus_m4c.py` (Arbeitsprogramme mit 52 KB hingen; Testprogramm fordert jetzt in zwei Schritten).  Betroffen sein koennen `malloc` ab 32 KB und `fsck` (nimmt dann weniger Speicher; *nicht gemessen*).
  Vorschlag: ohne Uebertrag als Wachstum werten, denn unter 0 schrumpfen ist nie gueltig; braucht neues Binden, daher in E.
* **Nach libc-Aenderungen auch `test_plus_m4c.py` laufen lassen:** A1/A3 hatten ihn nicht wiederholt, so blieb das bis C4 unbemerkt.
* **Stand nach E3a (2026-12-30):** die Befunde zu `c1`, `c2`, `cc -p` und `sbrk` oben sind behoben.  Die folgenden Punkte hat E3b erledigt:
  * **Das bisherige plus-`c2` schneidet `as/0` still ab** (354 statt 16 898 Byte, Status 0; *gemessen*, vermutlich Speichermangel ohne Fehlerstatus): neues `c2` so binden, dass `as/0` vollstaendig ist, und bei Speichermangel einen Fehlerstatus liefern.
  * `nroff`: Ursache ist der `c1`-Fehler aus A2, in das ausgelieferte Programm einuebersetzt (`dilook`, `digram`); erprobter Binaerpatch, als eigene Komponente aufnehmen.
  * Zu binden: sh, init, login, rm, ed, date, cpp, adb, tar; list, find, gkermit, kstat, lpd, nice, sleep, time, update, uucico, uucp, uulog, uux, uuxqt, vmake, wall, write, cu; `fsck` wegen des groesseren Speichers; die E810-Programme.
  * Die 13 Gasttests von `libm` und `ecvt`: alle bestanden; `test_groessen_ohne_gleitkomma` ist repariert (Vergleich innerhalb der ausgelieferten `libc.a`, `abweichungen.md`).

## 5. Merge nach `main` (Inhaber 2026-12-29)

**M1 ausgefuehrt 2026-12-30:** `main` = `b91177bf`, Tag `plus-m13`, gepusht.

**M2 ausgefuehrt 2026-12-31** (Inhaber hat Merge und Push freigegeben): Tag `plus-m16`, Kernel `plus-p11` und `plus-m16-em1024`; vor dem Merge beide Kernel frisch gebaut, bytegleich.

Zwei Meilensteine: **M1** nach C8 (entschieden, mit Push), **M2** nach E3b (vorgeschlagen, vorher nachfragen).  Immer `--no-ff`, kein Squash, kein Rebase: die Plaene
zitieren Commit-Hashes, und die Historie des Umbaus soll Paket fuer Paket erhalten bleiben.

1. Voraussetzung: C8 vollstaendig abgenommen, auch die nachzuholende Regression in `a5120emu`.
2. `git fetch`; aktuelles `main` mit `--no-ff` in `plus-plattenbau` holen (Stand 2026-12-29: zwei Platinen-Commits `73b2a333`, `66bd3206`, Probe-Merge ohne Konflikt).
3. Dort `./mk test`, Host-Bau beider Kernel bytegleich zu den ausgelieferten, betroffene EM1024-Tests.
4. `git merge --no-ff plus-plattenbau` auf `main`.  `main` ist im Worktree `../mutos8k` ausgecheckt: dort muss der Baum sauber sein und keine andere Sitzung arbeiten, sonst warten.
   Die Nachricht nennt Pakete, Kernel mit sha256 und die Abnahme.  Kontrolle: der Baum von `main` ist gleich dem von `plus-plattenbau`.
5. Annotierter Tag mit dem Namen des EM1024-Kernels (voraussichtlich `plus-m13`), danach `main` und den Tag pushen; die zwei Platinen-Commits gehen mit.
6. `plus-plattenbau` bleibt bis M2 als Arbeitszweig und wird erst danach geloescht.
