# MUTOS-plus: funktionale Neuerungen gegenueber MUTOS 8000

Stand 2026-12-27.  Diese Uebersicht ist fuer Anwender gedacht: Was kann MUTOS-plus, was das ausgelieferte MUTOS 8000 nicht konnte?
Die technische Einzelliste aller Abweichungen mit Grund, Stelle und Pruefung steht in `mutos-plus/doc/abweichungen.md`; die Plaene in `doc/plan/`.

Status: **fertig** = umgesetzt und durch Tests belegt (Emulator; an der echten Maschine nur, wo vermerkt); **in Arbeit**; **geplant**.

Was gleich bleibt: MUTOS-plus ist weiterhin ein UNIX V7.  Ergaenzt werden vor allem Programme aus V7 und dem V7-Addendaband, dazu wenige Eigenentwuerfe
(`format`, `uname`), G-Kermit und fuer die EM1024 Programme aus 2.11BSD (§6.1); nichts aus System III.  Der Original-Kernel laesst sich mit dem neuen Lader weiter starten.

## 1. Start und Konfiguration

| Neuerung | Nutzen | Status |
|---|---|---|
| **Start unter CP/A statt UDOS** (`M8KBOOT.COM` laedt U880-Seite und Kernel; die U880-Seite `mutoscpa` arbeitet ueber das CP/A-BIOS) | MUTOS startet von einer normalen CP/A-Diskette; CP/A-Werkzeuge (u. a. `FORMAT.COM`) und spaeter GIDE/RTC stehen zur Verfuegung | fertig (Plan 48) |
| **Konfigurationsprogramm `M8KCFG.COM`** (CP/A): Kerneldatei, Ladelaufwerk, CP/A-Laufwerk je MUTOS-Einheit, Diskettentyp je Einheit, Autostart, Drucker- und Leitungsparameter (Baudrate, Datenbits, Paritaet) | Einstellen ohne Neubau, im Dialog; Einstellungen liegen im Lader | fertig (Plan 54, Plan 65 L2) |
| **Kennung des Kernels** (`MUTOS-PLUS 1.0 n`, `uname`) und Pruefung beim Laden: der Lader weist Kombinationen ab, die der Kernel nicht kann, und prueft die Wurzeldiskette vor dem Start | klare Fehlermeldung statt Absturz | fertig (Plan 54c/54b) |
| **Echtzeituhr** (RTC 72421 der GIDE-Karte, in `M8KCFG` einschaltbar): Datum und Zeit beim Start aus der Uhr, `date` stellt die Uhr mit und kennt Jahre ab 2000 | richtige Dateizeiten ohne Eingabe | fertig im Emulator (Plan 50); das neue `date` kommt mit der naechsten Diskettenfassung |
| **GIDE-Festplatte**: bis zu vier CP/A-Laufwerke zu 8 MB (16 000 Bloecke) als Blockgeraete `rk4`..`rk7`, in `M8KCFG` zuzuordnen, eines davon auch als **Wurzel mit 1 MB Swap** | vollstaendiges System ohne Diskettenwechsel, Platz fuer grosse Dateisysteme | fertig im Emulator (Plan 51 P2-P6); die Pruefwerkzeuge (`fsck`, `icheck`, `dcheck`, `ncheck`, `df`) arbeiten auf der vollen Einheit (P4); Plattenabbild aus `tools/disks/bau_wurzel_platte.py` |
| **Start ohne Diskette** von der GIDE-Festplatte: CP/A startet von der Platte und ruft `M8KBOOT WAIT` auf (5 s Countdown, eine Taste fuehrt nach CP/A) | Entwicklungssystem ohne Diskettenwechsel, vom Einschalten bis `login:` rund 22 s Maschinenzeit | fertig im Emulator (Plan 51 P6): `bau_wurzel_platte.py --startfaehig`, `start_platte.py` |

## 2. Disketten und Laufwerke

