# Studie: Groessenoptimierung (Profil `s`) fuer Kernel und Userspace -- Moeglichkeiten, Nutzen, Kosten

Stand 2026-12-12 (zweite Fassung: Userspace-Zahlen ergaenzt), Branch `mutos-plus`.  Nur Theorie und Host-Messung; **kein Gastlauf**, keine Code- oder Planaenderung.
Bezug: Plan 62 (Kernel), Plan 53 (Profile), `mutos-plus/doc/speicher_seg0.md`, `mutos-plus/doc/compilerprofile.md`.
Kennzeichnung: *gemessen* (Host, Verfahren in §1), *abgeleitet* (aus Quelle/Tabelle gelesen), *Annahme*.

## 1. Messgrundlage

* **Laengen und Takte je Befehlsform:** Befehlstabelle des Emulators (`a5120emu: core/primitives/z8000/z8k_table.h`, aus dem Zilog-Handbuch, Anhang C).
  Daraus ein Laengenmodell fuer den MUTOS-`as`-Dialekt.  **Geprueft** an `mutos8000/kernel/asm/ref/*.s`: in allen 27 C-Modulen trifft die berechnete Adresse jede
  der 1 360 Marken `Lxxxx` und jedes Modulende der Linkkarte (`mutos8000/kernel/karte/linkkarte.txt`) genau (*gemessen*; nur das Handassembler-Modul `low` weicht ab).
  Takte im Folgenden nichtsegmentiert, aus der Tabelle (*abgeleitet*, nicht im Lauf gemessen).
* **Kernel, Original** (`mutos8000/kernel/asm/ref`, aelterer c2): 32 988 B Code in den C-Modulen.
* **Kernel, Plus** (`mutos-plus/disks/gebaut/mutos_1216.plus-f5`, 2026-12-12, gebaut mit ausgeliefertem `cc -O`): mit `z8kdis` zurueckuebersetzt, Einstiege = alle 230
  Stellen `call csv`; erreicht 32 498 B Code (88 %).  Der Plus-Kernel ist der eigentliche Massstab, das Original zeigt die Formen (Modulgrenzen, Namen).
* **Userspace:** Host-Korpus `tests/data/hostc2/korpus.tar.gz` (71 c2-Ausgaben des ausgelieferten c2, ~148 KB Code).
* Wichtige Laengen/Takte (Tabelle):

| Form | Byte | Takte |
|---|---|---|
| `jr cc,L` / `jp cc,L` | 2 / 4 | 6 / 7 |
| `calr L` / `call L` / `call @r` | 2 / 4 / 2 | 10 / 12 / 10 |
| `push @r15,r` / `#imm` / `X` | 2 / 4 / 4 | 9 / 12 / 14 |
| `inc r15,#n` (n<=16) / `add r15,#n` | 2 / 4 | 4 / 7 |
| `ret` | 2 | 10 |
| `ldm` (n Reg., IR / X) | 4 / 6 | 11+3n / 15+3n |
| `bit`/`bitb` IR,#b / X,#b | 2 / 4 | 8 / 11 |
| `ldb rl,X; xorb rh,rh; and r,#k` | 4+2+4 | 10+4+7 |

* **Kosten von `csv`/`cret`** (`mutos-plus/userspace/libc/csv.s`, im Kernel gleich): `call csv` 12 + `csv` 60 + `jp cret` 7 + `cret` 56 = **135 Takte** je Aufruf
  einer C-Funktion, 8 B je Funktion (`call csv` + `jp cret`).  `csv` sichert immer r8..r14 (7 Register).

## 2. Gesamtbild des Kernelcodes (*gemessen*, Original, 32 988 B)

| Befehl | Anzahl | Byte | Anteil |
|---|---|---|---|
| `ld` | 2 189 | 7 214 | 22 % |
| `call` (davon 226 `csv`) | 1 048 | 4 130 | 13 % |
| `push` | 1 070 | 3 222 | 10 % |
| `jr` | 1 426 | 2 852 | 9 % |
| `inc` (davon 638 `inc r15`) | 933 | 1 988 | 6 % |
| `jp` (davon 223 `jp cret`) | 482 | 1 908 | 6 % |

