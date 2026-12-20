# Plan 54a: K6 Detailplanung -- Formate je Einheit (`mutos-plus`)

Stand 2026-12-07.  Ergaenzt Plan 54 (§4, §5 K6).  Ziel dieses Dokuments: K6 so zerlegen und vorbereiten, dass ein Sonnet-Agent je Schritt nur noch **ausfuehrt**
(feste Tabellenlage, fertiger C-Text, fertiger Rechenweg, Abnahme je Schritt).  Aussagen sind *gemessen*, *gelesen* (aus Quelle) oder *Entwurf*.

## 1. Befund aus dem Quelltext (gelesen)

1. **Der Kernel kennt keine Geometrie.**  `rkstart` (`mutos-plus/kernel/c/rk.c`) gibt nur Einheit (`mb_unit`), Richtung, Puffer, Byteanzahl und die 32-Bit-Blocknummer (`mb_blk`) ins Postfach.
   Die einzige Groessenangabe ist **eine** globale Grenze in `rkstrategy`: `b_blkno >= 0x260L` (608 = 76 x 8, Kernel `6B16`), nicht je Einheit.  `rkopen` lehnt Einheiten >= 4 ab (`6AF1`).
2. **Die Rechnung Block -> Spur/Satz steckt allein in `mutoscpa`** (`PLATTE`, `PL_RECORD`, `mutoscpa.mac` ab Zeile 760).  Das Format wird heute **aus dem BIOS-DPB** (Saetze je Spur, `SPT`) geraten:
   26 -> 26 x 128 (Spur = Zylinder+1, Verschraenkung 2, Spurversatz 6); 32 oder 36 -> "8 x 512": `PERTRK` 32, Spur = `l div 32 + 1`, Satz = `l mod 32 + 1` (`l = 4*bn`).
3. **Format 1 ist am DPB nicht vom heutigen 8 x 512 zu unterscheiden:** die einseitige 8x512-Diskette meldet das BIOS ebenfalls als `SPT 36` (`mutos-plus/doc/cpa/c1_6_formate.md` Zeile 17, 47).
   Folge: Das Format muss **konfiguriert** werden (Format-ID je Einheit), nicht erkannt.  Das ist der Grund fuer die Formatliste in Plan 54.
4. **Format 1 (`wega_ds80_9x512`), gemessen (Plan 54 §4):** BIOS-Spur t = Zylinder t/2, Kopf t mod 2, 36 Saetze je Spur; Block n = BIOS-Spur `n div 9`, Saetze `(n mod 9)*4 + 1 .. +4`
   = linear `l = 4*n`, Spur `l div 36`, Satz `l mod 36 + 1`, **ohne Spurversatz, ohne Verschraenkung, Spurbasis 0**.  1440 Bloecke -> `l` bis 5759 (passt in 16 Bit; die Pruefung `bn >= 4000H` der Quelle bleibt).
5. **Speicher:** EM `D586..EC00` ist unbenutzt und wird beim Start nicht geloescht (`doc/system/befund.md` Zeile 98 *gemessen*: Speicherabzug nach Boot und Arbeitslast byteweise gleich; `low.s:207` loescht nur bis D586).
6. **Der Kernel ist ueber Konstanten patchbar:** `tools/disks/mutos_patch.py` kennt `rootdev/swapdev/pipedev`, `nblocks` (= die 0x260), `swplo`, `nswap` fuer `mutos_1216`; `bau_ladediskette.py` prueft `s_fsize` der Wurzel <= `swplo`.
   Im natuerlich gebauten Kernel (`mutos-plus`) stehen die Konstanten im Quelltext (`mutos-plus/kernel/conf/conf.c`, `rk.c`).
7. **DiskTool legt das Format an:** `k1520disktool create <abbild> --fs wega_ds80_9x512 [--blocks N] [--inodes N]` (`--blocks N` = `s_fsize`, der Rest bleibt frei, z. B. fuer Swap).
8. **Nicht geprueft (in K6.4 zu messen):** ob `icheck`/`dcheck`/`ncheck`/`df` mit 1440 Bloecken richtig rechnen (feste Tabellen: `icheck` `MAXFN 500`, `NB`, `ncheck` `HSIZE`; Plan 49 §1) -- Annahme: Bitmap von `icheck` haengt an `s_fsize`, nicht an festen Feldern.  Mit 456 Inodes in K6.3 *gemessen*: alle vier rechnen richtig (`mutos-plus/doc/cpa.md` §10.5); Grenzen seit K6.4: §12.3.

