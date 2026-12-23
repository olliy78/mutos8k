# `mutos-plus`: Stand und naechste Schritte (Uebergabe, 2026-12-19; Umbau Plan 66 nachgetragen 2026-12-21)

Einstieg fuer eine neue Sitzung.  Alles nur im Emulator gemessen, **nichts an echter Hardware**.  Massgeblich sind die Stand-Tabellen der Plaene;
hier nur Ueberblick, Reihenfolge und offene Entscheidungen.  Was MUTOS-plus fuer den Anwender anders macht: `mutos-plus/doc/neuerungen.md`.

## 1. Stand

**Umbau Plan 66 (2026-12-21):** Es gibt keinen Zweig `mutos-plus` mehr.  MUTOS-plus liegt auf `main` im Ordner `mutos-plus/` (nur Abweichungen
vom Original, Unveraendertes aus `mutos8000/`); Werkzeuge waehlen das System ueber `MUTOS_SYSTEM=plus` (Skripte unter `tools/plus/` von selbst),
`doc/plan/66_umstrukturierung.md`.  Der letzte Stand des alten Zweigs ist das Tag `vor-umbau-plus` (`de71937`).  Abnahme nach dem Umbau:
Gastbau ergibt wieder `plus-l4kopt` (sha256 `6e38118d...`), kregress Stufe 3 mit Lagekontrolle gruen, `mutoscpa --check` gruen; die CP/A-Suite
lief nicht erneut (kein Code geaendert).  Push nur auf Auftrag.

**Standardkernel:** `mutos-plus/disks/gebaut/mutos_1216.plus-l4kopt` (nicht eingecheckt; `gastbau.py bauen --arbeit DIR` erzeugt ihn neu, sha256 `6e38118d...`,
35 328 B).  Text + Daten 35 016 B, BSS-Ende CAB4, fester Block ab E672, Plattenpostfach E838, **Reserve 7 102 B** (`speicher_seg0.md` §10b).
Kennung `MUTOS-PLUS 1.0 3` (Faehigkeit 3 = Empfang blockweise).  Der vorige Kernel `plus-l1kopt` (Faehigkeit 2) bleibt fuer die Gegenproben mit
altem `mutoscpa` (`K1520_PLUS_KERNEL_ALT`).

**Gasttests:** `MUTOS_SYSTEM=plus K1520_PLUS=1 K1520EMU=/home/olliy/projects/a5120emu K1520_PLUS_KERNEL=.../mutos-plus/disks/gebaut/mutos_1216.plus-l4kopt
K1520_PLUS_KERNEL_ALT=.../mutos-plus/disks/gebaut/mutos_1216.plus-l1kopt`; ohne diese Variablen ueberspringen die Gasttests.

**Letzte Abnahme (2026-12-19, Kernel `plus-l4kopt`):** Stufe 0 597 bestanden; Stufe 2 gleich; Stufe 3 mit Lagekontrolle gleich, `f8lage` rot wie
verlangt (`kregress.md`, Nachtrag L4); CP/A-Suite `tests/test_plus_cpa_*.py` 223 bestanden (2:47 h).

**Erledigt seit der letzten Uebergabe (2026-12-15):** Plan 64 U2-U6 (Gleitkomma-Emulator im Kernel, `libm`); Plan 62 O0-O4 und O8 (Quelleinsparungen,
`c2xkopt`, Profilregel fuer neue Module); Plan 65 L0-L4 (Schalter FDDRV/NLP/NTTY, tty2 auf Kanal B, `getty` auf tty1/tty2, schneller Empfangsweg,
8 Bit, RTS/CTS); drei kleine Fehler (`c1` long-Schiebung, `ecvt`, Host-Test); Entscheidungen zu Plan 50, 51, 56 (in den Plaenen eingetragen).

## 2. Naechste Schritte (Reihenfolge des Projektinhabers 2026-12-18)

**Geaendert 2026-12-22:** zuerst Punkt 3 (RTC, **erledigt**), dann Punkt 4 (GIDE, **P1 bis P6 erledigt**), beide vom Zweig `plus-rtc-gide` nach `main` uebernommen;
jetzt **Plan 67** (Bau und Tests auf der Festplatte: **H1 bis H3 erledigt**, der Kernelbau laeuft dort als Vorgabe; offen H4 Programmbau, H5 Tests; `plan/67_bau_auf_festplatte.md`; Auftrag 2026-12-22), dann Plan 65 L5/L6, dann Plan 61.  Kernel: `mutos_1216.plus-p5` (sha256 `a1f3d4c1...`, Kennung `MUTOS-PLUS 1.0 4`, Reserve 5 938 B).
**Abnahme vor dem Merge (2026-12-22):** kregress Stufe 3 gruen (`kregress.md`, letzter Abschnitt); CP/A-Suite `voll` 230 bestanden, 0 Fehler, 1 uebersprungen
(`k65`: alter Kernel K6.2c nicht vorhanden).  An echter Hardware nichts geprueft.

1. **Plan 65 L5** (`cu`/`uucp` aus V7, `kermit`): vor dem Bau von `kermit` eine kleine V7-Fassung suchen und bewerten (Groesse, Lizenz) und den
   Projektinhaber entscheiden lassen.  `cu`/`uucp` gegen einen Host-Partner ueber X6 (Pruefstand `tools/plus/seriell_datei.py`, Telnet BINARY).