Haeufigste Folgen: `push @r15,r ; call ; inc r15,#k` 270 x = 2 160 B; `call ; inc r15,#k` 530 x = 3 180 B.  **Die Aufrufsequenz ist ~30 % des Codes** --
dort liegt das meiste Potential, aber auch die ABI.  c1 benutzt `r6`/`r7` **nie** (0 Treffer im Kernel), `r4`/`r5` selten (53/33).
Schon erledigt durch c1/c2 (*gemessen*): `ld r,#0..15` -> `ldk` (1 Restfall), `cp x,#0` -> `test` (0 Restfaelle).

## 3. Hebel

Spalten: Ersparnis Kernel (Plus, wo gemessen), Laufzeit, Aufwand, Risiko, Nachweis.  Prozent bezogen auf ~32,5 KB Kernelcode.

### (a) c2-Peephole-Regeln

| # | Regel | Zahl / Byte Kernel | Laufzeit | Aufwand | Risiko |
|---|---|---|---|---|---|
| A1 | **`jp`/`jp cc` -> `jr` mit echter Relaxation** (iterativ bis Fixpunkt).  Der ausgelieferte c2 kuerzt schon (`shortjmp`), laesst aber Faelle liegen (ilen-Schaetzung, Reihenfolge) | Plus: **88 x = 176 B (0,5 %)**; Original-Kernel 123 x = 246 B; Userspace-Korpus 42 von 1 007 `jp` | -1 Takt je Sprung | klein (ilen pruefen, Schleife) | gering (keine Flags); `ilen` muss exakt sein, sonst `as`-Fehler (fail-safe) |
| A2 | **Totes `inc r15,#k` vor Ruecksprung** (Pfad erreicht `jp cret` ohne weiteren SP-Bezug; `cret` setzt SP aus FP) | 153 x = **306 B (0,9 %)** | -4 Takte | klein | gering; Bedingung: kein Zugriff ueber r15 bis `cret` |
| A3 | `inc r15` hinter `call _panic` (kehrt nie zurueck) | 15 x = 30 B | -- | sehr klein | gering (Liste der nie zurueckkehrenden Funktionen) |
| A4 | **`jp cret` -> `jr` auf ein frueheres `jp cret`** (das Ende der Vorgaengerfunktion liegt meist < 256 B zurueck) | 135 x = **270 B (0,8 %)** | +6 Takte je betroffenem Ruecksprung (~4 % von csv/cret) | mittel (c2 sieht die ganze Datei; Ketten vermeiden) | gering; Fehlersuche: Ruecksprung laeuft ueber fremde Funktion (Listing lesbar halten) |
| A5 | **Bittest:** `ldb rl,X; xorb rh,rh; and r,#2^k; jr eq/ne` -> `bitb X,#k; jr eq/ne`; ebenso `ld r,X; and r,#2^k; jr` -> `bit X,#k` | 57 x = **258 B (0,8 %)** | ~-10 Takte | mittel | **Flags + Lebendigkeit:** `bit` setzt nur Z (Bedingung eq/ne gleich); r muss danach tot sein (c2 hat keine Lebendigkeitsanalyse -- nur Faelle, in denen r vor jedem Lesen ueberschrieben wird); geschaetzt ~90 % anwendbar |
| A6 | Zeichenvergleich: `ldb rl,X; xorb rh,rh; cp r,#k (k<256); jr eq/ne/ult/uge..` -> `cpb X,#k` (nur vorzeichenlose Bedingungen und eq/ne) | 39 x = **~156 B (0,5 %)** | ~-10 Takte | mittel | wie A5 |
| A7 | Sprung auf unbedingten Sprung (ohne `jp cret`) | 13 x, ~26 B | schneller | klein | gering (V7-c2 kann es schon teilweise) |
| A8 | Stapelbereinigung zusammenlegen (zwei `inc r15` im selben Grundblock) | 52 x = 104 B | -4 Takte | klein | **Kernelstapel:** tiefer um bis zu k Byte je Block; Kernelstapel hat nur den Rest von `u` (`speicher_seg0.md` §3, nicht gemessen) -- erst nach Stapelmessung |

Summe (a) ohne A8: **~1,25 KB = 3,8 %** des Kernelcodes, ohne Laufzeitverlust ausser A4.

**Userspace** (*gemessen*, Host-Korpus, 71 Module, 147 706 B Code, 664 Funktionen; gleiche Muster, gleiche Pruefung):

