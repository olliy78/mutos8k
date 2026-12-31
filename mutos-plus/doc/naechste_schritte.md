# `mutos-plus`: Stand und naechste Schritte (Uebergabe 2026-12-27)

**Ueberholt (Stand 2026-12-31: `plus-m16`): Einstieg ist jetzt `plan/73_medien_installation.md`; dieses Dokument wird dort in AP 0 nachgezogen.**

Einstieg fuer eine neue Sitzung.  Alles nur im Emulator gemessen, **nichts an echter Hardware**.  Massgeblich sind die Stand-Tabellen der Plaene;
hier nur Ueberblick, Reihenfolge und offene Punkte.  Was MUTOS-plus fuer den Anwender anders macht: `neuerungen.md`; jede Abweichung: `abweichungen.md`.

## 1. Stand

**Plan 61 (zwei Kernel) und Plan 68 (Speicher der Programme) sind umgesetzt.**  Zwei Kernel aus denselben Quellen: `MUTOS.SYS` (EM256) und `MUTOS1M.SYS` (EM1024 mit Mapper,
`gastbau.py bauen --ziel em1024`).  Ergebnisse `em1024.md` §5 bis §24.  Offen: echte Karte, CP/A-Suite `voll`
auf dem Endstand (zuletzt in M2; die U880-Seite und der EM256-Kernel sind seither unveraendert).

| Was | Wert |
|---|---|
| Zweig | `plus-plattenbau` (Worktree `/home/olliy/projects/mutos8k-plus`), geht nach `main` zurueck |
| Kernel EM256 | `mutos-plus/disks/gebaut/mutos_1216.plus-p7`, sha256 `fe216f6c4b27...` (nicht eingecheckt) |
| Kernel EM1024 | `mutos-plus/disks/gebaut/mutos_1216.plus-m7-em1024`, 46 592 B, sha256 `36a7385258014b8d...`, Reserve 2 428 B (nicht eingecheckt) |
| Baukernel | `mutos-plus/disks/gebaut/mutos_1216.plus-p6` (nicht eingecheckt; `tools/plus/gastbau.py bauen --arbeit DIR` erzeugt ihn), 36 352 B, sha256 `c65972150dee84369cd3285a0b00089d8796913127d0151b6a3a96693a989926` |
| EM1024 vor Plan 68 | `mutos_1216.plus-p6-em1024`, 36 864 B, sha256 `85134ac4099aa52b...`; Gegenproben `slot4 swapseg physseg f9` in `work/plan61/t7/kern` (= `K1520_PLUS_EM1024DIR`, sonst mit `gastbau.py --ziel em1024 --var` neu bauen) |
| Kennung | `MUTOS-PLUS 1.0 4` (4 = Wurzel auf der Festplatte); `MAXCAP` im Lader 4 |
| Segment 0 (EM256, `plus-p6`) | BSS-Ende CF44, fester Block ab E672, Postfach E838, **Reserve 5 934 B** (`speicher_seg0.md` §10f) |
| Gegenproben | `plus-l1kopt` (Faehigkeit 2) als `K1520_PLUS_KERNEL_ALT`; `plus-p5` = letzter Stand **mit** dem Fehler F9 |

### 1.1 Abgeschlossen am 2026-12-22 und 2026-12-23

| Paket | Ergebnis | Doku | Commit |
|---|---|---|---|
| Plan 50 RTC | Uhr wird beim Start gelesen und mit `date` gestellt | `plan/50_rtc.md` | auf `main` |
| Plan 51 GIDE P1-P6 | Wurzel, Swap und `/usr2` auf der Festplatte, Start ohne Diskette | `plan/51_festplatte.md`, `m8kcfg_bedienung.md` §4a/4b | auf `main` (`2789f92`) |
| Plan 67 H1-H3 | Kernelbau auf der Festplatte ist Vorgabe | `gastbau.md` §20, `plan/67_bau_auf_festplatte.md` | `b021714` |
| Plan 67 H4/H5 | Programmbau mit `--hd`; bestehende Tests bewusst nicht umgestellt | Plan 67 §7, §8 | `2834ba6` |
| Plan 65 L5 | `cu`, `uucp` (V7), Diskette `v7erg4` | `seriell.md` §3 | `d5e2739` |
| Plan 65 L5 | `gkermit` (G-Kermit 2.01, **GPL nur fuer den Ordner**), Quellen gehen ins Release-Zip | `seriell.md` §3.4, `HERKUNFT` im Ordner | `5344f47` |
| Plan 65 L6 | Doku, Pruefliste fuer die echte Maschine | `seriell.md` §4 | `081958d` |
| Plan 61 M1 | `tools/plus/messung.py`, Basislinie auf 256 KB | `em1024.md` §2 | `20aeea8` |
| **Fehler F9** | `exec` unter Swaplast zerstoerte das neue Programm (steckt im Original); behoben mit `plus-p6` | `doc/system/bekannte_fehler.md` F9 | `926ad9d` |

