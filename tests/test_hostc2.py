"""Host c2 (W7w, tools/userspace/hostc2.py): the reconstructed c2 as a native i386 program must give the bytes of the shipped c2 on c1 output.
Sample of the pairs userspace/c2/work/gegen/<prog>/<MOD>.s0 -> .s (not committed; the test skips without them or without gcc -m32)."""
import os
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
GEGEN = os.path.join(ROOT, "userspace", "c2", "work", "gegen")


def _gcc32():
    try:
        r = subprocess.run(["gcc", "-m32", "-x", "c", "-c", "-", "-o", "/dev/null"], input=b"int x;", capture_output=True)
        return r.returncode == 0
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not _gcc32() or not os.path.isfile(os.path.join(GEGEN, "as", "as_lex.s0")), reason="gcc -m32 or work/gegen missing")

# the two pairs that differ in the shipped-c2 comparison (doc/userspace/wk_w7w_hostc2.md: stale heap content / unexplained)
BEKANNT = {"sh/fault", "cpp/cpy"}


@pytest.fixture(scope="module")
def H():
    import hostc2
    os.makedirs(hostc2.HOST, exist_ok=True)
    return hostc2


def _stichprobe(H):
    p = [(a, b) for a, b in H.paare() if os.path.relpath(a, GEGEN)[:-3] not in BEKANNT]
    return p[::6]


def test_standard_gegen_ausgeliefertes_c2(H, tmp_path):
    H.bauen(None)
    n = 0
    for a, b in _stichprobe(H):
        rc, _ = H.lauf(None, a, str(tmp_path / "o.s"))
        assert rc == 0 and open(tmp_path / "o.s", "rb").read() == open(b, "rb").read(), a
        n += 1
    assert n >= 5


def test_c2x_ohne_buchstaben_gleich_standard(H, tmp_path):
    for v in ("c2x", "c2xas"):
        H.bauen(v)
        for a, _ in _stichprobe(H):
            H.lauf(None, a, str(tmp_path / "p.s"))
            rc, _ = H.lauf(v, a, str(tmp_path / "x.s"))
            assert rc == 0 and open(tmp_path / "p.s", "rb").read() == open(tmp_path / "x.s", "rb").read(), (v, a)


def test_c2x_mit_buchstaben_as_lex(H, tmp_path):
    # the guest c2x output (as_lex.sn, letters of `as`) is reproduced by the host c2x
    H.bauen("c2x")
    a = os.path.join(GEGEN, "as", "as_lex.s0")
    rc, _ = H.lauf("c2x", a, str(tmp_path / "x.s"), ["-xmkwWs76andgoquv"])
    assert rc == 0 and open(tmp_path / "x.s", "rb").read() == open(os.path.join(GEGEN, "as", "as_lex.sn"), "rb").read()


def test_c2xas_D_entfernt_nur_das_and_in_mkpair(H, tmp_path):
    # W7w, eleventh step: letter D of c2xas drops `and r3,#%FFFF` behind `xor r2,r2` before `ldl ...,rr2` (mkpair); nothing else changes
    a = os.path.join(GEGEN, "as", "as_misc.s0")
    if not os.path.isfile(a):
        pytest.skip("as_misc.s0 missing (one guest run of fnvergleich.py snip as DIR --noopt)")
    H.bauen("c2xas")
    fl = "-xmkwWs76andgoquv"
    assert H.lauf("c2xas", a, str(tmp_path / "n.s"), [fl])[0] == 0
    assert H.lauf("c2xas", a, str(tmp_path / "d.s"), [fl + "D"])[0] == 0
    n = open(tmp_path / "n.s", encoding="latin-1").read().split("\n")
    d = open(tmp_path / "d.s", encoding="latin-1").read().split("\n")
    assert len(n) - len(d) == 1
    assert [x for x in n if x not in d] == ["and\tr3,#%FFFF"]


def test_c2fnvgl_zaehlt_abweichende_zeilen(tmp_path):
    import c2fnvgl
    o = c2fnvgl.aus_lst(*c2fnvgl.BEREICH["inlist"]) if os.path.isfile(c2fnvgl.LST) else None
    if o is None:
        pytest.skip("as.lst missing")
    assert o[0].startswith("CALL") and len(o) > 15
    assert c2fnvgl.norm("jr\tne\tL165") == c2fnvgl.norm("JP NZ,L149A")
