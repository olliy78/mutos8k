#!/usr/bin/env python3
"""Production data of the EM1024/MMU board: Gerber (RS-274X, X2 attributes) and Excellon drill files, exported and checked.

  fertigung.py export [--ziel DIR]     export with kicad-cli (or the KiCad flatpak) into DIR/gerber, check, pack DIR/em1024mmu_gerber.zip
  fertigung.py pruefen DIR             check an existing directory

The check reads the exported files only and compares them with the circuit (netzliste.py), not with the board file:
every pin of every part is there with the right net on both copper layers, has a plated hole in the middle of its pad,
an opening in both solder masks and enough copper around the hole; board size; no copper too near to the edge.
Exit 77 without KiCad."""
import argparse
import collections
import pathlib
import re
import shutil
import subprocess
import sys
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import netzliste  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLATINE = ROOT / "em1024mmu" / "kicad" / "layout170" / "em1024_versorgung.kicad_pcb"
ZIEL = ROOT / "out" / "em1024mmu_fertigung"
LAGEN = "F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts"
GROESSE = (215.0, 170.0)
RING, BOHRUNG, RAND = 0.13, 0.3, 0.3               # mm: annular ring, smallest drill, copper to edge
NUR_PLATINE = {"W401": "+5V", "W402": "GND", "W403": "GND"}


def kicad_cli():
    if shutil.which("kicad-cli"):
        return ["kicad-cli"]
    if shutil.which("flatpak") and not subprocess.run(["flatpak", "info", "org.kicad.KiCad"], capture_output=True).returncode:
        return ["flatpak", "run", "--command=kicad-cli", "--filesystem=host", "org.kicad.KiCad"]
    return None


def exportiere(ziel):
    cli, g = kicad_cli(), ziel / "gerber"
    shutil.rmtree(g, ignore_errors=True)
    g.mkdir(parents=True)
    for args in (["gerbers", "-o", f"{g}/", "-l", LAGEN, "--subtract-soldermask"],
                 ["drill", "-o", f"{g}/", "--format", "excellon", "--excellon-units", "mm", "--excellon-separate-th"]):
        subprocess.run([*cli, "pcb", "export", *args, str(PLATINE)], check=True, capture_output=True, timeout=300)
    return g


def lies_gerber(path):
    """(flashes [(x, y, smallest pad size, ref, pin, net)], [(x, y, half width)] of all points of lines and areas)"""
    blende, groesse, attr, objekte, punkte, x, y = {}, 0.0, {}, [], [], 0.0, 0.0
    text = path.read_text(encoding="utf-8")
    assert "%MOMM*%" in text and "%FSLAX46Y46*%" in text, f"{path.name}: unexpected format"
    for m in re.finditer(r"%([^%]*)%|([^%*]+)\*", text):
        if m[1] is not None:
            for wort in m[1].strip().split("*"):
                if a := re.match(r"ADD(\d+)(\w+),([\d.X\-]+)", wort):
                    zahlen = [float(z) for z in a[3].split("X")]
                    if a[2] == "C":
                        d = zahlen[0]
                    elif a[2] in "RO":
                        d = min(zahlen[:2])
                    elif a[2] == "RoundRect":       # radius and the centres of the four corners
                        r, xs, ys = zahlen[0], zahlen[1:9:2], zahlen[2:9:2]
                        d = min(max(xs) - min(xs), max(ys) - min(ys)) + 2 * r
                    else:
                        d = 0.0
                    blende[a[1]] = d
                elif wort.startswith("TO."):
                    k, *w = wort[3:].split(",")
                    attr[k] = [re.sub(r"\\u([0-9A-Fa-f]{4})", lambda u: chr(int(u[1], 16)), v) for v in w]
                elif wort.startswith("TD"):
                    if wort == "TD":
                        attr.clear()
                    else:
                        attr.pop(wort[2:].lstrip("."), None)
            continue
        wort = m[2].strip()
        if a := re.fullmatch(r"(?:G54)?D([1-9]\d+)", wort):
            groesse = blende[a[1]]
        elif a := re.fullmatch(r"(?:G0?1)?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I-?\d+)?(?:J-?\d+)?D0?([123])", wort):
            x, y = int(a[1]) / 1e6 if a[1] else x, int(a[2]) / 1e6 if a[2] else y
            if a[3] == "3":
                p = attr.get("P", ["", ""])
                objekte.append((x, y, groesse, p[0], p[1], attr.get("N", [""])[0]))
            punkte.append((x, y, groesse / 2))
    return objekte, punkte


def lies_bohrung(path):
    """[(x, y, diameter)]"""
    werkzeug, d, out = {}, None, []
    for zeile in path.read_text().splitlines():
        if m := re.fullmatch(r"T(\d+)C([\d.]+)", zeile):
            werkzeug[m[1]] = float(m[2])
        elif m := re.fullmatch(r"T(\d+)", zeile):
            d = werkzeug.get(m[1])
        elif m := re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)", zeile):
            out.append((float(m[1]), float(m[2]), d))
        elif zeile.startswith("X"):
            raise SystemExit(f"{path.name}: slot or unknown line {zeile}")
    return out