## 2. Entwurf (Festlegungen, damit K3/K5/K6 zusammenpassen)

### 2.1 Konfigurationstabelle im EM (K5 schreibt, K6.1 liest)

Lage **EM-Segment 0, Adresse `EB80`** (Recordgrenze, im freien Bereich).  Geschrieben von **`M8KBOOT`** (hat die EM-Fensterroutinen `COPYEM`, laeuft vor dem Ueberschreiben des BDOS; Fehler gehen nach CP/A zurueck) --
nicht von `mutoscpa` (aendert die Festlegung in Plan 54 §4).  Geradzahlig ausgerichtet (Z8001-Wortzugriff), 24 Byte, grossendig wie der Kernel:

| Offset | Groesse | Inhalt |
|---|---|---|
| 0 | 4 | Kennung `M8KC` |
| 4 | 1 | Version = 1 |
| 5 | 1 | Anzahl Einheiten n (= 4) |
| 6 | 2 | reserviert (0) |
| 8 + 4*i | 1 | Format-ID der Einheit i (0 = Standard, 1 = WEGA 9x512, 2 = reserviert GIDE) |
| 9 + 4*i | 1 | CP/A-Laufwerk der Einheit i (0 = A: ...) -- Information, der Kernel nutzt sie nicht |
| 10 + 4*i | 2 | Blockzahl der Einheit i (Wort, grossendig; 0 = Standard 608) |

Blockzahl 16 Bit genuegt (`mutoscpa` begrenzt `bn < 4000H`); fuer Formate ab 16384 Bloecken (GIDE, Plan 51) wird Version 2 mit 32 Bit noetig -- dann ist die Version das Merkmal.
Format 0 schreibt `M8KBOOT` **immer** mit Blockzahl 608 (nicht weglassen): ein veralteter Inhalt von frueheren Laeufen darf nie wirken.
**Umgesetzt in K5** (2026-12-07, `mutos-plus/doc/cpa.md` §8) im Layout oben, mit diesen Festlegungen: geschrieben wird der ganze Record `EB80..EBFF` (Rest 0); Laufwerk roh aus dem Patch-Block (`FF` = nicht festgelegt);
Format-ID >= 2 -> `M8KBOOT` bricht ab (kein Ersatz durch 0); `MUTOS.SYS` hoechstens 471 Records.  *Gemessen:* der Kernel schreibt dort nicht; `newproc` von Prozess 0 liest ganz Segment 0 einmal (`copyseg`).

*Restrisiko (angenommen):* Wird der Kernel ohne `M8KBOOT` (UDOS-Weg) geladen und der EM-Speicher blieb seit einem CP/A-Lauf erhalten, gilt die alte Tabelle; die UDOS-`mutos_io` kann Format 1 nicht -- unter UDOS ist Format 1 nicht vorgesehen.

### 2.2 Kernel (K6.1, `rk.c`, `mutos-plus/kernel/h/m8kc.h` neu)