| Regel | Faelle | Byte | Anteil |
|---|---|---|---|
| A1 jp->jr | 42 | 84 | 0,1 % |
| A2 totes `inc r15` | 422 | 844 | 0,6 % |
| A4 gemeinsames `jp cret` | 366 | 732 | 0,5 % |
| A5 Bittest | 80 | 362 | 0,2 % |
| A6 `cpb` statt Nullerweiterung + `cp` | 387 | 1 546 | **1,0 %** |
| A8 Bereinigung zusammenlegen | 366 | 732 | 0,5 % |
| B1 Blatt ohne Rahmen (keine Lokalen, <= 2 Registervariablen) | 62 | ~372 | 0,3 % |
| B2 `calr` modulintern, im Bereich | 1 491 | 2 982 | **2,0 %** |

Summe A1-A6 + B1 + B2: **~6,9 KB = 4,7 %** des Userspace-Codes; fuer ein Programm *abgeleitet*: `as` (Text 22 KB) ~1 KB, `c2` (Text 17 KB) ~0,8 KB mehr Halde.
Im Userspace ist A8 weniger heikel (Benutzerstapel = Restsegment), aber wirkungslos in Schleifen (dort nicht anwendbar).
Statisch liegt kein Programm unter 4 KB Abstand (`compilerprofile.md` §4): der Gewinn hebt Tabellengrenzen (`yacc`, `c2`-Halde), er rettet kein Programm.

### (b) c1/c0 Codeerzeugung und Aufrufkonvention

| # | Hebel | Byte | Laufzeit | Aufwand | Risiko |
|---|---|---|---|---|---|
| B1 | **Blattfunktionen ohne Rahmen:** kein Aufruf, keine Lokalen; Registervariablen auf r6/r7 (c1 nutzt sie nie) bzw. r4/r5 statt r8..r13; Argumente `%n(r14)` -> `%(n-2)(r15)`; `jp cret` -> `ret`.  Als c2-Regel machbar (Muster erkennbar), sauberer in c1 | Kernel: 24 Blattfunktionen mit <= 2 Registervariablen (nur r6/r7), 31 wenn auch r4/r5 frei sind (u. a. `bcopy`, `getf`, `incore`, `ufalloc`, `malloc`, `setpri`) x 6 B = **~145-190 B (0,5 %)** | **-113 Takte je Aufruf** (135 -> 22) -- groesster Geschwindigkeitshebel pro Aufruf | mittel | mittel: Annahme "Aufrufer erwartet r0..r7 zerstoert" pruefen (Handassembler `low.s`/libc, die C rufen); `adb`-Rueckverfolgung ueber FP fehlt in diesen Funktionen |
| B2 | **`calr` statt `call`** fuer Ziele im selben Modul und Abstand <= 4 KB | Original 190 x = **380 B (1,2 %)**; mit Linker-Relaxation 313 x = 626 B (Plus: 278 erreichbar) | -2 Takte | modulintern: c2-Regel (Ziel = Funktion derselben Datei, Abstand per `ilen`); dass `as` `calr` auf eine globale Marke desselben Moduls annimmt, belegt `low.s` (`calr _splx`, bytegleicher Rundlauf), fuer c-Module mit `PR`/`end`-Rahmen je Funktion noch zu pruefen; modulübergreifend: neue Relokationsart in `as`/`ld` (gross) | gering bei modulintern (`as` meldet Bereichsfehler) |
| B3 | Partielles Sichern: `csv0..csv6` je nach Zahl der Registervariablen | 0 B | bis -36 Takte | klein (libc + Kernel `low.s`) | gering; nur Profil `p` |
| B4 | Argumente in Registern (erstes Argument in r7) | *Annahme* 2-4 B je Aufruf mit Argument, theoretisch > 1 KB | schneller | **sehr gross**: ABI aller Asm-Routinen (libc-Systemaufrufe, `low.s`, `doprnt`, `printf` mit variablen Argumenten), c0/c1, Debugger | hoch; Bruch mit allen vorhandenen Objekten |
| B5 | Aufgeschobene Stapelbereinigung ueber Bloecke (V7-PDP-Trick) | Teil von A2/A8 | | | Kernelstapel |
| B6 | `long`-Hilfsroutinen: c1 rechnet `long` inline (`ldl`, `addl`, `multl`, `divl`) -- im Kernel 230 `ldl`; Hilfsaufrufe kaum | klein | -- | -- | lohnt nicht ohne Einzelbefund |

