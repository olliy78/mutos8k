# EMTEST: Diagnoseprogramm der Karte EM1024/MMU

Stand 2026-12-23.  CP/A-Programm (U880) fuer Aufbau und Abnahme, **bevor** MUTOS auf der Karte bootet.  Quellen `../emtest/`, Bau `emtest/build.py`,
fertiges Programm `emtest/emtest.com`.  **Nur im Emulator geprueft, nie an Hardware.**

## Aufruf

`EMTEST [RAM|GIDE|Z8001|EM256|VOLL] [1..10|A|D|E|S n] [/N] [/S]`

| Angabe | Wirkung |
|---|---|
| ohne | fragt die Variante ab, dann Menue |
| `1`..`10` | eine Baustufe (`konzept_v2.md` 3.3) |
| `A` | alle Stufen der Variante, Abbruch bei der ersten fehlerhaften |
| `D` | Dauerlauf mit Fehlerzaehler (Wackelfehler), Ende per Taste |
| `E` | Erkennung der Variante (nur Vorschlag) |
| `S 1`..`S 6` | Einzelschritt (braucht `mode_diag` im Sockel MODE) |
| `O` | nur im Menue: Oszilloskop-Schleifen M-A bis M-D |
| `/N` | keine Rueckfragen, keine Seitenstopps |
| `/S` | kurze Speichertests |

Ein Fehler zeigt Soll, Ist, abweichende Bits, Ort und den verdaechtigen Baustein.  **Stufe 4 zerstoert den Speicherinhalt** (RAM-Disk), sie warnt vorher.
Laufzeit (*abgeschaetzt* aus Emulatortakten, ohne Waits): `Z8001 A` rund 5 min, davon Stufe 4 rund 3,5 min (mit `/S` rund 1,6 min).

## Stufen

| Stufe | geprueft | nicht geprueft / Grenze |
|---|---|---|
| 1 | B0H, Segmentbits, `mode` oder `mode_diag`, LED TEST (Rueckfrage) | EM256 hat kein B0H: eine fehlende Karte faellt erst in Stufe 2 auf |
| 2 | PIO Port B, Ruhepegel Port A, IM2-Interrupt und `RETI`, LED RAM EIN | Port-A-Bits ohne Quelle |
| 3 | Attributspeicher 16 x 16, Seitenadresse, PIO A6, LED 8-BIT | |
| 4 | Fenster und `/MEMDI`, `/WE`, Daten-, Adress-, Segmentleitungen, Muster, March C- ueber 16 bzw. 4 Segmente | zerstoerend |
| 5 | RTC, IDE-Register, IDENTIFY, Sektor 0 zweimal; **kein Schreiben auf Laufwerke** | Laufwerk 1 (Slave) |
| 6 | nur Messanleitung und Rueckfrage | per Software nicht pruefbar |
| 7 | Start des U8001, Rechnen, A33/A35, Status-8, LED RUN | |
| 8 | VI, INT-16, NVI-Zaehler, `/STOP`, Busuebergaben, drei Segmentmodi, Befehlsholen aus allen Segmenten, Byte/Wort, March vom U8001, LED INT, `RESET16` | braucht `mode.jed` |
| 9 | Tabellenfenster 8192 Eintraege, 16 Kontexte x 256 Seiten, I/D, Systembetrieb abgebildet (Segment 0: Daten Teilschritt 3, Programmraum 4; Segment 1 bis 15: Programmraum 5, Daten 6), `RESET16`, LED MMU | |
| 10 | V, W, X erlaubt und verboten, auch bei Befehlen und Daten des Systembetriebs, Trap, Fehlerwort, `PROTEN` aus | LED SEGT ist nur im Einzelschritt sichtbar |

## Einzelschritt

`S n`: 1 Reset und Befehlsholen, 2 Adressmuster, 3 Bytezugriffe, 4 E/A, 5 Stapel, 6 Schutzverletzung.  Je Buszyklus zeigt EMTEST Status, R/W, B/W, N/S,
SN, Adresse und AD samt den Pins an U401 und U407/U408, zum Vergleich mit dem Logikpruefstift.  Die echte CPU kann zusaetzliche Holzyklen einschieben (*Annahme*).

## Im Emulator

`K1520EMU` muss die Befehle `emdiag`/`emstoer` und die Diagnosebits von B0H kennen (`a5120emu`, `main`); sonst ueberspringen die Gasttests.
Der Fehler `mapsys n` setzt einen anderen Systemterm in SEGSEL ein: 0 keiner, 1 nur Befehle in Segment 0 (GAL von Plan 61), 2 nur Befehle, 3 nur Segment 0.
`tools/em1024/emtest_lauf.py` startet Laeufe, `tests/test_em1024mmu_emtest.py` prueft alle fuenf Varianten heil und mit eingebauten Fehlern.
Das Verhalten von `mode_diag` im Emulator ist aus `mode_diag.pld` nachgebildet; der Vergleich der Schritt-Tabellen mit dem Emulator prueft also nicht die
Lesart des GAL.  LEDs, Messungen, Takt und Zeitverhalten sind dort nicht pruefbar.  Netzmodell (`--em-schatten`, echte `mode.jed`): Stufen 1 bis 3 und
7 bis 10 ohne Abweichung; 4 (zu langsam), 5, 6 und `mode_diag` nicht.