### 1.2 Abnahme von `plus-p6`

| Pruefung | Ergebnis |
|---|---|
| kregress Stufe 1 / Stufe 2 | 26 / 63 Tests, 0 Abweichungen |
| Bau auf Festplatte gegen `--diskette` | bytegleich |
| Hosttests beide Systeme | gruen; `test_em1024mmu_netzgleich` erst nach dem Hereinholen von `origin/main` (`4a5eb99`) |
| `test_plus_swapexec.py` (F9) | mit `plus-p6` 3 bestanden, mit `plus-p5` 2 rot wie verlangt |
| kregress Stufe 3 mit Lagekontrolle | Kandidat 100, vier Lagevarianten je 44 Tests, 0 Abweichungen; Kontrolle `f8lage` rot wie verlangt (`kregress.md`, letzter Abschnitt) |
| CP/A-Suite `voll` | 58 Minuten; 229 bestanden, 1 uebersprungen (`k65`: alter Kernel K6.2c fehlt), 1 rot (`f1`): der Emulatorbau scheiterte, weil eine andere Sitzung ab 12:09 die EM-Karte in `../a5120emu` aenderte.  Die in dieser Zeit laufenden Module `f1 k66 l2 lader` auf einem festen Emulatorstand (`cae5092b`) wiederholt: 46 bestanden, 0 Fehler.  Damit jeder Test gruen |

Der Baukernel (`tools/plus/hdrun.py` `BAUKERNEL`) ist seit 2026-12-23 `plus-p6`.

## 2. Naechste Schritte

**Plan 68 ist umgesetzt (K0 bis M7, 2026-12-26)**, M6 entfaellt nach Messung: Speicher in Seiten, geteilter und getrennter Text, Overlays, `ex`/`vi`, `csh`, `hack`, neun Grundprogramme als `E810`
(`plan/68_prozessspeicher.md` §11, `em1024.md` §11 bis §24).  Kernel: Tabelle in §1.  Offen aus Plan 68: FM-Fassungen von `m1erg1`..`m1erg4` im Gast, echte Hardware.

**Plan 71 B erledigt (2026-12-27):** FM-Disketten, `as`/`ld`-Fehler, Signalmeldung in `cc`, `sigret`/`ptrace` im EM256 (Kernel `plus-p8`).  Offen aus Plan 68 damit nur die echte Hardware.

1. Zuerst `sleep`/`longjmp` der libc (§3), dann **Plan 69** (`plan/69_jobsteuerung.md`, Entwurf): Jobsteuerung (`Strg-Z`, `fg`, `bg`) fuer `csh` und `vi`.
   **Behoben in Plan 71 A2** (`abweichungen.md`); betroffen waren `ls`, `adb`, `uucico`, `hack`, sie werden in A3 neu gebaut.  Stand davor:
   Ebenfalls danach, eigenes Paket **`c1`-Fehler**: ein Funktionsergebnis als Faktor oder Dividend (`f(x) * 3`, `v * f(x)`, `f(x) % n`, `c *= f()`, `c /= f()`) wird aus dem falschen
   Register genommen (*gemessen* mit dem Original-`c1` auf dem Host).  In `ex`, `hack` und `csh` umgangen; der Kernel enthaelt das Muster nicht (Quellensuche).  Verdaechtig: `dc` (`dc1.c`, `dc2.c`, `dc3.c`),
   `uuclean.c:52`, `uucico/pk1.c:366`, `gkermit.c:631`, `dd.c:407`, `ls.c:423`, `adb/output.c:263`; ob dort falscher Code entsteht, ist nicht geprueft.  Im plus-`c1` beheben, betroffene Programme neu bauen.
   Dazu `times` in der libc: gibt `EFAULT` nicht weiter.
