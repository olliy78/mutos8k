"""gleitkomma.md 8.4: libc ecvt/fcvt (userspace/libc/ecvt.c) and gcvt (gcvt.c) never write outside their buffer; printf of huge values and 3 digit exponents.

Host: the model (tools/plus/ecvtfix.py) against the V7 model of fpanw.py.  Guest (`gast`): the libc of plan 64 U6 (libc_u6.a, the OLD ecvt/gcvt: red) against the same
with the two new members (libc_ecvt.a: green); `python3 -I tools/plus/ecvtfix.py bauen` builds the latter (work/ecvt/bau).  Work folder work/ecvt/t_<name>."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import pathlib
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
import ecvtfix as E  # noqa: E402
import fpanw as F  # noqa: E402

# $K1520_ECVT_ARBEIT: another work folder; its bau/libc_ecvt.a is the libc.a under test
ARB = pathlib.Path(os.environ.get("K1520_ECVT_ARBEIT") or PROJECT_ROOT / "work" / "ecvt")
BAU = ARB / "bau"
FMT = (("f", None), ("f", 3), ("f", 0), ("e", None), ("g", None), ("g", 12), ("e", 3))


# ---------------------------------------------------------------- host
def test_quellen_sind_ascii():
    for n in ("ecvt.c", "gcvt.c"):
        assert (pfade.pfad("userspace", "libc") / n).read_bytes().isascii(), n


def test_modell_unter_1e79_gleich_dem_v7_modell():
    for x in E.WERTE[:E.NORMAL] + [-2.5, 0.1, 99.9996, 123456789012345678.0, 9.2e18, 1.5e45, 7.77e60]:
        for nd in (0, 1, 3, 6, 12, 17, 30):
            for ef in (0, 1):
                if ef == 0 and len(str(int(abs(x)))) > E.NSIG and len(str(int(abs(x)))) + nd > 79:      # the deliberate cut of fcvt
                    continue
                assert E.cvt_neu(x, nd, ef) == F.v7_cvt(x, nd, ef), (x, nd, ef)


def test_modell_grosse_werte_kein_nul_und_hoechstens_79_zeichen():
    for x in (1e78, 1e79, 1e100, 1e300, 1.7976931348623157e308, -1e200):
        for nd in (0, 3, 6, 17, 60, 78, 200):
            for ef in (0, 1):
                d, decpt, _s = E.cvt_neu(x, nd, ef)
                assert len(d) <= 79 and "\0" not in d, (x, nd, ef)
                if ef == 1:
                    assert decpt - len(str(int(abs(x)))) in (0, 1) and len(d) == min(nd, 78), (x, nd, d)    # (+1: rounding carry)    # ecvt keeps the true decpt and every digit asked for
                else:
                    assert len(d) == min(79, decpt + nd) or nd >= 78, (x, nd, decpt, len(d))           # fcvt: exactly the characters pfloat will print
    assert E.gcvt_neu(1e100, 6) == "1.e+100" and E.gcvt_neu(1e-300, 6).endswith("e-300") and E.gcvt_neu(1.7976931348623157e308, 6).endswith("e+308")
    assert E.gcvt_neu(1e99, 6) == "1.e+99" and E.gcvt_neu(1e-50, 6) == "1.e-50"


# ---------------------------------------------------------------- guest
def _da():
    import uspace as U
    try:
        U.pruefe()
    except U.Fehlt:
        pytest.skip("emulator or disks missing")
    for d in (F.KERNEL, F.C1_FLTUSED, F.LIBC_FFLTPR, E.LIBC_U6):
        if not os.path.isfile(d):
            pytest.skip("%s missing" % d)


@pytest.fixture(scope="module")
def bau():
    _da()
    if not (BAU / "libc_ecvt.a").is_file():
        assert E.main(["bauen", "--arbeit", str(BAU)]) == 0
    return BAU / "libc_ecvt.a"


_cache = {}


def sitzung(name, quellen, befehle, rueck, libc):
    if name not in _cache:
        _cache[name] = F.gast(str(ARB / ("t_" + name)), quellen, befehle, rueck, libc=str(libc), frist=4_000_000_000)
    return _cache[name]


def _lauf(name, libc):
    return sitzung(name, {"ec.c": E.quelle(), "pf.c": F.pf_quelle()},
                   ["cc -o ec ec.c >/tmp/cc1.err 2>&1", "ec >/tmp/ec.out 2>&1", "cc -o pf pf.c >/tmp/cc2.err 2>&1", "pf >/tmp/pf.out 2>&1"],
                   ["cc1.err", "ec.out", "cc2.err", "pf.out"], libc)


@pytest.fixture(scope="module")
def neu(bau):
    return _lauf("neu", bau)


@pytest.fixture(scope="module")
def alt():
    _da()
    return _lauf("alt", E.LIBC_U6)


def _zeilen(r):
    return (r["ec.out"] or b"").decode("latin-1").split("\n")


def soll_neu(i):
    x = E.WERTE[i]
    z = [str(i)] + [E.format_neu(c, x, p) for c, p in FMT]
    d, decpt, _s = E.cvt_neu(x, 17, 1)
    z.append("ecvt %d %d" % (len(d), decpt))
    d, decpt, _s = E.cvt_neu(x, 3, 0)
    z.append("fcvt %d %d" % (len(d), decpt))
    return "|".join(z)


@pytest.mark.gast
def test_ecvt_fcvt_printf_gleich_dem_modell(neu):
    assert (neu["cc1.err"] or b"").strip() in (b"", b"ec.c:")
    ist = _zeilen(neu)
    assert ist[:len(E.WERTE)] == [soll_neu(i) for i in range(len(E.WERTE))], ist
    assert ist[len(E.WERTE):] == [""]                     # no "case n status": no child died


@pytest.mark.gast
def test_grosse_werte_ohne_nul_und_mit_dreistelligem_exponenten(neu):
    ist = _zeilen(neu)
    for i, x in enumerate(E.WERTE):
        if abs(x) < 1e78:
            continue
        assert "\0" not in ist[i], (x, ist[i])
    zeile = {x: ist[i].split("|") for i, x in enumerate(E.WERTE)}
    assert zeile[1e100][4] == "1.000000e+100" and zeile[1e100][5] == "1.e+100"
    assert zeile[1e300][4] == "1.000000e+300" and zeile[1e300][5] == "1.e+300"
    assert zeile[1e-300][5] == "1.e-300" and zeile[1e-100][5] == "1.e-100"
    assert zeile[1.7976931348623157e308][4] == "1.797693e+308"
    assert zeile[-1e200][4] == "-1.000000e+200" and zeile[-1e200][5] == "-1.e+200"


@pytest.mark.gast
def test_normale_werte_unveraendert_gegenueber_der_alten_bibliothek(neu, alt):
    n, a = _zeilen(neu), _zeilen(alt)
    for i in range(E.NORMAL):
        zn, za = n[i].split("|"), a[i].split("|")
        # the old %g of a 3 digit exponent (1e-300, 1e-100) is the fixed bug itself (`N0`, `H0`)
        if abs(E.WERTE[i]) in (1e-300, 1e-100):
            assert zn[:5] == za[:5] and zn[7:] == za[7:], (n[i], a[i])          # %g and %.12g are columns 5 and 6
            assert zn[5] != za[5] and zn[6] != za[6]
        else:
            assert n[i] == a[i], (n[i], a[i])


@pytest.mark.gast
def test_alte_bibliothek_rot(alt):
    """red: the old ecvt/fcvt of 80+ integer digits write in front of / behind the buffer: NUL bytes in %f, ':0' / 'N0' exponents, wrong strings"""
    a = _zeilen(alt)
    for i, x in enumerate(E.WERTE):
        if abs(x) >= 1e79:
            assert a[i] != soll_neu(i), (x, a[i][:200])
    assert any("\0" in z for z in a)
    assert ":0" in a[E.WERTE.index(1e100)] or "N0" in a[E.WERTE.index(1e300)] or "\0" in a[E.WERTE.index(1e100)]


@pytest.mark.gast
def test_programme_mit_der_neuen_bibliothek_laufen(neu):
    """smoke: pf.c (printf %f %e %g of 46 values in 15 formats, plan 64 U4) linked against the new libc gives the V7 model, except %g of 3 digit exponents"""
    assert (neu["cc2.err"] or b"").strip() in (b"", b"pf.c:")

    def modell(c, x, p, w, l, n):
        return E.format_neu("g", x, 6 if p is None else p) if c == "g" else F.v7_format(c, x, p, w, l, n)
    ist = (neu["pf.out"] or b"").decode("latin-1").split("\n")
    soll = F.pf_erwartet(modell)
    assert ist[:len(soll)] == soll
