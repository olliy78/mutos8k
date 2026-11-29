"""c2x flag E (W10al2): the node-level pass xedpass() of userspace/c2/c20.c against the host model uspace.c2_ed_s, without the guest.
The real C text of the pass is cut out of c20.c, compiled with gcc against a stub node list (tests/c2x_ed_harness.c) and run over the
shipped-c2 text of ed (userspace/c2/work/gegen/ed/ed.s, not committed; the test skips without it).  Result must equal the model's
output except for R90 (the loop of main(): done by x4cnt in codemove, not by this pass)."""
import os
import re
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
C2DIR = os.path.join(ROOT, "userspace", "c2")
ED_S = os.path.join(C2DIR, "work", "gegen", "ed", "ed.s")

pytestmark = pytest.mark.skipif(shutil.which("gcc") is None or not os.path.isfile(ED_S), reason="gcc or work/gegen/ed/ed.s missing")


def _optab():
    h = open(os.path.join(C2DIR, "c2.h"), encoding="latin-1").read()
    c = {m.group(1): int(m.group(2), 0) for m in re.finditer(r"^#define\s+(\w+)\s+(0x[0-9A-Fa-f]+|\d+)", h, re.M)}
    src = open(os.path.join(C2DIR, "c20.c"), encoding="latin-1").read()
    tab = src[src.index("struct optab optab[]"):src.index("char\trevbr")]
    opt = {}
    for m in re.finditer(r'"([^"]*)",\s*(\w+)(?:\s*\|\s*(\w+)<<8)?', tab):
        opt[m.group(1).replace("\\t", "\t")] = (c[m.group(2)] if not m.group(2).isdigit() else int(m.group(2)), c[m.group(3)] if m.group(3) else 0)
    return c, opt


def _enc(line, c, opt):
    if line == "" or line[0] in "~!":
        return (0, 0, 0, line)
    if line.endswith(":") and "\t" not in line:
        return (c["LABEL"], 0, int(line[1:-1]), None) if re.match(r"L\d+:$", line) else (c["DLABEL"], 0, 0, line[:-1])
    mn, _, rest = line.partition("\t")
    if mn in ("jr", "jp"):
        parts = rest.split("\t")
        op, sub = opt[mn + "\t" + parts[0]] if len(parts) == 2 else opt[mn]
        tgt = parts[-1]
        return (op, sub, int(tgt[1:]), None) if re.match(r"L\d+$", tgt) else (op, sub, 0, tgt)
    base, sub = mn, 0
    if mn not in opt and len(mn) > 2 and mn[-1] in "bl" and mn[:-1] in opt:
        base, sub = mn[:-1], c["BYTE"] if mn[-1] == "b" else c["LONG"]
    if base not in opt:
        return (0, 0, 0, line)
    op, s0 = opt[base]
    return (op, s0 + sub, 0, rest if rest else None)


def _dec(op, sub, lab, code, c, opt):
    if op == 0:
        return code or ""
    if op == c["LABEL"]:
        return "L%d:" % lab
    if op == c["DLABEL"]:
        return code + ":"
    if op in (c["CBRS"], c["CBR"], c["JBR"], c["JMP"]):
        return [k for k, v in opt.items() if v == (op, sub)][0] + "\t" + (code if code is not None else "L%d" % lab)
    suffix = {c["BYTE"]: "b", c["LONG"]: "l"}.get(sub, "")
    s = 0 if suffix else sub
    mn = next(k for k, v in opt.items() if v == (op, s))
    return mn + suffix + ("\t" + code if code is not None else "")


def test_xedpass_equals_model_without_r90(tmp_path):
    import c2gegen as G
    import pipeline as P
    import uspace as U
    import xcc
    src = open(os.path.join(C2DIR, "c20.c"), encoding="latin-1").read()
    a = src.index("/* c2x flag E (W10al2)")
    a = src.rindex("#ifdef C2X_ED\n", 0, a)
    b = src.index("\n#endif\n", a) + len("\n#endif\n")
    (tmp_path / "xed_body.c").write_text(src[a:b], encoding="latin-1")
    for f in ("c2.h",):
        shutil.copy(os.path.join(C2DIR, f), tmp_path / f)
    shutil.copy(os.path.join(ROOT, "tests", "c2x_ed_harness.c"), tmp_path / "harness.c")
    subprocess.run(["gcc", "-std=gnu89", "-w", "-I", str(tmp_path), "-o", str(tmp_path / "harness"), str(tmp_path / "harness.c")], check=True)
    c, opt = _optab()
    s = open(ED_S, encoding="latin-1").read()
    alle = set(U.c2_emu_s("", (), False)[1])
    akt = G.regelsatz("ed", tuple(xcc.REGELN), ("R3", "R33", "R39"))
    off = (alle - akt) | (set(P.c2_aus("ed")) & {"R5T"})
    gen, _ = U.c2_emu_s(s, off, False, False)          # general rules only (what c2x without the group produces)
    mod, cnt = U.c2_emu_s(s, off, False, True)         # + R80-R91
    lines = gen.split("\n")
    nodes = [_enc(x, c, opt) for x in lines[:-1]]
    inp = "".join("%d %d %d %s\n" % (o, sb, lb, "-" if cd is None else cd) for o, sb, lb, cd in nodes)
    r = subprocess.run([str(tmp_path / "harness")], input=inp.encode("latin-1"), capture_output=True, check=True)
    out = [_dec(int(o), int(sb), int(lb), None if cd == "-" else cd, c, opt) for o, sb, lb, cd in (x.split(" ", 3) for x in r.stdout.decode("latin-1").split("\n")[:-1])]
    # R90 rewrites the loop of main() (lines 141-179, the model moves the loop test to the top; one line fewer): compare in front of and behind it
    ref = mod.rstrip("\n").split("\n")
    assert out[:140] == ref[:140]
    assert out[180:] == ref[179:]
    assert cnt["R80"] == 12 and cnt["R91"] == 1
