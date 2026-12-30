# EM1024/MMU: Bauteile, Preise, Lieferanten (BOM)

Stand: 2026-12-28 (schnellere Teile, X11, R303/R304), zu `konzept_v2.md`.  Mengen und Funktion der Bausteine: `stueckliste.md`.  Blöcke: K = Kern (RAM-Disk), Z = U8001 mit MMU, I = GIDE + RTC.

**Beleg:** A = Preis auf der Händlerseite gelesen; B = nur aus Suchergebnissen, Preis und Bestand können veraltet sein; C = Schätzung.  **Vor dem Bestellen jede Position beim Händler prüfen.**
Bestelllisten für drei Karten und der Vergleich mit LCSC (lohnt nicht): `bestellung.md`.

Preise in EUR der deutschen Händler enthalten 19 % MwSt.; Mouser und die USD-Preise sind netto.  Summen rechnen 1 USD = 1 EUR.  Versand, Zoll und Einfuhrumsatzsteuer fehlen.

## Kosten

| Umfang | etwa |
|---|---|
| Schaltkreise, Komplettsystem | 100 EUR |
| Fassungen, passive Teile, Stecker | 30 EUR |
| Leiterplatte (zweilagig, 5 Stück, grobe Schätzung) | 30 EUR |
| **Komplettsystem (K Z I)** | **158 EUR** |
| Z8001-System ohne GIDE/RTC (K Z) | 139 EUR |
| GIDE, RTC, RAM-Disk (K I) | 106 EUR |
| nur RAM-Disk (K) | 86 EUR |

Ohne Z8001, PIO und K1520-Stecker, die schon vorhanden sind.  Mit Cache-SRAMs aus alten Hauptplatinen etwa 8 EUR weniger, mit AS7C256C-15PCN etwa 38 EUR mehr.

## Schaltkreise

