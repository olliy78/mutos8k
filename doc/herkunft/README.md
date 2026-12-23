# Woher stammt der Code von MUTOS 8000?  Gesamtbericht der Herkunftsanalyse

**Kurzfassung (Stand 2026-12-22)**

* **Kernel:** UNIX V7, nicht System III (sicher).  Naechster bekannter Verwandter ist die Hippe-Sammlung im TUHS-Archiv; direkte Ableitung wahrscheinlich,
  gemeinsame Vorlage moeglich (Abschnitt 4.2).
* **Eigenanteil:** Speicher ohne MMU, Z8001-Kontext, Mailbox-Treiber und U880-Seite (Abschnitt 4.3).
* **Programme:** ueberwiegend V7-Text; Ausnahmen in Abschnitt 4.5.
* **Werkzeugkette:** `cc`, `c0`, `c1`, `ld` V7; `cpp` V7 mit System-III-Korrekturen; `c2` wahrscheinlich mit WEGA-`lcc` gemeinsame Z8000-Vorlage; `as` kein V7
  (Abschnitt 4.6).
* **Beweisstand:** Kernel, 55 Programme und `libc.a` bauen im Gast bytegleich (Abschnitt 5).

Geschichte und Ueberlieferung des Systems: [`geschichte.md`](geschichte.md).

Die Kernelanalyse (Abschnitte 1 bis 4.4) hat den Stand 2026-11-03 (Abschluss AP H8); Userspace, Werkzeugkette und Beweisstand sind vom 2026-12-22.  Plan: `doc/plan/42_unix_herkunft.md`.  Dieses Dokument fasst die Ergebnisse fuer Leser zusammen, die die Einzelprotokolle
nicht kennen; die Belege stehen in den verlinkten Detaildokumenten.  Aussagen sind **gemessen** (Befehl bzw. Lauf in der Detaildatei), **angenommen** oder
**vermutet**, wo es dasteht; die Einstufung *sicher / wahrscheinlich / vermutet* ist ein Urteil auf Basis der Messung, kein Beweis.
`uebersicht.md` bleibt das zeitlich geordnete Arbeitsprotokoll (Abschnitt 1 dort enthaelt teils ueberholte Zwischenstaende, vorne gekennzeichnet).

## 1. Fragestellung

MUTOS 8000 ist das UNIX-Derivat fuer den robotron A5120.16 (Z8001 auf der Erweiterungskarte, U880 als Ein-/Ausgaberechner).  Quellen des Systems sind nicht
ueberliefert; der Kernel `mutos_1216` wurde aus dem Binaerabbild rekonstruiert (`doc/kernel/`).  Gefragt wurde:

1. Auf welches UNIX geht der Kernel zurueck -- Bell-V7, System III, eine Variante?
2. Welche Teile sind unveraendert, welche angepasst, welche Eigenentwicklung (Speicher ohne MMU, Z8001, Treiber, U880-Seite)?
3. Laesst sich dort, wo die Herkunft belegt ist, der **Originaltext** (Namen, Kommentare, Schreibweise) wiederherstellen, ohne dass die Toolchain andere
   Bytes erzeugt?

## 2. Quellen

| Quelle | Ort | Rolle |
|---|---|---|
| UNIX V7, Bell Labs 1979 (Spencer-Tarball, TUHS) | `original/unix-v7/` | Grundlage des Vergleichs; eingecheckt (Caldera-Lizenz) |
| Addenda-Band zu V7, Bell Labs 1980 (TUHS) | `original/v7addenda/` | Quelle fuer Ergaenzungen in MUTOS-plus, nicht Teil des Kernelvergleichs |
| UNIX System III (GitHub-Spiegel, PDP-11 und VAX) | `original/sys3/` | Gegenprobe "V7 oder System III?"; eingecheckt auf Entscheidung des Projektinhabers; Echtheit des Spiegels nicht gegen ein TUHS-Original geprueft |
| TUHS-Sammlung `Research/Torsten_Hippe_v7` ("Hippe-Sammlung") | `original/hippe-v7/` | naechster bekannter Verwandter des Kernels; eingecheckt |
| WEGA (P8000, Z8001; rueckuebersetzter Kernel, `libc`, `lcc`) | nur Referenz, nicht kopiert (`original/wega/README.md`) | Vergleich fuer Z8001-Teile, Benutzerseite der Systemaufrufe und Werkzeugkette |
| weitere TUHS-Baeume (UNSW-Baender, Nijmegen-V7, V7M, 2.8-2.11BSD, 3BSD, 4.1BSD, 32V, PWB, Ultrix-11, LSX, Mini-UNIX u. a., zusammen 27 durchsuchte Baeume) | nur im Scratchpad der Arbeitssitzungen, nicht im Repository | Gegenprobe zur Abstammung (`fremd.md` Abschnitte 2 und 8, `speicher.md` Abschnitt 6) |

