# `mutos-plus`: Stand und naechste Schritte (Uebergabe 2026-12-31, `plus-m16`)

Einstieg fuer eine neue Sitzung.  Alles nur im Emulator gemessen, **nichts an echter Hardware**.  Massgeblich sind die Stand-Tabellen der Plaene;
hier nur Ueberblick, Reihenfolge und offene Punkte.  Was MUTOS-plus fuer den Anwender anders macht: `neuerungen.md`; jede Abweichung: `abweichungen.md`.
Der Verlauf bis Plan 68 steht in der Git-Historie dieser Datei.

## 1. Stand

Plan 71 (Fahrplan nach Plan 68) ist abgeschlossen: Speicher in Seiten, 4 MB und 8 MHz, Plattencache, Jobsteuerung, neue libc und Werkzeugkette, V7-Ergaenzungen.
Zwei Kernel aus denselben Quellen: `MUTOS.SYS` (EM256) und `MUTOS1M.SYS` (EM1024 mit Mapper, 1 und 4 MB).

| Was | Wert |
|---|---|
| Kernel EM256 | `mutos-plus/disks/gebaut/mutos_1216.plus-p11`, 36 864 B, sha256 `e5a5198eadf8...`, BSS-Ende D12C, Reserve 5 446 B |
| Kernel EM1024 | `mutos-plus/disks/gebaut/mutos_1216.plus-m16-em1024`, 54 272 B, sha256 `41f9e3e8dea2...`, BSS-Ende D6A0, Reserve 4 050 B |
| Baukernel | `plus-p11` seit 2026-12-31 (`hdrun.BAUKERNEL`, `messung.PLUS_KERNEL`), davor `plus-p6`; Nachweis: `gastbau.md` §20 |
| Plattenabbild | `mutos-plus/disks/gebaut/cpa/wurzel_start_2026-12-31_m16.img.gz`; Bau: §1.1 |
| Kennung | `MUTOS-PLUS 1.0 4` (4 = Wurzel auf der Festplatte); `MAXCAP` im Lader 4 |
| Abnahme beider Kernel | `kregress.md`, Abschnitte zu Plan 71 S1 und T1 |
| Alte Kernel, die Tests brauchen | `plus-p6` (ohne Exporttabelle, vor Plan 68), `plus-k0-em1024`, `plus-p5` (letzter Stand mit F9), `plus-l1kopt` (Faehigkeit 2, `K1520_PLUS_KERNEL_ALT`), `plus-m12-em1024` und `plus-p10` (`test_plus_e3a.py`) |

`disks/gebaut` ist nicht eingecheckt.  Neu bauen: `python3 -I tools/plus/gastbau.py bauen --host --ohne-ablage --ziel em256|em1024 --arbeit DIR`.

### 1.1 Plattenabbild neu bauen

```
G=mutos-plus/disks/gebaut
python3 -I tools/disks/bau_wurzel_platte.py --ziel DATEI.img.gz --startfaehig --kernel $G/mutos_1216.plus-p11 \
    --kernel-em1024 $G/mutos_1216.plus-m16-em1024 --ergaenzungen --programme-em1024 mutos-plus/arbeit/em1024-e3b
```

*Gemessen* 2026-12-31: bytegleich zu `wurzel_start_2026-12-31_m16.img.gz`.  `mutos-plus/arbeit/em1024-e3b` (`csh`, `ex`, `hack` aus Plan 71 E3b, nicht eingecheckt) ist die
gesicherte Kopie von `mutos8k-e2/work/e3b/prog`; die Vorgabe `mutos-plus/arbeit/em1024` enthaelt noch den aelteren Stand vom 2026-12-27.

## 2. Naechste Schritte

1. **Plan 73** (`plan/73_medien_installation.md`): Installationsmedien und erster Lauf auf echter Hardware.  AP 0 erledigt; weiter mit AP 1, vor AP 2 die Fragen F1 bis F5 an den Inhaber.
2. Plan 53 B2a Schritt 3, B3 bis B5, Rest von B6.
3. Plan 62 O5 bis O7 nur bei Platzbedarf; vorgemerkt: `seg0_studie.md` Nr. 5 (Init-Code als Puffer, erste Wahl) und Nr. 6 (`i_addr` packen).

