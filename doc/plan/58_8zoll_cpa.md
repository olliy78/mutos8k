# Plan 58: 8-Zoll-Laufwerke unter CP/A (`mutos-plus`)

Stand 2026-12-08.  Auftrag des Projektinhabers.  **Grobplan**; Reihenfolge: nach Plan 54 (K6.5, K8), **vor** Plan 57 F6 (Formatieren in FM).

## 1. Ausgangslage (gelesen, unter CP/A nichts erprobt)

* Das ausgelieferte MUTOS lief mit 3 x MF3200 (8", FM): Format 0 = 26 x 128, 77 Spuren, Disketten `*_fm` (`doc/plan/39_mutos8000.md` Zeilen 31-38, 102).  Auch gemischt: A: MF3200, B:-D: K5601.
* Aufzeichnung haengt am Laufwerk: MF3200 nur FM, K5601 nur MFM.  Die Variante 8 x 512 ist nur fuer K5601 belegt.
* Unsere CP/A-Systemdiskette ist auf 4 x K5601 gebaut (`mutos_io/cpa/system/konfig.txt`); `mutoscpa` ist mit 8" nie gelaufen.
* `FORMAT.COM` und die CP/A-BIOS-Quellen kennen 8"-Typen (`k1520emu: doc/format.md` §5, §10.1 Laufwerkstyp-Codes); der Emulator bildet MF3200/MF6400 nach.

## 2. Arbeitspakete

| AP | Inhalt | Abnahme |
|----|--------|---------|
| Z1 | CP/A-Variante(n) mit 8" bauen (`tools/plus/cpa_system.py`): zuerst die Zielbestueckung §4 (8" + 2 x K5601), dann ggf. 3 x MF3200; klaeren, welches Lade-ROM/welche Bootdiskette ein 8"-A: braucht | CP/A bootet im Emulator, `DIR` auf allen Laufwerken |
| Z2 | BIOS-Angaben messen (DPB, `SPT`, Spurzahl, Uebersetzung/Versatz) fuer die `*_fm`-Disketten; Pruefen der Annahmen in `mutoscpa` (`PL_*`, Skew-Regel, DPB-Pruefungen, Superblock-Neuerkennung) | alle Bloecke einer `root_fm` gleich dem Abbild, Schreiben ohne fremde Aenderungen |
| Z3 | Anpassungen in `mutoscpa`/Lader/`M8KCFG` (Format 1 auf 8"-Laufwerken ablehnen) | Boot bis `login:` von 8"-Wurzel, Arbeitstests; 5,25" unveraendert |
| Z4 | Drucker-/Tastatur-/Hinweistexte, Anleitung, Bootdiskettenbau und Archiv fuer das Emulatorprojekt | Doku, Tests |

## 3. Offene Fragen

1. Ist die Speicherlage des BIOS bei der 8"-Variante gleich (BIOS-Anfang `CA00H`, Interrupttabelle `F700H`)?  `M8KBOOT` prueft beides und bricht sonst ab.
2. Soll **eine** CP/A-Diskette beide Bestueckungen abdecken oder je eine Variante?
3. ~~Typ des eingebauten 8"-Laufwerks~~ beantwortet (Projektinhaber 2026-12-08): **MF3200 (nur FM)**.  Die CP/A-Variante behaelt die **GIDE-Unterstuetzung** (Treiber, GIDE-Laufwerke hinter den drei Floppys, RTC).  MUTOS selbst auf der Festplatte bleibt Plan 51.
4. Offen: Welches Lade-ROM hat die Maschine (bisher mit `ul4` getestet)?

## 4. Zielbestueckung (echte Maschine des Projektinhabers, Angabe 2026-12-08)

**A: 8" (eingebaut), B: und C: K5601 (extern)** -- drei Laufwerke.  Das ist die Hauptvariante fuer Z1-Z4 und die Abnahme an Hardware.  Folgen (*abgeleitet, zu pruefen*):

* CP/A-Variante mit `anzdisk = 3`; BIOS-Anfang und Interrupttabelle pruefen.
* Start von der 8"-Diskette in A: (`M8KBOOT.COM`, `MUTOS.SYS`); nach dem Laden wird A: frei zum Wechseln (K8: Wurzel darf ins Bootlaufwerk).
* Format 1 nur in B: und C:; A: nur Format 0.  `M8KCFG` und `mutoscpa` muessen das Laufwerk beruecksichtigen, nicht nur die Einheit.
* Nur drei Laufwerke bei vier MUTOS-Einheiten: eine Einheit bleibt ohne Laufwerk (Fehlerverhalten und Voreinstellung `M8KCFG` pruefen; Vorschlag: Wurzel in B: oder C: als 720K, A: fuer FM-Disketten des Originals).
