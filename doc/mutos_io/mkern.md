# MKERN - einen im Gast gebauten Kernel ohne Wirt auf die UDOS-Bootdiskette bringen (W9c2f, Plan 52)

Stand 2026-12-11, Branch `us-wk-w9c2f` (aus `main` 87293e7).  Kennzeichnung: *gemessen* (Lauf/Befehl genannt), *abgeleitet* (aus Code gelesen), *Annahme*.
Emulator: `K1520EMU=/home/olliy/projects/a5120emu`.  Quelle `mutos8000/mutos_io/mkern/src/mkern.mac`, Bau `mutos8000/mutos_io/mkern/build.py` (M80 + LINKMT wie `mutos_io`),
Ergebnis `mutos8000/mutos_io/mkern/mkern.bin` (2048 Byte, die UDOS-Datei `MKERN`, Typ P, Ladeadresse 4000H), Beweislauf `mutos8000/mutos_io/mkern/pruefen.py`, Test `tests/test_mkern.py`.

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

Quelle: `mutos8000/mutos_io/src/mutosio.mac` `BLOCK_START` / `SEKTOR_BERECHNEN` / `SEKTOR_WEITER` (Variante `K8X512 = 0`, 26 x 128 B je Spur).  Ein MUTOS-Block `b` (512 B) sind 4 Sektoren zu 128 B,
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

UDOS-Dienst `CALL 1003H` (springt nach `1608H`), `IY` = Anforderungsblock (Felder wie `mutos8000/mutos_io/udos/src/load16.mac`): `+0` Kanal (Klasse 2 = Konsole), `+1` Anforderung,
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

## 5. Messungen (alle *gemessen* mit `python3 -I mutos8000/mutos_io/mkern/pruefen.py alles KERN [...]`)

Ablauf je Lauf: Gast schreibt die Transferdiskette (`dd`, §2) -> Kopie der Bootdiskette `a5120_mutos8000_boot_udos_k5601.hfe`, `MKERN` per DiskTool einmalig daraufgelegt
(`put --type P --entry 0x4000 --segment 4000+0800 --mem 4000:5FFF:0080`; **`--entry` ist dezimal, ausser mit `0x`**, `--segment`/`--mem` hex) -> UDOS bootet, `MKERN`, `CAT` ->
Pruefung auf dem Wirt: `get mutos_1216` == Kernel, `check --full` -> `BOOT MUTOS` und die 11 Arbeitstests von `gesamtbau.boot_pruefen` (neu: Parameter `lade=` fuer eine fertige Bootdiskette).

| Fall | Laenge | MKERN-Pruefsumme | `get` == Kernel | `check --full` | CAT | BOOT MUTOS + Tests |
|---|---|---|---|---|---|---|
| Original-Kernel (aus der Bootdiskette) | 36352 | 30F4 | ja | ohne Befund | `mutos_1216` gelistet | 11/11 ok |
| im Gast gebauter Kernel (W9c2e `o/kern`, Kopf per `dd bs=16 skip=1` abgeschnitten) | 36352 | 30F4 | ja (und == Original) | ohne Befund | ja | 11/11 ok |
| anderer Laenge: Original + 1000 NUL (37352 B, kein Vielfaches von 128 oder 512) | 37352 | 30F4 | ja | ohne Befund | ja | 11/11 ok |
| Block 0 `MKRN 2 36352` | -- | `ABORT: unsupported transfer disk version (only 1)` | `mutos_1216` unveraendert | ohne Befund | -- | -- |
| Block 0 `XXXX 1 36352` | -- | `ABORT: block 0 is not MKRN ...` | unveraendert | ohne Befund | -- | -- |
| Block 0 `MKRN 1 0` | -- | `ABORT: bad length in block 0 ...` | unveraendert | ohne Befund | -- | -- |

