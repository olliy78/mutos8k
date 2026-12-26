# Plan 68: Speicher fuer Anwendungsprogramme (Seiten, getrennter und geteilter Text, Overlays)

**Stand 2026-12-26: umgesetzt (K0 bis M7, M6 entfaellt nach Messung; Stand je Paket §11).**  §1 bis §10 sind das Konzept vom 2026-12-24; was gebaut und gemessen ist, steht in §7.1, §11, §12 und
`em1024.md` §11 bis §24, bei Unterschieden gelten diese.  Offen: FM-Fassungen von `m1erg1`..`m1erg4` im Gast, echte Hardware.  Gilt nur fuer `mutos-plus`, der Speicherumbau nur fuer den EM1024-Kernel.
Aussagen sind *gemessen*, *gelesen* (Fundstelle), *gerechnet*, *abgeleitet* oder *Annahme*.  Grundlage ist `em1024mmu/doc/mmu_studie.md` (dort §0: Ziel E811 plus bedarfsgenaue Belegung, 4-KB-Seiten).
2.11BSD-Quellen gelesen am 2026-12-24 im Spiegel `github.com/RetroBSD/2.11BSD` (nicht eingecheckt).

## 1. Ziele und Kurzfassung

| Ziel | Weg | Vorbild |
|---|---|---|
| Z1 nur belegen, was gebraucht wird | 4-KB-Seiten; u-Bereich, Daten und Stapel als drei getrennte Stuecke | V7 `expand`/`estabur`/`sureg`; drei Stuecke wie 2.11BSD (`p_addr`, `p_daddr`, `p_saddr`) |
| Z2 Programm und Daten trennen (`vi`) | Kopf `E811`: 64 KB Text + 64 KB Daten/Stapel | V7 `411`, `cc -i` |
| Z3 Text teilen | Texttabelle; dazu Kopf `E810` (Text schreibgeschuetzt, gemeinsamer Adressraum) | V7 `text.c`, `410` |
| Z4 Overlays (`vi`, `hack`, NetHack, Pascal) | Kopf `E831`: Grundteil + bis 15 Overlays, alle im Speicher, Wechsel = Seiteneintraege umschreiben | 2.9/2.11BSD `431`, `ld -Z/-Y` |

**Kern der Empfehlung:** eine kleine Aenderung im GAL SEGSEL (§3).  Danach laufen auch die Datenzugriffe des Kernels durch den Mapper.  Der Kernel wird dadurch einfacher statt
komplizierter: `fubyte`..`copyout` bleiben, wie sie sind, und der Prozesswechsel kopiert nichts mehr.  Danach kommt im Wesentlichen der V7-Code zurueck, der beim Portieren zu Stumpfen wurde.

Alte Programme (`E807`) laufen unveraendert weiter und profitieren sofort von Z1.

## 2. Ausgangslage

* **Ein Prozess = 64 KB**, hoechstens 14 im Kern.  `fork` kopiert 64 KB, `exec` loescht 64 KB, ein Wechsel kopiert den u-Bereich hin und zurueck (`newproc`, `getxfile`, `_resume`; *gelesen*).
  *Gerechnet* mit 11 + 9n Takten fuer `LDIR` (Emulator, `test_z8000.cpp` `LdirKopiertUndTakte`) bei 4 MHz: 74 ms je `fork`, 74 ms je `exec`, 2,3 ms je `resume`; `swtch` geht ueber Prozess 0,
  also **zwei** `resume` = 4,6 ms je Prozesswechsel.
* **Wirklicher Bedarf** (*gemessen* an den a.out-Koepfen von 47 Programmen der Originaldisketten, Host): mit 4-KB-Seiten, 1 Seite u und 2 Seiten Stapel braucht ein `E807`-Programm im
  Median **5 Seiten = 20 KB**, im Mittel 7 (28 KB), hoechstens 17 (`as`).  Der Heap (`sbrk`) ist darin nicht enthalten.
* **Platz:** 1 MB = 256 Seiten, minus 16 (Kerneldaten) minus 9 (Kerneltext) = **231 Seiten**.  Das sind *gerechnet* rund 46 Median-Prozesse statt 14; `NPROC` ist 50.
* **Geteilter Text** (*gerechnet*, ohne Heap): 8 x `sh` 512 KB heute -> 256 KB mit Seiten -> 148 KB mit geteiltem Text; 4 x `c1` 256 -> 208 -> 112 KB.
* **V7-Code ist da:** `original/unix-v7/usr/sys/sys/{text,ureg,slp,sig}.c`; die Rufe stehen in den Kernelquellen noch unter `#ifndef PLUSCFG` (`xalloc`, `xfree`, `xccdec`, `sureg`, `expand`, `grow`).
* **Werkzeuge:** `ld -i` erzeugt `E811` (*gemessen*, `exp_ldi`); `-n` (`410`) fehlt in unserem `ld` (`ld.c:33`), Overlays ebenso.

## 3. Wie erreicht der Kernel den Benutzerspeicher?

Heute gehen Datenzugriffe des Kernels am Mapper vorbei auf physische Segmente.  Solange ein Prozess genau ein Segment ist, reicht das.  Mit verstreuten Seiten nicht mehr.

| | A: Uebersetzung in Software (verworfen) | **B: SEGSEL-Term erweitern (entschieden)** |
|---|---|---|
| Hardware | keine Aenderung | nur GAL-Inhalt, Platine und Netzliste gleich |
| `fubyte`..`copyout` | Adresse je Seite umrechnen, Seitengrenzen, Schutz von Hand pruefen | unveraendert, festes Segment 1 |
| Schutz gegen falsche Zeiger im Systemaufruf | Kernelcode | Mapper (`V`/`W`) wie im Normalbetrieb |
| u-Bereich | weiter kopieren | einblenden: 1 Tabelleneintrag statt 1 KB hin und zurueck |
| Preis | langsamer bei jedem Zeichen | Emulator, EMTEST und GAL-Tests nachziehen (wie T1/T2 in Plan 61) |

Bei `MAPEN` wird **jeder** Speicherzugriff des U8001 abgebildet, ausser dem Tabellenfenster (SN6).  `MAPEN` = 0 und das U880-Fenster bleiben wie bisher.
**Sollverhalten, Gleichungsvorschlag, Timing und Abnahme: `em1024mmu/doc/segsel_systemdaten.md`.**  Hardware, Laufzeitsimulation und Emulator macht ein eigener Agent (Projektinhaber 2026-12-24).
Fuer den Kernel heisst das: `mapinit` traegt (D, Segment 0) heute als ungueltig ein und muss es **vorher** 1:1 eintragen (K0), sonst laeuft er mit dem neuen SEGSEL nicht mehr an.

