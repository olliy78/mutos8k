# Alternativer Busstecker X11 der EM1024/MMU

Stand: 2026-12-27.  Netzliste und Schaltplan enthalten X11, JP110 und JP111; das Platinenlayout ist damit neu verlegt (`em1024mmu/kicad/layout170/README.md`).
Ziel: dieselbe Karte im A5120 (X1/X2, EFS 58) **oder** in einem kleinen System mit DIN-Rueckverdrahtung.

## 1. Stecker

DIN 41612 **Bauform C** (Reihen a und c), abgewinkelte Messerleiste, **Bestueckungsseite**, Loecher fuer Reihe a 5,3 mm von der Steckkante.
Bestueckt wird X1/X2 *oder* X11.

* EFS-Position n liegt auf Kontakt **32-n**, Reihe A auf a, Reihe C auf c; Kontakt 2 fuehrt zusaetzlich +5 V.
* **a1 und a32 haben kein Loch**: sie laegen 0,06 mm neben den Befestigungsloechern von X1.  Die beiden Stifte vor dem Bestuecken kappen.
  c1 und c32 haben Loetaugen ohne Anschluss.
* Ein Befestigungsloch liegt im 4-mm-Schienenstreifen (ohne Metallisierung; die Regelpruefung meldet es).

Belegt an den Nachbauten (Schaltplaene, keine Norm):

