# Speicherkarte Segment 0 (Kernelsegment) des `mutos-plus`-Kernels, freier Platz und Reserven

Stand 2026-12-11.  Bezug: eingecheckter Kernelstand nach Plan 54d (Kernel `fb5e0d40...`, `doc/plus/gastbau.md` §17.3); seit Plan 53 B1b (Kernel `b56361b4...`) ist die Lage gleich: +44 B Code in `sbreak`, `fdpad` um 44 B gekuerzt.  Anlass: Plan 61 (EM1024) und die
folgenden Kernelplaene vergroessern Code und Daten; dieses Dokument haelt fest, wo Platz ist, wo er endet und was sich verschieben laesst.
Kennzeichnung: *gemessen* (mit Beleg), *abgeleitet* (aus Quelle gelesen, nicht im Lauf geprueft), *Annahme*.
Vorlage fuer den Originalkernel: `doc/system/befund.md` "Belegung des Kernelsegments 0" (gemessen 2026-10-28).

## 1. Karte

| Bereich | Groesse | Inhalt | Lage festgelegt durch | verschiebbar? | Beleg |
|---|---|---|---|---|---|
| 0000..023D | 574 B | Vektoren/PSA, Anfang von `low` | Z8001-Hardware, `low.s` | nein | `kernel/plus/low.s` |
| 023C, 023E..0255 | 2 + 24 B | Zeiger auf die Kerneltabelle (`ps`/`pstat`), Kennzeichenkette `M8KID` | `ps`, `pstat`, `uname`, `M8KBOOT` lesen diese Adressen | nein | `kernel/h/m8kc.h`, Plan 47 §7 |
| 0000..8FD8 | 36 824 B | Text + initialisierte Daten (Original 36 288 B bis 8DC0), **darin `fdpad` 140 B ohne Zweck** (bis 53 B1b 184 B) | Linker (`kernel/plus/Makefile`) | ja (schwimmt) | *gemessen*: BSS-Beginn 8FD8H, `gastbau.md` §17.3 |
| 8FD8..D164 | 16 780 B | BSS: u. a. Puffer 20 x 512, Pufferkoepfe 20 x 24, Inodes 50 x 74, Dateien 50 x 8, `proc` 30 x 28, `coremap`/`swapmap`, `slpque`, tty | Linker; Reihenfolge `kernel/plus/bss.s` | ja (schwimmt) | *gemessen* ebd. |
| **D164..D266** | **258 B** | **frei: Reserve fuer Wachstum von Text, Daten und BSS** | -- | -- | *abgeleitet*: Grenze `BSS_GRENZE` = D266 (`tools/plus/basis.py`), geprueft bei jedem Bau (`lk_pruefen`) |
| D266..D586 | 800 B | feste Objekte aus `kernel/plus/abs.s`: `cfreelist` D266, `ttyhw` (Nachrichten Konsole/tty) D26A, `ttyobuf` 4 x 80 D2A2, `lpt` D3E2, `lpbuf` 256 D416, `lpmbx` D516, **Plattennachricht ("Postfach") D532**, `fdbuf` D540, `fdmbx` D558, `fdu` D566, Zellen D576/D578 (`nofault`), `mapq` D57C, `mapbusy` D584 | `abs.s` (Erbe des Originals) | **vermutlich ja** (§2) | `kernel/plus/abs.s`; `doc/plus/feste_adressen.md` |
| D586..D590 | 10 B | frei | -- | -- | *abgeleitet* |
| D590..D8A0 | 784 B | Zeichenbloecke `cfree` (49 x 16 B), seit K6.1 ausserhalb der BSS | `abs.s` | ja | `kernel/plus/README.md` |
| **D8A0..EB80** | **4 832 B** | **frei** | -- | -- | *abgeleitet*: kein Objekt in `abs.s`/`bss.s`, `start` loescht nur bis D586, `M8KBOOT` schreibt nur Kernel und EB80..EBFF; beim Originalkernel war D586..EC00 *gemessen* unberuehrt (`befund.md`).  **Fuer den Plus-Kernel nicht gemessen** (Plan 61 M0) |
| EB80..EC00 | 128 B | Tabelle von `M8KBOOT` (24 B belegt, Rest 0) | `M8KBOOT` (`TABADR`), `kernel/h/m8kc.h` | nur mit `M8KBOOT` zusammen | `mutos_io/cpa/src/m8kboot.mac` |
| EC00..FC00 | 4 096 B | 4 u-Slots zu 1 KB (`EC00 + seg * 400H`) | `low.s` `_resume`, `slp.c`, `text.c`, `ps.c` | auf EM1024 ja (Plan 61) | `doc/herkunft/speicher.md` §5 |
| FC00..FFFF | 1 024 B | laufendes `u` (bis +15C) und **Kernelstapel** (waechst von 0000 abwaerts in `u_fparea`) | `u` fest (Kernel-C, `abs.s`) | nein | `kernel/h/user.h` |

