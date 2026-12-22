# Plan 50: Echtzeituhr (RTC 72421) fuer MUTOS

Stand 2026-12-22, Zweig `plus-rtc-gide`; R1 erledigt (§5), R2-R4 in Arbeit.  Setzt Plan 48 voraus (nur die U880-Seite erreicht die K1520-Ports).  **Reihenfolge (Projektinhaber, 2026-12-22):** vorgezogen vor Plan 65 L5/L6, danach Plan 51 (GIDE).

## 1. Ziel

MUTOS laeuft mit der **echten Uhrzeit**: beim Start liest das System die RTC; `date` (Stellen) schreibt die Zeit auch in die RTC zurueck.

## 2. Ausgangslage

* **Hardware** (`k1520emu: doc/design/50_gun_gide.md` §4, abgeleitet aus `gidertc.mac`, im Emulator umgesetzt, AP G3 dort): Epson RTC 72421 am GIDE-Port **+5 = D5H**,
  16 Register ueber **A8-A11** (`ld bc,0F00h+RTC / out (c),a`: B = Registernummer); Ziffern S1..Y10, Wochentag, CD (HOLD/BUSY), CF (24h).  Lesen: HOLD setzen,
  BUSY = 0 abwarten, Ziffern lesen, HOLD loeschen.  Kein Interrupt.  Im Emulator laeuft die Uhr in Maschinenzeit und springt beim Start nicht zurueck.
* **CP/A** liest die RTC bereits (Statuszeile, `TIME`/`DATE`, `k1520emu: disks/a5120_cpa_gide/README.md`).
* **Kernel** (V7, abgeleitet): die Zeit `time` kommt beim Start aus dem Superblock der Wurzel (`iinit`) und wird mit `stime` (`date`) gestellt; der 50-Hz-Takt
  (`clock`, Vektor 02H von `mutos_io`) zaehlt weiter.  Gemessen wird das im AP R1.
* **Arbeitsablauf:** fuer `make` im Gast wird heute bewusst das Jahr 1987 gestellt (CLAUDE.md "Working in the guest"); eine echte Uhr darf diesen Ablauf nicht brechen.

## 2a. Vorgabe des Projektinhabers (2026-12-17)

CP/A bringt RTC-Unterstuetzung mit: das Lesen und Stellen der Uhr laeuft auf der U880-Seite, die Kernelseite bleibt schlank (passt zu §3.1/§3.2).

## 3. Entwurf (Empfehlung)

1. **Neue Postfach-Klasse "Uhr"** in `mutos_io` (Klasse 5): Lesen liefert die RTC-Zeit, Schreiben stellt sie.  Der Kernel fragt beim Start (nach `iinit`) und setzt
   `time`; `stime` schreibt zusaetzlich in die RTC.  Alternative ohne Kernelaenderung: ein Gastprogramm `/etc/rtc` ueber ein neues Zeichengeraet -- braucht aber
   ebenfalls einen Treiber, daher nicht empfohlen.
2. **Umrechnung** BCD-Kalender <-> Sekunden seit 1970 im Kernel (C) oder in `mutos_io` (Z80)?  *Empfohlen:* in `mutos_io` nur rohe Ziffern, Umrechnung im Kernel (C ist leichter zu pruefen).
3. **Zeitzone:** RTC traegt Ortszeit (CP/A zeigt sie so an, *Annahme*), V7 rechnet intern GMT und die libc mit fester Zeitzone -- welche die MUTOS-libc verwendet, wird in R1 gemessen.
4. **Schalter** fuer den Gastbau: RTC ignorieren bzw. Startzeit fest (z. B. 1987), damit `make` und die bisherigen Tests unveraendert laufen.
5. **Jahr 2000 ff.:** `time_t` ist 32 Bit (bis 2038); `date` stellt mit zweistelliger Jahreszahl (19yy) -- pruefen, ob Jahre >= 2000 gestellt und angezeigt werden.