### (c) Befehlssatz, den der Compiler nicht nutzt
* `jr`/`calr`/`djnz`: siehe A1, B2; `djnz` nur 2 x im Kernel (c2 `addsob` nur rueckwaerts; nach F6-Behebung bewusst so).
* `ldk`, `test`, `inc/dec #n`, `clr` werden schon genutzt (*gemessen*).
* `bit/bitb/set/res` auf Speicher: A5.  `ldm` fuer Strukturkopien / mehrere Registerpushes: kleine Fallzahl (*Annahme*).
* `pushl` fuer zwei Argumente (`push r; push r` mit Paar) -- nur wenn Registerpaar zufaellig passt; *nicht gezaehlt*.
* `tcc` (bedingtes Setzen) fuer `x = (a == b)`: kurz, aber seltenes Muster (*Annahme*).
* `ldir`/`ldirb` in `bcopy`/`copyin`: Geschwindigkeit, nicht Groesse (Profil `p`).

### (d) Assembler/Linker
* **Relaxation im `as`** (`jp`->`jr`, `call`->`calr` mit Relokation) waere die saubere Stelle fuer A1/B2 -- aber `as` ist Zilog-PLZ/ASM-Rekonstruktion an der Symboltabellengrenze; Aufwand gross.  Empfehlung: in c2 (A1) bzw. modulintern (B2).
* **Unbenutzte Funktionen entfernen:** `ld` bindet ganze Objekte; im Kernel *abgeleitet* nur die Stummel aus Plan 62 §3.1 (11 leere Funktionen ~14 B + ~20 Aufrufstellen ~6-8 B = **~250-300 B**) -- in der Quelle billiger als im Linker.  Userspace: libc ist bereits Archiv (je Modul).
* **Zeichenketten zusammenlegen:** im Original-Kernel 35 Ketten, 515 B, **keine** Dublette und kein teilbares Suffix (*gemessen*, `daten.s`).  Lohnt im Kernel nicht; Userspace nicht gezaehlt.
* **Datenausrichtung:** `$EVEN` nur bei Bedarf; kein Hebel erkennbar.

### (e) Quell- und Datenebene
Wie Plan 62 §3.1/O2/O5: Stummel (~0,3 KB), `fdpad` (140 B), Texte (alle Kernelketten zusammen nur 515 B, *gemessen*: Kuerzen bringt hoechstens ~0,2 KB), `conlog` 128 B, `cf_a464` 180 B, `bufcount` (Zweck pruefen),
Strukturfelder.  Pro Byte der sicherste Hebel, unabhaengig vom Compiler.  Grosse Userprogramme: Tabellen (`yacc` SMALL..MEDIUM, `fgrep` BSS 49 KB) -- Quelle, nicht Compiler.

### (f) Architektur
* **Getrenntes I/D:** nicht machbar -- keine MMU, Datenzugriffe im nichtsegmentierten Betrieb tragen die Segmentnummer des PC (`exp_ldi.md` §5, `doc/herkunft/speicher.md`).
* **Segmentierter Benutzerbetrieb (Z8001):** Code in einem, Daten in einem anderen 64-KB-Segment waere hardwareseitig denkbar (EM-Karte bildet die Segmentnummer ab), braucht aber
  einen Compiler mit 32-Bit-Zeigern bzw. langen Adressen (Code +20..30 % *Annahme*), Kernel-`exec`/Swap fuer zwei Segmente je Prozess, kein Schutz.  **Lohnt nicht.**
* **Overlays:** weder `ld` noch Kernel kennen sie; Handarbeit je Programm.  **Lohnt nicht** (Programme haben statisch >= 7 KB Abstand, `compilerprofile.md` §4).
* **Geteilter Text:** spart Haupt-/Swapspeicher, nicht Adressraum (jeder Prozess hat ein eigenes Segment).  Fuer die 64-KB-Grenze wirkungslos.
* **Kernel:** der Platzgewinn kommt aus Plan 61 M0b (feste Objekte nach oben, ~5,1 KB); Optimierung liefert zusaetzlich ~1-2 KB.

## 4. Rangliste (Nutzen je Risiko)

