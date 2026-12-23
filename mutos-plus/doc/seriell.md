# Serielle Leitungen am A5120.16 (Plan 65)

Stand 2026-12-17.  Bezug: `doc/plan/65_serielle_leitungen.md`.  Kennzeichnung: *gemessen* (Lauf/`rg` mit Befehl), *abgeleitet* (aus Quelle gelesen, nicht im Lauf geprueft), *Annahme*.
Dieser Abschnitt 1 ist AP **L0 (Bestand)**; keine Aenderung, kein Gastlauf (die Maschine war fuer andere Laeufe reserviert).

## 1. Bestand (L0)

### 1.1 Wer kennt die festen Adressen von `ttyhw`, `ttyobuf`, `lpt`/`lpbuf`/`lpmbx`, `fdbuf`/`fdmbx`/`fdu`?  -- **Niemand ausserhalb des Kernels** (Befund: Schalter-Umbau erlaubt)

* **Mechanismus** (*abgeleitet*, Quelle): jede Nachricht an die U880-Seite (Platte, Drucker, Konsole/tty, Roh-Floppy) geht ueber `mapalloc(mp, n)` -> `mapstart` -> Wort bei **0006** -> `ISR_ANFRAGE` liest die
  Zeigeradresse dort und merkt sie im DCB (+4/+5, `mutoscpa.mac:2711`), `MELDEN` schreibt Status/Zaehlung an diese Adresse zurueck.  Die Adresse des Postfachs (`rkmbox`), der tty-Eintraege (`ttyhw[d]`,
  `tty.c:177/214`, Klasse 4), der Druckereintraege (`lpmbx[d]`, `lp.c:315`) und der Floppy (`fdmbx`, `dev0.c:213`) wird **bei jeder Nachricht** neu uebergeben; die Ausgabepuffer (`ttyobuf[d]`, `lpbuf[d]`,
  `fdbuf`) stehen als `mb_addr` **in** der Nachricht (`tty.c:49/174`, `lp.c:312`), `fdu` ist nur Kernelzustand.  `lpt` (Druckerzustand) und `ttyt` sind reiner Kernelzustand.
* **Empfang:** ein Zeichen von der seriellen Leitung geht **nicht** ueber den Speicher: `EING_ZEICHEN` gibt es mit `OUT (0ACH),A` und den Vektor mit `OUT (0ADH),B` an den Z8000 (`mutoscpa.mac:1442`), `tcrint` im Kernel
  bekommt das Zeichen im Argument (`ch >> 8`).  Kein fester Speicherort.
* **Suche** (*gemessen* mit `rg`, 2026-12-17): die Adressen aller Objekte (D26A, D2A2, D3E2, D416, D516, D540, D558, D566 im Original und im Plus-Kernel vor Plan 61 M0b; E53A .. E836 seit M0b) und die Namen `ttyhw|ttyobuf|lpbuf|lpmbx|fdmbx|fdbuf|fdu`
  kommen in `mutos_io/` (beide Fassungen `mutosio.mac`, `mutoscpa.mac`), `mutos-plus/mutos_io/src/m8kboot.mac`, `tests/`, `tools/`, `userspace/` **nicht** vor -- ausser in den Werkzeugen, die die Adressen aus `abs.s`
  lesen (`tools/plus/seg0karte.py`, `tests/test_plus_seg0.py`).  Die Messung von Plan 61 M0b (Boot, Stufe 1-3 und `test_plus_cpa*` gruen mit dem verlegten Block) bestaetigt es im Lauf.
* **Folge fuer L1:** der feste Block darf schrumpfen und wandern; es gibt nichts, das auf einer Adresse bleiben muesste.  Fest bleiben nur das Wort 0006, die Tabelle EB80 (`M8KBOOT`) und `u` bei FC00.

### 1.2 Hardware: die seriellen Kanaele (*abgeleitet* aus der Kartendokumentation im Emulatorentwurf)

Quelle: `../a5120emu/doc/design/06_k8025_ass.md` (§1, §9, §10) und `19_serielle_schnittstellen.md`; alle seriellen Kanaele des A5120.16 liegen auf der ASS K8025:

| Kanal | Stecker | Anschlussart | Taktquelle | Belegung heute |
|---|---|---|---|---|
| SIO A32 Kanal A (5CH/5DH) | X4 | IFSS | CTC A34 K0, fest 9600 Bd | Tastatur K7637 |
| SIO A32 Kanal B (5EH/5FH) | X3 | IFSS | CTC A34 K0, fest 9600 Bd | Drucker (`/dev/lp`) |
| SIO A33 Kanal A (50H/51H) | X6 | **V.24** mit RTS/CTS/DTR/DCD (`/CTSA = V106 ^ V107`, `/DCDA = V109 ^ V107`) | ZRE-CTC K0 (Brueckung W1:7 wie gezeichnet) oder CTC A34 K2 (W1:7 versetzt) | `tty1` |
| SIO A33 Kanal B (52H/53H) | X5 | **IFSS ohne Steuerleitungen** (`DCDB` folgt nur V107) | ZRE-CTC K0 (Wickelverbindung X7-X8 wie gezeichnet) oder CTC A34 K1 (**Wickelverbindung X8-X9**) | unbenutzt |

* Mehr als diese vier Kanaele gibt es nicht; ein zweiter Drucker haette keinen freien Kanal (Plan 65 §2).  Der **zweite Druckerplatz** des Kernels ist daher kein Treiber fuer eine zweite Leitung, sondern ein
  Platz fuer ein zweites Druckergeraet ueber **dieselbe** Mailbox-Klasse 1; die U880-Seite hat nur einen Druckerblock (`DCB1`, eine Einheit, `TAB_KL1`), `lpopen` lehnt Einheit 1 schon heute ab (`nlp = 1`).
* **Baudrate (*abgeleitet*, Annahme zu pruefen):** `INIT_SIO` programmiert nur den Zeitkonstanten-Teiler von **CTC A34 Kanal 2** (Port 5AH, 9600/TC) -- der wirkt auf A33-A **nur mit versetzter Bruecke W1:7**;
  wie gezeichnet kommt der Takt von der ZRE-CTC K0 (dort stellt ihn das BIOS ein).  Fuer Kanal B gilt dasselbe mit CTC A34 Kanal 1 (Port 59H) und der Wickelverbindung X8-X9.  `M8KCFG` laesst die
  Bruecke W1:7 als Annahme stehen (`m8kcfg_bedienung.md` Zeile "tty1 baud").  Kanal B bekommt also **nur dann** einen eigenen Takt, wenn X8-X9 gewickelt ist (Hardware-Pruefliste, Plan 65 §5).

### 1.3 Was `mutoscpa` fuer `tty1..tty3` heute tut (*abgeleitet*, `mutoscpa.mac` Zeilen ~1417-1630 und 2705-2760)

