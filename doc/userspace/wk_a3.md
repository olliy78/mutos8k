# A3 (Plan 59): die 12 verbliebenen A-Funktionen von `adb` angeglichen

Stand 2026-12-09, Branch `us-adb-a3` (von main ea00af4).  Vorgaenger `wk_a1.md`, `wk_a1b.md`, `wk_a2.md`.  Alles *gemessen* (Befehl angegeben), sonst *Annahme*.

## 1. Ergebnis in Kuerze

* **Alle 85 gepaarten Funktionen ausserhalb `opset` sind befehlsgleich (G)** (vorher 73), **5025 von 5025 Befehlen gleich** ohne `opset` (vorher 4837; mit `opset` 5025 von 5992, die 967 `opset`-Befehle sind Platzhalter).
  Messung: `bau adb --xcc --libc alt` (Bau `neu_x`), dann `pipeline.py vergleich adb --ist neu_x` und `fnvergleich.py tabelle adb`.
* **Alle 85 Funktionen haben dieselbe Bytelaenge wie das Original**, und jedes in Text und Daten abweichende Wort ist eine Relokation (siehe 4): Text 18212 B, Daten 2280 B, bss 3094 B gegen Original 21490 / 6264 / 3116.
  Die Luecke ist genau `opset`: Code 3358 B abzueglich 80 B Platzhalter = 3278 (18212 + 3278 = 21490), Daten 3984 B (2280 + 3984 = 6264), bss 22 B (3094 + 22 = 3116).
* **`bss` 24 B geklaert** (offen aus A1/A1b/A2): 2 B sind `hexflg` (neu aus `$x`), die uebrigen **22 B sind `opset`-eigene bss-Variablen** (Original: nur von `opset` angesprochene bss-Adressen 6F5A..6F65 = 12 B und der Puffer 7834..783D = 10 B; Messung `/tmp`-Skript, siehe 5).
* Eine Tooländerung ist noetig: `adb` braucht **c2x Regel R130 (Buchstabe `b`, Variante `c2xc0`) nur im Modul `format.c`** (`unox`); alle anderen Module laufen mit dem ausgelieferten c2.
* Gastbaeue: **2** mal `bau adb --xcc --libc alt` (331 s und 324 s), dazu 3 Gastlaeufe nur mit `cc -s` (c1-Ausgabe, 1-3 min; je ein Lauf fuer alle Module) fuer die Suche der Quellformen am Host-c2.

## 2. Vorher / nachher je Funktion

Spalten: Byte Original/Bau, Befehle gleich/gesamt (Funktion des Originals).  Vorher = Bau A1b (`wk_a1b.md`), nachher = Bau `neu_x` dieses Pakets.

