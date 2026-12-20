# Plan 62: Optimierter Bau des Kernels -- Groesse und Geschwindigkeit (`mutos-plus`)

Stand 2026-12-11.  Gilt nur im Branch `mutos-plus` (Regeln Plan 47 §2).  Auftrag des Projektinhabers 2026-12-11: die auf `main` entstandene Moeglichkeit,
Module mit verschiedenen c2-Optimierern zu bauen (c2x-Varianten, `xcc`, Buchstaben je Modul), fuer einen **eigens optimierten Kernelbau** nutzen.
Ziele: (1) **Platz in Segment 0 sparen** -- Code, initialisierte Daten, BSS; (2) **oft ausgefuehrte Pfade schneller** machen; (3) Kernelquelle und Optimierer
aufeinander abstimmen.  Nur Planung; Umsetzung spaeter je AP durch einen Sonnet-5.5-Agenten, fuer Compilerregeln und Ursachensuche Opus.
Aussagen sind *gemessen* (mit Fundstelle), *abgeleitet* oder *Annahme*.

## 1. Rahmen

* `main` bleibt unberuehrt: bytegleiche Rekonstruktion von Kernel **und** Werkzeugkette.  Hier ist Bytegleichheit kein Ziel; Massstab ist die **Funktion**
  (Regression Plan 60) und der **Selbstbau im Gast** (Plan 47 Ziel 1): der optimierende Compiler wird selbst im Gast aus eingecheckter Quelle gebaut, liegt
  auf der Baudiskette, und der Kernel erreicht weiter den Fixpunkt.
* **Verhaeltnis zu Plan 53** (Neufassung 2026-12-11, bewusster Einsatz der Optimierer): beide Plaene teilen **Profile** (`o` Standard, `s` Groesse,
  `p` Geschwindigkeit, `n` ohne `-O`; Plan 53 §3) und **einen Optimierer** (c2x-Variante mit Fehlerbehebungen F1/F2/F6 aus Plan 53 B1 und den Regelgruppen
  Groesse/Geschwindigkeit, Plan 53 §4).  Dieser Plan entwickelt die Regeln am Kernel; Plan 53 B5 setzt sie im Userspace begruendet ein.
* **Werkzeuge von `main` nicht umschreiben** (Plan 47 §2.2): neue Regeln in eigenen Dateien als eigene c2x-Variante (Muster `c2x_as/c27.c`, Variante `c2xas`),
  auf `main`-Dateien nur ein `#ifdef`-Haken und ein Eintrag in `VARIANTEN` (`tools/userspace/c2gegen.py`).

## 2. Ausgangslage (Stand 2026-12-11)

* **Platz** (`mutos-plus/doc/speicher_seg0.md`): Text+Daten 36 824 B (darin `fdpad` 184 B), BSS 16 780 B, Reserve bis zur Grenze D266 nur 442 B;
  nach Plan 61 M0b (feste Objekte unter EB80) ~5,1 KB.  Absehbarer Bedarf der Plaene 50/51/61: 1-2 KB.
* **Bau heute** (`mutos-plus/kernel/asm/Makefile`): jedes Modul mit dem ausgelieferten `cc -O` im Gast (`slp.c` u. a. mit `-DPLUSCFG`); keine c2x-Buchstaben.
* **Werkzeuge** (gemessen auf `main`, Plan 52, `doc/werkzeugkette/hostc2.md`): `cc c0 c1 c2 as ld` aus rekonstruierter Quelle **bytegleich**, also aenderbar;
  c2x mit Regelgruppen hinter Schaltern und Laufzeitbuchstaben (`-x...`), Varianten in `c2gegen.VARIANTEN`, `xcc` gibt Buchstaben **je Modul** weiter
  (`uspace.xcc_je_modul`); `hostc2.py` laesst c2 nativ in Millisekunden laufen (Regelentwicklung ohne Gastlauf); Kernel mit `c2xk` 230/230 bytegleich (W10ap).
* **Laufzeitprofil:** der Emulator zaehlt jeden ausgefuehrten U8001-Befehl je Adresse (`k1520dbg` `cpu u8000; cover on|report`, `tools/kernel/lauf.py`,
  Ergebnisse `mutos8000/kernel/abdeckung/`).  Damit sind heisse Pfade **messbar** statt vermutet.