Summen: frei zusammen **5 100 B** (258 + 10 + 4 832), dazu 140 B `fdpad` ohne Zweck.  Aber nur **258 B + 140 B = 398 B** davon kann der Kernel heute fuer
Code, initialisierte Daten und BSS nutzen, denn Text, Daten und BSS liegen zusammenhaengend vor der festen Grenze D266.  Die 4,8 KB bei D8A0 sind nur fuer
Objekte mit fester Adresse in `abs.s` erreichbar (wie `cfree` seit K6.1).

## 2. Wer kennt die festen Adressen? (M0b Schritt 1, 2026-12-15)

**Quelle (*gemessen*, `rg`):** Suche nach 4-stelligen Hexadressen D266..D8A0 in allen eingecheckten Dateien von `mutos_io`, `tools`, `tests`, `versuche`, `userspace`, `kernel`
(Zahlen wie `D532`, `0xD532`, `%D532`, `D532H`, `em:D532`, `<<0>>%D532`):

* **`mutos_io` (beide U880-Fassungen): kein Code-Treffer.**  Einziger Treffer ist ein Kommentar in `mutos_io/cpa/src/m8kboot.mac:28` ("free range D586H..EC00H").
  Auch `mutosio.mac` und `mutoscpa.mac` enthalten keine der Adressen D26A, D2A2, D3E2, D416, D516, D532, D540, D558, D566.  Der Mechanismus ist im Quelltext belegt: der Kernel legt
  die Adresse jeder Nachricht in das Wort bei 0006 (`bio.c` `mapstart`, `low.s` `_mapaddr`; `rk.c` `mapalloc(mp, 0)`, `tty.c` `mapalloc(hp, 4)`, `lp.c` `mapalloc(mp, 2)`,
  `dev0.c` `mapalloc(mp, 6)`), `ISR_ANFRAGE` liest sie dort und merkt sie im DCB.  Fest bleiben der U880-Seite: das Wort 0006, die Tabelle EB80 (`M8KBOOT`) und Segment 0 als Ladeziel.
  Der Boot mit dem verlegten Block (§1, unten) bestaetigt das im Lauf.
* **Kernel (`kernel/c`, `kernel/plus`):** `rk.c:49` `#define MBX ((struct rkmbx *)0xD532)`; `low.s` (Zellen `D576`, `D578`, `D57A`, Ende des Loeschens `D586`);
  die Adressen in den Kommentaren von `bio.c`, `tty.c`, `lp.c`, `pipe.c`, `ureg.c`, `dev0.c`, `kernel/h/mbx.h`, `tty.h` sind keine Funde.  `kernel/c/varianten/varianten.c` (Nachbau, nicht gebaut) nennt D26A/D2A2.