| Thema | Befund |
|---|---|
| **DCBs** | `DCB4`/`DCB5`/`DCB6` = tty1/tty2/tty3, Vektoren **28H / 2CH / 30H** zum Z8000, Z80-Puffer `BUF_TTY1..3` (DCB-Layout `2705`); Klasse 2, Einheit 1..3 (Einheit 0 = Konsole `KONSOLE_AUS`) |
| **Senden** | `TTY1_AUS`/`TTY2_AUS`/`TTY3_AUS` bauen je einen Auftrag (`AUF3`..`AUF5`, Zeiger und Zaehler aus der Nachricht +2/3, +14/15) und rufen `SIO_SENDEN`; **alle drei senden ueber Kanal A** (`OUT (50H)`, Status `IN (51H)`, Bit 2 = Tx-Puffer leer); Kommentar im Code: "Befund, nicht beabsichtigt?".  Kanal B (52H/53H) wird **nie beschrieben**.  Ein Auftrag laeuft zur Zeit (`V_SIO_ZEIGER`, `V_SIO_REST`, `V_SIO_IY`, ein gemeinsamer Satz fuer alle Leitungen) |
| **Sende-Interrupt** | `ISR_SIO_A_TX` und `ISR_SIO_B_TX` rufen beide `SIO_BYTE` (sendet weiter ueber **50H**); am Ende `LD A,28H / OUT (51H)` (Tx-Interrupt zuruecksetzen, nur Kanal A) und Rueckruf `TTYn_FERTIG` ueber `V_SIO_RUECK` |
| **Empfang** | `ISR_SIO_A_RX` (Kanal A) -> Ring `QUEUE_TTY1`, `ISR_SIO_B_RX` (Kanal B) -> Ring `QUEUE_TTY2`; beide: Status lesen (Bit 0 Zeichen da), Zeichen `AND 7FH`, `QUEUE_PUSH`, Klasse 4 melden (Bit 1 bzw. 2 der Maske `08H`); `EING_TTY1`/`EING_TTY2` (Vektor 26H/2AH) bzw. `EING_TTY3` (2EH, **ohne Ring-Fuellung: QUEUE_TTY3 wird von keiner ISR gefuellt**) holen es ab.  Ein voller Ring (Tiefe 40, Index 04H..2BH) wirft das **neue** Zeichen weg (`V_VERLUST`).  Im Lauf bisher nie erreicht (Kommentar `mutoscpa.mac:1417`) |
| **Init** | `INIT_TTY1` (Ring + `INIT_SIO`), `INIT_TTY2` (nur Ring), `INIT_TTY3` (nur Ring).  `INIT_SIO` setzt CTC 5AH (Kanal 2: Steuerwort 07H, Zeitkonstante `SIO_TC`, per `CFG_SERIAL` aus `M8KCFG` Byte 43 patchbar), schreibt `TAB_SIO_A` (9 Byte) nach 51H und `TAB_SIO_B` (11 Byte) nach 53H per `OTIR`, traegt die IM-2-Vektoren ein (`INTVEC+30H..3EH`: B-Tx, B-Rx (3 Eintraege), A-Tx, A-Rx (3 Eintraege)) |
| **Format** | A: `18H` (WR0 Reset), `04H,45H` (WR4: x16, 1 Stopp, Paritaet **ungerade**), `05H,28H` (WR5: Tx 7 Bit, Tx an, **RTS und DTR nicht gesetzt**), `03H,41H` (WR3: Rx 7 Bit, Rx an, **kein Auto-Enable**), `01H,1EH` (WR1: Tx-/Rx-Interrupt, Status-Vektor).  B: gleiche Werte plus `02H,30H` (WR2: Basisvektor 30H) -- also ebenfalls 7O1 mit x16-Takt |
| **Konfiguration** | nur Kanal A ueber `M8KCFG` (Bytes 43..46: Zeitkonstante, WR3, WR4, WR5; `CFG_SERIAL` patcht `SIO_TC+1` und `TAB_SIO_A+2/4/6`); Kanal B hat keine Felder, der Patch-Block ist hinten erweiterbar (Plan 65 L2) |
| **UDOS-Fassung** | `mutosio.mac` ist in diesem Teil gleich gebaut (Kanal A fuer alle drei Leitungen) -- *abgeleitet*, nicht Teil des Plus-Betriebs |

Folgerung fuer L2: Senden ueber **52H/53H** fuer Einheit 2 mit eigenem Auftragsblock, eigener Tx-Interruptbehandlung (`ISR_SIO_B_TX` setzt Tx-Reset auf **53H**), eigene Fertigmeldung `TTY2_FERTIG`;
`QUEUE_TTY3`/`EING_TTY3`/`TTY3_AUS`/`DCB6` werden mit `tty3 aus` im Kernel nie angesprochen und koennen bleiben.

### 1.4 Rohbetrieb und 8 Bit im tty-Treiber (*abgeleitet*, `mutos-plus/kernel/c/tty.c`, `tty2.c`, `h/tty.h`)

* **Modi des V7-Treibers vorhanden:** `RAW` (040), `CBREAK` (02), `TANDEM` (01), `ODDP` (0100), `EVENP` (0200), `ECHO`, `CRMOD`, `XTABS` ... (`mutos-plus/kernel/h/tty.h:145-155`), gesetzt ueber `stty`/`TIOCSETP`
  (`ttioccomm` im `tcioctl`); Vorgabe beim ersten Oeffnen `t_flags = 0x518`, `t_state = 0x14` (`tcopen`).
* **Eingang** (`ttyinput`, `tty2.c:404`): `c &= 0377; if ((t_flags & RAW) == 0) c &= 0177;` -- im Rohbetrieb bleiben **alle 8 Bit** erhalten, ausserhalb wird das Paritaetsbit abgeschnitten.  Im Rohbetrieb gibt es
  keine Zeilenbearbeitung, kein `^S/^Q` (die Zeichen gehen als Daten durch), `ttread` liefert, was da ist (`t_rawq`).
* **Ausgang (nicht 8-Bit-sauber):** `tcstart` (`tty.c:140`): `if (t_flags & 0x20 /* RAW */) *cp++ = c & 0x7F;` -- im Rohbetrieb wird beim **Senden** Bit 7 abgeschnitten; ausserhalb des Rohbetriebs gelten Zeichen > 0x7F als
  Verzoegerungscodes (`0x80` = Seitenumbruch-Merker, sonst `timeout(ttrstrt, ..)`).  Fuer eine 8-Bit-Kopplung muss `tcstart` im Rohbetrieb `c` unmaskiert uebergeben (Kernelaenderung, L4).
* **Strecke Leitung -> Kernel -> Leitung** ist insgesamt heute 7-Bit: SIO 7 Bit mit Paritaet (WR3/WR4/WR5), `ISR_SIO_*_RX` maskiert `AND 7FH`, `tcstart` maskiert im Rohbetrieb.  Fuer 8-Bit-Betrieb sind drei Stellen
  zu aendern: WR3 (Rx 8 Bit), WR4 (keine Paritaet), WR5 (Tx 8 Bit) ueber `M8KCFG` (Kanal A existiert; Kanal B Plan 65 L2), `AND 7FH` in der Empfangs-ISR (eine Stelle je Kanal), `tcstart` im Kernel.
* **Flusssteuerung im Treiber:** `TANDEM` (XON/XOFF, `ttyinput` ruft `ttyblock`, V7) sendet XOFF/XON an den Partner, wenn die Rohschlange voll wird; das Anhalten der eigenen Ausgabe durch ein empfangenes `^S`
  gilt nur ausserhalb des Rohbetriebs.  Rohbetrieb mit Software-Flusssteuerung ist also nicht vorgesehen -> fuer `kermit`/`uucp` braucht man Hardware-Handshake oder eine Protokollebene mit eigener Fensterung.

### 1.5 Handshake-Moeglichkeiten der SIO-Initialisierung (*abgeleitet*, Z80-SIO-Registerbeschreibung; fuer den Emulator siehe 1.6)