* **Erste Zahlen aus der Referenzdisassemblierung** (`mutos8000/kernel/asm/ref/*.s`, Originalkernel, *gemessen* mit `rg`): 1456 `jr`, 493 `jp`, davon 223 `jp cret`,
  58 `jp eq`, 54 `jp ne`, 13 `jp @r`; 226 `call csv`.  c2 behandelt **jeden Vorwaertssprung als zu weit** (`toofar`, `mutos-plus/userspace/c2/c21.c:589`): ein Teil der
  bedingten `jp` (4 B) koennte `jr` (2 B) sein.  Wie viele im Bereich liegen: O0.
* **Bekannte Fehler im c2** (`doc/system/bekannte_fehler.md` F1, F2, F6): latente Fehler, die bei geaenderter Eingabe wirken koennen -- jede neue Regel erhoeht
  dieses Risiko.

## 3. Hebel (nach Nutzen/Risiko geordnet; Groessen *Annahme*, O0 misst)

### 3.1 Kernelquelle (sicherster Hebel, unabhaengig vom Compiler)
* **Tote Stummel und ihre Aufrufe:** 11 leere Funktionen (`sureg`, `expand`, 8 in `text.c`, `kstub`) und 2 minimale mit ~20 Aufrufstellen (`doc/herkunft/speicher.md` §4).
  Unter `-DPLUSCFG` Aufrufe streichen, Funktionen entfernen.
* **Doppelter Code:** z. B. die zweimal vorhandene u-Kopie in `newproc`; gemeinsame Hilfsfunktionen.
* **Texte:** `panic`/`printf`-Texte (`mutos8000/kernel/abdeckung/textpool.txt`) kuerzen oder teilen.
* **Daten:** Felder mit Statistik- oder Fuellzweck (`fdpad`; `bufcount[NBUF]` long, `conlog` 128 B -- bleibt nach Entscheidung 2026-12-18, nur vorgemerkt, `seg0_studie.md` Teil A Nr. 8; `cf_a464` 180 B -- Zweck pruefen), Ausrichtungsluecken in
  `bss.s`, Strukturen mit zu breiten Feldern (`char` statt `int`, wo der Wertebereich es zulaesst).  **Achtung:** `ps`/`pstat`/`uname` lesen Strukturen ueber
  `/dev/kmem` -- jede Layoutaenderung zieht diese Programme nach.
* **Abstimmung auf den Optimierer:** Quellformen, die c1/c2 besser uebersetzen (Registervariablen, Zeiger statt Index, gemeinsame Ausdruecke), gezielt an den
  groessten und den heissesten Funktionen.

### 3.2 c2-Regeln fuer Groesse (Variante `c2xkopt`, Buchstabengruppe "Groesse")
Kandidaten (je mit Zaehlung im Kernelkorpus vor der Umsetzung): Vorwaerts-`jp cc` -> `jr cc` wenn im Bereich (Laengen kennt c2, `ilen`); Sprung auf Sprung;
gemeinsame Funktionsenden (`jp cret`-Folgen, Kreuzspruenge); kurze Befehlsformen (`ldk`, `inc`/`dec`, `clr`); doppelte Lade-/Speicherbefehle; tote Befehle
hinter unbedingten Spruengen.  Jede Regel: Begruendung der Gleichwertigkeit (Flags!), Host-Test gegen den Kernelkorpus, Gastbau.

### 3.3 Geschwindigkeit der heissen Pfade
Erst messen (O1), dann gezielt.  *Erwartete* Kandidaten: Trapeintritt/-ruecksprung, `clock`, `resume` (kopiert je Prozesswechsel 2 KB), `copyin`/`copyout`/`iomove`/
`bcopy`, `getblk` (lineare Suche), `sleep`/`wakeup`, tty-Eingang.  Mittel: handoptimierter Assembler (Blockbefehle, Schleifen entrollen), C-Umbau, c2-Buchstaben
"Geschwindigkeit" **nur fuer diese Module** (z. B. kein `csv`/`cret` in heissen Blattfunktionen: eigener Prolog statt `call csv`, groesser aber schneller).
Granularitaet: c2 arbeitet je Datei -- heisse Funktionen werden dazu in **eigene Quelldateien** gelegt (`mutos-plus/kernel/asm/heiss*.c`), der Rest bekommt die Groessenstufe.