```c
/* mutos-plus/kernel/h/m8kc.h -- configuration table of M8KBOOT (plan 54a 2.1) */
struct m8kcu { char mu_fmt; char mu_drv; unsigned mu_blks; };
struct m8kc  { char mc_mag[4]; char mc_ver; char mc_n; int mc_res; struct m8kcu mc_u[4]; };
#define M8KC	((struct m8kc *)0xEB80)
```
```c
/* rk.c: block limit of unit u; 0x260 unless the loader left a valid table */
unsigned
rkblks(u)
int u;
{
	register struct m8kc *p;

	p = M8KC;
	if (p->mc_mag[0] == 'M' && p->mc_mag[1] == '8' && p->mc_mag[2] == 'K' && p->mc_mag[3] == 'C'
	    && p->mc_ver == 1 && u >= 0 && u < p->mc_n && u < 4
	    && p->mc_u[u].mu_blks != 0 && p->mc_u[u].mu_blks <= 0x3FFF)
		return (p->mc_u[u].mu_blks);
	return (0x260);
}
```
`rkstrategy`: `if (bp->b_blkno >= (long)rkblks(minor(bp->b_dev)))` statt `0x260L`.
**Kennung "versteht M8KC":** im Kernel eine initialisierte globale Zeichenkette `char m8kcid[] = "M8KCFG1";` (Datenbereich; bei 8 Zeichen Namensgrenze unkritisch, das Symbol heisst `m8kcid`).
Pruefung ohne feste Adresse: `M8KBOOT` sucht die 8 Bytes `M8KCFG1\0` im geladenen Image (§2.4).
Beachten (K&R, `CLAUDE.md`): Strukturelemente mit Praefix, keine Prototypen, kein `void`; `rkblks` nur in `rk.c` gebraucht -> `static` nicht noetig.
Abweichung eintragen in `mutos-plus/doc/abweichungen.md`.

**K6.1 erledigt** (2026-12-07; `mutos-plus/doc/gastbau.md` §9, `mutos-plus/doc/abweichungen.md` K6.1/K6.1b, `tests/test_plus_cpa_k61.py`, `tests/test_plus_cpa_k5.py`).  Abweichungen vom Text oben:
* Der Code steht in `mutos-plus/kernel/c/rk.c` unter `#ifdef PLUSCFG` (`-DPLUSCFG` in `mutos-plus/kernel/asm/mk1`), damit der Rundlauf gegen das Original bleibt; `rkstrategy` benutzt das Makro `RKLIMIT`.  Der Schalter darf nicht `M8KC` heissen (Makro des Headers).
* Der Parameter von `rkblks` heisst `unit`, nicht `u` (`u` ist der globale `struct user`).
* Nicht vorgesehen, aber noetig: `cfree` aus der BSS nach `D590H..D89FH` verlegt (BSS hatte 14 B Reserve).  Frei bleiben `D8A0H..EB7FH`.

### 2.3 `mutoscpa` (K6.2)

* Die Tabelle `V_FMT` (4 Byte, je Einheit Format-ID) liegt neben `TAB_RK_CPA` im Abbild (feste Adresse, von `M8KBOOT` aus dem Patch-Block gefuellt; K3 legt die Laufwerkstabelle an -- **dort schon ein Formatbyte je Einheit vorsehen**, Standard 0).
* `PLATTE`, hinter der Auswertung des DPB-`SPT`: `V_FMT[unit] = 0` -> bisheriges Verhalten unveraendert (26 / 32 / 36 wie heute).
  `V_FMT[unit] = 1` -> `SPT` muss 36 sein, sonst `PL_FEHLER`; `V_PERTRK := 36`; `V_BASE := 0`; Format-Flag `V_LIN := 1`.
* `PL_LOOP`: Spur-Argument `C := V_TRK + V_BASE` (heute fest `+ 1`: dort `V_BASE := 1` setzen, Format 0 bleibt bit-gleich).  `PL_DIV`: bei `V_LIN` den Spurversatz nicht fuehren (`V_SKEW` bleibt 0; die `ADD A,6`-Zweige entfallen).
  `PL_RECORD`: bei `V_LIN` Satz = `V_POS + 1` (wie `PR_512`, aber `PERTRK` = 36 statt 32).  Der Zaehler `V_TRK` darf bis 159 laufen (Pruefung "> 255" bleibt).
* Schreibtyp (`C=1` am Blockende, sonst 0) unveraendert; gemessen ist Typ 0 (Plan 54 §4).
* **Segmentgrenzen:** Aenderung in Segment 2 (`9400..`, Plattenweg) -- die Segmentlaenge darf nur innerhalb der `100H`-Auffuellung wachsen; sonst Segment 3 verschieben (Waechter `tests/test_plus_cpa_quelle.py` meldet es).

