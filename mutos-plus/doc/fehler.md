# Fehlerliste und Bauwege auf `mutos-plus` (Plan 53 B0)

Stand 2026-12-12, Branch `mutos-plus` (HEAD `03f73cf`, Arbeitsbaum sauber).  AP B0 aus `doc/plan/53_fehlerbereinigung.md` §5.  Nur Lesen und Messen auf dem Host, **kein Gastlauf**.
Aussagen sind *gemessen* (mit Befehl), *abgeleitet* (mit Fundstelle) oder *Annahme*.  Groessen und Funktionstests je Programm: `mutos-plus/doc/compilerprofile.md`.

Namensfalle: die Bezeichnungen F1..F8 hier sind die aus `doc/system/bekannte_fehler.md` (Fehler im Originalcode).  `mutos-plus/doc/abweichungen.md` und `mutos-plus/doc/formatieren.md` benutzen
`F1`..`F5` auch fuer die Schritte von Plan 57 (Formatieren); das sind andere Dinge.

## 1. Fehler F1..F8: Status auf `mutos-plus`

Pruefung: Quelltext am 2026-12-12 gelesen (`rg`), keine Fehlerbehebung ausser den unten genannten im Baum.  "Test" heisst: ein Test, der den Fehler **ohne** Behebung zeigt (Forderung der Abnahme B1).

