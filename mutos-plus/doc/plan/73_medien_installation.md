# Plan 73: Installationsmedien und erster Lauf auf echter Hardware

**Stand 2026-12-31: AP 0 erledigt bis auf das Loeschen (Rueckfrage beim Inhaber); weiter mit AP 1.**  Einstieg fuer eine neue Sitzung; Vorgaenger ist Plan 71 (abgeschlossen, `main` = `89e0e5c1`, Tag `plus-m16`).

**Ziel:** Aus dem Stand `plus-m16` wird ein System, das man auf einer A5120.16 einrichten kann: ein Satz Disketten, eine Installation auf die Festplatte und
eine Pruefliste fuer die echte Maschine.

## 1. Ausgangslage

| Was | Stand |
|---|---|
| Kernel EM256 | `mutos-plus/disks/gebaut/mutos_1216.plus-p11`, 36 864 B, sha256 `e5a5198e...` |
| Kernel EM1024 (1 und 4 MB) | `mutos-plus/disks/gebaut/mutos_1216.plus-m16-em1024`, 54 272 B, sha256 `41f9e3e8...` |
| Plattenabbild | `mutos-plus/disks/gebaut/cpa/wurzel_start_2026-12-31_m16.img.gz`, startet auf beiden Karten; Bau `tools/disks/bau_wurzel_platte.py`, Start `tools/plus/start_platte.py` |
| Disketten | `v7erg1`..`v7erg7` (`bau_v7erg.py`), `m1erg1`..`m1erg4` (`bau_m1erg.py`, nur EM1024), Saetze `tools/disks/release.py` |

`disks/gebaut` ist nicht eingecheckt; Kernel mit `tools/plus/gastbau.py bauen --host --ohne-ablage --ziel em256|em1024` neu bauen (bytegleich, je unter 1 min).

**Was der heutigen Verteilung fehlt**

* Die Saetze in `release.py` sind gewachsen: die MUTOS-Disketten und dazu Ergaenzungen nach Entstehung (`v7erg1`..`7`), nicht nach Zweck.  `v7erg5`/`6` ersetzen Dateien anderer Disketten und muessen von Hand eingerichtet werden.
* `m1erg1`..`4` und die CP/A-Startdiskette mit `M8KBOOT` und den plus-Kerneln stehen in keinem Satz; die Saetze starten ueber die UDOS-Ladediskette.
* Die neue Werkzeugkette passt nicht auf die Original-`usr`-Diskette (rund 2 KB fehlen, `tools/disks/bauangaben_v7erg5.yaml`).
* Es gibt keinen Weg, die Festplatte **im Gast** einzurichten; das Abbild baut nur der Host.

**Inhalt der Plattenwurzel** (*gemessen* am Abbild, 512-B-Bloecke mit indirekten): 7 669 Bloecke in 824 Inodes, 5 640 frei.

| Bereich | Bloecke | | Bereich | Bloecke |
|---|---|---|---|---|
| `/usr/man` (491 Inodes) | 2 021 | | `/bin` | 490 |
| `/v7/bin` | 1 669 | | `/usr/games` | 421 |
| `/m1/bin` (`hack` 363, `ex` 208, `csh` 154, `awk` 107) | 857 | | `/usr/bin` | 269 |
| `/usr/dict` (`words` 388) | 686 | | `/m1/lib` | 264 |
| `/usr/lib` | 618 | | `/etc` | 244 |

**Diskettentypen** (`m8kcfg_bedienung.md` §3):

| Typ | Bloecke | als Wurzel: Dateisystem + Swap | ganze Platte ergibt (*geschaetzt*, 5 % Verlust) |
|---|---|---|---|
| 1: 26 x 128, 8 und 5,25 Zoll | 494 | 250 + 244 | rund 17 Disketten |
| 2: 8 x 512 | 608 | 352 + 256 | rund 14 |
| 3: 9 x 512, nur 5,25 Zoll | 1 440 | 1 026 + 414 | rund 6 |

**Hardware**

* Nichts von MUTOS-plus lief bisher auf echter Hardware.
* Der A5120.16 des Inhabers hat keine GIDE (Plan 51 §3b, Stand 2026-12-18): dort zaehlt der Diskettensatz, nicht die Platteninstallation.
* Die Karte EM1024/MMU ist fertig entworfen, aber nicht bestellt (`em1024mmu/doc/offen.md`, Stand 2026-12-29).

## 2. Entscheidungen des Inhabers, vor AP 2

