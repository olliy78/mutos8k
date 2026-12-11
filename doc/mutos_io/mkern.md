# MKERN - einen im Gast gebauten Kernel ohne Wirt auf die UDOS-Bootdiskette bringen (W9c2f, Plan 52)

Stand 2026-12-11, Branch `us-wk-w9c2f` (aus `main` 87293e7).  Kennzeichnung: *gemessen* (Lauf/Befehl genannt), *abgeleitet* (aus Code gelesen), *Annahme*.
Emulator: `K1520EMU=/home/olliy/projects/a5120emu`.  Quelle `mutos_io/mkern/src/mkern.mac`, Bau `mutos_io/mkern/build.py` (M80 + LINKMT wie `mutos_io`),
Ergebnis `mutos_io/mkern/mkern.bin` (2048 Byte, die UDOS-Datei `MKERN`), Beweislauf `mutos_io/mkern/pruefen.py`, Test `tests/test_mkern.py`.

## 1. Zweck und Ablauf im Ueberblick

Der Kernel `mutos_1216` liegt als UDOS-Datei auf der Bootdiskette (Typ P, 36352 Byte beim Original).  Seit W9c2e entsteht er im Gast als `o/kern` (16-Byte-a.out-Kopf + 36352 Byte).
Bisher brachte ihn der Wirt (DiskTool) auf die Bootdiskette.  MKERN macht das **ohne Wirt**:

1. MUTOS schreibt Kopfblock und Kernel **roh** (kein Dateisystem) auf eine leere Diskette in Laufwerk B ("Transferdiskette", Format v1, §2).
2. Unter UDOS laeuft `MKERN`: prueft die Transferdiskette, loescht das alte `mutos_1216`, legt ein neues ueber die **normalen UDOS-Dateiaufrufe** an (UDOS verkettet,
   fuehrt Kontrollbloecke und Belegungskarte selbst), liest die neue Datei zurueck, vergleicht sie mit Laufwerk B und meldet Laenge und Pruefsumme.

## 2. Transferdiskette, Format v1 (Festlegung des Eigentuemers)

| Bereich | Inhalt |
|---|---|
| MUTOS-Block 0 (512 B) | ASCII `MKRN 1 <Kernellaenge dezimal in Byte>`, Rest NUL (der Nullanteil ist der reservierte Bereich) |
| ab Block 1 (Byte 512 = 5. Sektor zu 128 B) | der Kernel, genau die Bytes der UDOS-Datei (kein a.out-Kopf), aufgefuellt bis zum Blockende |
| Pruefsumme | **keine** in Version 1 |

Der Block-0-Text wird von MKERN streng gelesen: `MKRN`, ein Leerzeichen, die Version **`1`** (jede andere Version bricht ab), ein Leerzeichen, dann (beliebig viele Leerzeichen
ueberspringend, weil `wc -c` seine Zahl mit Leerzeichen auffuellt, *gemessen*: Block 0 war `MKRN 1   36352\n`) die dezimale Laenge 1..65535, danach NUL, LF, CR oder Leerzeichen.
Die Laenge 0, mehr als 65535 oder Muell fuehren zum Abbruch **vor** jeder Aenderung der Bootdiskette.  Passen muss die Laenge auf die Transferdiskette: 65535 B sind 128 Bloecke,
die Diskette fasst Block 0..493 (Spuren 1..76 zu 26 x 128 B), die Pruefung ist also durch die 16-Bit-Laenge immer erfuellt.

### MUTOS-Seite (Bediener)

```sh
# Kernel liegt als /usr/kern (mit 16-Byte-a.out-Kopf), Laufwerk B ist eine leere Diskette, NICHT eingehaengt
dd if=/usr/kern of=/usr/k1 bs=16 skip=1                       # kopf abschneiden
echo "MKRN 1 `wc -c </usr/k1`" >/usr/kopf
dd if=/usr/kopf of=/dev/rrk1 count=1 conv=sync                # Block 0, mit NUL auf 512 B aufgefuellt
dd if=/usr/k1 of=/dev/rrk1 seek=1 conv=sync                   # Kernel ab Block 1
sync
```
*Gemessen* (Sitzung `pruefen.py schreiben`): `dd bs=16 skip=1` liefert genau 36352 Byte (`wc -c`), `dd ... conv=sync` meldet `0+1 records in / 1+0 records out`
(Kopf) bzw. `71+0 / 71+0` (Kernel); `od -c /usr/kopf` zeigt `MKRN 1 [2 Blanks] 36352 \n`.
`dd`, `echo`, `wc` liegen auf der `cmd`-Diskette (nicht auf Wurzel/usr).

### UDOS-Seite (Bediener)

Boot-Diskette in A (Kopie, siehe §6 zum Erstinstallieren von MKERN), Transferdiskette in B, am `*`-Prompt `MKERN`.  Ausgabe bei Erfolg:

```
MKERN 1: kernel from drive B -> UDOS file mutos_1216
transfer disk: 36352 bytes
MKERN OK: mutos_1216 36352 bytes, checksum (16 bit byte sum) 30F4
```
Danach `BOOT MUTOS` wie gewohnt.  Abbruchtexte beginnen mit `ABORT:` (nichts veraendert) oder `ERROR:` (Bootdiskette moeglicherweise ohne vollstaendigen Kernel -
MKERN erneut starten, die Transferdiskette bleibt unveraendert).

