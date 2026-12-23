# Plan 65: Serielle Leitungen -- Terminal, Rechnerkopplung, Abschalten unbenutzter Treiber (`mutos-plus`)

**Stand 2026-12-23: L0 bis L6 erledigt (§6); offen nur die Pruefung an echter Hardware (`seriell.md` §4).**  Auftrag 2026-12-17.  Gilt nur fuer `mutos-plus` (Plan 47 §2: Codeaenderung erlaubt, jede mit Test, der ohne sie rot ist; Kernel: Plan 60 Stufen 1-3).

## 1. Auftrag (Projektinhaber 2026-12-17)

* Am A5120.16 sollen **1 Drucker, 1 zusaetzliches Terminal und 1 Leitung zu einem anderen Rechner** (`uucp`, `kermit`, ...) betrieben werden.
* **Terminal an IFSS, Rechnerkopplung an V.24.**
* Der **zweite Druckerplatz** und **tty3** werden nicht gestrichen, sondern **per `#ifdef` abgeschaltet** (im Plus-Bau aus).
* **Ergaenzt 2026-12-17:** `/dev/lp` bleibt in jedem Fall und wird ueber `M8KCFG` eingestellt (heute schon: Plan 54 K4, Bytes 40..42).  **`tty1` und
  `tty2` bekommen zunaechst beide einen `getty`**; `kermit`/`uucp` kommen spaeter hinter den `getty` (Anmeldung eines Kopplungskontos).  **Beide Leitungen
  werden ueber `M8KCFG` eingestellt.**  Der Projektinhaber hat ein Terminal, das IFSS und V.24 kann (Test an beiden Leitungen moeglich).
* Der Treiber **`dev0`** (Major 0 / cdev 10, Bandgeraet-Muster ueber Postfach, ohne Hardware) wird ebenfalls **per `#ifdef` abgeschaltet**
  (Grundlage: `mutos-plus/doc/seg0_studie.md`, Teil A).

## 2. Ausgangslage

**Hardware** (*Kartendoku*, Emulatorentwurf `k1520emu: doc/design/06_k8025_ass.md`; alle seriellen Kanaele auf der ASS K8025):

| Kanal | Stecker | Art | heute |
|---|---|---|---|
| SIO A32 Kanal A (5CH/5DH) | X4 | IFSS | Tastatur K7637 (laut Kartendoku alternativ Zusatzdrucker) |
| SIO A32 Kanal B (5EH/5FH) | X3 | IFSS | Drucker (`/dev/lp`) |
| SIO A33 Kanal A (50H/51H) | X6 | **V.24 mit Steuerleitungen** | `tty1` |
| SIO A33 Kanal B (52H/53H) | X5 | IFSS ohne Steuerleitungen; Takt ueber CTC A34 Kanal 1 nur mit Wickelverbindung X8-X9 (sonst ZRE-CTC K0) | **unbenutzt** |

Mehr als drei Leitungen neben der Tastatur gibt es nur mit einer zweiten Schnittstellenkarte; ein zweiter Drucker hat keinen freien Kanal.

**Software** (*gemessen* bzw. *abgeleitet*, `doc/mutos_io/analyse.md` §7, `mutos-plus/doc/cpa.md` §7):
* Kernel: 4 Leitungen (Konsole + `tty1..tty3`, `ttyhw[4]`, `ttyobuf` 4 x 80 B in `mutos-plus/kernel/asm/abs.s`); Drucker `lpt[2]`, `nlp = 1` (Drucker 2 wird schon abgewiesen).
* `mutos_io` und `mutoscpa` senden `tty1..tty3` alle ueber **Kanal A** (50H); Kanal B (52H) wird nie beschrieben.  Empfang auf beiden Kanaelen ist im Code
  angelegt (`EING_TTY2`/`EING_TTY3`), im Lauf nie erreicht.  Kanal B steht fest auf 7O1.
* `/dev` kennt nur `console` und `tty1`.  `uucp`/`cu` stehen in Plan 56 als "entfaellt (vorerst)"; `kermit` gibt es nicht.
* Emulator: alle Kanaele der K8025 sind ueber Telnet/RFC 2217 nach aussen gefuehrt (`k1520emu: doc/merkposten/serielle_schnittstellen.md`) -- damit im Emulator testbar.

## 3. Festlegungen

