# Herkunft von `mutos8000/kernel/c/iget.c` (AP H3, Pilot)

Stand 2026-10-31.  Quelle: UNIX V7 `usr/sys/sys/iget.c`.  Rundlauf wie in `rundlauf.md`.  Alle Zahlen **gemessen**, sofern nicht als *angenommen* markiert.

## Ergebnis

* **Origin: complete** (V7), 8 von 8 Funktionen mit V7-Text.  File-Aehnlichkeit (abs) V7 89 % -> 94 %; System III PDP-11 65 %.
* **Eigene MUTOS-Aenderungen gegenueber V7** (alle am Objektcode belegt, da der V7-Text mit genau diesen Zeilen bytegleich uebersetzt):
  1. **Freigabe-LRU statt "erster freier Eintrag":** `iget` waehlt unter den freien Eintraegen den mit dem kleinsten `i_lastr` (`oip == NULL || oip->i_lastr > ip->i_lastr`),
     setzt beim ersten Referenzieren `i_lastr = 0` (`if(ip->i_count++ == 0)`), `iput` setzt `i_lastr = time` und laesst `i_number` stehen (V7: `i_number = 0`).
     In V7 ist `i_lastr` das Lese-Vorauslese-Feld (`i_un.i_lastr`, ueberlagert `i_addr`); in MUTOS ist es ein eigenes Feld bei +46 (`mutos8000/kernel/h/inode.h`).
     Diese Aenderung steht weder in V7 noch in System III pdp11 (`iget.c`: `if(oip==NULL && ip->i_count==0)`) -- *eigen*, Quelle unbekannt (vgl. 2BSD-`iget`: *angenommen*, nicht geprueft).
  2. **Blockadressen von Hand (Z8001, big endian, `daddr_t` = long):** `iexpand` schreibt das Nullbyte zuerst (`*p1++ = 0; *p1++ = *p2++ ...`), V7 an zweiter Stelle (PDP-11-Wortordnung);
     `iupdat` prueft entsprechend das **erste** Byte (`"iaddress > 2^24"`), V7 das zweite.
  3. Flache Header: `ip->i_addr[]` statt `ip->i_un.i_addr[]`, `(struct dinode *)bp->b_addr` statt `bp->b_un.b_dino`, `(daddr_t *)bp->b_addr` statt `b_un.b_daddr`.
* Verbessert gegenueber der dekompilierten Fassung (Basislauf): `iupdat` ist jetzt **bytegleich**.  Die alte Fassung hatte den Frueh-Rueckkehr-Stil
  (`if ((flag) == 0) return;` statt V7 `if(flag != 0) { ... }`) und wich in 160 von 192 Woertern ab; K7b (`c_rueckbau.md`, Muster (A)) fuehrte das auf den aelteren `c2` zurueck.
  **Das war falsch (Befund):** mit dem V7-Quelltext (verschachtelter Block, `if(getfs(...)->s_ronly)` ohne `!= 0`) ist die Funktion bytegleich.  Welche der beiden Formen (Block oder `s_ronly` ohne Vergleich) den Unterschied macht, wurde nicht einzeln isoliert.  Die Annahme "alle Abweichungen sind `c2`" gilt nicht fuer Muster (A).

## Funktionen

| Funktion | Kernel | V7 abs (vorher -> nachher) | Klasse | Abweichung | Rundlauf |
|---|---|---|---|---|---|
| iget | 1122 | 88 % -> 88 % | veraendert | LRU (`i_lastr`), flaches `b_addr` | **gleich** |
| iexpand | 126A | 97 % -> 97 % | veraendert | Nullbyte zuerst (Z8001) | **gleich** |
| iput | 12FE | 91 % -> 91 % | veraendert | `i_lastr = time` statt `i_number = 0` | **gleich** |
| iupdat | 1372 | 81 % -> 92 % | veraendert | Nullbyte-Pruefung zuerst (Z8001), flaches `b_addr`/`i_addr`; Konstanten `IFMPC`/`IFMPB` (V7-Namen, neu in `inode.h`) statt `0030000`/`0070000` | **gleich** (vorher: nahe, 160/192) |
| itrunc | 14F6 | 89 % -> 89 % | identisch | flaches `i_addr` | nahe (61 von 93, wie vorher) |
| tloop | 15B2 | 95 % -> 95 % | identisch | flaches `b_addr` | nahe (42 von 79, wie vorher) |
| maknode | 1652 | 94 % -> 100 % | identisch | -- (`u.u_cmask` statt Makro `U_CMASK` aus `user_ext.h`: gleicher Code) | **gleich** |
| wdir | 16C2 | 87 % -> 100 % | identisch | -- (V7-Form mit `goto out`) | **gleich** |

## Rundlauf-Ergebnisse und Rueckfall

* 6 von 8 bytegleich (Basis 5 von 8).  `itrunc`/`tloop`: Objektcode **unveraendert** gegenueber der alten Fassung (gleiche Zahl abweichender Woerter); K7b-Muster (B) (*angenommen*).
* **Kein Rueckfall noetig.**  Die V7-Formen von `wdir` (`goto out`) und `maknode` (`u.u_cmask`) uebersetzen identisch zur alten Fassung.
* Der Header `iget.c` bindet weiter `user_ext.h` ein (nicht mehr noetig fuer `maknode`; Aufraeumen -> H4).

## Offene Punkte

* Herkunft der LRU-Aenderung (eigene Idee, BSD, Xenix?) -- Plan H6.
* `i_lastr` als eigenes Feld ist eine Struktur-Abweichung (kein `i_un`), die `inode.h` nicht V7-gleich macht -- erledigt in H4.


## Nachzug H6d (2026-11-03): Text der Hippe-Sammlung

Vorlage: `original/hippe-v7/usr/sys/sys/iget.c` der TUHS-Sammlung (Standardkonfiguration `conf/m.h`: `PROC_MAX`, `EXIT`, `LRUI` an; Schalterauflösung `tools/herkunft/ifdef_resolve.py`; "Hippe-Sammlung" = Name der Sammlung, nicht des Urhebers).
`iget`/`iput` in der Vorlagenform: `i_lrt` statt `i_un.i_lastr`, verschachtelte Abfrage `if(ip->i_count == 0){ if((oip == NULL) || (oip->i_lrt > ip->i_lrt)) oip = ip; }`.  `itrunc`/`tloop` standen schon im Vorlagentext (Gruppe B: nichts zu aendern).
Rundlauf (Gast `cc -O -c`, je Funktion gegen `mutos_1216`) nach der Änderung: 6 von 8 bytegleich (wie vorher); `itrunc` 61 von 93, `tloop` 42 von 79 unveraendert.

## Nachtrag 2026-11-04 (Plan 43 Gruppe B)

`tloop` ist bytegleich: `daddr_t nb = bap[i];` in einem inneren Block der Schleife.  Der Kernel testet `nb` danach aus dem Stapelplatz (`testl %FFF0(r14)`); eine getrennte Zuweisung `nb = bap[i];` laesst den Test auf `rr4` (gemessen: 5 Vergleichsformen `== (daddr_t)0`, `== 0`, `!nb`, `== 0L`, `(nb = ..) == 0` aendern daran nichts).  `itrunc` bleibt 61 von 93 (noch nicht untersucht).

## Nachtrag 2026-11-04 (Plan 43 Gruppe C)

`itrunc` ist bytegleich (iget 8 von 8): `daddr_t bn = ip->i_un.i_addr[i];` im inneren Block der Schleife, wie bei `tloop`.