* Der im Gast gebaute Kernel (Lauf `w9c.py alles --nur kernel`, 3062 s Gastzeit, wieder bytegleich zum Original) hat 16-Byte-a.out-Kopf + 36352 B; nach dem Abschneiden ist er byteweise der Originalkernel (`cmp`), deshalb dieselbe Pruefsumme.
* Die Kopffelder von `mutos_1216` nach MKERN laut DiskTool (`get --fileinfo`): Typ P, Eigenschaften -, Entry 0000, Satzlaenge 128, zweite Laenge 128, Bytes im letzten Satz 128 (bei 37352 B: 104), Segment 0000:0, LOW/HIGH/STACK `0000:CEFF:0000`, Offset 44..47 = 0 -- wie das Original.  Unterschied: das Aenderungsdatum (`geaend`) ist `-` (ungesetzt), weil die Bootdiskette ohne `DATE` gestartet wurde; UDOS stempelt das Systemdatum (`0FA2H`), das war FF.  Das Original traegt `88`.
* Die Datei `mutos_1216` liegt nach MKERN physisch anders (UDOS-Verkettung, Interleave 5) als beim DiskTool-Einfuegen; Inhalt und Kopf sind gleich, `check --full` meldet keinen Befund.
* Zeiten (Wanduhr): Schreiben der Transferdiskette im Gast 47..93 s, MKERN-Lauf (Lesen 71 Bloecke + Schreiben + Rueckleseprobe, Gastzeit) im Bereich weniger Minuten, Boot-Test 105 s.

## 6. Einrichtung (einmaliger Wirt-Schritt) und Bau

```sh
python3 -I mutos8000/mutos_io/mkern/build.py            # M80+LINKMT -> mutos8000/mutos_io/mkern/mkern.bin (eingecheckt, 2048 B); --check: 0 gleich, 77 ohne Werkzeugkette
k1520disktool put BOOT.hfe mutos8000/mutos_io/mkern/mkern.bin ...   # Datei muss MKERN heissen: Kopie als MKERN anlegen, dann
   put BOOT.hfe MKERN --type P --entry 0x4000 --segment 4000+0800 --mem 4000:5FFF:0080
python3 -I mutos8000/mutos_io/mkern/pruefen.py alles KERN [--roh] [--pad N] [--boot]     # kompletter Emulatorbeweis
pytest tests/test_mkern.py                    # Bau-Wachter + Modell der Blockabbildung; MKERN_GUEST=1 fuer den Gastlauf
```
Danach liegt `MKERN` als UDOS-Datei auf der Bootdiskette; ab jetzt braucht ein neuer Kernel keinen Wirt mehr.

## 7. Grenzen und offene Punkte

* **Hoechstlaenge 65535 B** (16-Bit-Dezimalfeld, Pufferlogik); der Kernel hat 36352 B.  Groessere Kerne brauchen eine Version 2 des Formats.
* **Keine Pruefsumme in Version 1**: MKERN vergleicht die neue UDOS-Datei mit der Transferdiskette (Lesefehler der Diskette bricht ab), kann aber nicht erkennen, ob MUTOS die Transferdiskette falsch geschrieben hat.  Gemeldet wird die 16-Bit-Bytesumme (`30F4` beim Original).
* **Reihenfolge Loeschen -> Anlegen**: scheitert das Anlegen/Schreiben (z. B. Bootdiskette voll), fehlt der Kernel; MKERN meldet das (`ERROR: ... incomplete/gone`), die Transferdiskette bleibt, ein erneuter Lauf genuegt.  Platz fuer den Kernel ist vorhanden, solange er nicht groesser ist als der alte plus der freie Platz (*Annahme*, das Loeschen schafft zuerst Platz); nicht mit einem zu grossen Kernel gemessen.
* Die Rueckleseprobe prueft den Dateiinhalt, nicht den Kopf; der Kopf wurde mit dem DiskTool geprueft (§5).  Ein Selbsttest des Kopfes ueber den von `04` zurueckgelieferten Block scheiterte in einem ersten Versuch (Layout des zurueckgelieferten Blocks nicht geklaert) und wurde verworfen.
* Aenderungsdatum: nur gesetzt, wenn UDOS ein Systemdatum hat (`DATE`).
* Laufwerk A (Kanal 0, Laufwerk-Zeichen `'0'`) fuer die Datei und Laufwerk B fuer die Transferdiskette sind fest.  Disketten mit 8 x 512 B (`K8X512`) werden nicht unterstuetzt.
* Die Aufrufcodes (`02`, `04`, `06`, `0AH`, `0EH`, `1AH`) sind aus Spuren von `DELETE`/`COPY` und dem ZDOS-Code abgeleitet; eine Herstellerbeschreibung des UDOS-4.3-Dateidienstes liegt nicht vor (das UDOS1715-Handbuch nennt nur den Diskettentreiber).
