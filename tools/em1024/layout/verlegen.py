#!/usr/bin/env python3
"""The way from a placement to the finished board.  Run with a python that has the pcbnew module of KiCad 10, numpy, scipy and Pillow.

  verlegen.py platine PLACEMENT.json FPDIR DIR NAME [--paesse N] [--grenze S]
        board, router, session, gaps                        -> DIR/NAME-r.kicad_pcb
  verlegen.py versorgung BOARD DIR NAME [--netze]
        wide supply tracks, +5 V mesh, wire bridges, stitched ground planes, silkscreen -> DIR/NAME-v.kicad_pcb
        --netze: first put the nets of the circuit on pads without a net and connect them
  verlegen.py aendern BASE FINISHED PLACEMENT.json FPDIR DIR NAME [--zeit S] [--sperre X0,Y0,X1,Y1]...
        change the circuit of a routed board: put in new parts and nets, move the tracks in the way, build the supply again
        BASE = em1024.kicad_pcb, FINISHED = em1024_versorgung.kicad_pcb    -> DIR/NAME-b (new BASE), DIR/NAME-v (new FINISHED), DIR/NAME.json (lengths)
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
import re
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
    subprocess.run([*KICAD, "pcb", "drc", "--refill-zones", "--format", "json", "-o", str(out), str(pcb)], check=True, capture_output=True, timeout=300)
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


# settings of umlegen.py that run side by side: penalty, history, passes over loose ends
VERSUCHE = ((20, .3, 2), (30, .3, 2), (12, .3, 2), (8, .5, 2))


def aendern(a):
    """Route on BASE, not on FINISHED: there the ground vias and the widened supply leave no room.  The joints of the wire bridges go in first."""
    d, n, basis, fertig = pathlib.Path(a.dir), a.name, pathlib.Path(a.basis), pathlib.Path(a.fertig)
    d.mkdir(parents=True, exist_ok=True)

    def f(k, pro=fertig):
        p = d / f"{n}-{k}.kicad_pcb"
        regeln(p, pro.with_suffix(".kicad_pro"))
        return p
    schritt("aendern.py", "einsetzen", basis, f("0"), a.placement, a.fpdir)
    schritt("aendern.py", "bruecken", fertig, f("0"), f("1"))
    laeufe = []
    for i, (strafe, haeufung, stummel) in enumerate(VERSUCHE):
        cmd = [sys.executable, str(HIER / "umlegen.py"), str(f("1")), str(f(f"2{'abcd'[i]}")), f"--strafe={strafe}", f"--haeufung={haeufung}", f"--stummel={stummel}",
               f"--zeit={a.zeit}", *(f"--sperre={x}" for x in a.sperre)]
        laeufe.append((f(f"2{'abcd'[i]}"), subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)))
    gut = []
    for pcb, p in laeufe:
        text = p.communicate()[0]
        pcb.with_suffix(".log").write_text(text)
        e = re.search(r"^open (\d+) length (\d+) mm", text, re.M)
        print(f"-- umlegen.py {pcb.name}: {e[0] if e else 'failed'}", flush=True)
        if e:
            gut.append((int(e[1]), int(e[2]), pcb))
    if not gut or min(gut)[0]:
        sys.exit("no setting closes every connection: more --zeit, other VERSUCHE or another place for the parts")
    schritt("aendern.py", "stumpf", min(gut)[2], f("3"))
    schritt("breiten.py", f("3"), f("4"))
    schritt("gitter.py", f("4"), f("5"), 8)
    schritt("aendern.py", "massevias", fertig, f("5"), f("6"))
    schritt("naehen.py", f("6"), f("v"), "pitch=6", "area=2")
    schritt("aendern.py", "lose", f("v"), drc(f("v"))[0])
    schritt("druck.py", f("v"), f("v"))
    schritt("aendern.py", "ohnebruecken", f("0"), f("3"), f("7", basis))
    schritt("aendern.py", "stumpf", f("7", basis), f("8", basis))
    schritt("druck.py", f("8", basis), f("b", basis))
    drc(f("b", basis))
    schritt("abgleich.py", f("b", basis))
    schritt("aendern.py", "unterschied", basis, f("b", basis))
    schritt("laengen.py", f("v"), d / f"{n}.json")
    return pruefe(f("v"))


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
    q = s.add_parser("aendern")
    for x in ("basis", "fertig", "placement", "fpdir", "dir", "name"):
        q.add_argument(x)
    q.add_argument("--zeit", type=int, default=120, help="seconds for each search; more on a busy machine")
    q.add_argument("--sperre", action="append", default=[], help="rectangle in mm without new tracks")
    s.add_parser("pruefen").add_argument("board")
    a = p.parse_args()
    return pruefe(pathlib.Path(a.board)) if a.cmd == "pruefen" else {"platine": platine, "versorgung": versorgung, "aendern": aendern}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
