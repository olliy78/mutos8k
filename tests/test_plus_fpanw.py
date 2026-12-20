"""Plan 64 U4: floating point in real programs on the emulating kernel (disks/gebaut/mutos_1216.plus-u3).

Host (fast): the V7 library models of tools/plus/fpanw.py against Python (what they explain), the c1 sources (atof.s without absolute addresses, the plus fixes
marked), the test programs.  Guest (`gast`, minutes; needs the emulator project, the kernel files and the c1 / libc.a of `python3 -I tools/plus/ffltpr.py c1
--arbeit work/ffltpr`): c1 constants and its two fixes (red with the shipped c1), printf %f %e %g, atof/ecvt/..., processes, swap, signals, timing.
Every guest session is run once per pytest session (module fixtures) in work/fpanw/t_<name>."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import math
import os
import re
import struct
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
import fpanw as F  # noqa: E402

DATA = PROJECT_ROOT / "tests" / "data" / "fpanw"
ARB = PROJECT_ROOT / "work" / "fpanw"


# ---------------------------------------------------------------- host
def test_atof_s_hat_keine_absoluten_adressen():
    t = (pfade.pfad("userspace", "c1", "atof.s")).read_text()
    for a in ("%888E", "%8896", "%889E", "%88A6", "%8B2B"):
        assert not re.search(r"^\s*WV\s+%s\s*$" % a, t, re.M), a        # the addresses of the original c1 image: wrong as soon as the c1 text changes size
    assert t.count("WV\t__ctype_+%1") == 3
    for lab in ("D0", "D8", "D10", "D18"):
        assert re.search(r"^\s*WV\s+%s\s*$" % lab, t, re.M), lab


def test_c1_quellen_haben_die_markierten_aenderungen():
    c10 = (pfade.pfad("userspace", "c1", "c10.c")).read_text(encoding="latin-1")
    assert "C1_NO_RELFIX" in c10 and "C1_NO_FLOATINIT" in c10 and "dtof" in c10
    assert c10.isascii()


def test_modell_atof_gegen_python_nur_wenige_ulp():
    # the V7 algorithm is exact for short decimals and drifts by ulps for large exponents (repeated squaring of 5.0): measured, not an emulator effect
    for t in ["0.1", "2.5", "123.456", "123456.789", "1e10", "1.5e10", "1e-10", "1e-300", "3.14159265358979", "0.3", "12345.6789"]:
        a, b = F.v7_atof(t), float(t)
        assert abs(F.bits(a)[3] - F.bits(b)[3]) < 8 and F.bits(a)[:3] == F.bits(b)[:3] or a == b, t
    assert F.v7_atof("1e300") != float("1e300")
    assert abs(struct.unpack(">Q", struct.pack(">d", F.v7_atof("1e300")))[0] - struct.unpack(">Q", struct.pack(">d", 1e300))[0]) == 4      # 4 ulp (measured)


def test_modell_ecvt_rundet_dezimal_halbe_nach_oben():
    # V7 ecvt adds 5 to the digit behind the last one: ties go up, Python rounds the binary value (0.5 -> 0, 2.5 -> 2, 0.125 -> 0.12)
    assert F.v7_format("f", 0.5, 0) == "1" and F.c_format("f", 0.5, 0) == "0"
    assert F.v7_format("f", 2.5, 0) == "3" and F.c_format("f", 2.5, 0) == "2"
    assert F.v7_format("f", 0.125, 2) == "0.13" and F.c_format("f", 0.125, 2) == "0.12"
    assert F.v7_format("f", 1.5, 0) == F.c_format("f", 1.5, 0) == "2"


def test_modell_format_stil_ist_der_von_v7():
    assert F.v7_format("g", 0.1) == ".1" and F.c_format("g", 0.1) == "0.1"
    assert F.v7_format("g", 1e5) == "1.e+05" and F.c_format("g", 1e5) == "100000"
    assert F.v7_format("e", 5.0, 0) == "5.e+00" and F.c_format("e", 5.0, 0) == "5e+00"
    assert F.v7_format("f", -1.0, 3, 12, False, True) == "-0000001.000" == F.c_format("f", -1.0, 3, 12, False, True)


def test_modell_stellen_hinter_15_ziffern_sind_nicht_exakt():
    assert F.v7_format("f", 123456789012345678.0).startswith("123456789012345670")
    assert F.c_format("f", 123456789012345678.0).startswith("123456789012345677") is False
    x = 1e22
    d, dp, sg = F.v7_cvt(x, 15, 1)
    assert d[:15] == "100000000000000" and dp == 23


def test_quellen_der_gasttests_sind_ascii_und_vollstaendig():
    for n in ("fsw.c", "fsw1.s", "fpz.c", "fpsig.c", "fpt.c", "k1.c", "k2.c", "k3.c", "atdiag.c", "fpzd.c"):
        assert (DATA / n).read_text().isascii(), n
    assert len(F.lib_erwartet()) >= 130
    assert F.pf_quelle().isascii()
    assert "fp" not in "".join(re.findall(r"^[GX]\t(\w+)", (DATA / "fsw1.s").read_text(), re.M))     # the guest as takes `fp` in a name for the register constant


# ---------------------------------------------------------------- guest
def _gast_da(*dateien):
    import uspace as U
    try:
        U.pruefe()
    except U.Fehlt:
        pytest.skip("emulator or disks missing")
    for d in dateien:
        if not os.path.isfile(d):
            pytest.skip("%s missing (python3 -I tools/plus/ffltpr.py c1 --arbeit work/ffltpr)" % d)


_cache = {}


def sitzung(name, quellen, befehle, rueck, kernel=None, c1="neu", libc=True, **kw):
    """one guest run (cached per pytest session); c1: "neu" = the self-built c1 of plan 63/64, "alt" = the shipped one (red evidence)"""
    if name in _cache:
        return _cache[name][0]
    kernel = kernel or F.KERNEL
    _gast_da(kernel, *([F.C1_FLTUSED] if c1 == "neu" else []), *([F.LIBC_FFLTPR] if libc else []))
    aus = {}
    r = F.gast(str(ARB / ("t_" + name)), quellen, befehle, rueck, kernel=kernel, c1=F.C1_FLTUSED if c1 == "neu" else None, libc=F.LIBC_FFLTPR if libc else None,
               ausgabe=aus, **kw)
    _cache[name] = (r, aus)
    return r


def _log(name):
    return open(_cache[name][1]["log"], errors="replace").read()


def _q(*namen):
    return {n: (DATA / n).read_text() for n in namen}


@pytest.fixture(scope="module")
def k_neu():
    return sitzung("k_neu", _q("k1.c", "k2.c", "k3.c"),
                   ["cc -S %s.c >/tmp/e%d.err 2>&1; cat %s.s >/tmp/%s.s" % (n, i, n, n) for i, n in enumerate(("k1", "k2", "k3"), 1)] + ["cc -c k2.c >/tmp/e4.err 2>&1"],
                   ["e1.err", "k1.s", "e2.err", "k2.s", "e3.err", "k3.s", "e4.err"], frist=1_500_000_000)


@pytest.fixture(scope="module")
def k_alt():
    return sitzung("k_alt", _q("k2.c", "k3.c"),
                   ["cc -S %s.c >/tmp/e%d.err 2>&1; cat %s.s >/tmp/%s.s" % (n, i, n, n) for i, n in enumerate(("k2", "k3"), 2)] + ["cc -c k2.c >/tmp/e4.err 2>&1"],
                   ["e2.err", "k2.s", "e3.err", "k3.s", "e4.err"], c1="alt", frist=1_500_000_000)


def _t(r, n):
    return (r[n] or b"").decode("latin-1")


@pytest.mark.gast
def test_c1_dezimalkonstanten_sind_die_ieee_worte(k_neu):
    assert _t(k_neu, "e1.err") == ""
    w = F.wv_zeilen(_t(k_neu, "k1.s"))
    w4 = [x for x in w if len(x) == 4]
    soll_glob = [list(F.bits(F.c1_konstante(t))) for t in F.K1_GLOBAL]
    assert w4[:len(soll_glob)] == soll_glob
    code = sorted(w4[len(soll_glob):])
    assert code == sorted([list(F.bits(F.c1_konstante(t))) for t in F.K1_CODE])
    # against the correctly rounded value (Python): equal for short decimals, 4 ulp off for 1e300 and 1e-300 (the V7 algorithm multiplies by powers of 5 made by
    # repeated squaring; measured, the same on the shipped c1 and on the host model)
    u = lambda x: struct.unpack(">Q", struct.pack(">d", x))[0]
    for t in F.K1_GLOBAL + F.K1_CODE:
        if t != "10":
            assert abs(u(F.c1_konstante(t)) - u(float(t))) <= (4 if t in ("1e300", "1e-300") else 0), t


@pytest.mark.gast
def test_c1_relation_als_wert_gibt_int_speicherbefehl(k_neu, k_alt):
    s = _t(k_neu, "k2.s")
    assert not re.search(r"^fld\t[-%\w(]+,r\d", s, re.M) and not re.search(r"^fld\t_gv", s, re.M)
    assert _t(k_neu, "e4.err") == ""                                  # as accepts it
    # red: the shipped c1 emits `fld -%E(FP),r2` and the as rejects it
    sa = _t(k_alt, "k2.s")
    assert re.search(r"^fld\t-%E\(FP\),r2", sa, re.M) and "illegal number or type of operands" in _t(k_alt, "e4.err")


@pytest.mark.gast
def test_c1_float_anfangswerte_sind_ieee_single(k_neu, k_alt):
    # file order of k3.c: fi fa[0..2] fz fb after dd fbig ftiny
    w = F.wv_zeilen(_t(k_neu, "k3.s"))
    single = lambda t: list(F.single_worte(F.c1_konstante(t)))
    assert w == [single(t) for t in ("2.5", "1.5", "-2.5", "0.1", "0", "100")] + [[7], list(F.bits(2.5)), single("3e38"), single("1e-10")]
    # red: the shipped c1 writes the 4 words (8 bytes) of a double for every float, wrong value and wrong neighbour
    wa = F.wv_zeilen(_t(k_alt, "k3.s"))
    assert [len(x) for x in wa if x != [7]] == [4] * 9


# ---------------------------------------------------------------- printf %f %e %g and the libc functions
@pytest.fixture(scope="module")
def pf_lib():
    return sitzung("pf_lib", {"pf.c": F.pf_quelle(), "lib.c": F.lib_quelle()},
                   ["cc -o pf pf.c >/tmp/cc1.err 2>&1", "pf >/tmp/pf.out 2>&1; echo rc=$? >/tmp/pf.rc", "cc -o lib lib.c >/tmp/cc2.err 2>&1",
                    "lib >/tmp/lib.out 2>&1; echo rc=$? >/tmp/lib.rc"], ["cc1.err", "pf.out", "pf.rc", "cc2.err", "lib.out", "lib.rc"], frist=4_000_000_000)


@pytest.mark.gast
def test_printf_gleich_dem_v7_modell_fuer_alle_werte_und_formate(pf_lib):
    ist = _t(pf_lib, "pf.out").split("\n")
    soll = F.pf_erwartet(F.v7_format)
    assert ist[:len(soll)] == soll
    assert ist[len(soll):] == [""]


@pytest.mark.gast
def test_printf_abweichung_von_python_ist_erklaert(pf_lib):
    """every difference between the guest and the correctly rounded C printf belongs to one explained class: stil (V7 notation), rundung (decimal ties
    go up: V7 ecvt adds 5 behind the last digit), ziffern (behind the 15th..17th significant digit), exp3 (gcvt writes the exponent as two characters)"""
    import collections
    ist = _t(pf_lib, "pf.out").split("\n")
    py = F.pf_erwartet(F.c_format)
    k = collections.Counter()
    for zi, zp, x in zip(ist, py, F.PF_WERTE):
        for (conv, p, w, l, n), a, b in zip(F.PF_FORMATE, zi.split("|")[1:], zp.split("|")[1:]):
            k[F.klasse(conv, x, p, a, b)] += 1
    assert k["unerklaert"] == 0, k
    assert k["gleich"] >= 500 and sum(k.values()) == len(F.PF_WERTE) * len(F.PF_FORMATE), k


@pytest.mark.gast
def test_libc_funktionen_gleich_modell_und_gemessenem_verhalten(pf_lib):
    ist = _t(pf_lib, "lib.out").split("\n")
    soll = F.lib_erwartet()
    assert ist[:len(soll)] == soll
    assert ist[len(soll):] == [""]


@pytest.mark.gast
def test_libc_modf_ab_2hoch63_gibt_sigfpt_bekannt_bis_u6(pf_lib):
    ist = _t(pf_lib, "lib.out")
    assert re.search(r"^case 42 status 88$", ist, re.M)        # modf(2^63): killed by SIGFPT with core (plan 64 U6 repairs it: then this test turns red on purpose)


# ---------------------------------------------------------------- processes, signals, swap, timing
@pytest.fixture(scope="module")
def proz():
    return sitzung("proz", _q("fpz.c", "fpsig.c"),
                   ["cc -o fpz fpz.c >/tmp/cc_z.err 2>&1", "fpz main >/tmp/z.out 2>&1", "cc -o fpsig fpsig.c >/tmp/cc_g.err 2>&1", "fpsig >/tmp/g.out 2>&1"],
                   ["cc_z.err", "z.out", "cc_g.err", "g.out"], frist=3_000_000_000)


@pytest.mark.gast
def test_drei_programme_zugleich_mit_fork_und_exec(proz):
    assert _t(proz, "cc_z.err") == ""
    ist = [z for z in _t(proz, "z.out").split("\n") if z]
    soll = F.fpz_erwartet()
    assert sorted(ist) == sorted(soll), (ist, soll)       # the three exec()ed children and the parent run time sliced; completion order is not fixed


@pytest.mark.gast
def test_signale_sigfpt_handler_longjmp(proz):
    ist = [z for z in _t(proz, "g.out").split("\n") if z]
    assert ist == F.FPSIG_ERWARTET, ist


@pytest.fixture(scope="module")
def swap():
    import shutil
    shutil.rmtree(str(ARB / "t_swap_q"), ignore_errors=True)
    q = _q("fsw.c", "fsw1.s")
    q.update(F.cmd_programme(str(ARB / "t_swap_q")))
    return sitzung("swap", q, ["cc -o fsw fsw.c fsw1.s >/tmp/cc_s.err 2>&1", "fsw 4 >/tmp/s.out 2>&1"], ["cc_s.err", "s.out", "psl", "pstl"],
                   frist=3_000_000_000, wpa=True, ausfuehrbar=["ps", "pstat"])


@pytest.mark.gast
def test_swap_register_bleiben_erhalten_und_es_wurde_wirklich_ausgelagert(swap):
    import swap_last
    assert _t(swap, "cc_s.err").strip().split() == ["fsw.c:", "fsw1.s:"]
    assert _t(swap, "s.out") == "children 4 good 4 bad 0\n"
    # evidence 1: ps lists children that are not in core (no `*` behind the state) while they wait with their registers loaded
    ps = _t(swap, "psl")
    draussen = [z for z in ps.splitlines() if re.search(r"(slp|SLP) ", z) and "fsw" in z]
    assert draussen and any("*" not in z.split("fsw")[0][-6:] for z in draussen), ps
    # evidence 2: the disk requests of the kernel (mailbox log): swap writes and reads in the swap area
    schr, hoechst = swap_last.pruefe_zugriffe(swap_last.anfragen(_log("swap")), 1)
    assert schr > 20


@pytest.fixture(scope="module")
def zeit():
    cmds = ["cc -o fpt fpt.c >/tmp/cc_t.err 2>&1"] + ["fpt %s %d >/dev/null 2>&1" % (k, 3000 if k != "pf" else 60) for k in ("ba", "mo", "ad", "mu", "di", "co", "pf")]
    return sitzung("zeit", _q("fpt.c"), cmds, ["cc_t.err"], frist=2_000_000_000)


@pytest.mark.gast
def test_zeit_je_befehl(zeit):
    z = F.marken_zyklen(_log("zeit"))
    t = F.zeit_je_befehl(z, 3000, 2, 3, 4, 5, 6, 7, 8, 60)
    print(t)
    assert 1500 < t["move (fldd)"][0] < 4000 and t["faddd"][0] > t["move (fldd)"][0] and t["printf %f"][1] < 300


@pytest.fixture(scope="module")
def m0b():
    return sitzung("m0b", {"pf.c": F.pf_quelle()}, ["cc -o pf pf.c >/tmp/cc1.err 2>&1", "pf >/tmp/pf.out 2>&1; echo rc=$? >/tmp/pf.rc"], ["cc1.err", "pf.out", "pf.rc"],
                   kernel=F.M0B, frist=1_500_000_000)


@pytest.mark.gast
def test_ohne_emulator_kernel_m0b_stirbt_printf_mit_sigins(m0b):
    # red: the same program on the kernel before the emulator (plus-m0b): the first floating point instruction is SIGINS (4), no output line
    o = _t(m0b, "pf.out")
    assert o == "", o


@pytest.fixture(scope="module")
def cvt():
    return sitzung("cvt", _q("cvt.c"), ["cc -o cvt cvt.c >/tmp/cc.err 2>&1", "cvt >/tmp/c.out 2>&1"], ["cc.err", "c.out"], frist=1_500_000_000)


@pytest.fixture(scope="module")
def cvt_alt():
    return sitzung("cvt_alt", _q("cvt.c"), ["cc -o cvt cvt.c >/tmp/cc.err 2>&1", "cvt >/tmp/c.out 2>&1"], ["cc.err", "c.out"], c1="alt", frist=1_500_000_000)


SOLL_CVT = "x=3: 3\nx*2: 6\n/2: 3\n+a-a: 3\nloop: 3\ni=x: 3\n4008 0000\n"


@pytest.mark.gast
def test_c1_cast_double_nach_int_als_argument(cvt, cvt_alt):
    assert _t(cvt, "c.out") == SOLL_CVT
    # red: the shipped c1 pushes the HIGH word of the long that fldil makes: printf("%d", (int)x) prints 0 (the assignment i = x was right)
    alt = _t(cvt_alt, "c.out")
    assert alt.startswith("x=3: 0\n") and "i=x: 3" in alt


def _leerlauf(name, kernel):
    return sitzung(name, _q("sysl.c", "intl.c", "k2.c"),
                   ["cc -o sysl sysl.c >/tmp/c1.err 2>&1", "cc -o intl intl.c >/tmp/c2.err 2>&1", "sysl 20000 >/dev/null 2>&1", "sysl 20000 >/dev/null 2>&1", "intl 100000 >/dev/null 2>&1",
                    "intl 100000 >/dev/null 2>&1", "cc -c k2.c >/tmp/c3.err 2>&1"], ["c1.err", "c2.err", "c3.err"], kernel=kernel, frist=3_000_000_000)


@pytest.mark.gast
def test_programme_ohne_gleitkomma_kosten_keine_zeit():
    _leerlauf("leer_u3", F.KERNEL)
    _leerlauf("leer_m0b", F.M0B)
    zu, zm = F.marken_zyklen(_log("leer_u3")), F.marken_zyklen(_log("leer_m0b"))
    verhaeltnisse = {n: zu[n] / zm[n] for n in (3, 4, 5, 6, 7)}       # sysl x2, intl x2, cc -c: the same commands on both kernels
    print(zu, zm, verhaeltnisse)
    for n, v in verhaeltnisse.items():
        assert 0.95 < v < 1.05, (n, v)         # run-to-run noise of two boots is a few percent; the hook only runs on an extended instruction trap