| Nr | Fehler | Status | Fundstelle (heute) | Vorhandener Test |
|---|---|---|---|---|
| F1 | `c2` `opsetup()`: `ophp > &ophash[OPHS]` statt `>=` (ein Wort hinter `ophash`) | **behoben** (B1a, 2026-12-12; `>=` in `opsetup`; *gemessen*: der Fehler hat `ldir` aus der Tabelle verloren) -- Test `tests/test_c2_fixes.py` | `mutos-plus/userspace/c2/c20.c` `opsetup` | keiner.  Nebenwirkung belegt in `doc/werkzeugkette/hostc2.md` Abw. 4 (ohne `-fno-zero-initialized-in-bss` weicht c2x am Host in 16/71 Paaren ab) und im Kommentar `c20.c:113-117` (Umgehung: alle `xfl*`, `xtb`, `xih` mit Initialisierer in `.data`) |
| F2 | `c2` `retopt()`/`iterate()` lesen ueber Nullzeiger | **behoben** (B1a; Nullpruefungen in `iterate`, `retopt`, `dualop`, `equstr`) -- Test `tests/test_c2_fixes.py` (roher Bau stuerzt ab) | `mutos-plus/userspace/c2/c20.c:1248` (`iterate`), `:1524` (`retopt`); `dualop`/`equstr` nach `hostc2.md` Abw. 3 | keiner; der Host-Test `tests/test_hostc2.py` laeuft nur mit dem Schutz in der Kopie |
| F3 | `as` `main`: `char loc2[3202]` auf dem Stapel, nicht geloescht | **behoben** (B1a; `loc2` wird in `main` geloescht) -- Test `tests/test_as_f3.py` (indirekt: Host-Sonde, kein Gastlauf mit schmutzigem Stapel) | `mutos-plus/userspace/as/as_main.c` `main` | keiner; im Gast verdeckt, weil der Kernel beim `exec` das Segment loescht (`mutos-plus/kernel/c/sys1.c:304`, gelesen) |
| F4 | Kernel `ttyinput`: Fehlcode des alten `c2` (Regel K6, `t_xstate ^= XPAGE`) | **behoben** durch Bau ohne c2-Modell (`mutos-plus/doc/abweichungen.md` Zeile 1, `mutos-plus/kernel/c/tty2.c`) | -- | kein eigener Test auf der Fehlerwirkung (*gemessen*: `rg XPAGE tests tools/plus` findet nur `test_kernel_c2_modell.py`, `test_header_layout.py`: Modell/Layout, nicht das Plus-Verhalten) |
| F5 | Kernel `sbreak()`: keine Pruefung Halde gegen Stapel | **behoben** (B1b, 2026-12-12; `-DPLUSCFG`: kein Wachsen ueber Benutzer-SP - 512 B, `ENOMEM`) | `mutos-plus/kernel/c/sys1.c` `sbreak` | `mutos-plus/userspace/kregress/src/kbrk.c` (Test `brk`, Stufe 2; rot ohne Behebung) |
| F6 | `c2` `addsob()` liest `refc` eines nie gesetzten `dec`-Knotens (djnz-Entscheidung haengt vom Haldeninhalt ab) | **behoben** (B1a; die `refc`-Pruefung in `addsob` entfaellt, `toofar(p1,1)` lehnt Vorwaertssprung ab) -- Test `tests/test_c2_fixes.py` | `mutos-plus/userspace/c2/c21.c:572` (`addsob`); die V7-Nummerierung `p->refc = ++t` steht in `jumpsw()` (`c21.c:451-461`), das im MUTOS-c2 nie aufgerufen wird (`c20.c:714`) -- Behebung also: `jumpsw()`-Schritt oder `refc = 0` in `input()` (Vorschlag aus `bekannte_fehler.md` F6) | keiner; `hostc2.md` Abw. 1: eine Stelle in `sh/fault` (djnz Gast, `dec;jr ne` Host) ist dieser Fehler |
| F7 | Kernel `smount`: Puffer ueberleben `umount` (Diskettenwechsel liefert alten Superblock) | **behoben** (`binval(dev)` in `smount`, nur mit `-DPLUSCFG`: `mutos-plus/kernel/c/sys3.c:195`, `mutos-plus/kernel/asm/Makefile` baut `bio.o`, `sys3.o` damit; `abweichungen.md` K6.2c) | `mutos-plus/kernel/c/sys3.c`, `bio.c` | `tests/test_plus_cpa_k62c.py` (zeigt es am K6.1-Kernel ohne Fix); Plan-60-Test `mntf7` zeigt es am Original **nicht** (`kregress.md` §10) |
| F8 | `wakeup()` (V7): Suche nach `setrun` am gemerkten Nachfolger, nicht am Kettenkopf | **behoben** (`mutos-plus/kernel/c/slp.c:132`, `-DPLUSCFG`; `abweichungen.md` 54d) | `mutos-plus/kernel/c/slp.c` | statisch `tests/test_plus_selbstbau.py::test_54d_wakeup_neu_von_vorn`; im Gast Plan-60-Job `la` ist ohne Fix rot (`kreg-f8`, `kreg-f8lage`: "Haenger bei la_swap", `kregress.md` §10, R7) |

Zusammenfassung (Stand B1b, 2026-12-12): **behoben** F1, F2, F3, F6 (Werkzeuge, B1a), F5 (Kernel, B1b) und F4, F7, F8 (Kernel); **offen** aus B1 nichts.
F1, F2, F3 und F6 haben seit B1a je einen Test (`tests/test_c2_fixes.py`, `tests/test_as_f3.py`; F3 nur indirekt).  Folgearbeit zu F5: Plan 53 B2a (Speichermangel in den Programmen).

### Von F5 nicht abgedeckt (Befund B1b, *abgeleitet* aus den Quellen)
* **Stapel waechst in die Halde:** ohne Speicherverwaltung gibt es keinen Trap; `grow()` (`sig.c`) ist leer, `sendsig` legt den Signalrahmen ungeprueft ab.  Nach einem angenommenen `brk` sind nur 512 B (abzueglich Rundung) sicher frei.  Im Kernel nicht allgemein behebbar.
* **`exec` mit data + bss ueber FF00H:** `getxfile` rechnet `btoc` in 16 Bit, `ds` wird 0, `estabur` laesst das Programm durch (`sys1.c`).  Nicht behoben, nicht gemessen.
* **`libc` `sbrk`:** `alter Break + Zuwachs` laeuft in 16 Bit ueber; der Kernel sieht dann eine kleine Adresse (Verkleinern) und meldet Erfolg.  Nicht behoben (Bibliothek).

