"""c2x flag K (W10ap): the node-level pass xkpass() of userspace/c2/c2x_k/c25.c against the host model tools/kernel/c2_modell.py (K1-K6), without the guest.
The real C text of the pass is cut out of c25.c, compiled with gcc against a stub node list (tests/c2x_k_harness.c) and run, unit by unit as c2 does,
over the shipped-c2 text of the seven kernel modules with rules (tests/data/kernel_c2s/<m>O.s, `cc -O -S` of kernel/c/<m>.c in the guest).
Result must equal the model's output text exactly, and the rule counts must be those of doc/plan/43_c_nachbau.md section 15 (17 sites by the table: K1 6, K2 2, K3 5, K4 1, K5 2, K6 1; the "19" in that section is a miscount)."""
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(__file__)
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "kernel"))
sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
import test_c2x_ed as E   # noqa: E402  (node encoding helpers of the ed test)
import c2_modell as M     # noqa: E402

DATA = os.path.join(HERE, "data", "kernel_c2s")
MODULE = list(M.MODULE)

pytestmark = pytest.mark.skipif(shutil.which("gcc") is None or not all(os.path.isfile(os.path.join(DATA, m + "O.s")) for m in MODULE),
                                reason="gcc or tests/data/kernel_c2s/<m>O.s missing")


def _harness(tmp_path):
    src = open(os.path.join(E.C2DIR, "c2x_k", "c25.c"), encoding="latin-1").read()
    (tmp_path / "xk_body.c").write_text(src[src.index("#ifdef C2X_K\n"):], encoding="latin-1")
    shutil.copy(os.path.join(E.C2DIR, "c2.h"), tmp_path / "c2.h")
    shutil.copy(os.path.join(ROOT, "tests", "c2x_k_harness.c"), tmp_path / "harness.c")
    subprocess.run(["gcc", "-std=gnu89", "-w", "-I", str(tmp_path), "-o", str(tmp_path / "harness"), str(tmp_path / "harness.c")], check=True)
    return str(tmp_path / "harness")


def _lauf(h, s, c, opt):
    lines = s.split("\n")
    nodes = [E._enc(x, c, opt) for x in lines[:-1]]
    inp = "".join("%d %d %d %s\n" % (o, sb, lb, "-" if cd is None else cd) for o, sb, lb, cd in nodes)
    r = subprocess.run([h], input=inp.encode("latin-1"), capture_output=True, check=True)
    out = [E._dec(int(o), int(sb), int(lb), None if cd == "-" else cd, c, opt)
           for o, sb, lb, cd in (x.split(" ", 3) for x in r.stdout.decode("latin-1").split("\n")[:-1])]
    return "\n".join(out) + "\n"


def test_xkpass_equals_model(tmp_path):
    h = _harness(tmp_path)
    c, opt = E._optab()
    alle = {}
    for m in MODULE:
        s = open(os.path.join(DATA, m + "O.s"), encoding="latin-1").read()
        mod, cnt = M.anwenden(s, M.MODULE[m])
        ist = _lauf(h, s, c, opt)
        assert ist == mod, m
        alle.update(cnt)
    # every rule of the model has its sites and the total is the documented one
    assert all(v > 0 for n in alle.values() for v in n.values())
    assert sum(v for n in alle.values() for v in n.values()) == 17


def test_other_functions_untouched(tmp_path):
    """with the twelve function names renamed the pass changes nothing: it is bound to those functions"""
    h = _harness(tmp_path)
    c, opt = E._optab()
    for m in MODULE:
        s = open(os.path.join(DATA, m + "O.s"), encoding="latin-1").read()
        t = s
        for f in M.RULES:
            t = t.replace("~~%s:" % f[:8], "~~zz%s:" % f[:5])
        assert _lauf(h, t, c, opt) == t
