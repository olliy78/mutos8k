# Plan 52: Werkzeugkette `cc cpp c0 c1 c2 as ld` und `libc.a` (Plan 44, Stufe 4)

Stand 2026-11-16 (Plan).  Vorlage: Plan 44 (Methode, Agentenregeln, Definition of Done), `doc/userspace/README.md` (Stolpersteine, c2-Modell),
`doc/werkzeugkette/` (Messungen zur Kette im Gast).  Nummer 52, weil 46-51 im Branch `mutos-plus` liegen.
Ziel: jedes Programm der Werkzeugkette so zurueckbauen, dass der MUTOS-`cc -O -s` im Gast aus unserer Quelle das Original **ganzdatei bytegleich** erzeugt (G);
wo das nicht erreichbar ist, die Aussagen E/A/F aus Plan 44 §4.  Danach baut MUTOS **seinen eigenen Compiler** (Selbsthosting der Werkzeugkette, nicht nur des Kernels).

Warum sich das lohnt (ueber Ziel 2 hinaus): Der ausgelieferte `c2` wird bisher durch Musterregeln **nachgebildet** (Kernel K1-K6, Userspace R1-R91, viele nur an einer
Stelle belegt; `sh` und `ed` mit einem anderen c2-Stand).  Eine bytegleiche `c2`-Quelle zeigt, was der ausgelieferte Optimierer wirklich tut, und erlaubt die Gegenprobe
jeder Regel (W5).

## 1. Bestand (gemessen 2026-11-16)

Dateien aus `mutos8000/disks/original/a5120_mutos8000_best_cc1.zip` / `best_cc2.zip` (gleich denen der `usr`-Diskette, DISK-Satz 1987, alle `E807`, Symboltabelle 0 = gestrippt).
Segmentgroessen aus dem a.out-Kopf (8 Worte, big endian).  "Zeichenketten in V7" = Anteil der Zeichenketten des Binaries (`strings -n 6`), die woertlich in den
V7-Quellen `original/unix-v7/usr/src/cmd/{cc.c,ld.c,c/,cpp/,as/}` vorkommen -- ein grobes Mass, keine Herkunftsaussage.

| Programm | Datei (B) | text | data | bss | Zeichenketten in V7 | Befund (gemessen) | Erwartung (*Annahme*) |
|----------|-----------|------|------|-----|---------------------|-------------------|-----------------------|
| `cc` | 6536 | 5902 | 618 | 2660 | 8 / 17 | fehlend sind nur die Pfade `/usr/lib/c0` ... `/usr/lib/mcrt0.o` (V7: `/lib/...`) | V7 `cc.c` mit geaenderten Pfaden; leicht |
| `cpp` | 16382 | 13202 | 3164 | 17780 | 41 / 53 | neu u. a. `%s: argument mismatch`, `# %d "%s"` | V7 `cpp.c` + `cpy.y` (yacc) + `yylex.c`, kleinere Aenderungen |
| `ld` | 10726 | 9686 | 1024 | 35924 | 38 / 40 | neu nur `CALLR : illegal destination`, `CALLR : out of range` | V7 `ld.c` + Z8000-Relokation (CALLR = 12-Bit-relativer Aufruf) |
| `c0` | 26826 | 23614 | 3196 | 12074 | 95 / 109 | neu `No character constant`, `Disallowed conversion` | V7 `c00.c`-`c05.c`, maschinenunabhaengig, wenige Aenderungen |
| `c2` | 18976 | 16976 | 1984 | 3296 | 22 / 46 | Z8000-Spruenge `jp eq` ... `jr uge`, `setmode`/`resmode` | Geruest V7 `c20.c c21.c c2.h`, Befehlstabelle und Muster Z8000; mittel bis schwer |
| `c1` | 35774 | 30176 | 5582 | 1832 | 60 / 262 | Codetabellen (`GAcall`, `KAandC` ...) statt PDP-11-`table.s` | Geruest V7 `c10.c`-`c13.c`, Tabellen Z8000 (aus dem Binary, ggf. mit angepasstem `cvopt`); schwer |
| `as` | 35814 | 22092 | 13706 | 17744 | 1 / 130 | **yacc-Parser** (`yacc stack overflow`, `error recovery pops state`) | **kein V7** (V7-`as` ist PDP-11-Assembler in Assembler); Z8000-Assembler mit yacc-Grammatik, ganz aus dem Binary; am schwersten |
| `libc.a` | 71914 | -- | -- | -- | -- | V7-Archiv, Magic 0177545 big endian | Glieder einzeln; Teil schon in `mutos8000/userspace/libc_alt` (`doc/userspace/libc_alt.md`) |
| `crt0.o`, `mcrt0.o` | 200, 548 | | | | | Assembler-Objekte | aus Listing, `as` im Gast |

Weitere Fakten: `ed` und `nm` liegen auch auf `cc1`/`cc2` (schon G).  Die `nroff`-Diskette (`bin/nroff` 39838 B, `lib/term/tab1152`) steht in keinem Plan (offen, nicht Teil dieses Plans).
Die Kette laeuft im Gast (K1, `doc/werkzeugkette/k1_cc_im_gast.md`); Quellen ab 20000 B baut `uspace.py` in Stufen (`STUFEN_AB`, eingefuehrt fuer `ed`).

## 2. Besonderheiten gegenueber Plan 44

* **Groesse:** `c0`, `c1`, `as` sind 2-3 mal so gross wie `ed` (bisher groesstes G).  Mehrdatei-Programme: der Bau je Datei (`-c`) und die **Glied-/Linkreihenfolge**
  muessen aus der Karte gelesen werden (Funktionsreihenfolge im Binary = Dateireihenfolge beim `ld`).  `/tmp`-Platz (`no space on dev 4/0`) begrenzt: Stufenbau.
* **Selbstbezug:** Wir bauen den Compiler mit dem Original-Compiler.  Bytegleichheit (G) heisst: unsere Quelle + Original-Kette = Original-Binary.  Ist ein Pass G,
  ist er austauschbar; erst dann gilt "MUTOS baut seinen Compiler".
* **yacc:** `as` (und `cpp` ueber `cpy.y`) enthalten yacc-Tabellen.  Unser Gast-yacc ist V7-yacc in Groessenklasse `SMALL` (`erg_e3a.md`).  Ob die Originale mit
  diesem yacc erzeugt wurden, ist offen; erzeugt V7-yacc andere Tabellen (Reihenfolge der Zustaende, `yyexca`, Packung), bleibt nur, die erzeugte `.c`-Datei als
  Quelle zu fuehren (wie `bc.c` in E3c, dann aber mit Beleg) -- zuerst an `cpp`/`cpy.y` messen, das ist der kleinere Fall.
* **Tabellen in `c1`:** V7 erzeugt sie mit `cvopt` aus `table.s`.  Ziel ist eine Z8000-`table.s` im V7-Format plus (falls noetig) ein angepasster `cvopt`; Beleg:
  die erzeugten Daten sind byte-gleich den Daten von `c1`.
* **c2-Modell:** Diese Programme wurden (wie alle) mit **einem** c2-Stand uebersetzt; welche Regeln greifen, ist Teil des Befunds (`C2_AUS` je Programm wie bei `ps`).
* **Nicht raten:** Programmteile ohne V7-Gegenstueck (Z8000-Befehlstabellen, `as`-Grammatik, Relokation) werden aus Listing und Zeichenketten rekonstruiert
  (Vorbild `hex`, `convert`, `ps`); Namen, die nicht im Binary stehen, sind *Annahme* und so markiert.  WEGA (`original/wega/README.md`) nur als Orientierung, nichts kopieren.

## 3. Arbeitspakete und Reihenfolge