**Belegung der Segmentnummern** (nur Abbildung, gilt je Prozess):

| Segment | Befehle | Daten |
|---|---|---|
| 0 (Kernel) | Kerneltext in physisch 15 | Seiten 0..E 1:1, **Seite F = u-Seite des laufenden Prozesses** |
| 1 (Benutzer, `usegm` fest 0100H) | Text des Prozesses | Daten, BSS, Stapel |
| 2 | -- | Text des Prozesses als Daten: Laden bei `exec`, `ptrace`, `fuiword` |
| 3, 4 | -- | Kopierfenster fuer `copyseg`, `clearseg`, `/dev/mem` |
| uebrige | ungueltig | ungueltig |

* **u-Seite:** `u` bleibt bei FC00H.  F000H..FBFFH ist im EM1024-Kernel frei (Plan 61 §2.3) und gehoert dann je Prozess: Seitenprototyp (V7 `u_uisa`/`u_uisd`), Overlaytabelle, zusammen unter 200 B (*gerechnet*).
  Der Rest bleibt frei.  Als Kernelstapel ist er **nicht** ohne weiteres nutzbar: der Stapel waechst von FFFFH auf `struct user` bei FC00H zu, F000H..FBFFH liegt dahinter.  Dafuer muesste `u` nach F000H umziehen
  (betrifft `abs.s`, `ps`, `adb`, U880-Seite); heute nicht noetig, gemessen sind hoechstens 332 B Stapel (Plan 61 M0b).
  Preis 4 KB statt 1 KB je Prozess; dafuer entfallen die 15 Slots, **15 KB in Segment 0 werden frei** (Reserve heute 2 850 B).
* **Ein Kontext, bei jedem Wechsel nachgeladen** (V7 `sureg`): hoechstens 32 Benutzereintraege und die u-Seite.  Die uebrigen 15 Kontexte koennen spaeter als Zwischenspeicher dienen; erst messen.

## 4. Wie wird der Speicher zugeteilt?

| | Vorteil | Nachteil |
|---|---|---|
| a) ein zusammenhaengendes Stueck (V7) | V7-Text fast woertlich | jedes Wachsen verschiebt oder kopiert alles, Verschnitt |
| **b) drei Stuecke u / Daten / Stapel, dazu Text (2.11BSD), gewaehlt** | kleine Stuecke passen in Luecken; Wachsen kopiert nur das betroffene Stueck; Roh-E/A bleibt am Stueck | groessere `coremap` (heute 25 Eintraege, *Vorschlag* 100 = 400 B) |
| c) beliebige Seiten mit Seitenliste | kein Verschnitt, nie kopieren | Roh-E/A und Swap zerfallen in Einzelauftraege (auf Diskette teuer), am weitesten weg von V7/2BSD |

Zu b:
* Einheit bleibt der Klick (256 B), `p_addr` bleibt `Segment << 8 | Offset >> 8`; zugeteilt werden Vielfache von 16 Klicks.
* `expand(neu, S_DATA|S_STACK)` wie 2.11BSD (`vm_proc.c`, *gelesen*).  Ergaenzung: ist der Speicher dahinter frei, an Ort und Stelle wachsen.
* **Swap:** wie heute nur das Benutzte (u 1 KB, Daten, Stapel ab SP), je Stueck ein Aufruf.  4-KB-Auftraege auf Seitengrenzen kreuzen nie ein 64-KB-Segment.
* **Roh-E/A:** `physio` kann mit krummer Pufferadresse ein physisches 64-KB-Segment kreuzen; die U880-Seite laeuft dann im selben Segment um (*gelesen*, `SEITE_ABBILDEN`).
  Loesung im Kernel: Auftrag teilen, den betroffenen Sektor ueber einen Systempuffer.  Eigener Test.

### 4.1 Stapel

Der Z8001 kann einen abgebrochenen Befehl nicht wiederholen, V7-`grow` nach einem Fehlzugriff geht also nicht.  Dafuer hat der Mapper die Warnzone (`X`): der Zugriff gelingt **und** meldet sich.

* Start: Argumente + 2 Seiten, die unterste mit `X`.  Beruehrt das Programm sie, legt `grow()` Seiten darunter an.
* **Grenze:** ein Stapelrahmen ueber 4 KB kann die Warnseite ueberspringen; das gibt `SIGSEGV`.  *Gemessen* an den 47 Programmen: groesster Rahmen 3 402 B (`as`), keiner darueber
  (Suche nach `sub r15,#n`).  Neue Programme vorher ebenso pruefen; Ausweg: Mindeststapel als Zahl im Programmkopf.
* Eine Warnung bei einem Kernelzugriff (`copyout` auf den Stapel) darf nicht als Fehler gelten: Trap-Eingang liest das Fehlerwort und unterscheidet Warnung und Verstoss.
* Nebenwirkung: Zugriffe in die Luecke zwischen Daten und Stapel ergeben `SIGSEGV` statt stiller Zerstoerung.  Das kann bisher verborgene Programmfehler sichtbar machen.

## 5. Programmformate

| Kopf | Bindung | Text | EM256-Kernel | wofuer |
|---|---|---|---|---|
| `E807` | wie heute | nicht geteilt, beschreibbar | ja | kleine Einzelprogramme |
| **`E810`** | `ld -n` (neu) | geteilt, schreibgeschuetzt; Daten ab naechster 4-KB-Grenze | **ja**, wenn `ld` den Text in der Datei auffuellt: dann ist es dort ein gewoehnliches Programm | `sh`, `make`, `ed`, Compilerdurchgaenge |
| `E811` | `ld -i` | geteilt, eigener Raum | nein, Meldung `too big` (`ENOMEM`) | `vi`, `yacc`/`lex` in voller Groesse |
| `E831` | `ld -i -Z .. -Y` (neu) | geteilt, mit Overlays | nein | `hack`, Pascal, `csh` |

* **Warum `E810`:** dieselbe Diskette soll auf beiden Karten laufen.  Preis: hoechstens 4 KB mehr Datei und Adressraum,
  eine zusaetzliche Kopfkennung im EM256-Kernel.  Er ist danach nicht mehr bytegleich `plus-p6`; das ist frei, `plus-p6` wurde nie ausgeliefert (Projektinhaber 2026-12-24).