* **Ausgang RTS/DTR:** WR5 Bit 1 = RTS, Bit 7 = DTR.  Heute `28H`: beide **aus**.  Ohne RTS=1 sieht der Partner kein Sendebereit.  Zu aendern ueber das `M8KCFG`-Byte WR5 (Kanal A) -- z. B. `EAH` (8 Bit, Tx an, RTS, DTR).
* **Eingang CTS/DCD:** WR3 Bit 5 = "Auto Enables": mit 1 steuert **CTS** den Sender und **DCD** den Empfaenger selbsttaetig (der Sender haelt an, solange CTS fehlt, ohne Software).  Heute `41H`: aus.  CTS/DCD lassen
  sich sonst ueber RR0 (Bits 3/5) abfragen; die ISR beachtet RR0 nur auf Bit 0 (Zeichen) und Bit 2 (Tx leer), `INIT_SIO` setzt WR1 ohne External/Status-Interrupt-Freigabe fuer Aenderungen der Steuerleitungen
  (WR1 = `1EH`: Bit 0 = 0).  Mit Auto Enables **ohne** Software-Beteiligung genuegt also WR3 = `E1H` (8 Bit, Auto Enables, Rx an) auf Kanal A.
* **Empfangsseitiger Rueckstau (RTS fallen lassen, wenn der Ring voll wird):** noch nicht im Code (der Ring wirft ein neues Zeichen weg).  Ein Halte-RTS braeuchte eine Schwelle in `QUEUE_PUSH`/`ISR_SIO_A_RX`
  (Plan 65 L4); das 40-Zeichen-Ring ist kurz (bei 9600 Bd ~42 ms), die Z8000-Seite holt die Zeichen ueber Klasse 4 ab, wenn die U880-Hauptschleife dran ist (`mutoscpa` bedient Klassen reihum, Platte blockiert
  synchron, siehe `TASTE_ZWISCHEN`).  *Annahme*: bei Plattenzugriffen bleiben Zeichen deshalb kurzzeitig liegen; mit 8 Bit Rohdaten und 9600 Bd ist ein Ueberlauf **moeglich** (`V_VERLUST` zaehlt).
* **IFSS (Kanal B)** hat keine Steuerleitungen (Emulatorentwurf §10): `DCDB` folgt V107 nur wenn an der V.24 etwas haengt.  Das Terminal an IFSS braucht daher XON/XOFF (ausserhalb des Rohbetriebs gut
  moeglich, `ttyinput`/`tcstart` implementieren es).

### 1.6 Emulator: Kanal B, Takt, Ausgabewege (*abgeleitet* aus dem Emulatorentwurf `a5120emu`; **nicht im Lauf geprueft**)

* **Ausfuehrung:** jeder der drei Kanaele A33-A, A33-B, A32-B ist ein `SerialAnschluss` des `SerialHub` der `A5120Machine` (Reihenfolge Index 0 = DFUE/V.24, 1 = DFUE/IFSS, 2 = Drucker; die Tastatur nicht einstellbar) und laesst
  sich nach aussen fuehren als **Telnet**, **RFC 2217** (Client oder Server) oder **Datei** (nur Senden); Kanal B (A33-B) ist damit auch vom Emulator erreichbar (`doc/merkposten/serielle_schnittstellen.md`).
* **Takt:** Wandler taktet in **Maschinenzeit** nach der vom Gast programmierten Baudrate (SIO-Teiler x CTC-Takte); Taktquellen von Kanal B: ZRE-CTC K0 (`X7-X8`, gezeichnet) oder CTC A34 K1 (`X8-X9`).
  Die Tabelle `06_k8025_ass.md` §10 fuehrt je Schnittstelle "Taktquellen (Index 0 = gezeichnet)", also mehrere waehlbare Quellen; *Annahme*: die Wahl "CTC A34 K1 (X8-X9)" ist im Emulator einstellbar -- im L2-Lauf zu setzen und zu pruefen, sonst gilt ZRE-CTC K0.
* **Steuerleitungen im Emulator:** RTS-Halt greift erst, wenn der Gast RTS einmal gesetzt hat ("CP/A und SCPX am A5120 setzen RTS auf A33-A nie"); danach haelt der Wandler den Empfang sofort an.  Mit CTS-Auto-Enable
  (WR3 Bit 5) und RTS aus dem Gast ist ein Handshake mit einem RFC-2217-Partner im Emulator daher **testbar**.  Nullmodemkreuzung (RTS->CTS, DTR->DSR/DCD) nur in der Rolle Server.
* **Binaerdaten:** "XON/XOFF beachten" des Emulators haelt den **eigenen** Empfang an, wenn der Gast 13H sendet -- fuer Binaerdaten aus (Merkposten); Telnet-Transport verdoppelt/escapt `FFH` (IAC) und behandelt CR/NUL
  (*Annahme*: fuer die 64-KB-Pruefung von L4 mit RFC 2217 oder Datei statt Telnet testen).

### 1.7 Offene Punkte fuer die folgenden APs (nicht gemessen)

*Stand L0; alle vier sind mit L1 bis L4 erledigt (Abschnitt 2).*

1. **L2:** Kanal-B-Senden und -Tx-Interrupt (Abschnitt 1.3), Einstellung der Taktquelle im Emulator, `M8KCFG`-Felder fuer Kanal B; Platz in `mutoscpa` (Segment 9000H) messen; ob `QUEUE_TTY2` bei dem aktuellen Ring (40 Zeichen) fuer das Terminal reicht.
2. **L3:** `/dev/tty2` und `getty`; Konsole bleibt `tty0` -- die Konsole (Einheit 0) geht ueber BIOS `CONOUT` (`KONSOLE_AUS`), nicht ueber die SIO.
3. **L4:** `AND 7FH` in der Empfangs-ISR, 8 Bit in WR3/WR4/WR5, `tcstart` im Rohbetrieb ohne Maskierung, RTS-Halt oder Protokollfensterung, Durchsatz bei 9600 Bd gegen den Emulator (Zeichentakt) und gegen die U880-Auslastung.
4. **Kernel `NTTY = 3`** (Plan 65 L1): `tty3` und die Einheit 3 der U880-Seite werden vom Kernel nie angesprochen; `ps`/`pstat -t` zaehlen `cf_8c94` (`nkl11`) Leitungen.

### 1.8 Was `M8KCFG` und `mutoscpa` fuer tty2 und die Konfiguration beider Leitungen brauchen (Vorgabe des Projektinhabers 2026-12-17; Umsetzung in L2/L3)

Vorgabe: der Drucker `/dev/lp` bleibt in jedem Fall und wird weiter ueber `M8KCFG` eingestellt (Bytes 40..42: WR3, WR4, WR5 von SIO A32 B; unveraendert, Takt fest 9600 Bd); `tty1` und `tty2` bekommen beide einen `getty`; beide
Leitungen werden ueber `M8KCFG` eingestellt.  *Abgeleitet* aus `m8kboot.mac` (Patch-Block) und `mutoscpa.mac` (`CFG_SERIAL`, `CFGTAB`):

* **Patch-Block** (128 Byte, `m8kboot.mac` ab `CFG:`): genutzt sind heute 0..46 (`CFGLEN` = 47); **47..126 sind frei**.  Fuer tty2 (SIO A33 B): ein Byte Zeitkonstante (CTC A34 Kanal 1, Port 59H, nur mit X8-X9 wirksam) und
  drei Bytes WR3/WR4/WR5 -- also **47..50**, `CFGLEN` 51.  Aeltere Bloecke (Laenge 31, 40, 47) gelten weiter: fehlende Felder bleiben die Vorgaben des Abbilds (Mechanismus `CFGMIN`/`CFGK3`).  Fuer den Handshake
  von tty1 (RTS/CTS) und 8 Bit brauchen die vorhandenen Bytes 44..46 keine neuen Felder: sie sind fertige Registerwerte (WR3 `E1H`, WR4 `04H`/`45H`, WR5 `EAH`, siehe 1.5); neu ist nur die Auswahl im Dialog.
