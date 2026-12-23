# MUTOS 8000 from Scratch

Ein Baubuch im Stil von "Linux from Scratch": Wer es der Reihe nach durcharbeitet, kommt vom Diskettensatz zu einem
**selbstgebauten MUTOS 8000** -- alle 55 Programme der Systemdisketten und der Kernel `mutos_1216` entstehen **im Gast**
(also unter MUTOS selbst) und sind **byteidentisch** mit den Originalen.  Der Kernel kommt danach ohne Hilfe des Wirts
auf die UDOS-Ladediskette und bootet.  Zuletzt entstehen die Systemdisketten selbst aus leeren Disketten (Kapitel 9).

Hintergrund: [Projektueberblick](../../README.md), [Geschichte von MUTOS 8000](../herkunft/geschichte.md).  Das Buch baut das **Original** nach; das
weiterentwickelte System ist [MUTOS-plus](../../mutos-plus/README.md).

Jedes Kapitel erklaert zuerst, **warum**, dann **wie**.  Jeder Schritt nennt: die Disketten und ihre Laufwerke, die
genauen Befehle, die erwartete Ausgabe, die gemessene Dauer und die Pruefung.

Kennzeichnung wie im ganzen Projekt: *gemessen* (Lauf oder Befehl genannt, Bericht angegeben), *abgeleitet* (aus dem
Code gelesen, so nicht gelaufen) und *Annahme*.  Befehle in Codebloecken sind die Zeilen, die die Werkzeuge
(`tools/userspace/w9c.py`, `tools/kernel/kbau.py`, `mutos8000/mutos_io/mkern/pruefen.py`) selbst erzeugen oder tippen.
Weicht ein Bericht vom Code ab, gilt der Code; die Abweichung steht in Kapitel 8.5.

Das Buch wurde ausschliesslich aus den Berichten und dem Code geschrieben; beim Schreiben wurde **kein** Gast- oder
Emulatorlauf gestartet (nur `--help`, `--check`, `alles --liste` und Lesen).

## Inhalt

| Kapitel | Datei | Inhalt |
|---|---|---|
| 1 | [01_einleitung.md](01_einleitung.md) | Ziel, Byteidentitaet als Beweisstandard, was "from scratch" hier heisst |
| 2 | [02_voraussetzungen.md](02_voraussetzungen.md) | Maschine oder Emulator, Laufwerksrollen A/B/C, Ladediskette |
| 3 | [03_diskettensatz.md](03_diskettensatz.md) | alle Disketten mit Inhalt und Phase, wie `w9c.py` sie erzeugt ("Tarballs holen") |
| 4 | [04_grundtechniken.md](04_grundtechniken.md) | Booten, Tausch von Laufwerk A, `>datei`, `sh script`, Werkzeuge von `cmd`, Grenzen der drei Laufwerke, jede Uebergabe zweifach |
| 5.1 | [05_1_phase1_xcc.md](05_1_phase1_xcc.md) | Phase 1: `xcc` |
| 5.2 | [05_2_phase2_c2x.md](05_2_phase2_c2x.md) | Phase 2: die c2x-Varianten |
| 5.3 | [05_3_phase3_libc_alt.md](05_3_phase3_libc_alt.md) | Phase 3: `libc_alt0.a` |
| 5.4 | [05_4_phase4_gruppen.md](05_4_phase4_gruppen.md) | Phase 4: Gruppenbau der 48 Programme |
| 5.5 | [05_5_phase5_stufen.md](05_5_phase5_stufen.md) | Phase 5: Stufenprogramme sh c0 c1 c2 as cpp adb |
| 5.6 | [05_6_phase6_kernel.md](05_6_phase6_kernel.md) | Phase 6: der Kernel |
| 5.7 | [05_7_phase7_mkern.md](05_7_phase7_mkern.md) | Phase 7: Kernel auf die UDOS-Ladediskette (MKERN) |
| 5.8 | [05_8_phase8_boot.md](05_8_phase8_boot.md) | Phase 8: von der neuen Ladediskette booten und pruefen |
| 6 | [06_pruefen.md](06_pruefen.md) | Vergleich mit den Originalen (Gast und Wirt), was "byteidentisch" heisst, bekannte Nicht-G-Stellen |
| 7 | [07_automatisch.md](07_automatisch.md) | `w9c.py alles`: die Abkuerzung im Emulator |
| 8 | [08_anhang.md](08_anhang.md) | Diskettentabelle, Zeittafel, Fehlersuche, Offenes, Widersprueche |
| 9 | [09_systemdisketten.md](09_systemdisketten.md) | Systemdisketten anlegen: `root usr cmd bin cc1 cc2` aus leeren Disketten (`mkfs`, `mkdir`, `mknod`, `cp`, `chmod`, `chgrp`), Konfigurationsdateien als Kopiervorlagen, `libc.a` im Gast (`w9d.py`) |

Das Buch heisst "from scratch", weil **alles nach der Startwerkzeugkette** neu gebaut wird; die Originaldisketten
liefern die Startwerkzeugkette (`cc cpp c0 c1 c2 as ld`, `libc.a`) und die Maschine (Kapitel 1).

## Quellen dieses Buchs

* `doc/userspace/wk_w9a.md`, `wk_w9b.md` -- Selbsthosting-Beweis mit vom Wirt getauschten Disketten (Vorgeschichte)
* `doc/userspace/wk_w9c1.md` .. `wk_w9c2e.md` -- Diskettensatz, drei Laufwerke, Stufen, Gruppen, `alles`, Kernel
* `doc/mutos_io/mkern.md` -- MKERN und Transferformat v1
* Code: `tools/userspace/w9c.py`, `tools/kernel/kbau.py`, `mutos8000/mutos_io/mkern/pruefen.py`, `tools/kernel/gesamtbau.py`