### 3.4 Codeerzeuger c0/c1 (groesster Aufwand, optional)
Aufrufsequenz (Argumente, `inc SP,#n` nach jedem Aufruf), Registerzuteilung, Hilfsaufrufe fuer `long`.  Nur, wenn O0 zeigt, dass ein Muster viele Bytes kostet,
das c2 nicht erreicht.  Teuer: c1-Bau im Gast ~13 Min., Selbstbau der Werkzeugkette (Plan 52 W9) muss gruen bleiben.

## 4. Werkzeugkette fuer den Kernel

* **Profile:** `s` (Groesse, Vorgabe fuer alle Kernelmodule) und `p` (Geschwindigkeit, nur heisse Module).  Ein Profil = Satz c2x-Buchstaben;
  Zuordnung je Modul im `mutos-plus/kernel/asm/Makefile` (Aufruf `xcc` mit Buchstaben).  Ohne Buchstaben verhaelt sich c2x wie der ausgelieferte c2 (gemessen 65/65, `hostc2.md`):
  jeder Schritt ist einzeln abschaltbar.
* **Quelle:** `mutos-plus/userspace/c2/c2x_kopt/` (neue Regelmodule) + Haken in `c20.c`/`c21.c` unter `C2X_KOPT`; Variante `c2xkopt` = `C2X` + `C2X_KOPT` + Fehlerbehebungen F1/F2/F6.
* **Bau im Gast:** `c2xkopt` und `xcc` werden im Gast gebaut und liegen auf der Quelldiskette des Kernelbaus (Platz pruefen: Diskette 1 ist bei ~207 KB, `gastbau.md`);
  `gastbau.py` bekommt den Profilschalter; Fixpunkt (K1 baut K2, K1 == K2) bleibt Abnahme.
* **Nachweis je Regel:** (1) Host: Kernelkorpus (c1-Ausgabe aller Kernelmodule, einmal im Gast erzeugt, eingecheckt wie `tests/data/hostc2/korpus.tar.gz`) mit und
  ohne Buchstaben; Zahl der Anwendungen und Bytes; (2) Gast: Kernel bauen, Plan 60 Stufe 1+2; (3) je Profilstand Stufe 3 (LAGE, Fixpunkt).
* **Messung:** Groesse aus dem `lk`-Kopf und je Funktion (`fnvergleich.py sizes`); Geschwindigkeit mit den Lastprofilen aus Plan 61 M1 (`tools/plus/messung.py`,
  Maschinenzeit) und den Befehlszaehlern von `cover`.

## 5. Arbeitspakete

| AP | Inhalt | Gastlauf | Abnahme |
|---|---|---|---|
| **O0** | **Groessenbestand (keine Aenderung):** Text/Daten/BSS je Modul und Funktion des Plus-Kernels; Texte; Ausrichtungsluecken; Felder mit unklarem Zweck (`bufcount`, `conlog`, `cf_a464` ...); Kernelkorpus (c1-Ausgabe aller Module) erzeugen und einchecken; jeden Kandidaten aus §3.1/§3.2 **zaehlen** (z. B. Vorwaerts-`jp cc` im `jr`-Bereich) und in Bytes schaetzen. | ja, ein Lauf | `mutos-plus/doc/kopt.md` §1: Rangliste der Kandidaten mit Bytes; Entscheidungsvorlage, ob §3.4 noetig ist |
| **O1** | **Laufzeitprofil:** `cover` ueber die Lastprofile (Plan 61 M1; bis dahin Plan 60 Stufe 1 + Kernel-Selbstbau als Last); Befehle je Funktion, Rangliste der 20 heissesten Funktionen, Anteil an allen Befehlen; Aufrufhaeufigkeit von `csv`/`cret`. | ja | `kopt.md` §2: Rangliste mit Anteilen |
| **O2** | **Quelleinsparungen (§3.1)** unter `-DPLUSCFG`: Stummel und Aufrufe, doppelter Code, Texte, Datenfelder; `ps`/`pstat` nachziehen, falls Layouts sich aendern. | ja | Ersparnis gemessen (B); Plan 60 Stufe 1+2 gruen; Rundlauf ohne `-DPLUSCFG` bytegleich |
| **O3** | **Werkzeugkette:** Variante `c2xkopt` (zunaechst nur F1/F2/F6, keine neue Regel), `xcc` im Kernelbau, Profilschalter in `gastbau.py`, Kernelkorpus-Test auf dem Host. | ja | Kernel mit `c2xkopt` ohne Buchstaben == Kernel mit ausgeliefertem c2 (bytegleich, da keine Regel aktiv -- ausser wo F1/F2/F6 greifen: dann Unterschied erklaert); Fixpunkt |
| **O4** | **Groessenregeln (§3.2)**, eine Regel je Schritt, Reihenfolge nach O0-Rangliste; Profil `s` fuer alle Module. | ja, je Regel | je Regel: Host-Korpus mit Zahl/Bytes, Gastbau, Stufe 1+2 gruen; am Ende Stufe 3 (LAGE, Fixpunkt) |
| **O5** | **Daten und BSS:** Strukturen packen, Ausrichtung, Reihenfolge in `bss.s`; Kernelstapeltiefe gegenpruefen (`speicher_seg0.md` §3). | ja | Ersparnis gemessen; Stufe 1-3 gruen |
| **O6** | **Geschwindigkeit (§3.3):** heisse Funktionen in eigene Dateien, Profil `p`, Assembler/C-Umbau der Top-Kandidaten aus O1. | ja | Maschinenzeit der Lastprofile besser (Zahl je Profil), keine Groesse ueber dem Budget (§6); Stufe 1-3 gruen |
| **O7** | *(optional, Entscheidung nach O0)* **c0/c1** (§3.4). | ja | wie O4, zusaetzlich Selbstbau der Werkzeugkette (W9) gruen |
| **O8** | **Abschluss:** Werkzeuge auf der Baudiskette, Doku (`abweichungen.md`, `gastbau.md`, `speicher_seg0.md`, `kopt.md`), Regel fuer kuenftige Kernelaenderungen (Profil je neues Modul). | ja | Fixpunkt mit dem endgueltigen Profil; Schnelltests gruen |

