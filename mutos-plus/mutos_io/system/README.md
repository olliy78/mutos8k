# CP/A-Variante fuer MUTOS (vier Floppys, GIDE, RTC)

Konfiguration der Variante `gide_a5120` der CPA_Workbench mit Abweichungen aus `konfig.txt`
(`crt = k7024`, `anzdisk = 4`).  Plan 48 C2.2, Befund `mutos-plus/doc/cpa/c2_2_system.md`, Entwurf `mutos-plus/doc/cpa/c1_8_vier_floppy.md`.

* Workbench-Stand: `0045dc6` (`git rev-parse HEAD` in `~/projects/CPA_Workbench`; anderer Stand = Warnung).
* Erwartete `@OS.COM`: 16768 Byte, SHA-1 `97bbdca995953cc928e5b09cc0d3ae32d9a2ef45`.
* Bau: `python3 -I tools/plus/cpa_system.py bauen --arbeit /tmp/mplus/c2_2` (frische Kopie der Workbench unter `<arbeit>/wb/`,
  die Workbench selbst bleibt unberuehrt), Pruefung: `... pruefen --arbeit ...` (bootet die Diskette `<arbeit>/sys4.hfe`).
* Die Systemdiskette wird gebaut, nicht eingecheckt.

## Variante `acht` (Plan 58): A: 8" MF3200 (FM), B:/C: K5601, GIDE D: bis K:

`konfig_8z.txt` (`anzdisk = 3`); der Laufwerkstyp von A: (`diskA equ 877` = MF3200) steht als Literal in `bios.mac` und wird von `tools/plus/cpa_system.py` (`VARIANTEN["acht"]`) in der Kopie gesetzt.
`@OS.COM` 16 896 B, SHA-1 `30f29b0ecfecd9a79a21d9914b3c01805ddaf0ec`, BIOS-Anfang CB00H.  Die Systemdiskette (`systemdiskette_8z`) ist eine FM-Diskette mit Systemspuren aus `CPABCGEN`
(die MFM-Spuren der GIDE-Diskette starten von FM nicht).  Messwerte und Grenzen: `mutos-plus/doc/cpa.md` §15.