**"Hippe" bezeichnet in der gesamten Doku nur die Sammlung, nicht den Urheber.**  Die Sammlung wurde im Maerz 1995 von einem Studenten aus nicht naeher bekannten
Quellen zusammengestellt und dem TUHS uebergeben; der Sammler hat den Code nicht geschrieben.  Wer die Aenderungen gegenueber Bell-V7 urspruenglich verfasst hat,
ist unbekannt (nach den Funden eine Linie UNSW/AUSAM -> Vrije/Nijmegen -> unbekannt).

## 3. Methode

* **Winnowing-Werkzeug** (`tools/herkunft/herkunft.py`, Test `tests/test_herkunft.py`): eigene Implementierung des MOSS-Algorithmus (k-Gramme, Fingerabdruecke),
  offline.  Vorverarbeitung: Kommentare, Casts, `register` und lokale Deklarationen entfallen, lokale Namen werden `ID`, Zahlen `NUM`, Skalartypen `T` -- das blendet die
  Nahtstelle PDP-11 -> Z8001 aus.  Verglichen wird je Funktion gegen den ganzen Quellbaum.  MOSS selbst (Webdienst) wurde nicht benutzt: kein Upload (Entscheidung des Inhabers).
  Zusatzwerkzeuge fuer Tabellen, Strukturlayouts, Schalteraufloesung (`ifdef_resolve.py`) und Abweichungsanalyse (`devdiff.py`) liegen daneben.
* **Rundlauf** (`tools/herkunft/rundlauf.sh`, `rundlauf.md`): Funktion in Quelltext -> MUTOS-`cc -O` im Emulator-Gast -> Bytes gegen `mutos_1216`.  Das ist der
  Wahrheitsmassstab; Sollwerte je Funktion in `daten/rundlauf_soll.txt` (GLEICH / NAHE).
* **Gesamtbau** (`tools/kernel/gesamtbau.py --uebersetzen --stufe 1 --boot`): alle C-Dateien uebersetzen, binden, Abbild gegen das Original, Boot bis zur Shell, Arbeitstest.
* **Mittelweg-Regel** (Beschluss des Inhabers): je Funktion zuerst den Originaltext der Vorlage einsetzen und den Rundlauf pruefen.  Bleibt er bytegleich, gilt der Originaltext;
  sonst bleibt die bytegleiche Fassung und der Originaltext steht als Kommentar daneben, die Abweichung steht in `doc/herkunft/<modul>.md`.
  Jede Datei traegt einen Herkunftskopf (`Origin: complete | partial | none`, `Source:`, `Evidence:`, Plan 42 Abschnitt 5).

## 4. Kernergebnisse

### 4.1 MUTOS gehoert zur V7-Linie, nicht zu System III (gemessen, sicher)

Der maschinenunabhaengige Kern (alloc, iget, fio, bio, slp, sig, pipe, nami, rdwri, sys1-4, subr, prf, malloc, main) ist V7-Text.  Gegen Bell-V7 liegt der Kern bei 82 %
Funktionsaehnlichkeit, 68 Funktionen sind textgleich; `sysent` stimmt in 58 von 64 Slots mit V7 ueberein, `proc`/`mount`/`filsys`/`cdevsw` haben exakt das V7-Layout, `NSIG` ist 17.
Keines der System-III-Merkmale ist im Kernel vorhanden (`uebersicht.md` Abschnitte 1a und 4): keine FIFOs (`IFIFO`), kein `termio`, kein `fcntl`/`ulimit`/`utssys`, kein `sysinfo`/`errlog`,
der Scheduler ist der V7-Scheduler.  **System III ist an MUTOS nicht beteiligt.**  Zwei Praezisierungen: Dateisperren und IPC (`msgget` u. a.) gehoeren weder zu V7 noch zu System III, sondern zu
Xenix bzw. System V.  Die frueher als "System-III-Zuege" gedeuteten Stellen (`s_tfree`/`s_tinode` in `alloc`, `smount` -> `out1`, `iodone` ohne UNIBUS-Teil, `seek` mit `off < 0`) stehen
ebenfalls in der Hippe-Sammlung und sind damit erklaert (`fremd.md` Abschnitt 4).