| Neuerung | Nutzen | Status |
|---|---|---|
| **Diskettentypen**: neben dem Original 26 x 128 (rund 250 KB) auch 8 x 512 einseitig (608 Bloecke, rund 300 KB) und **WEGA 9 x 512 doppelseitig (1440 Bloecke, 720 KB)**, je Einheit waehlbar, auch als Wurzel mit passendem Swap | fast dreifache Kapazitaet je Diskette | fertig (Plan 49, Plan 54c) |
| **8-Zoll-Laufwerke (MF3200) unter CP/A**, auch gemischt mit 5,25 Zoll | Betrieb wie mit dem ausgelieferten 8-Zoll-MUTOS | fertig im Emulator (Plan 58); echte Maschine offen |
| **Formatieren unter MUTOS** (`format /dev/rrkN`, Spur fuer Spur mit Lesepruefung) | kein Wechsel nach CP/A noetig | fertig (Plan 57) |
| Sicheres Einhaengen: der Kernel verwirft beim `mount` alte Pufferinhalte des Geraets | kein Datensalat nach Diskettenwechsel | fertig (K6.2c) |

## 3. Kernel

| Neuerung | Nutzen | Status |
|---|---|---|
| **Gleitkomma fuer Benutzerprogramme**: der Kernel emuliert die Befehle der fehlenden Gleitkommaeinheit (Z8070) in Assembler | C-Programme mit `float`/`double`, `printf("%f")`, `libm` (sin, exp, log, sqrt ...) laufen | fertig (Plan 64) |
| **Groesserer Speicherspielraum im Kernel**: rund 7,1 KB Reserve in Segment 0 (nach dem Gleitkomma-Emulator waren es 3,2 KB; der schnelle Empfangsweg kostet 0,5 KB) durch Quelleinsparungen, abschaltbare unbenutzte Treiber und einen besseren Optimierer | Platz fuer neue Treiber (EM1024, RTC, GIDE) | fertig (Plan 62, Plan 65 L1) |
| **Schneller Kernel**: rund 4 % weniger ausgefuehrte Befehle beim Selbstbau | spuerbar bei Last | fertig (Plan 62) |
| **Fehlerbehebungen**: Prozessverlust in `wakeup` unter Swap-Last, Speicherwachstum ueber den Stapel (`sbreak`), Fehler aus dem Original-`c2` im tty-Treiber | stabil unter Last | fertig (Plan 54d, 53, 47) |
| **Selbstbau aus Quellen**: der Kernel entsteht vollstaendig im Gast aus eingecheckten Quellen und baut sich selbst bitgleich nach (Fixpunkt) | aenderbares, nachvollziehbares System | fertig (Plan 47) |
| **Kernel fuer die 1-MB-Karte EM1024 mit Mapper** (`MUTOS1M.SYS`, in `M8KCFG` waehlbar): rund 900 KB fuer Programme statt Platz fuer 3 Prozesse, 48 statt 20 Plattenpuffer, groessere Tabellen; `kstat` zeigt Puffertreffer und Auslagerungen | parallele Arbeiten bis zum Mehrfachen schneller, ein einzelner Kernelbau 3 bis 8 % (`em1024.md` §9).  Mehr dazu in §3.1 | fertig im Emulator (Plan 61, 68); echte Karte offen |

### 3.1 Speicher der Programme auf der EM1024 (Plan 68)