* **Testwerkzeuge mit festen Adressen** (muessen mit dem Umzug mit): `tests/test_plus_cpa_k65.py` und `_k8.py` und `tools/plus/kregress_lauf.py` (`wpa em:D532..D53F`),
  `tools/plus/swap_last.py` (Auswertung der Postfachschreibzugriffe), `tests/test_plus_cpa_k61.py` (`wpa em:D53C..D53F`, `mb_blk`), `tests/test_plus_kregress.py` (Beispiellog),
  `CLAUDE.md`, `doc/plus/feste_adressen.md`.  `userspace/kregress/src/kdev.c` liest ueber `/dev/kmem` nur EB80 und 2048 Byte ab D600 (Bytezahl geprueft, Inhalt nicht): bleibt.
* **Nicht angepasst:** `versuche/gast_v1v3`, `versuche/gast_h9` (aufgezeichnete Experimente am damaligen Kernel, D586/D535 als Zeitzeugen), `tools/kernel/gesamtbau.py` (Rekonstruktion des
  Originalkernels, bleibt auf D256/D532).
* `ps`/`pstat` lesen ueber die Tabelle bei 023C, keine festen Datenadressen (`kernel/conf/conf.c`).

## 3. Messungen unter Last (M0b Schritt 1 und 2, 2026-12-15)

Werkzeug: `tools/plus/seg0_messung.py last` (Kernel `disks/gebaut/mutos_1216.plus-f5`, sha256 `b56361b4...`, em256, CP/A): eine Gastsitzung der Regression (Plan 60) im selben Prozess, dazu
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

| Vorhaben | Text/Daten/BSS (zusammenhaengend, gegen die 442 B) | feste Bereiche (`abs.s`) |
|---|---|---|
| Plan 61 M3/M4 u-Slot-Umbau, Erkennung, Zaehler | 300..600 B | -- |
| Plan 61 M6 Zusatzpuffer (nur EM1024) | ~100 B Code | 3 752 B in EC00..FBFF (nur EM1024) |
| Plan 61 M7 Plattencache | 400..800 B Code | ~600 B Tabelle |
| Plan 50 Uhr (RTC) | 200..400 B | -- |
| Plan 51 Festplatte (Kernelseite) | 100..300 B | -- |
| Plan 53 Fehlerbehebungen | je wenige Bytes | -- |
| **Summe** | **~1,1..2,2 KB** | ~0,6 KB (+3,75 KB nur EM1024) |

Die heutige Reserve (442 B) reicht damit **nicht** fuer Plan 61.

## 5. Empfehlung: Reserve schaffen, bevor Code waechst

1. **`fdpad` entfernen** (+140 B).  Er haelt nur die fruehere Kollisionslage von F8 als Waechter (`naechste_schritte.md` §3); diese Rolle uebernimmt die Lagevariation
   (Plan 60 Gruppe LAGE).
2. **Festen Block nach oben legen:** `abs.s`-Objekte D266..D586 und `cfree` zusammen (1 584 B) direkt unter EB80 (ab ~E546H) ablegen; die BSS-Grenze `BSS_GRENZE` wandert
   von D266 auf deren Anfang.  Reserve fuer Text + Daten + BSS danach ~**5,1 KB** zusammenhaengend (D164..E546, *abgeleitet*).  Voraussetzung: §2 bestaetigt.
   Dauerhafte Verschiebung, auf beiden Karten gleich; Original-Rundlauf unberuehrt (betrifft nur `kernel/plus/abs.s`, `basis.py`, Testwerkzeuge).
3. Grenze und Belegung bei **jedem Bau** ausgeben und pruefen (heute: nur BSS-Ende gegen D266): Text+Daten, BSS-Ende, Abstand zur Grenze, Lage der festen Objekte,
   Ueberlappung mit EB80.  Ein Schnelltest haelt die Karte dieses Dokuments gegen `abs.s`/`bss.s`.
4. Freien Platz nur noch **zuteilen, nicht verbrauchen**: jede neue feste Struktur bekommt eine Zeile in §1 (Adresse, Groesse, Plan).

Die Umsetzung ist als Plan 61 **M0b** eingeplant (vor M3).  Bis dahin gilt: kein Kernelvorhaben, das mehr als ~400 B braucht.
