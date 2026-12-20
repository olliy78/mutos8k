# Plan 54: `M8KCFG` -- Konfiguration von `M8KBOOT` (`mutos-plus`)

Stand 2026-12-09: K1-K8 erledigt (K7 mit offenem Punkt: Emulatorprojekt, siehe unten).  Bedienung gesammelt: `mutos-plus/doc/m8kcfg_bedienung.md`.  Gilt nur im Branch `mutos-plus` (Regeln Plan 47 §2).  Setzt Plan 48 (CP/A-Lader) voraus; Stufe 2 haengt an Plan 49 B1/B3.
Aussagen sind *gemessen*, *abgeleitet* oder *Entscheidung des Projektinhabers* (2026-12-07).

## 1. Ziel

`M8KBOOT.COM` enthaelt einen **Patch-Block** mit Konfigurationswerten; das separate Programm `M8KCFG.COM` liest ihn und aendert ihn im Dialog
(uebliches CP/M-Verfahren, vgl. WordStar INSTALL).  Ohne `M8KCFG` gelten die Standardwerte = heutiges Verhalten.

## 2. Parameter

Stufe 1 (alle fuenf von Anfang an, weitere folgen spaeter -- der Block muss erweiterbar sein, §3):

| Nr | Parameter | Heute | Wirkt in |
|----|-----------|-------|----------|
| 1 | Dateinamen Kernel/Abbild, Ladelaufwerk | `MUTOS.SYS`, `MUTOSIO.IMG`, aktuelles Laufwerk | `M8KBOOT` |
| 2 | Zuordnung MUTOS-Einheit -> CP/A-Laufwerk (4 Einheiten) | Einheit n = Laufwerk A..D | `mutoscpa` (Tabelle vorbereitet) |
| 3 | Autostart (ohne Bedienmaske) | aus (Maske, `r`) | `mutoscpa` |
| 4 | Drucker: Bits, Paritaet, Stoppbits | 7 / ungerade / 2 (fest, E7 b) | `mutoscpa` `PRN_*` |
| 5 | tty1 (SIO A): Baudrate, Bits, Paritaet | 9600 / 7 / ungerade (fest) | `mutoscpa` `INIT_SIO` |

Stufe 2: **Format je Einheit** (§4), erst wenn Plan 49 B1 die Formate festlegt.

## 3. Patch-Block

* Lage fest in `M8KBOOT.COM` (Marke im Quelltext, `build.py` prueft sie); Aufbau: Kennung `M8KCFG`, Versionsbyte, Laenge, Werte, Pruefsumme.
  Neue Parameter erweitern den Block hinten und erhoehen die Version; `M8KBOOT` behandelt unbekannt lange Bloecke wie Standardwerte fuer die fehlenden Felder.
* `M8KCFG`: oeffnet `M8KBOOT.COM` ueber BDOS lesend/schreibend, sucht die Kennung, prueft Version und Pruefsumme, fragt jeden Wert (Return = Wert behalten),
  schreibt zurueck mit neuer Pruefsumme.  Kennung fehlt oder Pruefsumme falsch -> Abbruch ohne Schreiben.
* `M8KBOOT` liest den Block beim Start; was `mutoscpa` braucht, kopiert er nach dem Verschieben des Abbilds an feste Adressen im Abbild.
  Ungueltiger Block (Pruefsumme) -> Meldung und Rueckkehr nach CP/A (vor dem Ueberschreiben des BDOS, Rueckweg wie in `mutos-plus/doc/cpa.md` §1).
* Round-trip-Wachter: `build.py --check` prueft, dass `M8KBOOT.COM` mit Standardwerten zur Quelle passt.

## 4. Formate und Kernel (Stufe 2, Entscheidung des Projektinhabers)

