"""c2x flag P (W10am): the node-level pass xqpass() of userspace/c2/c2x_cpp/c23.c against the host model uspace.c2_cpp_s, without the guest.
The real C text of the pass is cut out of c23.c, compiled with gcc against a stub node list (tests/c2x_cpp_harness.c) and run over the
shipped-c2 text of cpp and cpy (userspace/c2/work/gegen/cpp/{cpp,cpy}.s, not committed; the test skips without them).  Result must equal the
model's output except for R110 (one `jr` of cotoken that the model makes a `jp`: the layout of c2x decides that, not this pass)."""
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(__file__)
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
import test_c2x_ed as E   # noqa: E402  (node encoding helpers of the ed test)

C2DIR = E.C2DIR
GEGEN = os.path.join(C2DIR, "work", "gegen", "cpp")
FILES = ("cpp.s", "cpy.s")

pytestmark = pytest.mark.skipif(shutil.which("gcc") is None or not all(os.path.isfile(os.path.join(GEGEN, f)) for f in FILES),
                                reason="gcc or work/gegen/cpp/{cpp,cpy}.s missing")


def test_xqpass_equals_model_without_r110(tmp_path):
    import pipeline as P
    import uspace as U
    src = open(os.path.join(C2DIR, "c2x_cpp", "c23.c"), encoding="latin-1").read()
    (tmp_path / "xcpp_body.c").write_text(src[src.index("#ifdef C2X_CPP\n"):], encoding="latin-1")
    shutil.copy(os.path.join(C2DIR, "c2.h"), tmp_path / "c2.h")
    shutil.copy(os.path.join(ROOT, "tests", "c2x_cpp_harness.c"), tmp_path / "harness.c")
    subprocess.run(["gcc", "-std=gnu89", "-w", "-I", str(tmp_path), "-o", str(tmp_path / "harness"), str(tmp_path / "harness.c")], check=True)
    c, opt = E._optab()
    ndiff = 0
    for f in FILES:
        s = open(os.path.join(GEGEN, f), encoding="latin-1").read()
        gen, _ = U.c2_emu_s(s, P.c2_aus("cpp"), False, False, False, False, False)    # general rules only (what c2x without the group produces)
        mod, cnt = U.c2_cpp_s(gen)
        nodes = [E._enc(x, c, opt) for x in gen.split("\n")[:-1]]
        inp = "".join("%d %d %d %s\n" % (o, sb, lb, "-" if cd is None else cd) for o, sb, lb, cd in nodes)
        r = subprocess.run([str(tmp_path / "harness")], input=inp.encode("latin-1"), capture_output=True, check=True)
        out = [E._dec(int(o), int(sb), int(lb), None if cd == "-" else cd, c, opt)
               for o, sb, lb, cd in (x.split(" ", 3) for x in r.stdout.decode("latin-1").split("\n")[:-1])]
        ref = mod.rstrip("\n").split("\n")
        assert len(out) == len(ref), (f, len(out), len(ref))
        for a, b in zip(out, ref):
            if a != b:
                assert a.startswith("jr\tL") and b == "jp" + a[2:], (f, a, b)   # R110
                ndiff += 1
    assert ndiff == 1