## 3. Blockabbildung der Transferdiskette (gemessen / aus `mutosio.mac` abgeleitet)

Quelle: `mutos_io/src/mutosio.mac` `BLOCK_START` / `SEKTOR_BERECHNEN` / `SEKTOR_WEITER` (Variante `K8X512 = 0`, 26 x 128 B je Spur).  Ein MUTOS-Block `b` (512 B) sind 4 Sektoren zu 128 B,
logischer Sektor `l = 4*b + k`:

```
cyl_rel = l div 26      Spur (Zylinder) = cyl_rel + 1     (Spur 0 bleibt frei)
pos     = l mod 26
V       = (6 * cyl_rel) mod 26                              Spurversatz
Sektorindex = (2*pos + (pos >= 13) + V) mod 26             0-basiert, = Bits 4..0 von IY+11; Verschraenkung 2
IY+11 = Laufwerk << 5 | Sektorindex,  IY+12 = Spur
```
MKERN ruft den UDOS-Diskettentreiber (`CALL 0BFDH`, Anforderung `0AH` = lesen mit Warten, 128 Byte) mit genau diesen Werten, Laufwerk 1 (B).
*Gemessen:* die Transferdiskette, die MUTOS mit `dd` auf `/dev/rrk1` schrieb, wurde von MKERN fehlerfrei gelesen (36352 Byte bytegleich, §5); stimmte die Abbildung nicht, waeren Bytes vertauscht.

## 4. Benutzte UDOS-Aufrufe (aus Spur und Code gelesen)

UDOS-Dienst `CALL 1003H` (springt nach `1608H`), `IY` = Anforderungsblock (Felder wie `mutos_io/udos/src/load16.mac`): `+0` Kanal (Klasse 2 = Konsole), `+1` Anforderung,
`+2/3` Puffer, `+4/5` Laenge, `+10` Status (`80H` fertig, Bit 6 = Bedingung/Fehler, `C9H` = Dateiende, `C7H` = Datei nicht da), `+11/12` Optionszeiger.  Die Anforderungscodes wurden mit
Logpoints auf `2653H` (ZDOS-Eintritt) beim Lauf der Originalprogramme `DELETE` und `COPY` (UDOS-4.3-Entwicklerdiskette) beobachtet und gegen die Sprungtabelle `2743H` von `ZDOS` gelesen:

| Anforderung | Bedeutung | wie MKERN sie nutzt |
|---|---|---|
| `02` | Kanal binden und Namen setzen | Optionsblock `81H, '0', 10, "mutos_1216"` (Bit 7+0: ZDOS-Treiber, Namensteil folgt) |
| `1AH` | Datei loeschen | auf dem so gebundenen Kanal; Status `C7H` bei `02` = es gab keine Datei, kein Fehler |
| `04` | oeffnen/anlegen | Optionsblock `Modus, '0', 10, Name`; Modus 2 = neu anlegen, 0 = lesen; Puffer = Attributblock, Laenge 7 (neu) bzw. 128 (lesen) |
| `0EH` | schreiben | 512 B je Aufruf (Vielfaches des 128-B-Satzes), letzter Aufruf auf 128 aufgerundet, Rest NUL |
| `0AH` | lesen | 512 B je Aufruf |
| `06` | schliessen | beim Anlegen mit dem **berechneten Attributblock** (128 B), sonst ohne |
| Konsole `10H` (Klasse 2) | Textzeile schreiben | Zeile mit CR abgeschlossen |

Der **Attributblock** ist der Dateikopfsektor ab Offset 12 (Offset im Block = Kopfoffset - 12): Typ, Satzanzahl, Satzlaenge, zweite Laenge, Eigenschaften, Entry, Bytes im letzten Satz,
Daten (6+2 Byte: kopiert aus der UDOS-Systemzelle `0FA2H`, so stempelt UDOS selbst), Segmentliste, LOW/HIGH/STACK (Block 110..115).
Mit `COPY` gemessen: `04` beim Zielkanal mit Laenge 7 und `06` mit Laenge 128 (`COPY LOAD16 TST1` auf der Bootdiskette).

### Berechnete Kopffelder (nichts wird vom alten `mutos_1216` kopiert)

| Feld | Wert | Herkunft |
|---|---|---|
| Typ | `80H` (P) | Festwert des Kernel-Dateityps |
| Eigenschaften | 0 | Festwert |
| Satzlaenge / zweite Laenge (Kopf 17/18) | 128 / 128 | Festwert (Kernel-Datei: Satzlaenge 128, Kopie 128) |
| Satzanzahl | `ceil(Laenge/128)` | berechnet |
| Bytes im letzten Satz | `Laenge mod 128`, bei 0 gleich 128 | berechnet |
| Entry / LOW | 0000 | Festwert (`load16` laedt ab EM-Adresse 0) |
| HIGH / STACK | `CEFFH` / 0 | Festwert des Originals |
| Segmente, Kopf 44..47 | 0 | wie das Original |
| Zeiger, Verkettung, Belegungskarte | -- | macht UDOS |

## 5. Messungen
(wird unten ergaenzt)
