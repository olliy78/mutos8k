# Plan 54b: K8 -- Pruefung der Wurzeldiskette vor dem Kernelstart (`mutos-plus`)

Stand 2026-12-08.  Auftrag des Projektinhabers.  Ergaenzt Plan 54; Umsetzung **nach K6.5**.
**Erledigt 2026-12-09** (`mutos-plus/doc/cpa.md` §14, `mutos-plus/doc/gastbau.md` §12, `tests/test_plus_cpa_k8.py`).  Befund gegen die Erwartung: DISK-ROOT (8 x 512, `s_fsize` 352) besteht die Grenze 250 nicht und wird abgewiesen (§14.2).

## 1. Problem

Der Swap liegt auf der Wurzeldiskette hinter dem Dateisystem.  Liegt dort eine Diskette, deren Dateisystem in den Swap-Bereich reicht, ueberschreibt der Kernel es beim Auslagern.

## 2. Anforderungen (Projektinhaber)

1. Vor dem Start des Kernels pruefen, dass im Wurzellaufwerk eine Wurzeldiskette mit Platz fuer den Swap liegt (erkennbar an der Groesse des Dateisystems).
2. Hinweis ausgeben: die Diskette darf im Betrieb nicht ersetzt werden, sonst zerstoeren Auslagerungsdaten das Dateisystem.
3. Die Wurzeldiskette darf in das Laufwerk gelegt werden, in dem beim Start die CP/A-Bootdiskette mit `M8KBOOT.COM` liegt: erst alles laden (Kernel, `mutoscpa`), dann zum Wechsel auffordern, dann den Kernel starten.

## 3. Entwurf

* **Ort:** `mutoscpa`, nach der Bedienmaske (`r`) bzw. vor dem Autostart, bevor der U8001 freigegeben wird.  `M8KBOOT` kann es nicht: die endgueltige Diskette liegt erst nach dem Wechsel im Laufwerk.
* **Pruefung:** Block 1 der Wurzeleinheit (2) ueber den vorhandenen Plattenweg mit dem Format der Einheit lesen (Formaterkennung wie beim Superblock-Lesen).  Superblock, grossendig:
  `s_isize` (Wort, Offset 0), `s_fsize` (Langwort, Offset 2).  Gueltig, wenn lesbar, plausibel (`2 <= s_isize < s_fsize`, `s_nfree <= 50`) und **`s_fsize <= swplo`** (Format 0: 250, Format 1: 1026).
* **Ungueltig:** Meldung mit Grund (nicht lesbar / kein Dateisystem / Dateisystem reicht in den Swap), Aufforderung "Wurzeldiskette einlegen, dann Taste", erneut pruefen.  Kein Weiter ohne gueltige Diskette; kein Rueckweg nach CP/A (BDOS ist ueberschrieben) -- abbrechen heisst Ausschalten/Reset.
* **Gleiches Laufwerk wie die Bootdiskette:** braucht keinen Sonderfall.  Mit Maske wechselt man wie heute vor `r`; bei Autostart schlaegt die Pruefung auf der CP/A-Diskette fehl und fordert zum Wechsel auf.
* **Hinweis** (englisch, nach bestandener Pruefung, vor dem Start): "Do not remove the root disk while MUTOS runs: swapping would destroy the file system of another disk."  Auch bei Autostart (ohne Tastendruck).
* **Platz:** Code und Texte in Segment 9000H (vor K6.5 386 B frei; Stand dann pruefen).  Abbildlaenge darf nur 24 B wachsen.

## 4. Abnahme (Gast)

Richtige Wurzel (Format 0 und 1) -> Hinweis und Boot bis `login:`; Wurzel mit zu grossem Dateisystem, Datendiskette ohne Dateisystem, CP/A-Diskette, leeres Laufwerk -> Meldung, U8001 bleibt im Reset, Abbild byteweise unveraendert,
nach Wechsel zur richtigen Diskette Boot; Autostart mit Bootdiskette im Wurzellaufwerk -> Aufforderung, Wechsel, Boot.  Die vorhandenen Tests bleiben bestehen.

## 5. Grenzen und offene Fragen

1. Die Pruefung sagt nur "der Swap zerstoert hier nichts", nicht "das ist eine Wurzel": eine Datendiskette mit kleinem Dateisystem besteht sie, MUTOS findet dann kein `/etc/init`.
2. Ein Wechsel im Betrieb bleibt ungeschuetzt (nur der Hinweis).
3. `swplo` ist je Format fest angenommen; ein per `mutos_patch.py` geaenderter Kernel waere nicht erfasst.

## 6. Zweite Sicherung im Plus-Kernel (Entscheidung des Projektinhabers 2026-12-08: ja)

* Unter `-DPLUSCFG`: beim Einlesen des Superblocks der Wurzel (`iinit`) gilt `s_fsize > swplo` (bei `swapdev == rootdev`) -> `panic` mit eigener Meldung, bevor irgendetwas ausgelagert oder geschrieben wird.
  `swplo` ist dabei der zur Laufzeit gewaehlte Wert (K6.5); Reihenfolge der `swplo--`-Korrektur in `main.c` beachten (Grenzfall `s_fsize == swplo` ist erlaubt).
* Greift auch ueber UDOS und bei geaendertem `swplo`.  Ohne Schalter bleibt der Kernel bytegleich.
* Abnahme: Wurzel mit `s_fsize = swplo` bootet, mit `swplo + 1` -> `panic`, Diskette byteweise unveraendert (Mitschnitt: kein Schreibzugriff).  Test mit abgeschalteter Lader-Pruefung (Debugger oder UDOS-Weg).