* **`CFGTAB` im Abbild** (`mutoscpa.mac:2382`, 32 Byte, Block-Byte 31 + n): belegt sind +0..+15; **+16 und +17 sind Zellen, die `M8KBOOT` nach dem Kopieren selbst setzt** (Faehigkeitsziffer des Kernels,
  Swap-Kennzeichen, `m8kboot.mac:336/338`), +18..+31 reserviert.  Die tty2-Felder koennen also **nicht** 1:1 auf +16..+19 landen: entweder die neuen Block-Bytes 47..50 nach **CFGTAB+18..21** kopieren
  (`LD BC,CFGLEN-31` und die Zuordnung in `m8kboot.mac:331` anpassen) oder die beiden `M8KBOOT`-Zellen verlegen.  Der Adresswert `CFGTAB EQU 0A286H` in `m8kboot.mac` und `build.py --check` ziehen mit.
* **`mutoscpa`:** `CFG_SERIAL` (nach `INIT`, vor `INIT_SIO`) muss `TAB_SIO_B` patchen (Offsetwerte im 11-Byte-Feld: WR4 an Stelle +4, WR5 +6, WR3 +8; WR2 `30H` bleibt) und die Zeitkonstante in einen **neuen** `SIO_TC2`-Operanden
  fuer CTC 59H (`INIT_SIO` programmiert heute nur 5AH); dazu die Kanal-B-Sende- und -Tx-Interruptbehandlung aus 1.3 (Auftrag ueber 52H/53H, Tx-Reset `28H` nach 53H) -- das alles in Segment 9000H/9400H, dessen Platz
  zu messen ist (`plan 61 §4`: "45 B in 9000H" frei; *Annahme*, reicht fuer die Registerwerte, fuer eine zweite Sendeschleife kaum -- sonst Verlagerung in ein anderes Segment).
* **`M8KCFG`** (`m8kcfg.mac`): Dialog je Leitung (Baudrate, Datenbits, Paritaet, Handshake; tty1: RTS/CTS aus/ein, tty2: XON/XOFF), Kodierung in die Registerwerte (`CFG_SERIAL` kopiert sie nur), `Version` unveraendert (`CFGVER` 1,
  Laenge steuert die Faehigkeit), `mutos-plus/doc/m8kcfg_bedienung.md` erweitern; Test `tests/test_plus_cpa_lader.py` (19 Tests Patchblock/Dialog) um die neuen Felder erweitern.
* **getty/`/etc/ttys`** (L3): `tty1` und `tty2` je eine Zeile mit `getty`, Knoten `/dev/tty2` (Major 0, Minor 2) auf der Wurzel; der Drucker braucht nichts davon.

## 2. Umsetzung L2 und L3 (2026-12-18)

### 2.1 L2: tty2 in `mutoscpa` (SIO A33 Kanal B)

* **Was geaendert ist** (`mutos-plus/mutos_io/src/mutoscpa.mac`, `m8kboot.mac`, `m8kcfg.mac`, `build.py`): `TTY2_AUS` sendet ueber Kanal B (`SIOB_SENDEN`/`SIOB_BYTE`, Ports 52H/53H, eigener Auftragszustand `V_SIOB_*`,
  `ISR_SIO_B_TX` mit eigenem Rueckruf), `INIT_SIO` programmiert CTC A34 Kanal 1 (Port 59H, Zeitkonstante `SIO_TC2`); `CFG_SERIAL` setzt `TAB_SIO_B` (WR3/WR4/WR5) und `SIO_TC2`; `M8KBOOT` kopiert die
  Block-Bytes 47..50 nach `CFGTAB+18..21` (nicht nach +16/+17: das sind Zellen von `M8KBOOT`); `M8KCFG` fragt drei neue Werte (tty2 Baudrate, Datenbits, Paritaet) und schreibt die belegte Laenge 51; aeltere
  Bloecke (31, 40, 47) werden beim Lesen mit den Standardwerten (9600 7O1) aufgefuellt.  tty1 und der Drucker sind unveraendert (Bytes 40..46).  Die Abweichung von der Plan-Annahme "47..50" gibt es nicht: die Bytes
  liegen wie geplant, nur die Zielzellen in `CFGTAB` mussten ausweichen.
* **Platz in `mutoscpa` (*gemessen*, M80-Listing):** das Abbild ist **unveraendert gross** (Datei 7424 B, Speicherabbild 14 696 B); der neue Code (~164 B) steht in der Fuelluecke hinter `V_SIO_RUECK` (200 -> 36 B Fuellbytes).
  Frei danach: Segment 9000H **21 B** (endet vor 93EBH, `CFG_SERIAL` +16 B), Segment 9400H **63 B** (endet vor A3C1H, wie vorher) und **36 B** Fuellbytes hinter dem Kanal-B-Code; `M8KBOOT`-Code 057EH von 0580H erlaubt (**2 B** Luft; ein
  zweites `LDIR` kostet 12 B, daher ohne zweites Laden der Laenge und von `HL`).  Es bleibt also kaum Platz fuer weitere Felder in `M8KBOOT`; L4 (8 Bit, Handshake) kommt ohne neue Felder aus (nur andere Registerwerte).
* **Beweis (*gemessen*, `tests/test_plus_cpa_l2.py`, Python-Bindung des Emulators, `tools/plus/seriell_lauf.py`):** `k1520dbg` hat keine seriellen Transporte; die Maschine wird deshalb aus Python gebootet (gleiche Hardware, Platten und Bootfolge wie
  `cpa_lauf`), die Leitungen X6 (tty1) und X5 (tty2) laufen als Telnet-Server, ein Telnet-Client auf dem Host liest und schreibt.  Ergebnis: `cat datei >/dev/tty2` erscheint auf **X5** (nicht auf X6), eine Zeile, die der Host
  auf X5 sendet, liest der Gast aus `/dev/tty2`; ebenso tty1 auf X6.  Die serielle Statuszeile des Emulators zeigt, was der Gast programmiert hat: tty1 und tty2 9600 Baud, 7 Datenbits, ungerade Paritaet; mit dem Block
  (Zeitkonstante 2, 8N1) **4800 Baud, 8 Datenbits, keine Paritaet** an X5, tty1 unveraendert.  Rot ohne die Aenderung: der Stand vor L2 (git `1d51251`) sendet tty2 ueber Kanal A, der Text steht auf X6 und nichts auf X5
  (`test_alter_mutoscpa_sendet_tty2_ueber_kanal_a`).
* **Emulator:** nichts geaendert, nichts vermisst.  Fuer die Baudrate muss `taktquelle` der Leitung auf "CTC A34" stehen (Kanal A: K2 mit versetzter Bruecke W1:7, Kanal B: K1 mit der Wickelverbindung X8-X9); mit der
  Vorgabe (ZRE-CTC K0) zeigt der Emulator `baud_nenn = 0` fuer tty1 (der Gast programmiert dann keinen Takt, den der Emulator verwendet).  `k1520dbg` ohne Transporte ist **kein** Fehler des Emulators, die Bindung ist der vorgesehene Weg.

### 2.2 L3: Wurzeldiskette und Anmeldung