* `430` (Overlays ohne Trennung) entfaellt: wer den Mapper hat, hat auch die Trennung.  `405` (Text tauschen) wird nicht gebraucht.
* `E811` setzt voraus, dass kein Programm Daten aus dem Textabschnitt liest.  Der Compiler legt Sprungtabellen in Daten ab (*gelesen*, `mmu_studie.md` 5.2); **die Assemblerteile von `libc`/`libm` sind durchzusehen.**

### 5.1 Grundsystem und Ergaenzungen (Zielbild, Projektinhaber 2026-12-25)

**Ein Grundsystem fuer beide Karten, dazu Ergaenzungen nur fuer die EM1024.**

| Teil | Formate | EM256 | EM1024 |
|---|---|---|---|
| Bootdiskette | beide Kernel: `MUTOS.SYS`, `MUTOS1M.SYS` | `MUTOS.SYS` | `MUTOS1M.SYS` (`MUTOS.SYS` laeuft auch, nutzt dann 256 KB) |
| Wurzel, `usr`, `cmd`, Compiler, `v7erg1`..`v7erg4` | nur `E807` und `E810` | alles laeuft | alles laeuft, `E810`-Text geteilt |
| **EM1024-Ergaenzungen**, eigene Disketten oder Festplatte | `E811`, `E831` | `NAME: too big` | laeuft |

* **Regel:** ein `E811`- oder `E831`-Programm kommt **nie** auf eine Diskette des Grundsystems.  Ein Test prueft die Koepfe aller Programme der gebauten Datentraeger.
* **Kernelwahl** von Hand in `M8KCFG` (`m8kcfg_bedienung.md` Abschnitt 4c), keine Automatik.
* **Beschriftung:** Etikett und Verzeichnis der Ergaenzungen nennen die EM1024.  *Vorschlag:* eigenes Verzeichnis `/m1/bin`, das nur auf EM1024-Systemen in den `PATH` kommt, und zwar **vor** `/bin`.
  So kann ein Programm in beiden Fassungen vorliegen: `yacc`/`lex` mit kleinen Tabellen im Grundsystem, mit vollen unter `/m1/bin`.
* Umfangreiche Pakete gehoeren auf die Festplatte; was auf Disketten kommt, wird je Paket entschieden.

### 5.2 Szenarien

| Szenario | Verhalten |
|---|---|
| EM256, `MUTOS.SYS`, Grundsystem | wie heute: 64 KB je Prozess, 3 Prozesse im Kern, `E810` laeuft ungeteilt |
| EM1024, `MUTOS1M.SYS`, Grundsystem | dieselben Disketten; Speicher nach Bedarf, geteilter Text, rund 46 statt 14 Prozesse (§2, *gerechnet*).  Tempo schon ohne Plan 68: `em1024.md` §9.2 |
| EM1024 mit Ergaenzungen | dazu `vi`, volle `yacc`/`lex`, Overlay-Programme |
| EM256, Ergaenzung eingelegt | Shell meldet `vi: too big`, sonst passiert nichts |
| EM1024 mit `MUTOS.SYS` | laeuft wie EM256, Ergaenzungen ebenfalls `too big` |
| EM256 mit `MUTOS1M.SYS` | Halt mit Meldung (Plan 61); in `M8KCFG` auf `MUTOS.SYS` umstellen |

### 5.3 Welches Programm in welchem Format

**Entscheidungsregel:**
1. Text + Daten + BSS + Stapel (+ Heap) ueber 64 KB?  Dann `E811`; Text allein ueber 64 KB: `E831`.  Beides nur Ergaenzung.
2. Sonst `E810`, wenn das Programm **oft mehrfach zugleich** laeuft **und** der Text mindestens rund 2 Seiten hat.
3. Sonst `E807`.

`E810` kostet Plattenplatz (Text auf 4 KB aufgefuellt) und spart erst ab dem zweiten Prozess.  Ein einzelner Prozess belegt gleich viel oder eine Seite mehr.

*Gerechnet* aus den a.out-Koepfen (Seiten zu 4 KB einschliesslich 1 Seite u und 2 Seiten Stapel, ohne Heap; Mehrbedarf in Bloecken zu 512 B):

| Programm | `E807` je Prozess | `E810`: Text + je Prozess | Ersparnis je weiterem Prozess | Datei |
|---|---|---|---|---|
| `sh` | 8 | 5 + 4 | 4 Seiten | +8 |
| `ed` | 7 | 3 + 5 | 2 | +3 |
| V7-`make` (`vmake`) | 11 | 5 + 6 | 5 | +4 |
| `cc` | 6 | 2 + 4 | 2 | +5 |
| `cpp` | 12 | 4 + 9 | 3 | +7 |
| `c0` | 13 | 6 + 7 | 6 | +2 |
| `c1` | 13 | 8 + 5 | 8 | +6 |
| `c2` | 9 | 5 + 5 | 4 | +7 |
| `as` | 17 | 6 + 11 | 6 | +5 |
| `ld` | 15 | 3 + 13 | 2 | +6 |

| Format | Programme (*Vorschlag*, endgueltig in M7) |
|---|---|
| `E810` | die zehn der Tabelle, zusammen +53 Bloecke; auf der Wurzel davon nur `sh`.  Kandidaten bei Bedarf: `nroff`, `ls`, V7-`sed`, `grep` |
| `E807` | alles uebrige: `cat`, `echo`, `cp`, `mv`, `date`, `mount`, `init`, `getty`, `login`, `ps`, `pstat`, `adb` ... |
| `E811` | `yacc`, `lex` mit vollen Tabellen; weitere, die an 64 KB stossen |
| `E831` | `ex`/`vi` (falls der Text wie erwartet 64 KB uebersteigt, sonst `E811`), `hack`, `pi`, `csh`; NetHack nach Groessenprobe |

* `getty` laeuft je Leitung, lohnt aber nicht: 940 B Text, `E807` 4 Seiten, `E810` 1 + 4.
* Die Compilerdurchgaenge bleiben `E810`, obwohl `E811` mehr Platz fuer Tabellen gaebe: sie gehoeren zum Grundsystem und muessen auf der EM256 laufen.

## 6. Geteilter Text

