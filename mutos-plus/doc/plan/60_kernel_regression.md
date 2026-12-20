# Plan 60: Regressionstests fuer den Kernel (`mutos-plus`)

Stand 2026-12-11.  Gilt nur im Branch `mutos-plus` (Regeln Plan 47 §2).  Auftrag des Projektinhabers 2026-12-11: ein Regressionssatz, der den
funktionalen Ist-Stand des Kernels abprueft, Kernelaenderungen absichert und mit jeder Erweiterung (Plaene 50, 51, 53, ...) waechst.
Umsetzung spaeter je Arbeitspaket durch einen Sonnet-5.5-Agenten (Regeln §7).  Aussagen sind *gemessen*, *abgeleitet* oder *Annahme*.

## 1. Anlass

* Anstehende Kernelaenderungen: Uhr (Plan 50), Festplatte (Plan 51), Fehlerbereinigung (Plan 53 B4/B5), weitere `M8KCFG`-Typen.
* Plan 54d hat gezeigt (gemessen, `mutos-plus/doc/gastbau.md` §16/§17): ein latenter V7-Fehler (`wakeup()`, F8) wird erst sichtbar, wenn sich nur die
  **Lage** der BSS verschiebt -- ohne jede Codeaenderung.  Gefunden hat ihn zufaellig der Swap-Lasttest.  Der Satz muss solche Fehler gezielt treffen.
* Bestand (abgeleitet aus `tools/plus/gastbau.py` `TESTS`/`bewerten`, `tests/test_plus_*.py`): die Arbeitstests b1..b11 + `pstat -p/-i/-f`
  pruefen vor allem "Shell, `cc`, `ls`, `ps` laufen"; Prozessverwaltung, Signale, Pipes, Dateisystemgrenzen, Fehlerpfade und Einhaengen sind nicht
  gezielt geprueft.  Dazu kommen Einzelwaechter mit eigenem Aufbau (K6.5 Swap, K8 Wurzelpruefung, F5 Formatieren, Fixpunkt), jeder mit eigenem Boot.

## 2. Grundsaetze

1. **Differenztest gegen den Originalkernel.**  Der Ist-Stand ist das Verhalten des **originalen `mutos_1216`**, gestartet ueber CP/A
   (`cpa_lauf.boot`, laeuft heute, `test_plus_cpa_lang.py`).  Jeder Test hat eine eingecheckte **Soll-Ausgabe**, aufgenommen mit dem Originalkernel.
   Ein geaenderter Kernel muss dieselbe (normalisierte) Ausgabe liefern.  Gewollte Unterschiede (Bootmeldung, `uname`, `swplo`/`nswap` bei Typ 3,
   behobene Fehler F4/F5/F7/F8 ...) stehen als **eigene Soll-Datei je Kernelstand** mit Begruendung und Verweis auf `mutos-plus/doc/abweichungen.md`.
2. **Ein Boot, viele Tests.**  Der Boot kostet Wanduhr; Tests laufen als Folge von Shellbefehlen in **einer** Gastsitzung
   (`gast_befehle`/`gastlauf.lauf`, Marken `fertigN`).  Ein Test darf den Folgenden nicht stoeren (eigenes Verzeichnis, aufraeumen).
3. **Testprogramme vorgebaut.**  Kernelnahe Pruefungen brauchen kleine C-Programme (Systemaufrufe direkt, Rueckgabewert und `errno` ausgeben).
   Sie werden **einmal im Gast** mit dem Original-`cc` gebaut und als Binaerdatei eingecheckt (`fertig/NAME.bin` + `NAME.quelle` mit sha256 der Quelle,
   wie `tools/userspace/erg.py`); ein Schnelltest prueft, dass Quelle und Binaerdatei zusammenpassen.  So kostet ein Lauf keine Uebersetzungszeit.
   `cc` selbst bleibt als Test (b4, b8, b9), denn er belastet Kernel und Platte stark.
4. **Ausgabe ist Text, Vergleich auf dem Host.**  Jedes Testprogramm schreibt eine Zeile je Pruefung (`name: ok` oder `name: rc=-1 errno=12`).
   Normalisierung auf dem Host vor dem Vergleich: Uhrzeiten, Prozessnummern, Kerneladressen in `ps`/`pstat` (Spalten maskieren), Laufzeiten.
   Nichts anderes wird maskiert -- lieber eine weitere Soll-Datei als ein zu grosszuegiges Muster.
