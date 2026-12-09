# M8KBOOT konfigurieren und MUTOS starten: Bedienung (Plan 54, K1-K8)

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
| Unit n format | 0 = MUTOS (26x128 oder 8x512 einseitig), 1 = WEGA 9x512 doppelseitig 80 Zylinder, 720 KB | 0 | K6.6 |
| Printer data bits / parity / stop bits | Leitung des Druckers (SIO A32 B) | 7O2 | K4 |
| tty1 baud / data bits / parity | Leitung von tty1 (SIO A33 A); Baudrate haengt an der Bruecke W1:7 der K8025 (*Annahme*) | 9600 7O1 | K4 |

Der Abbildname (Bytes 19..29) ist seit K7 reserviert; `MUTOSIO.IMG` wird nicht mehr gelesen.  Alte Bloecke (Laenge 31/40) bleiben gueltig, `M8KCFG` schreibt Laenge 47.

## 3. Formate und Kernel (K6, `cpa.md` §10-§13)

* **Format 0:** wie bisher; Kernelgrenze 608 Bloecke, Wurzel: Dateisystem bis Block 250, Swap 250 + 244.  Mit dem Original-Kernel und jedem `mutos-plus`-Kernel.
* **Format 1:** 1440 Bloecke je 720-KB-Diskette in 5,25-Zoll-Laufwerken (B:/C:, nicht im 8-Zoll-Laufwerk, Plan 58).  Als Datendiskette (Einheit 0, 1, 3) und als Wurzel (Einheit 2: Dateisystem bis Block 1026, Swap 1026 + 414).
* **Kernelmarken** (der Lader sucht sie in der Kerneldatei): `M8KCFG1` ist noetig, sobald eine Einheit nicht Format 0 ist; `M8KCFG2`, wenn die Wurzel (Einheit 2) nicht Format 0 ist.  Fehlt sie: `M8KBOOT: KERNEL CANNOT USE THIS FORMAT`, Rueckkehr nach `A>`.  Der Original-Kernel traegt keine Marke und kann nur Format 0.
* Format 1 anlegen: `cpa.md` §10.5/§11 (Host: `k1520disktool create ... --fs wega_ds80_9x512 --blocks 1440`, Wurzel: `tools/disks/bau_wurzel_wega.py`, §13).
* Diskettenwechsel im Betrieb: `umount`, Diskette wechseln, `mount` (§10.4, §10.6).  Eine gewechselte Diskette unter eingehaengtem Dateisystem ist ungeschuetzt.

## 4. Pruefung der Wurzeldiskette (K8, `cpa.md` §14, Plan 54b)

* Vor dem Kernelstart liest `mutoscpa` Block 1 der Einheit 2.  Gueltig: lesbar, `2 <= s_isize < s_fsize`, `s_nfree <= 50`, `s_fsize <= 250` (Format 0) bzw. `<= 1026` (Format 1).
* Sonst Grund, Aufforderung zum Diskettenwechsel, Taste, neue Pruefung.  Kein Weiter ohne gueltige Diskette, der U8001 bleibt im Reset.
* Danach Hinweis: Wurzeldiskette nicht entfernen, sonst zerstoert der Swap das Dateisystem einer anderen Diskette.
* Die Wurzeldiskette darf im Laufwerk der Bootdiskette liegen (Wechsel vor `r` bzw. auf Aufforderung beim Autostart).
* Zweite Sicherung im Kernel (`-DPLUSCFG`, `iinit`): `panic("root fs reaches into swap")`, wenn `s_fsize > swplo`, bevor etwas geschrieben wird.
* **Grenze:** feste Werte 250/1026; die Wurzel `DISK-ROOT` (8x512, `s_fsize` 352, fuer einen auf `swplo` 352 gepatchten UDOS-Kernel) wird abgewiesen.  Ein anderer `swplo` wird nicht erkannt.

## 5. Bekannte Grenzen (gesamt)

* Nichts an echter Hardware gemessen.
* Das 8-Zoll-Laufwerk kennt nur Format 0 (Plan 58).  Formatieren unter MUTOS: Plan 57 (offen).
* Der Lader verlangt die Bootdiskette in A: (Start von der Platte: Plan 51).
* Kernelgroesse: `MUTOS.SYS` hoechstens 471 Records (`OVER 58 KB`); das eingebettete Abbild kann nur noch wenige Bytes wachsen (`cpa.md` §9).
* Emulatorprojekt (`a5120emu`): auf das neue `M8KBOOT.COM` noch nicht abgestimmt; `MUTOSIO.IMG` bleibt im Archiv (K7 offen).
* Weitere Format-1-Grenzen: `cpa.md` §10.3, §12.3.
