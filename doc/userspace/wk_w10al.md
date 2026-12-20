# W10al Teil 1: Regressionsschutz `xcc` nach W10ak2 (x4cnt)

Stand 2026-11-29.  Plan 52, W10.  Vorgaenger: `wk_w10ak2.md`.  Branch `us-wk-w10al`.

**Ergebnis (gemessen): alle 40 Programme, die in W10s..W10ak2 mit `xcc` bytegleich waren, sind mit dem c2x von W10ak2 (Grundvariante 25460 B, mit `x4cnt`)
neu gebaut weiterhin BYTE-IDENTICAL.  Kein Ausfall; `x4cnt` hat keine Folgen ausserhalb von passwd.  `as --xcc`: 4140 von 5891 Befehlen, 725 Bloecke wie erwartet.**

## Werkzeug
`pipeline.py xccalle [--nur A,B] [--ausgabe DATEI]`: Liste `XCC_GLEICH` (40 Namen, aus den Berichten zusammengestellt; Stichprobe `as` getrennt).  Je Programm ein Kindprozess
`bau NAME --xcc --libc alt`, dann `vergleich NAME --ist neu_x`; Parser `xcc_zeile` liest `bytes N of M equal` und `BYTE-IDENTICAL`, `xcc_tabelle` schreibt die Tabelle.
Ein Ausfall bricht den Lauf nicht ab.  Host-Test `test_xccalle_liste_und_parser` (Liste ohne Doppelte, alle in `PROGRAMME`, Parser).
Anmerkung: die Liste hat 40, nicht 41 Namen; `sync` (ready, W10u/v) wurde nie gebaut (Fehler in W10v) und ist nicht enthalten.

## Tabelle (ein Hintergrundlauf, `bau --xcc --libc alt`; Variante je Programm: ld c2xld, cc c2xcc, c0 c2xc0, convert c2xcv, sonst c2x)
| Programm | Bytes gleich / gesamt | BYTE-IDENTICAL |
|---|---|---|
| echo | 2152 / 2152 | yes |
| rm | 5766 / 5766 | yes |
| wc | 4132 / 4132 | yes |
| cat | 4072 / 4072 | yes |
| df | 3546 / 3546 | yes |
| size | 4048 / 4048 | yes |
| chmod | 3694 / 3694 | yes |
| chown | 5506 / 5506 | yes |
| clri | 3558 / 3558 | yes |
| ln | 4314 / 4314 | yes |
| mkdir | 3934 / 3934 | yes |
| mknod | 3938 / 3938 | yes |
| rmdir | 4144 / 4144 | yes |
| pwd | 3444 / 3444 | yes |
| kill | 3792 / 3792 | yes |
| who | 6646 / 6646 | yes |
| stty | 5814 / 5814 | yes |
| umount | 4096 / 4096 | yes |
| mount | 4272 / 4272 | yes |
| init | 4962 / 4962 | yes |
| login | 9904 / 9904 | yes |
| ls | 8244 / 8244 | yes |
| hex | 4310 / 4310 | yes |
| pstat | 6850 / 6850 | yes |
| mv | 6820 / 6820 | yes |
| ncheck | 5062 / 5062 | yes |
| nm | 6012 / 6012 | yes |
| ar | 10034 / 10034 | yes |
| cp | 3576 / 3576 | yes |
| date | 5758 / 5758 | yes |
| strip | 4014 / 4014 | yes |
| od | 5536 / 5536 | yes |
| pr | 8294 / 8294 | yes |
| ps | 7830 / 7830 | yes |
| tar | 16984 / 16984 | yes |
| ld | 10710 / 10710 | yes |
| cc | 6520 / 6520 | yes |
| c0 | 26810 / 26810 | yes |
| convert | 4586 / 4586 | yes |
| passwd | 9124 / 9124 | yes |

40 von 40 gleich.  Laufzeit des Gesamtlaufs mit as etwa 2 Stunden (Baeue je 25-40 s, c0/tar/ld laenger, as 383 s ohne Ergebnis).

## as (Stichprobe)
* Erster Lauf im frischen Worktree: `Fatal error in /usr/lib/c2x`, `ld:as_code.o: cannot open`, kein Binary (383 s).  Ursache (gemessen): im Worktree fehlte
  `mutos8000/userspace/as/work/bau/neu_s/` (ignoriertes Verzeichnis); `xcc_je_modul` liest die einfachen `.s` dort, um je Modul die Schalter zu waehlen und `S` fuer `as_code` zu setzen.
  Ohne das Verzeichnis kam `as_code` ohne `S` und mit allen Modulen unter c2x -- der bekannte Fall (F5, 64-KB-Grenze).  Umgebungsfehler, keine Folge von `x4cnt`.
* Gegenprobe: ein c2x ohne `x4cnt` (Variante gebaut, 23104 B Datei) loeste das Problem im frischen Worktree **nicht** (Bau haengt, 40 min Limit); also nicht `x4cnt`.
* Mit kopiertem `neu_s/`: **as** Binary 35330 B (418 s), Text 21596, Befehle **4140 von 5891** gleich, 725 Differenzbloecke -- wie W10ac/W10aj.
* Hinweis fuer neue Worktrees: `userspace/*/work/bau/neu_s*` (einfache `.s`) mitkopieren, sonst baut `as --xcc` falsch.

## Budget
Gesamtlauf xccalle 1 (41 Programme), c2x-Variante ohne `x4cnt` 1 Bau, as-Bauten 3 (Fehlstart ohne `neu_s`, haengende Gegenprobe, guter Lauf).  Keine c2x-Aenderung im Repository.

## Offen
ed (`C2X_ED`, 35 Bloecke), cpp (R101-R112), c21 (spaete `xorb`-Einfuegung) wie in `wk_w10ak2.md` (W10al Teil 2).
