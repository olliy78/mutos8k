#!/usr/bin/env python3
"""The 4 MB RAM board of the EM1024 (em1024mmu/doc/ram4m.md): two 2M x 8 SRAMs on one small board in the sockets of U302 and U303.  Stdlib only.

  ram4m.py schreiben     write the schematic em1024mmu/kicad/ram4m/ from em1024mmu/schaltung/ram4m.json
  ram4m.py pruefen       circuit against the main board (nets and places of the sockets and of TP301/TP302) and against the data sheet pinout,
                         schematic files up to date, pads of ram4m.kicad_pcb = circuit; exit 1 with a list of the differences

ram4m.json is the circuit.  Net names are those of the main board.  Which address or data line sits on which pin of its kind does not matter
for a RAM; the assignment was chosen for short tracks and differs between the two RAMs.  RA17 is the wire behind JP301 (position 1-2 = MA18).
"""
import json
import math
import pathlib
import re
import sys
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import netzliste  # noqa: E402

EM = pathlib.Path(__file__).resolve().parents[2] / "em1024mmu"
DATEN, ZIEL, LAGE = EM / "schaltung" / "ram4m.json", EM / "kicad" / "ram4m", EM / "kicad" / "layout170" / "anordnung.json"
ADR = {f"MA{i}" for i in range(1, 18)} | {"RA17", "MA19", "PD3", "PD4"}
# LY62W20488ML, TSOP2-44 (data sheet Rev. 1.1, p. 2)
RAM = dict(enumerate("A4 A3 A2 A1 A0 /CE NC NC DQ0 DQ1 VCC GND DQ2 DQ3 NC A20 /WE A19 A18 A17 A16 A15 A14 A13 A12 A11 A10 A9 NC NC DQ4 DQ5 VCC GND "
                     "DQ6 DQ7 NC NC A8 CE2 /OE A7 A6 A5".split(), 1))
FEST = {"/WE": "NWEM", "/OE": "NOEM", "VCC": "+5V", "CE2": "+5V", "GND": "GND"}
# plug -> (part of the main board, pins)
STECKER = {"X1": ("U303", range(1, 33)), "X2": ("U302", range(13, 23)), "X3": ("TP301", (1,)), "X4": ("TP302", (1,))}
G = 2.54


def lade():
    return json.loads(DATEN.read_text(encoding="ascii"))


def baum(text):
    """Minimal S-expression reader."""
    stapel = [[]]
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)', text):
        if m[2] == "(":
            stapel.append([])
        elif m[2] == ")":
            x = stapel.pop()
            stapel[-1].append(x)
        else:
            stapel[-1].append(m[1] if m[3] is None else m[3])
    return stapel[0][0]


def unter(x, name):
    return [y for y in x if isinstance(y, list) and y and y[0] == name]


# ---------------------------------------------------------------- checks
def schaltung_pruefen(d):
    """Differences between the circuit of the RAM board and the main board / the data sheet."""
    b, fehler, teile = netzliste.bau(), [], d["parts"]
    lage = json.loads(LAGE.read_text())
    lage = lage["parts"]
    ox, oy = d["origin"]
    for x, (ref, pins) in STECKER.items():
        p = teile[x]
        want = {str(k): b.parts[ref].nets[str(k)] for k in pins}
        fehler += [f"{x}.{k}: {p['nets'].get(k)}, main board {ref}.{k}: {want.get(k)}" for k in sorted(set(want) | set(p["nets"]))
                   if p["nets"].get(k) != want.get(k)]
        ort = lage[ref]
        if math.dist((p["at"][0] + ox, p["at"][1] + oy), ort[:2]) > 0.02 or p["turn"] != 0:
            fehler.append(f"{x}: stands at {p['at']} + {d['origin']}, {ref} at {ort}")
    for ref, daten, ce in (("U1", range(8), "NCEL"), ("U2", range(8, 16), "NCEH")):
        n = {int(k): v for k, v in teile[ref]["nets"].items()}
        fehler += [f"{ref}.{k} {RAM[k]}: {n.get(k)}" for k in RAM if n.get(k) != {**FEST, "/CE": ce, "NC": None}.get(RAM[k], n.get(k) or "open")]
        for art, soll in (("A", ADR), ("DQ", {f"BD{i}" for i in daten})):
            ist = [n.get(k) for k, nm in RAM.items() if re.fullmatch(art + r"\d+", nm)]
            if sorted(map(str, ist)) != sorted(soll):
                fehler.append(f"{ref}: {art} pins carry {sorted(set(map(str, ist)) ^ set(soll))}")
    for ref, net in (("R1", "PD3"), ("R2", "PD4")):
        if set(teile[ref]["nets"].values()) != {net, "GND"}:
            fehler.append(f"{ref}: not a pull-down of {net}")
    return fehler


