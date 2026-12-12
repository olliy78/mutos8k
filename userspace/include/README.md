# Header der Systemdisketten (`/usr/include`, `cc1:/include`)

Quelle der 14 Header, die `w9d.py` auf die neuen Disketten `usr` und `cc1` kopiert (Stand 2026-12-12, *gemessen*: Vergleich mit den Originaldisketten).

| Datei | Quelle im Repo | Gleich dem Original? |
|---|---|---|
| `ar.h ctype.h execargs.h grp.h math.h pwd.h signal.h symbol.h time.h` | Kopie aus `original/unix-v7/usr/include/` | ja (cmp) |
| `sgtty.h` | Kopie aus `original/hippe-v7/usr/include/` | ja (cmp) |
| `a.out.h stdio.h sys/stat.h sys/types.h` | **keine** (fehlen hier) | -- |

Die vier fehlenden Header sind MUTOS-Fassungen der V7-Header (Kommentare entfernt; `stdio.h` mit geaendertem `getc`/`putc`-Makro und
`popen`-Deklaration).  Im Repo gibt es sie nur als Dateien auf den Originaldisketten.  Sie werden **nicht** stillschweigend von der
Originaldiskette ins Repo kopiert: `w9d.py` sucht sie in `userspace/include/` und meldet sie sonst als fehlend (Entscheidung des
Projektinhabers offen).  Zum Erproben gibt `--include-ersatz DIR` einen (nicht eingecheckten) Ordner mit diesen vier Dateien an.
