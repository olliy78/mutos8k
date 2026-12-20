# mutos8000/mutos_io/udos - Programme der UDOS-Ladediskette, rekonstruiert

Originalprogramme der MUTOS-Ladediskette (Plan 48 C1.2/C1.3), die **vor** `mutos_io` laufen (Skript `MUTOS`).  Je Programm: kommentierte Quelle
`src/<name>.mac` (M80, nur ASCII, Kommentare Englisch), Bauergebnis `<name>.bin` (eingecheckt, = die UDOS-Datei), Karte `<name>.karte`
(Ausgangsstand fuer `z80_disasm2.py --format mac`, danach nur Nachweis).  Befund: `doc/mutos_io/udos_lader.md`.

| Programm | Bau | Inhalt |
|----------|-----|--------|
| `load16` | `build.py` | Lader: Kernel `mutos_1216` aus einer UDOS-Datei in den EM256 (C1.2, `udos_lader.md` §1) |
| `ifsspr`, `piopr` | `build.py` | Druckertreiber (C1.3) |

```sh
python3 -I mutos8000/mutos_io/udos/build.py            # baut load16.bin, ifsspr.bin, piopr.bin
python3 -I mutos8000/mutos_io/udos/build.py --check    # Quelle -> M80/LINKMT -> Bytes == eingecheckte .bin; 77 ohne Werkzeugkette
```

Waechter: `tests/test_udos_drucker.py` (Druckertreiber), `tests/test_udos_lader.py` (`--check`; `load16.bin` == Datei `LOAD16` der Originaldiskette; Gastlauf der Ladefolge, Skip ohne Emulator).
Messskripte: `mutos8000/versuche/dbg/load16_*.dbg`.