0. **L4 (Entscheidung 2026-12-18):** Voreinstellung von `tty1` bleibt **7O1** (vorhandenes Terminal laeuft weiter); **8N1 mit RTS/CTS** ist eine Auswahl in `M8KCFG`.
   **Postfachprotokoll (Entscheidung 2026-12-18):** zwischen Plus-Kernel und `mutoscpa` darf es sich inkompatibel aendern (beide Seiten in unserer Hand, nichts veroeffentlicht); `mutoscpa` muss weiter den **Original-Kernel** bedienen (Erkennung ueber die Faehigkeitsziffer `CFGTAB+16`, `cpa.md` K9.3).
1. **Geraetenummern folgen der Hardware:** `tty1` = SIO A33 Kanal A (V.24, X6), vorgesehen fuer die Rechnerkopplung; `tty2` = SIO A33 Kanal B (IFSS, X5),
   vorgesehen fuer das Terminal.  **Beide mit `getty`** (Entscheidung 2026-12-17); die Kopplung laeuft spaeter ueber eine Anmeldung.  `tty1` und seine
   `M8KCFG`-Felder (Bytes 44..46) behalten ihre Bedeutung; neu ist Kanal B.
1a. **`M8KCFG`:** Drucker (vorhanden), `tty1` (vorhanden) und **`tty2` neu** (Baudrate, Datenbits, Paritaet, Stoppbits; Patch-Block hinten erweitern, Version 1,
   belegte Laenge erhoehen, alte Bloecke bleiben gueltig).  Der Drucker bleibt in jedem Fall; abgeschaltet wird nur der zweite, nie nutzbare Druckerplatz.
2. **Schalter** (Kernel, `mutos-plus/kernel/h/param.h` bzw. Makefile; im Plus-Bau **aus**, ohne `-DPLUSCFG` unveraendert wie das Original):
   `FDDRV` (Treiber `dev0`), `NLP` (Zahl der Druckerplaetze, Plus 1), `NTTY` (Zahl der Leitungen einschliesslich Konsole, Plus 3).  Mit Schalter "an" muss
   der Plus-Kernel wieder den heutigen Umfang haben (Test: Bau mit an und aus).
3. **Feste Adressen:** `ttyhw`, `ttyobuf`, `lpt`/`lpbuf`/`lpmbx`, `fdbuf`/`fdmbx`/`fdu` liegen im festen Block (`abs.s`, E536..).  Vor dem Verkleinern messen, welche
   davon die U880-Seite fest kennt (wie Plan 61 M0b §2); was sie kennt, bleibt an seiner Adresse.
4. Die Kopplung soll **8 Bit transparent** und mit **Hardware-Handshake** (RTS/CTS auf V.24) laufen; IFSS hat keine Steuerleitungen (Terminal mit XON/XOFF).

## 4. Arbeitspakete

| AP | Inhalt | Gastlauf | Abnahme |
|---|---|---|---|
| **L0** | **Bestand:** wer kennt die festen Adressen von `ttyhw`/`ttyobuf`/`lp*`/`fd*` (Quelle `mutoscpa`, `mutos_io`, Tests); was `mutoscpa` fuer tty1..3 heute tut (Kanal, Puffer, Init, Empfang); 8-Bit- und Rohbetrieb des tty-Treibers (V7 `RAW`, `ANYP`, `stty`), Handshake-Moeglichkeiten der SIO-Initialisierung; Emulator: Kanal B erreichbar, Takt (X8-X9). | kurz | Bestand in `mutos-plus/doc/seriell.md` §1, gemessen/abgeleitet/Annahme getrennt |
| **L1** | **Kernel-Schalter:** `FDDRV`, `NLP`, `NTTY` wie §3.2; `conf.c` traegt `nodev` fuer abgeschaltete Eintraege; Groesse messen; `ps`/`pstat` pruefen. | ja | Bau mit Schaltern aus und an; Stufe 1+2 (vor Commit), Stufe 3 zum Abschluss; offenes `/dev/rfd0` bzw. Drucker 2 bzw. tty3 gibt sofort einen Fehler (Test); Original-Rundlauf ohne `-DPLUSCFG` bytegleich |
| **L2** | **`mutoscpa`: tty2 auf Kanal B:** Senden ueber 52H, Empfang, Interrupt; Einstellung in `M8KCFG` (Baudrate/Format fuer Kanal B, Patch-Block hinten erweitern); Platz in `mutoscpa` messen. | ja | Zeichen in beide Richtungen ueber die Emulator-Leitung X5; tty1 unveraendert; `test_plus_cpa*` gruen |
| **L3** | **`getty` an tty1 und tty2:** Geraeteknoten `/dev/tty2` auf der Wurzeldiskette, beide Leitungen in `/etc/ttys`, Login ueber die Telnet-Leitungen des Emulators, Arbeit an Konsole und zwei Terminals zugleich; Einstellung beider Leitungen ueber `M8KCFG` (V.24 und IFSS, je 2 Baudraten). | ja | Login und ein Arbeitstest je Leitung, gleichzeitig; Konsole und Drucker unbeeinflusst; spaeter Pruefung am echten Terminal (Hardware-Pruefliste) |
| **L4** | **Kopplung an tty1:** 8-Bit-Rohbetrieb, RTS/CTS (wenn die SIO-Initialisierung es zulaesst, sonst XON/XOFF mit Begruendung), Dateiuebertragung Host <-> Gast ueber die V.24-Leitung des Emulators (zuerst mit `cat`/`stty raw`), Durchsatz messen. | ja | Datei von 64 KB bitgleich in beide Richtungen |
| **L5** | **`cu`/`uucp` (V7) und `kermit`** (spaeter, hinter dem `getty` als Anmeldekonto): V7 `cu` und `uucp` bauen (Plan 56 nachziehen); fuer `kermit` eine kleine Fassung fuer V7 suchen und bewerten (Groesse, Lizenz) -- Entscheidung des Projektinhabers vor dem Bau. | ja | `cu` gegen einen Host-Partner; `uucp`-Uebertragung; `kermit` nach Entscheidung |
| **L6** | **Abschluss:** Doku (`seriell.md`, `abweichungen.md`, `cpa.md`, `m8kcfg_bedienung.md`), Hardware-Pruefliste (IFSS braucht am Terminal eine Stromschleife bzw. einen Pegelwandler; Wickelverbindung X8-X9 fuer den Takt von Kanal B), Stufe 3, `test_plus_cpa*`. | ja | alles gruen |