def platine_pruefen(d, pfad=None):
    """Pads of the routed board against the circuit: nets, places."""
    fehler, da = [], {}
    for f in unter(baum((pfad or ZIEL / "ram4m.kicad_pcb").read_text(encoding="utf-8")), "footprint"):
        ref = next(p[2] for p in unter(f, "property") if p[1] == "Reference")
        ort = [float(v) for v in unter(f, "at")[0][1:]] + [0.0]
        da[ref] = (ort, f[1], {p[1]: unter(p, "net")[0][-1] for p in unter(f, "pad") if unter(p, "net")})
    for ref, p in d["parts"].items():
        if ref not in da:
            fehler.append(f"{ref} missing on the board")
            continue
        ort, fp, nets = da.pop(ref)
        if nets != p["nets"]:
            fehler.append(f"{ref}: pads {sorted(set(nets.items()) ^ set(p['nets'].items()))[:6]}")
        if math.dist(ort[:2], p["at"]) > 0.01 or (ort[2] - p["turn"]) % 360 or fp != p["footprint"]:
            fehler.append(f"{ref}: {fp} at {ort}, circuit: {p['footprint']} at {p['at']}, {p['turn']}")
    return fehler + [f"{r} only on the board" for r in da]


# ---------------------------------------------------------------- schematic: every pin carries the name of its net
def uid(*k):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "em1024-ram4m/" + "/".join(map(str, k))))


def seiten(ref, p):
    """[(pin, name)] left and right"""
    if ref in ("U1", "U2"):
        def rang(k):
            n = RAM[k]
            return ("A", "/", "C", "V", "G", "D", "N").index(n[0]), int(re.sub(r"\D", "", n) or 0)
        o = sorted(RAM, key=rang)
        li = [k for k in o if RAM[k][0] in "A/C"]
        return [(str(k), RAM[k]) for k in li], [(str(k), RAM[k]) for k in o if k not in li]
    ks = sorted(p["nets"], key=int)
    if len(ks) == 2:
        return [(ks[0], "")], [(ks[1], "")]
    h = [k for k in ks if int(k) < 17]
    return [(k, k) for k in h], [(k, k) for k in reversed(ks) if k not in h]


PLATZ = {"X1": (9, 10), "X2": (9, 32), "X3": (9, 43), "X4": (9, 47), "U1": (33, 10), "U2": (57, 10), "R1": (33, 43), "R2": (33, 47), "C1": (57, 43), "C2": (57, 47)}


