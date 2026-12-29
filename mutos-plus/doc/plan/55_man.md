# Plan 55: Handbuchseiten (`man`) fuer MUTOS 8000 plus

Stand 2026-12-07, Branch `mutos-plus` (Plan 47).  **Grobplan.**  Wunsch des Projektinhabers.  MUTOS 8000 hatte kein `man`; das ist eine Ergaenzung wie
Plan 45 und gehoert deshalb nur auf `mutos-plus`.

## 1. Ausgangslage (gemessen 2026-12-07)

* **Auf den MUTOS-Disketten:** nur die Datendiskette `nroff` (Mountpunkt `/usr`, `tools/disks/bauangaben_nroff.yaml`): `bin/nroff` (39 838 B),
  `lib/term/tab1152`, `lib/term/tab1157`, `lib/tmac/tmac.s` mit `scover`, `sdisp`, `silrefs`, `skeep` (`ms`-Makros).  72 KB belegt, 172 KB frei von 244 KB
  (`best_nroff.txt` im Archiv).  Kein `man`, keine `-man`-Makros, keine Handbuchseiten.
* **Feste Pfade in `nroff`** (Zeichenketten im Binary): `/usr/lib/tmac/tmac.xxxxx` (Makropaket nach `-m`), `/usr/lib/term/tab37` (Vorgabe-Terminal;
  `tab37` fehlt auf der Diskette, vorhanden sind nur `tab1152`/`tab1157`), `/tmp/taXXXXX`.
* **In V7** (`original/unix-v7/`): `bin/man` ist ein Shellskript (`cd /usr/man`, dann `nroff $opt -man man$sec/$i.*`; die Schalter `-t`/`-e`/`-k`
  brauchen `troff`, `eqn`, `tc` und fallen weg); `usr/lib/tmac/tmac.an` 3941 B; `usr/man/man0`..`man8` zusammen 1,5 MB (`man1` 636 KB).
* **Seiten fuer vorhandene Programme** (Zuordnung ueber die Zeile `.SH NAME` in `man1`/`man8`, Skript in der Sitzung vom 2026-12-07):
  * Programme der Originaldisketten (`userspace/*` ohne Werkzeugkettenteile, dazu `cc`, `nroff`): 47 Seiten, 122 292 B Quelltext; ohne V7-Seite: `convert`, `hex`, `mt`.
  * V7-Ergaenzungen (Plan 45, `userspace/ergaenzung/`): 35 Seiten, 57 643 B; ohne eigene Seite: `diffh` (steht bei `diff`), `yes`.
  * zusammen 82 Seiten, 179 935 B.  Dazu `intro` je Abschnitt (1244, 7550, 2268 B fuer 1, 2, 3).
* **Platz:** eine 26 x 128-Diskette fasst 494 Bloecke = 244 KB nutzbar.  Ganzes V7-Handbuch passt erst mit Plan 49 (780 KB) oder 51 (Festplatte).

## 2. Ziel

`man NAME` und `man N NAME` zeigen im Gast die Seite mit dem Original-`nroff -man` an, fuer jedes Programm, das auf `mutos-plus` vorhanden ist.
Seiten zu Programmen, die es auf MUTOS nicht gibt, kommen nicht auf die Disketten.  MUTOS-eigene Abweichungen werden dokumentiert, nicht verschwiegen.

## 3. Arbeitspakete