| Rang | Hebel | Kernel-Byte | Laufzeit | Anmerkung |
|---|---|---|---|---|
| 1 | (e) Quelle/Daten: Stummel, `fdpad`, Felder (`conlog`, `cf_a464`, `bufcount`) | ~0,7-1 KB | neutral/besser | Plan 62 O2 |
| 2 | A2 + A3 totes `inc r15` | 336 B | besser | einfachste c2-Regel |
| 3 | A1 jp->jr Relaxation | 176 B | besser | |
| 4 | B1 Blattfunktionen ohne Rahmen | ~145-190 B | **deutlich besser** | dient auch Profil `p` |
| 5 | A5 + A6 Bit-/Zeichentest | 414 B (Userspace 1,9 KB) | besser | eine Lebendigkeitspruefung fuer beide |
| 6 | B2 `calr` modulintern | ~380 B (Userspace ~3 KB, groesster Einzelhebel dort) | besser | `as`-Probe vorher |
| 7 | A4 gemeinsames `jp cret` | 270 B | +6 Takte | nur Profil `s` |
| 8 | A8 Bereinigung zusammenlegen | 104 B | besser | erst nach Kernelstapelmessung |
| -- | B4, segmentierter Betrieb, Overlays, Linker-Relaxation | | | lohnt nicht (jetzt) |

Summe Rang 2-7: **~1,8 KB = ~5,5 % des Kernelcodes** (Userspace ~4,7 %), dazu Rang 1.  Zum Vergleich: Plan 61 M0b schafft durch Verschieben ~4,7 KB; Optimierung ist der zweite, kleinere Hebel.

## 5. Empfohlene Reihenfolge (kleine Schritte, je Schritt Host-Korpus + Gast)

1. Kernelkorpus (c1-Ausgabe aller Plus-Module, Plan 62 O0) erzeugen -- ohne ihn sind alle c2-Zahlen hier aus dem Original bzw. aus der Rueckuebersetzung.
2. Rang 1 (Quelle) parallel nach Plan 62 O2.
3. Je c2-Regel ein Buchstabe der Gruppe "Groesse" in `c2xkopt`: A2/A3 -> A1 -> A5 -> A4; je Regel: Zahl der Anwendungen am Host-Korpus (Kernel + 71 Userspace),
   jede Anwendung im Diff ansehbar, Gastbau, Plan 60 Stufe 1+2; am Ende Stufe 3 (LAGE, Fixpunkt).
4. B1 erst als c2-Regel (Host-Test: Funktion gleich, Ruecksprungwert r2), dann Bewertung fuer Profil `p`.
5. B2 nach einer `as`-Probe (ein Gastlauf, spaeter).
6. A8 nach der Kernelstapelmessung (Plan 61 M0b).

Nachweis je Regel (Grundregel mutos-plus): Host-Test "Regel aus == bisherige Ausgabe" (71/71), Test mit Regel an konstruierten Positiv-/Negativfaellen
(Flag-/Lebendigkeitsfaelle), Gastbau Kernel + Regression; Userspace erst nach Plan 53 B5.

## 6. Offene Entscheidungen fuer den Projektinhaber
1. A4 (`jp cret`-Sharing) kostet Takte: nur im Profil `s` erlauben? (Empfehlung: ja, nur `s`.)
2. B1 und B2 greifen in c1-/as-Nahes ein -- als c2-Regel (empfohlen, abschaltbar) oder in c1?
3. Kernel ganz mit `s` oder heisse Module `p` (Plan 62 §6)?
4. B4 (Registerargumente) endgueltig verwerfen? (Empfehlung: ja.)

## 7. Vorschlag zur Aenderung von Plan 62
* §2 korrigieren: der ausgelieferte c2 kuerzt Vorwaertsspruenge (`toofar(p,0)` misst beide Richtungen; nur `addsob` lehnt vorwaerts ab).  Restpotential Plus-Kernel 88 Spruenge (176 B), nicht "ein Teil der 58+54 bedingten".
* §3.2 um A2/A3 (totes `inc r15`), A5/A6 (Bit-/Zeichentest), A4 erweitern; `ldk`/`clr`/`cp #0` streichen (schon erledigt).
* §3.4 aufteilen: B1 (Blattfunktionen, auch fuer `p`) und B2 (`calr`) sind klein genug fuer O4/O6; nur B4 bleibt "optional/verworfen".
* O0 um die Zaehlungen dieser Studie (Werkzeug: Laengenmodell, als Host-Test einchecken) ergaenzen.