* V7 `text.c` zurueckholen: Tabelle `text[NTEXT]` (*Vorschlag* 24 x 12 B), `ITEXT`/`ETXTBSY`, Sticky-Bit, `xumount`, `xrele`.  Der Text liegt getrennt von Daten in `coremap` und Swap.
* **Abweichung von V7 (Vorschlag):** Swapplatz fuer Text erst belegen, wenn der Text wirklich ausgelagert wird.  V7 und 2.11BSD belegen ihn schon bei `exec`
  (*gelesen*); bei nur 244 Bloecken Swap auf der Diskette waere das spuerbar.
* **Spaeter moeglich:** unbenutzte Texte als Vorrat im Speicher halten, bis der Platz gebraucht wird (2.10/2.11BSD, LRU-Liste).  Ein zweites `ls` oder `cc` liest dann nichts von der Platte.
  Mit 924 KB lohnt sich das wahrscheinlich sehr (*Annahme*), deshalb als eigenes Paket nach der ersten Messung.
* `fork` kopiert danach nur noch u, Daten und Stapel.  `vfork` ist dadurch nicht noetig; BSD-Programme bekommen es als anderen Namen fuer `fork`.

## 7. Overlays

**2.11BSD** (*gelesen*, `csv.s`, `ld.c`, `vm_text.c`, `mch_trap.s`): alle Overlays liegen im geteilten Text; `ld` legt fuer jede Overlay-Funktion einen Sprungvorsatz im Grundteil an; dieser ruft `ovhndlr`,
das per `emt` umschaltet.  Die alte Overlaynummer steht als Zusatzwort im Stapelrahmen, `cret` schaltet zurueck.  Der Quelltext nennt selbst ein Problem: ein Signal zwischen `emt` und dem Merken
der Nummer fuehrt ins falsche Overlay, "a tenable solution has yet to be found".

**Vorschlag fuer MUTOS:** gleiche Bedienung (`ld -Z`, `-Y`, hoechstens 15 Overlays), zwei Unterschiede:
1. **Der Kernel fuehrt die Nummer** (`u_curov`).  `sc #80H` mit neuer Nummer in r0 schaltet um und liefert die alte.  `sendsig` legt sie mit ab, `sigret` stellt sie wieder her (MUTOS hat den Aufruf
   `sigret`, V7 nicht).  Damit gibt es die Luecke von 2BSD nicht.
2. **Rueckkehradresse und alte Nummer auf einem kleinen Nebenstapel** statt im Rahmen.  Argumente und lokale Variablen behalten ihre Lage; **Compiler, `csv`/`cret` und fertige Objekte bleiben unveraendert.**
   Preis: eigene Fassung von `longjmp` (baut den Nebenstapel bis zum Ziel-SP ab) und eine Tiefengrenze mit Pruefung.

* `ld`: Bezuege von aussen **und Funktionszeiger** gehen immer ueber den Vorsatz, nur ein `call` innerhalb desselben Overlays direkt.
* Umschalten: schneller Weg in `low.s`, je 4 KB Overlay ein Tabellenwort.  Rund 50 us (*Annahme*, zu messen), kein Plattenzugriff.
* Groesse: Text virtuell 64 KB, wirklich Grundteil + Summe der Overlays.

| Programm | Overlays | Einschaetzung |
|---|---|---|
| `ex`/`vi` 3.7 | 2 (mit `-i`, *gelesen* im Makefile) | Text ohne Overlays *voraussichtlich* 66 bis 72 KB (`codegroesse_z8000_pdp11.md`): **`E811` allein reicht wahrscheinlich nicht**, mit Overlays sicher |
| `hack` (2.11BSD) | 5 zu je 24 KB, Grundteil 40 KB (*gelesen* im Makefile) = bis 160 KB Text | machbar |
| Pascal `pi` | 6 | machbar |
| `csh` (2.11BSD) | 2 (*gelesen* im Makefile) | machbar; ohne Jobsteuerung (MUTOS hat keine 4BSD-Signale, *Annahme*, bei der Portierung zu klaeren).  Vorschlag des Projektinhabers 2026-12-25 |
| `tcsh` 6.00 (2.11BSD, braucht `termlib`) | 6, ein siebtes ist leer (*gelesen* im Makefile) | guter Belastungstest fuer viele Overlays; nach `csh`, Daten in 64 KB zu pruefen.  Vorschlag des Projektinhabers 2026-12-25 |
| NetHack bis 2.3e | zu ermitteln | lief nach Angabe des Projektinhabers auf der PDP-11 (hier nicht an einer Quelle belegt), also **moegliches Ziel**.  Zuerst Groessenprobe: Overlays helfen nur beim Code, Daten samt C-Zeichenketten muessen in 64 KB passen; sonst Texte in Dateien (`mkstr`/`xstr`, wie bei `ex`) |

NetHack steht hier als Beispiel fuer Programme mit vielen Overlays; massgeblich fuer die Auslegung ist, dass 15 Overlays und rund 160 KB Text (`hack`) sicher gehen.

### 7.1 Binder und Laufzeit (umgesetzt 2026-12-25)

Aufruf: `ld -i -X crt0.o main.o -Z a.o -Z b.o -Y ovl.o -lc`.  `ovl.o` (`mutos-plus/userspace/ovl`) gehoert hinter `-Y`; es ersetzt `setjmp`, `longjmp` und `signal` der libc.

* **Datei `E831`:** 16-Byte-Kopf (`a_text` = nur Grundtext); 16 Worte Overlaykopf (groesste Laenge, dann 15 Laengen in Byte, 0 = fehlt); Grundtext; Overlays; Daten; Symbole.  Grundtext und
  Overlays auf 4 096 aufgefuellt, alle Overlays ab dem Ende des Grundtexts, zusammen <= 64 KB, Daten ab 0.
* **Vorsatz** 6 Byte je Funktion (`push @r15,#f; calr Kopf`) und 8 Byte Kopf je Overlay, nur fuer Funktionen, die von aussen oder per Adresse benutzt werden.  Die Funktionsadresse steht als
  Direktwert im Befehl, weil der Text bei getrennten Raeumen nicht als Daten lesbar ist.
* **Nebentabelle** in `ovl.o`: 128 Eintraege, Schluessel ist der SP des Aufrufs; Ueberlauf meldet `overlay stack overflow` und beendet das Programm.
* **Grenzen von `ld`:** 800 Vorsaetze, 400 Funktionen je Objekt, `NSYM` 1 103 (fuer `hack` vermutlich zu klein); `ld` selbst belegt 57 462 B.
* **Kernel (M4b, `em1024.md` §16):** Grundtext und Overlays sind ein geteiltes Textstueck.  `sc #80H` laeuft seit M4e ueber `_ovfast` in `mapinit.s` (§17), nur Ablehnung und Einzelschritt ueber `trap.c`; ungueltige Nummer oder Programm ohne Overlays ergibt `SIGSEGV`.  Die Nummer
  steht in `u_curov`, je Signalebene in Wort 0 des Signalrahmens.
