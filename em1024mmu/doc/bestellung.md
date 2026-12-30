# EM1024/MMU: Bestelllisten für drei Karten

Stand: 2026-12-28 (schnellere Teile, X11; neue Positionen geschaetzt; X11 und 8-MHz-Teile 2026-12-29).  Mengen aus `schaltung/em1024mmu.net` (×3, mit Reserve).  Vorhanden und nicht enthalten: U8001, PIO (**4-MHz-Ausfuehrung pruefen**), EFS-Stecker.
Preise in EUR **mit** 19 % MwSt. (DigiKey netto × 1,19, USD = EUR), ohne Versand.  Beleg wie in `bom.md`: A = heute oder laut BOM auf der Händlerseite gelesen,
B = Suchergebnis bzw. BOM-Stand 2026-12-22, C = Schätzung.  Bestellbezeichnungen ohne Link sind nicht auf der Händlerseite geprüft.

## LCSC: lohnt nicht (geprüft 2026-12-23 über die Such-Schnittstelle von lcsc.com)

| Teil | LCSC | hier |
|---|---|---|
| ATF22V10C-15PU | 0 am Lager (-10PU: 48 St. zu 4,81 USD netto) | 2,25 EUR |
| AS6C4008-55PCN, 71256SA15TPG | 0 am Lager | |
| SN74ABT245BN | 49 St., 1,68 USD netto | 1,56 EUR |
| 74HCT244 / 574 / 573 / 273 | 13 St. / 0 / 0 / 0 am Lager | Reichelt ab Lager |
| 74HCT240 | 0,71 USD netto | 0,88 EUR |
| 74ACT74, 74HCT646 | 0 am Lager | |

