"""Plan 64 U2: the expected output of the guest test kfq (tests/kregress/soll/plus/fp.txt, made by tools/plus/fptest.py from the model), and the
check that the GUEST assembler turns kernel/plus/fpemu.s into the same code as the host assembler used by tests/test_plus_fpemu.py."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import shutil
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import emu  # noqa: E402
import fptest  # noqa: E402

SOLL = PROJECT_ROOT / "tests" / "kregress" / "soll" / "plus" / "fp.txt"


def test_soll_ist_vom_modell():
    """the checked-in expected output is exactly what the model computes (stage 2 = the kernel without arithmetic)"""
    assert SOLL.read_text() == "\n".join(fptest.zeilen(3)) + "\n"


def test_soll_deckt_die_klassen_ab():
    z = [x.split() for x in SOLL.read_text().splitlines() if x[:2] in ("c ", "r ")]
    st = {}
    for t in z:
        st[t[2]] = st.get(t[2], 0) + 1
    assert len(z) == fptest.NCASE + fptest.NRAW
    assert st["0"] > 700 and st["4"] > 300 and st.get("8", 0) >= 3, st       # done / SIGINS / SIGFPT (SIGBUS cannot occur in a MUTOS process)
    assert len({t[3] for t in z}) > 1700                                       # the hashes differ: the cases differ


def test_gruppen_soll_dateien():
    """the Soll files of the 16 group tests of job fpa exist and start with what the model computes (first chunk of 250; the whole file is
    compared by the guest run)"""
    assert len(fptest.GRUPPEN) == 16 and fptest.N_GRUPPE >= 2000
    for n, kd, sb in fptest.GRUPPEN:
        z = (SOLL.parent / ("fa_%s.txt" % n)).read_text().splitlines()
        assert len(z) == (fptest.N_GRUPPE + 249) // 250 + 1 and z[-1] == "end: ok"
        assert z[0].split()[:3] == ["g%d_%d" % (kd, sb), "chunk", "0"]
    # the first chunk can be recomputed completely for one group
    kd, sb = 13, 3
    assert (SOLL.parent / "fa_rfmul.txt").read_text().splitlines()[0] == fptest.gruppe(kd, sb, 250)[0]


def test_stufe3_aendert_nur_die_rechenbefehle():
    """with stage 3 only the cases of the arithmetic / conversion kinds (11..15) change their line"""
    g2, g3 = fptest.Gen(), fptest.Gen()
    for i in range(400):
        f2, f3 = fptest.mkfall(g2, False), fptest.mkfall(g3, False)
        a, b = fptest.rechne(f2, 2), fptest.rechne(f3, 3)
        if f2.kind not in (11, 12, 13, 14, 15):
            assert a == b, (i, f2.kind)


@pytest.mark.gast
@pytest.mark.skipif(emu.fehlt() or shutil.which("g++") is None, reason="emulator project missing")
def test_gast_as_wie_host_as(tmp_path):
    """the guest `as -u` and z8kasm make the same bytes of fpemu.s (relocated words excepted); ~1 minute"""
    import fphost
    import gast_as
    import objformat as O
    try:
        gast_as.pruefe_hilfsmittel()
    except gast_as.Fehlt as e:
        pytest.skip(str(e))
    quelle = (pfade.pfad("kernel", "plus", "fpemu.s")).read_text()
    r = gast_as.gast_assemblieren(str(tmp_path / "as"), {"fpemu": quelle}, kommando=">asm.out;as -u %s.s >/tmp/%s.err 2>&1;cat asm.out >/tmp/%s.o")
    err, obj = r["fpemu"]
    assert obj and not (err or "").strip(), err
    t, maske = O.Objekt.lesen(obj).maskierter_text()
    host = fphost.codebytes(str(tmp_path / "host"))
    assert len(t) == len(host), (len(t), len(host))
    for i, (a, b, m) in enumerate(zip(t, host, maske)):
        assert m or a == b, "byte %04X: guest %02X host %02X" % (i, a, b)
    assert sum(maske) // 2 >= 4         # _u, _copyin, _copyout, _copyin: the relocated words