* *Gemessen* (`tests/test_plus_overlay_ld.py`, 27 Tests, Z8000-Kern auf dem Host mit nachgebildetem Kernelteil): Programm mit ueber 64 KB Text, Signal an rund 12 700 Befehlsstellen je Betriebsart
  ohne Abweichung, Gegenproben rot.  Auf dem echten Kernel seit M4b.

## 8. Arbeitspakete

| AP | Inhalt | Abnahme |
|---|---|---|
| **K0** | `mapinit` traegt (D, Segment 0) 1:1 mit V und W ein, alle 16 Seiten.  Wirkungslos mit dem alten SEGSEL, noetig fuer den neuen; **deshalb zuerst und vor M0 auf `main`** | Test ueber die Tabelleneintraege; kregress Stufe 1 und 2 mit `--referenz em1024` |
| **M0** | **Anderer Agent:** SEGSEL, Laufzeitsimulation und -optimierung, GAL-Tests, EMTEST, Emulator, Netzmodell | `segsel_systemdaten.md` Abschnitt 8; danach kregress Stufe 1 fuer beide Kernel auf dem neuen Emulator |
| **F1** | `E810`: `ld -n`, Annahme im **EM256- und EM1024-Kernel** (dort zunaechst als gewoehnliches Programm, noch nicht geteilt), `adb`, `size`, `nm`, `strip`, `file`.  Dazu lehnen beide Kernel `E811`/`E831` bis M3/M4 (EM256: dauerhaft) mit `ENOMEM` ab statt `ENOEXEC`, wie V7 `estabur` auf einer PDP-11 ohne getrennte Raeume: die Shell meldet dann `too big`, statt die Datei als Skript zu lesen (`exp_ldi`).  Haengt nicht an M0 | `E811` -> Meldung `too big` von der Shell; dasselbe `E810`-Programm laeuft auf beiden Kerneln; Gegenprobe alter Kernel `ENOEXEC`; kregress Stufe 2 fuer beide, Bau mit `--diskette` bytegleich zum Plattenbau |
| **M1** | Benutzer fest in Segment 1, u-Seite eingeblendet, `resume`/`sureg` neu, Slots weg.  Weiter 64 KB je Prozess | kregress Stufe 2; Prozesswechsel und L4 gemessen; EM256-Kernel bytegleich zum Stand nach F1 |
| **M2** | Drei Stuecke, `estabur`, `expand`, `sbreak`, `grow` mit Warnzone, Swap, `newproc`, `physio`, `core`; `ps`/`pstat` | neue Gasttests: Zugriff in die Luecke -> `SIGSEGV`, Rekursion laesst den Stapel wachsen, Roh-E/A ueber die Segmentgrenze, > 30 Prozesse im Kern; Gegenproben rot; Messmatrix wie Plan 61 T7 |
| **M3** | `text.c` (geteilter Text fuer `E810` und `E811`), `E811` im `exec`, Durchsicht `libc`/`libm`, `ptrace`, `adb` fuer getrennte Raeume | `-i`-Programm mit 47 KB Text und 51 KB Daten (`ldtest` liegt vor); zwei `sh` teilen Text; Schreiben in Text -> Signal; `yacc` MEDIUM |
| **M4** | Overlays: `ld`, `ovhndlr`, `longjmp`, Kernel.  Dabei `sigret` haerten: es uebernimmt das FCW ungeprueft vom Benutzerstapel, auch mit gesetztem Systembit (Befund aus M1, *gelesen*, schon im Bestand) | Testprogramm > 64 KB Text; Funktionszeiger, Rekursion, `longjmp` und Signale ueber Overlays; Auslagern waehrend des Laufs |
| **M5** | Anwendung: `ex`/`vi`, dann `hack`, `csh`, `tcsh`; Groessenprobe NetHack 2.3e und `pi` (Lizenz je Paket) | Bedientest im Gast; Groessen dokumentiert |
| **M6** | Textvorrat im Speicher, weitere Kontexte: nur nach Messung | Messwerte |
| **M7** | Auslieferung nach §5.1 bis §5.3: `E810`-Programme des Grundsystems, Datentraeger der EM1024-Ergaenzungen, Pruefung der Koepfe je Datentraeger, Doku, kregress Stufe 3 | wie Plan 61 T8 |

**Umplanung 2026-12-25 (Rueckmeldung des Projektinhabers): M2 war zu gross geschnitten.**  Drei Speicherstuecke, Swap, Verhalten bei vollem Swap, neue Testprogramme und die volle
Abnahme lagen in einem Paket ohne Zwischencommit; der Agent lief gut 8 Stunden.  Ab jetzt:

* **M2a** Kernel: Commit und Merge, sobald kregress Stufe 2, Bilanztest und Hosttests gruen sind.  Keine weiteren Laeufe davor.
* **M2b** Lasttests, uebrige EM1024-Testdateien, Messmatrix, Durchsicht der Uebersetzerkette: **einmal zusammen mit M3** auf dessen Kernel, der den von M2 ersetzt.
* **M3** ebenso: M3a Kernel mit Einzeltests und Stufe 2, M3b gemeinsame Abnahme (mit M2b).
* **M4** geteilt: M4a `sigret` haerten, M4b Overlay-Umschaltung mit kleinem Testprogramm, M4c Signale/`fork`/Swap mit Overlays, M4d Bedientests `vi`, `hack`, `csh`.
  Nachtrag 2026-12-26: der C-Weg braucht je Umschaltung 3,7 ms (*gemessen*; §7 nahm 50 us an), ein Overlayaufruf rund 7,6 ms.  Deshalb **M4e** Schnellweg in `low.s` mit vorberechneten
  Tabellenworten, Reihenfolge M4b, M4e, M4c, M4d.
* Regeln: Commit je Teilpaket; ein Teilpaket, das nach rund 2 Stunden nicht gruen ist, wird neu geschnitten; hoechstens 4 schwere Laeufe gleichzeitig ueber alle Pakete.

Reihenfolge: K0 -> M0 -> M1 -> M2 -> M3 -> M4 -> M5 -> M6 -> M7; F1 jederzeit vor M3, sinnvoll waehrend M0 laeuft.  Ein Commit je AP.
Nach M2 ist Z1 fuer **alle vorhandenen Programme** erreicht, nach M3 Z2 und Z3.  Jedes Paket ist fuer sich auslieferbar.