* Ein MUTOS-Geraet (Major 4 `rk`, Einheiten 0..3); eine Einheit ist eine Folge von 512-B-Bloecken.  Das Format bestimmt nur Blockzahl und Block -> (Spur, Satz) in `mutoscpa`.
* **Feste Liste zulaessiger Formate** (keine freie Blockzahl):
  0 = heutiges MUTOS-Format `mutos8k_ss77_8x512` (Standard; einseitig, 8x512, Blockraum ab Zylinder 1 = 76 x 8 = 608 Bloecke = Kernelgrenze `0x260`);
  1 = WEGA-Format `wega_ds80_9x512` des DiskTool (80 Zylinder x 2 Koepfe x 9 x 512 = 720K = **1440 Bloecke**, Block n = Byte n*512 der linearen Sektorfolge,
  Blockraum ab Zylinder 0, ohne die Label-Spur 0 (26 x 128, EBCDIC `ERMAP`/`VOL1MUTOS`, Sektorlaengen-Kennung -- *keine* Ladespur, `doc/plan/39_mutos8000.md` Zeile 997); gemessen/gelesen in `k1520emu: data/formats.yaml` Zeile 1489, Angabe des Projektinhabers 2026-12-07);
  2 = groesseres Format fuer GIDE (spaeter).
  Entscheidung des Projektinhabers 2026-12-07: **Format 1 braucht kein Spur-0-Label** (das ist ein IBM-3740-Etikett fuer die UDOS-Werkzeuge `FORM.M`/`COPY.M`, die mit dem WEGA-Format ohnehin nichts anfangen; der Kernel liest es nicht).  Das Label im Dateisystem (`s_fname`/`s_fpack` im Superblock) genuegt.  `mutoscpa` nimmt Sektorlaenge und Geometrie aus dem Format der Einheit.  Gebootet wurde von MUTOS-Disketten nie (kein Bootsektor); unter CP/A laedt `M8KBOOT` Kernel und Abbild als Dateien.
* **Konfigurationstabelle im EM** (statt Postfach-Abfrage; Postfach und Klasse 5 bleiben unberuehrt; Layout 54a §2.1): `M8KBOOT` schreibt sie vor dem Start des U8001 in EM-Segment 0
  (freier Bereich `D586`..`EC00` laut CLAUDE.md -- in K5 *gemessen*: der Kernel schreibt/loescht dort nichts).
  Inhalt: Kennung `M8KC`, Version, je Einheit Format-ID, CP/A-Laufwerk, Blockzahl (16 Bit).
* Der **neue Kernel** liest die Tabelle (`rkopen`/`rkstrategy`: Grenze je Einheit statt fest `0x260`); fehlt die Kennung (UDOS, anderes `mutos_io`), gilt Format 0.
  Der **Bestandskernel** liest sie nicht und nimmt Format 0 an.  Das ist Plan 49 B3 und eine Abweichung (`mutos-plus/doc/abweichungen.md`).
* **Schutz gegen falsche Kernelwahl:** Der neue Kernel traegt eine feste Kennung "versteht M8KC" im Image.  Ist ein Format ausser 0 konfiguriert und fehlt die Kennung im Kernel,
  bricht `M8KBOOT` vor dem Ueberschreiben des BDOS mit Meldung ab (Rueckkehr nach `A>`).  `M8KCFG` zeigt beim Einstellen eines anderen Formats den Hinweis, dass der gewaehlte Kernel es unterstuetzen muss.
* Wurzel: `swplo`/`nswap` stehen fest im Kernel; bis K6.5 liess `M8KCFG` fuer die Wurzeleinheit nur Format 0 zu; seit K6.5 waehlt der Kernel `swplo`/`nswap` nach der Tabelle, und `M8KBOOT` verlangt dafuer die Marke `M8KCFG2` (`doc/plan/54a_k6_detail.md` §7).

## 5. Arbeitspakete

| AP | Inhalt | Abnahme |
|----|--------|---------|
| K1 (**erledigt 2026-12-07**, `mutos-plus/doc/cpa.md` Patch-Block, `tests/test_plus_cpa_lader.py::test_patchblock_*`) | Patch-Block und Lesen in `M8KBOOT` (Parameter 1), Standardwerte = heutiges Verhalten | `build.py --check`, `kstart` OK, ungueltiger Block -> `A>` mit Meldung |
| K2 (**erledigt 2026-12-07**, `mutos-plus/doc/cpa.md` §5, `tests/test_plus_cpa_lader.py::test_m8kcfg_*`) | `M8KCFG.COM` (Dialog, Schreiben, Pruefsumme) | Gastlauf: Wert aendern, `M8KBOOT` bootet mit neuem Wert (z. B. anderer Dateiname) |
| K3 (**erledigt 2026-12-07**, `mutos-plus/doc/cpa.md` §6, `tests/test_plus_cpa_k3.py`) | Parameter 2 und 3 (Laufwerkstabelle, Autostart) in `mutoscpa` | Boot mit vertauschten Laufwerken; Autostart bis `login:` ohne Tasten |
| K4 (**erledigt 2026-12-07**, `mutos-plus/doc/cpa.md` §7, `tests/test_plus_cpa_k4.py`) | Parameter 4 und 5 (Drucker, tty1) | Drucker-/tty-Tests aus Plan 48 C4 mit geaenderten Werten |
| K5 (**erledigt 2026-12-07**, `mutos-plus/doc/cpa.md` §8, `tests/test_plus_cpa_k5.py`) | Konfigurationstabelle im EM, Pruefung des freien Bereichs | Kernel unveraendert: Tabelle bleibt unberuehrt (Speicherauszug nach den Arbeitstests) |
| K6 (**erledigt 2026-12-08**, K6.1-K6.6, `mutos-plus/doc/cpa.md` §10-§13, `doc/plan/54a_k6_detail.md`) | Formate (nach Plan 49 B1): Format-ID im Block, Kernelkennung, Abbruch bei fehlender Kennung | Boot mit Format 0 ueber beide Kernel; Format 1 nur mit neuem Kernel, sonst Abbruch |