Die System-III-Neuerungen im Einzelnen (FIFO, IPC, Scheduler, Dateisperren, `termio`, `fcntl`, `ulimit`/`utssys`/`sysinfo`/`errlog`/`acct`, `NSIG`) wurden in je drei Baeumen gesucht:
`uebersicht.md` Abschnitt 1a.

### 4.2 Naechster bekannter Verwandter: die Hippe-Sammlung

Die V7-Variante der Sammlung (`usr/sys`, Standardkonfiguration `conf/m.h`: `PROC_MAX`, `EXIT`, `LRUI` an) erklaert alle bisherigen "Fremdzuege" auf einmal (`fremd.md` Abschnitte 4 und 8):
`malloc`-Kartenlimit mit `panic("map overflow")`, `sumount`-Busytest, `stime`/`i_lastr`, die `iget`/`iput`-LRU, `breada`-Freilistentest, die `exit`-Schleife, `exece`-Fehlerschleife mit `B_AGE`,
`max_proc`; dazu die Systemaufruftabelle (64 von 64 Zeilen gleich) und die Parameter (NPROC 30, NINODE 50, NFILE 50, HZ 50, `MAPSIZ` = 15).  Die Zeilendisziplin `tty2.c`
(20 Funktionen, Tabellen `maptab`/`cchars`/`wchars` byte-gleich) ist `usr/sys/dev/tty.c` der Sammlung.  In allen 26 Funktionen, in denen die Sammlung von Bell-V7 abweicht, traegt MUTOS
die Abweichung; alle vier Merkmale, die nur die Sammlung hat, hat auch MUTOS.  Kein anderer der geladenen Baeume kommt MUTOS naeher.

**Einschraenkung (wichtig):** Das belegt grosse inhaltliche Uebereinstimmung, nicht die Abstammung.  Zwei Lesarten sind nicht zu trennen: (a) direkte Ableitung vom Kernel der Sammlung
(*wahrscheinlich*) oder (b) eine gemeinsame, unbekannte Vorlage (UNSW/Vrije/Nijmegen-Linie; *vermutet*), die dann Text der Sammlung gewesen sein muesste.  Dateidaten sind schwache Belege
(die Quellstempel der Sammlung 1980-1986 sagen nichts ueber das Alter der Zuege; 22 von 25 Kernelmodulen ihrer Bibliothek sind 1982 und 1986 byte-gleich).  Eindeutige Stellen, an denen MUTOS aelter oder
einfacher waere als die Sammlung, gibt es nicht; ein einziger fraglicher Fall ist der Fehlerausgang von `exece` (Nijmegen-/V7-Form statt Sammlung).  Die Urheberschaft der Sammlung ist ausdruecklich
ausgeschlossen.  Entscheiden wuerden weitere Staende der Linie, ein Kerneldatum von MUTOS oder Hinweise der Beteiligten.

### 4.3 MUTOS-Eigenanteil

Der Eigenanteil liegt in der Anpassung an die A5120.16-Hardware, nicht im Betriebssystemkern (Zahlen als Spannen, je nachdem, was mitgezaehlt wird; Wertung, keine Messung der "Leistung"):

* **Speicher ohne MMU** (`speicher.md`): Ein Prozess ist ein ganzes 64-KB-Segment der EM256, `p_addr` ist bitgleich das Segmentwort; `resume` kopiert den u-Bereich in den Slot des Prozesses;
  `estabur` prueft nur die Groesse.  Von 36 V7-Funktionen mit Speicherbezug sind 5 unveraendert, 16 weggelassen oder Stumpf, 15 in V7-Form angepasst; neu 2-3 % des C-Kerns (weit 5 %) und
  ~0,43 KB Assembler.  Keine Vorlage in 27 Baeumen gefunden.  Schutz Prozess gegen Prozess gemessen; Prozess gegen Kernel unbekannt (nicht versucht); kein Text-Schreibschutz, keine Stapelgrenze.
* **Z8001-Kontext** (`z8001_kontext.md`): Trap-Eintritt `trapent` als Z8001-Umschrift von V7 `mch.s`; 79 % der betroffenen Funktionen V7-gleich; Z8001-C 1-3,4 % des C-Kerns.  Die Benutzerseite des
  Systemaufrufs (`libc`: `SC #n`, Ergebnis `r4`, Carry-Fehler) stimmt befehlsweise mit der **WEGA-`libc`** ueberein; der Kernel ist kein WEGA-Text, setzt aber dieselbe ABI um.  Ob MUTOS von WEGA oder beide
  von einer gemeinsamen Z8000-Vorlage stammen, ist nicht entscheidbar (Zilog-ZEUS nicht gefunden).