Ein Commit je AP (bei O4 je Regel) mit Betreff `Plan 62 O<N>: ...`; kein Push.

## 6. Budget statt Selbstzweck

Ergebnis ist ein **Platzbudget**: jede Ersparnis wird in `speicher_seg0.md` gebucht, jede Geschwindigkeitsmassnahme darf hoechstens so viel Platz kosten,
wie vorher festgelegt (Vorschlag: Profil `p` zusammen <= 25 % der Ersparnis aus O2+O4+O5).  So bleiben Groesse und Geschwindigkeit gegeneinander abgewogen.

## 7. Zeitpunkt (Empfehlung)

Voraussetzungen: **Plan 60** (Regression Stufe 1+2, fuer O4/O5 auch Stufe 3 mit LAGE -- jede Groessenaenderung verschiebt die BSS, F8 hat gezeigt, wie empfindlich
das ist) und **Plan 53 B1** (F1/F2/F6 im c2 behoben).  Dann:
1. **O0 und O1 frueh**, direkt nach Plan 60: reine Messung, sie bestimmt den Nutzen und hilft Plan 61 bei der Platzplanung.
2. **O2-O5 (Groesse) nach Plan 61 M0b** und vor Plan 61 M3: M0b schafft den groben Platz durch Verschieben, O2-O5 den Rest durch Einsparung; der Kernelumbau von
   Plan 61 wird dann gleich mit dem Profil `s` gebaut.
3. **O6 (Geschwindigkeit) nach Plan 61 M7**: erst dann stehen die heissen Pfade (u-Segment, `resume`, Plattencache) und das Messwerkzeug aus Plan 61 M1.
4. O7 nur bei Bedarf; O8 zum Schluss.

Gesamtfolge damit: Plan 60 -> Plan 53 B1 -> Plan 62 O0/O1 -> Plan 61 M0..M1 -> Plan 62 O2..O5 -> Plan 61 M2..M10 -> Plan 62 O6..O8.
**Neu geordnet (Projektinhaber 2026-12-18):** nach Plan 62 O0..O4/O8 und Plan 65 L1..L6 folgen **Plan 50 (RTC) -> Plan 51 (GIDE) -> Plan 61 (EM1024, ab M1)**; Plan 62 O5..O7 nur bei Platzbedarf.

**Entscheidung des Projektinhabers (2026-12-16):** O2-O4 werden **vor** Plan 61 M1 gezogen (nach Plan 64 hat die Reserve in Segment 0 nur noch 3 210 B,
`mutos-plus/doc/speicher_seg0.md` §8).  Zugleich: pruefen, ob der Kernel unter CP/A `dev0` (Rohfloppy-Treiber) braucht, als Vorlage fuer eine Entscheidung; und eine
Studie, welche weiteren Einsparungen in Segment 0 **ohne funktionale Einschraenkung** moeglich sind (auch ausserhalb der c2-Regeln: Datenlage, Puffer, Texte).
O5 und O6 bleiben nach M1 bzw. M7.

