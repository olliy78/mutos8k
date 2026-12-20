"""Host c2 (W7w, tools/userspace/hostc2.py): the reconstructed c2 as a native i386 program must give the bytes of the shipped c2 on c1 output.
Sample of the pairs <prog>/<MOD>.s0 -> .s of the committed corpus tests/data/hostc2/korpus.tar.gz (guest measurements, packed with
`hostc2.py korpus --sichern`); the test skips only without gcc -m32.  Reference: doc/werkzeugkette/hostc2.md."""
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))


def _gcc32():
    try:
        r = subprocess.run(["gcc", "-m32", "-x", "c", "-c", "-", "-o", "/dev/null"], input=b"int x;", capture_output=True)
        return r.returncode == 0
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not _gcc32(), reason="gcc -m32 missing")



@pytest.fixture(scope="module")
def H():
    import hostc2
    os.makedirs(hostc2.HOST, exist_ok=True)
    global GEGEN
    with hostc2.sperre():           # another test run in the same worktree builds in the same folder
        GEGEN = hostc2.korpus()
        yield hostc2


def _stichprobe(H):
    p = [(a, b) for a, b in H.paare() if os.path.relpath(a, GEGEN)[:-3] not in H.BEKANNT]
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
        pytest.skip("as_misc.s0 missing in the corpus")
    H.bauen("c2xas")
    fl = "-xmkwWs76andgoquv"
    assert H.lauf("c2xas", a, str(tmp_path / "n.s"), [fl])[0] == 0
    assert H.lauf("c2xas", a, str(tmp_path / "d.s"), [fl + "D"])[0] == 0
    n = open(tmp_path / "n.s", encoding="latin-1").read().split("\n")
    d = open(tmp_path / "d.s", encoding="latin-1").read().split("\n")
    assert len(n) - len(d) == 1
    assert [x for x in n if x not in d] == ["and\tr3,#%FFFF"]


def _funktionen(pfad):
    """{function: normalised instruction list} of a c2 output (c2fnvgl.aus_s)"""
    import c2fnvgl
    namen = re.findall(r"^~~(\w+):", open(pfad, encoding="latin-1").read(), re.M)
    return {n: c2fnvgl.aus_s(pfad, n) for n in namen}


def test_c2xas_D_trifft_nur_mkpair_yylex_cpool_und_stimmt_mit_dem_original(H, tmp_path):
    # W7w, 13th step: letter D now also holds the rules for yylex (as_lex) and cpool (as_dir); every other function of the three modules stays as
    # without D, and the three functions agree with the original (c2fnvgl count 0)
    import c2fnvgl
    if not os.path.isfile(c2fnvgl.LST):
        pytest.skip("as.lst missing")
    H.bauen("c2xas")
    fl = "-xmkwWs76andgoquv"
    for mod, fn in (("as_lex", "yylex"), ("as_dir", "cpool"), ("as_misc", "mkpair")):
        a = os.path.join(GEGEN, "as", mod + ".s0")
        if not os.path.isfile(a):
            pytest.skip(mod + ".s0 missing in the corpus")
        assert H.lauf("c2xas", a, str(tmp_path / "n.s"), [fl])[0] == 0
        assert H.lauf("c2xas", a, str(tmp_path / "d.s"), [fl + "D"])[0] == 0
        n, d = _funktionen(str(tmp_path / "n.s")), _funktionen(str(tmp_path / "d.s"))
        assert [k for k in n if n[k] != d[k]] == [fn], mod
        assert c2fnvgl.vergleich(str(tmp_path / "d.s"), fn) == 0, fn


def test_c2fnvgl_zaehlt_abweichende_zeilen(tmp_path):
    import c2fnvgl
    o = c2fnvgl.aus_lst(*c2fnvgl.BEREICH["inlist"]) if os.path.isfile(c2fnvgl.LST) else None
    if o is None:
        pytest.skip("as.lst missing")
    assert o[0].startswith("CALL") and len(o) > 15
    assert c2fnvgl.norm("jr\tne\tL165") == c2fnvgl.norm("JP NZ,L149A")


def test_korpus_vollstaendig_und_nur_bekannte_abweichungen(H):
    # the whole corpus: 71 pairs; the plain host c2 differs from the guest c2 only in the known pair (cpp/cpy)
    assert len(H.paare()) == 71
    g, vs = H.vergleich(None)
    assert g == 71 - len(H.BEKANNT) and sorted(n for n, _ in vs) == sorted(H.BEKANNT)     # plan 66: 2 known for the original c2, 1 for plus