* **Mailbox-Treiber und U880-Seite** (`mailbox_treiber.md`): 38 Treiberfunktionen (14,5 % des Kernel-C), Eigenanteil im C 3,7-12,9 %.  Das Mailbox-Protokoll (14-Byte-Eintraege, Klingel ueber Port 80H), `mapalloc`/`mapstart` und
  die U880-Seite `mutos_io` (`mutosio.mac`) haben keine Vorlage; WEGA koppelt anders.  `rk`, `lp` und die `tc*`-Huellen folgen V7/Hippe-Vorbildern; **`fd*` (`dev0.c`) ist ein umgebauter Magnetbandtreiber `tm.c`**
  mit BSD-artigem `tmioctl` (*wahrscheinlich*).
* **Kleine Einzelzuege** in `clock`/`sched`/`setregs` ohne Gegenstueck in den geladenen Baeumen (30-s-`update()`-Anforderung, abgeschaltet; `setregs`-Kopierrichtung; zwei Tickzaehlungen).

### 4.4 Robotron-Umfeld (Hypothese)

Literaturlage, keine Messung am Code: MUTOS entstand Anfang der 80er Jahre als Portierung von UNIX auf den K1630 (**MUTOS1600**, "kompatibel zu UNIX Version 7"); MUTOS8000 wurde daraus abgeleitet
und entstand in Zusammenarbeit des Buchungsmaschinenwerks mit dem EAW und der Akademie der Wissenschaften ([`geschichte.md`](geschichte.md)).
Passend waere ein PDP-11-V7-Derivat in der Naehe der Sammlung als Zwischenstufe.  Quellen von MUTOS1600 sind nicht bekannt; die Frage ist ohne sie nicht pruefbar (`fremd.md` Abschnitt 9).

### 4.5 Programme der Disketten (gemessen an der Quelle, die die Originalbytes ergibt)

Tabellen je Programm: [`../userspace/README.md`](../userspace/README.md).

| Gruppe | Programme |
|---|---|
| V7-Text unveraendert oder nur mit angepassten Includes | `sync cat mount umount date ls echo pwd mkdir rmdir chmod chown kill cp ln wc od who cmp mv dd passwd pr ar mknod clri` |
| V7 mit belegten Abweichungen | `init login sh ed size nm strip rm df dcheck ncheck icheck mkfs` |
| V7 mit eigenem Z8000-Teil | `adb` (Disassembler `opset` neu; alle uebrigen Module V7) |
| V7-Geruest, sonst rekonstruiert | `pstat` |
| nicht V7, Entsprechung in der Hippe-Sammlung | `getty` (Struktur wie `getty.c.old`), `stty` (gleiches Programm wie das dortige Binary) |
| Text von System III | `tar` (8 markierte Abweichungen; ein gemeinsames V7-`tar` als Vorlage ist *Annahme*) |
| nicht V7, aus dem Binary rekonstruiert | `hex convert mt ps` |

Der Bibliotheksteil der Programme stammt meist aus dem Originalabbild (`libc_alt`) und belegt keine Herkunft.

### 4.6 Werkzeugkette (gemessen 2026-12-17, [`../werkzeugkette/w11_herkunft.md`](../werkzeugkette/w11_herkunft.md))

| Teil | Befund |
|---|---|
| `cc`, `c0`, `c1`, `ld`, `ar` | V7-Linie, fuer den Z8000 angepasst (`ar` unveraendert); Compiler und Linker unabhaengig vom WEGA-`lcc` |
| `cpp` | V7 mit drei Korrekturen, die auch System III hat |
| `c2` | V7-Geruest; Befehlstabelle und Opcode-Kopf sprechen fuer eine **gemeinsame Z8000-Vorlage** mit dem `lpopt` von WEGA-`lcc` (wahrscheinlich, nicht bewiesen; Urheber unbekannt) |
| `as` | kein V7; Sprache Zilog PLZ/ASM, Parser mit `yacc`, Scanner von Hand geschrieben |
| Systemaufruf-Huellen der `libc` | befehlsweise wie in der WEGA-`libc` (Abschnitt 4.3) |

Der Satz "System III ist an MUTOS nicht beteiligt" (4.1) gilt fuer den **Kernel**.  Im Userspace gibt es mit `cpp` und `tar` zwei Beruehrungspunkte.