**K6.2 erledigt** (2026-12-07; `mutos-plus/doc/cpa.md` §10, `mutos-plus/doc/abweichungen.md` K6.2, `mutos-plus/mutos_io/src/mutoscpa.mac` `PL_FORMAT`..`PL_START`, `tests/test_plus_cpa_k62.py`).  Abweichungen vom Text oben:
* Kein eigenes `V_FMT`: die Formatbytes sind `CFGTAB`+5..8 (seit K3).  Kein `V_LIN`: `PERTRK` = 36 kommt nur bei Format 1 vor; `V_SKEW` wird weitergezaehlt, aber nur im 26x128-Zweig gelesen.
* Zusaetzlich `EIO` fuer Auftraege, die ueber Block 1439 hinausreichen.
* Zusaetzlich (nach der ersten Abnahme): SPT 36 genuegt nicht; DPB-Pruefung `+15`/`+20` (`PL_FMT1`, Segment 9000H) und Abmeldung der Einheit nach jedem Plattenfehler (`PL_ABMELDEN`).  Segment 9400H: 57 B frei, 9000H: 457 B.
* Statt `blktest` (BIOS direkt) liest und schreibt ein C-Programm im Gast ueber `/dev/rrk3`.
* **Grenze:** ein Wechsel unter einer angemeldeten Diskette bleibt bis zum ersten Fehler unbemerkt (`cpa.md` §10.3; Nachtrag K6.2b, §10.4: Neuanmeldung beim Lesen des Superblocks).

### 2.4 Lader und Konfiguration (K6.5)

* Patch-Block (K1) bekommt in einer spaeteren Version je Einheit Format-ID und Blockzahl (Version 2 des Blocks, Rest ist reserviert, Plan 54 §3).
* `M8KBOOT`: die Tabelle §2.1 (seit K5, `WRTAB`) und die Kopie der Formatbytes ins Abbild (`CFGTAB`+5..8, seit K3) sind vorhanden.
  Prueft beim Laden des Kernels (Zustandsautomat ueber den Lesestrom in `KPIECE`, jedes Zeichen gegen `M8KCFG1\0`): Marke gefunden -> Merker.  Ist eine Einheit nicht Format 0 und fehlt der Merker -> Meldung und `JP 0` (vor dem Ueberschreiben des BDOS).
* `M8KCFG`: Format-Menue je Einheit (0, 1); bei Format != 0 der Hinweis, dass der Kernel `M8KCFG1` unterstuetzen muss.  Die Wurzeleinheit (aus `rootdev`) darf nur Formate waehlen, zu denen `swplo`/`nswap` des Kernels passen (§3 K6.4).

**K6.6 erledigt** (2026-12-08; `mutos-plus/doc/cpa.md` §11, `mutos-plus/doc/abweichungen.md` K6.6, `tests/test_plus_cpa_k66.py`).  Abweichungen vom Text oben: der Patch-Block bleibt Version 1 (Format-IDs seit K3 in 36..39, Blockzahl folgt aus der ID);
Einheit 2 laesst `M8KCFG` nur mit Format 0 zu (K6.5 muss das lockern); `IMGSRC` unveraendert, die Suche liegt vor dem Patch-Block.

## 3. Schritte, Abnahme, Risiko