* `tools/disks/wurzel_tty2.py` baut aus einer MUTOS-Wurzeldiskette (Typ 1, `mutos8k_ss77_26x128`) eine Kopie mit dem Geraeteknoten `/dev/tty2` (Zeichengeraet 0,2, Modus 0622 wie tty1) und `12tty2` in `/etc/ttys`
  (`1` = an, `2` = Modus von `/etc/getty` wie tty1); `bau_wurzel_wega.py --tty2` tut dasselbe fuer die Wurzel im Format 1 (WEGA 9x512).  Die Wurzeldiskette des Emulatorprojekts bleibt unberuehrt (Kopie); fuer die Typ-2-Wurzel
  (`root_8x512`) gibt es den Aufruf noch nicht.
* **Beweis (*gemessen*, `tests/test_plus_cpa_l3.py`):** nach dem Ende der Einzelbenutzer-Sitzung (^Z) startet `init` ein `getty` auf der Konsole, tty1 **und tty2**; auf X6 und X5 erscheint `login: `, die Anmeldung als `root`
  gelingt auf beiden Telnet-Leitungen und der Konsole **gleichzeitig**, je ein Arbeitstest (`/bin/ls /dev;/bin/cat /etc/ttys`) liefert auf beiden Leitungen den Inhalt mit `tty2` und `12tty2`, und `cat /etc/motd >/dev/lp` druckt
  weiter (Telnet-Server auf der Druckerleitung X3).  Rot ohne die Wurzel-Aenderung: mit der Wurzeldiskette des Emulatorprojekts bleibt X5 stumm (`test_ohne_wurzelpatch_schweigt_tty2`).

### 2.3 Befunde (vorhandene Eigenschaften, nicht durch L2/L3 verursacht)

1. **Lange Eingabezeilen gehen verloren:** der Ring `QUEUE_TTY1/2` hat 40 Zeichen und die U880-Hauptschleife liefert ein Zeichen je Klasse-4-Runde; eine Zeile von ~150 Zeichen, die der Host mit voller Leitungsgeschwindigkeit
  schickt, kommt verstuemmelt an (`V_VERLUST` zaehlt).  Kurze Zeilen (< 40 Zeichen) sind unkritisch.  Fuer L4 (Datei ueber die V.24) ist das die Frage der Flusssteuerung.  Was es braeuchte (*Entwurf*, nicht umgesetzt): (a) den Ring vergroessern - die Ringe stehen im Segment C8B6 (4 x 44 B, Index 04..2BH), ein groesserer Ring braucht Platz in diesem Segment (Zeiger-Bytes und `QUEUE_WEITER` auf andere Grenze); (b) XOFF/XON (`TANDEM` im Treiber blockt nur den Kernel-Rohring, nicht den U880-Ring) oder RTS am Kanal (WR5 hat RTS/DTR aus, 28H); (c) der Zaehler `V_VERLUST` zeigt, ob und wie viele Zeichen fielen.  Die einfachste Massnahme ist ein Ring von 128 B je Leitung statt 44 B (Platzbedarf 3 x 84 B) mit Index 1 Byte.
2. **Ausgabe "stockt" nach ~1000 Byte: kein Fehler, sondern der Seitenanhalt des Treibers (*gemessen*, Befund korrigiert 2026-12-18).**  `getty` setzt mit `ioctl(TIOCSETA)` die Bildschirmlaenge der Tabelle aus
   `/etc/ttys` (Tabelle `2` = 80x24, `w` = 64x16).  Bei `t_length != 0` zaehlt `ttyoutput` die Zeilen, nach `length` Zeilen steht ein 0200-Zeichen in der Ausgabewarteschlange; `tcstart` setzt dann `XPAGE1` und
   sendet nichts mehr, bis `ttyinput` ein Zeichen empfaengt (`tty2.c` ttyinput: das Zeichen wird **verschluckt**, `goto out3`).  Daher "fehlten" bei `ls -l /dev;cat /etc/ttys` die letzten ~9 Byte und der Prompt, und das
   erste getippte Zeichen (`l` von `ls`) ging verloren.  Die U880-Seite ist unschuldig: `V_SIO_REST` = 0, alle Klassenmasken leer, `bytes_gesendet` des Emulators = die vom Kernel uebergebenen Bytes; der Z8000 steht im `HALT`.
   Belege: `tests/test_plus_cpa_l3.py::test_seitenanhalt_nach_24_zeilen_und_stty_length_0` (tty1 mit `length` 24 haelt vor dem Ende an und setzt nach einer Taste fort; tty2 nach `stty length 0` liefert den
   ganzen Befehl samt Prompt ohne Eingabe).  Fuer einen Rechner an der Leitung (L4: Dateiuebertragung) ist der Seitenanhalt unerwuenscht: `stty length 0` (oder eine Tabelle ohne Laenge in `getty`, das ist ein Original-
   Programm und hier unveraendert).  Der fruehere Verdacht (`MELDEN`, verlorener Tx-Interrupt) war falsch.
### 2.4 Plan 65 L4 Schritt 1: Messung des Empfangswegs (*gemessen*, 2026-12-18)

Werkzeug: `tools/plus/seriell_burst.py` (Kernel `plus-l1kopt`, CP/A, tty im Raw-Modus ohne Echo: `stty raw -echo length 0`, gelesen von `dd bs=1 count=N`; der Host schickt den Burst
mit voller Leitungsgeschwindigkeit; abgetastet werden alle 10 000 Maschinenzyklen Schreib- und Leseindex des Rings `QUEUE_TTYn` und `V_VERLUST`).  Takt 2,4576 MHz: ein Zeichen bei 9600 Baud 7O1 dauert
2560 Zyklen (960 Zeichen/s) -- die gemessenen Abstaende der Pushes bestaetigen das.  Ring: 40 Plaetze (Index 04..2BH), nutzbar 39.

| Burst | tty1: im Ring | tty1: verloren | tty2: im Ring | tty2: verloren | Ring-Hoechststand |
|---|---|---|---|---|---|
| 40 | 40 | 0 | 40 | 0 | 23 |
| 64 | 62 | 2 | 61 | 3 | 39 (voll) |
| 128 | 90 | 38 | 92 | 36 | 39 |
| 200 | 125 | 75 | 121 | 79 | 39 |
| 448 | 232 | 216 | 229 | 219 | 39 |

* **Abfuehrung Ring -> Kernel** (ein Zeichen je Klasse-4-Runde: `OUT ACH` + Vektor, Kernel `ttyinput`): bei voll laufendem Ring **~400 Zeichen/s** mit `dd bs=1` als Leser (6100 Zyklen/Zeichen), **~550 Zeichen/s**
  wenn nur die Shell im Raw-Modus liest (4500 Zyklen/Zeichen).  Die Leitung liefert 960 Zeichen/s.  Beide Leitungen verhalten sich gleich.
* **Antwort auf die Frage:** beides.  Der Ring (39 Zeichen) fasst nur Buendel bis ~60 Zeichen; die Abfuehrung ist mit 400..550 Zeichen/s deutlich langsamer als die Leitung, ein Buendel der Laenge L braucht daher
  einen Ring von rund L * (1 - Abfuehrrate/960) = 0,43..0,58 L (448 -> 260 Plaetze).  Ein Dauerstrom mit Leitungsgeschwindigkeit (Kermit-Sliding-Window, uucp) laeuft **trotz grosser Ringe** irgendwann
  ueber: dafuer braucht es mehrere Zeichen je Kernelnachricht (schnellere Abfuehrung) oder Flusssteuerung (XON/XOFF des Kernels, RTS an tty1).
* Beim Tippen eines 66-Zeichen-Befehls in einem Zug gingen Zeichen verloren (die Zeile kam verstuemmelt an); die Messungen schicken ihre Befehle deshalb in Stuecken zu 12 Zeichen.