**Entscheidung des Projektinhabers (2026-12-17):** `dev0`, der zweite Druckerplatz und `tty3` werden per `#ifdef` abgeschaltet (im Plus-Bau aus); umgesetzt in
Plan 65 L1 (`doc/plan/65_serielle_leitungen.md`).  Die Zaehlungen fuer O4 sind danach auf dem Kernel ohne `dev0` zu wiederholen.

**Entscheidung des Projektinhabers (2026-12-17):** alle c2-Regeln aus O4 werden umgesetzt, **soweit sie den Kernel nicht verlangsamen** (mehr Speicher schadet nicht).
Damit faellt A4 (gemeinsames `jp cret`, +6 Takte je Ruecksprung) weg; die Freigabe "nur im Profil `s`" vom 2026-12-12 ist dadurch ersetzt.
**Ergaenzt am selben Tag:** A4 wird doch umgesetzt, aber **nicht in den heissen Modulen** (`clock.c`, `trap.c`, `bio.c`, `slp.c`, `tty.c`, `tty2.c`; Laufzeitprofil
`mutos-plus/doc/kopt.md` §2): dort traegt der Ruecksprung die Laufzeit, in den uebrigen Modulen kostet er hoechstens einen Bruchteil von 0,7 % der Kernelzeit (*Schaetzung*
aus §2.4).  Zu belegen: Stellen und Bytes je Modul, Anteil der betroffenen Ruecksprungausfuehrungen im Profil.  Fuer jede Regel wird die
Taktzahl der betroffenen Stellen gezeigt (gleich oder kleiner).

## 8. Risiken

* **Compilerfehler sind schwer zu finden:** eine falsche Regel kann an einer seltenen Stelle wirken.  Gegenmittel: eine Regel je Schritt, Zahl der Anwendungen im
  Korpus, jede Anwendung im Kernel einzeln ansehbar (Host-Diff), Regression nach jedem Schritt; Regel abschaltbar (Buchstabe).
* **Lageempfindlichkeit (F8):** jede Ersparnis verschiebt Daten; Stufe 3 LAGE nach jeder Groessenstufe.
* **Konflikte mit `main`:** c2-Quellen werden auf `main` noch geaendert -> eigene Regeldateien, minimale Haken; nach jedem Merge von `main` Host-Korpus-Test.
* **Diskettenplatz** fuer `c2xkopt` und `xcc` auf der Baudiskette (Selbstbau): in O3 messen, sonst dritte Quelldiskette.
* **Selbstbau-Fixpunkt mit eigenem Compiler:** der Kernel haengt dann von `c2xkopt` ab; dessen Bau im Gast gehoert zum Fixpunkt (Plan 47 Ziel 1).

## 9. Entscheidungen des Projektinhabers (2026-12-12, nach `mutos-plus/doc/kopt_studie.md`)

1. Gemeinsame Funktionsenden (`jp cret` -> `jr`, +6 Takte): erlaubt, **nur im Profil `s`**.
2. Neue Regeln entstehen als **abschaltbare c2-Regel**, nicht in c1.
3. Der ganze Kernel wird **zuerst mit `s`** gebaut; `p` fuer heisse Module erst nach dem Laufzeitprofil (O1).
4. Argumentuebergabe in Registern ist **verworfen** (bricht alle Assemblerroutinen).

Folgen aus der Studie (korrigieren §2/§3):
* Der ausgelieferte c2 kuerzt Vorwaertsspruenge bereits; Restpotential `jp` -> `jr` im Plus-Kernel 88 Spruenge (176 B).  `ldk`/`test`/`clr`/`inc` sind schon genutzt.
* Reihenfolge der Regeln (O4): totes `inc r15` (vor Ruecksprung, nach `panic`) -> `jp` zu `jr` -> Bit-/Zeichentest (eine Lebendigkeitspruefung) -> gemeinsames `jp cret`;
  danach Blattfunktionen ohne Rahmen (Erweiterung von `retopt`, vorsichtig: im Zweifel Funktion unveraendert) und `calr` modulintern (vorher `as`-Probe);
  Zusammenlegen der Stapelbereinigung erst nach Messung des Kernelstapels.