## 5. Stand der Quellen: Rundlauf und Gesamtbau

**Heutiger Stand (gemessen 2026-12-12, `w9c.py alles`):** Im Gast entstehen ohne Host-Schritt **55 von 55 Programmen** und der **ganze Kernel** (230 von 230 Funktionen aus C)
bytegleich, und der Kernel bootet.  `libc.a` ist seit 2026-12-12, `crt0.o`/`mcrt0.o` seit 2026-12-15 bytegleich.  Den Weg beschreibt
**[MUTOS 8000 from Scratch](../from_scratch/README.md)**.  Die Abweichungen des alten `c2` bildet dabei `xcc` mit den Varianten `c2x` nach; das c2-Modell auf dem Host ist nicht mehr noetig.

Die folgende Aufstellung zeigt, was der **ausgelieferte** Compiler ohne diese Regeln erreicht (gemessen 2026-11-03/04).


Gesamtbau `--uebersetzen --stufe 1 --boot`: **218 von 230 Funktionen bytegleich aus C** (Stand 2026-11-04 nach Arbeitspaket 0 von Plan 43: +`schar`, `max`, `lpsgtty` neu als Funktionen, +`namei`, `writei`, `lpxfer`, `core`, `setregs` jetzt gleich), `Gesamt: BYTEGLEICH (0 Byte ungleich)`, 36 352 Byte, Boot bis `#`, Arbeitstests ok.
Die restlichen 12 sind "nahe" Funktionen (unten); `dev0.c` ist seit 2026-11-04 vollstaendig bytegleich (Rundlauf ohne `-O`: `OHNE_O=1 SOLL=doc/herkunft/daten/rundlauf_soll_dev0.txt tools/herkunft/rundlauf.sh WORKDIR dev0`).  `gesamtbau.py --arbeit DIR --status` listet sie mit Status und gleicht die Zaehlung mit `rundlauf_soll.txt` ab (Exit 1 bei Abweichung).
"Origin" ist der Wert aus dem Dateikopf; "bytegleich" zaehlt die Funktionen mit `GLEICH` in `daten/rundlauf_soll.txt` (Rundlauf je Funktion).

| Modul | Origin | bytegleich | | Modul | Origin | bytegleich |
|---|---|---|---|---|---|---|
| alloc | complete | 5/7 | | sig | complete | 10/10 |
| bio | partial | 19/19 | | slp | complete | 11/11 |
| clock | partial | 1/1 | | subr | complete | 6/7 |
| dev0 | partial | 11/11 | | sys1 | complete | 7/8 |
| fio | complete | 8/8 | | sys2 | complete | 11/11 |
| iget | complete | 8/8 | | sys3 | complete | 8/8 |
| lp | partial | 7/8 | | sys4 | complete | 24/24 |
| machdep | partial | 4/4 | | text | partial | 10/10 |
| main | complete | 3/3 | | trap | partial | 3/3 |
| malloc | complete | 0/2 | | tty | partial | 11/11 |
| nami | complete | 2/2 | | tty2 | complete | 16/20 |
| pipe | complete | 8/8 | | ureg | partial | 3/3 |
| prf | complete | 5/5 | | rk | partial | 13/13 |
| rdwri | complete | 4/5 | | | | |

**Mit c2-Modell (2026-11-09):** `gesamtbau.py --uebersetzen --c2modell --stufe 1 --boot` baut **alle 230 Funktionen bytegleich aus C**; die 12 unten verbleibenden werden mit den Regeln K1-K6 aus `tools/kernel/c2_modell.py` gleich (Plan 43 §15, Aussagekraft dort).  Begruendung des Zwischenschritts: die Messungen sprechen fuer einen einzigen aelteren Compilerstand fuer den ganzen Kernel, nicht fuer Handarbeit am Assembler (Plan 43 §15.1).

Verbleibende "nahe" Funktionen (12, Stand 2026-11-05, `gesamtbau.py --status`); alle mit gemessener `c2`-Ursache (Plan 43 §8, §10, §12):
`mfree`, `exece`, `ttyretype`, `ttread` (je 1 Wort: `cp r3` statt `cp r2`), `malloc`, `readi` (Kernel behaelt `test` nach `sub`), `alloc`, `ialloc`, `bmap` (Test vom Stapelplatz statt Register),
`lpintr` (Endstueck hinter dem letzten Aufruf), `ttioccomm` (`jr` an der Sprunggrenze), `ttyinput` (Kernel laesst ein noetiges Laden weg: Fehler des Original-`c2`, `tty2.md`).
Die Funktionen, deren Abweichung sich als Quellform erwies, sind bytegleich; die Formen stehen in den Modulprotokollen und in Plan 43.