| Bauteil | Bauform | K | Z | I | Menge | Einzelpreis | Summe | Lieferant | Beleg | Alternative |
|---|---|---|---|---|---|---|---|---|---|---|
| ATF22V10C-15PU (GAL) | DIP-24 schmal | 2 | 4 |  | 6 | 2,26 USD | 13,56 | [Newark](https://www.newark.com/microchip/atf22v10c-15pu/spld-logic-eepld-15ns-10-macrocells/dp/68T2462) | B | [Arrow](https://www.arrow.com/en/products/atf22v10c-15pu/microchip-technology.html) 2,04..2,34 USD, 902 St. |
| ATF22V10C-10PU (GAL U102, U601) | DIP-24 schmal | 1 |  | 1 | 2 | 2,50 EUR | 5,00 | DigiKey oder Mouser; Preis geschaetzt | C | -- |
| Z8001 / UB8001 | DIP-48 |  | 1 |  | 1 | -- | -- | **vorhanden** | - | eBay: Z8001APS 10..30 USD, UB8001C 25 EUR + 15 EUR Versand |
| PIO 4 MHz: UA855D oder Z84C2006 | DIP-40 | 1 |  |  | 1 | -- | -- | **vorhanden** | - | [MOS-Electronic](https://www.mos-electronic-shop.de/ub-855-d---z-80-b-pio--p-462.html) UB855D 4,20 EUR ist eine 2,5-MHz-Ausfuehrung, fuer 4 MHz nicht geeignet; vorhandene PIO pruefen |
| AS6C4008-55PCN | DIP-32 breit | 2 |  |  | 2 | 12,50 EUR | 25,00 | [Darisus](https://shop.darisusgmbh.de/en/Active-Components/Integrated-Circuit/Memories/Static-RAMs/Low-Power/AS6C4008-55PCN-SRAM-LLPower-5V-512kx8-55ns-DIP32::70833.html) | A | [DigiKey](https://www.digikey.com/en/products/detail/alliance-memory-inc/AS6C4008-55PCN/4234586) 12,22 USD, 1592 St. (A) |
| 71256SA15TPG oder Cache-SRAM, s. u. | DIP-28 schmal | 1 | 2 |  | 3 | 2,79 EUR | 8,37 | [Mouser](https://eu.mouser.com/Search/Refine?Keyword=IDT71256) | B | DigiKey 4,22 USD, 81 St.; AS7C256C-15PCN: [DigiKey](https://www.digikey.com/en/products/detail/alliance-memory-inc/AS7C256C-15PCN/24420873) 15,40 USD, 2 St. (A) |
| SN74HCT245N (U507, U508) | DIP-20 |  | 2 |  | 2 | 0,94 EUR | 1,88 | [DigiKey](https://www.digikey.it/en/products/detail/texas-instruments/SN74HCT245N/277258) | B | [RS](https://de.rs-online.com/web/p/bus-transceiver/0526228) 0,585 EUR netto, Stange zu 20 |
| SN74ABT245BN | DIP-20 | 3 | 2 |  | 5 | 1,31 USD | 6,55 | [DigiKey](https://www.digikey.com/en/products/base-product/texas-instruments/296/74ABT245/3941) | B | Mouser, 1101 St. |
| 74HCT244 | DIP-20 | 4 | 1 |  | 5 | 1,18 EUR | 5,90 | [Reichelt](https://www.reichelt.com/de/en/ic-circuit-74hct-244-p3355.html) | B | Mouser 1,40 USD |
| 74HCT574 | DIP-20 |  | 5 |  | 5 | 2,10 EUR | 10,50 | [Reichelt](https://reichelt.com/de/en/ic-circuit-74hct-574-p3424.html) | A | Mouser etwa 1,48 USD |
| SN74ACT573N | DIP-20 | 1 |  |  | 1 | 1,20 EUR | 1,20 | [DigiKey](https://www.digikey.de/en/products/detail/texas-instruments/SN74ACT573N/375878) | B | CD74ACT573E, 1,80 EUR; Zeiten vorher vergleichen |
| 74HCT573 | DIP-20 |  | 2 |  | 2 | 1,21 EUR | 2,42 | [Reichelt](https://www.reichelt.com/de/en/ic-circuit-74hct-573-p3423.html) | A | Mouser etwa 1,16 USD |
| 74HCT273 | DIP-20 | 1 | 2 |  | 3 | 0,80 EUR | 2,40 | [Reichelt](https://www.reichelt.com/de/en/ic-circuit-74hct-273-p3363.html) | B | Mouser 0,85 USD, 1527 St. |
| SN74AHCT240N | DIP-20 | 1 |  |  | 1 | 0,80 EUR | 0,80 | DigiKey oder Mouser; Preis geschaetzt | C | -- |
| CD74ACT74E | DIP-14 | 1 | 3 |  | 4 | 0,83 EUR | 3,32 | [Mouser](https://eu.mouser.com/ProductDetail/Texas-Instruments/CD74ACT74E?qs=KaAwwOlwapulo9KBjJbamw%3D%3D) | B | -- |
| 74HCT646 (Restbestand) | DIP-24 schmal |  |  | 2 | 2 | 2,06 EUR | 4,12 | [Neumerkel](https://neumerkel-shop.de/74-hct-646-ic-dip-24) | A | [Elektronik Lavpris](https://elektronik-lavpris.dk/p132176/74hct646-octal-bus-transceiver-latch-multiplexer-with-noninverting-three-state-out-dip-24/) 5 St. (A), Preis auf Anfrage; [Unicorn](https://unicornelectronics.com/IC/74HCT.html) 1,49 USD (A); Rochester CD74HCT646EN, 29 St., 0,84..1,36 USD (B); Bestand bei Unicorn unbekannt |
| RTC 72421 | DIP-18 |  |  | 1 | 1 | 2,99 USD | 2,99 | [eBay](https://www.ebay.com/itm/363247937718) | B | [Radwell](https://www.radwell.com/Buy/EPSON/EPSON/RTC-72421A) 11..17 USD |
| Oszillator 16 MHz, 5 V, HCMOS | DIP-14 |  | 1 |  | 1 | 5,26 EUR | 5,26 | [RS](https://de.rs-online.com/web/p/quarz-oszillatoren/7960514) | B | -- |

## Zusätzlich für 7,37 oder 8 MHz

Nicht in den Summen oben.  Die ersetzten Teile entfallen dann (4 x ATF22V10C-15, 74HCT574, 2 x 74HCT245).  Stand 2026-12-29, netto.

| Bauteil | Plätze | Menge | Einzelpreis | Summe | Lieferant | Beleg |
|---|---|---|---|---|---|---|
| ATF22V10C-7PX | U301, U409, U501, U502 | 4 | 2,99 USD | 11,96 | [DigiKey](https://www.digikey.com/en/products/detail/microchip-technology/ATF22V10C-7PX/1007479) 165 St.; [Mouser](https://www.mouser.com/ProductDetail/Microchip-Technology-Atmel/ATF22V10C-7PX?qs=sGAEpiMZZMthvwgFTdD1o9t%252BZNO20aGm) 2,99 USD (B) | A |
| SN74ACT245N | U507, U508 | 2 | 2,60 USD | 5,20 | [DigiKey](https://www.digikey.com/en/products/detail/texas-instruments/SN74ACT245N/277106) 1176 St.; **läuft aus**, letzte Bestellung 2027-10-05 | A |
| CD74ACT574E | U414 | 1 | 1,50 USD | 1,50 | [TI](https://www.ti.com/product/CD74ACT574): lieferbar, auch als PDIP-20; Händler, Bestellnummer und Preis nicht belegt | C |
| Z8001 10 MHz, DIP-48: Z0800110PSC (alte Bezeichnung Z8001BPS) | U401 | 1 | 13 USD | 13,00 | eBay, Angebotspreis, dazu etwa 9 USD Versand; Z8001APS ist die 6-MHz-Sorte und genügt nicht | B |
| Oszillator 14,7456 MHz, nur für 7,37 MHz | U402 | 1 | 3,00 EUR | 3,00 | nicht gesucht | C |

Für 8 MHz zusammen etwa 32 USD netto.

## Fassungen, passive Teile, Mechanik

Mengen am 2026-12-23 gegen `schaltung/em1024mmu.net` geprüft.

| Bauteil | Bauform | K | Z | I | Menge | Einzelpreis | Summe | Lieferant | Beleg |
|---|---|---|---|---|---|---|---|---|---|
| Fassung DIP-48 | breit |  | 1 |  | 1 | 2,99 EUR | 2,99 | [Reichelt GS 48P](https://www.reichelt.com/de/en/shop/product/ic_socket_48-pin_super_flat_turned_gold-plated-8226) | B |
| Fassung DIP-40 | breit | 1 |  |  | 1 | 1,99 EUR | 1,99 | [Reichelt](https://www.reichelt.de/ic-sockel-c7429.html) | B |
| Fassung DIP-32 | breit | 2 |  |  | 2 | 0,39 EUR | 0,78 | [Reichelt](https://www.reichelt.de/ic-sockel-c7429.html) A 32-LC-TT | A |
| Fassung DIP-28 | schmal | 1 | 2 |  | 3 | 1,30 EUR | 3,90 | [Reichelt](https://www.reichelt.de/ic-sockel-c7429.html) | B |
| Fassung DIP-24 | schmal | 3 | 4 | 3 | 10 | 0,12 EUR | 1,20 | [Reichelt](https://www.reichelt.de/ic-sockel-c7429.html) GS 24-S | A |
| Fassung DIP-20 |  | 10 | 14 |  | 24 | 0,08 EUR | 1,92 | [Reichelt](https://www.reichelt.de/ic-sockel-c7429.html) GS 20 | A |
| Fassung DIP-18 |  |  |  | 1 | 1 | 0,09 EUR | 0,09 | [Reichelt](https://www.reichelt.de/ic-sockel-c7429.html) GS 18 | A |
| Fassung DIP-14 |  | 1 | 4 |  | 5 | 0,07 EUR | 0,35 | [Reichelt](https://www.reichelt.de/ic-sockel-c7429.html) GS 14 | A |
| Kondensator 100 nF X7R | RM 5 | 20 | 26 | 4 | 50 | 0,05 EUR | 2,50 | [Reichelt X7R-5 100N](https://www.reichelt.com/de/en/shop/product/multilayer_capacitor_100_nf_50_100_v_x7r_10_rm_5_0-22865) | B |
| Elko 47 uF / 16 V | radial | 2 |  | 1 | 3 | 0,10 EUR | 0,30 | Reichelt | C |
| Widerstandsnetz 8 x 10 kOhm | SIL-9 | 3 | 2 |  | 5 | 0,12 EUR | 0,60 | [Reichelt SIL 9-8 10K](https://www.reichelt.com/de/en/resistor-network-8-res-9-pin-10-k-x2126--sil-9-8-10k-p18019.html) | B |
| LED 3 mm, 2 mA |  | 4 | 4 | 1 | 9 | 0,15 EUR | 1,35 | [Reichelt LED 3MM 2MA](https://www.reichelt.com/de/en/led-3-mm-low-current-green-led-3mm-2ma-gn-p21624.html) | B |
| Widerstand 1,5 kOhm (LED) |  | 4 | 4 |  | 8 | 0,10 EUR | 0,80 | Reichelt | C |
| Widerstand 2,7 kOhm (LED RAM EIN), Widerstandsnetz 8 x 4,7 kOhm SIL-9 (KD) |  | 2 |  |  | 2 | 0,15 EUR | 0,30 | Reichelt | C |
| Widerstand 22 kOhm (`SG0P`, `SG1P` nach Masse) |  | 2 |  |  | 2 | 0,10 EUR | 0,20 | Reichelt | C |
| Widerstand 680 Ohm (R303, R304: `MA20`, `MA21`; nur mit 4 MB nötig) |  |  | 2 |  | 2 | 0,10 EUR | 0,20 | Reichelt | C |
| Widerstände IDE (17 x 33 Ohm, 1 k, 5,6 k, 2 x 10 k) |  |  |  | 21 | 21 | 0,10 EUR | 2,10 | Reichelt | C |
| Schottky-Diode BAT43 | DO-35 |  |  | 2 | 2 | 0,05 EUR | 0,10 | [Reichelt BAT 43](https://www.reichelt.com/de/en/shop/product/schottky_diode_do35_30_v_0_2_a-4851) | B |
| Batteriehalter CR2032, liegend: Keystone 103, Renata HU2032-LF, Reichelt KZH 20-1 u. a. | THT |  |  | 1 | 1 | 1,20 EUR | 1,20 | [Reichelt KZH 20-1](https://www.reichelt.de/de/de/shop/produkt/-44621) | C |
| Batterie CR2032 |  |  |  | 1 | 1 | 0,44 EUR | 0,44 | [Reichelt](https://www.reichelt.com/de/en/shop/product/lithium_button_cell_battery_3_volt_210_mah_20_0x3_2_mm-26550) | B |
| Wannenstecker 40-polig **abgewinkelt** | RM 2,54 |  |  | 1 | 1 | 1,99 EUR | 1,99 | z. B. [Würth WR-BHD bei RS](https://de.rs-online.com/web/p/leiterplatten-header/8236487); Preis geschätzt nach der geraden Ausführung | C |
| Laufwerksanschluss 4-polig abgewinkelt, TE 171826-4 | RM 2,5 |  |  | 1 | 1 | 1,00 EUR | 1,00 | [Future Electronics](https://www.futureelectronics.com/p/interconnect--pin-and-socket-connectors--header-plug-board-mount/171826-4-te-connectivity-9708967); Preis geschätzt | C |
| Sicherungshalter 5 x 20 offen mit Abdeckung, Feinsicherung T 2 A | THT |  |  | 2 | 2 | 1,50 EUR | 3,00 | Schurter OGN 0031.8201; Preis geschätzt | C |
| Elko 47 uF / 25 V; Widerstand 470 Ohm; Stiftleiste 1 x 2 abgewinkelt | THT |  |  | 1 | 1 | 0,50 EUR | 0,50 | Reichelt; Preis geschätzt | C |
| K1520-Steckverbinder 58-polig | RM 2,5 | 2 |  |  | 2 | -- | -- | **vorhanden** | - |
| X11 (statt X1/X2): DIN 41612 C 64-polig, Messerleiste abgewinkelt, Harting 09 03 164 6921 | RM 2,54 | 1 |  |  | 1 | 2,10 EUR | 2,10 | [SOS Electronic](https://www.soselectronic.com/en-us/products/harting/09-03-164-6921-17660) 1,76 EUR netto, 220 St. (2026-12-29); [Farnell](https://uk.farnell.com/harting/0903-164-6921/connector-din-41612-plug-ra-c/dp/1096903) 1096903 | A |
| Stiftleiste (35 Stifte: Brücken, Messpunkte) | RM 2,54 | 1 |  |  | 1 | 1,00 EUR | 1,00 | Reichelt | C |
| Draht 0,5 mm², isoliert, 2 cm (Drahtbrücke W401) |  | 1 |  |  | 1 | -- | -- | **vorhanden** (*angenommen*) | - |
| Leiterplatte 215 x 170 mm, 2 Lagen, 5 St. |  | 1 |  |  | 1 | 30,00 EUR | 30,00 | JLCPCB o. ä. | C |

## Schnelle SRAMs (Abbildung, Schutz, Attributspeicher)

Geplant sind drei schmale DIP-28-Fassungen, in die **32K x 8 und 8K x 8** passen, 5 V, höchstens 25 ns:

| Pin | 32K x 8 | 8K x 8 | auf der Karte |
|---|---|---|---|
| 1 | A14 | frei | Masse |
| 26 | A13 | CS2 (aktiv H) | **+5 V** |

Die übrigen Anschlüsse sind gleich.  Der Mapperindex hat nur 13 Bit (A0..A12).  *Belegt:* Pin 1 und 26 des IDT7164 (8K x 8), aus Suchergebnissen zum Datenblatt.  *Aus Kenntnis:* Belegung 32K x 8.  Beide am Datenblatt prüfen.

Möglich sind damit Cache-SRAMs alter 386/486-Hauptplatinen (nur 5-V-Typen, Ausbauware einzeln testen), 71256SA15TPG, IDT7164, CY7C185, AS7C256C-15PCN.

## Bestellen

1. **Zuerst:** 74HCT646 in DIP (drei Stück, einer Reserve), RTC 72421 und 71256SA15TPG (alle abgekündigt, nur Restbestand).  RTC von eBay möglichst doppelt; Fälschungen kommen vor.
2. **Reichelt:** 74HCT-Reihe, Fassungen, passive Teile.
3. **Mouser oder DigiKey:** GALs, 74ABT245, 74ACT74, schnelle SRAMs.  Den GAL-Preis dort habe ich nicht gelesen.
4. **Darisus:** AS6C4008.  Erst ab Baustufe 4 nötig.
5. **Leiterplatte** erst nach Schaltplan und Layout.

**Vorgaben (2026-12-22):** Leiterplatte zweilagig, Drahtbrücken erlaubt; keine SMD-Bauteile; 74HCT646 in DIP aus Restbestand; Batteriehalter liegend.  Passende Halter mit Maßen: `../kicad/layout170/README.md`; am flachsten sind Renata und MPD (5,2 mm).
Flacher geht es mit einer eingelöteten Zelle [CR 2032P-H](https://www.reichelt.de/lithium-knopfzelle-220-mah-printmon-liegend-cr-2032p-h-p24492.html) (3,2 mm, 1,50 EUR, A), dafür ohne einfachen Wechsel.

Nicht enthalten: Programmiergerät für die GALs, IDE-Kabel, Platte oder DOM.