* O0 umfasst zusaetzlich die Zaehlungen der Studie als wiederholbares Host-Werkzeug (Laengenmodell).

## 10. Stand

| AP | Stand | Datum | Commit |
|---|---|---|---|
| O0 | erledigt: Korpus `tests/data/hostc2/kernel_plus.tar.gz`, `tools/plus/kopt_zaehlen.py`, Ergebnis und Empfehlung `mutos-plus/doc/kopt.md` §1 (A1/A7 entfallen, neuer Posten `dev0` ohne `-O`, 330 B) | 2026-12-12 | 1d8b383 |
| O1 | erledigt: `tools/plus/kopt_profil.py` (echte Befehlszaehler aus `cover`, kein Abtasten), Lasten Stufe 1 + Kernel-Selbstbau, Rangliste und `csv`/`cret`-Haeufigkeit `mutos-plus/doc/kopt.md` §2; `resume` ist kein Hotspot, `_bcopy` 7-10 %, `csv`+`cret` 11-12 % der Kernelbefehle | 2026-12-15 | 026e4b6 |
| O2 | erledigt (Stufe 0/1/2 siehe `speicher_seg0.md` §9): `dev0` mit `-O` 330 B, Stummel + tote Textpfade + `overlay` 714 B, `newproc` 56 B, `lpsgtty` 116 B = **-1 216 B**, Text + Daten 37 472 B, Reserve **4 426 B**; Messung `mutos-plus/doc/kopt.md` §3 | 2026-12-16 | siehe `git log` (`Plan 62 O2`) |
| O3 | erledigt: Variante `c2xkopt` (Gast gebaut, 29 210 B), `tools/plus/kprofil.py`; Kernel `plus-kopt0` 37 466 B (-6 B gegen `plus-o2`: F6 `djnz`, erklaert); Stufe 1/2 fuer `plus-kopt0` selbst nicht gefahren, `mutos-plus/doc/kopt.md` §4.6 | 2026-12-17 | siehe `git log` |
| O4 | alle Regeln umgesetzt und im Gast abgenommen: Q (A2/A3), R (A5/A6), C (A4, nicht in `clock trap bio slp tty tty2`), L (B1), N (B2, nur rueckwaerts), U (A8); auf den L1-Quellen `plus-l1kopt` 34 678 B (-1 102 B, Reserve 7 596 B), Stapel unveraendert 330 B, Stufe 1 (26) und 2 (63) nur die bekannte Abweichung `pp` (Zeitwert); A4 gemessen 0,13 % der Kerneltakte, B1 -2,5 bis -2,7 %; Stufe 3 gruen (`1d51251`, `kregress.md` Nachtrag) | 2026-12-18 | siehe `git log` |
| O5 | offen | | |
| O6 | offen | | |
| O7 | offen | | |
| O8-Regel | **Entscheidung 2026-12-18:** neue Kernelmodule bekommen `-XQRCLNU`; Module mit Interrupt- oder Zeichenpfad `-XQRLNU` (ohne A4, +6 Takte je Ruecksprung); ein Host-Test prueft, dass jedes Modul in `mk1`/`Makefile` eine der beiden Formen hat (heisse Module: `clock trap bio slp tty tty2`) | 2026-12-18 | erledigt: `tests/test_plus_selbstbau.py::test_kernelmodule_folgen_der_profilregel` |
| O8 | Standardbau des Plus-Kernels mit Profil `kopt` (Teil): `mutos-plus/kernel/asm/Makefile`/`mk1` rufen `xcc -X<Buchstaben>`, `xcc`/`c2xkopt` als eingecheckte Binaerdateien (`userspace/{cc,c2}/fertig`) auf der Baudiskette; `gastbau.py bauen` ohne Optionen == `plus-l1kopt` bitgleich, Fixpunkt K1 == K2 mit `c2xkopt` im Gast, Stufe 1 (26) und 2 (63) ohne Abweichung; `pp`-TI maskiert, `seg0_messung` folgt dem Layout (`mutos-plus/doc/kopt.md` §4.8); Stufe 3 gruen (100/0, pad* 0, Kontrolle `f8lage` rot nach Behebung des Schalters, `mutos-plus/doc/kregress.md` Nachtrag O8); offen: Regel fuer neue Module | 2026-12-18 | siehe `git log` |