## 9. Risiken

* **Alle Kerneldaten laufen durch den Mapper:** ein falscher Eintrag trifft den Kernel selbst.  Deshalb K0, M0 und M1 ohne sonstige Aenderung.
* **`SEGT` mitten in `LDIR`** (Warnzone bei `copyout`): im Emulator modelliert, der Befehl laeuft nach dem `iret` weiter (*gelesen*, `test_z8000.cpp` `Z8000Segt`).  Auf echter Hardware unbewiesen, die Karte ist nicht gebaut.
* **Verborgene Programmfehler** werden sichtbar (§4.1); alle Programme der Disketten einmal unter M2 laufen lassen.
  *Gemessen* in M2: das originale `/usr/lib/c2` liest in `retopt()` ueber einen Nullzeiger und stirbt mit `SIGSEGV`, `cc -O` geht damit nicht; die plus-`c2` prueft den Zeiger
  schon (Plan 53 F2).  Die EM1024-Datentraeger brauchen also die plus-Fassungen von `c2` und `sh`; M2 liefert die Liste fuer die uebrige Uebersetzerkette.
* **Swap** bleibt klein (Diskette 244 Bloecke, Platte 2 048 = 1 MB): mehr Prozesse im Kern entlasten ihn, ersetzen ihn aber nicht.
* **Zwei Kernel laufen weiter auseinander:** neuer Speichercode nur unter `-DEM1024`; nach F1 dient der dann festgelegte EM256-Kernel als neuer Waechterstand fuer die Bytegleichheit (statt `plus-p6`).
* **Kernelgroesse:** *Annahme* 3 bis 4 KB mehr Text.  Platz ist da: 28 KB in Segment 15, 15 KB frei gewordene Slots; Reserve bei jedem Bau pruefen.

## 10. Entscheidungen

1. **Projektinhaber 2026-12-24:** SEGSEL darf geaendert werden; Umsetzung samt Laufzeitsimulation durch einen anderen Agenten nach `segsel_systemdaten.md`.
2. **Projektinhaber 2026-12-24:** `E810` als gemeinsames Format fuer beide Karten wird umgesetzt, der EM256-Kernel darf sich dafuer aendern.
3. **Projektinhaber 2026-12-24:** NetHack war ein Beispiel fuer viele Overlays; bis 2.3e moegliches Ziel.
4. **Projektinhaber 2026-12-25:** keine automatische Kernelwahl, der Kernel wird weiter in `M8KCFG` eingestellt.  Eine Hilfe dafuer in `M8KCFG` ist denkbar, aber zurueckgestellt.
5. **Projektinhaber 2026-12-25:** Programme fuer die EM1024 (`E811`, `E831`) lehnt der EM256-Kernel mit `too big` ab (`ENOMEM`).
6. **Projektinhaber 2026-12-25:** ein Grundsystem (`E807`/`E810`) fuer beide Karten, `E811`/`E831` nur auf eigenen Ergaenzungen fuer die EM1024 (§5.1).
7. **Vorgeschlagen, kein Einwand:** drei Stuecke wie 2.11BSD (§4), Overlays mit Nebenstapel ohne Compileraenderung (§7).

## 11. Stand