| Nachbau | Stecker | `/MEMDI` schaltet RAM ab |
|---|---|---|
| [KC87.20 modular](https://eb-harwardt.jimdofree.com/app/download/11853699697/KC87.20_Modular_ZRE.pdf) | Bauform C, gleiche Lage | ja (RAM und ROM) |
| [Z1013-128](https://hc-ddr.hucki.net/wiki/doku.php/z1013/z1013-128) | 2 x 32 DIN, gleiche Lage (Kontakte andersherum gezaehlt) oder EFS | ja (RAM und EPROM) |
| [KC87.21 Einplatine](https://eb-harwardt.jimdofree.com/app/download/11921793197/_Schaltplan_KC87.21_V2_4.pdf) | 58polig gezeichnet, Bauform nicht geprueft | nein gefunden, nur `/ROMDI` (RAM-Auswahl nicht bis zum letzten Gatter verfolgt) |

Nicht geprueft: Z1013-2020 (kein ladbarer Schaltplan).  Der LC80ex hat einen eigenen 2 x 25-Bus ohne IEI/IEO und passt nur ueber einen Adapter.

## 2. X2 wird dort nicht gebraucht

| An X2 | Ohne X2 |
|---|---|
| +5 V, Masse | liegen auch an X1/X11 |
| `/MDI`, `/MDO` (JP109) | JP109 offen; `/MDI` liegt ueber RN704 inaktiv |
| zweite Interruptkette (JP101, JP102) | Grundstellung 1-2: PIO in der Kette an X1/X11 |

## 3. Bruecken je nach Rechner

| Bruecke | Grundstellung (A5120) | Aendern |
|---|---|---|
| JP110 `/RDY` zum Bus | geschlossen | **offen** auf Z1013 und KC87.20 (dort `/CASG` bzw. `*CSV`) |
| JP111 IEI an Masse | offen | **schliessen nur auf Bussen ohne `/IEI` (Z1013), und nur mit gezogener JP101**; sonst liegt `/IORQ1` des Z1013 an Masse.  KC87-Nachbauten fuehren IEI: offen, JP101 auf 1-2 |
| JP108 `/IODI` vom Bus | | **offen** auf Z9001/KC87 (ETR bzw. `VBART`) |
| JP107 | | auf KC87 je nach Speicherausbau |

## 4. Belegung (aus der Netzliste)

| Kontakt | EFS | Netz Reihe a | Netz Reihe c |
|---|---|---|---|
| 1 | – | kein Loch, Stift kappen | – |
| 2 | – | +5V | +5V |
| 3 | A29/C29 | +5V | +5V |
| 4 | A28/C28 | P12V | P12V |
| 5 | A27/C27 | NBAO | NBAI |
| 6 | A26/C26 | NM1 | – |
| 7 | A25/C25 | NRFSH | NRDY |
| 8 | A24/C24 | – | NIORQ |
| 9 | A23/C23 | – | NINT |
| 10 | A22/C22 | NIODI | Masse |
| 11 | A21/C21 | TAKT | Masse |
| 12 | A20/C20 | NRST | – |
| 13 | A19/C19 | AB0 | AB1 |
| 14 | A18/C18 | AB2 | AB3 |
| 15 | A17/C17 | AB4 | AB5 |
| 16 | A16/C16 | AB6 | AB7 |
| 17 | A15/C15 | – | – |
| 18 | A14/C14 | AB8 | AB9 |
| 19 | A13/C13 | AB10 | AB11 |
| 20 | A12/C12 | AB12 | AB13 |
| 21 | A11/C11 | AB14 | AB15 |
| 22 | A10/C10 | NIEO | NIEI |
| 23 | A9/C9 | NMREQ | NMEMDI |
| 24 | A8/C8 | NWR | NRD |
| 25 | A7/C7 | DB1 | DB0 |
| 26 | A6/C6 | DB3 | DB2 |
| 27 | A5/C5 | DB5 | DB4 |
| 28 | A4/C4 | DB7 | DB6 |
| 29 | A3/C3 | – | – |
| 30 | A2/C2 | Masse | Masse |
| 31 | A1/C1 | Masse | Masse |
| 32 | – | kein Loch, Stift kappen | – |

## 5. Was das kleine System liefern muss

* U880/Z80-Bus und Interruptkette wie in der Tabelle; E/A-Tore A8H bis AFH frei (auf der Z9001-Familie Druckermodule, im
  Z1013-Baugruppentraeger ohne Umbau gesperrt).
* `/MEMDI` muss den Speicher der CPU-Karte wirklich abschalten (Abschnitt 1).
* Takt: die Laufzeiten im uebrigen Projekt gelten fuer den A5120; 4 MHz siehe unten.
* MUTOS braucht auf dem U880 `mutos_io` mit Konsole und Laufwerken des A5120; in anderer Umgebung ist das eine Portierung.

Angaben zum Original-Z1013 und -KC87 (Tabelle "Vergleich" im [hc-ddr-Wiki](https://hc-ddr.hucki.net/wiki/doku.php/homecomputer/k1520))
sind eine Sekundaerquelle und nicht an Hardware geprueft.

## Z80-System mit 4 MHz

*Gerechnet* (2026-12-28) mit `tools/em1024/laufzeit.py --daten` auf einer Kopie von `laufzeiten.json`, in der die Buswerte der
TGL 37271/01 durch die der Z80A-CPU und die PIO-Werte durch die der Z80A-PIO ersetzt sind (Zilog, *Z80 Family Product
Specifications Handbook*, Februar 1984).  *Angenommen:* die Werte gelten am Stecker, die Rueckverdrahtung hat keine Treiber.
Ersetzt (ns): tcp 250, tD_AD 110, tam 65, taIO 180, tscp_r 35, tscp_f 50, tdm 80, tdIO -10, tdWR 60, tMRf_f 85, tIOf_r 75,
tIOf_f 85, tRDf_r 85, tRDf_f 95, tRDr_f 85, tWRf_r 65, tWRf_f 80, tW_WR 220, tM1f 100, tDM1 190, tsIEI 140, tsRDY 70;
PIO: rd 380, rdz 110, inta 160, pd 180, m1_ieo 190, iei_ieo 160, cs_su/iorq_su/rd_su 115.

Seit 2026-12-28 sind die schnelleren Teile fest vorgesehen (auch fuer den A5120; dort ist keine Pruefung negativ):

| Pruefung | Reserve mit den alten Teilen | heute | Ursache / Teil |
|---|---|---|---|
| `K-IEI-THRU` (Interruptkette, Karte davor) | -31 ns | +14 ns | zweimal U204 (HCT): **74AHCT240** |
| `I-WR-DH` (GIDE, Datenhaltezeit) | -1 ns | +9 ns | **ATF22V10C-10** fuer U102, U601 |
| `K-MEMDI` | -10 ns | -5 ns | zaehlt nur, wenn der Rechner `/MEMDI` schon vor `/MREQ` braucht |

**Mit der 4-MB-RAM-Platine (`voll4m`) zusaetzlich `K-MA20`: -42 ns** (2026-12-28).  Nach `OUT (0B0H)` stehen `MA20` und `MA21` erst 207 statt 165 ns nach `/IORQ`,
davon 138 ns durch R303/R304 (1 kOhm).  *Angenommen:* stoert nur, wenn das umschaltende Programm selbst im RAM der Karte laeuft.  Kleinere Widerstaende sind nicht geprueft.
Beide Befunde sind bei 4 und 8 MHz auf der 16-Bit-Seite gleich (alle vier Kombinationen gerechnet, je 1 MB, 4 MB, em256).

Die uebrigen 63 Pruefungen sind positiv; die knappsten: PIO-`/RD` 50 ns, PIO-`/IORQ` 60 ns, `/RDY` 78 ns, Interruptquittung 85 ns.
**Voraussetzung:** an U201 eine PIO fuer 4 MHz (UA855D oder Z84C2004/06); die U855D/UB855D ist eine 2,5-MHz-Ausfuehrung.
Puffer auf der CPU-Karte oder Rueckverdrahtung zehren die Reserven auf.  Die 16-Bit-Seite hat einen eigenen Takt und bleibt gleich.
Die Umschaltung 8/16 Bit prueft das Modell nicht.  Nicht an Hardware gemessen.
