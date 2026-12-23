# MUTOS 8000: Geschichte und Ueberlieferung

Stand 2026-12-22.  Dieses Dokument sammelt, was ueber Entstehung und Auslieferung von MUTOS 8000 bekannt ist.  Woher der **Code** kommt,
steht im Bericht [`README.md`](README.md).

Kennzeichnung: **Literatur** = Angabe aus einer Sekundaerquelle, hier nicht nachgeprueft; **gemessen** = an den Disketten oder am Code
belegt; **vermutet** = unsere Deutung.

## 1. Die MUTOS-Familie (Literatur)

MUTOS steht fuer "Multi User Time Sharing Operating System", die UNIX-kompatible Systemfamilie von Robotron.  Angaben nach
robotrontechnik.de (`html/software/mutos.html`, `html/computer/k1600.html`, `html/computer/a5120.html`; lokale Spiegelung):

| System | Rechner | Prozessor |
|---|---|---|
| MUTOS 1600 (auch 1630) | K1630 | K1600-Familie, auf Anwenderebene PDP-11-kompatibel |
| **MUTOS 8000** (auch "MUTOS-U") | A5120.16 | U8001 (Z8001) |
| MUTOS 1700 | A7100, A7150 | K1810WM86 (8086) |
| MUTOS 1834 | EC1834 | K1810WM86 |
| MUTOS 1800 | K1840 | 32 Bit |

* Die Entwicklung begann Anfang der 80er Jahre mit der Portierung von UNIX auf den K1630.  Daraus wurde spaeter MUTOS 8000 abgeleitet.
* MUTOS 8000 entstand in Zusammenarbeit des Buchungsmaschinenwerks mit dem EAW und der Akademie der Wissenschaften und wurde "vermutlich ab 1985"
  ausgeliefert.
* Die TIB nennt fuer MUTOS 1630 als Entwickler INEUM, das Kombinat Robotron und die TH Ilmenau und bezeichnet es als "kompatibel zu UNIX Version 7".
  Die deutsche Wikipedia nennt es dagegen ohne Beleg eine "Unix-5-Variante" ([`fremd.md`](fremd.md) Abschnitt 9).
* Mit dem Ende der DDR wurde die Reihe eingestellt.  Datentraeger oder Quellen von MUTOS 1600 sind nicht bekannt.

**WEGA** ist kein MUTOS, sondern das UNIX-System des EAW fuer den P8000.  Es laeuft ebenfalls auf dem U8001, geht aber auf Zilog ZEUS und
System III zurueck.

## 2. Die Maschine

Der A5120.16 ist ein A5120 mit zwei Zusatzkarten: einer Prozessorkarte mit U8001 und einer Speicherkarte mit 64 oder 256 KB (Literatur).
Der U880 bleibt fuer Disketten, Bildschirm, Tastatur und Drucker zustaendig; dort laeuft `mutos_io`.

Fuer Anwenderprozesse bleiben 192 KB, also drei Segmente zu 64 KB (gemessen, [`../system/befund.md`](../system/befund.md)).  Drei Prozesse liegen damit
gleichzeitig im Speicher, weitere lagert der Kernel auf Diskette aus.  Die Literaturangabe "maximal 4 Prozesse gleichzeitig" deckt sich damit nicht.

## 3. Was ueberliefert ist (gemessen)

Kein bekannter Diskettensatz ist offiziell und vollstaendig.  Erhalten sind Abzuege von Disketten, wie sie an der Maschine benutzt wurden.
Die Daten stehen in den Dateisystemen selbst (Einzelheiten: [`../plan/39_mutos8000.md`](../plan/39_mutos8000.md) Abschnitt 4.7):

| Datum | Beleg |
|---|---|
| 29.05.1985 | Versionszeile in `adb`: `VERSION MUTOS8000  DATE 1985 May 29 16:37:44` |
| 09.01.1986 | Diskette M8KUSR (Uebersetzer und Header) |
| 16.01.1986 | `mutos_io`, juengste Datei der UDOS-Ladediskette; darauf auch der Kernel `mutos_1216` |
| 30.01.1986 | Diskette M8KCMD (Befehle) |
| 27.06.1986 | Grundbestand der Diskette DISK-ROOT |
| 17.03.1987 | DISK-Satz (`root cmd cc1 cc2`): die spaetere, unbeschaedigte Fassung |

* Alle Saetze gehoeren zur selben Linie, MUTOS 8000 V 1.0.  Viele Programme sind in beiden Saetzen gleich.  Compiler, Assembler, Linker und
  `libc.a` unterscheiden sich; die Fassungen von 1987 sind meist groesser.
* Die Rekonstruktion benutzt je Datei die unbeschaedigte und lauffaehige Fassung ("Best-of", `tools/disks/best_of.py`), meist die von 1987.
* **Der mitgelieferte Compiler ist nicht der, mit dem gebaut wurde:** Die Originale entstanden mit einem anderen, vermutlich aelteren Stand des `c2`
  ([`../userspace/wk_w5e.md`](../userspace/wk_w5e.md)).  Fuer `libc.a` und `crt0.o` gilt dasselbe beim Assembler
  ([`../userspace/wk_w8b.md`](../userspace/wk_w8b.md), [`wk_w8c.md`](../userspace/wk_w8c.md)).
* Handbuecher: Systemhandbuch Teil I bis III als Scan, siehe [`../quellen.md`](../quellen.md).  Eine Autorenangabe zum Kernel wurde darin noch nicht gesucht.

## 4. Vom Code zur Geschichte (vermutet)

Die Messungen am Code passen zu folgendem Bild, beweisen es aber nicht:

1. Ausgangspunkt war ein PDP-11-V7 mit den Aenderungen, die auch die Hippe-Sammlung im TUHS-Archiv traegt.  Ein solches System passt zum K1630.
2. Daraus wurde MUTOS 1600 und durch Anpassung an den U8001 ohne MMU MUTOS 8000.
3. Bei der Portierung wurden Z8000-Teile aus einer gemeinsamen Quelle mit WEGA benutzt.  Dafuer sprechen die gleichen Systemaufruf-Huellen in der `libc`
   und der gemeinsame Umbau im `c2`.  Auch die Literatur stuetzt das: EAW und Akademie der Wissenschaften waren an MUTOS 8000 beteiligt, das EAW
   baute WEGA, und das `lcc` von WEGA nennt als Ursprung die Akademie der Wissenschaften ([`../werkzeugkette/w11_herkunft.md`](../werkzeugkette/w11_herkunft.md)).

## 5. Was fehlt

* Quellen oder Datentraeger von MUTOS 1600
* Zilog-ZEUS-Quellen und fruehe Z8000-Compiler
* der aeltere Stand von `c2` und `as`, mit dem die Originale gebaut wurden
* ein vollstaendiger Auslieferungssatz und Angaben der Beteiligten
