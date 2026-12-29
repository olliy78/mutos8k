# Speicherkarte Segment 0 (Kernelsegment) des `mutos-plus`-Kernels, freier Platz und Reserven

Stand 2026-12-15 (Plan 61 M0b umgesetzt).  Bezug: Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-m0b` (sha256 `ba685bdc...`, gebaut mit `tools/plus/gastbau.py alles`).  Vor M0b (Stand 2026-12-11, Kernel `b56361b4...`):
feste Objekte bei D266..D8A0, BSS-Grenze D266, Reserve 258 B (+140 B `fdpad`).  Anlass: Plan 61 (EM1024) und die folgenden Kernelplaene vergroessern Code und Daten; dieses Dokument haelt fest,
wo Platz ist, wo er endet und was sich verschieben laesst.  Kennzeichnung: *gemessen* (mit Beleg), *abgeleitet* (aus Quelle gelesen, nicht im Lauf geprueft), *Annahme*.
Vorlage fuer den Originalkernel: `doc/system/befund.md` "Belegung des Kernelsegments 0" (gemessen 2026-10-28).  Die Karte pruefen `tools/plus/seg0karte.py` und `tests/test_plus_seg0.py` gegen `mutos-plus/kernel/asm/abs.s`.

## 1. Karte

| Bereich | Groesse | Inhalt | Lage festgelegt durch | verschiebbar? | Beleg |
|---|---|---|---|---|---|
| 0000..023D | 574 B | Vektoren/PSA, Anfang von `low` | Z8001-Hardware, `low.s` | nein | `mutos-plus/kernel/asm/low.s` |
| 023C, 023E..0255 | 2 + 24 B | Zeiger auf die Kerneltabelle (`ps`/`pstat`), Kennzeichenkette `M8KID` | `ps`, `pstat`, `uname`, `M8KBOOT` lesen diese Adressen | nein | `mutos-plus/kernel/h/m8kc.h`, Plan 47 §7 |
| 0000..8F4F | 36 688 B | Text + initialisierte Daten (Original 36 288 B bis 8DC0); `fdpad` (140 B) ist entfernt, Rest `lagepad` 4 B | Linker (`mutos-plus/kernel/asm/Makefile`) | ja (schwimmt) | *gemessen*: BSS-Beginn 8F50H (`gastbau.py alles`, 2026-12-15) |
| 8F50..D0DC | 16 780 B | BSS: u. a. Puffer 20 x 512, Pufferkoepfe 20 x 24, Inodes 50 x 74, Dateien 50 x 8, `proc` 30 x 28, `coremap`/`swapmap`, `slpque`, tty | Linker; Reihenfolge `mutos-plus/kernel/asm/bss.s` | ja (schwimmt) | *gemessen* ebd. |
| **D0DC..E536** (Stand M0b; nach Plan 64 U3 D8AC..E536 = 3 210 B, §8; nach Plan 62 O2 D3EC..E536 = **4 426 B**, §9) | **5 210 B** | **frei: Reserve fuer Wachstum von Text, Daten und BSS** (Plan 61 M0b: >= 4 096 B verlangt) | -- | -- | *gemessen*: `BSS_GRENZE` = E536 (`tools/plus/basis.py`), geprueft bei jedem Bau (`lk_pruefen`); Lauf mit Schreibwache ueber D18C..E535: 0 Treffer (`tests/test_plus_seg0.py`) |
| E536..E856 | 800 B | feste Objekte aus `mutos-plus/kernel/asm/abs.s`: `cfreelist` E536, `ttyhw` E53A, `ttyobuf` 4 x 80 E572, `lpt` E6B2, `lpbuf` 256 E6E6, `lpmbx` E7E6, **Plattennachricht ("Postfach") `rkmbox` E802**, `fdbuf` E810, `fdmbx` E828, `fdu` E836, Zellen `nofault` E846 / `nofhdl` E848 / `fpcell` E84A, `mapq` E84C, `mapbusy` E854; `absend` E856 (Ende des Loeschens in `start`) | `abs.s` | ja, mit `abs.s`, `BSS_GRENZE`, Testwerkzeugen (`seg0karte.py`) | *gemessen*: Boot, Arbeitstests, Regression Stufe 1-3 (siehe §6) |
| E856..E860 | 10 B | frei | -- | -- | *abgeleitet* |
| E860..EB70 | 784 B | Zeichenbloecke `cfree` (49 x 16 B; 16 B ausgerichtet, `CROUND`) | `abs.s` | ja | `mutos-plus/kernel/asm/README.md` |
| EB70..EB80 | 16 B | frei | -- | -- | *abgeleitet* |
| EB80..EC00 | 128 B | Tabelle von `M8KBOOT` (24 B belegt, Rest 0) | `M8KBOOT` (`TABADR`), `mutos-plus/kernel/h/m8kc.h` | nur mit `M8KBOOT` zusammen | `mutos-plus/mutos_io/src/m8kboot.mac` |
| EC00..FC00 | 4 096 B | 4 u-Slots zu 1 KB (`USLBAS + seg * 400H`, `USLBAS` = EC00) | `param.h` `USLBAS` / `abs.s` `_uslot` (seit Plan 61 T4, `em1024.md` §6); `ps.c` noch fest | ja, mit `USLBAS` (`ps` erst mit T6) | `doc/herkunft/speicher.md` §5 |
| FC00..FFFF | 1 024 B | laufendes `u` (bis +15C) und **Kernelstapel** (waechst von 0000 abwaerts in `u_fparea`) | `u` fest (Kernel-C, `abs.s`) | nein | `mutos-plus/kernel/h/user.h` |

Der frueher als "frei" gefuehrte Bereich D8A0..EB7F (4 832 B) ist durch den Umzug fast ganz aufgegangen: der feste Block (1 594 B) liegt jetzt bei E536..EB70; davor die Reserve.
Kernelfreier Platz insgesamt (Stand M0b; nach Plan 64 U3 siehe §8, nach Plan 62 O2 §9): 5 210 B + 10 + 16 B, **alles** davon fuer Code, Daten und BSS nutzbar, soweit sie vor E536 liegen (Grenze `BSS_GRENZE`).

## 2. Wer kennt die festen Adressen? (M0b Schritt 1, 2026-12-15)

**Quelle (*gemessen*, `rg`):** Suche nach 4-stelligen Hexadressen D266..D8A0 in allen eingecheckten Dateien von `mutos_io`, `tools`, `tests`, `versuche`, `userspace`, `kernel`
(Zahlen wie `D532`, `0xD532`, `%D532`, `D532H`, `em:D532`, `<<0>>%D532`):

* **`mutos_io` (beide U880-Fassungen): kein Code-Treffer.**  Einziger Treffer ist ein Kommentar in `mutos-plus/mutos_io/src/m8kboot.mac:28` ("free range D586H..EC00H").
  Auch `mutosio.mac` und `mutoscpa.mac` enthalten keine der Adressen D26A, D2A2, D3E2, D416, D516, D532, D540, D558, D566.  Der Mechanismus ist im Quelltext belegt: der Kernel legt
  die Adresse jeder Nachricht in das Wort bei 0006 (`bio.c` `mapstart`, `low.s` `_mapaddr`; `rk.c` `mapalloc(mp, 0)`, `tty.c` `mapalloc(hp, 4)`, `lp.c` `mapalloc(mp, 2)`,
  `dev0.c` `mapalloc(mp, 6)`), `ISR_ANFRAGE` liest sie dort und merkt sie im DCB.  Fest bleiben der U880-Seite: das Wort 0006, die Tabelle EB80 (`M8KBOOT`) und Segment 0 als Ladeziel.
  Der Boot mit dem verlegten Block (§1, unten) bestaetigt das im Lauf.
* **Kernel (`mutos-plus/kernel/c`, `mutos-plus/kernel/asm`):** `rk.c:49` `#define MBX ((struct rkmbx *)0xD532)`; `low.s` (Zellen `D576`, `D578`, `D57A`, Ende des Loeschens `D586`);
  die Adressen in den Kommentaren von `bio.c`, `tty.c`, `lp.c`, `pipe.c`, `ureg.c`, `dev0.c`, `mutos-plus/kernel/h/mbx.h`, `tty.h` sind keine Funde.  `mutos-plus/kernel/c/varianten/varianten.c` (Nachbau, nicht gebaut) nennt D26A/D2A2.