| AP | Inhalt | haengt ab von | Aufwand (*Annahme*) |
|----|--------|---------------|---------------------|
| W0 | **Triage**: `holen` + `karte` fuer alle 7 Programme (`--platte usr --pfad lib/c0` usw.), Dateigrenzen aus der Funktionsreihenfolge, libc-Glieder je Programm (`NAME.namen`), Gliederliste von `libc.a`; Ergebnis `doc/userspace/wk_w0.md`, Tabelle Programm x V7-Datei x Funktionen mit/ohne V7-Gegenstueck | -- | klein, Host |
| W1 | `cc` (V7 `cc.c`, Pfade) | W0 | klein |
| W2 | `cpp` (`cpp.c`, `cpy.y`, `yylex.c`); dabei die **yacc-Frage** klaeren (Abschnitt 2) | W0 | mittel |
| W3 | `ld` (V7 `ld.c` + CALLR-Relokation) | W0 | mittel |
| W4 | `c0` (V7 `c00.c`-`c05.c`, `c0.h`) | W0 | mittel-gross (Groesse) |
| W5 | `c2` (V7 `c20.c c21.c c2.h` als Geruest, Z8000-Teil aus dem Binary); danach **Gegenprobe**: jede Regel K1-K6, R1-R91 gegen die `c2`-Quelle einordnen (tut der ausgelieferte c2 das? -> Regel durch echten Lauf ersetzbar; sonst: anderer c2-Stand, z. B. `sh`, `ed`) | W0 | gross |
| W6 | `c1` (V7 `c10.c`-`c13.c`, `c1.h`, Z8000-`table.s`, `cvopt`) | W0, nach W4 (gemeinsame Header-Kenntnis `c0.h`/`c1.h`) | gross |
| W7 | `as` (Z8000-Assembler, yacc) | W2 (yacc-Befund) | sehr gross; Ergebnis A ist zulaessig |
| W8 | `libc.a` als Ganzes (alle Glieder, Reihenfolge, Archivkopf) und `crt0.o`/`mcrt0.o` | W0; nutzt `libc_alt` | mittel; **W8b 2026-12-12: `libc.a` bytegleich im Gast, `crt0.o`/`mcrt0.o` offen (E)**, `wk_w8b.md` |
| W9 | **erledigt 2026-12-10 (W9a/W9b)** **Selbsthosting-Beweis**: Gastdiskette `usr` aus den neu gebauten Passen zusammenstellen, damit (a) den Kernel bauen (`tools/kernel/gesamtbau.py`, Ergebnis gleich) und (b) Stichprobe Userspace (`sh`, `ed`, `ls` G) | alle G-Programme | mittel |
| W10 | **Angepasste Werkzeugkette: `cc` mit waehlbarem `c2`, `c2` mit Schaltern fuer aeltere Staende** (eingeplant 2026-11-18, Abschnitt 6a; Vorrang vor W11, Entscheidung Projektinhaber) | W5 (c2-Quelle), W5e (Gegenprobe), W6 (c1) | gross, in kleinen Schritten |
| W11 | **Herkunft/Verwandtschaft des Compilers** (eingeplant 2026-11-18, Abschnitt 6b; technisch nicht noetig, nach W10) -- **erledigt 2026-12-15** (`werkzeugkette/w11_herkunft.md`: c2 gemeinsame Vorlage mit lcc, cpp System-III-nah, Rest unabhaengig) | W5, W6 (c1, c2 weitgehend rekonstruiert), W7 | mittel |

Parallel moeglich nach W0: W1, W2, W3, W4, W5, W8 (je eigener Branch, je Agent).  W6 nach W4, W7 nach W2.  W9 zuletzt; fuer Programme ohne G nimmt W9 das Original
und nennt das.

## 4. Regeln fuer Agentenauftraege

Wie Plan 44 §3 (Worktree/Branch `us-wk-<ap>`, `K1520EMU=/home/olliy/projects/a5120emu`, Werkzeuge nur ueber `tools/userspace/pipeline.py`, Gastlaeufe im Vordergrund mit
Zeitgrenze 600000 ms oder im Hintergrund mit Benachrichtigung, nie `sleep`, Runde nicht vor dem Ergebnis beenden, nie pushen).  Zusaetzlich:

* Quellen unter `userspace/NAME/` (Mehrdatei: alle `.c`/`.h`/`.y`/`.s` dort), Eintrag in `PROGRAMME` (Platte `usr`).  V7-Text, wo er genuegt; jede Abweichung
  `/* Differs from V7: ... */`; Teile ohne V7-Gegenstueck: Kopfkommentar `/* Not V7: reconstructed from the MUTOS binary (listing address ...) */`.
* Neue c2-Regeln ab **R92** (vorher `git log` und `uspace.c2_emu_s` auf die hoechste Nummer pruefen), nur programmgebunden (wie `ed=True`), Stellenzahl angeben;
  danach Regression `sh` (`bau sh --c2emu --variante v7fix`), `ed`, `ar`, `ls`, `cp` gleich.
* Zwischenstaende sind wertvoll: pro Datei/Funktionsgruppe, die befehlsgleich ist, darf committet werden (Nachricht nennt den Stand); "G" erst bei 0 Abweichungsbloecken der ganzen Datei.
* Doku je AP `doc/userspace/wk_<ap>.md` (Deutsch, gemessen/Annahme); `README.md`, `doc/plan/*`, `doc/herkunft/` fasst nur die Zusammenfuehrung an.
* Bericht: Aussage G/E/A/F, Bytezahlen, Herkunft je Datei (V7 unveraendert / mit Abweichungen / rekonstruiert), neue Regeln mit Stellen, Regression, Commits, offene Punkte.

## 5. Zusammenfuehrung (Hauptsitzung)

Wie Plan 44 §6: Branches einzeln mergen, Host-Tests, Regression aller 45 G-Programme plus `sh` im Gast (sequentiell), Herkunftstabelle in `doc/userspace/README.md`
(Abschnitt "Werkzeugkette"), Stand in Plan 44 Stufe 4 und Plan 42 H7 nachtragen.

## 5a. Reihenfolge ab 2026-11-18 (Entscheidung Projektinhaber)

