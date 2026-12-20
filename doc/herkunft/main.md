# Herkunft von `mutos8000/kernel/c/main.c` (AP H3)

Stand 2026-10-31.  Quellen: UNIX V7 `usr/sys/sys/main.c` (`main`, `iinit`) und `usr/sys/dev/bio.c` (`binit`; V7 hat `binit` in `bio.c`, hier bleibt es nach der Kernelreihenfolge bei 07D2).  Alle Zahlen **gemessen**, sofern nicht als *angenommen* markiert.

## Ergebnis

* **Origin: complete** (V7).  Dateiaehnlichkeit V7 83 % -> 88 %, System III PDP-11 44 % -> 45 %; `main` 83 % -> 88 %.
* Rundlauf: **2 von 3 bytegleich, wie vorher.**  `binit` (07D2) weicht **1 von 84 Woertern** ab (wie vorher): im Objekt liegt `b_error` bei +15 statt +14 (siehe `c_rueckbau.md`, K7c); die V7-Form aendert daran nichts.
* Abweichungen gegenueber V7 (markiert): `proc[0].p_addr = 0`, `p_size = 0` (V7 `ka6->r[0]`, `USIZE`); `kstub()` an Stelle von `clkstart()` und ein zusaetzliches `spl0()`
  (Zweck *angenommen*: Interrupts freigeben); `SUPERB` braucht `(daddr_t)` (gemessen in `param.h`); `binit` setzt zusaetzlich `b_error = 0` und hat einen `devtab`-Zeiger; `buffers` ist nur `extern`.
  `btoc` (256-Byte-Click), `USIZE 4` und `RO 2` stehen lokal (nicht in `param.h`).
* Kein System-III-Zug.  Rueckfall: keiner.

| Funktion | Kernel | Klasse | Rundlauf |
|---|---|---|---|
| main | 0674 | veraendert | **gleich** |
| iinit | 0746 | identisch | **gleich** |
| binit | 07D2 | veraendert (`b_error`) | nahe (1/84, wie vorher) |


## Nachzug H6d (2026-11-03): Text der Hippe-Sammlung

Vorlage: `original/hippe-v7/usr/sys/sys/main.c` der TUHS-Sammlung (Standardkonfiguration `conf/m.h`: `PROC_MAX`, `EXIT`, `LRUI` an; Schalterauflösung `tools/herkunft/ifdef_resolve.py`; "Hippe-Sammlung" = Name der Sammlung, nicht des Urhebers).
`binit`: die MUTOS-Zeile loescht jetzt das Byte `b_xmem` (+14) statt `b_error` (+15); das war die eine abweichende Stelle (Wort `0015` statt `0014`), der Kernel loescht +14.
Rundlauf (Gast `cc -O -c`, je Funktion gegen `mutos_1216`) nach der Änderung: `binit` vorher 1 von 84 Woertern, jetzt **bytegleich** (Rundlauf und Gesamtbau: 191 von 227 aus C).
