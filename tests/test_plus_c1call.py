"""Plan 71 A2: c1 of MUTOS-plus -- a function result used as factor or dividend (f(x)*3, v*f(x), f(x)%n, c *= f(), c /= f()).

Three faults, all under -DC1_NO_CALLFIX = the old behaviour (the old c1 also takes the table of mutos8000):
  c10.c  the result of a call was not moved to the odd register the integer operator wants (long %: rr4);
  c10.c  a deep operand (or a call) of a long operator went to reg instead of reg+1 while a pointer register was live;
  table  `%a,n' of *= /= %= loaded the lvalue before the right operand: a call in it clobbered the value.

Host (seconds to minutes; needs only the emulator project): c1 built with tools/userspace/hostcc.py, the program of
tests/data/c1call/gen.py compiled with and without -O and run with m8krun (RED with the old c1), the self-build fixpoint, the kernel
unchanged.  Guest (`gast`): the same program with the floating-point cases, compiled and run in the guest with both c1."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import pathlib
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
for d in ("tools/plus", "tools/kernel", "tools/userspace", "tests/data/c1call"):
    sys.path.insert(0, str(ROOT / d))
import gen          # noqa: E402
import hostcc as H  # noqa: E402

pytestmark = pytest.mark.skipif(pfade.system() != "plus", reason="c1 of MUTOS-plus")


@pytest.fixture(scope="module")
def c1(tmp_path_factory):
    """{"old": path, "new": path, "stufen": [bytes of stages 1..3], "w": Werkzeug, "lib": libc.a}"""
    try:
        w = H.Werkzeug()
    except (H.Fehlt, RuntimeError) as e:
        pytest.skip("emulator or disks missing: %s" % e)
    t = tmp_path_factory.mktemp("c1call")
    lib = H.libc_stub(w, str(t / "lib"))
    alt = t / "src_old"
    shutil.copytree(str(pfade.pfad("userspace", "c1")), str(alt))
    shutil.copy(str(ROOT / "mutos8000" / "userspace" / "c1" / "table_z8k.s"), str(alt))
    with open(str(alt / "c1.h"), "a") as f:
        f.write("#define C1_NO_CALLFIX 1\n")
    old = H.c1_bauen(w, str(t / "old"), libc=lib, quellen=str(alt))
    stufen, vor = [], None
    for n in (1, 2, 3):
        vor = H.c1_bauen(w, str(t / ("s%d" % n)), c1=vor, libc=lib)
        stufen.append(open(vor, "rb").read())
    return {"old": old, "new": vor, "stufen": stufen, "w": w, "lib": lib, "tmp": t}


def _lauf(c1, welches, opt):
    w, d = c1["w"], str(c1["tmp"] / ("p_%s%d" % (welches, opt)))
    os.makedirs(d, exist_ok=True)
    src, soll, gleit = gen.programm()
    q = c1["tmp"] / "prog" / "t.c"
    q.parent.mkdir(exist_ok=True)
    q.write_text(src)
    s = H.uebersetzen(w, str(q), d, c1=c1[welches], opt=opt)
    H.assemblieren(w, s, "t.o", d)
    shutil.copy(c1["lib"], d + "/libc.a")
    H.binden(w, ["t.o"], "t", d, libc=d + "/libc.a")
    rc, aus = w.lauf(d + "/t", [], d)
    return gen.auswerten(aus), {k: v for k, v in soll.items() if k not in gleit}


@pytest.mark.parametrize("opt", [False, True])
def test_alle_formen_richtig(c1, opt):
    ist, soll = _lauf(c1, "new", opt)
    assert ist == soll


@pytest.mark.parametrize("opt", [False, True])
def test_altes_c1_rot(c1, opt):
    ist, soll = _lauf(c1, "old", opt)
    falsch = {k for k in soll if ist.get(k) != soll[k]}
    # one of each fault: factor, dividend, remainder, *= and /= of a global, long lvalue through a pointer, table order, no call
    assert {"m1", "m3", "d1", "r1", "a6", "h7", "o12", "o15", "k18", "k23", "k26"} <= falsch, sorted(falsch)


def test_selbstbau_fixpunkt(c1):
    s1, s2, s3 = c1["stufen"]
    assert s2 == s3
    assert s1 == s2          # the sources of c1 do not contain the pattern: the old c1 builds the same new c1


def test_kernel_unveraendert(c1, tmp_path):
    import c1vergleich as V
    erg = V.vergleich(c1["old"], c1["new"], str(tmp_path), nur="kernel")
    assert [n for n, *_ in erg] == ["kernel", "kernel-em1024"]
    for name, anzahl, diff, fehler in erg:
        assert anzahl > 15 and not diff and not fehler, (name, diff, fehler)


@pytest.mark.gast
@pytest.mark.parametrize("welches", ["new", "old"])
def test_im_gast(c1, welches):
    """The program with the floating-point cases, compiled in the guest (cc and cc -O) and run there."""
    import uspace as U
    import fpanw as F
    try:
        U.pruefe()
    except U.Fehlt:
        pytest.skip("emulator or disks missing")
    kernel = os.environ.get("K1520_PLUS_KERNEL") or str(pfade.ort("disks", "gebaut", "mutos_1216.plus-p6"))
    if not os.path.isfile(kernel):
        pytest.skip("%s missing" % kernel)
    src, soll, gleit = gen.programm()
    r = F.gast(str(ROOT / "work" / "c1call" / welches), {"t.c": src},
               ["cc -DFLOAT -o /tmp/p t.c >/tmp/cc.err 2>&1", "/tmp/p >/tmp/p.out 2>&1",
                "cc -O -DFLOAT -o /tmp/o t.c >>/tmp/cc.err 2>&1", "/tmp/o >/tmp/o.out 2>&1"],
               ["cc.err", "p.out", "o.out"], kernel=kernel, c1=c1[welches], libc=c1["lib"], frist=3_000_000_000)
    assert r["p.out"] and r["o.out"], "no output (cc.err: %r)" % (r.get("cc.err"),)
    for n in ("p.out", "o.out"):
        ist = gen.auswerten(r[n].decode("latin-1"))
        if welches == "new":
            assert ist == soll, n
        else:
            falsch = {k for k in soll if ist.get(k) != soll[k]}
            assert {"m1", "d1", "r1", "o15", "k18", "k26"} <= falsch, (n, sorted(falsch))