| Funktion | Byte vorher -> nachher | Befehle vorher -> nachher | Ursache / Quellform (alle mit `/* Differs from V7 */` bzw. `/* Not V7 */` im Quelltext) |
|---|---|---|---|
| `print.c:getreg` | 68/72 -> 68/68 | 24/25 -> 25/25 | Schleifenbedingung `*p->rname != 0`.  A2s Annahme `p->rname[0]` war **falsch** (gibt dieselben 4 Byte mehr wie `*p->rname`); nur der explizite Vergleich mit 0 erzeugt `testb @r2` (Host-c2 an 11 Quellformen) |
| `print.c:printtrace` | 1962/1936 -> 1962/1962 | 582/589 -> 589/589 | Fall `$x`: `octal = FALSE; hexflg = TRUE`; `$o`: `octal = TRUE; hexflg = FALSE`; `$d`: beide FALSE.  Das Original sendet `x` in Hash-Bucket 0 (Quotient 15, Listing 3C86) |
| `main.c:error` | 42/38 -> 42/42 | 10/11 -> 11/11 | `hexpfx = FALSE` nach `errflg = n` (Wort 67EC, Messung `CLR L67EC` 1BCC) |
| `access.c:get` | 36/30 -> 36/36 | 8/10 -> 10/10 | Ergebnis in Lokale `w` (4 B Lokale, `INT w, w1`, zweite unbenutzt) |
| `access.c:access` | 386/390 -> 386/386 | 127/128 -> 128/128 | Bytevertauschung `w = (w1>>8)&LOBYTE \| (w<<8)` (erste/zweite `ptrace`-Antwort vertauscht gegenueber V7) |
| `input.c:getformat` | 104/96 -> 104/104 | 31/40 -> 40/40 | Schleifenbedingung in Lokale `more` (2 B Lokale) |
| `command.c:command` | 1460/1436 -> 1460/1460 | 415/428 -> 428/428 | neues initialisiertes Wort `findflg` (5406): 1 bei `l`/`L`, 0 beim Fund und am Ende; `psymoff(dot,ptype,":"); printf("%8t")` getrennt (Strings 5515/5517) |
| `expr.c:item` | 1018/976 -> 1018/1018 | 279/322 -> 322/322 | V7-Lokale mit `frpt` und `UNION real` (unbenutzt), `hex` als `int` hinter `symp`, Hilfslokale `dig` (Schleifentest); Zahlpfad `#`/`hexflg`, Basisbestimmung als `IF !hex ... ELSE base=16`; Hochkomma-Konstante `expv = (expv<<8)\|lastc` und `dotinc=1` unter `findflg` |
| `format.c:exform` | 1274/1238 -> 1274/1274 | 374/386 -> 386/386 | Lokale `L_REAL fw` (8 B, unbenutzt), `IF c=='F' THEN error(...)` gleich nach dem Holen von `wx`, `case 'f': case 'F':` teilen einen Fehlerruf (36 Faelle = Original-Hash mit 10 Buckets), `(w>>8)&LOBYTE` in `c C b B s S`, **`w`/`W` wie `x`/`X`** (hex, 4.) |
| `output.c:printf` | 692/722 -> 692/692 | 162/219 -> 219/219 | V7-Lokale `L_REAL *rptr`, `INT decpt` (4 B), `dptr=rptr=vptr`; `q`+`x` -> `printdbl(0,x,'x',16)`, `Q`+`X` -> `printdbl(lx,'x',16)` (kein Oktal), `m M T t` ein Eintrag (`M` richtet wie `T` aus) |
| `output.c:printdbl` | 382/312 -> 382/382 | 78/118 -> 118/118 | Eigenbau (Listing 31D8): `L_INT f, q; int cnt = 128`, `WHILE f ANDF cnt`, `*dptr = f%base`, Korrektur negativer Reste (`*dptr += base; f--`), `cnt -= base`; `'x'` schreibt `'%'` wenn `hexpfx`, sonst `'#'` |
| `format.c:unox` | 212/212 | 63/65 -> 65/65 | **kein Quellunterschied**: `inc SP,#%A ; push @SP,#16` wird im Original zu `inc SP,#%8 ; ld @SP,#16` (R130, der ausgelieferte c2 liest `#%A` nicht) -> c2x `-Xb` nur fuer `format.c` |

Summe: G **73 -> 85 von 85**, Befehle gleich **4837 -> 5025 von 5025** (ohne `opset`).  Je Modul: access 6/6, command 1/1, expr 13/13, findfn 1/1, format 5/5, input 6/6, main 6/6, output 16/16, pcs 1/1, print 6/6, runpcs 11/11, setup 4/4, sym 9/9 (G-Funktionen).

## 3. Befunde, die der Erwartung (A1, A2) widersprechen

1. **`unox` ist keine R1-Frage, sondern R130**: `fnvergleich` zeigt `INC R15,#10 ; PUSH` statt `INC #8 ; LD @R15`; die Regel steht schon in c2 (R130, Buchstabe `b`, Variante `c2xc0`).  Alle anderen allgemeinen Buchstaben (`p c m z ...`) aendern `unox` nicht oder machen es schlechter (`p` hebt R1 an der zweiten Stelle auf, 8 statt 4 abweichende Zeilen).
   Aenderungen: `C2_AUS["adb"]` ohne R130, `c2_aus()` ohne R130 aus `C2_NUR_C0` fuer `adb`, `PROGRAMM_VARIANTE["adb"] = "c2xc0"`, `ADB_B_MODULE = ("format.c",)` in `pipeline.py` (das Hostmodell kennt R130 nicht, `xcc_je_modul` wuerde sonst alle Module ohne c2x bauen).  Der Bau meldet `xcc build of adb: -Xb; model rules without a c2x letter: none`.  Test `tests/test_userspace_pipeline.py::test_adb_c2x_nur_r130_buchstabe_b`.