def pruefe(g):
    """(list of errors, summary)"""
    def datei(muster):
        d = list(g.glob(muster))
        if len(d) != 1:
            raise SystemExit(f"{g}: {len(d)} files {muster}")
        return d[0]

    fehler = []
    pth, npth = lies_bohrung(datei("*-PTH.drl")), lies_bohrung(datei("*-NPTH.drl"))
    raster = {}                                    # the drill file has 3 decimals, the Gerber files 6: match within 2 um
    for x, y, _ in pth:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                raster.setdefault((round(x * 500) + dx, round(y * 500) + dy), (x, y))

    def ort(x, y):
        return raster.get((round(x * 500), round(y * 500)), (round(x, 3), round(y, 3)))

    loch = {(x, y): d for x, y, d in pth}
    if len(loch) != len(pth):
        fehler.append(f"{len(pth) - len(loch)} plated holes drilled twice")
    fehler += [f"drill {d} mm at {o} too small" for o, d in loch.items() if d < BOHRUNG]
    parts = netzliste.bau().parts
    soll = {(ref, str(pin)): net for ref, p in parts.items() for pin, net in p.nets.items()}
    loetseite = {ref for ref, p in parts.items() if p.typ.fp.startswith("Jumper:SolderJumper")}    # flat pads, solder side only
    ist_rest = collections.Counter()
    for lage in ("F_Cu", "B_Cu"):
        objekte, punkte = lies_gerber(datei(f"*-{lage}.g?l"))
        maske = {ort(x, y): s for x, y, s, *_ in lies_gerber(datei(f"*-{lage[0]}_Mask.g?s"))[0]}
        gesehen = {}
        for x, y, s, ref, pin, net in objekte:
            o = ort(x, y)
            if ref in loetseite:
                if lage != "B_Cu" or o in loch:
                    fehler.append(f"{lage}: solder bridge pad {ref}.{pin} on the wrong side or drilled")
            elif o not in loch:
                fehler.append(f"{lage}: pad {ref}.{pin} at {o} without a hole")
            elif (s - loch[o]) / 2 < RING - 1e-6:
                fehler.append(f"{lage}: ring {(s - loch[o]) / 2:.3f} mm at {o} {ref}.{pin}")
            if ref:
                if o not in maske or maske[o] < s - 1e-6:
                    fehler.append(f"{lage}: solder mask closed at {ref}.{pin}")
                if gesehen.setdefault((ref, pin), net) != net:
                    fehler.append(f"{lage}: {ref}.{pin} with two nets")
        for o in set(loch) - {ort(x, y) for x, y, *_ in objekte}:
            fehler.append(f"{lage}: hole at {o} without copper")
        for (ref, pin), net in soll.items():
            if (ref, pin) not in gesehen and ref in loetseite and lage == "F_Cu":
                continue
            if (ref, pin) not in gesehen:
                fehler.append(f"{lage}: {ref}.{pin} missing")
            elif net and netzliste.plain(gesehen[ref, pin]) != netzliste.plain(net):
                fehler.append(f"{lage}: {ref}.{pin} has net {gesehen[ref, pin]}, circuit {net}")
        for (ref, pin), net in gesehen.items():
            if (ref, pin) not in soll and NUR_PLATINE.get(ref) != net:
                ist_rest[f"{ref}.{pin}"] += 1
        for x, y, r in punkte:
            if min(x, GROESSE[0] - x, -y, GROESSE[1] + y) - r < RAND:
                fehler.append(f"{lage}: copper at {ort(x, y)} too near to the edge")
    if ist_rest:
        fehler.append(f"pads unknown to the circuit: {', '.join(sorted(ist_rest))}")
    rand = lies_gerber(datei("*-Edge_Cuts.gm1"))[1]
    masse = tuple(round(max(p[i] for p in rand) - min(p[i] for p in rand), 3) for i in (0, 1))
    if masse != GROESSE:
        fehler.append(f"board size {masse}")
    flach = sum(ref in loetseite for ref, _ in soll)
    return fehler, (f"{len(soll) - flach} pins on both layers, {flach} pads on the solder side only, {len(pth)} plated and {len(npth)} plain holes, "
                    f"drills {', '.join(f'{d:g}' for d in sorted({*loch.values(), *(d for *_, d in npth)}))} mm, board {masse[0]:g} x {masse[1]:g} mm")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("befehl", choices=("export", "pruefen"))
    ap.add_argument("verzeichnis", nargs="?", type=pathlib.Path)
    ap.add_argument("--ziel", type=pathlib.Path, default=ZIEL)
    a = ap.parse_args()
    if a.befehl == "export":
        if not kicad_cli():
            print("fertigung.py: KiCad missing", file=sys.stderr)
            return 77
        g = exportiere(a.ziel.resolve())
    else:
        g = a.verzeichnis or a.ziel / "gerber"
    fehler, text = pruefe(g)
    print(text)
    for f in fehler[:40]:
        print("  " + f)
    print(f"{len(fehler)} errors")
    if a.befehl == "export" and not fehler:
        z = a.ziel / "em1024mmu_gerber.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
            for d in sorted(g.iterdir()):
                f.write(d, d.name)
        print(z)
    return bool(fehler)


if __name__ == "__main__":
    sys.exit(main())
