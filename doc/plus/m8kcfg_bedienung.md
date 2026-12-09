# M8KBOOT konfigurieren und MUTOS starten: Bedienung (Plan 54, K1-K8; Diskettentypen K9.2)

Stand 2026-12-09, Branch `mutos-plus`.  Gesammelte Anleitung; Technik, Messwerte und Tests stehen in `doc/plus/cpa.md` (Verweise je Abschnitt),
Abweichungen in `doc/plus/abweichungen.md` (Zeilen K1-K8).  Alles *gemessen* nur im Emulator, **nicht auf echter Hardware**.

## 1. Ablauf

1. Bootdiskette (CP/A, `M8KBOOT.COM`, `M8KCFG.COM`, `MUTOS.SYS`) bauen: `python3 -I tools/plus/cpa_disk.py diskette --arbeit DIR [--kernel DATEI]` (`cpa.md` §2).
2. Unter CP/A `M8KCFG` (bzw. `M8KCFG B:`, wenn `M8KBOOT.COM` im Laufwerk B: liegt) aufrufen, Fragen beantworten, `Save? (Y/N)` mit `Y`.
   Return allein behaelt den Wert.  Ohne `M8KCFG` gelten die Standardwerte = bisheriges Verhalten.
3. `M8KBOOT` aufrufen: laedt `MUTOS.SYS` in den EM, schiebt das eingebettete `mutoscpa`-Abbild nach 9000H und springt dorthin.
4. Bedienmaske (oder Autostart), Wurzelpruefung (K8), dann startet der U8001.
5. Nach dem Herunterfahren geht der Rechner in HALT; ein Rueckweg nach CP/A besteht nur bei Ladefehlern.

## 2. Parameter von `M8KCFG` (Patch-Block, `cpa.md` §6)

| Frage | Bedeutung | Standard | Paket |
|---|---|---|---|
| Kernel file name | Name der Kerneldatei (8.3) | `MUTOS.SYS` | K1/K2 |
| Load drive | Laufwerk mit der Kerneldatei, `*` = aktuelles | `*` | K1/K2 |
| Unit n drive (0..3) | CP/A-Laufwerk je MUTOS-Einheit; nicht festgelegt = die Bedienmaske fragt; ein Laufwerk nie fuer zwei Einheiten | nicht festgelegt | K3 |
| Autostart | `Y`: ohne Bedienmaske starten (nicht festgelegte Einheiten bekommen den Vorschlag der Maske, `cpa.md` §6) | aus | K3 |
| Unit n type | Diskettentyp der Einheit: 1 = 26x128, 2 = 8x512 einseitig, 3 = WEGA 9x512 doppelseitig 80 Zylinder, 720 KB (Abschnitt 3) | 1 | K6.6, K9.2 |
| Printer data bits / parity / stop bits | Leitung des Druckers (SIO A32 B) | 7O2 | K4 |
| tty1 baud / data bits / parity | Leitung von tty1 (SIO A33 A); Baudrate haengt an der Bruecke W1:7 der K8025 (*Annahme*) | 9600 7O1 | K4 |

Der Abbildname (Bytes 19..29) ist seit K7 reserviert; `MUTOSIO.IMG` wird nicht mehr gelesen.  Alte Bloecke (Laenge 31/40) bleiben gueltig, `M8KCFG` schreibt Laenge 47.

## 3. Diskettentypen und Kernel (K6, K9.2, `cpa.md` §10-§13, §16)

Eine Einheit hat **einen festen Typ**; die eingelegte Diskette muss dazu passen (sonst `EIO` beim Zugriff, bei der Wurzel die Wechselschleife von Abschnitt 4).  Einen Typ 0 gibt es nicht (ein Block mit 0 wird von `M8KBOOT` und `M8KCFG` abgewiesen).