2. **Plan 65 L6** (Abschluss): Doku (`seriell.md`, `abweichungen.md`, `cpa.md`, **`m8kcfg_bedienung.md`: neue Abfrage tty1-Handshake N/R fehlt noch**),
   Hardware-Pruefliste (IFSS, Wickelverbindung X8-X9), Stufe 3, `test_plus_cpa*`.
3. **Plan 50 RTC** (Klasse "Uhr", BCD roh aus `mutos_io`, Umrechnung im Kernel, keine Zeitzonenumrechnung, `date` vierstellig).
4. **Plan 51 GIDE** (P1 entschieden: Typ 4, 8 Einheiten, `/` + Swap, `/usr2`, `/mnt/rk0..3`; erledigt, Start ohne Diskette: `m8kcfg_bedienung.md` §4b).
5. **Plan 61 EM1024** ab M1.
6. Plan 62 O5-O7 nur bei Platzbedarf.  **Platz:** Abstand zum geschaetzten Bedarf EM1024 + RTC + GIDE (6,5 KB) nur noch rund 0,6 KB; vorgemerkte
   Reduzierungen `seg0_studie.md` Nr. 5 (Init-Code als Puffer, erste Wahl) und Nr. 6 (`i_addr` packen, letzte Reserve).

Daneben: Plan 53 B3-B6 (neue `libc.a` mit `ecvt`/`gcvt`/`modf`, neuer `c1`, `libm` auf die Disketten; `libc.a` vor dem `c1`; danach den fpanw-Test
`test_libc_modf_ab_2hoch63_gibt_sigfpt_bekannt_bis_u6` anpassen), Plan 56 Reste, Plan 55 (`man`).  Diskettensatz fuer die echte A5120.16 (ohne GIDE)
an einem Meilenstein; erst danach das Emulatorprojekt aktualisieren.

## 3. Offene Entscheidungen

* **Kernel neuer als Lader und `mutoscpa` -- erledigt (Entscheidung des Projektinhabers und Umsetzung 2026-12-22):** `M8KBOOT` lehnt einen Kernel ab, dessen
  Faehigkeitsziffer ueber `MAXCAP` (`m8kboot.mac`, jetzt 4) liegt oder dessen Kennung keine brauchbare Ziffer hat (`KERNEL TOO NEW`).  Bekannte aeltere duerfen
  Sonderbehandlungen bekommen.  **Regel:** jede Aenderung am Protokoll Kernel/`mutoscpa` erhoeht die Ziffer in `low.s` **und** `MAXCAP`; ein Host-Test
  (`tests/test_plus_cpa_version.py`) faengt den vergessenen Lader.
* `kermit`-Fassung (L5).
* TZ/Sommerzeit in `ctime`: zurueckgestellt (Plan 50).

## 4. Arbeitsweise (gilt weiter)

* Sonnet-5.5-Agenten je Paket, auch mehrere zugleich (getrennte Dateien bzw. eigener Worktree unter `work/`, Commit nur mit eigenen Pfaden); ich pruefe
  jedes Ergebnis selbst nach (eigener Gastbau, Stufen, Suite) und uebernehme per cherry-pick.  Agenten **zwischendurch dokumentieren und committen lassen**
  (Auftrag des Projektinhabers 2026-12-18), nicht stundenlang sammeln.  Bei Rate-Limit mit SendMessage fortsetzen.
* Kein Push ohne Auftrag.  Arbeit auf `main` oder auf kurzen Vorhabenzweigen, die nach `main` zurueckgehen (Plan 66).  Korrekturen der
  Rekonstruktion gehoeren nach `mutos8000/`.  Nicht `git add -A`, kein stash/reset.
* Kernelstaende: nach jeder Aenderung Stufe 1, vor dem Commit Stufe 2, vor Merge/Auslieferung Stufe 3 allein auf dem Rechner (`kregress.md`).
  Nur ein Stufe-1/2-Lauf zugleich.  Warten mit `timeout N tail --pid=<eigene PID>`, nie mit `pgrep`-Schleifen.
* Jede BSS-Aenderung verschiebt die Lagekontrolle `f8lage`: der Bau meldet es (`gastbau.pruefen`), dann `KREG_PAD` neu waehlen
  (`gastbau.lage_kollision`) und den Waechter in `tests/test_plus_kregress.py` nachziehen.
* **CP/A-Suite** (Projektinhaber 2026-12-22): parallel mit `python3 -I tools/plus/cpa_suite.py --work DIR [--auswahl kurz|voll]`.  `kurz` (Vorgabe) laesst die langen
  Datendiskettentests `k63`/`k64` aus; **`voll` ist Pflicht** nach Aenderungen am Plattenweg (`mutoscpa`, Kernel `rk bio alloc iget nami rdwri sys3`) oder an den
  Dateisystemwerkzeugen und vor Merge oder Auslieferung.  Die Zusammenfassung nennt Ausgelassenes.
* Serielle Pruefungen: Echo ist bei voller Geschwindigkeit kein Beweis (V7 verwirft Echo bei voller Ausgabeschlange); Beweis ist `dd` in eine Datei
  und `cmp`.  Telnet zum Emulator nur mit BINARY-Aushandlung (sonst fehlen NUL-Bytes).  `getty` setzt `length 24` (Seitenanhalt); `stty length 0`.
* Platz in `mutoscpa`: Segmente 9000H/9400H/A400H/B936H/BF40H/C8B6H; Empfangsringe C200H/C400H, Stapel ab C600H (gemessen 58 B tief, 694 B frei).