| K7 (**erledigt 2026-12-07**, `mutos-plus/doc/cpa.md` §9) | `MUTOSIO.IMG` in `M8KBOOT.COM` einbetten (Entwurf §5a) | `kstart` OK, `cpa_lauf probe/boot` bestanden, `build.py --check` prueft das eingebettete Abbild gegen `abbild()`; Archiv fuer das Emulatorprojekt gebaut (Abstimmung dort *offen*, siehe unten) |

K3 *gemessen* (2026-12-07, `tests/test_plus_cpa_k3.py` 11 bestanden; uebrige CP/A-Tests 38 + 15 bestanden): (a) Standardblock: `kstart` OK, `cpa_lauf probe` und `boot` bestanden;
(b) Einheit 2 -> D:, Wurzeldiskette in D: -> `login:`, Maske zeigt `0 1 3 2`; dazu Eingabe in der Maske (Einheit 0 fest auf C: mit dreimal Return; Standardblock mit getippter Vertauschung `1 0`);
(c) Autostart -> `login:` ohne Maske und ohne Taste (nur bis zum Prompt, keine Arbeit im Gast); (d) Block mit Laenge 31 bootet, `M8KCFG` schreibt Laenge 40.
*Nicht gemessen:* alle vier Einheiten fest ohne Autostart (nur `ready (r)`); Tippen einer festen Einheit (Duplikatfehler) und Neustart der Maske danach; doppelt belegtes Laufwerk im Block (nur `M8KCFG` lehnt es ab).

K4 *gemessen* (2026-12-07, `tests/test_plus_cpa_k4.py`): Block-Laenge 47, fertige Registerbytes in 40..46; (a) Standard- und alte Bloecke (31, 40): 36 `OUT` wie vor K4;
(b) 8N1 / 4800 8N1 (getippt und direkt gesetzt) in den Registerausgaben; (c) Drucker 63 B an 5EH, tty1 44 Zeichen.
*Nicht gemessen:* Baudrate/Rahmen auf der Leitung (echte Hardware, Bruecke W1:7), XON/XOFF, Empfang auf tty1 mit geaenderten Werten, andere Baudraten als 4800 und 75 (75 nur im Block).

K6.6 (**erledigt 2026-12-08**, `mutos-plus/doc/cpa.md` §11): Formatwahl in `M8KCFG`, Kennungspruefung in `M8KBOOT`.  K6.4 (**erledigt 2026-12-08**, §12) und K6.5 (**erledigt**, Wurzel auf Format 1, §13): K6 ist abgeschlossen.

K8 (**erledigt 2026-12-09**, `doc/plan/54b_k8_wurzelpruefung.md`, `mutos-plus/doc/cpa.md` §14): Pruefung der Wurzeldiskette vor dem Kernelstart, zweite Sicherung im Kernel.

K7 *offen:* Emulatorprojekt (`a5120emu`) auf das neue `M8KBOOT.COM` abstimmen; `MUTOSIO.IMG` bleibt bis dahin im Archiv.  Das Abbild kann nur noch 24 B wachsen.

Reihenfolge K1 -> K2 -> K3 -> K4 -> K5 -> **K7** -> K6 (Detailplan: `doc/plan/54a_k6_detail.md`; K6 wird danach auf den umgebauten Lader aufgesetzt).  Jedes AP klein; Gastlaeufe im Hintergrund mit Frist (CLAUDE.md).

## 5a. Entwurf K7: Abbild in der `.COM` (Entscheidung des Projektinhabers 2026-12-07)

