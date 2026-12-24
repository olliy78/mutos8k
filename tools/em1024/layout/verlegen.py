#!/usr/bin/env python3
"""The way from a placement to the finished board.  Run with a python that has the pcbnew module of KiCad 10, numpy, scipy and Pillow.

  verlegen.py platine PLACEMENT.json FPDIR DIR NAME [--paesse N] [--grenze S]
        board, router, session, gaps                        -> DIR/NAME-r.kicad_pcb
  verlegen.py versorgung BOARD DIR NAME [--netze]
        wide supply tracks, +5 V mesh, wire bridges, stitched ground planes, silkscreen -> DIR/NAME-v.kicad_pcb
        --netze: first put the nets of the circuit on pads without a net and connect them
  verlegen.py pruefen BOARD
        rule check, nets against the circuit, voltage drop and capacitor paths

Programs from the environment: KICAD_CLI (default kicad-cli), FREEROUTING (command line of Freerouting 2.x, e.g. a script that starts it
without network).  Every step writes a file of its own, so any step can be repeated alone.
"""
import argparse
import collections
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys

HIER = pathlib.Path(__file__).resolve().parent
KICAD = shlex.split(os.environ.get("KICAD_CLI", "kicad-cli"))
ROUTER = shlex.split(os.environ.get("FREEROUTING", "freerouting-cli"))


def schritt(name, *args, limit=300, ok=(0,)):
    r = subprocess.run([sys.executable, str(HIER / name), *map(str, args)], capture_output=True, text=True, timeout=limit)
    lines = [z for z in (r.stdout + r.stderr).splitlines() if "assert" not in z and "Adding duplicate image handler" not in z]
    print(f"-- {name}", *lines, sep="\n   ", flush=True)
    if r.returncode not in ok:
        sys.exit(f"{name} failed ({r.returncode})")
    return r.returncode


def regeln(pcb, pro):
    """The rule check reads the net classes from the project file next to the board."""
    if pathlib.Path(pro) != pcb.with_suffix(".kicad_pro"):
        shutil.copy(pro, pcb.with_suffix(".kicad_pro"))


def drc(pcb):
    out = pcb.with_suffix(".drc.json")
    subprocess.run([*KICAD, "pcb", "drc", "--format", "json", "-o", str(out), str(pcb)], check=True, capture_output=True, timeout=300)
    d = json.loads(out.read_text())
    kinds = collections.Counter(v["type"] for v in d["violations"] if not v["type"].startswith(("silk", "lib_")))
    print(f"-- rule check {pcb.name}: {len(d['unconnected_items'])} open, {dict(kinds)}", flush=True)
    return out, kinds, len(d["unconnected_items"])


def platine(a):
    d, n = pathlib.Path(a.dir), a.name
    d.mkdir(parents=True, exist_ok=True)
    raw, dsn, ses = d / f"{n}.kicad_pcb", d / f"{n}.dsn", d / f"{n}.ses"
    schritt("../leiterplatte.py", a.placement, a.fpdir, raw)
    import pcbnew
    b = pcbnew.LoadBoard(str(raw))                      # the router must not know the planes: it would take ground as connected everywhere
    for z in [z for z in b.Zones() if not z.GetIsRuleArea()]:
        b.Delete(z)
    if not pcbnew.ExportSpecctraDSN(b, str(dsn)):
        sys.exit("DSN export failed")
    with open(d / f"{n}.log", "w") as log:
        subprocess.run([*ROUTER, "-de", str(dsn), "-do", str(ses), f"--router.autorouter.max_passes={a.paesse}", "--router.optimizer.enabled=false"],
                       stdout=log, stderr=subprocess.STDOUT, timeout=a.grenze)
    schritt("einlesen.py", raw, ses, d / f"{n}-s.kicad_pcb")
    schritt("luecken.py", d / f"{n}-s.kicad_pcb", d / f"{n}-r.kicad_pcb")
    regeln(d / f"{n}-r.kicad_pcb", raw.with_suffix(".kicad_pro"))
    drc(d / f"{n}-r.kicad_pcb")


def versorgung(a):
    d, n, src = pathlib.Path(a.dir), a.name, pathlib.Path(a.board)
    d.mkdir(parents=True, exist_ok=True)
    pro = src.with_suffix(".kicad_pro")

    def f(k):
        p = d / f"{n}-{k}.kicad_pcb"
        regeln(p, pro)                                  # before the step: pcbnew takes the net classes from it
        return p
    if a.netze:
        schritt("abgleich.py", src, "--setzen", f("0a"))
        schritt("luecken.py", f("0a"), f("0b"))
        src = f("0b")
    schritt("breiten.py", src, f(1))
    schritt("gitter.py", f(1), f(2), 8)
    schritt("draht.py", f(2), f("3a"))
    schritt("luecken.py", f("3a"), f(3), "--signale")   # the signals cut for a pad
    schritt("naehen.py", f(3), f("v"), "pitch=10", "area=8")
    regeln(f("v"), pro)
    out, kinds, _ = drc(f("v"))
    if kinds["via_dangling"] or kinds["track_dangling"]:
        schritt("sauber.py", f("v"), out)
        regeln(f("v"), pro)
    schritt("druck.py", f("v"), f("v"))
    pruefe(f("v"))


def pruefe(pcb):
    _, kinds, open_ = drc(pcb)
    bad = schritt("abgleich.py", pcb, ok=(0, 1))
    schritt("messen.py", pcb)
    return int(bool(bad or open_ or any(k != "starved_thermal" for k in kinds)))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    q = s.add_parser("platine")
    for x in ("placement", "fpdir", "dir", "name"):
        q.add_argument(x)
    q.add_argument("--paesse", type=int, default=60)
    q.add_argument("--grenze", type=int, default=7000, help="seconds for the router; when they are over its result is lost")
    q = s.add_parser("versorgung")
    for x in ("board", "dir", "name"):
        q.add_argument(x)
    q.add_argument("--netze", action="store_true")
    s.add_parser("pruefen").add_argument("board")
    a = p.parse_args()
    return pruefe(pathlib.Path(a.board)) if a.cmd == "pruefen" else {"platine": platine, "versorgung": versorgung}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