2. **`getreg`**: `p->rname[0]` (A2) hilft nicht; `*p->rname != 0`, `p->rname[0] != 0`, `(*p->rname) != 0`, `!(*p->rname == 0)` ergeben alle den Originaltext (alle am Host-c2 gemessen), die Formen ohne Vergleich mit 0 nicht.
3. **`exform`-Hash**: A1 deutete die 10 Buckets als "10 statt 8 Faelle"; tatsaechlich haengt die Bucketzahl von der Menge der Fallwerte ab (`pswitch`, `c11.c`: `ncase/4..ncase/2`, kleinstes `i*worst`): mit `f` **und** `F` als Faellen (36 Werte) sind es 10, ohne eines von beiden 8.  Das Original hat beide Faelle (gemeinsamer Zielblock, ein Fehlerstring 55C1) und zusaetzlich die Vorabpruefung auf `F` (String 5556).
4. **`w`/`W` im Original hex** (`exform`): `fnvergleich` maskiert Sprungziele, daher blieb die Funktion `G`, obwohl die Zuordnung Zeichen -> Block falsch war (Original: `w` -> `%-8x`-Block, `W` -> `%-16X`; wir hatten V7s `o`/`w` und `O`/`W` zusammen).  Gefunden erst durch den neuen Relokationstest (4.): zwei Worte mit Delta -0x3C statt der ueblichen Verschiebungen.
5. **`printf`**: `q` und `Q` geben wie `x`/`X` **hex** aus (V7: vorzeichenbehaftet oktal); `m`, `M`, `T`, `t` sind ein Tabelleneintrag mit Ausrichtung auch fuer `M`.  `x` benutzt das Zeichenliteral `'x'` als Formatbuchstabe (V7: `c`).  Tabelle 67F0 gemessen (Skript, siehe 5).
6. **Zwei neue Datenworte**: `hexpfx` (67EC, vorgesehen fuer `printins` in `opset.c`, A4/A5: setzt es auf 1, loescht es am Ende; `printdbl` schreibt dann `%` statt `#`; `error` loescht es) und `findflg` (5406, vor `eqformat`).  Beide stehen als initialisierte Worte (`INT x 0;`) im Datenteil, `hexflg` (neben `octal`) im bss.  Namen sind *Annahme* (aus der Verwendung); die Adressen sind gemessen.
7. **`item` hat die V7-Fliesskomma-Lokalen behalten** (`frpt`, `UNION{REAL r; L_INT i;} real`), ebenso `exform` (`fw`) und `printf` (`rptr`, `decpt`).  Dafuer wurden `REAL`/`L_REAL` (`float`/`double`) in `mode.h` nur als Typnamen wieder eingefuehrt (Deklarationen, kein Fliesskommacode).  Der Hilfsint `dig` in `item` und `more` in `getformat` sind reine Lokalen-Platzhalter; die tatsaechliche Quellform des Originals ist unbekannt (*Annahme*: aequivalent).
8. `printdbl`: die Grenze `cnt = 128` (minus `base` je Ziffer) ist am Listing abgelesen; ihre Absicht ist unklar (*Annahme*: Schutz gegen zu lange Ausgaben).

## 4. Beweisstand

* `fnvergleich.py tabelle adb`: 85 von 85 G, Byte je Funktion gleich (kein `O/B`-Paar mit ungleicher Laenge).
* **Relokationstest** (neu in `tabelle`, am Ende der Tabelle ausgegeben): fuer jede gepaarte Funktion gleicher Laenge werden die Woerter von `adb.raw` und `neu_x.raw` verglichen; jede Abweichung ist eine Verschiebung `Original - Bau` aus {0CCE (Code und Funktionszeiger hinter dem fehlenden `opset`: 3358 - 80 Byte), 1C5E (Daten/bss hinter `opset`-Daten, 3984 B, plus Code), 1C6A (+12: bss hinter den 12 B `opset`-bss), 1C74 (+22: das letzte bss-Wort, 2 Stellen)}.
  Gemessen: `0CCE x629, 1C5E x589, 1C6A x90, 1C74 x2` in 85 Funktionen, keine andere Verschiebung.  Dasselbe fuer den Datenteil (Original ohne 585A-67E9 gegen Bau, 2280 B): 0CCE x64, 1C5E x37, 1C6A x1, 1C74 x1, sonst alle Worte gleich (Zeichenketten, Tabellen, Anfangswerte).