2. **Erledigt (Plan 71 A3):** `libc`/`c1`/`libm` und Neubinden; aus Plan 53 offen: B2a Schritt 3, B3 bis B5, Rest von B6.  Stand davor:
   Daneben: Plan 53 B3-B6 (neue `libc.a` mit `ecvt`/`gcvt`/`modf`, neuer `c1`, `libm` auf die Disketten; `libc.a` vor dem `c1`; danach den fpanw-Test
   `test_libc_modf_ab_2hoch63_gibt_sigfpt_bekannt_bis_u6` anpassen), Plan 56 Reste (`cron`/`at`, `mail`, `awk`, ...), Plan 55 (`man`).
   **Plan 70** (`plan/70_4mb_8mhz.md`, Entwurf 2026-12-27): EM1024 mit 4 MB und 8 MHz.
   **Reihenfolge und Stand aller Pakete: `plan/71_fahrplan.md`** (ersetzt die Reihenfolge dieses Abschnitts).
3. Plan 62 O5-O7 nur bei Platzbedarf; vorgemerkte Reduzierungen: `seg0_studie.md` Nr. 5 (Init-Code als Puffer, erste Wahl) und Nr. 6 (`i_addr` packen).
4. Diskettensatz fuer die echte A5120.16 (ohne GIDE) an einem Meilenstein; erst danach das Emulatorprojekt aktualisieren.

## 3. Offene Punkte

* **Emulator:** die volle Regression von `a5120emu` lief vor dem letzten Merge (N5); auf `daacf324`/`a0209767` nur eine Auswahl.
* **EM256-Kernel, Schutzluecken** (*gelesen*, nicht getestet; fuer EM1024 in Plan 68 M4a behoben): `sigret` uebernimmt FCW und PC ungeprueft vom Benutzerstapel, auch ueber
  `backup` nach einer Segmentverletzung; `ptrace` liest `regloc[]` 8 Bytes ueber das Ende hinaus.  Im EM256 zu beheben kostet Text; nach Plan 68 entscheiden.
* **Behoben in Plan 71 A1 (2026-12-27), wirkt nach dem Neubinden (A3)** -- der folgende Punkt und sein Unterpunkt:
* **libc, `longjmp`** (*gemessen* in Plan 68 M4c, `em1024.md` §20): SP wandert je Ruecksprung um einige Byte, und nach einem Signal in `kill` oder `signal` sind die Registervariablen des
  `setjmp`-Rufers unbrauchbar.  Fuer Overlayprogramme ist der erste Fehler in `ovl.o` behoben; die libc von plus nach Plan 68 (danach alle Programme mit `longjmp` neu binden).
  **Folge in jedem Programm mit `sleep`:** nach der Rueckkehr steht der Handler von `SIGALRM` auf 0100 und ein Wecker auf 418 s (`em1024.md` §24); daher zuerst beheben.
* **`c2`-Abbruch auf EM256** (`cc -O ld.c` auf `plus-p6`, einmal gemeldet): nicht wiederholbar (`em1024.md` §20).  `cc` sollte die Signalnummer mit ausgeben, damit ein naechster Fall auswertbar ist.
* **V7-Verdraengung:** von vielen dauernd rechnenden Prozessen gleicher Prioritaet kann einer beliebig lange nicht laufen (`em1024.md` §9.1), Originalverhalten, nicht geaendert.
* `kregress.py soll --test NAME` erzeugt falsche Sollwerte: nur aus vollen Laeufen aufnehmen.
* `test_plus_mapprobe.py` endete einmal unter Parallellast mit rc=1 (Wiederholung gruen), Ursache ungeklaert.
* **Echte Hardware:** nichts geprueft.  Serielle Leitungen: `seriell.md` §4.
* **Nicht untersucht:** warum `uucp` (172 B/s) und `gkermit` (270 bis 370 B/s) weit unter den 960 B/s der Leitung bleiben; der Emulator ist nicht voellig
  deterministisch (0,3 %, `em1024.md` §2).
* `time` rechnet user/sys mit 60 Hz statt 50 Hz (`em1024.md` §2.3), nicht behoben.
* Mehr als 26 Hintergrundprozesse einer Shell: Prozesstabelle voll, die V7-Shell wartet endlos (`em1024.md` §2.2).
* `/home` hat nur noch rund 17 GB frei: Images der Laeufe unter `work/` nach der Auswertung loeschen.
* TZ/Sommerzeit in `ctime`: zurueckgestellt (Plan 50).
* **Regel Kernel/Lader:** jede Aenderung am Protokoll Kernel/`mutoscpa` erhoeht die Ziffer in `low.s` **und** `MAXCAP` (`m8kboot.mac`); Waechter `tests/test_plus_cpa_version.py`.

