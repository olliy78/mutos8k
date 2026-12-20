# Header der Systemdisketten (`mutos8000/userspace/include/`)

Quelle der 14 Header von `usr:/include` und der 11 von `cc1:/include` (W9d, Stand 2026-12-12).  `w9d.py` legt sie auf die Quelldiskette `S0`;
von dort kommen sie mit `cp` auf die neuen Disketten `usr` und `cc1`.  Alles *gemessen*: Vergleich Byte fuer Byte mit den Dateien der
Originaldisketten (`w9d.py --check`, wenn die Originaldisketten da sind); die Abweichungen zu V7 mit `diff -w` gegen `original/unix-v7/usr/include/`.

## Herkunft

| Datei | Quelle im Repo | zu V7 |
|---|---|---|
| `ar.h ctype.h execargs.h grp.h math.h pwd.h signal.h symbol.h time.h` | V7-Text (`original/unix-v7/usr/include/`) | **gleich** (9 Dateien) |
| `a.out.h` | MUTOS-Fassung, rekonstruierte Quelle (Text von der Originaldiskette `usr`) | abweichend |
| `sgtty.h` | gleich `original/hippe-v7/usr/include/sgtty.h` (Sammlung, MUTOS-Fassung des V7-Headers) | abweichend |
| `stdio.h` | MUTOS-Fassung (Text von der Originaldiskette) | abweichend |
| `sys/stat.h`, `sys/types.h` | MUTOS-Fassungen (Text von der Originaldiskette) | abweichend (nur Kommentare/Leerraum) |

`cc1:/include` hat dieselben Dateien ausser `grp.h` und `sys/` (11 Stueck); die Kopien sind byteweise gleich denen auf `usr`.
Zwei Dateien (`sgtty.h`, `sys/*`, `grp.h`) tragen auf den Originalen noch Zeitstempel und gid 1 von 1986, die uebrigen gid 0 (Satztabelle `mutos8000/userspace/systemsatz/satz.txt`).

## Unterschiede zu V7, je Datei

* **`a.out.h`**: Kommentare entfernt; **`A_MAGIC1 0xE807`, `A_MAGIC3 0xE811`, `A_MAGIC4 0xE805`** (Z8000-Magic statt `0407/0411/0405`),
  **`A_MAGIC2` fehlt** (daher laesst `nlist` in der `libc` den Zweig `A_MAGIC2` weg, `wk_w8.md` Befund 4); `AF_STRIP 0x0001`;
  `struct nlist`: `n_type` ist `char` mit `n_unused` (V7: `int n_type`), `n_value` `unsigned`.
* **`sgtty.h`**: `struct sgttyb` mit `short sg_flags` und den Feldern `sg_nldly sg_crdly sg_htdly sg_vtdly sg_width sg_length` (V7: `int sg_flags`
  und nur Erase/Kill/Geschwindigkeit); Flag-Bits `SCOPE 0400`, `INDCTL 01000`, `XTABS 02000`; die V7-Verzoegerungsmasken (`NLDELAY` ... `BS1`) fehlen
  (dafuer die Felder).  Das ist die erweiterte `stty` von MUTOS (`doc/userspace/stty.md`).
* **`stdio.h`**: `getc` und `putc` pruefen zusaetzlich `_IOWRT` bzw. `_IOREAD` (ein im falschen Modus offener Strom fuehrt nicht ins Leere:
  `getc(p)` ist `((!((p)->_flag&_IOWRT)&&(--(p)->_cnt>=0))? ... :_filbuf(p))`, `putc` entsprechend mit `_IOREAD`); Deklaration **`FILE *popen();`** neu.  Sonst gleich V7.
* **`sys/stat.h`**: Kommentare und Einrueckung der `#define S_I...` entfernt, `short st_uid;`/`st_gid;` ohne Leerraum; Inhalt gleich V7.
* **`sys/types.h`**: Kommentare entfernt; Inhalt (Typen, `major`/`minor`/`makedev`) gleich V7.

## Pruefung

`python3 -I tools/userspace/w9d.py --check` meldet je Datei `identical` oder `differs` gegen die Originaldiskette `usr` (nur wenn sie vorhanden ist),
und das Ergebnis von `w9d.py vergleich` bestaetigt es auf den neuen Disketten.

## Anmerkung zur Herkunft der 5 MUTOS-Fassungen

Diese fuenf Dateien sind im Repo bisher **nur** als Dateien der Originaldisketten belegt; der Text hier ist von dort uebernommen
(Anweisung des Auftraggebers, 2026-12-12), weil es keine andere Quelle gibt.  Wird spaeter eine aeltere Quelle gefunden, ersetzt sie diese Dateien.
