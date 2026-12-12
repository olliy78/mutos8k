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

## 2. Wer kennt die festen Adressen? (Befund 2026-12-11, *abgeleitet*)

* **Beide U880-Fassungen** (`mutos_io/src/mutosio.mac` UDOS und `mutos_io/cpa/src/mutoscpa.mac` CP/A) holen die Adresse jeder Nachricht **zur Laufzeit**:
  der Kernel (`mapaddr`) legt sie in das Wort bei **0006** in Segment 0, `ISR_ANFRAGE` liest sie dort (`LD HL,(4006H)` ueber das Fenster) und merkt sie im DCB (+4/+5).
  Eine Suche nach den Adressen D26A, D2A2, D416, D532, D540, D558, D566 in beiden Quellen findet nichts.
* Fest auf der U880-Seite sind damit nur: das Wort **0006**, die Tabelle **EB80** (`M8KBOOT`), Segment 0 ab 0000 als Ladeziel.
* Folge (*Annahme*, zu messen): der Block D266..D586 und `cfree` koennen **an eine andere feste Adresse** wandern, ohne `mutos_io` zu aendern.
  Die Angabe "Postfach bei D532 ist der U880-Seite bekannt" (`CLAUDE.md`, `feste_adressen.md` Klasse F) ist fuer die Nachricht selbst wohl zu streng;
  fest ist der Verweis bei 0006.  Pruefung: Plan 61 M0b (unten).
* Was sonst noch an den Adressen haengt: `ps`/`pstat` lesen ueber die Tabelle bei 023C (keine festen Datenadressen); der Debugger-Waechter von K6.5 beobachtet D532
  (Testwerkzeug, anzupassen).  Weitere Stellen sucht M0b vollstaendig (`rg` nach den Adressen in `tools/`, `tests/`, `versuche/`).

## 3. Kernelstapel

Der Kernelstapel teilt sich den oberen Teil des `u`-Blocks mit `u_fparea` (+15C..+3FC, 672 B; `kernel/h/user.h`).  Wie tief er heute reicht, ist **nicht gemessen**.
Neue Funktionen (Plattencache, segmentierte Kopierhelfer, Uhr) verlaengern Aufrufketten aus Unterbrechungen heraus.  Messung (Plan 61 M0b): u-Block beim Start mit
Muster fuellen (nur `u_fparea`), nach Lastlaeufen den tiefsten ueberschriebenen Punkt bestimmen; Reserve angeben.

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