| Nr. | Frage | Empfehlung |
|---|---|---|
| F1 | Welche Laufwerke hat die echte Maschine?  Danach richtet sich der Haupttyp. | mit 5,25 Zoll (K5601): Typ 3; Typ 1 nur fuer das Grundsystem.  Nur 8 Zoll: Typ 1 |
| F2 | Hat die Maschine inzwischen eine GIDE oder soll sie eine bekommen? | ohne GIDE: AP 3 (Diskettenbetrieb) vor AP 4 (Installation) |
| F3 | Muss man die Platte von Disketten einrichten koennen, oder genuegt ein Abbild, das am PC auf die CF-Karte geschrieben wird? | beides: das Abbild als kurzer Weg, Disketten als Weg ohne PC |
| F4 | Eine Startdiskette je Karte oder eine gemeinsame mit beiden Kerneln? | eine gemeinsame, wenn CP/A, `M8KBOOT`, `M8KCFG` und beide Kernel passen (in AP 2 messen) |
| F5 | Was gehoert zum Diskettenbetrieb? | Grundsystem und C-Entwicklung; Handbuch, Woerterbuch und Spiele auf eigene Disketten |
| F6 | Sollen die Saetze veroeffentlicht werden (GitHub-Release)? | erst nach AP 5; Hochladen nur auf ausdruecklichen Auftrag |

## 3. Arbeitspakete

### AP 0: Uebergabestand ordnen

* `naechste_schritte.md` auf `plus-m16` bringen (nennt noch `plus-p7`/`plus-m7`) und kuerzen; Baukernel (`hdrun.BAUKERNEL`, `messung.PLUS_KERNEL`, noch `plus-p6`) pruefen und nachziehen oder den Grund festhalten.
* Aufraeumen, **nach Rueckfrage**: Zweig `plus-plattenbau`, Worktrees `mutos8k-t1`, `-c6`, `-d`, `-e2`, `work/m14`, alte Abbilder und Kernelstaende.  Vorher `mutos8k-e2/work/e3b/prog` sichern: der Abbildbau braucht es.
* **Abnahme:** `./mk test` gruen; das Abbild laesst sich nach dem Aufraeumen byteweise gleich neu bauen.
* **Stand 2026-12-31:** `naechste_schritte.md` neu; Baukernel ist `plus-p11` (Nachweis `gastbau.md` §20); `e3b/prog` gesichert in `mutos-plus/arbeit/em1024-e3b`, Abbild daraus
  bytegleich (Aufruf: `naechste_schritte.md` §1.1).  Geloescht ist nichts; nach dem Aufraeumen ist der Abbildbau zu wiederholen.

### AP 1: Eine Inhaltsliste fuer alle Medien

* Eine Liste (Datei -> Paket, Zielpfad, Rechte, Quelle, Karte), aus der Plattenabbild **und** Disketten entstehen.  Pakete als Vorschlag: `grund`, `entwicklung`, `text`, `netz` (uucp, cu, gkermit), `hand`, `daten`, `spiele`, `em1024`.
* Ausgangspunkt ist `bau_wurzel_platte.py` (`liefern`, `liefern_e1`, `EM1024_ERSATZ`, `C2_AKTUELL`).
* **Abnahme:** das Abbild aus der Liste ist bytegleich zum heutigen; jede Datei hat genau ein Paket; Gegenprobe: eine fehlende und eine doppelte Datei werden gemeldet.

### AP 2: Belegung der Disketten

* Rechner auf dem Host: verteilt die Pakete auf Disketten eines Typs, mit Reserve je Diskette, harten Verweisen (`ex`/`vi`/`view`/`edit`) und Inodes.  Ergebnis ist eine Tabelle fuer Typ 1 und Typ 3.
* Startdiskette messen (F4).  **Danach dem Inhaber vorlegen**, erst dann bauen.
* **Abnahme:** Vereinigung aller Disketten = Inhaltsliste, Datei fuer Datei gleich; jede Diskette besteht `k1520disktool check --full`.

### AP 3: Diskettenbetrieb ohne Festplatte

* Wurzel mit den aktuellen Programmen (`sh`, `init`, `login` aus `v7erg6` statt der Originale), Entwicklungsdiskette mit der neuen Kette (`c1`, `c2`, `libc.a`); auf Typ 1 auf zwei Disketten geteilt.
* Zu klaeren: welche `sh`/`c2`-Fassung auf welcher Karte (`EM1024_ERSATZ`: die Originale von `c2` und `sh` laufen auf dem EM1024-Kernel nicht).
* **Abnahme im Gast, je Karte:** Start bis `login:`, `cc -O` eines Programms aus zwei Modulen, `ed`, `nroff` ueber mehrere Blaetter, Drucker, Diskettenwechsel, `fsck` sauber.

### AP 4: Installation auf die Festplatte

* Ablauf: Start von Diskette (Wurzel Einheit 2), `mkfs` auf `rk4` (13 952 Bloecke, dahinter Swap) und `rk5`, Pakete diskettenweise einspielen, Geraeteknoten, `/etc/rc`, `/etc/checklist`;
  dann `M8KBOOT`, `M8KCFG` und Kernel auf E:, `Root unit` = 4, Neustart.