Günstiger wären dort nur Kleinteile (LEDs, TE 171826-4, einzelne Fassungen), zusammen wenige Euro.  Dem stehen Versand aus China, 19 % Einfuhrumsatzsteuer
und seit 2026-07-01 3 EUR Zoll je Warenart entgegen ([DHL](https://www.dhl.com/cr-en/home/important-information/2026/new-customs-rules.html)).  Die LCSC-Versandkosten selbst habe ich nicht ermittelt.

## 1. Reichelt

| Menge | Bedarf | Artikel | Bestellbezeichnung / Link | Einzel | Summe | Beleg |
|---|---|---|---|---|---|---|
| 16 | 15 | 74HCT244 DIP-20 | [3355](https://www.reichelt.de/de/de/shop/produkt/-3355) | 1,44 | 23,04 | A |
| 16 | 15 | 74HCT574 DIP-20 | [3424](https://www.reichelt.de/de/de/shop/produkt/-3424) | 2,10 | 33,60 | A |
| 7 | 6 | 74HCT573 DIP-20 | [3423](https://www.reichelt.de/de/de/shop/produkt/-3423) | 1,21 | 8,47 | A |
| 10 | 9 | 74HCT273 DIP-20 | [3363](https://www.reichelt.de/de/de/shop/produkt/-3363) | 0,88 | 8,80 | A |
| 16 | 15 | Fassung DIP-14 | [8206](https://www.reichelt.de/de/de/shop/produkt/-8206) | 0,07 | 1,12 | A |
| 4 | 3 | Fassung DIP-18 | [8210](https://www.reichelt.de/de/de/shop/produkt/-8210) | 0,09 | 0,36 | A |
| 75 | 72 | Fassung DIP-20 | [8212](https://www.reichelt.de/de/de/shop/produkt/-8212) | 0,08 | 6,00 | A |
| 32 | 30 | Fassung DIP-24 **schmal** | [8217](https://www.reichelt.de/de/de/shop/produkt/-8217) (3–5 Werktage) | 0,12 | 3,84 | A |
| 10 | 9 | Fassung DIP-28 **schmal**, gedreht | [8222](https://www.reichelt.de/de/de/shop/produkt/-8222) | 0,45 | 4,50 | A |
| 6 | 6 | Fassung DIP-32 | [8223](https://www.reichelt.de/de/de/shop/produkt/-8223) | 0,59 | 3,54 | A |
| 3 | 3 | Fassung DIP-40 | [8224](https://www.reichelt.de/de/de/shop/produkt/-8224) | 0,18 | 0,54 | A |
| 3 | 3 | Fassung DIP-48 | [8226](https://www.reichelt.de/de/de/shop/produkt/-8226) | 2,99 | 8,97 | A |
| 160 | 150 | 100 nF X7R, RM 5 | [22865](https://www.reichelt.de/de/de/shop/produkt/-22865) | 0,05 | 8,00 | A |
| 16 | 15 | Widerstandsnetz 8×10 k, SIL-9 | [18019](https://www.reichelt.de/de/de/shop/produkt/-18019) | 0,12 | 1,92 | A |
| 4 | 3 | Widerstandsnetz 8×4,7 k, SIL-9 (Sternschaltung) | SIL 9-8 4,7K | 0,15 | 0,60 | C |
| 30 | 27 | LED 3 mm, 2 mA, grün | [21624](https://www.reichelt.de/de/de/shop/produkt/-21624) | 0,13 | 3,90 | A |
| 60 | 51 | 33 Ω Metallschicht | METALL 33,0 | 0,08 | 4,80 | C |
| 30 | 24 | 1,5 k | METALL 1,50K | 0,08 | 2,40 | C |
| 10 | 3 | 2,7 k | METALL 2,70K | 0,08 | 0,80 | C |
| 10 | 3 | 1 k | METALL 1,00K | 0,08 | 0,80 | C |
| 10 | 6 | 680 Ω (R303, R304, nur für 4 MB nötig) | METALL 680 | 0,08 | 0,80 | C |
| 10 | 3 | 5,6 k | METALL 5,60K | 0,08 | 0,80 | C |
| 10 | 6 | 10 k | METALL 10,0K | 0,08 | 0,80 | C |
| 10 | 6 | 22 k | METALL 22,0K | 0,08 | 0,80 | C |
| 10 | 3 | 470 Ω | METALL 470 | 0,08 | 0,80 | C |
| 15 | 12 | Elko 47 µF / 25 V, radial, RM 2,5, D 6,3 (auch für die 16-V-Stellen) | RAD 47/25 | 0,10 | 1,50 | C |
| 8 | 6 | BAT43 DO-35 | [4851](https://www.reichelt.de/de/de/shop/produkt/-4851) | 0,05 | 0,40 | A |
| 3 | 3 | CR2032 | [26550](https://www.reichelt.de/de/de/shop/produkt/-26550) | 0,44 | 1,32 | A |
| 3 | 3 | Wannenstecker 2×20 abgewinkelt | WSL 40W | 0,40 | 1,20 | C |
| 3 | 3 | Stiftleiste 1×40 gerade, RM 2,54 | trennbar | 0,30 | 0,90 | C |
| 1 | 1 | Stiftleiste 1×40 abgewinkelt (HDD-LED, 3×2 Stifte) | trennbar | 0,40 | 0,40 | C |
| 30 | 24 | Steckbrücken (Jumper) RM 2,54 |  | 0,03 | 0,90 | C |
| 10 | 6 | Feinsicherung 5×20 T 2 A | träge | 0,15 | 1,50 | C |
| 3 | 3 | Quarzoszillator 16 MHz, 5 V, DIP-14 | OSZI 16,000000 (Bauform prüfen) | 2,50 | 7,50 | C |

**Zwischensumme etwa 146 EUR.**

## 2. DigiKey

| Menge | Bedarf | Artikel | Bestellbezeichnung / Link | Einzel | Summe | Beleg |
|---|---|---|---|---|---|---|
| 19 | 18 | ATF22V10C-15PU | [ATF22V10C-15PU](https://www.digikey.de/en/products/detail/microchip-technology/ATF22V10C-15PU/1008580), 2332 am Lager; Einzelpreis war der der Staffel ab 25 | 2,25 | 42,75 | C |
| 7 | 6 | ATF22V10C-10PU (U102, U601) | ATF22V10C-10PU | 2,50 | 17,50 | C |
| 4 | 3 | SN74AHCT240N (U204) | SN74AHCT240N | 0,80 | 3,20 | C |
| 16 | 15 | SN74ABT245BN | SN74ABT245BN | 1,56 | 24,96 | B |
| 7 | 6 | SN74HCT245N (U507, U508) | SN74HCT245N | 0,94 | 6,58 | B |
| 13 | 12 | CD74ACT74E | CD74ACT74E | 0,99 | 12,87 | B |
| 4 | 3 | SN74ACT573N | SN74ACT573N (DigiKey nur 1 St. am Lager, sonst Mouser) | 1,87 | 7,48 | A |
| 10 | 9 | 71256SA15TPG (32K×8, schmal) | 71256SA15TPG, 81 St. am Lager laut Suche | 5,02 | 50,20 | B |
| 3 | 3 | Batteriehalter **Keystone 103** (passt zum Layout) | Keystone 103 | 1,20 | 3,60 | C |
| 3 | 3 | TE 171826-4 abgewinkelt | 171826-4 | 1,00 | 3,00 | C |
| 6 | 6 | Sicherungshalter Schurter OGN 0031.8201 mit Abdeckung | 0031.8201 | 1,50 | 9,00 | C |

**Zwischensumme etwa 181 EUR.**

## 3. Einzelquellen

| Menge | Bedarf | Artikel | Bestellbezeichnung / Link | Einzel | Summe | Beleg |
|---|---|---|---|---|---|---|
| 6 | 6 | AS6C4008-55PCN | [Darisus](https://shop.darisusgmbh.de/en/Active-Components/Integrated-Circuit/Memories/Static-RAMs/Low-Power/AS6C4008-55PCN-SRAM-LLPower-5V-512kx8-55ns-DIP32::70833.html) | 12,50 | 75,00 | A |
| 7 | 6 | 74HCT646 DIP-24 (abgekündigt) | [Neumerkel](https://neumerkel-shop.de/74-hct-646-ic-dip-24) (Auswahl nur bis 5 St.: nachfragen) | 2,06 | 14,42 | A |
| 3 | 3 | X11: DIN 41612 C 64-polig abgewinkelt (nur für Karten ohne EFS-Stecker) | Harting 09 03 164 6921, [SOS Electronic](https://www.soselectronic.com/en-us/products/harting/09-03-164-6921-17660) 220 St. (2026-12-29) | 2,10 | 6,30 | A |
| 4 | 3 | RTC 72421 DIP-18 | [eBay](https://www.ebay.com/itm/363247937718) | 3,00 | 12,00 | B |

**Zwischensumme etwa 108 EUR.**

**Gesamt etwa 434 EUR** (ohne Versand und Leiterplatte).

## Zusatz für 8 MHz (drei Karten, nicht in der Summe)

| Menge | Bedarf | Artikel | Bestellbezeichnung / Link | Einzel | Summe | Beleg |
|---|---|---|---|---|---|---|
| 13 | 12 | ATF22V10C-7 (U301, U409, U501, U502) | [ATF22V10C-7PX](https://www.digikey.com/en/products/detail/microchip-technology/ATF22V10C-7PX/1007479), 165 am Lager | 3,56 | 46,28 | A |
| 7 | 6 | 74ACT245 (U507, U508) | [SN74ACT245N](https://www.digikey.com/en/products/detail/texas-instruments/SN74ACT245N/277106), 1176 am Lager, läuft 2027 aus | 3,09 | 21,63 | A |
| 4 | 3 | 74ACT574 (U414) | CD74ACT574E, Händler nicht geprüft | 1,79 | 7,16 | C |
| 3 | 3 | Z8001 10 MHz | Z0800110PSC oder Z8001BPS, eBay, Versand extra | 13,00 | 39,00 | B |

**Zusammen etwa 114 EUR.**  Dafür entfallen 12 x ATF22V10C-15PU, 3 x 74HCT574 und 6 x SN74HCT245N, falls die Karten gleich für 8 MHz bestückt werden.  Empfohlen ist, zuerst mit 4 MHz in Betrieb zu nehmen (`takt8.md`).

## Vor dem Absenden

1. **Zuerst** 74HCT646 und RTC 72421 sichern (Restbestände).
2. SRAM: Cache-Bausteine alter Hauptplatinen (32K×8 oder 8K×8, ≤ 25 ns, 300 mil) sparen etwa 50 EUR.
3. Batteriehalter: es passen auch Reichelt KZH 20-1 (Artikel 44621), Renata HU2032-LF, MPD BU2032-1-G und für CR1632 Renata HU1632-LF; Liste in `../kicad/layout170/README.md`.
4. Ersatz CD74ACT573E für U202 nur nach Vergleich der Laufzeiten.
5. 71256SA15TPG: Mouser nannte 2,79 EUR (B) statt 5,02 EUR.  Lohnt nur, wenn die Mouser-Bestellung ohne Versandkosten zustande kommt (dann auch 74ACT74 und 74ACT573 dorthin).