### Weitere Fehler, die Plan 53 nicht numeriert
* `bekannte_fehler.md` §2 (Rekonstruktionsfehler, nicht Original): behoben (W7p, W7q, W7s, W10c, W10d).
* `bekannte_fehler.md` §4 "noch nicht untersucht": `c1`, `cpp`, `c0`, `sh`, `ed`, `tar` nur auf Bytegleichheit geprueft -- das ist die Aufgabe von B3.
* `mutos-plus/doc/kregress.md` §6.5/§11: offene Plan-60-Punkte (ninode-Ursache, F7 am Original nicht sichtbar, F8 + Auffuellung 2/16/64/256 nicht gemessen).
* `tail -2` ohne Schlusszeilenumbruch gibt im Gast eine Zeile zuviel aus (`doc/userspace/README.md` "Offen"); nicht gegen V7/Compilerfehler abgegrenzt.

## 2. Fehlerklassen aus Plan 53 §7: Stand der Abdeckung

| Klasse | Inhalt | bekannte Faelle | Test/Suche heute |
|---|---|---|---|
| 1 | Schreiben ueber Feldgrenzen in Nachbarn | F1 | keine systematische Suche (B3) |
| 2 | Verlass auf Nachbarschaft getrennter Variablen | `as` dreimal (W7p, W7q, W7s; `bekannte_fehler.md` §2) | behoben, kein Test |
| 3 | Lesen ueber Nullzeiger | F2 | Host-Bau mit Nullschutz in der Kopie |
| 4 | Uninitialisierte Felder, durch `exec`-Loeschen zufaellig 0 | F3 | keiner |
| 5 | Feste Adressen in Bibliotheks-/Programmcode | `libc_alt` (W10c/d), `ps`-Adressen (Plan 47 P2) | `tests/test_userspace_libc_alt.py` (Rundlauf) -- sagt nur, dass die Glieder bytegleich sind |
| 6 | Compilerfehler, die falschen Code erzeugen | F4 (Kernel `c2`) | Bau ohne Modell; B3 vergleicht `o` gegen den ausgelieferten c2 |
| 7 | Reihenfolgefehler in Kernel-Listen, erst bei anderer Lage sichtbar | F8 | Plan 60 `la`, Lagevarianten (`kregress.md` §10) |
| 8 | Heap gegen Stapel ohne Meldung | F5 | behoben beim Wachsen der Halde (Test `brk`); Stapel in die Halde bleibt offen (unten) |

## 3. Bauweg je Programm auf `mutos-plus`

Quelle der Angaben: `tools/userspace/pipeline.py` (`XCC_GLEICH`, `XCC_VARIANTE`, `C2_AUS`), `tools/userspace/c2gegen.py` (`PROGRAMM_VARIANTE`, `c2x_flags`), `userspace/*/link.txt`, `mutos8000/userspace/libc_alt/*`;
die Zeilen unten stammen aus `tools/plus/groessen.py` (`bauweg_orig`), *abgeleitet* aus diesen Tabellen (kein Bau ausgefuehrt).