5. **Stufen nach Kosten** (§4).  Stufe 1 laeuft nach **jeder** Kernelaenderung, Stufe 2 vor jedem Commit eines Kernelstands, Stufe 3 vor einem Merge/Auslieferungsstand.
6. **Wachsen mit jeder Erweiterung.**  Jede kuenftige Kerneländerung bringt mindestens einen Test in den Katalog (§6); ein gefundener Fehler wird
   **zuerst** als roter Test aufgenommen, dann behoben.
7. **Nachweis der Wirksamkeit.**  Der Satz wird gegen absichtlich verdorbene Kernel geprueft (AP R7): ein Regressionssatz, der nichts findet, beweist nichts.

## 3. Grundumfang (Testkatalog, Gruppen)

Kernelgroessen, gegen die die Grenztests laufen (gemessen aus `mutos-plus/kernel/h/param.h`): NPROC 30, MAXUPRC 15, NOFILE 20, NFILE 50, NINODE 50,
NBUF 20, NMOUNT 5, NCALL 9, NSIG 17, HZ 50.  Systemaufrufe: `mutos-plus/kernel/conf/sysent.c` (64 Eintraege, davon 15 `nosys` und 3 `nullsys`, gemessen R0; R0 prueft die Zahlen).

| Gruppe | Inhalt (Grundumfang) | Stufe |
|---|---|---|
| **BOOT** | Bootmeldung, Kennzeichenkette, `uname`, Wurzel eingehaengt, Prompt innerhalb der Frist; `M8KCFG`-Tabelle wirkt (Einheiten, Swap) | 1 |
| **ALT** | b1..b11, pp, pi, pf (heutige Arbeitstests, unveraendert uebernommen) | 1 |
| **PROC** | `fork`/`exec`/`wait` mit Exitstatus; Waisen gehen an `init`; Zombie bis `wait`; `fork` bis MAXUPRC und NPROC (`EAGAIN`), danach alles wieder frei; `exec` mit grossen Argumenten; `getpid`/`getppid`-Beziehungen; `nice` | 1 |
| **SIG** | `kill` an Kind, `signal` ignorieren/abfangen/Standard, Exitstatus mit Signalnummer, `core`-Datei bei SIGQUIT, `alarm` + `pause`, Signal unterbricht `read` an Pipe (`EINTR`) | 1 |
| **PIPE** | Daten > Pipepuffer (Schreiber blockiert, Leser holt alles, Pruefsumme), Leser zu -> SIGPIPE/`EPIPE`, Schreiber zu -> EOF, Pipeketten mit 5 Gliedern | 1 |
| **MEM** | `sbrk` wachsen/schrumpfen mit Musterpruefung, Stapel wachsen (Rekursion), groesstes Programm, das noch laedt; F5 (Halde gegen Stapel) nur dokumentiert, kein Absturztest im Grundumfang | 1 |
| **FS** | anlegen/lesen/schreiben/`lseek`/`unlink`; Lochdateien; grosse Datei ueber einfach und doppelt indirekte Bloecke (Pruefsumme), `link`/`unlink`-Zaehler, `mkdir`/`rmdir`, Verzeichnis > 1 Block, `chmod`/`chown`, Zugriff verweigert nach `setuid(n)` (`EACCES`), `stat`-Felder, Zeitstempel nach `date`-Stellen | 1 |
| **GRENZ** | NOFILE (`EMFILE`), NFILE (`ENFILE` mit mehreren Prozessen), NINODE, Platte voll (`ENOSPC`, danach Loeschen und weiterarbeiten), Inodes voll | 2 |
| **MOUNT** | `mount`/`umount`, `umount` belegt (`EBUSY`), Diskettenwechsel nach `umount` (F7: alter Superblock), NMOUNT ausschoepfen | 2 |
| **DEV** | `/dev/null`, `/dev/tty`, `/dev/mem`/`kmem` (ueber `ps`/`pstat`), `/dev/lp`, Roh- gegen Blockgeraet (`dd` von `rk`/`rrk`, Pruefsumme gegen Dateiinhalt), `stty` lesen/setzen | 1 (`dd` roh: 2) |
| **SWAP** | Last ueber Speichergrenze (mehrere grosse Prozesse gleichzeitig, Ergebnisse pruefen); Typ-3-Wurzel mit Swap dahinter (heute `test_plus_cpa_k65.py`, hier einbinden statt duplizieren) | 2 |
| **KONS** | nach den schreibenden Tests: `sync`, dann `icheck`/`dcheck` (und `fsck`, Plan 45) auf jedem beschriebenen Dateisystem ohne Befund; zweiter Boot von denselben Disketten, Dateien noch da | 2 |
| **TYPEN** | Wurzel auf Typ 1, 2, 3 (je ein Boot, Teilmenge BOOT+FS+KONS) | 2 |
| **BAU** | Selbstbau-Fixpunkt (`gastbau.py fixpunkt`, heute `test_plus_selbstbau.py -k lang`) | 3 |
| **LAGE** | Lagevariation: denselben Kernel mit verschobener BSS/Daten (Auffuellung in `mutos-plus/kernel/asm/daten.c` um 2, 16, 64, 256 B) bauen und Stufe 1 + SWAP laufen lassen -- die Methode, die F8 sichtbar gemacht haette | 3 |
| **LAST** | Userspace als Last: die Gasttests der V7-Ergaenzungen (`erg.py`) und `xccalle`-Teilmenge mit dem Kandidatenkernel | 3 |