## 6. Offene Punkte

* **Abstammung** direkt oder ueber gemeinsame Vorlage (4.2): weitere Staende der Linie (Vrije/Calgary, Hippe vor 1986), Kerneldatum von MUTOS, Hinweise der Beteiligten.
* **Userspace (H7)**: erledigt (Abschnitte 4.5, 4.6 und 5).  Die Uebereinstimmung mit der WEGA-`libc` ist nur fuer die Systemaufruf-Huellen gemessen.
* **Schutz Prozess gegen Kernel**, Stapelueberlauf und das Verhalten nichtsegmentierter Zugriffe im Gast: nicht gemessen (`speicher.md` Abschnitt 10).
* **Mailbox**: Wiederholungs-/Fehlerpfade, Vektorzuordnung und die Floppy-Kette (`fd*`, nie ausgefuehrt) ungemessen; Z8001-Einzelschritt (NVI) und Paritaetsbits offen (`z8001_kontext.md`).
  *Stand AP H9 (`gastversuche.md`):* Vektorzuordnung, `rk`-Fehlerpfad (Status C2/C5, 3 Wiederholungen) und Floppy-Kette (F7, kein Haenger) gemessen; Einzelschritt: Mechanismus gemessen, aber ohne Befehlsfortschritt im Emulator (Verdacht Abtastzeitpunkt NVI nach `IRET`).  Weiter offen: Status `0xC8`, `lp`-/`fd`-Wiederholungen, Paritaetsbits, Speicherschutz/privilegierte Befehle/Stapelueberlauf (V1-V3, Abschnitt dort).
* **Aelterer Compilerstand**: der `c2` und der `as`, mit denen die Originale gebaut wurden, fehlen.  Ihre Eigenheiten sind nur als Regeln nachgebildet (Kernel K1-K6 an zwoelf Funktionen gebunden, Plan 43 §15.1).
* **Herkunft der Z8000-Teile** in `c2` und `as`: ohne Zilog-Quellen nicht zu klaeren.
* **`nroff`**: nicht rekonstruiert, Herkunft nicht untersucht.
* **Echtheit des System-III-Spiegels** gegen ein TUHS-Original.
* **MUTOS1600**-Quellen und Zilog-ZEUS: nicht gefunden.

## 7. Wegweiser zu den Detaildokumenten

| Thema | Dokument |
|---|---|
| Geschichte, MUTOS-Familie, ueberlieferte Disketten | `geschichte.md` |
| Programme und Bibliothek | `../userspace/README.md` |
| Werkzeugkette, Vergleich mit WEGA-`lcc` | `../werkzeugkette/w11_herkunft.md` |
| Protokoll H2-H8, Matrix Modul x Quelle, Trennmerkmale V7/System III | `uebersicht.md` |
| Fremdherkunft, Hippe-Sammlung, Gegenprobe Abstammung, MUTOS1600 | `fremd.md` |
| Speicherverwaltung ohne MMU | `speicher.md` |
| Z8001-Prozessorkontext, WEGA-`libc` | `z8001_kontext.md` |
| Mailbox-Treiber, U880-Seite, `fd*` als Bandtreiber | `mailbox_treiber.md` |
| Gastversuche H9: Einzelschritt, Mailbox-Fehlerpfad, Vektoren, Floppy-Kette | `gastversuche.md`, `mutos8000/versuche/gast_h9/` |
| Zeilendisziplin | `tty2.md` |
| Header, `conf.c`, `sysent.c` | `header.md` |
| Rundlaufverfahren, Sollwerte | `rundlauf.md`, `daten/rundlauf_soll.txt` |
| je Kernelmodul | `alloc.md`, `bio.md`, `clock.md`, `dev0.md`, `fio.md`, `iget.md`, `lp.md`, `machdep.md`, `main.md`, `malloc.md`, `nami.md`, `pipe.md`, `prf.md`, `rdwri.md`, `rk.md`, `sig.md`, `slp.md`, `subr.md`, `sys1.md` .. `sys4.md`, `text.md`, `trap.md`, `tty.md`, `ureg.md` |
| Plan und Beschluesse | `doc/plan/42_unix_herkunft.md` |
| Quellenverzeichnis, Lizenzlage | `doc/quellen.md`, `LICENSE` |