3. tty3 sendet weiter ueber Kanal A; der Kernel spricht tty3 im Plus-Bau nicht mehr an (`NTTY` 3).

### 2.5 Plan 65 L4 Schritt 2: Empfangsring und Blockuebergabe (Kernelfaehigkeit 3)

**2a. Ring (nur mutoscpa).**  `QUEUE_TTY1/2` (40 Plaetze, 8-Bit-Indizes, 00H galt als "leer") sind durch Ringe von **511 Zeichen** ersetzt (`RING1` C000H, `RING2` C200H, 16-Bit-Zeiger,
Kopf `RHDR1/2`, Code `RING_INIT/RING_PUSH/RING_POP/RP_NEXT/EING_RZ` im neuen Segment **BF40H**).  Der Platz kommt aus dem alten Stapelbereich (`STKBOT` BF00H -> **C400H**, Stapel 1206 B; gemessene
Tiefe 58 B, `ende >= STKBOT+0x100` bleibt wahr); das Abbild behaelt die Laenge (`IMGLEN` 3968H: der Bereich lag schon im Abbild).  `V_VERLUST` zaehlt weiter verworfene Zeichen.  Beweis:
`tests/test_plus_cpa_l4.py::test_buendel_ohne_verlust[neu]` (64, 200, 448 Zeichen auf tty1 und tty2: nichts verloren; `[alt]` mit dem Stand vor L4 ist rot: 2..219 Zeichen verloren).

**2b. Blockuebergabe (Kernel + mutoscpa, Faehigkeitsziffer 3, `MUTOS-PLUS 1.0 3`).**  Die Messung 2.4 zeigt: kostet jedes Zeichen einen Vektorinterrupt plus `ttyinput` plus einen Lesevorgang des Lesers (4500 Zyklen = ~550 Zeichen/s mit der Shell als Leser,
der Z8000 ist dabei zu 99 % belegt).  Neu: der Kernel stellt je geoeffneter Leitung **eine Empfangsanforderung** in das Postfach (Klasse 2, `mb_unit` = 4 + Leitung, `mb_dir` = 0 (lesen), `mb_addr` =
`ttyibuf[d-1]`, `mb_cnt` = 64).  `RX_ANF` (mutoscpa) merkt sie nur (DCB7/DCB8 `+22` Bit 1 = scharf, Bit 2 = Blockbetrieb); `EING_RZ` kopiert alle Zeichen des Rings (bis 64) in den Z80-Puffer des DCB
(`BUF_RX1/2` = A736H/A776H, der Puffer von tty3, den kein Kernel mehr benutzt) und schliesst die Anforderung wie einen Plattenlesezugriff ab: `MELDEN` kopiert in den Kernelpuffer, schreibt Status und Anzahl in die Nachricht und gibt den bisherigen
Empfangsvektor der Leitung (26H / 2AH).  `tcrint` verarbeitet den Block (`ttyinput` je Zeichen) und stellt die Anforderung neu.  Ohne Anforderung (Original-Kernel, Plus-Kernel der Faehigkeit < 3, Leitung nie
geoeffnet) und fuer tty3 bleibt der Ein-Zeichen-Weg unveraendert, im Blockbetrieb warten Zeichen im Ring, bis eine Anforderung scharf ist (Reihenfolge bleibt).  Das Postfachprotokoll darf sich
inkompatibel aendern (Entscheidung des Eigentuemers 2026-12-18); mutoscpa unterstuetzt weiter den Original-Kernel (Faehigkeit 0, keine Anforderung kommt).

**2b, Messwerte und Befunde der Umsetzung (*gemessen* 2026-12-18, Kernel `plus-l4`, Stufe 2 gruen bis auf die bekannte `pp`-Abweichung):**

* Buendel 64 / 200 / 448 Zeichen auf tty1 und tty2: nichts verloren, `dd bs=1` endet; **Abfuehrung Ring -> Kernel bei einem Leser, der Bloecke nimmt (`cat`): das letzte Zeichen von 448 wird 0 Zyklen nach dem Empfang uebergeben** (Ring nie ueber 22),
  der Kernel der Einzelzeichen-Uebergabe brauchte dafuer 1,9 Mio. Zyklen mehr (0,8 s).  Mit `dd bs=1` als Leser (~400 Zeichen/s, Leser-begrenzt) haelt der Kernel die Empfangsanforderung zurueck (Rohschlange >= TTYHOG/2 = 128, `t_hwf` Bit 0), bis der Leser unter TTYHOG/5 = 51 ist (`tcrxkick` nach `tcread`/`tcioctl`):
  Rueckdruck ohne neuen Nachrichtentyp; der Ring (511) und bei tty1 RTS nehmen den Rest.
* **Befunde auf dem Weg:**
  (a) Mit dem EM-Bus im Besitz der U880 liest `LD A,(8000H)` den EM-Speicher (00H): die Puffer `BUF_RX` duerfen nicht unter 9000H liegen (gemessen mit Marken in `MEL_DATEN`);
  (b) `tty2.c` wird ohne `-DPLUSCFG` uebersetzt (`mutos-plus/kernel/asm/Makefile`): Haken dort bleiben wirkungslos, deshalb liegen alle in `tty.c`;
  (c) der Kernel braucht fuer neue BSS-Objekte einen Eintrag in `mutos-plus/kernel/asm/bss.s` (`lk` prueft die Summe) und die Summe muss unter 17 000 B bleiben (`tests/test_plus_kopt.py`): `ttyrx` 28 B und `ttyibuf` 128 B (2 Leitungen zu 64 B);
  (d) `getty` schreibt mit gerader Paritaet (Bit 7 gesetzt): auf einer 8-Bit-Leitung sieht der Host `login:` mit gesetztem Bit 7.
* Die Schleife `RZ_SCHL` oeffnet die Interrupts zwischen zwei Zeichen (`DI`/`EI` je Zeichen): 64 Zeichen mit DI am Stueck sperren die SIO 4 ms und liefern Ueberlaeufe.
* Zaehler `V_CPUSH` / `V_CPOP` (Zeichen in die Ringe / als Block an den Kernel) als Diagnose in Segment BF40H.
* Kennung `MUTOS-PLUS 1.0 3`; `tests/kregress/soll/plus/{bootmsg,uname,t2msg,t3msg}.txt` und `kregress_last.py` stehen auf `3`.

### 2.6 Plan 65 L4: Pruefstand fuer Dateiuebertragung (Befunde des Werkzeugs, *gemessen* 2026-12-18)

`tools/plus/seriell_datei.py` schickt eine Datei von 64 KB mit allen 256 Byteswerten ueber tty1 (X6) in beide Richtungen (8N1 + RTS/CTS, Raw-Modus).  Beim Bau des Pruefstands zeigten sich Eigenschaften der
Strecke, die mit mutoscpa und Kernel nichts zu tun haben und die jeder Test mit binaeren Daten beachten muss:

* **Telnet NVT:** ohne die Option BINARY verwirft der Emulator-Server NUL-Bytes und paart ein einzelnes CR mit NUL (`CR NUL`).  Der Pruefstand antwortet daher auf `WILL/DO BINARY` und `SGA`
  (`Leitung(binaer=True)` in `tools/plus/seriell_lauf.py`); damit sind NUL und CR Nutzdaten.  Die uebrigen Tests behalten das NVT-Verhalten (`\r\x00` im Puffer).
* **`stty -tabs` heisst in MUTOS "Tabulatoren durch Leerzeichen ersetzen"** (V7-Bedeutung); fuer binaere Daten gilt `stty raw -echo -crmod tabs width 0 length 0`.  `width` muss 0 sein: `ttyoutput` faltet auch im
  Raw-Modus nach `t_width` Zeichen eine Zeile.