Zeitziele (*Annahme*, R4/R5 messen): Stufe 1 hoechstens 10 Min. Wanduhr (ein Boot), Stufe 2 hoechstens 45 Min. (mehrere Boots, parallel),
Stufe 3 einige Stunden (parallel, im Hintergrund).

## 4. Stufen und Aufruf

* **Stufe 0 (Host, Sekunden, ohne Marke `gast`, laeuft in `pytest -m "not gast"`):** Katalog in sich stimmig (jeder Test hat Soll-Datei je Referenz,
  Namen eindeutig, Testprogramme `fertig/` passen zur Quelle), vorhandene statische Waechter (`test_plus_selbstbau.py` statisch, `build.py --check`,
  Rundlauf ohne `-DPLUSCFG`, BSS-Ende < D256).
* **Stufe 1/2/3 (Gast):** `tools/plus/kregress.py lauf --stufe N --kernel DATEI [--referenz original|<stand>] --arbeit DIR [--nur GRUPPE,...]`,
  Exit 0 = alles gleich Soll, 1 = Abweichung, 77 = Emulator fehlt.  Bericht als Text (je Test `gleich`/`ABWEICHUNG` mit Unterschied) und JSON.
  `kregress.py soll --kernel original` nimmt die Soll-Ausgaben neu auf (nur bewusst, Diff wird committed und begruendet).
* pytest-Huelle `tests/test_plus_kregress.py`: Stufe 0 immer; Stufe 1/2 mit `K1520_PLUS=1`, Kernel aus `K1520_PLUS_KERNEL` (sonst frisch gebaut).
* Regel fuer `CLAUDE.md`/Plan 47 (nach R7): nach jeder Kerneländerung Stufe 1, vor dem Commit eines Kernelstands Stufe 2, vor Merge/Auslieferung
  Stufe 3.  Ersetzt die heutige Aufzaehlung in `mutos-plus/doc/naechste_schritte.md` §4 (Swap-Lasttest, Rundlauf, Fixpunkt, `build.py --check`).

## 5. Ablage

```
tools/plus/kregress.py          Laeufer: Katalog lesen, Disketten zusammenstellen, Gastlauf(e), normalisieren, vergleichen, Bericht
tools/plus/kregress_katalog.py  Katalog als Python-Daten (Name, Gruppe, Stufe, Befehle, benoetigte Dateien, Normalisierung, seit/Plan)
mutos-plus/userspace/kregress/src/*.c      Testprogramme (K&R, Englisch, ASCII; eine Zeile Ausgabe je Pruefung)
mutos-plus/userspace/kregress/fertig/      im Gast gebaute Binaerdateien + .quelle (sha256 der Quelle)
tests/kregress/soll/<referenz>/<test>.txt   Soll-Ausgaben (normalisiert); <referenz> = original, plus (gewollte Abweichungen)
tests/test_plus_kregress.py     pytest-Huelle
mutos-plus/doc/kregress.md            Beschreibung, Abdeckungsmatrix (Systemaufruf x Test), Messwerte, Aufnahme-Protokoll der Soll-Dateien
```

