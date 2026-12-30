# m8krun

Fuehrt MUTOS-8000-Programme (Z8001, UNIX V7) direkt auf dem Host aus, ohne Kernel, U880 und Plattenabbilder, so wie `cparun` es fuer CP/M tut.
Entwurf und Abnahme: `mutos-plus/doc/plan/72_m8krun.md`.  Den Z8000-Kern liefert das Emulatorprojekt (`K1520EMU`).

```
python3 -I tools/m8krun/m8krun.py                                   # bauen (nur wenn veraltet), nach work/m8krun-*
m8krun [Optionen] [--] PROGRAMM [ARGUMENTE]
m8krun -r WURZEL -m /mnt=quellen --em256 /mnt/vmake -f /mnt/Makefile    # Beispiel: Kernelbau
```

| Option | Wirkung |
|---|---|
| `-r DIR` | Hostverzeichnis als `/` des Gasts (Vorgabe `$M8KROOT`, sonst leer) |
| `-m GAST=HOST` | weiteres Hostverzeichnis einhaengen, mehrfach moeglich |
| `-e NAME=WERT`, `--clean-env` | Umgebung (Vorgabe `HOME=/ PATH=:/bin:/usr/bin`) |
| `--time SEKUNDEN` | feste Uhrzeit fuer reproduzierbare Ergebnisse |
| `--host-tmp` | `/tmp` und `/usr/tmp` der Wurzel statt eigener je Lauf |
| `--em256` | Speicher wie auf der EM256 (64 KB ohne Schutz); **noetig fuer die ausgelieferten Werkzeuge**, deren `c2` auf der EM1024 stirbt |
| `--trace[=DATEI]`, `--max-steps N` | Systemaufrufe protokollieren, Endlosschleifen begrenzen |

* **Pipeline:** Ein-/Ausgabe wie bei einem Hostprogramm; Exitstatus des Programms, 128+N nach Signal N, 125 bei Fehlern von `m8krun` selbst.  Endet `m8krun` selbst, auch durch SIGKILL (Zeitablauf eines Aufrufers), enden alle Gastprozesse mit.
* **Verzeichnisse:** Das Arbeitsverzeichnis des Hosts ist das des Gasts (`/work`, wenn es in keinem eingehaengten Verzeichnis liegt).  Der Gast kommt aus den Verzeichnissen nicht heraus.
* **Gleichzeitige Laeufe** stoeren sich nicht: jeder hat sein eigenes `/tmp`.
* **Formate:** `E807`, `E810`, `E811`, `E831` mit Overlays; Gleitkomma bitgleich zu `fpemu.s`.
* **Aus Python:** `tools/plus/hostbau.py` (Kernelbau), `tools/userspace/hostcc.py` (einzelne Compilerschritte).

## Systemaufrufe

Umgesetzt sind alle belegten Zeilen von `sysent.c`, auch `fork`, `exec`, `pipe`, Signale, `ptrace` und `profil`.  Den V7-Fehler liefern `mount`/`umount` (`ENXIO`/`ENOTBLK`),
`stime` und `mknod` fuer Geraete (`EPERM`) sowie die unbelegten Nummern (`EINVAL`).

## Unterschiede zum Gast

1. Verzeichniseintraege kommen sortiert, und Verzeichnisse schrumpfen nach dem Loeschen.
2. `unlink("d/.")` allein meldet Erfolg, der Eintrag bleibt.
3. `chown`, set-id/sticky und Rechte ohne Lesen/Schreiben fuer den Eigentuemer gelten nur waehrend des Laufs.
4. Hostnamen ueber 14 Zeichen erscheinen gekuerzt, bei Gleichheit als 9 Zeichen, `~`, 4 Hexziffern; neue Namen werden auf 14 Zeichen gekuerzt.
5. Symbolische Links, die hinausfuehren, geben `EACCES`.
6. Geraete: nur `/dev/console`, `/dev/null`, `/dev/tty`.
7. PIDs beginnen bei 10; `kill` trifft nur Prozesse desselben Laufs; Prozesszeiten beruhen auf der Zahl der Befehle.