1. W10b (erledigt, `wk_w10b.md`): unser gebauter `c2` (98 % befehlsgleich) ist **funktional noch nicht** gleich -- seine Ausgabedatei ist stueckweise verfaelscht (Teile an falscher Stelle, wie Schreiben an falsche Dateipositionen; Ursache offen: `freopen`, Feldgroessen in `c2.h`, Daten-/BSS-Anordnung oder `libc_alt`).  Erster Punkt von W10, bevor Schalter eingebaut werden.  W10c (`wk_w10c.md`): Ursache gefunden -- nicht c2 selbst, sondern geratene Anker `__sibuf`/`__sobuf` in `libc_alt/c2.members` (stdin- und stdout-Puffer ueberlappten, weil unser Text 20 B kuerzer ist); korrigiert.  W10d (`wk_w10d.md`): gleicher Ankerfehler bei as, c1, login, ls, mv, passwd, cpp behoben; unser c2 liefert auf echo/cat/ed/tar **bytegleiche Ausgabe** wie der ausgelieferte.  Offen: groesserer c2-Testsatz, Neubau der sieben Programme mit `--libc alt`, `--check` login/ls/passwd meldet Kartenueberlappung (schon vor W10d, auf main gemessen 2026-11-19).  W10e (`wk_w10e.md`): Neubau der sieben Programme unveraendert (ls/mv/passwd/login G, cpp/c1/as Zahlen wie vorher); Kartenueberlappung per `karte_extra.txt` behoben, `--check` fuer alle Programme mit `link.txt` gruen (2026-11-19).  W10f (`wk_w10f.md`): unser c2 funktional gleich dem ausgelieferten auf 76 Eingaben (c0, c1, cpp, alle sh-Module, 13 Programme, alle 27 Kernelmodule); **Schritt 2 erledigt**: `-DXPUSH` (R1, verfeinert: Verschmelzen nur bei Rest 0) als Bauvariante `c2x`, 44 von 44 Modulen gleich Original-c2 + R1.  W10g (`wk_w10g.md`): Standard-c2 nach Neubau bytegleich bestaetigt; `-DXCMPMEM` (R4: `ld r0,MEM ; cp r0,#k` statt `cp MEM,#k`) in `rmove`; zusammen mit XPUSH 14 von 15 R4-Modulen gleich Original-c2 + R1+R4+R38 W10h (`wk_w10h.md`): XCMPMEM allein 15/15 (mit R38, R69; passwd `jp` ist richtig, R69); R50/R60 bleiben Host-Regeln; `-DXHZERO` (R2/R7/R10/R30/R32/R43/R63) Stufe 3: 43 von 53 Modulen gleich, Stufe 4 entworfen, W10i (`wk_w10i.md`): XHZERO Stufe 4 45 von 53; alle drei Schalter zusammen 50 von 65 Modulen gleich Original-c2 + Regeln (Rest: 9 xhzero, 6 neu: XCMPMEM laesst in grossen Modulen `r0` als Kopie von MEM in `regs[0]` stehen).  W10j (`wk_w10j.md`): `x4keep` verdeckt die Kopie, XCMPMEM allein 36 von 39 Dateien; Kombination nicht gueltig gemessen (Defines muessen in `c20.c` **und** `c21.c` stehen); naechste Verfeinerung (Wiederverwendung hinter `jr cc`, R38) beschrieben.  W10k (`wk_w10k.md`): Variantenbau mit Defines in beiden Quellen; alle drei Schalter 52 von 65, XCMPMEM allein 35 von 39 (Original nutzt r0 nur hinter kurzem `jr` wieder -- braucht spaeten Durchlauf nach `shortjmp`).  W10l (`wk_w10l.md`): `c2gegen.py var` erzeugt Varianten reproduzierbar, `c2gegen.py tokcheck` (auch als Host-Test) sichert die unveraenderte Standardquelle (fand eine Drift seit W10g, behoben); spaeter Durchlauf `cmppass` nach `shortjmp`: XCMPMEM allein 38 von 39, alle drei Schalter 54 von 65 (Rest: 8 xhzero, cpp, mv, tar).  W10m (`wk_w10m.md`, nur Analyse): init, ld, c2/c20, c2/c21 sind Fehler des Abnahmewerkzeugs (ein Regelsatz fuer alle statt `C2_AUS` je Programm); offen c0/c00 (eine `xorb`-Stelle), c02/convert/ed/cpp Blocklage; mv gehoert zu `-xcopyprop`.  W10n (`wk_w10n.md`): Abnahme nutzt `C2_AUS` je Programm; alle drei Schalter je Programm 40 von 65 -- 18 Reste brauchen feinere Schalter je Regel (sh, ps, pstat, hex, ld, c2), 1 fehlt `-xcopyprop`, 6 echte c2x-Fehler (c00, c02, cpp, ed, tar, convert); Tabelle der Schalter je Programm in Abschnitt 4.  W10o (`wk_w10o.md`): ein `c2x`-Binary (`-DC2X`) mit Laufzeitschaltern je Regel (`-x<Buchstaben>`); je Programm 56 von 65; **offen:** `c2x` ohne Schalter wendet noch R4 an (9/65 gleich dem ausgelieferten c2; Verdacht: Bau ohne `--c2emu`).  W10p/W10q (`wk_w10q.md`): Ursache war der V7-Ueberlauf `ophp > &ophash[OPHS]` in `opsetup`, der ein Wort hinter `ophash` schreibt -- dort lag `xfl`; `xfl` liegt jetzt in den initialisierten Daten: **c2x ohne Schalter 65 von 65 gleich dem ausgelieferten c2**, mit Schaltern je Programm 56 von 65.  **Schritt 3 erledigt** (W10r, `wk_w10r.md`): `xcc` = `cc.c` mit `-DXCC` (Tokenwaechter `xcc.py tokcheck`); `-X<Buchstaben>` ruft `/usr/lib/c2x -x<Buchstaben>`; Vorfuehrung im Gast an df, rm, wc, echo 12 von 12 gleich; usr-Platte zu klein zum Linken mit xcc (4 KB frei).  **Schritt 4 begonnen** (W10s, `wk_w10s.md`): `pipeline.py bau NAME --xcc --libc alt` baut im Gast mit xcc + c2x ohne Host-Patch; **echo und rm bytegleich**; wc, cat brauchen R5, df R42/R64 in c2x.  W10t (`wk_w10t.md`): c2x mit R5/R5T/R42/R64 (`r5pass`); mit xcc bytegleich: **echo, rm, wc, cat, df, size**; c2x ohne Schalter weiter 65/65.  W10u (`wk_w10u.md`): `pipeline.py xccgap` (Luecken je Programm, Host); 29 Programme ohne Luecke, davon 19 mit xcc bytegleich gebaut (zusaetzlich chmod chown clri ln mkdir mknod rmdir pwd kill who stty umount mount); mv 1 Block (R63-Kopieanteil); naechste Regel R45 (ld, ncheck, nm).  W10v (`wk_w10v.md`): c2x mit R45 (`e`, Wort `xfl2`) und R63-Kopieanteil (`W`); xcc nimmt bis 17 Schalterbuchstaben; **27 Programme mit xcc bytegleich** (dazu init login ls hex pstat mv ncheck nm); ld braucht R97-R100; cpp/c2 mehrteilig gebaut, aber Restbloecke; as: `Fatal error in /usr/lib/c2x` (offen); je Programm 57/65.  W10w (`wk_w10w.md`): c2x mit R71/R34/R6/R65 (`a n d g`), xcc `-X` bis 36 Buchstaben; **33 Programme mit xcc bytegleich** (dazu ar cp date strip); as-Absturz: c2x (6-7 KB groesser) sprengt bei `as_code` die 64-KB-Grenze (plain c2 braucht dort schon 61K Halde), Gegenmittel gemeinsame Zeichenketten in `copy()` -- exakte Fassung committet, aber **ungebaut/ungemessen**.  W10x/W10y/W10z (`wk_w10x.md`..`wk_w10z.md`): Teilen veraendert Haldenreste und kippt `djnz` (F6, `refc` uninitialisiert) -> nur noch als Schalter `S` ab 6 KB je Funktion; MUTOS hat I und D in einem 64-KB-Segment, c2x-Bild 6,7 KB groesser; as_code mit S gleich dem Modell, aber an der 64-KB-Grenze.  W10aa (`wk_w10aa.md`): c2x ohne stdio, Bild 25066 B (-3,9 KB, nur noch 2,8 KB ueber c2); ohne Schalter 65/65, je Programm 57/65; as_code mit S 60K (laeuft), ohne S Ueberlauf; `r5pass` 3,3 KB Text = naechste Sparstelle.  `bau as --xcc` bindet nicht (`Undefined: _printf, _end`), Ursache offen.  W10ab (`wk_w10ab.md`): Bindefehler lag am Ersatzarchiv in `xcc_usr` (nur `fakcu.o`), `as_y.c` ruft im yydebug-Zweig `printf`; Ersatzarchiv behaelt jetzt `printf.o`.  `as --xcc` bindet, 4137/5891 Befehle gleich (wie Normalbau).  Rest: Funktion 0030 im Original `fprintf` statt `printf` (Quelltextabweichung in `as_y.c`).  W10ac (`wk_w10ac.md`): `as_y.c` yydebug wie Original `fprintf(stdout,...)`, Ersatzarchiv wieder ohne `printf.o`; `as --xcc` 4140/5891, Normalbau 4155/5891; as_dir-Luecke ist Artefakt des Host-Modells (R32 fuegt in Sprungketten ein `xorb` zu viel ein), c2x dort befehlsgleich.  W10ad (`wk_w10ad.md`): R60 (Schalter `o`) und R70 (`q`) in c2x; `od` und `pr` mit xcc **bytegleich**; c2x-Bild 25666 B (+600 B); Regression ohne Schalter 65/65, je Programm 57/65.  W10ae (`wk_w10ae.md`): R77 (`u`) und R92 (`v`) als jp/jr-Entscheidung in eigenem `shortjmp()` unter C2X; `ps` und `tar` mit xcc **bytegleich**; c2x-Bild 26074 B; Regression 65/65 bzw. 57/65 (tar-Abweichung dort ist Luecke von `xpush`, das das Modell ohne `tar=True` ruft).  W10af (`wk_w10af.md`): R97-R100 (`fhij`, nur fuer ld, `C2_NUR_LD`) in `xldrules()`; `ld` mit xcc **bytegleich**; c2x-Bild 27138 B (+1064 B); Regression 65/65 bzw. 57/65.  Nachkontrolle 2026-11-25: `bau as --xcc` laeuft weiter durch (as_code mit S), 4140/5891 unveraendert.  W10ag (`wk_w10ag.md`): `xpush` 59/65 (vorher eigentlich 56: cc war nur zufaellig gleich); tar = Werkzeugluecke behoben; c0 eigenes `C2_AUS`, neue Schalter `b` (R130) und `l` (R131-R133), alle c0-Module gleich; offen: c21 (spaete xorb-Einfuegung), convert (R72-R76), cc (R93-R96), cpp (R101-R112 + Heap), ed (Heap, F6), passwd (R4 verlaengert Sprung).  c2x-Bild 27802 B; `bau as --xcc` weiter 4140/5891.  W10ah (`wk_w10ah.md`): R93-R96 als Schalter `y` (neues Wort `xfl3`, nur fuer cc, `C2_NUR_CC`) in `xccpass()`; `cc` mit xcc **bytegleich**; `xpush` 60/65; c2x-Bild 28994 B (+1192 B, wieder auf W10z-Niveau), `bau as --xcc` bindet weiter, 4140/5891.  W10ai (`wk_w10ai.md`): Mustertabellen statt ausgeschriebener Vergleiche (`xg`/`xmn`/`xm`/`xmt`, ohne Haldenaenderung); c2x-Bild 26712 B (-2282 B, 88 B ueber 26 KB); Abnahme gruen: 65/65, alle 65 Ausgaben gleich W10ah, `xpush` 60/65, ld/cc/od/pr/ps/tar bytegleich, as 4140/5891.  W10aj (`wk_w10aj.md`): c2x-Varianten je Regelgruppe (`C2X_LD` R97-R100, `C2X_CC` R93-R96, `C2X_C0` R130-R133; R45/R92 allgemein); Pipeline installiert je Programm die passende Variante als `/usr/lib/c2x` und lehnt fremde Gruppenbuchstaben ab; Bild Grundvariante 25342 B (-1370 B), c2xld 25824, c2xcc 26164, c2xc0 25534, c2xall 26728; ld/cc/od/pr/ps/tar/c0 mit xcc bytegleich; Regression 65/65, `xpush` 60/65; **as_code ohne `S` passt auch mit der Grundvariante nicht** (Zeitgrenze, kein Binary; Ursache offen, vermutlich Halde), as mit S 4140/5891 wie bisher.  W10ak Teil 1 (`wk_w10ak.md`): Variante `c2xcv` (`C2X_CV`, `V`, R72-R76); **convert mit xcc bytegleich**, ld/cc/c0/tar weiter; passwd baut mit xcc, aber +4 B (Original nutzt r0 hinter `jr lt` wieder, R38; Hostmodell braucht R69); `xpush` 62/65 (mit R69), ohne Schalter 65/65; Grundvariante 25356 B.  W10ak2 (`wk_w10ak2.md`): **passwd mit xcc bytegleich** -- Ursache Blocklage der Schleifenumkehr in `codemove()` (Fenster 16): der aeltere c2 zaehlte den R4-Knoten `ld r0,MEM` mit (`x4cnt`, nur `-xc`); Hostmodell `c2_r4fenster`, R69 fest fuer passwd; Bild Grundvariante 25460 B (+104); Stichprobe convert od tar ld cc c0 bytegleich; Regression 65/65, `xpush` 62/65 (c21, cpp, ed); ed mit xcc 35 Bloecke (Registerkopien, Laden aus Speicher; eigene Gruppe `C2X_ED` noetig).  W10al Teil 1 (`wk_w10al.md`): `pipeline.py xccalle` baut und vergleicht alle 40 xcc-G-Programme in einem Lauf (~2 h): **40/40 bytegleich**, as 4140/5891; neue Worktrees brauchen `userspace/*/work/bau/neu_s*` (sonst as_code ohne S).  W10al2 (`wk_w10al2.md`): **ed mit xcc bytegleich** (11456/11456 B; vorher 35 Bloecke) -- Variante `c2xed` (`C2X_ED`, Buchstabe `E`, eigenes Modul `mutos8000/userspace/c2/c2x_ed/c22.c`, weil `c20.o` sonst die Symboltabelle von `as` sprengt), R80-R91 je eine Funktion; Bild c2xed 30340 B, uebrige Varianten unveraendert (Tokenstrom gleich); `xccalle` **41/41**, as 4140/5891; Regression 65/65, `xpush` 62/65 (ed nur mit `--spezial` gleich).  Offen: `xdeny` fuer `E` nur auf dem Host; R80-R91 sind 1-2-Stellen-Regeln (Quellform ungeprueft).  W10am (`wk_w10am.md`): cpp mit xcc von 53 Bloecken auf 3322/3323 Befehle, aber **nicht bytegleich** (5 Reststellen: 4 fehlende `xorb` hinter `test`/Kette, ein `cp @r2,#k` statt `ld r0,@r2 ; cp r0,#k`, Sprungtabelle 26C4 +3 Worte) -- Variante `c2xcpp` (`C2X_CPP`, `P`, Modul `c2x_cpp/c23.c`, R101-R109/R111-R115, Vorpass `xqpre`), Bild 30576 B; **Herkunftsbefund:** `dodef` in MUTOS-cpp hat das `putc('\n',fout)` der System-III-Fassung (nicht V7); Regression 65/65, `xpush` 62/65.  W10am2 (`wk_w10am2.md`): **cpp mit xcc bytegleich** (16366/16366 B; alter c2 loescht kein `xorb rhN` hinter Byteladung, R116 `cp @r2,#k`); **Herkunftsbefund:** `cpy.y` unaere `-`/`!`/`~` mit `$2` wie System III (V7 hat den Fehler `$1`); c21 im Modell gleich ueber neue Variante `c2xhz` (`C2X_HZ`, Modul `c2x_hz/c24.c`, Spaetpass `hzins` fuer R3/R10/R32 nach der Sprungoptimierung, nur Programm c2); `XCC_GLEICH` 42 Programme; Regression 65/65, `xpush` 63/65 (cpp.cpp Reihenfolge R102 im Modell, ed nur mit `--spezial`).  W10an (`wk_w10an.md`): c2 selbst mit xcc **nicht bytegleich**, aber 9462/18960 B gleich (vorher 3593), 4615/4717 Befehle: der ausgelieferte c2 wurde mit einem c2 ohne jede Regel gebaut (`C2_AUS["c2"]` = R1-R133, jede Regel machte es schlechter); `adrlen` in `c21.c` als eine Bedingung wie im Original (tokcheck-Basis 052fef1); offen 12 B in `toofar` (Blocklage `return(1)`), `equop` (Original vergleicht `op`/`subop` zweimal, V7 und System III ergeben das nicht) und `addsob` (Sprungstumpf); Regression 65/65, `xpush` 63/65.  W10ao (`wk_w10ao.md`): R48/R62 als c2x-Buchstabe `1` (Variante `c2xc1`, c1/cmp/icheck); **c1 mit xcc nicht bytegleich** (7069/7970 Befehle, 86 Bloecke; vorher 7065, 89): die c1-Quelle selbst ist noch nicht am Original (W6), nicht nur zwei Regeln fehlen; Regression 65/65, `xpush` 63/65, Stichprobe 9/9.  W10ap (`wk_w10ap.md`): Kernelregeln K1-K6 als Gruppe `C2X_K` (Variante `c2xk`, Buchstabe `K`, Modul `c2x_k/c25.c`); **Kernel im Gast mit `xcc -XK` gebaut, bytegleich** (230/230 Funktionen, bootet; `gesamtbau.py --xcc` statt Host-Patch `--c2modell`).  W10aq (`wk_w10aq.md`): **c2 selbst mit xcc bytegleich** (18960/18960 B; Quellformen `toofar`, `equop` mit doppeltem op/subop-Test wie im Original, `addsob` mit `goto com`, `findrand`; Herkunft der beiden letzten ungeklaert); 43 Programme in `XCC_GLEICH`; alle 11 c2x-Varianten neu gebaut, Regression 65/65, `xpush` 63/65, Stichprobe 9/9.  **W10 abgeschlossen; weiter nach Abschnitt 5c.**
2. **W7 `as`** (*W7a erledigt 2026-11-18, `wk_w7a.md`: Karte sauber, 8 yacc-Tabellen = 1976 Worte verortet, Scanner handgeschriebenes C im lex-Rahmen, Kodierer 1C0C 4,5 KB; W7b: Grammatik `as.y` (171 Regeln) zurueckgewonnen, Gast-yacc erzeugt alle 1976 Tabellenworte wortgleich; W7c/W7d: Geruest bindet (Datentabellen, Rahmenfunktionen, Rest Platzhalter); der ausgelieferte c2 haengt bei Modulen mit mehr als ~10 KB initialisierter Daten -- seit W7e je ein Modul mit `noopt` in `link.txt`, Tabellen zusammenhaengend, Nicht-Zeiger-Worte gleich; W7f: Scanner (`yylex`, `plzlook` u. a.) rekonstruiert, W7g: BSS-Anordnung wie im Original, Symboltabelle; W7h: Ausdruecke, Abschnitte/Direktiven (14 Funktionen); W7j/W7k: Befehlskodierer vollstaendig (71 % befehlsgleich), c2-Runde haelt jetzt die Modulreihenfolge -- W7l/W7m: alle Parser-Aktionen; W7n: 12 weitere Funktionen; W7o: alle Platzhalter ersetzt, Quelle vollstaendig; 4192 von 5891 Befehlen gleich (71 %), Text 21824 statt 22092 B; W7p/W7q: Funktionstest im Gast gegen das Original (`asgegen.py`): Symboltabelle und Objektkopf je als ein Feld (Linker haelt Deklarationsreihenfolge nicht), Pass-0-Laengen in `encode`; W7r: Pass-0-Klassengruppen wie Original, `jr $n` nach vorn (Lexer prueft `s_x`), Gast-/tmp mit 500 Inodes; 66 von 75 Eingaben erzeugen bytegleiche `.o` W7s: Operandenfeld `g90b0` als ein Feld wie im Original (4-Operanden-`cpir`), crt0/execle/mcrt0/doprnt bytegleich (gemessen mit `neu.bin`, `wk_w7s.md`); W7t: `neu_c2.bin` uebersetzt 76 von 80 Eingaben bytegleich, die 4 uebrigen liefern wie das Original kein `.o` -- **`as` funktional gleich** auf diesem Testsatz; W7u: Testsatz um 22 Kernelmodule und 8 sh-/mkfs-Module erweitert, alle gemessenen bytegleich (offen: k_sys1/sys2/mbx/daten wegen voller /tmp-Diskette); der Syntaxfehler von `neu.bin` ist mit frischem Bau nicht reproduzierbar (vermutlich veraltetes Binary, `wk_w7u.md`); Befehlsgleichheit 4137/5891; W7i: Objektausgabe, Kodierer-Helfer (11 Funktionen; Zaehlung erfasst ungerufene Funktionen noch nicht); fuer `as` schaden R1/R2/R4 (abgeschaltet) -- Hinweis fuer W10: `as` wurde mit einem c2 gebaut, der diese Formen schon wie der ausgelieferte erzeugt*) in kleinen Schritten (Triage, yacc-Grammatik, Scanner `plzlex`, Codeerzeugung) -- groesste echte Luecke, Voraussetzung fuer W9 und die E-Glieder von `libc.a`.
3. W10 weiter (Schalter im `c2`), dann gemeinsam fuer die Restbloecke von `c1`, `c2`, `cpp` und `as`.
4. W9 Selbsthosting mit beiden Ketten; zuletzt W11 (Herkunft ZEUS/WEGA).