## 6. Erweiterungsregel (verbindlich fuer kuenftige Plaene)

Jeder Plan, der den Kernel aendert, enthaelt ein AP "Regression": welche Tests neu (Gruppe, Stufe), welche Soll-Dateien sich gewollt aendern
(mit Grund).  Vorgesehen (*Annahme*, Inhalt legt der jeweilige Plan fest):
* Plan 50 Uhr: Gruppe ZEIT (Zeit nach Boot aus RTC plausibel, `date` stellt RTC, zweiter Boot behaelt Zeit; `make`-Ablauf mit 1987 bleibt).
* Plan 51 Festplatte: Gruppe PLATTE (Einhaengen, grosse Datei > Diskette, Typ 4 als Wurzel, KONS auf Platte).
* Plan 53 B4/B5: je behobenem Fehler ein Test, der auf dem Originalkernel den Fehler zeigt (Soll `original` = Fehlbild, Soll `plus` = richtig).
* Neue Einheiten/Typen in `M8KCFG`: TYPEN erweitern.

## 7. Arbeitspakete

Regeln fuer die Agenten wie Plan 47 §6 (Lesen vor Handeln, nicht anfassen: `mutos8000/kernel/asm/ref/`, `tools/kernel/gesamtbau.py`, `tools/kernel/gast_as.py`,
`tools/userspace/uspace.py`, `original/`, `disks/`; Gastlaeufe im Hintergrund mit Frist = 2 x erwartete Dauer, nie mit `sleep` pollen;
Arbeitsordner `/tmp/mplus/r<N>/`, danach nur eigene Dateien entfernen; Abnahme nicht aufweichen, nach drei Anlaeufen anhalten und melden;
ein Commit je AP mit Betreff `Plan 60 R<N>: ...`, Schnelltests gruen; kein Push).  Ein Agent zugleich; ich pruefe vor dem naechsten AP.

| AP | Inhalt | Gastlauf | Abnahme |
|---|---|---|---|
| **R0** | **Bestand und Matrix:** vorhandene Kerneltests (alle `tests/test_plus_*`, `gastbau.TESTS`) mit Inhalt, Dauer, Boot-Art erfassen; Systemaufrufe aus `sysent.c` und Grenzwerte aus `param.h` gemessen auflisten; Abdeckungsmatrix (Aufruf x vorhandener Test); welche Programme fuer die Tests auf den Disketten liegen (`icheck`, `dcheck`, `dd`, `fsck`, `su`). | nein | `mutos-plus/doc/kregress.md` §1-§2 |
| **R1** | **Rahmen:** `kregress.py` + Katalog + Normalisierung + Bericht + Stufe 0; Boot ueber CP/A (`cpa_lauf`), Disketten wie `gastbau.testdateien`; Gruppe ALT (b1..pf) in den Katalog uebernehmen, `bewerten` als Uebergangsregel bis Soll-Dateien da sind. | ja, ~5 Min. | Stufe 1 (nur ALT) gruen mit Originalkernel und aktuellem Plus-Kernel; Stufe-0-Tests gruen; pytest-Huelle |
| **R2** | **Testprogramme I:** Gruppen PROC, SIG, PIPE, MEM als C-Programme; Gastbau mit Original-`cc` nach `fertig/` (Werkzeug `kregress.py bauen`, Muster `erg.py`); Stufe-0-Pruefung Quelle == `fertig`. | ja | Programme laufen im Gast mit dem Originalkernel, jede Zeile erklaert (in `kregress.md`) |
| **R3** | **Testprogramme II:** Gruppen FS, DEV (Stufe-1-Teil), BOOT. | ja | wie R2 |
| **R4** | **Soll-Aufnahme Stufe 1:** alle Stufe-1-Tests mit Originalkernel aufnehmen (zweimal, Ausgaben muessen gleich sein = Normalisierung reicht); mit aktuellem Plus-Kernel laufen lassen, jede Abweichung klaeren: gewollt -> Soll `plus` + Verweis `abweichungen.md`; ungewollt -> melden (Fund!). | ja, 2-3 Laeufe | Stufe 1 gruen gegen beide Referenzen; Dauer gemessen <= 10 Min. (sonst Schnitt melden) |
| **R5** | **Stufe 2:** GRENZ, MOUNT, DEV roh, KONS, TYPEN; SWAP durch Einbinden von `test_plus_cpa_k65.py`-Logik (nicht kopieren, aufrufen); mehrere Boots parallel. | ja, ~45 Min. | Stufe 2 gruen, Soll-Dateien aufgenommen wie R4, Dauer gemessen |
| **R6** | **Stufe 3:** BAU (Fixpunkt aufrufen), LAGE (Varianten von `daten.c` bauen, Stufe 1 + SWAP je Variante, parallel), LAST (`erg.py`-Gasttests mit Kandidatenkernel). | ja, Stunden | Stufe 3 gruen mit aktuellem Plus-Kernel; Messwerte in `kregress.md` |
| **R7** | **Wirksamkeit (verdorbene Kernel):** mind. 5 Varianten unter einem eigenen `-D`-Schalter bauen, z. B. F8-Fix zurueck (`wakeup`), `NOFILE`-Pruefung falsch, Pipe-Schreiber ohne Blockieren, `iput` ohne Freigabe, Signal-Rueckgabewert falsch; jede muss in Stufe 1 oder 2 rot werden.  Danach Regel §4 in `CLAUDE.md` und Plan 47 eintragen, `naechste_schritte.md` §4 anpassen. | ja | jede Variante gefunden (Tabelle: Variante, Stufe, Test); nicht gefundene -> neuer Test, dann erneut |