* Ein Shell-Skript fuehrt durch die Disketten, prueft jede an einer Kennung, laesst sich nach einem Abbruch wiederholen und fragt vor dem `mkfs` nach.  Es muss mit den Programmen der Installationswurzel auskommen (Typ 1: nur 250 Bloecke).
* **Vorher klaeren:** wie CP/A eine leere GIDE-Platte einteilt und startfaehig macht (das Abbild beginnt heute mit der fertigen Platte des Emulators; `SYSWRCPA` schreibt nur die Systemspuren).  Ob V7-`tar` Rechte, Eigentuemer und Verweise so
  uebertraegt, wie wir es brauchen, ist nicht geprueft.
* **Abnahme:** Installation im Emulator auf eine Platte ohne MUTOS, je Karte einmal; Inhalt der installierten Platte = Inhaltsliste (`hdfs.FS.snapshot`); Neustart ohne Diskette bis `login:`.
  Gegenproben: falsche Diskette, Abbruch mitten im Einspielen, volle Platte.

### AP 5: Saetze packen

* `release.py` auf die neuen Saetze umstellen: Startdiskette, Wurzel, Pakete, Anleitung (deutsch), Pruefsummen, Plattenabbild; GPL-Quellen fuer `gkermit` und die Lizenztexte von `ex` und `csh` beilegen.  Alte `v7erg*`/`m1erg*` danach abloesen, nicht daneben pflegen.
* **Abnahme:** Satz aus einem frischen Klon gebaut und nur nach der Anleitung im Emulator eingerichtet.

### AP 6: Echte Maschine (mit dem Inhaber)

1. **A5120.16 mit EM256, von Diskette:** Datentraeger schreiben, CP/A-Start, `M8KBOOT`, `login:`, `cc`, Drucker, `format`; dann die Liste in `seriell.md` §4.
2. **GIDE**, falls vorhanden (F2): Erkennung, Start von der Platte, Uhr, Installation aus AP 4.
3. **EM1024/MMU**, sobald die Karte aufgebaut ist: erst `EMTEST` (Liste in `em1024mmu/doc/emtest.md`), dann `MUTOS1M.SYS` mit 1 MB, danach 4 MB und 8 MHz.

Vorher als AP 6a eine Pruefliste zum Ausdrucken schreiben: je Schritt erwartete Anzeige und was bei Abweichung zu notieren ist.  Jeder Fehler wird zuerst im Emulator nachgestellt.

## 4. Reihenfolge

AP 0 -> AP 1 -> Entscheidungen F1 bis F5 -> AP 2 -> **ohne GIDE:** AP 3, AP 5 (Diskettensatz), AP 6.1, dann AP 4; **mit GIDE:** AP 4, AP 3, AP 5, AP 6.
AP 6a kann neben AP 3 oder AP 4 entstehen.

## 5. Regeln

* Es gelten Plan 71 §2 (Gegenprobe, jeder Nachweis nur einmal, Tests hauptsaechlich von der Festplatte) und `CLAUDE.md`.  Hier geht es um Disketten: Diskettenlaeufe sind in AP 3 bis AP 5 noetig, aber nur je Satz und Karte einmal.
* Kernel und Programme bleiben unveraendert; bytegleiche Kernel brauchen keine neue Regression.  Findet ein Paket einen Fehler darin, eigenes Paket mit der Kernelregression aus `kregress.md`.
* Eigener Zweig von `main`, Vorschlag `plus-medien`; ein Commit je Paket, Merge mit `--no-ff`.  **Push, Tag, Release und Loeschen nur auf Auftrag.**

## 6. Risiken

| Risiko | Umgang |
|---|---|
| Startdiskette zu klein fuer beide Kernel (zusammen rund 90 KB) | F4: je Karte eine |
| Installationswurzel auf Typ 1 zu eng | Werkzeuge auf eine zweite Diskette, die als `/mnt` eingehaengt ist |
| Emulator verzeiht mehr als die Maschine (Diskettenzeiten, `/RDY`, Pegel) | AP 6 frueh mit einer einzigen Diskette beginnen, sobald AP 3 steht |
| Typ 3 nie an echten Laufwerken geschrieben | in AP 6.1 zuerst eine Datendiskette mit `format`, `mkfs`, `fsck` |

## 7. Nicht Teil, aber offen

* `cc -O`: fuer `awklx`, `bc` und `dc1` reicht dem `c2` der Speicher nicht; `cc` meldet es und nimmt den unoptimierten Code (das Programm ist richtig, nur groesser und langsamer; `abweichungen.md`).
* Plan 53 B2a Schritt 3, B3 bis B5, Rest von B6; Plan 62 O5 bis O7 nur bei Platzbedarf.
* Mehr als 26 Hintergrundprozesse einer Shell: die V7-Shell wartet endlos (`naechste_schritte.md` §3); `time` rechnet mit 60 statt 50 Hz.
* K8915: Machbarkeit in `em1024mmu/doc/einbau_k8915.md`, die U880-Seite muesste portiert werden.
* **Kein** offener Punkt mehr: der `nroff`-Absturz auf der EM1024 ist seit Plan 71 E3b behoben (Binaerpatch, `test_plus_e3b.py`).