Reihenfolge: L0 -> L1 (unabhaengig von L2 und spart Platz in Segment 0 fuer Plan 62/61) -> L2 -> L3 -> L4 -> L5 -> L6.

## 5. Risiken

* Feste Adressen im Block `abs.s`, die die U880-Seite kennt (L0 klaert; sonst bleibt der Platz ungenutzt statt verschoben).
* Takt von Kanal B an echter Hardware nur mit Wickelverbindung X8-X9 (*Annahme* aus dem Emulatorentwurf; Hardware-Pruefliste).
* Interruptlast zweier Empfangskanaele auf der U880-Seite neben Platte und Tastatur (messen in L3/L4).
* `uucp` braucht Platz auf den Disketten und Spool-Verzeichnisse; `kermit` gibt es fuer V7 nur als Fremdquelle (Lizenz pruefen).

## 6. Stand

| AP | Stand | Datum | Commit |
|---|---|---|---|
| L0 | erledigt: `mutos-plus/doc/seriell.md` §1 | 2026-12-17 | c05d8cf |
| L1 | erledigt: Schalter FDDRV/NLP/NTTY, Plus-Bau 35 780 B, Reserve 5 214 B | 2026-12-17 | in mutos-plus |
| L2 | erledigt: tty2 auf Kanal B, `M8KCFG` Bytes 47..50 (belegte Laenge 51), Beweis ueber X5/X6 mit Telnet; Befunde `seriell.md` §2.3 (Eingabering 40 Zeichen, Ausgabe "stockt" nach ~1000 Byte = Seitenanhalt `length` 24 des Treibers, kein Fehler (seriell.md §2.3)) | 2026-12-18 | `02e1919`, `a297b95`; CP/A-Suite 216/1 uebersprungen (`test_plus_cpa*`, 2:25 h) |
| L3 | erledigt: `/dev/tty2` und getty-Zeile (`tools/disks/wurzel_tty2.py`), gleichzeitige Anmeldung und Arbeitstest auf Konsole, tty1, tty2, Drucker druckt | 2026-12-18 | `8f8d2a9` |
| L4 | erledigt: Empfang blockweise (Faehigkeit 3, `MUTOS-PLUS 1.0 3`): Kernel stellt je offener Leitung eine Empfangsanforderung (bis 64 Zeichen), mutoscpa antwortet mit dem Ringinhalt (Ringe 511 Zeichen); Rueckdruck durch Zurueckhalten der Anforderung (TTYHOG/2 bzw. /5); 8 Bit im Rohbetrieb; RTS/CTS auf tty1 (RTS faellt bei 384 Zeichen im Ring, steigt bei 128), Auswahl in `M8KCFG`.  Gemessen: Buendel 64/200/448 Zeichen ohne Verlust auf tty1/tty2; 64 KB mit allen Bytewerten bitgleich Gast->Host (~650 B/s, 6 von 6) und Host->Gast (~175 B/s, begrenzt durch `dd bs=1`); Fehler im eigenen RTS-Schreiben (WR5 nicht unter DI, verlorene Sendebytes) gefunden und behoben (`seriell.md` §2.7).  Kernel 35 016 B Text+Daten (+338), BSS +156, Reserve **7 102 B**.  Originalkernel mit neuem mutoscpa: Einzelzeichenbetrieb wie bisher; neuer Kernel mit altem mutoscpa haengt (zulaessig nach Entscheidung 2026-12-18, Rueckfall offen). Stufe 2 (63): gleich nach Maskierung der Adressspalten fuer Referenz plus (`dab28c6`); CP/A-Suite mit dem L4-Kernel 223 bestanden (2:47 h, nach Nachtrag des neuen mutoscpa-Segments BF40 in `test_plus_cpa_quelle`); Stufe 3 (`--lage-kontrolle`, 4 985 s): 100 Tests und pad2/16/64/256 je 44 Tests ohne Abweichung; Kontrolle `f8lage` nach L4 auf `KREG_PAD=20` umgestellt (Ketten 7/6 bei Versatz 0), Nachlauf rot wie verlangt (`la_swap` haengt, `work/l4v/s3f8`) | 2026-12-19 | `1234337`..`72dff2f`, `dab28c6`, `6ee0873`, `2b45774` |
| L5 | `cu`, `uucp` erledigt: aus V7 gebaut, `cu` gegen Host-Partner, `uucp` zwischen zwei Emulatoren bitgleich, Fehlerfaelle; Diskette `v7erg4`; Bedienung und Grenzen `seriell.md` §3.  `gkermit` (G-Kermit 2.01, GPL) portiert, `seriell.md` §3.4 | 2026-12-23 | `d5e2739`, `5344f47` |
| L6 | erledigt: Doku (`seriell.md` §3/§4, `m8kcfg_bedienung.md` tty1-Handshake, `cpa.md` Block und `CFGTAB`), Hardware-Pruefliste `seriell.md` §4.  Stufe 3 und CP/A-Suite `voll` (230 bestanden) vom 2026-12-22 gelten weiter: Kernel und `mutos_io` sind seither unveraendert (`git diff 2789f92` leer).  Hardware selbst nicht geprueft | 2026-12-23 | `081958d` |