Reihenfolge: R0 -> R1 -> R2/R3 (nacheinander, gleiche Dateien) -> R4 -> R5 -> R7 -> R6.  R7 vor R6, weil die Wirksamkeit von Stufe 1/2 die
Regel fuer den Alltag traegt; Stufe 3 ist teuer und kann danach folgen.  Nach R4 ist der Satz bereits fuer Plan 50 benutzbar.

## 8. Entscheidungen (Projektinhaber, 2026-12-11; vorher offene Punkte)

1. Referenz fuer gewollte Abweichungen: **eine** Soll-Menge `plus` fuer den jeweils letzten abgenommenen Stand (nicht je Plan eine eigene).
2. Zweiter Benutzer: ueber `setuid()` im Testprogramm als root, kein `login`/`su` ueber die Tastatur.
3. Platte voll/Inodes voll: auf einer eigenen leeren Diskette in D (Wechsel ueber `gastlauf`), nicht auf `/tmp` (A), damit `cc` danach weiterlaeuft.

## 9. Stand

| AP | Stand | Datum | Commit |
|---|---|---|---|
| R0 | erledigt | 2026-12-11 | (siehe git log) |
| R1 | erledigt | 2026-12-11 | (siehe git log) |
| R2 | erledigt | 2026-12-11 | (siehe git log) |
| R3 | erledigt | 2026-12-11 | (siehe git log) |
| R4 | erledigt  | 2026-12-11 | (siehe git log) |
| R5 | erledigt 2026-12-11 | Stufe 2 (48 Tests Original / 60 Plus), Soll `original` + `plus` zweimal gleich; Original 422 s, Plus-54d 474 s, 0 Abweichungen | `mutos-plus/doc/kregress.md` §9 |
| R6 | erledigt 2026-12-12 | Stufe 3 gruen mit Plus-54d: 81 Tests, 0 Abweichungen, 2653 s (mit Bauten der Varianten ~63 Min.); BAU (Fixpunkt K1=K2=fb5e0d40), LAGE (pad2/16/64/256 je 44 Tests gleich; Kontrolle f8lage rot im neuen Job `la`), LAST (59 erg + 11 xcc ok); Frist je Befehl (Haenger statt 25-45 Min.: `kreg-link` nach 203 s) | `mutos-plus/doc/kregress.md` §11 |
| R7 | erledigt 2026-12-12 | 9 verdorbene Kernel (`gastbau.py bauen --var`), alle gefunden: 6 in Stufe 1, 3 (F8, NOFILE, umount) erst in Stufe 2; F8 nur schwach (Swap-Last bleibt gruen, Lagevariation = R6); Regel §4 in `CLAUDE.md`, Plan 47 §2, `naechste_schritte.md` §4 eingetragen | `mutos-plus/doc/kregress.md` §10 |