### 5b. Stand und Uebergabe 2026-11-25 (neue Sitzung ab W10aj)

Der laufende W10-Stand steht in Punkt 1 oben (Zeile W10b ... W10ai, W10ai abgeschlossen, je Paket ein Bericht `doc/userspace/wk_w10*.md`).
Mit `xcc` bytegleich: 33 Programme aus W10 plus `od`, `pr`, `ps`, `tar`, `ld`, `cc`; `as` 4140/5891 Befehle.
Regression `c2gegen.py`: ohne Schalter 65/65, je Programm (`xpush`) 60/65 (offen: c21, convert, cpp, ed, passwd).
W10aj erledigt (c2x-Varianten, `wk_w10aj.md`); as_code braucht weiter Schalter `S`.  Schutzabbruch von c2x nur auf dem Host geprueft.
Arbeitsweise: ein Sonnet-Agent zugleich im Worktree, festes Budget an Gastlaeufen je Paket, nach jedem Paket
merge `--no-ff`, `c2x*.bin` nach `mutos8000/userspace/c2/work/bau/` kopieren, `pytest -m "not gast"`, Status hier eintragen, push.

**W10aj (Vorschlag Projektinhaber 2026-11-25): `c2x`-Varianten je Regelgruppe.**  `as` braucht nur die allgemeinen Schalter;
die programmeigenen Gruppen `ld` (`fhij`, ~1 KB), `cc` (`y`, ~1,2 KB) und `c0` (`bl`, ~0,7 KB) belasten nur den Speicher
(as_code liegt an der 64-KB-Grenze, F5).  Umsetzung:
* eine Quelle; Gruppen hinter Compilerschaltern (`C2X_LD`, `C2X_CC`, `C2X_C0`), der Weg ohne Schalter bleibt tokengleich (tokcheck);
* gebaut werden eine schlanke Grundvariante und je Gruppe eine Variante (`c2gegen.py var`);
* `xcc` bleibt unveraendert: die Pipeline (`xcc_usr`, `uspace.py`) installiert je Programmbau die passende Variante unter
  `/usr/lib/c2x` (die usr-Diskette hat nur 4 KB frei, mehrere c2x passen nicht zugleich);
