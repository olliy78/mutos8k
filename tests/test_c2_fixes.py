"""Plan 53 B1a: the c2 error fixes F1, F2, F6 (doc/system/bekannte_fehler.md).  The fixes are IN the sources;
-DC2_UNFIXED_F1/_F2/_F6 (c2.h) bring back the old text of one place each, for the tests only.
Every error is shown on the build WITHOUT the fix (`roh`: C2_UNFIXED_Fn) and absent with the fix.  The tests
`*_ohne_behebung_*` are xfail(strict): they assert the CORRECT behaviour on the unfixed build and must fail -- if one turns green the error has gone
by another way.  Host only (gcc -m32), no guest run.  Reference: doc/plus/abweichungen.md (B1a), doc/werkzeugkette/hostc2.md."""
import os
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
KOPF = os.path.join(ROOT, "tests", "data", "hostc2", "f2_kopf.s0")


def _gcc32():
    try:
        r = subprocess.run(["gcc", "-m32", "-x", "c", "-c", "-", "-o", "/dev/null"], input=b"int x;", capture_output=True)
        return r.returncode == 0
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not _gcc32(), reason="gcc -m32 missing")

OHNE = pytest.mark.xfail(strict=True, reason="error present without the fix")


@pytest.fixture(scope="module")
def H():
    import hostc2
    with hostc2.sperre():           # another test run in the same worktree builds in the same folder
        hostc2.korpus()
        yield hostc2


def _sonde(H, variante, roh, *args):
    H.bauen(variante, roh)
    return subprocess.run([H.sonde(variante, roh)] + list(args), capture_output=True, timeout=60).returncode


# ---- F1: opsetup() walks one word behind ophash -------------------------------------------------------------------------------------------

def test_f1_erzwungene_kollision_mit_behebung(H):
    # slots 1..78 full: the walk must wrap to ophash[0]
    assert _sonde(H, None, False, "x") == 2


@OHNE
def test_f1_ohne_behebung_erzwungene_kollision(H):
    assert _sonde(H, None, ("F1",), "x") == 2     # shipped: 1 = the word behind the table was written, ophash[0] not


def test_f1_echte_tabelle_ldir_geht_verloren_ohne_behebung(H):
    # measured: with the real optab the shipped opsetup() stores ONE entry (`ldir`, found with the probe) behind the table; oplook() never finds it
    assert _sonde(H, None, True) == 1
    assert _sonde(H, None, False) == 0


# ---- F2: reads through null pointers ------------------------------------------------------------------------------------------------------

def _lauf(H, variante, roh, ein, aus):
    H.bauen(variante, roh)
    return subprocess.run([H.exe(variante, roh), ein, aus], capture_output=True, timeout=120).returncode


def test_f2_mit_behebung(H, tmp_path):
    for v in (None, "c2x"):
        assert _lauf(H, v, False, KOPF, str(tmp_path / "o.s")) == 0


@OHNE
def test_f2_ohne_behebung_kein_absturz(H, tmp_path):
    # iterate() reads rp->op of nonlab(0) for the op 0 nodes (here: the first one) -> SIGSEGV on the host (the guest reads address 0)
    assert _lauf(H, None, ("F2",), KOPF, str(tmp_path / "o.s")) == 0


def test_f2_fehler_ist_ein_absturz_ohne_behebung(H, tmp_path):
    assert _lauf(H, None, ("F2",), KOPF, str(tmp_path / "o.s")) in (139, -11)


# ---- F6: djnz decision depended on heap residue -------------------------------------------------------------------------------------------

def _sh_fault(H):
    a = os.path.join(H.korpus(), "sh", "fault.s0")
    return a, a[:-3] + ".s"


def test_f6_mit_behebung_gleich_ausgeliefertes_c2(H, tmp_path):
    # sh/fault: the shipped c2 (guest) made a djnz, the unfixed host c2 `dec ; jr ne` (known pair, hostc2.md Abw. 1); the fix gives the guest's text
    a, soll = _sh_fault(H)
    for v in (None, "c2x"):
        assert _lauf(H, v, False, a, str(tmp_path / "o.s")) == 0
        assert open(tmp_path / "o.s", "rb").read() == open(soll, "rb").read(), v


@OHNE
def test_f6_ohne_behebung_gleich_ausgeliefertes_c2(H, tmp_path):
    a, soll = _sh_fault(H)
    assert _lauf(H, None, ("F6",), a, str(tmp_path / "o.s")) == 0
    assert open(tmp_path / "o.s", "rb").read() == open(soll, "rb").read()


def test_f6_nur_diese_stelle_aendert_sich(H, tmp_path):
    # corpus (71 pairs): the fixed c2 differs from the c2 with only F6 switched off in exactly one place, sh/fault: `dec r13 ; jr ne L` -> `djnz r13,L`
    # Both without F10: that fix moves the heap, and the unfixed F6 depends on what lies there (then dd/dd goes wrong too, 2026-12-30)
    import difflib
    H.bauen(None, ("F6", "F10"))
    H.bauen(None, ("F10",))
    diffs = []
    for a, b in H.paare():
        assert _lauf(H, None, ("F6", "F10"), a, str(tmp_path / "p.s")) == 0
        assert _lauf(H, None, ("F10",), a, str(tmp_path / "f.s")) == 0
        p = open(tmp_path / "p.s", encoding="latin-1").read().splitlines()
        f = open(tmp_path / "f.s", encoding="latin-1").read().splitlines()
        if p != f:
            diffs.append((os.path.relpath(a, H.korpus()), [x for x in difflib.unified_diff(p, f, lineterm="", n=0) if x[:1] in "+-" and x[:3] not in ("+++", "---")]))
    assert [d[0] for d in diffs] == ["sh/fault.s0"]
    assert diffs[0][1] == ["-dec\tr13,#%1", "-jr\tne\tL9003", "+djnz\tr13,L9003"]


def test_behebungen_gegen_ausgeliefertes_c2_70_von_71(H, tmp_path):
    # all three fixes together: 70 of 71 corpus pairs equal the shipped c2 (without: 69); the remaining one is cpp/cpy (cause unknown, hostc2.md Abw. 2)
    for v in (None, "c2x"):
        H.bauen(v)
        schlecht = []
        for a, b in H.paare():
            assert H.lauf(v, a, str(tmp_path / "o.s"))[0] == 0
            if open(tmp_path / "o.s", "rb").read() != open(b, "rb").read():
                schlecht.append(os.path.relpath(a, H.korpus()))
        assert schlecht == ["cpp/cpy.s0"], v