| Schritt | Inhalt | Voraussetzung | Abnahme (alle automatisch, `gast`-Test) | Risiko |
|---|---|---|---|---|
| K6.0 | Tabelle §2.1 und Formatbyte in K3 festlegen | K1..K3 laufen | Tabellenlage in K3/K5-Auftraege uebernommen (diese Datei ist die Vorgabe) | gering |
| K6.1 | Kernel: `m8kc.h`, `rkblks`, `m8kcid`; natuerlicher Kernelbau | K5 (Tabelle wird geschrieben) **erledigt**: (a) ohne Tabelle (Debugger loescht `EB80`): Arbeitstests `bewerten: no failure`, Block 608 -> `ENXIO`; (b) mit Tabelle Blockzahl 1440 fuer Einheit 3: Block 1000 wird nicht abgewiesen; (c) Marke `M8KCFG1` im Kernelabbild | mittel: erste Kerneländerung; Gegenmittel: Text oben fertig, Kernel-Modulbau im Gast wie Plan 47 |
| K6.2 **erledigt** (§2.3) | `mutoscpa`: Formatbyte, linearer Weg | K3, K6.0 | (a) `build.py --check`, Segmentwaechter; (b) Format 0 unveraendert: Arbeitstests ueber CP/A wie `c4_2` ohne Fehlschlag, Laufzeit +-5 %; (c) Format 1: `blktest`-Lauf liest Bloecke 0..1439 einer `wega_ds80_9x512`-Diskette, alle gleich `n*512` des DiskTool-Abbilds | mittel: Assembler an festen Adressen; Gegenmittel: Rechenweg oben, Waechter |
| K6.3 **erledigt** (unten) | Ende-zu-Ende Datenplatte (`/mnt`, Einheit 3, Format 1): `create --blocks 1440`, im Gast `mount`, Dateien schreiben bis `no space`, `umount`; Host liest mit DiskTool `get` und vergleicht | K6.1, K6.2 | alle Dateien byteweise gleich; Diskette ganz gefuellt; `icheck`/`df` melden keine Fehler; **volle Diskette** ist Pflicht | mittel: Fehler zeigen sich erst bei hohen Blocknummern |
| K6.4 **erledigt** (unten) | Werkzeuge pruefen (`mkfs` im Gast mit 1440 Bloecken, `icheck`, `dcheck`, `ncheck`, `df`) und -- falls noetig -- Tabellen vergroessern (V7-Text kommentiert, nach Plan 49 B4) | K6.3 | gleiche Gastlaeufe wie K6.3 auf frischer Diskette mit Geisterdateien (Verzeichnisbaum) | gering bis mittel (Annahme §1.8) |
| K6.5 **erledigt** (§7) | Wurzel auf Format 1: Wurzel mit `create --blocks 1200`, Swap `swplo 1200`, `nswap 240`, Kernelgrenze 1440; Bootdiskette | K6.1..K6.4 | Boot ueber CP/A bis `login:`, Arbeitstests ohne Fehlschlag, `ps`/`pstat`/`lp` | hoch: Swap ueber Format-Grenze; Gegenmittel: erst Datenplatte (K6.3) vollstaendig, Wurzel zuletzt |
| K6.6 **erledigt** (§2.4) | `M8KBOOT`/`M8KCFG`: Formatwahl, Schutz durch `M8KCFG1` | K1, K2, K6.1 | Format 1 mit Bestandskernel -> Meldung, `A>`; mit neuem Kernel -> bootet; Format 0 mit beiden Kerneln bootet | gering (Muster aus K1/K2) |

**K6.3 erledigt** (2026-12-08; `mutos-plus/doc/cpa.md` §10.5, `tests/test_plus_cpa_k63.py`).  Kein Datenfehler, keine Aenderung an Kernel oder `mutoscpa`.  `df` meldet bei voller Diskette `bad free count, b=1` vor der 0 (V7-Verhalten).
Schon mitgemessen fuer K6.4: `mkfs /dev/rrk3 1440`, `icheck`, `dcheck`, `ncheck`, `df` ohne Tabellenaenderung.  
**K6.4 erledigt** (2026-12-08; `mutos-plus/doc/cpa.md` §12, `tests/test_plus_cpa_k64.py`): `icheck -s`, alle Inodes, `mkfs` mit Protodatei, `clri`, `fsck` auf Format 1 abgenommen; **keine Werkzeugaenderung** (keine Grenze wird auf 1440 Bloecken mit 456 Inodes gebraucht).
Grenzen (§12.3): `ncheck` 1102 Verzeichnisse, `dcheck` Linkzahl 255, `mkfs`-Protodatei 127 Bloecke je Datei.  Vorschlag, falls je gebraucht: `HSIZE` bzw. den Zaehlertyp auf `mutos-plus` vergroessern (nicht auf `main`).

## 4. Reihenfolge und Arbeitsteilung

K1 -> K2 -> K3 (mit Formatbyte) -> K4 -> K5 (Tabelle in genau diesem Layout) -> K6.1 -> K6.2 -> K6.3 -> K6.4 -> K6.6 -> K6.5.
Je ein Sonnet-Agent, ein Schritt, danach Abnahme.  **Opus nur, wenn K6.2 oder K6.5 nach zwei Anlaeufen nicht abgenommen sind** (die zwei Schritte mit festen Adressen bzw. dem Swapbereich).