| AP | Inhalt | Abnahme |
|----|--------|---------|
| **M1** | `nroff -man` im Gast: `tmac.an` (V7, unveraendert) neben die `ms`-Makros, Terminaltabelle klaeren (`-T1152`/`-T1157` oder `tab37` als Verweis); eine Seite (`cat.1`) setzen | Ausgabe einer Seite im Gast gleich einer Erwartung (Herkunft: Handvergleich mit `groff -man -Tascii`, Unterschiede benannt) |
| **M2** | `man`-Skript: V7-Text, angepasst auf MUTOS (nur `nroff`; Zweige `-t`/`-e`/`-k` entfernt oder mit Meldung; Suchpfad siehe M3); Seitenwahl mit `more`-Ersatz offen (V7 hat kein `more`) | `man ls`, `man 1 ls`, `man nichtda` (Meldung) im Gast |
| **M3** | Ablage: Originalseiten (122 KB) auf eine Diskette `man` (Mount `/usr` wie `nroff`: `nroff`, Terminal, `tmac.an`, `tmac.s*`, `man/man1`, `man/man8`); die Seiten der V7-Ergaenzungen (58 KB) auf `v7erg1`/`v7erg2` unter `/v7/man/man1`, das Skript sucht `/usr/man` und `/v7/man`.  Platz je Diskette messen (Bloecke + Inodes), Bauangaben, `bau_alle.py`, Satz in `release.py` | Diskette baut; `man` findet Seiten auf beiden Datentraegern |
| **M4** | Seiten fuer MUTOS-eigene Programme und Abweichungen: `hex`, `convert`, `mt`; Z8000-`as`/`a.out` (Magic E807, `doc/werkzeugkette/objformat.md`), `cc`-Unterschiede; als neue `-man`-Quellen, Englisch wie die V7-Seiten | Seiten setzen ohne `nroff`-Meldung; Inhalt gegen die Rekonstruktion geprueft |
| **M5** | Pruefung aller Seiten: jede ausgewaehlte Seite im Gast setzen, Ausgabe ohne Fehlermeldung, nicht leer; `.so`-Verweise aufloesen | Gast-Test (Marke `gast`) ueber alle Seiten |
| **M6** (spaeter) | Ganzes Handbuch, sobald Plan 49 oder 51 Platz schafft; vorformatierte `cat`-Seiten als Alternative messen (Platz gegen Zeit) | nach dem jeweiligen Plan |

## 4. Offene Fragen

1. Mountpunkt: `nroff`/`man` und die C-`usr`-Diskette wollen beide `/usr`.  Reicht "entweder uebersetzen oder lesen", oder bekommt `man` einen eigenen
   Mountpunkt und `nroff` die Makros per Pfadpatch (Plan 47 erlaubt Abweichungen; dann in `mutos-plus/doc/abweichungen.md`)?
2. Welche Terminaltabelle passt zum A5120-Bildschirm und zu `tty1` (`tab1152`, `tab1157`; Herkunft der Namen nicht belegt)?
3. Seitenweise Anzeige: V7 hat kein `more`/`pg`; Seiten sind laenger als 24 Zeilen.  Eigenes kleines Programm oder `ed`-Trick?
4. Sprache der neuen Seiten (M4): Englisch wie V7 (*Annahme* dieses Plans), Projektdoku bleibt Deutsch.

## 5. Abhaengigkeiten

Keine harte: M1-M5 laufen mit den heutigen Disketten.  M3 beruehrt `v7erg1`/`v7erg2` (Plan 45 E6) und `tools/disks/release.py`.  M6 haengt an Plan 49/51.

## 6. Stand (Plan 71 E2, 2026-12-29)

Auf der Plattenwurzel umgesetzt (`tools/userspace/manbau.py`, `mutos-plus/userspace/man`); Disketten ohne `man`.

* **Auswahl** folgt dem Abbild: Seiten aus man1/man8 nur fuer vorhandene Programme, man2/man3 nur fuer Symbole der `libc.a`/`libm.a`.  Quelle sind die V7-Seiten
  (`original/unix-v7`, keine Kopien); eigene Seiten fuer `hex`, `convert`, `mt`, `format`, `kstat`, `uname`, `more`, `man`, `yes`, `lpr`, `gkermit`, `fsck` und `a.out(5)`.
* **Vorgesetzte Seiten** (`/usr/man/cat?`), beim Plattenbau mit dem MUTOS-`nroff` unter `m8krun` gesetzt.  `man` zeigt sie mit `more` (eigenes Programm, 22 Zeilen, weil die
  Konsole selbst nach 23 Zeilen anhaelt).  Mit Optionen setzt `man` neu mit `nroff`.
* **Einschraenkung:** `nroff` stirbt auf der EM1024 bei Seiten ueber ein Blatt mit SIGSEGV (Plan 71 §4); dort gehen nur die vorgesetzten Seiten.
* `as(1)` und `adb(1)` sind V7-Seiten fuer die PDP-11 und tragen einen Hinweis.
* Tests: `test_plus_man.py`.
