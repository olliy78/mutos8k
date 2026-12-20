# W10ar: die 9 uebersehenen Programme mit `xcc` bytegleich (Plan 52 Abschnitt 5c Punkt 3)

Stand 2026-12-07.  Vorgaenger: `wk_w10aq.md`.  Branch `us-wk-w10ar`.

**Ergebnis (gemessen): cmp, dd, dcheck, icheck, mkfs, mt, sync, getty und sh bauen mit `pipeline.py bau X --xcc --libc alt` BYTEGLEICH
(`vergleich`: BYTE-IDENTICAL).  `XCC_GLEICH` hat jetzt 52 Programme; offen sind c1, as (beides Quellarbeit, W6/W7) und adb (noch nicht rekonstruiert).**
mt war ohne c2x-Arbeit schon gleich (4326/4326, nur nie in die Liste eingetragen).

## Aenderungen
1. **Variante `c2xc1` (Gruppe 1/M/H, eigenes Modul `mutos8000/userspace/c2/c2x_c1/c26.c`)**: die Gruppe 1 aus W10ao (R62, R48) ist aus `c20.c` ausgelagert (`c20.o` sprengte
   mit den neuen Regeln die Symboltabelle von `as`, *symbol table overflow*; wie `c22.c`-`c25.c`), `c2gegen.py var` kopiert sie als `c26.c`.
   * Buchstabe `1` (`xc1pass`): R61 (cmp), R35-R37 (dcheck), R46 samt langem Teil, R47, R48 in der allgemeinen Form (icheck), R67, R8, R9 (getty).
     R66 (dd: kein `djnz` hinter `ldb @r2,rl3`) ist eine Bedingung in `addsob` (`c21.c`, nur unter `C2X_C1`).  Ein Gruppenschalter gilt fuer alle Regeln;
     die Programme der Gruppe stehen in `pipeline.C2_MIT_C1` (c1 cmp icheck dcheck dd getty), fuer alle anderen sind die Regeln aus (`C2_NUR_C1`).
   * Buchstabe `M` (`xmkpass`): R49-R59 von mkfs (`uspace.c2_mkfs_s`), zustandsbehaftet (R49/R51: `xali`, `xfwd`), neuer Ausgabe-Opcode `nop` (R58, `XNOP`).  `C2_NUR_MK`.
   * Buchstabe `H` (`xshpass`): R11-R14, R16 von sh; Opcode `wval` (R16, `XWVAL`).  **Der Pass nutzt keine c2-Halde** (statische Puffer `xsb`, `xsq`, `xtm`):
     `addsob` liest ein nie initialisiertes `refc` (F6), jede Halden-Allokation am Funktionsende verschiebt, was spaetere Funktionen als Rest sehen.
2. `C2_AUS["sh"]` schaltet jetzt **alle** allgemeinen Regeln ab (R17-R133, R15); gemessen: ueber die 20 sh-Module liefert das Hostmodell dieselben Texte wie vorher,
   nur R11-R14, R16 feuern.  Ohne das bekam sh die allgemeinen c2x-Buchstaben `mwWs6angouv` und verlor `djnz` / hatte `cp r2` statt `cp r3`.
3. `xcc_je_modul` kennt das Verzeichnis `v7fix_s` (sh wird aus der V7-Variante `v7fix` gebaut): Module ohne Fundstelle laufen mit dem ausgelieferten c2 (`cc -O`),
   nur 8 von 20 sh-Modulen mit c2x `-xH`.  `XCC_VARIANTE = {"sh": "v7fix"}` fuer `xccalle` (bau `--variante v7fix`, `vergleich --ist v7fix`).
4. **libc_alt fuer sync, getty, sh** (`libc_alt.py members/quelle/bau`; ohne eigenes Archiv bindet `xcc` nicht: `Undefined: _sync`).  sync braucht `sync.members.zusatz`
   (Glieder `fakcu` = `__cleanu`-Stummel und `sync` = `_sync` aus der ausgelieferten libc, `src=S`); getty, sh liefen mit `members_auto` ohne Zusatz.
5. `uspace.py`: Umgebungsvariable `USERSPACE_KEEPS=1` hebt beim `--xcc`-Bau die von c2x erzeugte `.s` als `work/bau/NAME.keep.s` auf (Fehlersuche; so fand sich
   `cp r2,` ohne Operand = `copy()` kennt nur zwei Zeichenketten).
6. `XCC_GLEICH` + cmp dd dcheck icheck mt mkfs sync getty sh; `tests/test_userspace_pipeline.py` 52.

## Messung
| Programm | Gruppe / Regeln | Bytes (xcc) |
|---|---|---|
| cmp | 1 (R61, R62) | 4640/4640 |
| dd | 1 (R66, R67) | 7280/7280 |
| dcheck | 1 (R35-R37, R4-Reuse) | 4498/4498 |
| icheck | 1 (R46 lang, R47, R48 allgemein) | 6526/6526 |
| mkfs | M (R49-R59) | 8390/8390 |
| mt | -- | 4326/4326 |
| sync | libc_alt | 116/116 |
| getty | libc_alt (R8, R9 mit 1 -- Programm in `C2_MIT_C1`) | 1150/1150 |
| sh (v7fix) | H (R11-R14, R16), libc_alt | 18280/18280 |

Bild c2xc1: 25434 B (1 + R35-R67) -> 26176 B (R46/R48-Form) -> 30400 B (M) -> 32922 B (H).  Nur Programme der Gruppe brauchen sie.

## Lehren
* `xccgap` kennt nur die Regeln des Hostmodells; fuer sh war die Luecke wegen der Variante `v7fix` unsichtbar (`neu_s` fehlt) -- `xcc_je_modul` musste die Variante kennen.
* Eine c2x-Gruppe schaltet alle ihre Regeln gemeinsam: Programme mit eigenem Gruppenbuchstaben duerfen die Regeln der anderen im Hostmodell nicht abweichend schalten
  (`C2_NUR_*`/`C2_AUS` pruefen!).
* Bei Fehlern im Assembler immer zuerst die `.s` aufheben (`USERSPACE_KEEPS=1`).

## Offen
* c1 (W6), as (W7), adb (Rekonstruktion), Kleinkram (Plan 52 5c Punkt 4).
* Die 65-Module-Regression von `c2gegen` (`lauf ... --null`) und der `xpush`-Lauf wurden fuer c2xc1 in diesem Paket **nicht** wiederholt; der Standard-c2 ist tokengleich
  (`tokcheck` OK), die anderen Varianten enthalten die neuen Gruppen nicht (`#ifdef C2X_C1`).