| Typ | Diskette | Wurzel: Dateisystem bis / Swap | Kernel |
|---|---|---|---|
| 1 | 26x128 einseitig (Original-MUTOS-Disketten) | 250 / 250 + 244 | jeder (Original und `mutos-plus`) |
| 2 | 8x512 einseitig (608 Bloecke; z. B. `DISK-ROOT`) | 352 / 352 + 256 | als Datendiskette (Einheit 0, 1, 3) jeder; als Wurzel (Einheit 2) nur `mutos-plus` (Marke `M8KCFG2`) |
| 3 | WEGA 9x512 doppelseitig, 80 Zylinder, 720 KB (1440 Bloecke), nur in 5,25-Zoll-Laufwerken B:/C: (nicht im 8-Zoll-Laufwerk, Plan 58) | 1026 / 1026 + 414 | `mutos-plus`: `M8KCFG1` (Datendiskette), `M8KCFG2` (Wurzel) |

* **Kernelmarken** (der Lader sucht sie in der Kerneldatei; bis K9.3): `M8KCFG1` ist noetig, sobald eine Einheit Typ 3 ist; `M8KCFG2`, wenn die Wurzel (Einheit 2) Typ 2 oder 3 ist.  Fehlt sie: `M8KBOOT: KERNEL CANNOT USE THIS FORMAT`, Rueckkehr nach `A>`.  Der Original-Kernel traegt keine Marke und kann nur Typ 1 sowie Typ 2 an Datendisketten.
* Typ 3 anlegen: `cpa.md` §10.5/§11 (Host: `k1520disktool create ... --fs wega_ds80_9x512 --blocks 1440`, Wurzel: `tools/disks/bau_wurzel_wega.py`, §13).  Typ 2 (8x512): `--fs mutos8k_ss77_8x512`.
* Diskettenwechsel im Betrieb: `umount`, Diskette wechseln, `mount` (§10.4, §10.6).  Eine gewechselte Diskette unter eingehaengtem Dateisystem ist ungeschuetzt.
* Eine falsche Geometrie (z. B. 8x512 in einer Typ-1-Einheit) wird seit K9.2 abgewiesen; vorher nahm "Format 0" beides an.

## 4. Pruefung der Wurzeldiskette (K8, `cpa.md` §14, Plan 54b)

* Vor dem Kernelstart liest `mutoscpa` Block 1 der Einheit 2.  Gueltig: lesbar, `2 <= s_isize < s_fsize`, `s_nfree <= 50`, `s_fsize <= 250` (Typ 1), `<= 352` (Typ 2) bzw. `<= 1026` (Typ 3).
* Sonst Grund, Aufforderung zum Diskettenwechsel, Taste, neue Pruefung.  Kein Weiter ohne gueltige Diskette, der U8001 bleibt im Reset.
* Danach Hinweis: Wurzeldiskette nicht entfernen, sonst zerstoert der Swap das Dateisystem einer anderen Diskette.
* Die Wurzeldiskette darf im Laufwerk der Bootdiskette liegen (Wechsel vor `r` bzw. auf Aufforderung beim Autostart).
* Zweite Sicherung im Kernel (`-DPLUSCFG`, `iinit`): `panic("root fs reaches into swap")`, wenn `s_fsize > swplo`, bevor etwas geschrieben wird.
* **Grenze:** feste Werte 250/352/1026 je Typ; die Wurzel `DISK-ROOT` (8x512, `s_fsize` 352) gehoert zu Typ 2 (nur mit `mutos-plus`-Kernel); ein auf anderes `swplo` gepatchter Kernel wird nicht erkannt.

## 5. Bekannte Grenzen (gesamt)

* Nichts an echter Hardware gemessen.
* Das 8-Zoll-Laufwerk kennt nur die Typen 1 und 2 (Plan 58; Typ 2 im 8-Zoll-Laufwerk nicht gemessen, nur Typ 1).  Formatieren unter MUTOS: Plan 57 (offen).
* Der Lader verlangt die Bootdiskette in A: (Start von der Platte: Plan 51).
* Kernelgroesse: `MUTOS.SYS` hoechstens 471 Records (`OVER 58 KB`); das eingebettete Abbild kann nur noch wenige Bytes wachsen (`cpa.md` §9).
* Emulatorprojekt (`a5120emu`): auf das neue `M8KBOOT.COM` noch nicht abgestimmt; `MUTOSIO.IMG` bleibt im Archiv (K7 offen).
* Weitere Typ-3-Grenzen: `cpa.md` §10.3, §12.3.