def blatt(d):
    def eff(just="", size=1.27, weg=False):
        return f"(effects (font (size {size} {size})){f' (justify {just})' if just else ''}{' (hide yes)' if weg else ''})"
    f = lambda v: f"{v:.4f}".rstrip("0").rstrip(".") if "." in f"{v:.4f}" else str(v)      # noqa: E731
    lib, teile = [], []
    for ref, p in d["parts"].items():
        li, re_ = seiten(ref, p)
        name, w, h = f"S_{ref}", 5 if len(li) > 1 or len(p["nets"]) == 1 else 2, max(len(li), len(re_))
        pins = []
        for reihe, s in ((li, -1), (re_, 1)):
            for i, (k, nm) in enumerate(reihe):
                pins.append(f'(pin passive line (at {f(s * (w + 1) * G)} {f(-i * G)} {0 if s < 0 else 180}) (length {G}) (name "{nm or "~"}" {eff()}) (number "{k}" {eff()}))')
        lib.append(f'(symbol "ram4m:{name}" (exclude_from_sim no) (in_bom yes) (on_board yes) (property "Reference" "{ref[0]}" (at 0 {f(2 * G)} 0) {eff()}) '
                   f'(property "Value" "{p["value"]}" (at 0 0 0) {eff()}) (symbol "{name}_0_1" (rectangle (start {f(-w * G)} {f(G)}) (end {f(w * G)} {f(-h * G)}) '
                   f'(stroke (width 0.2) (type default)) (fill (type background)))) (symbol "{name}_1_1" ' + "\n ".join(pins) + "))")
        x, y = (v * G for v in PLATZ[ref])
        teile.append(f'(symbol (lib_id "ram4m:{name}") (at {f(x)} {f(y)} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{uid(ref)}") '
                     f'(property "Reference" "{ref}" (at {f(x)} {f(y - 2 * G)} 0) {eff()}) (property "Value" "{p["value"]}" (at {f(x)} {f(y + (h + .8) * G)} 0) {eff()}) '
                     f'(property "Footprint" "{p["footprint"]}" (at {f(x)} {f(y)} 0) {eff(weg=True)}) '
                     f'(instances (project "ram4m" (path "/{uid("blatt")}" (reference "{ref}") (unit 1)))))')
        for reihe, s in ((li, -1), (re_, 1)):
            for i, (k, _) in enumerate(reihe):
                px, py, n = x + s * (w + 1) * G, y + i * G, p["nets"].get(k)
                if n is None:
                    teile.append(f'(no_connect (at {f(px)} {f(py)}) (uuid "{uid(ref, k, "nc")}"))')
                else:
                    teile.append(f'(global_label "{n}" (shape passive) (at {f(px)} {f(py)} {180 if s < 0 else 0}) {eff("right" if s < 0 else "left")} (uuid "{uid(ref, k)}"))')
    text = ("4 MB RAM board of the EM1024: sits on the sockets of U302 and U303 (X1, X2), X3 and X4 go to TP301 and TP302.\\n"
            "GAL MAPCTL of the version voll4m, JP301 on 1-2.  R1, R2: MA20 and MA21 are L outside mapped cycles.  See doc/ram4m.md")
    return (f'(kicad_sch (version 20250114) (generator "ram4m") (generator_version "9.0") (uuid "{uid("blatt")}") (paper "A3")\n'
            f'(title_block (title "EM1024/MMU: 4 MB RAM board") (date "2026-12-25") (rev "1"))\n(lib_symbols\n' + "\n".join(lib) + ")\n" + "\n".join(teile)
            + f'\n(text "{text}" (exclude_from_sim no) (at 20 145 0) {eff("left")} (uuid "{uid("text")}"))\n(sheet_instances (path "/" (page "1")))\n(embedded_fonts no))\n')


def dateien(d):
    return {"ram4m.kicad_sch": blatt(d),
            "fp-lib-table": '(fp_lib_table (version 7)\n  (lib (name "em1024")(type "KiCad")(uri "${KIPRJMOD}/../em1024.pretty")(options "")(descr ""))\n)\n'}


def pruefen():
    d = lade()
    fehler = schaltung_pruefen(d) + platine_pruefen(d)
    fehler += [f"{n} not up to date (ram4m.py schreiben)" for n, t in dateien(d).items()
               if not (ZIEL / n).is_file() or (ZIEL / n).read_text(encoding="ascii") != t]
    return fehler


def main():
    if sys.argv[1:] == ["schreiben"]:
        ZIEL.mkdir(parents=True, exist_ok=True)
        for n, t in dateien(lade()).items():
            (ZIEL / n).write_text(t, encoding="ascii")
        return 0
    if sys.argv[1:] == ["pruefen"]:
        fehler = pruefen()
        print("\n".join(fehler) or "4 MB RAM board: circuit, schematic and board agree")
        return bool(fehler)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