**Gemeinsamer Bauweg der 55 Originalprogramme** (`python3 -I tools/userspace/pipeline.py bau NAME --xcc --libc alt`, sh mit `--variante v7fix`; Ergebnis bytegleich zum Original, `vergleich NAME --ist neu_x`):
`xcc` (modifizierter `cc`, `mutos-plus/userspace/cc/work/bau/xcc_c2_s.bin`) ruft **`c2x`** (unser c2 mit `-DC2X`-Regeln, Variante je Programm) mit Buchstaben `-X<...>`; `c2x` ohne Buchstaben == Standard-c2 (Host 71/71).
Das ist die **Nachbildung der aelteren c2-Staende** des Originals (Plan 53 §2.1), nicht das Profil `o` (Plan 53 §3).  c2-Stand: **unser c2 ohne F1/F2/F6-Behebung** (F1 durch Daten-Initialisierer umgangen).
Alle Programme linken `userspace/libc_alt/NAME/libc_alt.a` (aus den Originalabbildern zurueckgewonnene Glieder, ohne Gleitkomma; `libc_alt.md`); `sh`, `sync`, `getty` ergeben mit der Disketten-`libc.a` dieselben Bytes (README Plan 42-44).
Regelsatz = Buchstabenmenge von `c2gegen.c2x_flags` (Gruppen minus `C2_AUS`); `Std-Satz` = `pcmzkwWs73tr546eandgoquv`.

| Zahl | Variante und Buchstaben | Programme |
|---|---|---|
| 28 | `c2x`, Std-Satz | echo wc cat size chmod chown clri ln mkdir mknod rmdir pwd kill who stty umount mount init login ls mv ncheck nm ar cp date strip passwd |
| 4 | `c2xc1`, Std + `1 2` | cmp dcheck icheck getty |
| 2 | `c2x`, `-Xuv` (fast alle Regeln aus, `C2_AUS`) | pstat ps |
| 1 je | `c2x` mit Teilsatz | rm (`-XmzkwWs73tr46eandgoquv`), df (`-XmzkwWs73tr546eandgoquv`), hex (ohne `z`), od (ohne `3`), pr (Std + `T`), tar (`-Xv`) |
| 1 | `c2x`, ohne `-X` | mt (ohne Regeln, `--ist neu`) |
| 1 je | programmgebundene Variante | ld `c2xld` (`...fhij`), cc `c2xcc` (`-Xy`), c0 `c2xc0` (`-Xbl`), adb `c2xc0` (`-Xb`), convert `c2xcv` (`...V`), ed `c2xed` (`...E`), cpp `c2xcpp` (`...P`), as `c2xas` (`-XmkwWs76andgoquv`), mkfs `c2xc1` (Std + `M`), dd `c2xc1` (Std ohne `3`, + `12`) |
| 1 je | `c2xc1` / `c2xhz` ohne `-X` | c1 (`c2xc1`, alle Regeln aus, `C2_AUS`), c2 (`c2xhz`, alle Regeln aus) |
| 1 | `c2xc1 -XH`, Quelle `v7fix` | sh |
| 1 | `c2x`, Std-Satz | sync |

* **`noopt`** (Module ohne `-O`): nur `as`: `as_y.c`, `as_code.c`, `as_tab.c` (`mutos-plus/userspace/as/link.txt`).  Sonst bei den Originalen keines (`rg noopt userspace/*/link.txt`, *gemessen*).
* **libc**: `libc_alt` bei allen 55 (jedes Verzeichnis hat `libc_alt.a`).
* **Mehrdatei-Programme** (`userspace/NAME` als Verzeichnis, Stufenbau ab 20000 B Quelle): `sh adb as cpp c0 c1 c2`.
* **Zeitaufwand** (README/`CLAUDE.md`): kleines Programm 2-3 min, `ed`/`c0` 6-8 min, `c1` ~13 min, `as` 411 s (`bau as --xcc`, Plan 52 W7v).

**Werkzeugkette selbst.**  `cc c0 c1 c2 as ld cpp` nach der Tabelle oben mit `xcc`.  `crt0.o`, `mcrt0.o`, `libc.a` (`mutos-plus/userspace/libc`, 140 Glieder, 111 G/24 E/5 A, nicht als Ganzes G) getrennt (`wk_w8.md`).
Selbstbau im Gast: `mutos8000/userspace/w9`, `mutos8000/userspace/w9c` (Plan 52 W9a-W9c: Disketten aus gast-gebauten Programmen; `xccalle` 55/55 und Kernel 230/230 bytegleich, `doc/userspace/wk_w9b.md`, *dort gemessen*, hier nicht wiederholt).
c2x-Varianten: zwoelf (`c2gegen.VARIANTEN`), lokal gebaut unter `mutos-plus/userspace/c2/work/bau/` (nicht eingecheckt).