* Schutz: verlangt ein Aufruf einen Schalter, den die Variante nicht enthaelt, bricht `c2x` mit Meldung ab;
* Abnahme: Grundvariante messbar kleiner, `bau as --xcc` mit as_code moeglichst **ohne** Schalter `S`; ld/cc/c0 bytegleich wie bisher;
  Regression 65/65 und `xpush` 60/65.
W10ak erledigt (convert, passwd G mit xcc).  W10am erledigt (cpp G mit xcc, c21 im Modell gleich).  W10an erledigt (c2 mit xcc 4615/4717 Befehle, 3 Funktionen offen).  W10ao erledigt (R48/R62 in c2x, Variante `c2xc1`; c1 mit xcc 7069/7970, Rest liegt in der c1-Quelle wie beim Normalbau, ebenso bei as 4155/5891 -- beides Quellarbeit, W6/W7 fortsetzen).  **W10ap erledigt (`wk_w10ap.md`, Variante `c2xk`, 7 Kernelmodule mit xcc bytegleich; Ganzkernelbau mit `gesamtbau.py --uebersetzen --xcc --boot` **bytegleich**, 230/230, bootet).  **W10aq erledigt (`wk_w10aq.md`): c2 mit xcc BYTEGLEICH (toofar, equop, addsob, findrand in c21.c als Quellform; c2 in `XCC_GLEICH`, 43 Programme; Regression 65/65, xpush 63/65, Stichprobe 9/9).  W10 abgeschlossen**, weiter nach Abschnitt 5c.
Weiter: Abschnitt 5c.

### 5c. Abschluss W10 und naechste Schritte (Entscheidung Projektinhaber 2026-12-03)

**W10 ist mit W10aq im c2x-Kern abgeschlossen (2026-12-03); Punkt 3 (9 Programme) erledigt mit W10ar (2026-12-07): offen bleiben c1, as, adb (Punkte 1, 2 und adb in 3).**  Stand (gemessen): `xcc` + c2x-Varianten bauen im Gast ohne Host-Patch
**43 Programme bytegleich** (`XCC_GLEICH`, mit c2 selbst, `wk_w10aq.md`) und den **ganzen Kernel bytegleich** (`gesamtbau.py --xcc`,
230/230, bootet, `wk_w10ap.md`); c2x ohne Schalter 65/65 gleich dem ausgelieferten c2.  Was offen bleibt, ist keine c2x-Arbeit mehr
(c1, as: auch der Normalbau erreicht das Original nicht) oder Kleinkram; beides geht in eigene Pakete.

Reihenfolge danach:
1. **ERLEDIGT 2026-12-07 (W6n, `wk_w6n.md`): c1 mit xcc BYTEGLEICH (35758/35758 B), 53 von 55 Programmen; offen as, adb.**  (Stand davor:) c1 mit xcc 7069/7970 Befehle, 86 Bloecke; Normalbau auf gleichem Niveau (W6m 7057/7970).
   Rest laut `wk_w10ao.md`: 8 fehlende BSS-Bytes (verschieben ~23 Datenadressen), Blocklage in `cexpr`, `cbranch`, `getree`,
   fehlende `BIT`-Umsetzung in `unoptim` (494C), fremdes `atof`.  Ziel: c1 mit xcc bytegleich (`XCC_GLEICH`).
2. **W7-Fortsetzung: as-Quelle.**  as mit xcc 4140/5891, Normalbau 4155/5891 (`wk_w10ac.md`); as_code nur mit c2x-Schalter `S`.
   *Messung 2026-12-07 (W7v, `bau as --xcc --libc alt`, 411 s, `vergleich as --ist neu_x`):* text 21596 gegen 22092, data 13718 gegen 13706, bss 17724 gegen 17744;
   Befehle 5462 gegen 5891 (429 fehlen), 4140 gleich, 725 Bloecke; nur 3386 von 35798 Byte an gleicher Stelle.  Groesste Luecken: `main` (0030, Original 2468 B, gebaut 2784 B)
   und der Kodierer `encode` (1C0C, Original 4512 B), in der Berichtsliste 136 Bloecke; die Funktionsfolge verschiebt sich dahinter (Original 96, gebaut 89 Funktionen mit `csv`-Rumpf).
   Das ist Quellarbeit an hunderten Stellen (anders als c1, wo 23 Bloecke blieben) -- Vorschlag: je Funktion mit Schnipseln im Gast (Weg W6n, `wk_w6n.md`), zuerst die kurzen Funktionen 1330-1BDA, dann `encode`.
   *Stand 2026-12-07 nach vier Baeuen:* 4216/5891 Befehle gleich, 709 Bloecke, text 21290.  Erledigt: 79 leere yacc-Aktionen entfernt (`main` hat jetzt Originalgroesse 2468 B),
   `cmp8`, `mkopnd`, `labsym` (`switch` statt `if`), `mkpair` (bis auf ein ueberzaehliges `and r3,#%FFFF`, braucht spaeter eine c2x-Regel).  Offen im kurzen Bereich: 0AA8 (+20 B),
   13C8 (Blocklage; Bericht und Arbeitsweg `wk_w7v.md`); danach `encode` (3556 von 4512 B, groesste Luecke) und die Funktionen ab 2DCC.
   *W7w 2026-12-07 (`wk_w7w.md`):* `encode` BEFEHLSGLEICH (4512 B): das Original-`encode` ist unoptimierte c1-Ausgabe (eigenes `noopt`-Modul `as_code.c`,
   Rest nach `as_emit.c`); dazu `segch[]` = "*ATDB" als benanntes Feld (68DC).  text 22246, data 13700 (Original 22092 / 13706); 6564 von 35798 Byte an gleicher Stelle.
   Danach Modulgrenzen aus der Datenlage: setcon..symdump ein Modul (`as_main.c`), symout..clsini zu `as_dir.c`; 31EC = `tracel` ergaenzt.  text 22310, data 13738
   (+32 B: zwei doppelte Fehlermeldungen in `exprdo`/`asmdir`), 4659/5891 matching.  Dann `exprdo` GLEICH, `secdir` bis auf eine c2x-R5-Stelle; 4713/5891, data 13680.
   Dann `yylex` (0AA8) bis auf 4 B Blocklage, R3/R5/R10/R32 fuer as aus (`as` jetzt ganz mit dem ausgelieferten c2), `secdir` gleich; 4756/5891.
   Dann 13C8 und ab 2DCC: `plzlook`, `symdef`, `passini`, `main`, `nodeset` (gehoert zu `as_dir`) gleich; 4858/5891.
   Dann 448A = `tabmsg` (nie aufgerufen, die 26 B Daten), hashfind.. als optimiertes Modul `as_hash.c`, R42 aus: text 22092 und data 13706 = Original,
   5011/5891, 20392 B an gleicher Stelle.
   Dann BSS-Definitionen nach `as_y.c` (ld ordnet Commons nach erster Begegnung): BSS bis `environ` wie im Original, 5521/5891.
   Dann `static` Puffer D0F0/D0FA in `as_main.c` (ld: Commons, dann das `.bss` jedes Moduls): bss 17744 und data = Original, text -2; 5526/5891.
   Dann `inlist`/`iniput` als Quellformen (Zwoelfter Schritt) und c2xas-Regeln D fuer `yylex`/`cpool`/`mkpair` (Dreizehnter Schritt): text 22092 = Original, 33830 von 35798 Byte gleich, 5616/5891;
   Vierzehnter Schritt (Korrektur: der Rest war NICHT nur Daten): `fnvergleich.py fdiff` zeigt Code-Abweichungen; `input`, `cmp8`, `secsel`, `stpush`, `inibyte`, `opclass`, `labsym` als Quellformen, 34358 von 35798 Byte gleich.
   Fuenfzehnter Schritt (2026-12-09): `as_dir.c` war im Original zwei Module (`as_ini.c` ab `zl1`; Zeichenpool-Lage), `zl0` statt `""`, `stderr` in `as_y.c`, Tabellen-Defaults in `encode`, `kwlook`/`iniput`/`symdump`/`opclass` als Quellformen:
   **`as` BYTEGLEICH, 35798 von 35798** (`bau as --xcc --libc alt`), in `XCC_GLEICH` (54 Programme); offen von W7w nur noch das Mergen des Zweigs (`wk_w7w.md`).  Werkzeug fuer spaetere c2-Arbeit (Quellformen, c2x-Regeln ohne Gastlauf): `doc/werkzeugkette/hostc2.md`.
   Ziel: as mit xcc bytegleich.