## 4. Arbeitsweise (gilt weiter)

* **Arbeitsteilung (Projektinhaber 2026-12-22):** implementieren und testen macht ein Sonnet-5.6-Agent, dokumentieren und committen die Hauptsitzung; sie prueft
  jedes Ergebnis nach.  Die Pakete laufen nacheinander selbstaendig durch.  Mehrere Agenten nur auf getrennten Dateien.  Agenten committen nicht.
* **Push nur auf Auftrag.**  `git push origin HEAD:main` als Fast-Forward; `../mutos8k` (dort ist `main` ausgecheckt, eine andere Sitzung arbeitet darin) nicht anfassen.
  Korrekturen der Rekonstruktion gehoeren nach `mutos8000/`.  Nicht `git add -A`, kein stash/reset; `logs/` nicht committen.
* **Umgebung der Gasttests** (ohne sie ueberspringen sie): `MUTOS_SYSTEM=plus K1520_PLUS=1 K1520EMU=/home/olliy/projects/a5120emu
  K1520_PLUS_KERNEL=<absolut>/mutos-plus/disks/gebaut/mutos_1216.plus-p6 K1520_PLUS_KERNEL_ALT=<absolut>/mutos-plus/disks/gebaut/mutos_1216.plus-l1kopt`.
  In diesem Worktree fertig in `work/version/env.sh` (nicht eingecheckt).
* **Emulator waehrend langer Laeufe festhalten:** `emu.py` baut `../a5120emu` in jedem Testprozess nach; aendert dort jemand Quellen, scheitern Tests oder laufen mit
  gemischtem Stand.  Abhilfe: `git -C ../a5120emu archive <commit> | tar -x -C work/uebergabe/emu`, dort `tools/dev.sh build` (rund 6 Minuten), dann `K1520EMU` darauf setzen.
* **Hosttests aufteilen:** Dateien mit `--ignore` der uebrigen auswaehlen, nicht als Argumente nennen; ausdruecklich genannte Dateien umgehen den Systemfilter in `conftest.py`.
* **Kernelstaende:** nach jeder Aenderung Stufe 1, vor dem Commit Stufe 2, vor Merge oder Auslieferung Stufe 3 **allein auf dem Rechner** (`kregress.md`) und einmal
  der Bau mit `--diskette` im Bytevergleich.  Nur ein Stufe-1/2-Lauf zugleich.  Warten mit `timeout N tail --pid=<eigene PID>`, nie mit `pgrep`-Schleifen.
* **Nach dem Merge eines neuen Kernels** den Baukernel nachziehen: `hdrun.BAUKERNEL`, dazu `messung.PLUS_KERNEL` und die Hilfetexte in `gastbau.py`.
* Jede BSS-Aenderung verschiebt die Lagekontrolle `f8lage`: der Bau meldet es (`gastbau.pruefen`), dann `KREG_PAD` neu waehlen
  (`gastbau.lage_kollision`) und den Waechter in `tests/test_plus_kregress.py` nachziehen.
* **CP/A-Suite** (Projektinhaber 2026-12-22): parallel mit `python3 -I tools/plus/cpa_suite.py --work DIR [--auswahl kurz|voll]`.  `kurz` (Vorgabe) laesst die langen
  Datendiskettentests `k63`/`k64` aus; **`voll` ist Pflicht** nach Aenderungen am Plattenweg (`mutoscpa`, Kernel `rk bio alloc iget nami rdwri sys3`) oder an den
  Dateisystemwerkzeugen und vor Merge oder Auslieferung.  Die Zusammenfassung nennt Ausgelassenes.
* Serielle Pruefungen: Echo ist bei voller Geschwindigkeit kein Beweis (V7 verwirft Echo bei voller Ausgabeschlange); Beweis ist `dd` in eine Datei
  und `cmp`.  Telnet zum Emulator nur mit BINARY-Aushandlung (sonst fehlen NUL-Bytes).  `getty` setzt `length 24` (Seitenanhalt); `stty length 0`.
* Platz in `mutoscpa` und `M8KBOOT`: `em1024.md` §3.2 (gemessen 2026-12-23).