## 5. Offene Punkte

1. Format 0 hat heute zwei Rechenwege (26 x 128 mit 494 nutzbaren Bloecken, 8 x 512 mit 632) bei **einer** Kernelgrenze 608; das bleibt so (Standard).
2. Swap auf Format 1: eigene Einheit statt hinter der Wurzel waere einfacher (`swapdev` != `rootdev`); in K6.5 zu entscheiden, wenn die Grenze Probleme macht.
3. Version 2 der Tabelle mit 32-Bit-Blockzahl erst fuer Plan 51 (GIDE).

## 6. Quellenstand (Vorgabe des Projektinhabers 2026-12-07)

**Fuer Arbeiten an und mit Kernel und Userspace-Programmen immer auch die Quellen auf `main` ansehen** (`git diff HEAD...main`, `git show main:<pfad>`): dort laeuft die Rekonstruktion weiter.

Stand 2026-12-07 (*gemessen* mit `git diff <merge-base 93dd02a> main`): `main` ist 112 Commits voraus.  Geaendert sind unter `userspace/` nur `as`, `c1`, `c2`, `cc`, `cpp`, `libc_alt`
(dazu `tools/kernel/{gast_lauf.sh,gesamtbau.py,xcc_installieren.py}`).  `mutos-plus/kernel/c`, `mutos-plus/kernel/h`, `mutos-plus/kernel/conf`, `mkfs`, `icheck`, `dcheck`, `ncheck`, `df` sind seit dem letzten Merge unveraendert.
Vor K5/K6 `main` nach `mutos-plus` mergen und diesen Vergleich wiederholen.

Fuer K6.1 beachten (*gelesen*): Der `mutos-plus`-Kernel wird aus `mutos-plus/kernel/asm` (`Makefile`, `mk1`) zusammen mit `mutos-plus/kernel/c`, `mutos-plus/kernel/conf`, `mutos-plus/kernel/h` gebaut (`mutos-plus/doc/gastbau.md`).
`rk.o` entsteht mit `-Dusrseg=usegm`; die Regeln nennen nur `param.h` als Abhaengigkeit -- `m8kc.h` muss dort und in der Dateiliste des Gastbaus ergaenzt werden.

## 7. K6.5: Aufteilung der Format-1-Wurzel (Entscheidung des Projektinhabers 2026-12-08)

* Format 1 (1440 Bloecke): **Dateisystem 1026 Bloecke (57 Zylinder), Swap ab Block 1026 mit 414 Bloecken (23 Zylinder)**.  Ersetzt die Werte 1200/240 in §3 Zeile K6.5.
* Format 0 unveraendert (`swplo` 250, `nswap` 244).  **Ein Kernel** fuer beide Faelle: er waehlt beim Start nach dem Format der Wurzeleinheit aus der Tabelle.
* **Zu beachten:** Die Kennung `M8KCFG1` traegt auch der Kernel K6.2c, der den Swap fest bei 250 fuehrt -- mit einer Format-1-Wurzel ueberschriebe er das Dateisystem.  `M8KBOOT` braucht deshalb fuer eine Wurzel != Format 0 ein
  eigenes Merkmal, das nur der K6.5-Kernel traegt.

**K6.5 erledigt** (`mutos-plus/doc/cpa.md` §13, `mutos-plus/doc/abweichungen.md` K6.5, `tests/test_plus_cpa_k65.py`).  Umsetzung: `swapcfg()` in `mutos-plus/kernel/c/rk.c`, gerufen aus `startup()` (`machdep.c`) vor `mfree(swapmap, nswap, 1)`;
Marke `M8KCFG2`; `M8KBOOT` ersetzt die Ziffer der gesuchten Marke, wenn Einheit 2 nicht Format 0 hat; Wurzeldiskette mit `tools/disks/bau_wurzel_wega.py`.
Offener Punkt 2 aus §5 ist damit entschieden: Swap bleibt hinter der Wurzel auf derselben Einheit.