**Ergaenzungen (59, `userspace/ergaenzung/*`).**  Gast-`cc` mit den Flags aus `erg.json`: **ausgelieferter `c2`**, ausgelieferte `libc.a`, `-O -s`; keine Regelgruppen, kein `xcc`.
Ohne `-O` (Profil `n`): `lex` (`-DSMALL -s`), `bc` (`-s`), `dc` (`-s`).  Mehrdatei: `dc` (3), `fsck` (3), `lex`, `yacc`, `vmake`.  Die eingecheckten Bauten (`fertig/NAME.bin`) sind aktuell (`erg.py stand`, *gemessen* 2026-12-12: 59 von 59 `aktuell`).
Sie enthalten daher die c2-Fehler des **ausgelieferten** c2 (F1/F2/F6 wirken, soweit die Eingabe sie trifft) -- unter Profil `o` (B2) wuerden sie mit dem fehlerbereinigten c2 neu gebaut.

**Kernel.**  Bau im Gast aus `mutos-plus/kernel/c` + `mutos-plus/kernel/asm` (`tools/plus/gastbau.py`, Makefile `mutos-plus/kernel/asm/Makefile`), ausgelieferter `cc -O`, **ohne c2-Modell**, mit `-DPLUSCFG` fuer `bio.o`, `sys3.o`, `slp.o` u. a.; Fixpunkt K1 = K2 (`gastbau.md` §7).  Der byte-identische Weg (`gesamtbau.py --xcc`, 230/230) gehoert zu `main`/`mutos8000/kernel/asm/ref` und bleibt unberuehrt.
Kernel-Optimierung ist Plan 62.

**Eigenbau und Tests.**  `make` (`mutos8000/userspace/make`, Eigenbau, im Gast mit dem ausgelieferten `cc` gebaut, eingecheckt als `make.bin`); `mutos-plus/userspace/kregress/fertig/*.bin` (Plan 60 R3, Gast mit dem ausgelieferten `cc`, `.quelle` mit sha256).

## 4. Offene Punkte dieser Bestandsaufnahme (*nicht gemessen*)

* Haldenspitze je Programm (dynamischer Abstand) -- braucht Gastlaeufe (`c2x -` o. ae.).  Siehe `compilerprofile.md` §4.
* Ob die Programme heute im Gast noch bytegleich bauen (letzte Messung: `xccalle` 55/55 am 2026-12-10, `wk_w9b.md`; seitdem nur `mutos-plus`-Kernel- und Plan-60-Arbeiten, *Annahme*: keine Wirkung auf `userspace/*` ausser `mutos-plus/userspace/kregress`).
* Welche Programme F2 (Nullzeigerlesen im c2) tatsaechlich treffen: unbekannt, solange der c2 keinen Zaehler hat.
* Ob `xcc`/`c2x` den F6-Fehler in weiteren Programmen als `djnz`-Unterschied zeigen: nur `sh/fault` bekannt (Host).
* **Verhungern bei Ueberlast (V7-Verhalten, offen):** `setrq()` stellt einen lauffaehigen Prozess vorn in `runq`, `swtch()` nimmt bei gleicher Prioritaet den vordersten.  Wollen die Prozesse im Speicher
  zusammen mehr als den ganzen Prozessor, kommt der hinterste nicht mehr dran.  *Gemessen* 2026-12-30 (`plus-m15-em1024`, 4 MB, `kphys` mit 40 Lastprozessen): kein Schritt des Pruefprozesses in rund 1 000 s;
  mit `<=` statt `<` in `swtch()` (Versuchskernel) kommt er in rund 500 s durch.  `plus-m13` und `plus-m14` zeigen dasselbe.  Nicht geaendert.
