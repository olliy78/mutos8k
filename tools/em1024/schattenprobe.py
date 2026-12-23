#!/usr/bin/env python3
"""Error injection for the shadow run (emulator, doc/design/53 §9): does it notice a spoiled board?

  schattenprobe.py [--anzahl N] [--saat S]

For every spoiled netlist the generated model is compiled and linked in front of the model library into the three
shadow test programs of the emulator build (test_em*.cpp with the net model alongside); a failing or crashing
program counts as noticed.  The emulator must have built them (tools/dev.sh build).  Exit 77 without it."""
import argparse
import pathlib
import random
import shlex
import subprocess
import sys
import tempfile

HIER = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HIER), str(HIER.parent)]
import cpp  # noqa: E402
import emu  # noqa: E402
import gleich  # noqa: E402
import netzliste  # noqa: E402

PROGRAMME = ("em16", "mapper", "em")


def link_zeilen(build):
    out = {}
    for p in PROGRAMME:
        name = f"k1520_test_em_netz_schatten_{p}"
        datei = build / "tests" / "unit" / "CMakeFiles" / f"{name}.dir" / "link.txt"
        if not datei.is_file():
            return None
        out[name] = shlex.split(datei.read_text())
    return out


def probiere(board, ziel, build, zeilen):
    """None = not noticed, else the program that noticed."""
    e = pathlib.Path(emu.emulator())
    cpp.schreibe(ziel, cpp.erzeuge(board))
    obj = ziel / "gen.o"
    subprocess.run(["g++", "-std=c++17", "-O1", "-I", str(e / "core" / "cards" / "em_netz"), "-I", str(e), "-c",
                    str(ziel / "em1024_netz.gen.cpp"), "-o", str(obj)], check=True, timeout=600)
    for name, zeile in zeilen.items():
        befehl = list(zeile)
        befehl[befehl.index("-o") + 1] = str(ziel / name)
        erste_lib = next(i for i, a in enumerate(befehl) if a.endswith(".a"))
        befehl.insert(erste_lib, str(obj))
        subprocess.run(befehl, check=True, cwd=build / "tests" / "unit", timeout=600)
        try:
            r = subprocess.run([str(ziel / name)], capture_output=True, timeout=300)
        except subprocess.TimeoutExpired:
            return f"{name}: timeout"
        if r.returncode:
            return name
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--anzahl", type=int, default=40)
    ap.add_argument("--saat", type=int, default=1)
    a = ap.parse_args()
    build = None if emu.fehlt() else pathlib.Path(emu.emulator()) / "build"
    zeilen = build and link_zeilen(build)
    if not zeilen:
        print("schattenprobe.py: shadow test programs of the emulator not built", file=sys.stderr)
        return emu.SKIP
    rnd = random.Random(a.saat)
    bemerkt = 0
    with tempfile.TemporaryDirectory(prefix="emschatten-") as tmp:
        for k in range(a.anzahl):
            board = netzliste.bau()
            was = gleich.verderbe(board, rnd)
            ziel = pathlib.Path(tmp) / f"f{k}"
            ziel.mkdir()
            try:
                wer = probiere(board, ziel, build, zeilen)
            except netzliste.Error as e:
                wer = f"generator: {e}"
            bemerkt += wer is not None
            print(f"{'noticed    ' if wer else 'NOT noticed'} {was}" + (f"  ({wer})" if wer else ""), flush=True)
    print(f"{bemerkt} of {a.anzahl} noticed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