3. **ERLEDIGT 2026-12-07 (W10ar, `wk_w10ar.md`): 52 von 55 Programmen mit xcc bytegleich; offen c1, as, adb.**  (Auftrag war:) **Die 9 uebersehenen Programme mit xcc bytegleich machen** (Entscheidung Projektinhaber 2026-12-03; Pflicht wie c1, as, adb).
   Sie sind im Normalbau (Original-Kette + Host-c2-Modell) bytegleich, wurden mit xcc aber nie gebaut; ihre c2-Regeln fehlen in c2x:
   cmp (R61/R62), dcheck (R35-R38), dd (R66/R67), getty (R8/R9), icheck (R46-R48), mkfs (R49-R59), mt (ohne Modell gebaut), sh (`xsh`-Gruppe), sync.
   Vorgehen wie W10ak-W10aq: Abstand mit `pipeline.py xccgap` messen, fehlende Regeln als c2x-Gruppe/Variante, Abnahme am echten `bau X --xcc`
   gegen das Original, dann in `XCC_GLEICH`.
   **Gesamtziel:** alle 55 Programme in `PROGRAMME` mit xcc bytegleich (Stand 2026-12-03: 43; offen c1, as, adb und diese 9).
   adb ist noch nicht rekonstruiert (Z8000-Disassembler ohne Quelle, `cmd_s5.md`) und braucht zuerst eine Quellrekonstruktion.
   **ERLEDIGT 2026-12-09 (Plan 59, A0-A5): adb mit xcc BYTEGLEICH (27754/27754 B) -- alle 55 Programme in `XCC_GLEICH`.**
4. **Kleinkram (Restliste W10):**  *K1 2026-12-10 (`wk_k1.md`, Host):* passwd-Punkt war Fehlablesung (`neu_c2_s` bytegleich, R69 feuert), as_code-Punkt hinfaellig (`as_code.c noopt` seit W7w), sync erledigt (W10ar);
   Host-`xdeny` fuer alle Gruppenbuchstaben (`xcc_pruefe_flags`), c2x-Patch vorbereitet (`wk_k1_xdeny.patch`, Gastbau K2); `xpush` ed/mkfs ohne `--spezial`, Host 68/71, cpp.cpp bleibt offen (Schleifenblock `cotoken`, R1/R4/R5-Knotenzahlen);
   R80-R91/R113-R116 nach Lesen eher Regeln als Quellformen (*Annahme*), Schnipsel-Gastlauf K3.
   *K2 2026-12-10 (`wk_k2.md`):* c2x lehnt fremde Gruppenbuchstaben selbst ab (Exit 1); alle 12 Varianten neu gebaut (je +60..96 B), in main `mutos8000/userspace/c2/work/bau` installiert (alte in `vor_k2/`);
   Regression ohne Schalter 72/73 (`sh/fault` unter c2xc1 +9 B, schon vorher so); `xccalle` 55/55 bytegleich, Kernel `gesamtbau.py --xcc` 230/230, bootet.
   *K3 2026-12-10 (`wk_k3.md`):* fuer R80-R91 und R113-R116 keine Quellform gefunden (34 Kandidaten an den getesteten Stellen; die Regelstellen stehen im V7-Text, der Unterschied liegt im aelteren c2); Regeln bleiben; R90 ist eine `x4cnt`-Folge.
   **Punkt 4 damit abgeschlossen** bis auf `xpush` cpp.cpp (Modellluecke ohne Folgen fuer die Bytegleichheit, `wk_k1.md`).
   **Restliste bereinigt 2026-12-17** (Punkte vorher als Liste, Stand je Punkt nach `wk_k1.md`-`wk_k3.md`, `wk_w10ar.md`):
   * `xdeny` fuer `E`, `P`, `1`, `K`: **erledigt** (K2: c2x lehnt fremde Gruppenbuchstaben selbst ab);
   * R80-R91 (ed), R113-R116 (cpp): **erledigt als Regeln** (K3: keine Quellform gefunden, Unterschied liegt im aelteren c2);
   * `bau passwd --libc alt` (635/9124 B): **hinfaellig** (K1: Fehlablesung, `neu_c2_s` bytegleich, R69 feuert);
   * as_code ohne `S`: **hinfaellig** (`as_code.c noopt` seit W7w);
   * sync `libc_alt`: **erledigt** (W10ar);
   * `xpush`-Modell ed.ed: **erledigt** (K1); cpp.cpp: **einziger Rest** -- ein Schleifenblock (`L81` in `cotoken`) im Host-Modell, Knotenzahlen R1/R4/R5.
     Reine Modellluecke des Host-c2: der echte Gastbau (`xcc`) ist bytegleich (55/55).  **Entscheidung Projektinhaber 2026-12-17: wird nicht gemacht** (Aufwand mittel bis hoch, Ueberanpassungsrisiko, kein Nutzen fuer die Bytegleichheit des Originals; Host-Modell bleibt bei 68/71 mit cpp.cpp als bekannter Luecke).  Plan 52 Kleinkram damit abgeschlossen.