* **Vor dem Senden auf den Raw-Modus warten:** wartet der Host nur auf `# `, trifft der Datenstrom die noch gekochte Leitung (Zeilenbearbeitung, Echo, Shell als Leser).  Der Pruefstand startet ein Skript
  (`/mnt/r.sh`, Zeilen ueber 40 Zeichen sind wegen des Eingabepuffers ohnehin zu vermeiden), das nach `stty raw` eine Markendatei ausgibt; erst danach sendet der Host.
* **`dd` zaehlt bis 32767** (`argument 65536 out of range`): vier Laeufe zu 16384 Bytes, `bs=1`.
* **Echo ist kein gueltiger Pruefer bei voller Leitungsgeschwindigkeit:** der Ausgabekanal verwirft Echo, wenn die Ausgabewarteschlange voll ist (Eigenschaft von V7).  Geprueft wird daher mit `dd` in eine Datei und `cmp`.
* **RTS-Reaktion des Partners:** der Host darf nur wenige Zeichen auf dem Weg haben, wenn mutoscpa RTS senkt (`sende_gebremst`: 2 Zeichen je 5120 Zyklen); der Emulator meldet RTS in `serial_status(i).rts`.
* **Der Rechner war waehrend der Messungen durch andere Auftraege ausgelastet** (Last 20..40): die 120-s-Grenze von `cparun` beim Bau der Bootdiskette schlug mehrfach zu; `work/l4/retry.sh` wiederholt.

**Ergebnis Richtung Gast -> Host (Phase A):** 65536 Byte, alle 256 Werte, **bitgleich**, 246 Mio. Zyklen = 100 s = **~650 Byte/s** (Leitung 960 Byte/s: der Kernel gibt die Ausgabe in Bloecken zu 80 Byte an mutoscpa).
**Richtung Host -> Gast (Phase B):** alle 65536 Byte gesendet, die vier `dd`-Laeufe enden, `V_VERLUST` 0, Zaehler `V_CPUSH` = `V_CPOP` (mutoscpa verliert nichts, Kernel und `dd` bekommen alles);
mit `dd bs=1` als Leser ~175 Byte/s (Leser-begrenzt, RTS haelt den Host an).  *Nachtrag:* inzwischen erledigt, `tests/test_plus_cpa_l4.py` prueft beide Richtungen und 10 einzelne Bytes.  (Stand damals: Vergleich mit `cmp` offen, Frage: ob die letzten Bytes einer Uebertragung ohne weitere Eingabe ankommen;
`EING_RZ` liefert den Ringinhalt auch bei weniger als 64 Zeichen sofort, das zeigen die Anmeldung (5 Zeichen) und die Buendel von 64 Zeichen; die Pruefung mit 10 Bytes folgt als Test).

### 2.7 Plan 65 L4: Fehler "Sendeauftrag bricht ab" beim RTS-Schreiben (gefunden und behoben, *gemessen* 2026-12-18)

Phase A des 64-KB-Pruefstands (Gast -> Host, 8N1 + RTS/CTS) verlor bei 5 von 11 Laeufen 60..140 Byte in ein bis zwei Luecken (immer an denselben Stellen: Versatz 1510 bzw. 35891 -- der Ablauf ist im Emulator reproduzierbar).
Beweisfuehrung:

* **Nicht der Host:** die Zahl der Bytes, die der Emulator vom SIO des Gastes uebernahm (`serial_status(0).bytes_gesendet`), war gleich der Zahl, die der Telnet-Leser des Hosts erhielt (z. B. 65569 = 65569).  Der Gast hat die Bytes nie gesendet.
* **Nicht der Kernel:** der Kernel uebergab die ganzen 65536 Byte; neuer Zaehler `V_TXERR` in `mutoscpa` (Sendeauftraege, die mit "Tx-Puffer nicht leer" endeten, `SB_ERR`) zeigte in den fehlerhaften Laeufen **2**, in den guten 0: mit jedem Fehler wird der Rest des 80-Byte-Blocks verworfen.
* **Nur mit RTS/CTS:** dieselbe Strecke mit 8N1 **ohne** Handshake: 4 von 4 Laeufen bitgleich, `V_TXERR` 0.
* **Ursache:** `HS_PRUEF` schreibt WR5 (RTS) mit `OUT (51H),05H` und `OUT (51H),WR5`.  Wird dazwischen eine SIO-Unterbrechung bedient (die BIOS-Tastenabfrage in `ISR_TAKT` gibt Unterbrechungen frei), liest die Tx-ISR mit `IN A,(51H)` nicht RR0 sondern das
  ueber den Zeiger gewaehlte Register und sieht "Puffer nicht leer".  Behoben: die beiden `OUT` stehen unter `DI` (Zustand von IFF2 wird mit `LD A,I` gesichert und wiederhergestellt).
* **Nach der Korrektur:** 6 Laeufe Phase A bitgleich, 65536 Byte in 100 s (~650 Byte/s), `V_TXERR` 0.

## 3. `cu` und `uucp` (Plan 65 L5, 2026-12-23)

Quellen aus V7 (`original/unix-v7/usr/src/cmd/cu.c`, `cmd/uucp/`), je Programm ein Ordner in `mutos-plus/userspace/ergaenzung/`; die gemeinsamen
Module der uucp-Programme liegen in `uucp/` (`erg.json`: `"gemeinsam": "uucp"`).  Diskette `v7erg4`.  Kernel und `mutoscpa` unveraendert.

| Programm | Datei (Byte) | Aufgabe |
|---|---|---|
| `cu` | 9 822 | Terminal zum anderen Rechner, Dateien mit `~%put` / `~%take` |
| `uucp` | 22 726 | Kopierauftrag stellen |
| `uux` | 24 580 | Befehl auf dem anderen Rechner beauftragen |
| `uulog` | 15 760 | Protokoll zeigen |
| `uucico` | 49 216 | die Uebertragung selbst (Text 41 554, Daten 7 642, BSS rund 4 500: rund 54 KB von 64 KB vor Halde und Stapel) |
| `uuxqt` | 21 492 | angekommene Befehle ausfuehren |
| `uuclean` | 8 410 | alte Auftraege loeschen |

### 3.1 Einrichten

1. Leitung in `M8KCFG` auf **8N1** stellen; fuer `cu` an tty1 zusaetzlich **RTS/CTS** (§3.3).
2. `uucp uux uulog cu` nach `/usr/bin`, `uucico uuxqt uuclean` nach `/usr/lib/uucp`; `/bin/pwd` muss vorhanden sein.
3. Verzeichnisse `/usr/spool/uucp`, `/usr/spool/uucp/.XQTDIR`, `/usr/spool/uucppublic` (im Test Modus 777).
4. Dateien in `/usr/lib/uucp`:
   * `MYNAME`: eigener Rechnername, hoechstens 7 Zeichen (fehlt sie: `mutos`).
   * `L-devices`: `tty1 0 9600`
   * `L.sys`: `zweit Any tty1 9600 tty1 ogin:--ogin: nuucp ssword: KENNWORT` -- das Kennwort steht im Klartext.  Im Test ist die Datei fuer
     alle lesbar; ein Betrieb mit eigenem Besitzer und setuid-Programmen ist nicht geprueft.
   * `USERFILE`: `nuucp, /usr/tmp /usr/spool/uucppublic` und eine zweite Zeile `, /usr/tmp /usr/spool/uucppublic` fuer die eigenen Benutzer.
   * `L-dialcodes`: leer.