* **Idee:** `MUTOSIO.IMG` (14 696 B, `build.py abbild`) wird hinter den Lader-Code in `M8KBOOT.COM` gelegt; `M8KBOOT` verschiebt es nach dem Laden des Kernels mit `LDIR` nach `9000H` (Quelle < `4000H`, Ziel `9000H`: keine Ueberlappung, daher kein `LDDR` mehr).  Der Kernel (`MUTOS.SYS`, 36 352 B) bleibt eine eigene Datei: Lader + Kernel passen nicht zugleich ins TPA (bis `BBFFH`).
* **Speicherplan (zu entwerfen im ersten Schritt von K7, *Annahme*):** Code und Patch-Block bleiben unten (Patch-Block weiter bei Dateioffset 128); das Abbild folgt auf einer 128-B-Grenze; der Lesepuffer `BUF` (heute `1000H..1FFFH`) und der Stapel wandern an eine Stelle, die weder das Abbild noch das EM-Fenster `4000H..7FFFH` beruehrt (z. B. `8000H..`); die Kopierschleife und der Stapel liegen ausserhalb des Fensters (Regel aus dem Kopf von `m8kboot.mac`).
* **Entfaellt:** Lesen des Abbilds ueber BDOS, `NOIMG`, `BIGIMG`, Abbildname im Patch-Block (Block-Version bleibt, das Feld wird reserviert/ignoriert).  **Bleibt:** `OVERBI` (Abbild reicht ins BIOS), Pruefung `I = F7H`.
* **Bau:** `build.py` setzt `m8kboot.com` aus Code und `abbild()` zusammen; `--check` vergleicht das eingebettete Abbild byteweise mit `abbild()` und die Adresse der Konfigurationsflaeche (K3) mit der Marke `CFGTAB`.  `mutoscpa.bin` bleibt als Zwischenergebnis; `MUTOSIO.IMG` wird weiter als Ausgabedatei erzeugt, solange das Emulatorprojekt (`tools/mutos8000/bau_cpa.py`, Archiv aus `cpa_export.py`) nicht angepasst ist.
* **Zu messen:** Startzeit von `A>` bis zum Lader mit 16 KB statt 1,4 KB (*nicht gemessen*); `M8KCFG` bleibt unberuehrt (liest nur Record 1).
* **Abstimmung:** Aenderung am Archivformat betrifft das Emulatorprojekt (`a5120emu`, *nicht hier*) -- dort anzeigen, nicht selbst aendern.

## 6. Offene Fragen

1. **Beantwortet fuer Lesen (gemessen 2026-12-07):** Das CP/A-BIOS (`gide_a5120`, Laufwerk B: des Emulators, `mutos-plus/versuche/cpa/rdtest.mac` ueber die BIOS-Sprungleiste, Abbild `p8000_wega30_root1.dmk` als `ds80_9x512`) erkennt die Diskette als 9 x 512 doppelseitig: 36 Saetze (a 128 B) je BIOS-Spur, `ERR=00`.  **BIOS-Spur t = Zylinder t/2, Kopf t mod 2**, Satz (ID-1)*4+k+1 = Viertel k von Sektor ID.  Verglichen mit dem Abbild (`k1520disktool save-as` -> IMD): Spuren 0-2 und 156-159 sektorweise gleich (Spuren 160 ff. gibt es nicht).  Damit gilt Block n = BIOS-Spur n/9, Saetze (n mod 9)*4+1..+4, **ohne Umrechnung auf ein anderes Format**; die Reihenfolge ist die lineare Sektorfolge des DiskTool-Formats `wega_ds80_9x512`.  **Schreiben (gemessen 2026-12-07, `wrtest.mac` mit eigener Zieltabelle, Kopie von `p8000_wega30_root1.dmk`, `--rw` nur auf der Kopie):** 8 Saetze auf BIOS-Spuren 3, 40, 79, 80, 81, 120, 158, 159 (beide Koepfe, Zylinder 1..79) mit `WRITE` Typ 0 geschrieben; `W=0000` (keine Fehler), `RB=0008` (alle 8 zurueckgelesen gleich), im Abbild (IMD) alle 8 Saetze gleich dem Muster, **0 fremde Aenderungen** (die 512-B-Sektoren wurden ohne Nebenwirkung auf die uebrigen Viertel zurueckgeschrieben).  *Nicht gemessen:* Schreibtypen 1/2, aufeinanderfolgende Saetze eines ganzen Sektors, alle 160 Spuren, Verhalten bei Wechsel zwischen einseitigen und doppelseitigen Disketten im selben Laufwerk (Formaterkennung beim `SELDSK`).  Der Messlauf war ein Einmalaufruf von `c1_6_lauf.lies`, nicht eingecheckt; als Wachter in K6 nachzuziehen.
2. Soll `M8KCFG` auch den Kernel- und Abbild-Dateinamen gegen vorhandene Dateien pruefen (BDOS-Suche) oder nur Namensform (8.3)?
3. Reicht die Tabelle in Segment 0, oder soll der Kernel die Werte zusaetzlich beim Start in eine eigene Struktur uebernehmen (unabhaengig vom Speicher an `D586`)?