| AP | Stand | Datum | Commit |
|---|---|---|---|
| K0 | erledigt: (D, Segment 0) 1:1 eingetragen, Kernel laeuft mit altem **und** neuem SEGSEL-Verhalten (`em1024.md` §11).  Gegenprobe: der Kernel aus Plan 61 laeuft mit dem neuen nicht an | 2026-12-25 | siehe git log |
| M0 | umgesetzt, seit 2026-12-25 auf `main` beider Projekte; Ergebnis: `em1024mmu/doc/segsel_systemdaten.md` 9 | 2026-12-24 | |
| F1 | erledigt.  **Teil 1** (2026-12-25): `ld -n` (`mutos-plus/userspace/ld`), `E810` in beiden Kerneln, `too big` fuer `E811`/`E831`.  Kernel `plus-p7` (sha256 `fe216f6c4b27...`) und `plus-p7-em1024` (`b760f73c26ba...`), je +24 B; Bau Platte = Diskette, kregress Stufe 2 je 64 Tests, 0 Abweichungen; `tests/test_plus_e810.py`, kregress-Test `exec`.  `_etext` bleibt ungerundet, `-i` geht vor `-n`, `-r` schaltet `-n` ab.  Nicht gelaufen: Stufe 3, Fixpunkt.  **Teil 2 erledigt:** `nm`, `size`, `strip`, `adb`, `nlist`, `ranlib`, `vmake`, `file` kennen `E810`, `E811`, `E831` (`tests/test_plus_aout.py`, beide Kernel); `adb` zeigt bei `E831` nur den Grundtext (Rest M4); `mkfs` bleibt bei `E807` (Bootprogramm hoechstens 512 B); `file` nennt `E807` weiter `data`.  Der Haenger der plus-`sh` mit `cc -O` ist behoben (Zeile sh) | | |
| Tests | Sicherheitsnetz fuer M1 bis M3: kregress `umem` (Stufe 1) und Job `mm` (Stufe 2), `kregress.md` §16.  Stufe 1 beider Kernel auf dem Emulator nach M0 ohne Abweichung, damit ist M0 abgenommen | 2026-12-25 | siehe git log |
| sh | erledigt: kein Zugriff mehr hinter den Break (`abweichungen.md` 68 sh), 6 Tests gruen auf `plus-p7` und `plus-m1-em1024`; `E807` 18 738 B, `E810` 22 062 B.  **Folgen fuer M7:** die Original-`/bin/sh` duerfte unter M2 bei langen Zeilen scheitern (*Annahme*), die EM1024-Datentraeger brauchen diese Fassung.  Als `E810` hat die Shell 3,3 KB weniger Heap; eine Parameterersetzung mit 5 120 Zeichen gibt dort `no space`, als `E807` nicht.  Nach M2 `test_plus_shell.py` auf dem neuen Kernel wiederholen | 2026-12-25 | siehe git log |
| M1 | erledigt (`em1024.md` §12): u-Seite eingeblendet statt kopiert, Benutzer fest in Segment 1.  Prozesswechsel 11 344 -> 1 296 Takte, L4 120,8 -> 106,6 s; kregress Stufe 2 73 Tests, 0 Abweichungen; EM256 bytegleich `plus-p7`.  Nicht gelaufen: Stufe 3 | 2026-12-25 | siehe git log |
| M2a | erledigt (`em1024.md` §13): Kernel `plus-m2-em1024` (`3a0bec393ac2...`, 40 960 B), Stufe 2 73 Tests, 0 Abweichungen, Bilanztest gruen, EM256 bytegleich `plus-p7` | 2026-12-26 | siehe git log |
| M2b | erledigt (`em1024.md` §18): Verklemmung bei `exec` und vollem Swap belegt und behoben, Zufallsspeicher in Ordnung | 2026-12-26 | siehe git log |
| M2c | erledigt (`em1024.md` §19): die Stapelwarnung wartet einmal statt bei jeder Wiederholung, kein `panic` in `exece`, `fork`-Test geklaert | 2026-12-26 | siehe git log |
| M4 | Binder und Laufzeit erledigt (2026-12-25, §7.1) | | |
| M4b | erledigt (`em1024.md` §16): Kernel `plus-m4b-em1024` (`6e1998b7758f...`, 45 568 B, Reserve 3 166 B); Umschaltung 3,7 ms, Schnellweg M4e folgt | 2026-12-26 | siehe git log |
| M4e | erledigt (`em1024.md` §17): Kernel `plus-m4e-em1024` (`c0ae67abfa0f...`, 46 080 B, Reserve 2 836 B), Wechsel 89 us statt 3,7 ms | 2026-12-26 | siehe git log |
| M4c | erledigt (`em1024.md` §20): Opferwahl bei grossem Text, `longjmp` in `ovl.o`; gemeinsamer Kernel mit M2b und M2c `plus-m4c-em1024` (`0ae4b65c3d16...`) | 2026-12-26 | siehe git log |
| M4c2 | erledigt (`em1024.md` §20): `fork` und `exec` aus Overlays, `ptrace`, `core`; kein Kernelfehler | 2026-12-26 | siehe git log |
| M4d | erledigt (§12.1): `vi`, `csh` und `hack` auf `plus-m4e` bedient, kein Kernelfehler; `test_plus_{vi,csh,hack}` gruen mit im Gast gebauten Programmen | 2026-12-26 | siehe git log |
| M5 | **Teil 1 erledigt** (2026-12-25): `ex`/`vi` 3.7, `termlib` und `hack` 1.0.3 aus 2.11BSD in `mutos-plus/userspace/em1024/`, im Gast gebaut mit `tools/userspace/ovbau.py`.  Zuerst in einem Host-Laeufer mit nachgebildeten Systemaufrufen bedient, auf dem Kernel seit M4d (§12.1).  Einzelheiten §12.  **Teil 2 erledigt:** Korrekturen in `ex`, `hack` um 21 KB Daten entlastet; Endstand von `ex` am 2026-12-26 im Gast gebaut (96 406 B, sha256 `b517c01323ca...`).  `csh` (2.11BSD) portiert und im Host-Laeufer bedient (Text: Wurzel 24 576, Overlays 20 480 und 16 384; Daten 12,2 KB), im Gast gebaut (§12); `sh.parse` und `sh.set` ohne `-O` (`c2` uebersetzt sie falsch).  `hack` mit umgangenem `c1`-Fehler im Gast neu gebaut (§12) | | siehe git log |
| M3a | erledigt (`em1024.md` §15), Kernel mit M4a zusammen `plus-m3m4a-em1024` (`32e30740e926...`): Stufe 2 73 Tests, 0 Abweichungen, voller Swap mit exakter Bilanz und Gegenprobe | 2026-12-26 | siehe git log |
| M3b | Messungen (`em1024.md` §21), Diskettenbau beider Kernel bytegleich, aeltere Gasttests nachgezogen; Gegenprobe `f9` in M7c erzwungen (§24) | 2026-12-26 | siehe git log |
| M4a | erledigt (`em1024.md` §14): `sigret` und `ptrace` gehaertet, mit M3a zusammengefuehrt | 2026-12-26 | siehe git log |
| M7b | erledigt (`em1024.md` §22): Disketten `m1erg1`..`m1erg3` (seit M7c auch `m1erg4`) mit `ex`/`vi`, `csh` und `hack`, Platte mit `--ergaenzungen`, plus-`sh` und plus-`c2` auf EM1024-Datentraegern, Kopfpruefung aller Datentraeger | 2026-12-26 | siehe git log |
| M7a | erledigt (`em1024.md` §23): neun Grundprogramme als `E810`, `ld` bleibt `E807` | 2026-12-26 | siehe git log |
| M6 | **entfaellt** nach Messung (`em1024.md` §23) | 2026-12-26 | |
| M7c | erledigt (`em1024.md` §24, `kregress.md` §17): `E810`-Programme ausgeliefert, Warten beim Wachsen behoben, Stufe 3 beider Kernel; Kernel `plus-m7-em1024` (`36a738525801...`) | 2026-12-26 | siehe git log |

## 12. M5: Portierungen (2026-12-25)

| Programm | Grundtext | Overlays (je auf 4 KB) | Daten + BSS | Datei | Bauzeit im Gast |
|---|---|---|---|---|---|
| `ex`/`vi` mit `termlib` | 24 576 | 32 768, 28 672 | 25 260 | 96 406 | 6 606 s (allein), 5,7 h unter Volllast |
| `hack`, Meldungen in Datei `strings` (Teil 2) | 36 864 | 28 672, 24 576, 24 576, 20 480, 24 576 | **36 884** (vorher 58 160) | 183 362 (Neubau 2026-12-26 mit umgangenem `c1`-Fehler, sha256 `38acfc016f62...`) | 5 900 bis 10 800 s |
| `csh` (sha256 `19a0f35834a6...`, codegleich mit dem Host-Bau) | 24 576 | 20 480, 20 480, 16 384 | 12 214 | 68 264 | rund 1,8 h unter Last |

* **`hack`:** die Meldungen (21 388 B) liegen in der Datei `strings` im Spielverzeichnis und muessen mit installiert werden (`tools/userspace/xstr.py`, `hack/xs.c`, Schluessel `xstr` in `ovbau.json`).
* **Fehler im MUTOS-`c1`** (*gemessen* im Host-Laeufer): mit `register int c` rechnet `c *= f()` als `f() * f()`, `c /= f()` gibt 0.  `+=`, `c = c * f()` und Variablen ohne `register` sind richtig.
  In `ex` umgangen (`ex_voper.c`: `d3w` loeschte 9 Woerter).  Die plus-`c1` hat den Fehler noch; eigenes Paket, betrifft auch andere Programme moeglicherweise.
