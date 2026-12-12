# Laufproben (Plan 53 B2, Differenzprobe)

Stand 2026-12-12, Branch `mutos-plus`.  Werkzeug `tools/plus/laufprobe.py`, Proben `tests/laufprobe/<prog>/{befehle.sh,soll.txt}`,
Eingaben `tests/laufprobe/eingabe/`, Test `tests/test_plus_laufprobe.py`.  Testtiefe nach Plan 53 §5: nur "laeuft es und verhaelt es sich wie das Original".

## 1. Aufruf

    python3 -I tools/plus/laufprobe.py soll    [NAME...]             # mit den Originalen aufnehmen (zwei Laeufe, nur bei Gleichheit geschrieben)
    python3 -I tools/plus/laufprobe.py pruefen [NAME...] [--bin DIR] # Kandidaten DIR/NAME oder DIR/NAME.bin; ohne --bin die Originale
    python3 -I tools/plus/laufprobe.py liste

Exit 0 gleich, 1 Abweichung/Haenger/Kandidat fehlt, 77 Emulator oder Disketten fehlen.  10 Proben je Boot, 2 Sitzungen nebeneinander;
alle 18 Proben dauern etwa 3 min (*gemessen*: 136-154 s je Sitzung).

## 2. Ablauf und Vergleich

Laufwerk D = `/v7`: `bin/` Pruefling, `h/` Helfer (immer Originale: cat ls echo od cmp cp rm mkdir rmdir ar nm kill), `t/` Skripte, `in/` feste
Eingaben (mtime 1987).  Jede Probe laeuft im leeren Ordner `/tmp/w_NAME`; Ausgabe und Fehlerausgabe stehen zusammen in einer Datei, Exitstatus
als `r=$?`, erzeugte Dateien gibt das Skript selbst aus (`cat`, `ls -l`, `od`, `cmp`).  Letzte Zeile `PROBE-ENDE`; fehlt sie, ist die Probe rot
(Haenger).  Haenger-Grenzen: 600 Mio. Takte je Probe, 900 s je Sitzung.  Haengt eine Probe, sind alle folgenden derselben Sitzung ebenfalls rot:
dann einzeln nachfahren.

Normalisiert wird nur, je Programm: Datumsspalte von `ls -l` (chmod ln mknod mv strip chown cp), Anmeldezeit der echten `/etc/utmp` (who),
Prozessnummern vor `Terminated`/`Killed` (kill), bei date die laufende Uhr (Jahr 20xx) und die Sekunden.

**Exitstatus:** `od` und `sync` setzen im Erfolgsfall keinen (*gemessen*: r=72, r=207, r=194, r=182) -- ein neu gebautes Programm darf dort
abweichen, die Proben geben ihn deshalb nicht aus.

## 3. Was je Programm geprueft wird

| Programm | geprueft | Fehlerfall | nicht geprueft / Grund |
|---|---|---|---|
| chmod | oktal und symbolisch, mehrere Dateien, `ls -l` | fehlende Datei, falscher Modus, ohne Argument | Rechtewirkung (alles laeuft als root) |
| kill | Vorgabesignal und -9 an eine Endlosschleife, `wait` | fremde PID, ohne/unsinniges Argument | Prozessgruppen |
| ln | harter Verweis, Ziel im Verzeichnis, Inhalt nach `rm` | vorhandenes Ziel, fehlende Quelle, Verzeichnis | ueber Dateisystemgrenze |
| wc | ein/mehrere Dateien, `-l -w -c`, stdin, leer, binaer | fehlende Datei | |
| size | Programm, Objekt, mehrere | keine Objektdatei, fehlt | Ueberlauf grosser Segmente |
| pwd | Tiefe, Wurzel, ueber Mount-Grenze | geloeschtes Arbeitsverzeichnis | |
| mknod | c/b mit Major/Minor, `ls -l` | vorhanden, falscher Typ, zu wenig Argumente | Benutzbarkeit des Geraets; `p` |
| who | echte und feste utmp, `am i`, leer | fehlende Datei | |
| mv | Umbenennen, in/aus Verzeichnis, Verzeichnis umbenennen, mehrere | fehlt, identisch, ohne Argument | ueber Dateisystemgrenze |
| nm | crt0.o und libc-Glieder, `-n -r -g -u -p -o` | ohne Symbole, falsches Format, fehlt | |
| strip | Objekte (Groesse, `od -x`, `nm` danach), schon gestrippt | falsches Format, fehlt | Lauffaehigkeit nach strip eines ungestrippten Programms (keins auf den Disketten) |
| chown | numerisch, `root`, mehrere | unbekannter Name, fehlende Datei, ohne Argument | nur root in `/etc/passwd` |
| pr | Seitenkopf, `-l -t -2 -3 -w -h +N -m -s`, stdin | fehlende Datei | Kopf mit laufender Zeit (stdin ohne `-t`), Warten auf Terminal |
| ar | `r t tv p d q m x cr rv`, Archivbytes (`od -c`) | fehlendes Glied/Archiv, kein Archiv | `a b i l u` |
| od | Vorgabe, `-c -b -x -d -o`, Offset, stdin, leer | fehlende Datei | |
| cp | Datei, Programm (danach ausgefuehrt), in Verzeichnis, Ueberschreiben | auf sich selbst, fehlt, ohne Ziel | |
| date | anzeigen, setzen (1987, 1980), `-u` | unlesbares Datum | wtmp-Eintraege; Zeitzone ausser GMT |
| sync | laeuft und kehrt zurueck, Datei bleibt | **keiner** (kennt keine Argumente und meldet nichts) | die Wirkung (Zurueckschreiben) ist ohne Absturz nicht beobachtbar |

Die Proben sagen nichts ueber nicht aufgerufene Schalter oder Grenzfaelle (Plan 53: hohe Abdeckung nur fuer geaenderte Programme).

## 4. Wirksamkeitsnachweis (gemessen 2026-12-12)

* `soll` mit den Originalen: je Probe zwei Laeufe gleich.
* `pruefen` mit den Originalen: 18 ok, 0 FAIL (Exit 0).
* Falsche Kandidaten (`cp` als `mv`, `mv` als `cp`, `cat` als `wc`, `echo` als `kill`): 4 von 4 rot (Exit 1).  Der Helfer `kill -9` in der
  kill-Probe verhindert, dass ein wirkungsloses `kill` die Sitzung haengen laesst.
* Haenger (`cat` als `pwd`, liest vom Terminal): `pwd` und die folgende `who` rot mit "no output (hang)", Sitzung endet nach 52 s (Exit 1).