* `fnvergleich.py tabelle` hat eine zweite Reparatur: Luecken im Bau-Listing (Code, den nur Sprungtabellen erreichen, erscheint als `DW`) werden als Code eingetragen (nur unterhalb des ersten libc-Glieds), und die Erkennung falscher Einsprunge erlaubt Kommentarzeilen (`; nicht kanonisch ...`) zwischen `DW` und Marke (Bau 1: `2F62 3644`).  Ohne beides stehen `printf` (209/219) und `printtrace` (586/589) auf `A`, obwohl der Text gleich ist (Listing-Artefakt).
* Host-c2 (`hostc2.py bauen`, `bauen --variante c2xc0`): `c2fnvgl.py` zeigt fuer alle 12 Funktionen 0 abweichende Zeilen, bevor der Gastbau lief; das Ergebnis des Gastbaus bestaetigt es (der Host-c2 ist 69/71 gleich dem Gast-c2, `hostc2.md`).
  Arbeitsweise: `cc -s` fuer die 8 geaenderten Module im Gast (c1-Ausgabe, 1-3 min fuer alle Module zusammen), dann `c2` bzw. `c2_c2xc0 -xb` am Host, dann `c2fnvgl.py MOD.s FUNC --adr ORIG --prog adb --grenze 53F2`.  Abschnittsnamen im c2-Text sind auf 8 Zeichen gekuerzt (`printtra`, `getforma`).
* Nicht geprueft: **kein Gasttest** des gebauten `adb` (er enthaelt Platzhalter-`opset`); die Bedeutung von `findflg` (Suche mit Hochkomma-Konstanten), `hexflg` (`$x`) und der `%`-Vorsatz ist aus dem Listing abgeleitet, nicht im Betrieb gesehen.

## 5. Messungen im Einzelnen (Befehle)

* Baseline und Ergebnis: `FNV_VAR=neu_x python3 -I tools/userspace/fnvergleich.py tabelle adb`; Funktionsdiff `... fnvergleich.py diff adb ORIGADR BAUADR`.
* bss `opset`: Adressen im Original (`adb.lst`, Befehle 1E10-2B2D), die in 6C6A-7895 liegen und von keiner anderen Funktion unterhalb 4CC8 angesprochen werden: `6F5A 6F5C 6F5E 6F60 6F62 6F64` (12 B) und `7834 7835 7836` (Puffer `LD R2,#%7834` in `printins`, bis zum `ctime`-Glied bei 783E: 10 B); zusammen 22 B = 3116 - 3094.  Das ist *indirekt* (die Summe stimmt exakt); der Beweis folgt mit A4/A5.
* Schalttabelle `exform`: Tabelle 5538 (10 Zeiger), Schluessel `q*10 + Bucket`; `printf`: direkte Tabelle 67F0 ab `'D'`.  Beides am Listing ausgelesen (Skript nicht im Repository: Zuordnung Zeichen -> Formatstring je Block, Original gegen Bau).

## 6. Offene Punkte

* `opset` (A4/A5): `hexpfx` muss dort gesetzt (1 am Anfang von `printins`, `CLR` am Ende, Listing 1E1A und 209E) und die bss-Variablen 6F5A-6F65 und der 10-B-Puffer (7834) muessen angelegt werden; `printins` beruehrt zudem `dotinc` (6CD8) und 6CD2.  Die Platzhalter in `opset.c` haben keine Variablen.
* `adb` ist noch nicht in `XCC_GLEICH` (erst bytegleich, A7).  Mit dem fehlenden `opset` ist `vergleich` nur bis auf die Relokation lesbar (6955 von 27754 Byte gleich am gleichen Offset, Bau 20492 B).
* Namen `findflg`, `hexflg`, `hexpfx`, `dig`, `more` sind Eigennamen (kein Originalname bekannt).

## 7. Empfehlung fuer A4

1. A4 (Datentabellen von `opset`) ist unabhaengig von A3, aber **A4 und A5 muessen `hexpfx`, die 6 bss-Worte und den 10-B-Puffer** (3 Byte-Adressen 7834-7836) besitzen; Reihenfolge der `INT`-Deklarationen so, dass die bss-Reihenfolge (6F5A..6F65 vor `digitptr` 6F66) erhalten bleibt (A3 hat gemessen, dass die bss-Anordnung des Originals sonst nur durch Verschiebungen 12/22 Byte hinter `opset` abweicht).
2. Beim Bau der Tabellen A4 mit `fnvergleich.py tabelle adb` und dem **Relokationstest** arbeiten: er findet vertauschte Sprungziele (`exform` w/W), die der Befehlsvergleich nicht sieht.
3. A7 (xcc-Bau bytegleich) braucht dann nur noch `opset`; die c2-Einstellung fuer `adb` steht (`-Xb` in `format.c`).  Vorher `XCC_GLEICH` nicht anfassen.
