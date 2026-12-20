# Plan 57: Disketten unter MUTOS formatieren (`mutos-plus`)

Stand 2026-12-10 (Umsetzung F0-F6, Technik und Messwerte: `mutos-plus/doc/formatieren.md`).  Wunsch des Projektinhabers: Formatieren im laufenden System statt Neustart mit dem UDOS-Programm.  Nach Plan 54 (K6.5, K8, K9) und Plan 58.
**Nummerierung nach Plan 54c (K9):** "Format 0" und "Format 1" des Grobplans heissen jetzt **Typ 1/2** (MUTOS einseitig 77 Spuren: Typ 1 = Spur 0..76 je 26x128, Typ 2 = Spur 0 26x128 mit Etikett, Spur 1..76 8x512) und **Typ 3** (WEGA 9x512, 80 Zylinder doppelseitig).
Aussagen: *gelesen* aus den Dokumenten des Emulatorprojekts bzw. den Quellen, nichts davon hier erprobt.

## 1. Grundlagen (gelesen)

* Der K5122 (K1520-Floppyanschluss) ist **kein FDC**, sondern PIO-basiert (Ports 10H-18H); die Daten uebertraegt die zweite Z80 (**ZVE2**) bei gehaltenem Bus (`k1520emu: doc/design/07_k5122_afs.md` §1, §3, §7).
* `FORMAT.COM` schreibt **ganze Spuren** (Luecken, Kennfelder, Datenfelder) als Bytestrom ueber Port 14H mit demselben Strobe wie beim Sektorschreiben, ueber eine **verschobene Kopie der BIOS-Uebertragungsroutine** (`diorun`), Abbruch/Ende ueber den Index-Interrupt
  (`07_k5122_afs.md` §7.3a; `k1520emu: doc/format.md` §8, dort auch die Stolperstellen ZVE1/ZVE2).
* `FORMAT.COM` bietet **9x512, Spuren 0-159 (720K)** an (`doc/format.md` §3, Format `E`) -- genau unser Typ 3.  Das MUTOS-Format Typ 2 (Spur 0 26x128, sonst 8x512, einseitig) ist dort kein Menuepunkt; die Spurschreibtechnik ist aber formatunabhaengig (in F0/F1 *gemessen*: 8x512, 9x512, 26x128).  
* `INIT.COM` (SCPX) programmiert den Controller mit eigener Sequenz und eigenem ISR (`doc/analyse_scpx_init_format.md` §6) und scheiterte im Emulatortest (§7a) -- **Vorlage ist `FORMAT.COM`**, nicht `INIT.COM`.

## 2. Weg

`format /dev/rrkN` (neues Programm) -> `ioctl` am Rohgeraet -> Kernel schickt je Spur einen Plattenauftrag "formatieren" ueber das Postfach -> `mutoscpa` baut die Spur im RAM und schreibt sie ueber ZVE2 -> danach `mkfs`.

## 3. Arbeitspakete

| AP | Inhalt | Abnahme |
|----|--------|---------|
| F0 | Analyse: Spurschreib-Routine von `FORMAT.COM` (Disassemblat + obige Dokumente): Strombau 9x512, 8x512 und 26x128 (FM oder MFM je nach Variante -- an den Originaldisketten messen), ZVE2-Start, Index-ISR, Ende-Erkennung, Zusammenspiel mit dem BIOS | Beschreibung mit Adressen; Mitschnitt eines Formatlaufs im Emulator |
| F1 | CP/A-Testprogramm formatiert eine Spur bzw. Diskette 9x512 ueber diese Routine | DiskTool liest die Diskette, `check` ohne Befund, nur die verlangte Spur geaendert |
| F2 | Speicherplan: neues Segment unter `9000H` (zur Laufzeit frei: `0100H-3FFFH`, `8000H-8FFFH`, *abgeleitet, zu messen*), Lader bringt es mit (Grenze `4000H` der `.COM` loesen); Spurpuffer (rund 6 KB) ausserhalb des EM-Fensters | bestehende Suite gruen |
| F3 | `mutoscpa`: Auftrag "formatieren" (Richtungsbyte neu; das alte `mutos_io` wuerde ihn als Lesen deuten) | Spuren aus MUTOS heraus formatiert; Uhr/Tastatur-Verhalten gemessen |
| F4 | Kernel (unter `PLUSCFG`): `ioctl`, Sperren | **nie** ein eingehaengtes Geraet oder die Wurzel/Swap-Einheit; Ablehnung getestet |
| F5 | Programm `format` (eigenes Programm, nicht aus V7), Rueckfrage, Fortschritt, Pruefleselauf | `format` + `mkfs` + `mount` ohne Neustart |
| F6 | (FM auf 8" setzt Plan 58 voraus; die Aufzeichnung FM/MFM richtet sich nach dem Laufwerk) **Typ 1 und 2** (MUTOS einseitig; **Pflicht**, Projektinhaber 2026-12-08) und Typ 3, Varianten wie `FORM.M`: Spur 0 immer 26x128, ab Spur 1 8x512 oder 26x128, 77 Spuren, mit dem EBCDIC-Etikett auf Spur 0 (`ERMAP` ID 5, `VOL1MUTOS` ID 7, Sektorlaengen-Kennung Offset 75; `doc/plan/39_mutos8000.md` um Zeile 997), damit die Disketten mit dem Originalsystem (`COPY.M`) austauschbar bleiben | Vergleich Sektor fuer Sektor mit einer von `FORM.M` formatierten Diskette; `mkfs`/`mount` ohne Neustart |

## 4. Risiken

* Zeitkritisches Zusammenspiel ZVE1/ZVE2/Index (F0/F1; hierfuer ggf. Opus).
* Der Emulator ist nur ein Modell: Schreibzeiten, Luecken und Vorkompensation sind **an echter Hardware zu pruefen**.
* Interrupts waehrend des Spurschreibens (50-Hz-Takt, Tastatur).

## 5. Stand der Umsetzung (2026-12-10)

| AP | Stand | Ort |
|----|-------|-----|
| F0 | erledigt | `mutos-plus/doc/formatieren.md` F0 |
| F1 | erledigt (MFM 9x512, 26x128 im Emulator) | `mutos-plus/versuche/cpa/fmtrk.inc`, `tests/test_plus_cpa_f1.py` |
| F2 | erledigt: Segment `B936H` im Stackbereich (Stack 2,4 KB), 9400H +8 B ausgeglichen | `mutos-plus/doc/formatieren.md` F2 |
| F3 | erledigt | `mutoscpa.mac` (`FMT_CMD`), Richtungsbyte 2 |
| F4 | erledigt: `rkioctl` (Plus-Kernel), Sperre ueber `rkmnt` | `mutos-plus/kernel/c/rk.c` |
| F5 | erledigt | `mutos-plus/userspace/ergaenzung/format` |
| F6 | erledigt: Typ 1/2/3, FM und MFM | `tests/test_plus_cpa_f5.py` |