5. **W9: Selbsthosting** mit beiden Ketten (Abschnitt 6a Schritt 6): Original-Kette fuer alles, was sie bytegleich baut, angepasste
   Kette fuer den Rest.
   *W9a 2026-12-10 (`wk_w9a.md`):* `usr`/`cmd`-Diskette aus den im Gast gebauten Binaries (`w9.py`, Haken `MUTOS_USR_DISK`): Kernel 230/230 bytegleich + Boot, sh/ed/ls `--xcc` bytegleich (Diskette A und B mit eigener libc.a: 111/140 Glieder G); ohne `--xcc` Original-libc == B-libc (ls/ed/od); offen: `xccalle` 55/55 mit Diskette B.
   *W9b 2026-12-10 (`wk_w9b.md`):* auch `root`-Diskette mit den 11 Gast-gebauten Root-Programmen (`MUTOS_ROOT_DISK`); **`xccalle` 55/55 BYTE-IDENTICAL** mit root + usr B + cmd; Kernel 230/230 bytegleich + Boot; libc: die 29 nicht-G-Glieder sind in Text/Daten/BSS/Relokation gleich, nur Symboltabellen verschieden (`w9_libc.py`) -- **W9 erledigt**.
   *W9c 2026-12-11/12 (`wk_w9c1.md`..`wk_w9c2e.md`, `doc/mutos_io/mkern.md`, Baubuch `doc/from_scratch/`):* ganzes System **nur im Gast**
   mit drei Laufwerken (A=/usr, B=Arbeit auf /tmp, C=root), libc_alt, xcc und alle c2x-Varianten im Gast gebaut, Uebergaben per Tausch
   von A; Kernel im Gast gebaut (`kbau.py`) und mit dem UDOS-Werkzeug **MKERN** ohne Wirt auf die Ladediskette.  Gesamtlauf am Stueck
   2026-12-12 (`w9c.py alles`): **55/55 bytegleich, Kernel bytegleich, Boot ok**; 41 Boots, 196 Diskettenwechsel, 77 Disketten,
   55,2 h Maschinenzeit (`w9c_zaehlen.py`).  Offen (Baubuch 8.4): Rueckschreiben auf Systemdisketten im Gast, MKERN-Installation ohne Wirt,
   echte Hardware.  **W9c erledigt.**
   *W9d 2026-12-12 (`wk_w9d.md`, Baubuch Kapitel 9):* **Systemdisketten from Scratch erledigt.**  `root usr cmd bin cc1 cc2` entstehen im Gast aus leeren Rohlingen (`mkfs`, `mkdir`, `mknod`,
   `cp`, `chmod`, `chgrp`; `tools/userspace/w9d.py`), kein Robotron-Kompilat und keine Robotron-Diskette als Vorlage; eigene `libc.a`/`crt0.o`/`mcrt0.o` im Gast (140 Glieder: 110 bytegleich, 28 nur Symboltabelle,
   `popen`/`system` R130).  Header als Quellen `mutos8000/userspace/include/` (14), Konfigurationsdateien als Vorlagen `mutos8000/userspace/systemsatz/vorlagen/`.  Vergleich je Diskette gegen das Original: **0 Fehler** (erklaerte Unterschiede: mtab/utmp leer,
   libc.a, crt0/mcrt0, mtime, Zylinder 0).  **Befund**: die Originaldisketten enthalten kein `chgrp` (V7 hat es in `/bin`, `chown` behaelt die gid); als **Bauhilfe** wird V7-`chgrp` im Gast gebaut (`w9c.py chgrp`, Job in `alles`) und setzt die gid wie auf den Originalen;
   es kommt nicht auf den neuen Satz (kann auf `cmd` kopiert werden).  nroff nicht Teil dieses Bauvorhabens.  Funktionsnachweis und Zahlen: **Endgueltig: 55 von 55 in einem Lauf** mit dem fertigen Satz und der korrigierten `libc.a` (2026-12-12, `alles --jobs 6 --neu`, Wanduhr 6603 s, Kernel bytegleich, Boot-Test ok; 42 Boots, 197 Wechsel, 54,5 h Maschinenzeit nach `w9c_zaehlen.py`).  Vorher: 54 von 55 in einem Lauf (`alles --jobs 6 --neu`, Wanduhr 9381 s, Kernel bytegleich, Boot-Test ok) mit der ersten `libc.a` (`popen`/`system` ohne R130); `tar` war 2 Byte verschieden (Dateioffset 6599 und 6601: `0xF9` statt `0xF7`/`0xF5`, Operanden zweier `inc SP,#n`-Befehle, das Muster von R130 -- `tar` linkt `system` aus der neuen `libc.a`).  Nach der Korrektur der libc (9.9) und dem Neuanlegen von `usr`/`cc2`: `alles --nur gruppe_tar2` mit dem neuen Satz: **`tar` BYTE-IDENTICAL** (Wanduhr 2202 s).  Die uebrigen 54 Programme linken weder `popen` noch `system` (sonst waeren sie ebenfalls verschieden gewesen; sonst unterscheiden sich die beiden `libc.a` nur in diesen zwei Gliedern), ihr Ergebnis gilt deshalb auch fuer die korrigierte Bibliothek (*abgeleitet*).  Aufruf: `MUTOS_USR_DISK=.../neu_usr.hfe MUTOS_ROOT_DISK=.../neu_root.hfe MUTOS_CMD_DISK=.../neu_cmd.hfe MUTOS_BOOT_DISK=.../lade.hfe python3 -I tools/userspace/w9c.py alles --work W --jobs 6 --neu`.
   *W8b (Auftrag Projektinhaber 2026-12-12, Start nach W9d): `libc.a`, `crt0.o`, `mcrt0.o` bytegleich.*  W8 (`wk_w8.md`) liess 29 Glieder
   offen (24 E: Werte der `~f`-/Abschnittssymbole, vermutlich aelterer `as`-Stand; 5 A: `fltpr ecvt atof frexp ldexp` nur als Datenwort-
   Quellen, Symboltabelle verschieden) sowie `crt0.o`/`mcrt0.o` (E); die Abhaengigkeit an W6/W7 wurde nach deren Abschluss nicht wieder
   aufgenommen.  Vorgehen: mit der heutigen Kette neu messen; `~f`-Regel des aelteren `as` als Bauvariante/Schalter (wie `c2x`);
   echte Quellen fuer die 5 A-Glieder; Archiv im Gast mit `ar` in Originalreihenfolge.  Ziel: `libc.a` (71914 B), `crt0.o`, `mcrt0.o`
   **bytegleich**, im Gast gebaut; danach W9d-Satz mit dieser libc neu erzeugen und vergleichen.  Danach W11.
   *W8b erledigt 2026-12-12 (`wk_w8b.md`, Branch `us-wk-w8b`)*: **`libc.a` bytegleich** (71914 B, 140 Glieder samt Koepfen) im Gast; `~f`-Regel = Bauvariante `asx` (`as_ini.c`, `-DASX`, 2 Byte Unterschied zum `as`, w9c-Job `instage_asx`); `fltpr frexp ldexp` als Befehlsquellen,
   `ecvt atof` in Compilerausgabe-Form (`c1` stirbt im Gast mit SIGILL, wohl EPA im Emulator); Gliedtermine `libc.dates` + `settime` + `ar q`.  Neue `usr`/`cc2`: `w9d.py vergleich` 0 Fehler, `w9c.py alles` **55/55**, Kernel ok.
   **`crt0.o`/`mcrt0.o` bytegleich (W8c 2026-12-15, `wk_w8c.md`)**: auf Entscheidung des Projektinhabers als **ANNAHME**-Regel in `asx` (Modul endet in `$SECTION` -> Abschnittssymbole = Gesamtgroesse; Belege nur crt0/mcrt0 gegen 140 libc-Glieder); im Gast gemessen: `crt0.o`, `mcrt0.o`, `libc.a` gleich den Originalen, `w9c.py alles` 55/55, Kernel ok.  Der Standard-`as` bleibt unveraendert.
6. Danach W11 (Herkunft; Befunde System III in cpp: `dodef`-`putc`, `cpy.y` `$2`).

## 6a. W10: Original- und angepasste Werkzeugkette (Auftrag des Projektinhabers 2026-11-18)

**Ziel:** Alle Teile des Systems bytegleich **im MUTOS-Gast** bauen, ohne Zwischenergebnisse (`.s`) auf dem Linux-Host zu patchen.

**Zwei Werkzeugketten nebeneinander:**
1. **Original-Werkzeugkette** -- die rekonstruierten, bytegleichen `cc c0 c1 c2 as ld` (+ `libc.a`, `crt0.o`).  Bleibt unveraendert; sie ist das Rekonstruktionsziel.
2. **Angepasste Werkzeugkette** -- daneben, unter eigenen Namen (die Originale werden nicht ersetzt):
   * ein **modifizierter `cc`** (Name *Annahme*, z. B. `xcc`; 8-Zeichen-Grenze beachten) mit einem Parameter, der waehlt, ob der unveraenderte bytegleiche `c2`
     oder ein **modifizierter `c2`** (z. B. `/usr/lib/c2x`) laeuft, und der dessen Schalter durchreicht;
   * der **modifizierte `c2`** aus unserer `c2`-Quelle (W5) mit **Schaltern**, die das Verhalten aelterer c2-Staende nachbilden.  Ohne Schalter verhaelt er sich
     wie der ausgelieferte `c2`.

**Begruendung (gemessen, `wk_w5e.md`, `wk_w6.md` Teil 14):** die Originale wurden mit einem aelteren c2-Stand gebaut als dem ausgelieferten -- auch `c2` selbst, `cpp`
und Teile von `c1`; ihre Restbloecke (Blockanordnung, `JR`/`JP`, fehlende `BIT`-Umformung) erklaert keine Quellform.  Bisher bildet das Regelmodell auf dem Host
(`uspace.c2_emu_s`, R1-R133, programmgebundene Saetze) diesen Unterschied als Textersetzung nach.

**Schritte (je klein, mit Gegenprobe):**
1. Regeln nach gemeinsamem Auftreten ueber die Programme gruppieren (`mutos8000/userspace/c2/gegenprobe_regeln.tsv`) -> Hypothese, wie viele c2-Staende/Schaltergruppen es gibt;
   programmgebundene 1-Stellen-Regeln auf Ueberanpassung pruefen (erklaert eine Quellform sie doch?).  Die Zahl der noetigen Schaltergruppen ist selbst ein Herkunftsbefund (W11).
2. Erste Schaltergruppe in die `c2`-Quelle (allgemeine Regeln R1-R10 u. a.); Abnahme: fuer alle Module der Gegenprobe liefert `c2x` mit Schalter dasselbe `.s`
   wie ausgelieferter `c2` + Regelmodell (`tools/userspace/c2gegen.py`).
3. `xcc` aus unserer bytegleichen `cc`-Quelle ableiten (Parameter, Pfad zu `c2x`, Schalter durchreichen); die bytegleiche `cc`-Quelle bleibt unveraendert daneben.
4. Gast-Bauweg in der Pipeline (Variante neben `neu_c2`/`neu_c2_s`): Bau mit `xcc` und den Schaltern des Programms, **kein** Host-Patch; an einem Programm vorfuehren,
   dann alle G-Programme; Regelmodell bleibt als Pruefung (beide Wege muessen dieselben Bytes liefern).
5. Weitere Schaltergruppen und programmgebundene Saetze; zuletzt `c2`, `cpp`, `c1` selbst bytegleich mit `xcc` bauen (Henne-Ei: `c2x` wird mit der Original-Kette
   gebaut, muss dafuer nur richtig arbeiten, nicht bytegleich sein).  Kernelregeln K1-K6 einbeziehen.
6. Abnahme W9 (Selbsthosting) mit beiden Ketten: Original-Kette fuer alles, was sie bytegleich baut; angepasste Kette fuer den Rest.

*Stand 2026-11-18:* Schritt 1 erledigt (`wk_w10a.md`, `tools/userspace/c2gruppen.py`): **keine** einzelne Kette aelterer Staende (24 widerspruechliche Regelpaare), sondern
weitgehend unabhaengige Schalter; Vorschlag 9 Gruppen (`-xpush` R1, `-xcmpmem` R4 -- zusammen rund 400 der 774 Stellen --, `-xhzero`, `-xcopyprop`, `-xtestmem`, `-xexts`,
`-xjrange` mit Blockanordnung, `-xsh`, `-xdjnz`) plus Rest; 80 von 94 Regeln greifen in genau einem Programm, Ueberanpassungskandidaten benannt.
Vor Schritt 2: pruefen, dass unsere `c2`-Quelle (W5, 98 % befehlsgleich) als Optimierer **funktional** gleich dem ausgelieferten arbeitet (gleiche `.s` fuer alle Module).