## 7. L5: Kandidaten fuer `kermit` (Recherche 2026-12-23, vor der Entscheidung)

Angaben der Projektseite `kermitproject.org` (`gkermit.html`, `ek.html`, `archive.html`, `licensing.html`), nicht selbst gemessen:

| Fassung | Lizenz | Groesse | C-Dialekt | Bewertung |
|---------|--------|---------|-----------|-----------|
| **G-Kermit 2.01** (2021; Grundlage 1.00 von 1999) | GPL | Programm 40 KB auf PDP-11 mit 2.11BSD, auch **ohne** getrennten Befehls- und Datenraum (`bsd211`, `-DSMALL`); Quelle 211 KB als tar | ANSI-Teile in `#ifdef __STDC__`; Namen in 7 Zeichen eindeutig | fertiges Programm (`-s`, `-r`, `-g`); 2.01 scheiterte auf V7 an `malloc.h`/`stdlib.h`, dagegen gibt es `NOSTDLIB`; ein Erfolg auf V7 ist nicht berichtet |
| **E-Kermit 1.8** (2021) | BSD, 3 Klauseln | Objekt rund 15 KB auf Intel | ANSI, muss nach K&R umgeschrieben werden | nur Protokollkern; Bedienung und Leitungsteil selbst schreiben |
| **Kermit 3.0** (1984) | BSD, 3 Klauseln (Sammelaussage fuer das Archiv) | eine Quelldatei; Groesse nicht genannt | fuer 4.1 bis 4.3BSD, *Annahme*: K&R | alt, kurze Pakete; am naechsten an V7 |
| C-Kermit 4E (1989) | BSD (wie oben) | nicht ermittelt | auch fuer V7 gelistet | *Annahme*: braucht getrennten Befehls- und Datenraum, zu gross |

**Empfehlung:** G-Kermit, wenn die GPL im Baum recht ist (eigener Ordner mit Lizenztext; es wird nichts dagegen gelinkt); sonst Kermit 3.0.  **Entschieden 2026-12-23: G-Kermit 2.01**, umgesetzt (`seriell.md` §3.4).
