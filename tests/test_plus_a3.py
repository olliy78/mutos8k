"""Plan 71 A3: the delivered libc.a, libm.a, c1 and the programs linked again with them (tools/plus/libcbau.py, neubind.py).

Host: the checked-in files are current, the libc.a contains the corrections (compared with the shipped libc.a of the usr disk),
the affected programs name this libc.a, hard disk image and v7erg5/v7erg6 carry exactly these files.
Guest: a program compiled and linked with what the hard disk image carries (c1 fltused, A2 call fix, modf, gcvt, sqrt of libm).
"""
import hashlib
import os
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

for _p in ("plus", "userspace", "kernel", "disks"):
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / _p))
import bau_v7erg                                        # noqa: E402
import bau_wurzel_platte as W                           # noqa: E402
import basisbau as B                                    # noqa: E402
import ecvtfix                                          # noqa: E402
import erg                                              # noqa: E402
import libcbau                                          # noqa: E402
import neubind                                          # noqa: E402
import objformat as O                                   # noqa: E402

gast = pytest.mark.gast


def _lies(p):
    with open(p, "rb") as f:
        return f.read()


def _glieder(a):
    return {m.name.decode(): m.daten for m in O.Archiv.lesen(a).mitglieder}


@pytest.mark.parametrize("teil", ["libc", "libm", "c1"])
def test_kette_aktuell(teil):
    libcbau.fertig_pfad(teil)


def test_libc_order():
    n = [m.name for m in O.Archiv.lesen(_lies(libcbau.fertig_pfad("libc"))).mitglieder]
    assert n.index(b"fltpr.o") < n.index(b"doprnt.o") < n.index(b"ffltpr.o") < n.index(b"gcvt.o")


def test_no_member_behind_fltpr_needs_fltused():
    """a program without floating point that reaches them (scanf -> atof -> ldexp) must link"""
    ms = O.Archiv.lesen(_lies(libcbau.fertig_pfad("libc"))).mitglieder
    n = [m.name for m in ms]
    hinter = ms[n.index(b"fltpr.o") + 1:]
    assert [m.name for m in hinter if any(s.name == b"fltused" for s in O.Objekt.lesen(m.daten).syms)] == []


def test_libc_has_the_corrections(tmp_path):
    """every changed member differs from the one of the shipped libc.a (red with the old library)"""
    import uspace as U
    try:
        alt = _glieder(U.libc_archiv(str(tmp_path)))
    except U.Fehlt:
        pytest.skip("usr disk or disktool missing")
    neu = _glieder(_lies(libcbau.fertig_pfad("libc")))
    geaendert = B.libc_quellen() + ["nlist", "fltpr", "modf", "frexp", "ldexp", "ecvt", "gcvt"]
    assert [n for n in geaendert if neu[n + ".o"] == alt[n + ".o"]] == []
    assert "ffltpr.o" in neu and "ffltpr.o" not in alt
    assert set(neu) == set(alt) | {"ffltpr.o"} | {n + ".o" for n in B.LIBC_JOBS}


@pytest.mark.parametrize("name", list(neubind.NEUBIND))
def test_neubind_aktuell(name):
    assert neubind.lesen(name)[:2] == b"\xe8\x07"


@pytest.mark.parametrize("name", neubind.ERGAENZUNG)
def test_ergaenzung_linked_with_this_libc(name):
    q = pfade.ort("userspace", "ergaenzung", name, "fertig", name + ".quelle")
    z = _lies(q).decode().split("\n")
    assert z[0] == erg.quellhash(name), "stale"
    assert "libc " + neubind.libc_summe() in z


def test_platte_carries_the_chain():
    class Fs:
        def __init__(self):
            self.d = {}

        def datei(self, ziel, daten, mode, *a):
            self.d[ziel] = (daten, mode)

    fs = Fs()
    W.liefern(fs)
    for teil, ziel in (("libc", "usr/lib/libc.a"), ("libm", "usr/lib/libm.a"), ("c1", "usr/lib/c1")):
        assert fs.d[ziel][0] == _lies(libcbau.fertig_pfad(teil))
    for name, ziel in neubind.NEUBIND.items():
        if ziel:
            assert fs.d[ziel] == (neubind.lesen(name), 0o755), ziel
    assert "usr/include/math.h" in fs.d
    assert "usr/include/signal.h" in fs.d and "usr/include/jobctl.h" in fs.d
    assert fs.d["usr/bin/nroff"] == (W.nroff(), 0o755)


def test_disketten_v7erg5_6():
    d5 = {p: b for p, b, _m in bau_v7erg.inhalt("5", bau_v7erg.bauangaben("5"))}
    assert d5["lib/libc.a"] == _lies(libcbau.fertig_pfad("libc"))
    assert d5["lib/libm.a"] == _lies(libcbau.fertig_pfad("libm"))
    assert d5["lib/c1"] == _lies(libcbau.fertig_pfad("c1"))
    assert d5["lib/cpp"] == neubind.lesen("cpp")
    assert d5["lib/signal.h"] == _lies(pfade.ort("userspace", "libc", "include", "signal.h"))
    d6 = {p: b for p, b, _m in bau_v7erg.inhalt("6", bau_v7erg.bauangaben("6"))}
    assert sorted(d6) == sorted(["bin/nroff"] + ["bin/" + n for n in neubind.NEUBIND if n != "cpp"])
    for d in (d5, d6):
        assert sum((len(b) + 511) // 512 + 2 for b in d.values()) < 470


PROG = r"""
#include <math.h>

double modf(), sqrt();

f(x)
{
	return(x + 1);
}

main()
{
	double d, e;
	int k;

	k = 4;
	e = modf(9.3e18, &d);
	printf("modf %d %d\n", e == 0.0, d == 9.3e18);
	printf("gcvt %g %g\n", 1e100, 2.5);
	printf("sqrt %g\n", sqrt(2.25));
	printf("call %d %d %d\n", f(k) * 3, k * f(k), f(k) % 3);
	exit(0);
}
"""

# no floating point: scanf() pulls atof -> ldexp out of libc.a
SCAN = r"""
#include <stdio.h>

main()
{
	int a;

	sscanf("42", "%d", &a);
	printf("scan %d\n", a);
	exit(0);
}
"""


@gast
def test_gast_chain_of_the_image(tmp_path):
    from test_plus_e810 import _werkzeug
    hdrun = _werkzeug()
    r = hdrun.lauf(str(tmp_path / "lauf"), {"b/p.c": PROG, "b/s.c": SCAN},
                   ["cd /b && cc -o /tmp/p p.c /usr/lib/libm.a >/tmp/cc.log 2>&1", "/tmp/p >/tmp/p.out 2>&1",
                    "cc -o /tmp/s s.c >>/tmp/cc.log 2>&1", "/tmp/s >>/tmp/p.out 2>&1"],
                   ["cc.log", "p.out"], programme=False, frist=20_000_000_000)
    os.remove(str(tmp_path / "lauf" / "platte.img.gz"))
    assert (r["p.out"] or b"").decode().split("\n")[:5] == ["modf 1 1", "gcvt %s 2.5" % ecvtfix.gcvt_neu(1e100, 6), "sqrt 1.5", "call 15 20 2", "scan 42"], r