| Neuerung | Nutzen | Status |
|---|---|---|
| **Speicher nach Bedarf**: ein Prozess belegt 4-KB-Seiten statt immer 64 KB | viel mehr Prozesse zugleich im Speicher, weniger Auslagern | fertig im Emulator |
| **Geteilter Programmtext** (Format `E810`): mehrere Prozesse benutzen denselben Text, er ist schreibgeschuetzt | 12 Uebersetzungen zugleich 95 statt 148 s, Shellskript 118 statt 156 s (Platte, `em1024.md` §23) | fertig im Emulator; `sh ed vmake cc cpp c0 c1 c2 as` werden so geliefert |
| **Text und Daten getrennt** (`E811`): 64 KB Text und 64 KB Daten mit Stapel | groessere Programme | fertig im Emulator |
| **Overlays** (`E831`, `ld -Z`/`-Y`): Grundteil und bis zu 15 Overlays, alle im Speicher; ein Wechsel dauert rund 89 us | mehr als 64 KB Programmtext | fertig im Emulator |
| **Schneller Prozesswechsel**: der Kernel blendet den Verwaltungsbereich ein statt ihn zu kopieren | 1 296 statt 11 344 Takte je Wechsel | fertig im Emulator |
| **Schutz**: Zugriffe neben Daten und Stapel enden mit `SIGSEGV`, `sigret` und `ptrace` pruefen ihre Angaben | ein fehlerhaftes Programm stoert die anderen nicht | fertig im Emulator, nur EM1024 |

**Ein Grundsystem fuer beide Karten:** dieselben Disketten laufen auf EM256 und EM1024.  Auch die EM256 laedt `E810`, aber ohne den Text zu teilen; `E811` und `E831` lehnt sie mit `too big` ab.
Auf der EM1024 muessen `sh` und `c2` die plus-Fassungen sein (Diskette `m1erg4`), die Originale greifen in Speicher, den es dort nicht gibt.

## 4. Serielle Schnittstellen

| Neuerung | Nutzen | Status |
|---|---|---|
| **Drei Leitungen**: Konsole, **tty1 an V.24** (Rechnerkopplung) und **tty2 an IFSS** (zweites Terminal), beide mit Anmeldung (`getty`); Drucker `/dev/lp` bleibt | Arbeit an Konsole und zwei Terminals zugleich | fertig (Plan 65 L2/L3) |
| Leitungsparameter beider Leitungen ueber `M8KCFG` | Anpassung an das Terminal ohne Neubau | fertig (Plan 65 L2) |
| **Hoeherer Datendurchsatz im Empfangsweg**: grosse Empfangsringe (511 Zeichen) und Uebergabe mehrerer Zeichen je Nachricht an den Kernel statt eines Zeichens; Rueckstau bis zur Anwendung | lange Eingaben und Dateiuebertragungen gehen nicht mehr verloren (Original: Verlust ab ~60 Zeichen am Stueck, hoechstens 400..550 Zeichen/s weitergegeben bei 960 Zeichen/s auf der Leitung); gemessen: 64 KB bitgleich in beide Richtungen | fertig (Plan 65 L4) |
| **8-Bit-Betrieb und RTS/CTS** auf tty1 (8N1 waehlbar in `M8KCFG`, Voreinstellung bleibt 7O1) | Binaerdaten, Hardware-Flusssteuerung | fertig (Plan 65 L4) |
| **`cu` und `uucp`** (V7; Einrichtung `seriell.md` §3) | Terminal und Dateiuebertragung zu anderen Rechnern | fertig (Plan 65 L5), im Emulator geprueft |
| **`gkermit`** (G-Kermit 2.01, GPL; `seriell.md` §3.4) | gesicherte Dateiuebertragung zum PC | fertig (Plan 65 L5), im Emulator geprueft |

## 5. Werkzeugkette