* **Testwerkzeuge mit festen Adressen** (muessen mit dem Umzug mit): `tests/test_plus_cpa_k65.py` und `_k8.py` und `tools/plus/kregress_lauf.py` (`wpa em:D532..D53F`),
  `tools/plus/swap_last.py` (Auswertung der Postfachschreibzugriffe), `tests/test_plus_cpa_k61.py` (`wpa em:D53C..D53F`, `mb_blk`), `tests/test_plus_kregress.py` (Beispiellog),
  `CLAUDE.md`, `mutos-plus/doc/feste_adressen.md`.  `mutos-plus/userspace/kregress/src/kdev.c` liest ueber `/dev/kmem` nur EB80 und 2048 Byte ab D600 (Bytezahl geprueft, Inhalt nicht): bleibt.
* **Nicht angepasst:** `mutos8000/versuche/gast_v1v3`, `mutos8000/versuche/gast_h9` (aufgezeichnete Experimente am damaligen Kernel, D586/D535 als Zeitzeugen), `tools/kernel/gesamtbau.py` (Rekonstruktion des
  Originalkernels, bleibt auf D256/D532).
* `ps`/`pstat` lesen ueber die Tabelle bei 023C, keine festen Datenadressen (`mutos-plus/kernel/conf/conf.c`).

## 3. Messungen unter Last (M0b Schritt 1 und 2, 2026-12-15)