## 3. Offene Punkte

* **Echte Hardware:** nichts geprueft.  Serielle Leitungen: `seriell.md` §4; Karte EM1024: `../../em1024mmu/doc/offen.md`.
* `cc -O`: fuer `awklx`, `bc` und `dc1` reicht dem `c2` der Speicher nicht; `cc` meldet es und nimmt den unoptimierten Code (`abweichungen.md`).
* `c2`-Abbruch auf EM256 (`cc -O ld.c` auf `plus-p6`, einmal gemeldet): nicht wiederholbar (`em1024.md` §20).
* Mehr als 26 Hintergrundprozesse einer Shell: Prozesstabelle voll, die V7-Shell wartet endlos (`em1024.md` §2.2).
* `time` rechnet user/sys mit 60 Hz statt 50 Hz (`em1024.md` §2.3), nicht behoben.
* TZ/Sommerzeit in `ctime`: zurueckgestellt (Plan 50).
* `kregress.py soll --test NAME` erzeugt falsche Sollwerte: nur aus vollen Laeufen aufnehmen.
* `test_plus_mapprobe.py` endete einmal unter Parallellast mit rc=1 (Wiederholung gruen), Ursache ungeklaert.
* **Nicht untersucht:** warum `uucp` (172 B/s) und `gkermit` (270 bis 370 B/s) weit unter den 960 B/s der Leitung bleiben; der Emulator ist nicht voellig
  deterministisch (0,3 %, `em1024.md` §2).
* `/home` hat rund 19 GB frei (2026-12-31): Images der Laeufe unter `work/` nach der Auswertung loeschen.
* **Regel Kernel/Lader:** jede Aenderung am Protokoll Kernel/`mutoscpa` erhoeht die Ziffer in `low.s` **und** `MAXCAP` (`m8kboot.mac`); Waechter `tests/test_plus_cpa_version.py`.

## 4. Arbeitsweise (gilt weiter)

* **Arbeitsteilung (Projektinhaber 2026-12-22):** implementieren und testen macht ein Sonnet-5.6-Agent, dokumentieren und committen die Hauptsitzung; sie prueft
  jedes Ergebnis nach.  Die Pakete laufen nacheinander selbstaendig durch.  Mehrere Agenten nur auf getrennten Dateien.  Agenten committen nicht.
* **Push nur auf Auftrag.**  `git push origin HEAD:main` als Fast-Forward; `../mutos8k` (dort ist `main` ausgecheckt, eine andere Sitzung arbeitet darin) nicht anfassen.
  Korrekturen der Rekonstruktion gehoeren nach `mutos8000/`.  Nicht `git add -A`, kein stash/reset; `logs/` nicht committen.
* **Umgebung der Gasttests** (ohne sie ueberspringen sie): `MUTOS_SYSTEM=plus K1520_PLUS=1 K1520EMU=/home/olliy/projects/a5120emu
  K1520_PLUS_KERNEL=<absolut>/mutos-plus/disks/gebaut/mutos_1216.plus-p11 K1520_PLUS_KERNEL_ALT=<absolut>/mutos-plus/disks/gebaut/mutos_1216.plus-l1kopt`.
  Dazu die EM1024-Variablen (`K1520_E831_KERNEL` und andere); in diesem Worktree fertig in `work/s1/env.sh` (nicht eingecheckt).
* **Emulator waehrend langer Laeufe festhalten:** `emu.py` baut `../a5120emu` in jedem Testprozess nach; aendert dort jemand Quellen, scheitern Tests oder laufen mit
  gemischtem Stand.  Abhilfe: `git -C ../a5120emu archive <commit> | tar -x -C work/uebergabe/emu`, dort `tools/dev.sh build` (rund 6 Minuten), dann `K1520EMU` darauf setzen.
  Ist der Emulator nicht aktuell gebaut, **zuerst einmal `../a5120emu/tools/dev.sh build`**, dann erst Laeufe nebeneinander starten: gleichzeitige Nachbauten zerstoeren sich gegenseitig (*gemessen* 2026-12-31).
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