| Neuerung | Nutzen | Status |
|---|---|---|
| **Verbesserter Optimierer** (`c2xkopt`, sechs neue Regeln): kleinerer und schnellerer Code, im Kernel rund 1,1 KB kleiner (35 780 -> 34 678 B) | mehr Platz, mehr Tempo | fertig fuer den Kernel (Plan 62); fuer Benutzerprogramme moeglich |
| **c1-Fehlerbehebungen**: Gleitkomma-Vergleiche, `float`-Anfangswerte, `(int)`-Umwandlung als Argument, `long << 17..31` | korrekter Code | fertig (Plan 64) |
| **c2/as-Fehlerbehebungen** (Tabellenueberlauf, Nullzeiger, Sprungzaehlung; Hashtabelle im Assembler) | keine Abstuerze/Fehlcodes bei grossen Quellen | fertig (Plan 53) |
| `printf` ohne Gleitkommaanteil in Programmen, die ihn nicht brauchen (V7-Mechanismus `fltused`) | rund 1,4 KB kleinere Programme | fertig (Plan 63) |
| libc: `sbrk`-Ueberlauf, `modf`/`frexp`/`ldexp`, `ecvt`/`gcvt` (Pufferueberlauf, dreistellige Exponenten) | korrekte Ergebnisse statt Absturz | fertig, auf den Disketten mit Plan 53 B6 |
| **`libm`** (V7: Winkel-, Exponential-, Logarithmus-, Wurzel-, Bessel-Funktionen) | mathematische Programme | fertig, auf den Disketten mit Plan 53 B6 |
| **`exec` unter Swaplast**: ein Programm, das waehrend des Ladens ausgelagert wurde, lief bisher beschaedigt weiter (Fehler des Originals, F9) | verlaessliche Ergebnisse bei vielen Prozessen | fertig (`plus-p6`) |
| Speichermangel wird gemeldet statt Absturz (dd, sh, ed, diff, find, lex, adb u. a.) | verlaessliche Fehlermeldungen | fertig (Plan 53 B2a) |

**`ld`** bindet mit `-n` geteilten Text, mit `-i` getrennten Text und mit `-Z`/`-Y` Overlays; `nm`, `size`, `strip`, `adb`, `ranlib` und `file` kennen die Formate (Plan 68; `adb` zeigt bei Overlays nur den Grundtext).
Welches Format fuer welches Programm: `plan/68_prozessspeicher.md` §5, Aufruf von `ld`: §7.1.

## 6. Programme (aus V7 und dem V7-Addendaband ergaenzt)

Fertig (Plan 45, 56; Disketten `v7erg1`..`v7erg3`; `cu`, `uucp`, `gkermit`: `v7erg4`): `grep egrep fgrep sed lex yacc m4 make` (V7), `diff diff3 diffh comm join sort uniq tr tail tee split rev look`,
`find du quot file sum cal bc dc expr test time touch sleep tsort deroff col cb tabs checkeq crypt makekey`, `su newgrp chgrp mesg wall write tty nice yes basename`,
`lpr lpd` (Druckerwarteschlange), **`fsck`** (Addendaband), `update`; Eigenentwuerfe `format`, `uname`.
Geplant (Plan 56): `cron`/`at`, `mail`, `awk`, `units`, `bas`, Spiele u. a.

### 6.1 Ergaenzungen nur fuer die EM1024 (Plan 68)

| Diskette | Inhalt |
|---|---|
| `m1erg1` | **`ex`/`vi`** 3.7 (auch `view`, `edit`) und **`csh`** aus 2.11BSD |
| `m1erg2`, `m1erg3` | das Spiel **`hack`** 1.0.3 und sein Spielverzeichnis |
| `m1erg4` | Grundprogramme mit geteiltem Text; laufen auch auf der EM256 |

Einrichten: Datei `LIESMICH` auf jeder Diskette (Quelle `mutos-plus/userspace/em1024/m1/`).  Auf der Festplatte liegen sie unter `/m1` (`bau_wurzel_platte.py --ergaenzungen`).
Bekannte Einschraenkungen und Bedienzeiten von `vi`: `plan/68_prozessspeicher.md` §12.1.  `Strg-Z`, `fg` und `bg` gibt es noch nicht (Plan 69).

## 7. Geplant

| Vorhaben | Nutzen | Plan |
|---|---|---|
| **Diskettensatz** fuer die echte Maschine (ohne GIDE), zu Meilensteinen | die Neuerungen auf echter Hardware | 51 |
| **Jobsteuerung** (`Strg-Z`, `fg`, `bg`) fuer `csh` und `vi` | Programme anhalten und fortsetzen | 69 |
