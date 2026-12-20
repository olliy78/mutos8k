# 2. Voraussetzungen

## 2.1 Die Maschine

Du brauchst entweder

* eine **A5120.16** mit der Erweiterungsplatine **EM256** (U8001 = Z8001, 192 KB Hauptspeicher fuer MUTOS) und
  **drei** Diskettenlaufwerken K5601 (26x128 MFM, einseitig, 77 Spuren), oder
* den Emulator **k1520emu** (Nachbarprojekt `~/projects/a5120emu`, Umgebungsvariable `K1520EMU`) mit dem Debugger
  `k1520dbg`.  Aufruf wie ihn `w9c.py` benutzt: `--rw --em em256 --laufwerke K5601,K5601,K5601 BOOT.hfe -x SKRIPT`.
  `--rw` nur auf **Kopien** der Disketten, nie auf Dateien unter `disks/`.

Alle Messungen dieses Buchs stammen aus dem Emulator.  Auf echter Hardware ist der Weg *abgeleitet*, nicht gemessen.
Das gilt auch fuer das Beschaffen der Disketten: `w9c.py` liefert HFE-Abbilder; wie daraus echte Disketten werden, ist
nicht dokumentiert (Kapitel 8.4).

Zum Host-Teil: Python 3 (Aufruf stets `python3 -I`), das Projekt `mutos8k` und der Emulator als Nachbarordner
(`tools/emu.py` findet ihn; `k1520emu: tools/dev.sh tool k1520disktool`).

## 2.2 Die drei Laufwerke und ihre festen Rollen (gemessen, W9c2a)

| Laufwerk | Gast | Rolle |
|---|---|---|
| A | `/dev/rk0` | **`/usr`** -- die Originaldiskette `usr`; **wechselt** im Lauf (Quell-, Werkzeug- und Variantendisketten) |
| B | `/dev/rk1` | die **Arbeitsdiskette** auf **`/tmp`**: Quellen, Skripte, Zwischendateien, Ergebnis `o/NAME` |
| C | `/dev/rk2` | die Originaldiskette `root` als Wurzel |

Warum diese Rollen:

* **C ist fest.** Der Kernel hat `rootdev = swapdev = 0402` einkompiliert: die Wurzel (und der Swap) liegt auf `rk2`.
  Mit drei Laufwerken ist das also Laufwerk C.
* **B ist `/tmp`.** `cc` hat den Pfad seiner Zwischendateien fest einkompiliert (`mutos8000/userspace/cc/cc.c`:
  `tmp0 = copy("/tmp/ctm0XXXXXX")`), ohne Schalter oder Umgebungsvariable.  Die Wurzel hat nur **40 KB frei**
  und waere sofort voll.  Also haengt die Arbeitsdiskette selbst auf `/tmp`.
* **A ist `/usr`** und wird getauscht: `usr` hat nur 4 KB frei und wird nie beschrieben; die Quellen kommen auf
  Disketten, die man zeitweise in A steckt (4.2).

Ein viertes Laufwerk gibt es in der K5122-Konfiguration des Emulators, der Satz ist aber **bewusst fuer drei**
gebaut (Entscheidung des Eigentuemers, W9c2a); W9c1 hatte mit vier Laufwerken 15 Disketten, der Preis des dritten
Laufwerks ist gut das Doppelte an Disketten.

## 2.3 Die Ladediskette

Die UDOS-Ladediskette `a5120_mutos8000_boot_udos_k5601.hfe` ("MUTOS BOOT") traegt den Kernel `mutos_1216` und das
Programm `mutos_io`.  Sie steckt nur **beim Laden** in A und wird dort entnommen (4.1).  Der Ladevorgang verlangt:

* beim Start **nur die Ladediskette in A, sonst kein Laufwerk bestueckt** (sonst `DISK INITIALIZATION ERROR C6` bzw.
  `I/O ERROR C2 ON UNIT 00`, `doc/plan/39_mutos8000.md` A2).  Die Disketten fuer B und C kommen erst bei der Bedienmaske.
* Die Ladediskette ist **kein Teil des Bauens**: im Bau wird sie nie beschrieben.  Erst in Phase 7 wird sie (als Kopie!)
  geaendert.

## 2.4 Weitere Originaldisketten

| Datei (`mutos8000/disks/gebaut` bzw. `k1520emu: disks/a5120_16_MUTOS`) | Rolle im Buch |
|---|---|
| `a5120_mutos8000_boot_udos_k5601.hfe` | Ladediskette (UDOS + Kernel) |
| `a5120_mutos8000_root_mfm.hfe` | `root`, Laufwerk C |
| `a5120_mutos8000_usr_mfm.hfe` | `usr`, Laufwerk A |
| `a5120_mutos8000_cmd_mfm.hfe` | `cmd`: `dd echo wc cmp ar ...`, Quelle der Originale zum Vergleich, Lieferant fuer `dd/echo/wc` (4.5) |
| `bin` (`adb mt tar`) | nur als Vergleichsoriginal der drei Programme (6.2) |

`usr` und `root` werden in jedem Boot gebraucht.  Die Originale bleiben unveraendert; arbeite mit **Kopien** oder
schreibgeschuetzt.  (*Annahme*: V7 schreibt beim Lesen Zugriffszeiten in die Inodes zurueck, auch ohne dass du etwas
speicherst.  Die Berichte benutzen immer Kopien und stellen fest "`/usr` wurde nicht beschrieben" nur fuer den Inhalt.)

## 2.5 Was du vorab bereithaben musst

* Den Diskettensatz von Kapitel 3 (einmal erzeugt, 74 Abbilder, *abgeleitet*, 8.1).
* Fuer den Emulator-Weg: Zeit.  Der ganze Satz kostet 8,4 Stunden Gastzeit; mit sechs parallelen Boots dauerte der
  Volllauf auf 16 Kernen Wand 87 Minuten (7).
* Fuer den Handbetrieb: Geduld mit Diskettenwechseln.  Jede Stufe eines Stufenprogramms braucht zwei Wechsel (4.2).