### 3a. Entscheidungen des Projektinhabers (2026-12-18)

* §3.1 (Klasse "Uhr", Kernel holt die Zeit beim Start, `stime` schreibt zurueck) und §3.2 (rohe BCD-Ziffern in `mutos_io`, Umrechnung im Kernel): **ja**.
* §3.3 Zeitzone: **keine Umrechnung.**  Der Kernel uebernimmt die RTC-Zeit unveraendert (`TIMEZONE` 0, `DSTFLAG` 0 wie heute; `ctime` zeigt sie unveraendert an).  Ob die RTC Ortszeit oder UTC traegt, entscheidet der Anwender beim Stellen.
* Zurueckgestellt (nicht dringend): Zeitzonen-Umgebungsvariable `TZ` mit Sommer-/Winterzeit in `ctime.c` (Eigenentwurf, nicht aus System III), Voreinstellung und zentrale Ablage (`/etc/TZ` ueber `login`).
* §3.5: `date` darf vierstellige Jahre (kommentierte Abweichung vom V7-Text).

## 4. Arbeitspakete

| AP | Inhalt | Abnahme |
|----|--------|---------|
| R1 | Messung: Zeitquelle beim Start, `stime`, Zeitzone der libc, Verhalten von `date` mit Jahren >= 2000 | Befund in diesem Plan |
| R2 | `mutos_io`: RTC lesen/stellen, Klasse 5 | Debugger-Probe: Nachricht liefert die Emulatorzeit |
| R3 | Kernel: Zeit beim Start holen, `stime` schreibt zurueck; Schalter fuer feste Zeit | `date` nach dem Boot == RTC (Emulator), Neustart behaelt gestellte Zeit |
| R4 | Werkzeuge/Doku: ggf. `date` fuer vierstellige Jahre (Abweichung vom V7-Text kommentiert), Eintrag in `mutos-plus/doc/abweichungen.md` | Gast-Test |

## 5. Befund R1 (2026-12-22)

*Gemessen* im Emulator (`cpa_lauf.gast_befehle`, Kernel `plus-l4kopt`, Wirtsdatum 2026-12-22), soweit nicht anders vermerkt:

| Frage | Befund |
|-------|--------|
| Zeit nach dem Start | `Mon Oct 26 2026`, nicht das Wirtsdatum: `iinit` nimmt `s_time` aus dem Superblock der Wurzel (`kernel/c/main.c`), die RTC liest niemand |
| Zeitzone | `date` und `date -u` zeigen beide `GMT` und keine verschobene Stunde (`TIMEZONE` 0, `DSTFLAG` 0) |
| `date 8703151230.10` | `Sun Mar 15 12:30:11 GMT 1987`, richtig |
| Jahrtausendwechsel | gestellt auf 1999-12-31 23:59:50, danach `Sat Jan  1 00:00:19 GMT 2000`: Kernel und `ctime` zaehlen und zeigen Jahre >= 2000 richtig |
| `date 2612221430` | **falsch:** `Tue Dec 22 14:30:01 GMT 1970`.  `gtime` rechnet 1900 + 26, die Jahresschleife ab 1970 laeuft nicht (Quelle `date.c`) |
| `date 202612221430` | `date: bad conversion` |

Folge: mit dem heutigen `date` ist kein Jahr >= 2000 stellbar, die Anzeige ist in Ordnung.  R4 (`date` vierstellig, zweistellig 00..69 = 20yy) ist also noetig.

*Aus der Quelle* (CP/A-BIOS `biostim.mac`, Variante `gide_a5120`): das BIOS liest die RTC selbst in seinem Zeitgeber-Interrupt (Stunden bis Sekunden fuer die
Statuszeile) und loescht danach HOLD.  Der Zugriff aus `mutoscpa` muss deshalb vom Setzen bis zum Loeschen von HOLD mit gesperrten Interrupts laufen.