Werkzeug: `tools/plus/seg0_messung.py last` (Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-f5`, sha256 `b56361b4...`, em256, CP/A): eine Gastsitzung der Regression (Plan 60) im selben Prozess, dazu
(a) rohe Schreibueberwachung (`wp`, U8001 und U880) auf **D8A0..EB7F** vom `A>`-Prompt an (also mit `M8KBOOT`), (b) Musterfuellung A5H von FD5C..FFFF (Haltepunkt auf dem `call _main` in `start`, nach dem Loeschen
von EC00..FFFF), (c) Abzug von EC00..FFFF (4 u-Slots + laufendes `u`) nach jedem Testbefehl, (d) Schreibueberwachung auf den Stapelbereich FDEC..FE6B (eine Schreibung mit einem anderen
Wert als dem Muster = Stapel reicht mindestens so tief).

| Sitzung | Last | Schreibtreffer D8A0..EB7F | Stapelwache FDEC..FE6B (Wert != Muster) | tiefster Stapel in den Abzuegen |
|---|---|---|---|---|
| `s1` (Stufe 1) | alle Stufe-1-Tests (27 Befehle: `ps`, `pstat`, Dateisystem, Pipes, `cc` ...) | **0** | **0** | 298 B |
| `sw` (Stufe 2, Swap-Last) | 12 KB-Kinder mit Auslagern (783 Plattenauftraege der Wurzel, 137 Swap-Schreibzugriffe) | **0** | **0** | 298 B |
| `g2` (Stufe 2, Tabellengrenzen/mount/Rohgeraete) | `gr`, `grspace`, `grinode` (Tabellen voll), `mount`, `mntf7`, `raw`, `kons1/2` (9 Tests) | **0** | **0** | **332 B** |

* **D8A0..EB7F bleibt unter Last unbenutzt** (*gemessen*): kein einziger Schreibzugriff, weder vom U8001 noch vom U880.
* **Kernelstapel** (*gemessen*): er waechst von FFFF abwaerts im `u`-Block (1 KB je Prozess).  Der Kernel nullt die ersten 144 Byte von `u_fparea` (FD5C..FDEB) selbst (kein Stapel); darueber
  bleiben **532 B** (+1EC..+3FF).  Tiefster Stand der Musterfuellung in den Abzuegen nach jedem Befehl (5 u-Bilder je Abzug): `s1` 298 B, `sw` 298 B, **`g2` 332 B** (Tabellen voll, `mount`, Rohgeraete).
  Die Dauerwache (Schreibzugriff mit anderem Wert als dem Muster auf FDEC..FE6B, also Tiefe > 404 B) hat in allen drei Laeufen **nie** angesprochen.  Damit: Hoechstwert 332 B,
  nachgewiesene Obergrenze 404 B, verfuegbar 532 B -> **Reserve mindestens 128 B, nach den Abzuegen 200 B**.  Die Abzuege sind Stichproben (nach jedem Befehl); die Dauerwache deckt den ganzen Lauf, aber nur bis 404 B.
* Folgerung fuer die Plaene: ein zusaetzlicher Rahmen in den Aufrufketten (Plattencache, segmentierte Kopierhelfer) hat gesichert 128 B (wahrscheinlich 200 B) Platz; wer mehr braucht, misst nach (`seg0_messung.py last`).

## 4. Absehbarer Bedarf (*Annahme*, Schaetzung; wird je Plan gemessen)

| Vorhaben | Text/Daten/BSS (zusammenhaengend, gegen die Reserve: 5 210 B bei M0b, 3 210 B nach Plan 64 U3, siehe §8) | feste Bereiche (`abs.s`) |
|---|---|---|
| Plan 61 M3/M4 u-Slot-Umbau, Erkennung, Zaehler | 300..600 B | -- |
| Plan 61 M6 Zusatzpuffer (nur EM1024) | ~100 B Code | 3 752 B in EC00..FBFF (nur EM1024) |
| Plan 61 M7 Plattencache | 400..800 B Code | ~600 B Tabelle |
| Plan 50 Uhr (RTC) | 200..400 B | -- |
| Plan 51 Festplatte (Kernelseite) | 100..300 B | -- |
| Plan 53 Fehlerbehebungen | je wenige Bytes | -- |
| **Summe** | **~1,1..2,2 KB** | ~0,6 KB (+3,75 KB nur EM1024) |

*Stand M0b:* die Reserve (5 210 B) deckte die Summe mit grossem Abstand; seit Plan 64 U3 sind es 3 210 B (§8), die Summe (1,1..2,2 KB, *Annahme*) passt weiterhin; neue feste Bereiche (Tabelle fuer den Plattencache) gehen in die `abs.s`-Zone unter EB80 (dort sind noch 26 B frei) oder
als gewoehnliche BSS-Variable in die Reserve.

## 5. Umsetzung (Plan 61 M0b, 2026-12-15)

1. **`fdpad` entfernt** (-140 B Text+Daten); die Lagevariation (Plan 60 Gruppe LAGE, `-DKREG_PAD=n`) uebernimmt seine Waechterrolle; es bleibt ein 4-Byte-Fueller `lagepad`, damit die Kontrollvariante `f8lage` (-4) weiter gebaut werden kann.
   Die Lage 8FD8 des alten F8-Haengers ist jetzt `KREG_PAD=132`.
2. **Block verlegt:** alle `abs.s`-Objekte um `+12D0H` (D266 -> E536; `cfree` D590 -> E860, 16 B ausgerichtet); die Zeichenbloecke enden 16 B unter EB80.  Feste Zahlen im Quelltext sind durch Symbole ersetzt:
   `rk.c` `MBX` -> `&rkmbox` (nur `-DPLUSCFG`, ohne Schalter bleibt die Zahl D532), `low.s` `%D576/%D578/%D57A/%D586` -> `_nofault/_nofhdl/_fpcell/_absend` (neue Symbole in `abs.s`).
3. **Grenze und Karte bei jedem Bau:** `gastbau.lk_pruefen` (BSS-Ende <= `basis.BSS_GRENZE` = E536) und `gastbau.cfree_lage` (Bereich E536..EB80); `tools/plus/seg0karte.py` prueft Ueberlappung, EB80, `_absend`;
   `tests/test_plus_seg0.py` haelt Karte, Werkzeuge, Quelltext (keine Zahlen im Bereich), `fdpad` und dieses Dokument gegeneinander und prueft im Gast den Boot mit Schreibwache.
4. Freien Platz nur noch **zuteilen, nicht verbrauchen**: jede neue feste Struktur bekommt eine Zeile in §1 (Adresse, Groesse, Plan).
5. Werkzeuge, die das Postfach beobachten, erkennen die Lage am Kernelabbild (`seg0karte.layout_neu`: `cp r2,#E856` in `start`): der Originalkernel und die Plus-Kernel vor M0b behalten D532.

## 6. Ergebnis der Abnahme (2026-12-15, Kernel `mutos_1216.plus-m0b`, sha256 `ba685bdc...`, 36 864 B)

* **Bau** (`gastbau.py alles`): Text+Daten 8F50 (36 688 B), BSS 8F50..D0DC (16 780 B), Grenze E536 -> **Reserve 5 210 B** (verlangt: >= 4 096 B); `cfree` E860..EB70; Boot und Arbeitstests ohne Fehler;
  Guest-`mutos_1216` gleich dem Hostschnitt von `lk`.  Das Wort bei 0006 genuegt der U880-Seite: kein `mutos_io`-Aenderung, Boot, Platten-, Konsolen- und Druckerzugriffe laufen (Stufe 1-3).
* **Reserve unberuehrt** (`tests/test_plus_seg0.py`, Gast): Schreibwache ueber D18C..E535 waehrend Boot + Arbeitstests: 5 034 Schreibzugriffe, alle Null (das Loeschen in `start` bis `_absend`), **keine** andere;
  2 653 Plattenauftraege am verlegten Postfach E802 erkannt (`swap_last.anfragen`).
* **Regression** (`tools/plus/kregress.py`, Soll `plus`): Stufe 1 26 Tests 0 Abweichungen (631 s); Stufe 2 62 Tests 0 Abweichungen (1192 s, mit `sw`/`sw3` Swap-Last); Stufe 3 mit `--lage-kontrolle`
  83 Tests 0 Abweichungen (5606 s, mit `bau` = Selbstbau-Fixpunkt K1 == K2 == Kandidat, `ergA`/`ergB`/`xcc`); LAGE `pad2/16/64/256` je 44 Tests 0 Abweichungen (BSS 8F52, 8F60, 8F90, 9050 bis hoechstens D1DC);
  Kontrolle `f8lage` (jetzt `KREG_PAD=132`: BSS wieder bei 8FD8) rot, wie erwartet (Lauf 2, 1565 s).  Beim ersten Stufe-3-Lauf war `f8lage` noch `KREG_PAD=-4` (BSS 8F50, nicht die Kollisionslage) und blieb gruen:
  mit dem Wegfall von `fdpad` verlor die Kontrolle ihre Lage, nicht ihre Wirksamkeit; die Variante wurde angepasst.
* **`test_plus_cpa*`** (K1520_PLUS_KERNEL = dieser Kernel): erster Lauf 90 Tests ohne Fehler bis zur Zeitgrenze, der Rest in drei Teilen: 35 und 38 Tests gruen, 40 Tests gruen (4896 s); zusammen 203 Tests ohne Fehler.
* Stapel: unveraendert gegenueber §3 (Messung am Kernel davor; der Umzug aendert keinen Aufrufweg).

## 8. Plan 64 U2/U3: Gleitkomma-Emulator im Kernel (2026-12-16)

**Gemessen** (`gastbau.py bauen`, Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-u3`, sha256 `54d3dfc0...0088`):

| Stand | Text + Daten | BSS-Ende | Reserve bis E536 |
|---|---|---|---|
| Plan 61 M0b (`plus-m0b`) | 36 688 B (8F50) | D0DC | 5 210 B |
| Plan 64 U2 (`plus-u2`) | 37 722 B (935A) | D4E6 | 4 176 B |
| Plan 64 U3 (`plus-u3`) | **38 688 B (9720)** | **D8AC** | **3 210 B** |

* Der Emulator belegt **2 000 B**: Modul `fpemu.o` 1 968 B (`mutos-plus/kernel/asm/fpemu.s`) + Haken in `trap.o` 32 B (Text+Daten U2 -> U3: +966 B = 1 968 - 1 002).  Grenze des Plans: 2 048 B, also 48 B frei.  Keine BSS-Zelle (der Zustand liegt in `u`).
* **Reserve nach U3: 3 210 B** (D8AC..E536).  Das ist weniger als die 4 096 B, die der Abschluss von M0b als Mindestreserve verlangt hatte, und mehr als der geschaetzte Bedarf der Plaene 61/50/51 (1,1..2,2 KB, *Annahme*, §4);
  nach Abzug dieses Bedarfs bleiben (Annahme) mindestens 1,0 KB.  Die Reihenfolge Gleitkomma vor Plattencache (Plan 64 3b.6) ist damit eingehalten; der Plattencache (400..800 B) passt.
* **Stapel** (*gemessen*, `seg0_messung.py last --job ...` auf `plus-u3`, Abzug nach jedem Befehl): Job `g2` **332 B** (unveraendert gegen M0b), Job `fpa` (alle Rechen- und Wandlungsbefehle mit Fehlerfaellen) **296 B**; verfuegbar sind 532 B.
  Der Emulator selbst braucht ab Eintritt hoechstens **32 B** (Host-Harness, tiefste Stapelstelle ueber 8000 Faelle aller Rechen- und Wandlungsbefehle, einschliesslich Rahmen von 6 B) und beim Zugriff auf Benutzerdaten
  `copyin`/`copyout` (je 8 B Aufrufrahmen, an flachen Stellen).  Nicht gemessen: ein Lauf mit gleichzeitiger Last auf allen Ebenen (Swap-Last gleichzeitig mit Gleitkomma).

## 9. Plan 62 O2: Quelleinsparungen (2026-12-16)

**Gemessen** (`gastbau.py bauen`, Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-o2`, 37 888 B, sha256 `978b421c...c34f`; Einzelschritte und Herleitung `mutos-plus/doc/kopt.md` §3):

| Stand | Text + Daten | BSS-Ende | Reserve bis E536 |
|---|---|---|---|
| Plan 64 U3 (`plus-u3`) | 38 688 B (9720) | D8AC | 3 210 B |
| `dev0` mit `-O` (-330 B) | 38 358 B (95D6) | D762 | 3 540 B |
| + Stummel, tote Textpfade, `overlay` (-714 B) | 37 644 B (930C) | D498 | 4 254 B |
| + u-Kopie in `newproc` (-56 B) | 37 588 B (92D4) | D460 | 4 306 B |
| + `lpsgtty` (-116 B, **Plan 62 O2**, `plus-o2`) | **37 472 B (9260)** | **D3EC** | **4 426 B** |

* Die Reserve (4 426 B) liegt wieder ueber der Mindestreserve von 4 096 B, die der Abschluss von Plan 61 M0b verlangt hatte (§6); der Bedarf der Plaene 61/50/51 (1,1..2,2 KB, §4) bleibt gedeckt, danach bleiben (Annahme) mindestens 2,2 KB.
* Feste Objekte (E536..EB70) und BSS-Groesse (16 780 B) unveraendert; `proc`/`inode`/`user`/`file` unveraendert (`ps`, `pstat`, `uname` ohne Aenderung).
* Der Kernelstapel ist **nicht neu gemessen** (§3: Hoechstwert 332 B, `fpa` 296 B).  Die gestrichenen Aufrufe verkuerzen Aufrufketten nur (`swapin`, `sched`, `access`, `unlink`, `chmod`, `newproc` ohne zusaetzlichen Rahmen); neue Rahmen gibt es nicht.
* **Regression** (Kernel `plus-o2`, Soll `plus`): Stufe 0 (`pytest -m "not gast"`): 511 passed, 1 bekannter Fehlschlag (`test_bau_alle_kennt_genau_die_fertigen_disketten`), Log `work/o2/stage0.log`;
  Stufe 1: 26 Tests, 0 Abweichungen, 742 s (`work/o2/s1.log`); Stufe 2: 63 Tests, 0 Abweichungen, 996 s (`work/o2/s2.log`; mit `sw`/`sw3` Swap-Last, die den Auslagerungszweig von `newproc` treiben).  Stufe 3 (LAGE, Fixpunkt) **nicht gelaufen** (vor Merge/Auslieferung).
* Die Laeufe benutzten den Werkzeugstand `tools/plus/gastlauf.py` mit der noch nicht eingecheckten Aenderung des U5-Agenten (Schnappschuss `work/o2/sF/` ist byteweise gleich der Arbeitskopie); keine Haenger, Bau und Stufe 1/2 liefen durch.  Die Werkzeugdateien sind nicht Teil dieses Commits.
* Die Tabelle `text[]` (Datenobjekt, 18 B in `text.o`) bleibt: O2 hat nur Aufrufe und Funktionen gestrichen, die Tabelle ist Teil der spaeteren Entscheidung (Studie `seg0_studie.md`).  `dev0` bleibt im Bau (mit `-O`).  Gastbau `bauen`: Pruefung des `lk`-Kopfs, BSS-Ende <= E536 und `cfree` E860..EB70 bestanden (`work/o2/bF.log`).

## 10. Plan 62 O3/O4: Compilerregeln (2026-12-17)

**Gemessen** (Gastbau mit `tools/plus/kprofil.py`, Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-kopt0` und `plus-kopt`, Einzelheiten `mutos-plus/doc/kopt.md` §4.6):

| Stand | Text + Daten | BSS-Ende | Reserve bis E536 |
|---|---|---|---|
| `plus-o2` (§9) | 37 472 B (9260) | D3EC | 4 426 B |
| `plus-kopt0` (c2xkopt ohne Regel, F6 aktiv) | 37 466 B (925A) | D3E6 | 4 432 B |
| `plus-kopt` (Regeln Q R C L, heisse Module ohne C) | **36 502 B (8E96)** | **D022** | **5 396 B** |

* Ersparnis der Regeln zusammen **964 B** (Q 380, R 240, C 180 ausserhalb der heissen Module, L 198, ohne die Schnittmenge C/L); Stufe 1 (26 Tests) und Stufe 2 (63 Tests) ohne Abweichung.  Der Kernel braucht dabei weniger Takte (-2,8 % nach dem Modell, A4 kostet 0,13 %).
* Weniger Rahmen heisst weniger Kernelstapel (B1: kein `csv`-Rahmen von 14 B je Blattaufruf); die Stapelmessung von §3 wurde mit diesem Kernel **nicht wiederholt**.

## 11. Plan 65 L1: der feste Block folgt den Schaltern (2026-12-17)

`mutos-plus/kernel/h/param.h` hat drei Schalter (Plan 65 §3.2): `FDDRV` (Rohfloppy-Treiber `dev0`), `NLP` (Druckerplaetze), `NTTY` (Leitungen einschliesslich Konsole).  Im Plus-Bau sind sie **aus**
(`FDDRV` nicht gesetzt, `NLP` 1, `NTTY` 3); ohne `-DPLUSCFG` (Original) und fuer den Bau "an" (`FDDRV`, `NLP 2`, `NTTY 4`) gilt der Umfang von vorher.  `mutos-plus/kernel/asm/abs.s` und `bss.s` entstehen aus den
Schaltern (`tools/plus/seg0karte.py`: `layout`, `abs_s_erzeugen`, `bss_s_fuer`; `tests/test_plus_schalter.py` haelt die eingecheckten Dateien gleich dem Erzeugnis).  Die kleinen Objekte stapeln
sich unmittelbar unter `_absend` (E856, fest), `cfree` bleibt bei E860; **die U880-Seite kennt keine der Adressen** (Plan 65 L0, `mutos-plus/doc/seriell.md` §1), `BSS_GRENZE` ist der Blockanfang.

| Objekt | Plus-Bau (Schalter aus) | alles an (wie M0b) |
|---|---|---|
| `cfreelist` | E672 | E536 |
| `ttyhw` (14 B je Leitung) | E676, 3 x | E53A, 4 x |
| `ttyobuf` (80 B je Leitung) | E6A0, 3 x | E572, 4 x |
| `lpt` (26 B je Platz) | E790, 1 x | E6B2, 2 x |
| `lpbuf` (128 B je Platz) | E7AA, 1 x | E6E6, 2 x |
| `lpmbx` (14 B je Platz) | E82A, 1 x | E7E6, 2 x |
| Postfach `rkmbox` | E838 | E802 |
| `fdbuf` / `fdmbx` / `fdu` | fehlen | E810 / E828 / E836 |
| `nofault` / `nofhdl` / `fpcell` / `mapq` / `mapbusy` / `absend` | E846 / E848 / E84A / E84C / E854 / E856 | gleich |
| `cfree` | E860 | E860 |

Gemessen (2026-12-17, Quellstand plus-o2 + Plan 65 L1, Gastbau `gastbau.py bauen`, Logs `work/wt_l1/work/l1/aus.out`, `an.out`):

| Bau | Text | Daten | BSS | Text + Daten | BSS-Ende | Blockanfang = Grenze | Reserve |
|---|---|---|---|---|---|---|---|
| Schalter **an** (FDDRV, NLP 2, NTTY 4) | 35 820 | 1 652 | 16 780 | 37 472 (9260) | D3EC | E536 | 4 426 B (wie `plus-o2`) |
| Schalter **aus** (Plus-Bau) | 34 206 | 1 574 | 16 720 | **35 780 (8BC4)** | **CD14** | **E672** | **6 494 B** |
| Unterschied | -1 614 | -78 | -60 | **-1 692** | -1 752 | +316 | **+2 068 B** |

* Der Bau "an" ist **bytegleich** zu `mutos-plus/disks/gebaut/mutos_1216.plus-o2` (sha256 `978b421c...`): mit den Schaltern an ist der Umfang genau der von vorher.
* Die Reserve waechst um 2 068 B (E672 - CD14 = 6 494 B), weil das BSS-Ende um 1 752 B sinkt (-1 692 B Text + Daten, -60 B BSS) und der feste Block um 316 B spaeter beginnt (Berichtigung 2026-12-17: der Bericht nannte 5 214 B / +788 B, ein Rechenfehler; die Grenzen aus dem Bauprotokoll `aus.out` ergeben 6 494 B); sie liegt wieder ueber 4 096 B (M0b-Mindestreserve).
  (Die Studie schaetzte ~2,1 KB: `dev0` war durch Plan 62 O2 schon mit `-O` gebaut, sein Rest war nur 1 614 B Text.)
* **Regression** (Kernel `work/wt_l1/work/l1/kern_aus2`, 35 840 B, sha256 `1a60997c...`; Soll `plus`): Stufe 2 63 Tests, 1 Abweichung (554 s, `work/wt_l1/work/l1/s2b.out`): `pp` (`pstat -p`, Spalte TI = `p_time` des
  Prozesses, Zeitwert 0xD statt 0xC).  Dieselbe Abweichung zeigt der **unveraenderte** Kernel `plus-o2` auf diesem Rechner (Stufe 1, `s1o2.out`), sie ist also ein Zeiteffekt der Messung (der Gast laeuft schneller als
  bei der Aufnahme des Solls), kein Fehler von L1.  Stufe 3 steht aus.
* **Gasttests** `tests/test_plus_schalter.py` + `tests/test_plus_seg0.py` mit diesem Kernel: 24 Tests gruen (246 s, `gt2.out`): `fd0`/`rfd0` -> `cannot open` ohne `I/O error`/`tm0:`, `tty3` und Drucker 2 lassen sich nicht oeffnen,
  `tty1`, der **erste Drucker** (`cat > /dev/lp`), `/dev/rrk0`, `ps`, `pstat` laufen; Reserve-Wache 0 Schreibzugriffe.  Der Test war mit dem ersten Bau **rot** (tty3 liess sich oeffnen, weil `tty.o` und `daten.o` ohne
  `-DPLUSCFG` gebaut waren und noch NTTY 4 sahen): die Makefile-Regeln sind angepasst, ein Host-Test (`test_alle_schaltermodule_werden_mit_pluscfg_gebaut`) haelt es fest.


## 10a. Plan 62 O4 auf den L1-Quellen (2026-12-18, `plus-l1o` und `plus-l1kopt`)

**Gemessen** (Gastbau mit `tools/plus/kprofil.py`, Quellen nach Plan 65 L1 mit abgeschaltetem `dev0`, Einzelheiten `mutos-plus/doc/kopt.md` §4.7); Grenze des festen Blocks E672.

| Stand | Text + Daten | BSS-Ende | Reserve bis E672 |
|---|---|---|---|
| `plus-l1o` (Profil `o`, ausgeliefertes `cc -O`) | 35 780 B (8BC4) | CD14 | 6 494 B |
| `plus-l1kopt` (Profil `kopt`: Regeln Q R C L N U, heisse Module ohne C) | **34 678 B (8776)** | **C8C6** | **7 596 B** |

* Ersparnis der Compilerregeln **1 102 B**.  Die Reserve von 7 596 B deckt den Bedarf fuer EM1024, RTC und GIDE (Annahme des Projektinhabers: 6,5 KB) mit etwa 1 KB Abstand.
* **Kernelstapel** (*gemessen*, `seg0_messung.py last`, Abzug nach jedem Befehl): Jobs `g2` und `fp` auf `plus-l1kopt` je **330 B**, `g2` auf `plus-l1o` ebenfalls **330 B**; verfuegbar 532 B.  B1 (kein `csv`-Rahmen bei Blattfunktionen) und A8 (bis 16 B tiefer zwischen zwei Aufrufen) heben sich in den gemessenen Pfaden auf; die Stapelwache sprach nie an.  Die Abzuege sind Stichproben nach jedem Befehl, keine Dauerwache ueber die Tiefe.
* Regression Stufe 1 (26) und Stufe 2 (63): je eine Abweichung `pp` (Zeitwert `p_time` in `pstat -p`, auch auf `plus-o2`, zeitabhaengig), sonst keine.  Stufe 3 nicht gelaufen.

## 10b. Plan 65 L4: schneller Empfangsweg (2026-12-19, `plus-l4kopt`)

**Gemessen** (`gastbau.py bauen`, `work/l4v/bau.out`; Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-l4kopt`, 35 328 B, sha256 `6e38118d...`, bytegleich mit dem Bau des Agenten):

| Stand | Text + Daten | BSS-Ende | Reserve bis E672 |
|---|---|---|---|
| `plus-l4kopt` | **35 016 B (88C8)** | **CAB4** | **7 102 B** |

* Zuwachs gegen `plus-l1kopt`: Text + Daten **+338 B** (`tty.c`: Empfangsanforderung, Rueckdruck, 8 Bit), BSS **+156 B** (`_ttyrx` 28 B, `_ttyibuf` 128 B); Reserve -494 B.
* Fester Block unveraendert ab E672, Plattenpostfach E838 (`seg0karte.postfach`).
* Gegen den Bedarf EM1024 + RTC + GIDE (Annahme des Projektinhabers 6,5 KB) bleiben **rund 0,6 KB Abstand**; die vorgemerkten Reduzierungen (`seg0_studie.md` Nr. 5 Init-Code als Puffer, Nr. 6 `i_addr`-Packen) bleiben die Reserve.
* Regression: Stufe 2 und 3 gleich (Stufe 3 mit Lagekontrolle; Plan 65 §6).

## 10c. Plan 50: Echtzeituhr (2026-12-22, `plus-r3`)

**Gemessen** (`gastbau.py bauen`, `work/rtc/bau.log`; Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-r3`, 36 352 B, sha256 `26a43dc5...`):

| Stand | Text + Daten | BSS-Ende | Reserve bis E672 |
|---|---|---|---|
| `plus-r3` | **35 998 B (8C9E)** | **CEA8** | **6 090 B** |

* Zuwachs gegen `plus-l4kopt`: Text + Daten **+982 B** (Ziel war hoechstens 600), BSS **+30 B** (`_rtcmbx`, `_rtcbuf`, `_rtcoff`); Reserve -1 012 B.
* Der groesste Teil ist die Umrechnung Ziffern <-> Sekunden mit `long`-Rechnung (*abgeleitet* aus der Quelle, nicht je Funktion gemessen).
* **Quelldisketten des Gastbaus:** 448 und 447 von 450 Bloecken (Grenze in `tests/test_plus_selbstbau.py`); die naechste groessere Kernelaenderung braucht eine andere Aufteilung.
* **`M8KBOOT`: Code genau an der Grenze (0580H), 0 B frei.**
* Lagekontrolle `f8lage`: `KREG_PAD` 20 -> 28 (*berechnet* mit `gastbau.lage_kollision`); mit `plus-p5` ueberholt: 40 (*gemessen*, `kregress.md`, letzter Abschnitt).

## 10d. Plan 51 P3: Festplatteneinheiten (2026-12-22, `plus-p3`)

**Gemessen** (`gastbau.py bauen`, `work/gide/bau.log`; Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-p3`, 36 352 B, sha256 `7c42cdb3...`):

| Stand | Text + Daten | BSS-Ende | Reserve bis E672 |
|---|---|---|---|
| `plus-p3` | **36 042 B (8CCA)** | **CED8** | **6 042 B** |

* Zuwachs gegen `plus-r3`: Text + Daten **+44 B**, BSS **+4 B** (`_rkmnt`).
* **Quelldisketten des Gastbaus:** 449 und 447 von 450 Bloecken: die naechste Kernelaenderung (P5) braucht zuerst eine andere Aufteilung.
* **`M8KBOOT`:** 1 B Code frei (Fehlertexte verdichtet, Wortlaut gleich).  `mutoscpa`: Segment 9400H bis A3CC, 52 B frei.  `M8KCFG.COM` genau 4 096 B.
* Tabelle `M8KC` bei EB80: jetzt 40 von 128 B belegt.

## 10e. Plan 51 P5: Wurzel auf der Festplatte (2026-12-22, `plus-p5`)

**Gemessen** (Kernel `mutos-plus/disks/gebaut/mutos_1216.plus-p5`, 36 352 B, sha256 `a1f3d4c1...`):

| Stand | Text + Daten | BSS-Ende | Reserve bis E672 |
|---|---|---|---|
| `plus-p5` | **36 146 B (8D32)** | **CF40** | **5 938 B** |

* Zuwachs gegen `plus-p3`: Text + Daten **+104 B** (`swapcfg`), BSS unveraendert.
* **Quelldisketten des Gastbaus:** jetzt drei, 395 / 257 / 400 von 450 Bloecken.
* **Frei auf der U880-Seite:** `M8KBOOT` 5 B Code (nach der Versionspruefung vom selben Tag 1 B, vor dem Patch-Block 0 B); `mutoscpa` 9 B (Segment 9000H) und 3 B (9400H); `M8KCFG.COM` 44 B.

## 10f. Kernel `plus-p6` (Fehler F9, 2026-12-23)

*Gemessen:* 36 352 B, sha256 `c65972150dee84369cd3285a0b00089d8796913127d0151b6a3a96693a989926`, BSS-Ende CF44, **Reserve 5 934 B** (`plus-p5`: 5 938 B).  Plattenbau = Diskettenbau, bytegleich.

## 10g. Plan 71 C6 (EM256, `plus-p10`, 2026-12-29)

`coremap` und `swapmap` je 33 statt 16 Eintraege (132 B), `_mount` 60 statt 30 B, zusammen BSS +166 B; BSS-Ende D12CH, **Reserve bis E672H 5 446 B** (`plus-p9`: 5 846 B).

## 12. Plan 61 T5: Karte des EM1024-Kernels (2026-12-24)

Nur `-DEM1024`; die Karte oben gilt fuer den EM256-Kernel unveraendert.  Der Text laeuft in Segment 15, daher liegen ab 0400H Puffer (48),
Pufferkoepfe und Inodes (100) bis 8568H; BSS bis 9CDEH, 15 u-Slots ab A800H, EC00H..FBFFH frei.  Tabelle und Pruefungen: `em1024.md` §7.2.

Reserven der ausgelieferten Fassung (T7, T8 ohne Aenderung): 824 B zwischen Inodes und Textlaenge, **2 850 B** bis zu den u-Slots, rund 30 KB in Segment 15 hinter dem Kerneltext.
Die Tabellengroessen sind durch die Messung in `em1024.md` §9.3 begruendet.
