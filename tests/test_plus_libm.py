"""Plan 64 U6: the V7 libm for MUTOS (userspace/libm, tools/plus/libm.py) and the repaired libc members modf, frexp, ldexp (userspace/libc/*.c).

Host (fast): sources and archive order.  Guest (`gast`, minutes; needs the emulator, the kernel plus-u3 and the c1 / libc.a of plan 63/64 in work/ffltpr/c1):
every libm function against mpmath at stated tolerances (measured ulp error in the doc), domain and range errors with errno, modf/floor/ceil at 2^52, 2^63,
1e300 (red with the libc of plan 63, green with the repaired one), frexp(-0.0), ldexp, printf of values >= 2^63, the size of a program without floating point.
Every guest session runs once per pytest session; work folder work/u6/t_<name>."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import pathlib
import re
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
import fpanw as F  # noqa: E402
import libm as L  # noqa: E402
import libmtest as T  # noqa: E402

LIBMDIR = pfade.pfad("userspace", "libm")
# $K1520_U6_ARBEIT: another work folder; its bau/libm.a and bau/libc_u6.a are the libraries under test
ARB = pathlib.Path(os.environ.get("K1520_U6_ARBEIT") or PROJECT_ROOT / "work" / "u6")
BAU = ARB / "bau"
V7LIBM = PROJECT_ROOT / "original" / "unix-v7" / "usr" / "src" / "libm"


# ---------------------------------------------------------------- host
def test_libm_quellen_sind_die_v7_quellen():
    # the editable copy differs from the V7 sources in nothing but what is listed here (math.h, errno.h are the plus headers)
    for n in L.LIBM:
        assert (LIBMDIR / (n + ".c")).read_bytes() == (V7LIBM / (n + ".c")).read_bytes(), n
    assert sorted(f[:-2] for f in os.listdir(V7LIBM) if f.endswith(".c")) == sorted(L.LIBM)
    assert "1.7e308" in (LIBMDIR / "math.h").read_text() and "LOGHUGE 709" in (LIBMDIR / "math.h").read_text()
    for f in os.listdir(LIBMDIR):
        if (LIBMDIR / f).is_file():          # fertig/ holds the delivered libm.a (plan 71 A3)
            assert (LIBMDIR / f).read_bytes().isascii(), f


def test_libm_namen_sind_acht_zeichen_eindeutig():
    # the guest cpp/as/ld see only 8 characters of a name: no two global names of the library may share their first 8 characters
    glob = {}
    for n in L.LIBM:
        for s in re.findall(r"^([a-z][a-z0-9]*)\(", (LIBMDIR / (n + ".c")).read_text(), re.M):
            glob.setdefault(s[:8], set()).add(s)
    assert [v for v in glob.values() if len(v) > 1] == []


def test_alle_funktionen_von_math_h_haben_ein_archivglied():
    h = (LIBMDIR / "math.h").read_text()
    deklariert = set(re.findall(r"(\w+)\(\)", h))
    gefunden = set()
    for n in L.LIBM:
        gefunden |= set(re.findall(r"^(\w+)\(", (LIBMDIR / (n + ".c")).read_text(), re.M))
    fehlt = {x for x in deklariert if x not in gefunden} - {"fmod", "gamma", "atof", "ldexp"}       # V7 math.h declares fmod and gamma but libm has none; atof/ldexp are libc
    assert fehlt == set(), fehlt


def _o(d, u):
    o = __import__("objformat").Objekt()
    o.text, o.rtext = b"\0\0", [0]
    import objformat as O
    o.syms = [O.Symbol(x.encode(), O.N_EXT | O.N_TEXT, 0, 0) for x in d] + [O.Symbol(x.encode(), O.N_EXT | O.N_UNDF, 0, 0) for x in u]
    return o.schreiben()


def test_ordnung_abhaengige_zuerst_und_zyklus_erkannt():
    objs = {"a": _o(["fa"], ["fb"]), "b": _o(["fb"], ["fc"]), "c": _o(["fc"], [])}
    assert L.ordnung(objs) == ["a", "b", "c"]         # one pass: a refers to b, so a stands before b
    assert L.ordnung({"c": objs["c"], "b": objs["b"], "a": objs["a"]}) == ["a", "b", "c"]
    with pytest.raises(ValueError):
        L.ordnung({"x": _o(["fx"], ["fy"]), "y": _o(["fy"], ["fx"])})


def test_libc_ersetzen_nur_die_drei_glieder():
    import objformat as O
    ms = [O.Mitglied(n, 5, 1, 2, 0o644, b"X" * k, b"") for n, k in ((b"a.o", 4), (b"modf.o", 6), (b"frexp.o", 8), (b"b.o", 2), (b"ldexp.o", 4))]
    neu = O.Archiv.lesen(L.libc_ersetzen(O.Archiv(ms).schreiben(), {"modf.o": b"N" * 5, "frexp.o": b"M" * 4, "ldexp.o": b"L" * 3})).mitglieder
    assert [m.name for m in neu] == [m.name for m in ms]
    assert [m.daten for m in neu] == [b"X" * 4, b"N" * 5, b"M" * 4, b"X" * 2, b"L" * 3]
    assert neu[1].pad == b"\0" and neu[0].datum == 5
    with pytest.raises(ValueError):
        L.libc_ersetzen(O.Archiv(ms).schreiben(), {"nix.o": b""})


def test_libc_quellen_modf_frexp_ldexp_vorhanden():
    for n in L.LIBC_NEU:
        t = (pfade.pfad("userspace", "libc") / (n + ".c")).read_text()
        assert t.isascii() and "plan 64 U6" in t, n
    assert "2^52" in (pfade.pfad("userspace", "libc", "modf.c")).read_text()


def test_erwartungen_der_domainfehler_sind_v7():
    assert T.erwartet("sqrt", (-1.0,)) == ("exakt", 0.0, 33)
    assert T.erwartet("log", (0.0,))[2] == 33 and T.erwartet("asin", (1.5,)) == ("exakt", 0.0, 33)
    assert T.erwartet("pow", (-2.0, 0.5)) == ("exakt", 0.0, 33) and T.erwartet("pow", (0.0, 0.0)) == ("exakt", 0.0, 33)
    assert T.erwartet("exp", (1000.0,))[2] == 34 and T.erwartet("exp", (-1000.0,)) == ("exakt", 0.0, 0)


# ---------------------------------------------------------------- guest
def _da():
    import uspace as U
    try:
        U.pruefe()
    except U.Fehlt:
        pytest.skip("emulator or disks missing")
    for d in (F.KERNEL, F.C1_FLTUSED, F.LIBC_FFLTPR):
        if not os.path.isfile(d):
            pytest.skip("%s missing (python3 -I tools/plus/ffltpr.py c1 --arbeit work/ffltpr)" % d)


@pytest.fixture(scope="module")
def bau():
    _da()
    if not (BAU / "libm.a").is_file() or not (BAU / "libc_u6.a").is_file():
        assert L.main(["bauen", "--arbeit", str(BAU)]) == 0
    return BAU


_cache = {}


def sitzung(name, quellen, befehle, rueck, libc, **kw):
    if name not in _cache:
        aus = {}
        r = F.gast(str(ARB / ("t_" + name)), quellen, befehle, rueck, libc=libc, ausgabe=aus, frist=4_000_000_000, **kw)
        _cache[name] = (r, aus)
    return _cache[name][0]


def _t(r, n):
    return (r[n] or b"").decode("latin-1")


def _libm_lauf(bau, name, libc):
    q = {"libmt.c": T.quelle(), "libm.a": (bau / "libm.a").read_bytes()}
    return sitzung(name, q, ["cc -o libmt libmt.c /mnt/libm.a >/tmp/cc.err 2>&1", "libmt >/tmp/libmt.out 2>&1"], ["cc.err", "libmt.out"], str(libc))


def _zeilen(r):
    rows = {}
    for z in _t(r, "libmt.out").split("\n"):
        if z.strip():
            t = T.zerlege(z)
            rows[t[1]] = t
    return rows


@pytest.fixture(scope="module")
def libm_neu(bau):
    return _libm_lauf(bau, "libm_neu", bau / "libc_u6.a")


@pytest.fixture(scope="module")
def libm_alt(bau):
    return _libm_lauf(bau, "libm_alt", F.LIBC_FFLTPR)


@pytest.mark.gast
def test_libm_verlinkt_und_jede_funktion_antwortet(libm_neu):
    assert _t(libm_neu, "cc.err") == ""
    rows = _zeilen(libm_neu)
    assert len(rows) == len(T.liste()), sorted(set(range(len(T.liste()))) - set(rows))
    assert not [r for r in rows.values() if r[0] == "case"], [r for r in rows.values() if r[0] == "case"]


@pytest.mark.gast
def test_libm_genauigkeit_gegen_mpmath_innerhalb_der_toleranz(libm_neu):
    import mpmath
    rows = _zeilen(libm_neu)
    schlecht = []
    for c, (n, i, a) in enumerate(T.liste()):
        kind, val, en = T.erwartet(n, a)
        t = rows[c]
        got, gerr = t[2], t[3]
        if kind == "exakt":
            if not (got == val and gerr == en):
                schlecht.append((n, a, got, gerr, val, en))
        elif kind == "naeher":
            if not (abs(got - val) <= 2 * abs(val) * 2.0 ** -52 and gerr == en):
                schlecht.append((n, a, got, gerr, val, en))
        elif gerr != 0 or abs(got - float(val)) > T.toleranz(n, a, val):
            schlecht.append((n, a, got, gerr, float(val), T.toleranz(n, a, val)))
    assert schlecht == []


@pytest.mark.gast
def test_libm_ulp_ausreisser_haben_eine_ursache(libm_neu):
    """the measured error in ulp of the exact value; the outliers are the cases where the exact value is tiny against the argument (cancellation: cos(pi/2), j0/j1 at
    a zero, exp(-740) below the normal range) -- there the absolute error is what counts (test above) and the ulp figure is meaningless"""
    rows = _zeilen(libm_neu)
    gross = {}
    for c, (n, i, a) in enumerate(T.liste()):
        kind, val, en = T.erwartet(n, a)
        if kind != "wert":
            continue
        u = T.ulp_fehler(rows[c][2], val)
        if u > 600:
            gross[(n, a)] = u
    erlaubt = {("sin", (6.28,)), ("sin", (100000.0,)), ("cos", (1.5707963267948966,)), ("cos", (100000.0,)), ("acos", (0.999999,)), ("j0", (2.404825557695773,)),
               ("j1", (3.8317059702075125,)), ("exp", (-740.0,))}
    assert set(gross) <= erlaubt, set(gross) - erlaubt


@pytest.mark.gast
def test_libm_floor_ceil_bei_2hoch63_mit_altem_libc_sigfpt_mit_repariertem_richtig(libm_neu, libm_alt):
    fl = T.liste()
    idx = [c for c, (n, i, a) in enumerate(fl) if n in ("floor", "ceil") and abs(a[0]) >= 2.0 ** 63]
    assert len(idx) >= 8
    rn, ra = _zeilen(libm_neu), _zeilen(libm_alt)
    for c in idx:
        assert rn[c][0] != "case" and rn[c][2] == fl[c][2][0], fl[c]            # repaired: the number itself
        assert ra[c][0] == "case" and ra[c][2] & 0xFF == 0x88, (fl[c], ra[c])   # red: SIGFPT with core
    for c, (n, i, a) in enumerate(fl):
        if n in ("floor", "ceil"):
            assert rn[c][2] == T.erwartet(n, a)[1], (n, a, rn[c])


# ---- modf frexp ldexp printf
@pytest.fixture(scope="module")
def u6_neu(bau):
    return sitzung("u6_neu", {"u6.c": T.u6_quelle()}, ["cc -o u6 u6.c >/tmp/cc.err 2>&1", "u6 >/tmp/u6.out 2>&1"], ["cc.err", "u6.out"], str(bau / "libc_u6.a"))


@pytest.fixture(scope="module")
def u6_alt():
    _da()
    return sitzung("u6_alt", {"u6.c": T.u6_quelle()}, ["cc -o u6 u6.c >/tmp/cc.err 2>&1", "u6 >/tmp/u6.out 2>&1"], ["cc.err", "u6.out"], str(F.LIBC_FFLTPR))


def _u6(r):
    return [z for z in _t(r, "u6.out").split("\n") if z]


@pytest.mark.gast
def test_modf_frexp_ldexp_repariert_gleich_dem_soll(u6_neu):
    ist = _u6(u6_neu)
    soll = T.u6_erwartet(True)
    assert ist[:len(soll)] == soll


@pytest.mark.gast
def test_modf_frexp_ldexp_vorher_rot(u6_alt):
    """red: the libc of plan 63 on the same program: modf >= 2^63 SIGFPT, frexp(-0.0) never returns, ldexp wraps the exponent or SIGFPT"""
    ist = _u6(u6_alt)
    n = len(T.u6_erwartet(True))
    abweichend = [i for i, (a, b) in enumerate(zip(ist[:n], T.u6_erwartet(True))) if a != b]
    soll_alt = T.u6_erwartet(False)
    assert len(abweichend) >= 15
    modf_gross = [i for i, x in enumerate(T.MF_WERTE) if x >= T.P63 or x < -T.P63]
    for i in modf_gross:
        assert re.match(r"case %d status 8800?88?$" % i, ist[i]) or ist[i].startswith("case %d status 88" % i), ist[i]
    k = len(T.MF_WERTE) + [j for j, x in enumerate(T.MF_WERTE) if x == 0 and str(x)[0] == "-"][0]
    assert ist[k].startswith("case %d status E" % k)
    del soll_alt


@pytest.mark.gast
def test_printf_ab_2hoch63(u6_neu, u6_alt):
    soll = T.pfb_erwartet()
    ist = _u6(u6_neu)[len(T.u6_erwartet(True)):]
    assert len(ist) == len(soll)
    for k, (a, b) in enumerate(zip(ist, soll)):
        assert (a.startswith(b) if k >= len(T.PFB_WERTE) else a == b), (a[:100], b[:100])
    # red: with the libc of plan 63 every one of them dies of SIGFPT in ecvt -> modf
    alt = _u6(u6_alt)[len(T.u6_erwartet(True)):]
    assert all(z.startswith("case ") for z in alt)


GLEITKOMMAGLIEDER = ("modf", "frexp", "ldexp", "ecvt", "gcvt", "fltpr", "atof")


def test_groessen_ohne_gleitkomma(tmp_path):
    """The repaired floating point members do not reach a program without floating point.  The delivered libc.a against the same
    archive with those members broken off (empty objects that define the same names): not a byte of the program changes.  (The
    test used to compare with the libc of plan 63; every later change of another member, e.g. signal() of plan 69, made it red.)
    Host: guest cc passes, as and ld under m8krun."""
    import hostcc as H
    import libcbau
    import objformat as O
    try:
        w = H.Werkzeug()
    except (H.Fehlt, RuntimeError) as e:
        pytest.skip("emulator or disks missing: %s" % e)
    c1, libc = str(libcbau.fertig_pfad("c1")), str(libcbau.fertig_pfad("libc"))
    with open(libc, "rb") as f:
        ar = O.Archiv.lesen(f.read())
    ersetzt = []
    for m in ar.mitglieder:
        n = m.name.decode()[:-2]
        if n in GLEITKOMMAGLIEDER:
            o = O.Objekt.lesen(m.daten)
            m.daten = _o([s.name.rstrip(b"\0").decode() for s in o.syms if s.typ & O.N_EXT and s.typ & 0o37 != O.N_UNDF], [])
            m.pad = b"\0" if len(m.daten) & 1 else b""
            ersetzt.append(n)
    assert sorted(ersetzt) == sorted(GLEITKOMMAGLIEDER)
    ohne = tmp_path / "ohne.a"
    ohne.write_bytes(ar.schreiben())
    d = str(tmp_path / "p")
    q = PROJECT_ROOT / "tests" / "data" / "ffltpr" / "p_int.c"
    H.assemblieren(w, H.uebersetzen(w, str(q), d, c1=c1), "p_int.o", d)
    H.binden(w, ["p_int.o"], "pn", d, libc=libc)
    H.binden(w, ["p_int.o"], "pa", d, libc=str(ohne))
    pn, pa = ((tmp_path / "p" / n).read_bytes() for n in ("pn", "pa"))
    assert pn == pa
    rc, aus = w.lauf(d + "/pn", [], d)
    assert (rc, aus.split("\n")[0]) == (0, "int 42 str c FF 10 123456|    7|9   |0")        # 65535 is a long constant in K&R C: %u sees its high word
    # counter-check: a program with floating point does get those members
    k = tmp_path / "f.c"
    k.write_text("double x;\nmain()\n{\n\tx = 1.5;\n\tprintf(\"%f\\n\", x);\n\texit(0);\n}\n")
    H.assemblieren(w, H.uebersetzen(w, str(k), d, c1=c1), "f.o", d)
    H.binden(w, ["f.o"], "fn", d, libc=libc)
    H.binden(w, ["f.o"], "fa", d, libc=str(ohne))
    assert (tmp_path / "p" / "fn").read_bytes() != (tmp_path / "p" / "fa").read_bytes()