* **Korrekturen in `ex`:** `\1`..`\9` in `:s` (Test auf negatives `char`), alle Fehlermeldungen erschienen als `ERROR`, Abbruch mit `Out of memory` statt Endlosschleife beim Undo eines Makros.
* **`csh`:** die 2.11BSD-Fassung wird portiert.  Ihre Dateien verweisen nur auf das Berkeley-Lizenzabkommen, ohne Freigabetext (den tragen erst Net/2 und 4.4BSD);
  **Entscheidung des Projektinhabers 2026-12-25: sie gilt als BSD-lizenziert und darf in den Baum.**
* `ex`: eigene Aufteilung (Overlay 1 Bildschirmteil, 2 Kommandoteil), die des 2.11BSD-Makefiles gibt `text overflow`.  `hack`: Aufteilung wie 2.11BSD.
* **`char` ist im MUTOS-`cc` vorzeichenlos;** `hack` lief deshalb in `mklev` endlos (`schar` ist jetzt `short`).
* **Seitenpause:** der Terminaltreiber haelt die Ausgabe nach 24 Zeilen oder `^L` bis zum naechsten Tastendruck an.  Vollbildprogramme schalten das mit `sg_length = 0` (`TIOCSETA`) ab;
  Gastskripte duerfen nicht mehr als eine Seite auf die Konsole schreiben.
* Konsole (CP/A-BIOS, 80x24): `^A` Home, `^H` links, `^Z` hoch, `^U` rechts, `^T` Rest des Schirms loeschen, `^V` Rest der Zeile, `ESC Zeile Spalte` (binaer ab 0); kein Zeileneinfuegen.
* **Uebersetzer:** `cpp` und `c0` brauchen groessere Tabellen, `ovbau.py` baut sie dafuer voruebergehend.  `ex_io`, `hack.mhitu`, `hack.shk`, `hack.o_init` werden ohne `-O` uebersetzt,
  weil `c2` dort nicht fertig wird oder `out of space` meldet.

### 12.1 M4d: Bedienung im Gast (2026-12-26, Kernel `plus-m4e-em1024`)

* **Konsole:** sie meldet Geschwindigkeit 0; `ex` behandelt das als schnell (sonst nur 8 Zeilen Fenster).  Vollbildprogramme setzen neben `sg_length` auch `sg_width` auf 0: der Treiber
  zaehlt die Zeichen der Cursoradressierung mit und fuegt sonst nach 80 Zeichen einen Zeilenumbruch ein.
* **`termlib`:** wer `tgoto` benutzt, muss deren `UP` und `BC` setzen.  `hack` hatte eigene `static` daneben, die Zeilen 0, 4 und 10 wurden falsch adressiert.
* **Vorab getippte Zeichen gehen verloren,** wenn ein Programm das Terminal umstellt (`TIOCSETA`/`TIOCSETP` verwerfen die Eingabe), bei `vi` also beim Ein- und Austritt aus dem visuellen Modus.
  Gastskripte warten deshalb, bis der Schirm aufgebaut ist.  In `screen`/`gscreen` erscheint die Cursorstelle als `.`.
* **Einschraenkungen:** ohne Zeileneinfuegen und -loeschen der Konsole zeigt `vi` geloeschte Zeilen als `@`; die BIOS-Uhr ueberschreibt die letzten 8 Spalten der ersten Zeile.
  *Vermutet, nicht geprueft:* wird `vi` oder `hack` abgeschossen, bleiben Seitenpause und Zeilenumbruch aus.
* **`ovbau.py`, Objektcache:** Objekte frueherer Laeufe werden wiederverwendet (`$MUTOS_OVCACHE`, sonst `mutos-plus/arbeit/em1024/objcache`).  Schluessel ist die Pruefsumme von Quelle, Kopfdateien,
  Uebersetzungsskript und Werkzeugen.  Hosttest `tests/test_plus_ovbau.py`.  *Gemessen:* `hack` ganz aus dem Cache in 8 min statt rund 95 min, Datei gleich.
* **Im Gast gebaut** (2026-12-26): `ex` 96 406 B, sha256 `92fc97b43930...`; `hack` 183 362 B, sha256 `d1ab03a062e3...`.  Mit der `ovl.o` aus M4c (`longjmp`) neu gebunden und wieder gruen bedient: `ex` `5c1db21f7d1c...`, `hack` `3071d17f0ca4...`, `csh` `4a4c70f41992...`.

Bedienzeiten (*gemessen* in Gastsekunden bei 2,4576 MHz, Host-gebaute Programme; `vi` noch mit eingeschaltetem Zeilenumbruch; `csh` nicht gemessen):

| Vorgang | Zeit |
|---|---|
| `vi`: Start mit 1500 Zeilen | 5,3 s |
| Seite blaettern | 0,9 bis 1,5 s |
| `G` bei 150 / 1500 Zeilen | 0,5 / 3,7 s |
| Suche bis Zeile 77 / 1400 | 1,3 / 9,2 s |
| `:1,$s` ueber 1500 Zeilen | 13,5 s |
| `:w` bei 150 / 1500 Zeilen | 0,5 / rund 8 s |
| `:!echo` | 2,0 s |
| `hack`: Charakterwahl bis Karte | 1,2 s |
| `hack`: ein Zug | unter 0,4 s |

**Groessenproben** (Host):

| Programm | Ergebnis | Lizenz |
|---|---|---|
| `csh` (2.11BSD) | Text 51,4 KB + rund 4,5 KB (`sh.o`, *geschaetzt*) ohne libc, Daten 6 KB: machbar.  Jobsteuerung, `sigvec`, `wait3`, `vfork`, `getrusage`, `opendir` fehlen | BSD (Entscheidung des Projektinhabers, siehe oben) |
| `tcsh` 6.00 | *grob geschaetzt* 200 KB Text, 25 KB Daten; nur 5 von 48 Dateien uebersetzt | 4-Klausel-BSD |
| `pi` | *hochgerechnet* 40 KB Text, 15 KB Daten; `px` ist PDP-11-Assembler und waere neu zu schreiben | wie `ex` |
| NetHack 2.3e | *hochgerechnet* 155 KB Text, 84 KB Daten: **passt nicht** in 64 KB Daten | unklar, wird nicht aufgenommen |