5. Anrufender Rechner: `getty` auf der abgehenden Leitung in `/etc/ttys` abschalten (`02tty1`).  Angerufener Rechner: `getty` an, Konto
   `nuucp` mit `/usr/lib/uucp/uucico` als Shell in `/etc/passwd`; fuer tty2 muss `/dev/tty2` vorhanden sein.

Aufrufe: `cu dir -l /dev/tty1` (Ende mit `~.`; `-z`: `~%put` schliesst mit ^Z statt ^D ab, fuer eine MUTOS-Gegenstelle);
`uucp -r text zweit!/usr/tmp`, danach `/usr/lib/uucp/uucico -r1 -szweit`; `uux 'zweit!lpr !/usr/tmp/datei'`; `uulog -szweit`.

### 3.2 Ergebnisse (*gemessen*, `tests/test_plus_uucp.py`, Emulator)

* `cu` an tty1 gegen einen Host-Partner: Zeichen in beide Richtungen, `~%put` (680 Byte) und `~%take` (2 160 Byte) bitgleich, `stty` vorher wie
  nachher, keine Sperrdatei bleibt; fehlende und gesperrte Leitung geben eine klare Meldung.
* `uucp` zwischen zwei Emulatoren (tty1 des einen an tty2 des anderen, 9600 8N1): Textdatei und Datei mit allen 256 Bytewerten bitgleich;
  `uux` mit einem Ersatz-`lpr`; `uulog`.  6 046 Byte: 172 B/s in der Uebertragungsphase, 38 B/s mit Anmeldung.  Warum nicht schneller: nicht untersucht.
* Falsches Kennwort (`HANDSHAKE TIMEOUT`) und stumme Gegenstelle (`FAILED`) stehen im `LOGFILE`, keine Sperrdatei bleibt.

### 3.3 Grenzen

* **`~%take` hat keine Fehlerpruefung und braucht Flusssteuerung:** `cu` schreibt auf die Platte, waehrend die Zeichen weiterlaufen; ohne RTS/CTS
  gehen ab rund 600 Byte Zeichen verloren (*gemessen*).  An tty2 (IFSS, kein RTS) sind groessere `~%take` deshalb nicht sicher.  Fuer Dateien `uucp`
  verwenden (Pakete mit Pruefsumme und Wiederholung).
* Die Sperrdatei `LCK..ttyN` schuetzt nur, wenn `/usr/spool/uucp` vorhanden ist; `cu` raeumt eine liegengebliebene Sperre nicht selbst weg.
* `pk0.c:342` prueft ein `malloc` nicht (wie V7).
* **Nicht geprueft:** echte Hardware, ein fremdes `uucp` als Gegenstelle, `uux` mit zurueckgeschickter Ausgabe; `mail` gibt es nicht.

### 3.4 `gkermit` (G-Kermit 2.01, 2026-12-23)

Portiert aus dem Archiv der Kermit-Projektseite (Entscheidung des Projektinhabers 2026-12-23), Ordner `mutos-plus/userspace/ergaenzung/gkermit/`, Diskette `v7erg4`.
**Lizenz GPL-2.0-or-later, nur fuer diesen Ordner** (`COPYING`, `HERKUNFT` mit allen Aenderungen); Release-Zips mit `v7erg4` enthalten die Quellen.
29 554 B; Text, Daten und BSS zusammen 35 858 B.

`gkermit` ist nur Gegenstelle: am PC mit einem Terminalprogramm mit Kermit (z. B. C-Kermit) ueber tty1/tty2 anmelden, die Leitung steht auf **8N1**.

| Richtung | auf MUTOS | auf der Gegenseite |
|---|---|---|
| zu MUTOS | `gkermit -r` | `kermit -s datei ...` bzw. `gkermit -s datei ...` |
| von MUTOS | `gkermit -s datei ...` | `gkermit -r` bzw. Empfang im Terminalprogramm |

* Zwischen zwei Unix-Seiten wird binaer uebertragen, sonst `-i` angeben.  Eine vorhandene Datei wird zu `name.~1~`; `-w` ueberschreibt.
* **Pakete:** Empfang hoechstens 480 Zeichen (auf der Leitung 489), damit ein Paket in den Empfangsring (511) passt; deshalb auch tty2 ohne RTS moeglich.  Kein Streaming.
* **Durchsatz (*gemessen*, 9600 8N1, Maschinenzeit):** tty1 315 B/s zu MUTOS, 371 B/s von MUTOS (24 832 B); tty2 235 bis 273 bzw. 294 B/s (8 448 B).  Die Leitung kann 960 B/s; Ursache nicht untersucht.
* **Geprueft** (`tests/test_plus_gkermit.py`, Gegenstelle: unveraendertes G-Kermit auf dem Host): Text- und Binaerdateien bitgleich in beide Richtungen, mehrere Dateien,
  tty2, Leitungsfehler mit Wiederholung, Abbruch der Gegenstelle (Fehlerstatus nach rund 100 s, `stty` unveraendert), vorhandene Zieldatei, lange Namen.
* **Nicht geprueft:** C-Kermit als Gegenstelle, echte Hardware, `-p` (7 Bit), `-T`, `-g`, `-a`, `-K`, volle Platte.  `-x` (XON/XOFF) wirkt im Rohbetrieb nicht.
* **Bei einer fremden Gegenstelle:** ein ueberlanger Dateiname wird wie im Original nicht auf Pufferlaenge geprueft.

## 4. Pruefliste fuer die echte A5120.16 (Plan 65 L6; bisher ist **alles nur im Emulator** gemessen)

| Nr. | Pruefen | Erwartung / Abhilfe |
|---|---|---|
| 1 | Takt tty1: Bruecke W1:7 der K8025 | versetzt (CTC A34 Kanal 2): die Baudrate aus `M8KCFG` gilt; wie gezeichnet (ZRE-CTC K0): Takt vom BIOS (*Annahme*).  Zuerst nur 9600 pruefen, dann 4800 einstellen: aendert sich die Rate, wirkt die Bruecke |
| 2 | Takt tty2: Wickelverbindung X8-X9 statt X7-X8 | wie Nr. 1, mit CTC A34 Kanal 1 |
| 3 | Terminal an X5 (IFSS) | IFSS ist eine Stromschleife: Terminal mit IFSS oder Pegelwandler; **kein** V.24-Geraet direkt anschliessen |
| 4 | tty1 an X6 ohne Handshake (`N`, 9600 7O1) | `login:`, Anmeldung, `ls -l /dev` vollstaendig (Seitenanhalt nach 24 Zeilen: eine Taste) |
| 5 | tty1 mit RTS/CTS (`R`, 8N1) | Kabel fuehrt RTS/CTS gekreuzt sowie DSR und DCD (die Karte verknuepft CTS und DCD mit DSR, §1.2); kommt nichts, diese drei Leitungen am Stecker messen |
| 6 | Konsole, tty1, tty2 und Drucker zugleich | wie `tests/test_plus_cpa_l3.py` |
| 7 | 64-KB-Datei mit allen Bytewerten in beide Richtungen ueber tty1 (8N1, `R`) | bitgleich; Gegenstelle ohne XON/XOFF einstellen |
| 8 | `cu dir -l /dev/tty1`, `~%put`, `~%take` | wie §3.2 |
| 9 | `gkermit` gegen C-Kermit auf dem PC, beide Richtungen, tty1 und tty2 | wie §3.4 |
| 10 | `uucp` mit einem zweiten Rechner | wie §3.2; mit einem fremden `uucp` ungeprueft |