**Ablage:** Quellen der angepassten Kette im Repository auf `main` (sie sind Werkzeug der Rekonstruktion, aendern kein Original); Abweichungen gegen die bytegleiche
Quelle je Stelle kommentiert.  Installation im Gast unter eigenen Namen auf einer eigenen Platte oder neben den Originalen -- die Originaldateien bleiben unangetastet.

## 6b. W11: Herkunft der Z8000-Portierung (Auftrag des Projektinhabers 2026-11-18)

**Frage:** Wer hat den V7-Compiler auf den Z8000 portiert -- der MUTOS-Hersteller selbst, oder stammt die Portierung (`c0`/`c1`/`c2`/`as`, Codetabellen,
Abschnittsdirektiven) aus einer aelteren Z8000-UNIX-Linie?

**Gemessen bisher (W0-W6):** MUTOS-`c1` ist V7-`c1` mit neuer Codeausgabe und neuen Tabellen im V7-Format (`cvopt`), `c2` ein V7-Geruest mit Z8000-Befehlstabelle,
`c0` fast reines V7, `as` kein V7 (yacc-Parser).

**Einordnung (Recherche des Projektinhabers, 2026-11-18):** Zilog **ZEUS war urspruenglich ein V7-System**; erst spaeter wurde daraus ein System-III-System,
und davon ist WEGA (P8000) abgeleitet.  Eine direkte Abstammung MUTOS <- WEGA ist damit unwahrscheinlich, eine **gemeinsame Vorlage** aber naheliegend:
der Z8000-Compiler der **fruehen V7-Fassung von ZEUS** (ein Vorgaenger von WEGA), aus dem sowohl MUTOS als auch die spaetere ZEUS/WEGA-Werkzeugkette stammen koennten.
Arbeitshypothese (*Annahme*, zu pruefen): MUTOS-`c0`/`c1`/`c2`/`as` = ZEUS-V7-Werkzeugkette (ggf. angepasst); WEGA traegt deren weiterentwickelte Fassung.
Die Quellenlage (Versionen, Jahre, erhaltene ZEUS-V7-Binaries oder -Handbuecher) ist noch mit Belegen festzuhalten.

**Vorgehen (Entwurf):**
1. Recherche: ZEUS-Versionsgeschichte (V7-Fassung, Uebergang zu System III), erhaltene Binaries/Handbuecher der V7-Fassung, andere fruehe Z8000-V7-Portierungen;
   Ergebnis mit Quellenangabe, Vermutetes markiert.  Findet sich eine ZEUS-V7-Werkzeugkette, ist sie der wichtigste Vergleichspartner (vor WEGA).
2. WEGA-Werkzeugkette (https://github.com/OlliL/P8000, lokale Kopie **ausserhalb** des Repositorys, nichts kopieren -- `original/wega/README.md`):
   Zeichenketten, Fehlermeldungen, Funktionsreihenfolge, Codetabellen (Format, Musterbuchstaben, Eintragszahlen), Assembler-Dialekt (`as_dialekt.md`),
   Abschnittsdirektiven (`$DATA`, `$SECTION`, `$CODE`), Registerkonvention, `c2`-Befehlstabelle -- je Pass gegen MUTOS vergleichen.
3. Gemeinsamkeiten ueber V7 hinaus (gleiche Z8000-spezifische Funktionen, gleiche Tabellenzeilen, gleiche Meldungen) sprechen fuer eine gemeinsame Vorlage;
   Unterschiede in den maschinenabhaengigen Teilen fuer unabhaengige Portierungen.  Ergebnis als Verwandtschaftstabelle je Pass, gemessen vs. *Annahme*.
4. Falls ein frueher Z8000-V7-Compiler auftaucht: derselbe Vergleich; ggf. erklaert er den **aelteren c2-Stand**, mit dem die MUTOS-Originale gebaut wurden (`wk_w5e.md`).

**Stand 2026-12-15 (W11 gefahren, ohne Gastlauf):** Bericht `doc/werkzeugkette/w11_herkunft.md`, Skript `tools/herkunft/w11_vergleich.py`.
`c2`: gemeinsame Z8000-Vorlage mit lcc-`lpopt` (optab-Folge 32 gemeinsame Mnemoniks, V7 nur 10; gleiche Opcodes `CBR 2 JMP 4 JSW 5 LABEL 6 DLABEL 7`), Urheber unbelegt (ZEUS bleibt *Annahme*);
`cpp`: V7-`cpp` mit System-III-Korrekturen (`$2`, `putc`, `enterf==1`), lcc folgt dem spaeteren System-III-Stand; `c0`/`c1`/`ld`/Objektformat/Aufrufkonvention: unabhaengig von lcc (PCC, COFF, Register-Argumente);
`as`: gleiche Sprache PLZ/ASM, gleiche Abschnittsnamen im WEGA-libc, Quelle nicht vergleichbar; `cc`, `ar`: V7.  Offen: ZEUS-V7-Quelle, Richtung der Ableitung bei `c2`.

Nicht-Ziel: nichts aus WEGA/System III in die MUTOS-Quellen uebernehmen (Grundsatz "MUTOS bleibt V7"); WEGA ist nur Vergleichsmaterial.

## 6. Risiken und offene Fragen

* **yacc-Stand** (W2/W7): erzeugt V7-yacc die Original-Tabellen?  Wenn nicht: welcher yacc dann (Zilog-Werkzeugkette?), und reicht die generierte `.c` als belegte Quelle.
* **`as` passt nicht in `SMALL`-yacc**: bei `out of space` die Grammatik nicht aendern, sondern messen und berichten.
* **Bau der grossen Passe im Gast**: Zyklusgrenze (`lex` mit `-O` brach nach 18e9 Zyklen ab, E3d) und `symbol table overflow` in `as` (`dc`, E3c) -- Teilung in
  mehrere Dateien ist hier **keine** freie Wahl, sondern muss der Originalaufteilung folgen (Karte).
* **Gleitkomma** in `c0`/`c1` (Konstantenfaltung `double`): ob die ausgelieferte `libc.a` den Gleitkommateil enthaelt, ist bei `init` als fehlend gemessen (Stub `ffltpr`).
* Die Hippe-Sammlung (`original/hippe-v7/lib/c2`) ist ein PDP-11-Binary: nur Vergleich, nie Urheber.

## 7. Stand

*2026-11-17:* W0 erledigt (`wk_w0.md`), W1 `cc` und W3 `ld` **G** (`wk_w13.md`), Regression gleich.  W4 `c0` **G** (`wk_w4.md`).  W2 `cpp` **A** (`wk_w2.md`): 13 Restbloecke sind Codeanordnung des alten c2 -- G erst mit der c2-Quelle (W5).  Der Gast-yacc erzeugt die cpp-Tabellen wortgleich (gutes Zeichen fuer W7 `as`).  W8 `libc.a` (`wk_w8.md`): 111 von 140 Gliedern G, 24 E, 5 A; die ausgelieferte `libc.a` braucht **kein** c2-Modell (Stolperstein 1 betrifft nur `libc_alt`).  W5 `c2` (`wk_w5.md`, auf `main`): `c20.c` und `rmove` befehlsgleich, 4609/4717 Befehle, 28 Bloecke Blockanordnung.  W5e Gegenprobe erledigt (`wk_w5e.md`): Originale nicht mit dem ausgelieferten c2 gebaut; 82/94 Regeln bilden einen aelteren c2-Stand nach.  Offen bei c2: Blockanordnung (Hypothese `codemove`/`backjmp`, ungeprueft).  W6 `c1` (`wk_w6.md`, Zwischenstand auf `main`): Karte sauber, Codetabellen ueber `table.s` + `cvopt_z8k.py` bytegleich, Bau bindet (`link.txt`), `c10.c` vollstaendig (`cexpr`, `doinit`, `sreorder` aus dem Binary, W6d), Abschnittsausgabe `fphead`/`fptail` in c12; `c11.c` rekonstruiert (W6e/W6f, Reste in `dcalc`, `cbranch`, `pname`); `c12.c` vollstaendig, `c13.c` Daten (`opdope`/`opntab` 139 Eintraege, Z8000-`instab`/`branchtab`), alle 200 Zeichenketten an Originaladresse (W6g-W6i); 7057 von 7970 Befehlen gleich, 90 Bloecke, Daten gleich gross, BSS 8 B kurz (nach W6m); die Restbloecke sind ueberwiegend Effekte des aelteren c2-Standes (Teil 14) -> W10 (2026-11-18).  Offen: Restbloecke (`getree` 50, `lconst`, `unoptim`, `optim`, `acommute`, `cbranch`, `dcalc`, `pname`), libc-Teil Daten +8/BSS -4, W7 `as`, W9.

## 8. Naechster Schritt (urspruenglich)

W0 (Triage) als erster Agentenauftrag; danach Aufteilung W1-W5, W8 je nach W0-Befund.
