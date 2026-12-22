"""Plan 62 O3: profile switch tools/plus/kprofil.py (host part): which lines of mk1/Makefile it rewrites."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
import kprofil  # noqa: E402

PLUS = pfade.ort("kernel", "plus")


def _texte():
    return open(os.path.join(PLUS, "mk1")).read() + open(os.path.join(PLUS, "mk2")).read() + open(os.path.join(PLUS, "Makefile")).read()


def test_alle_cc_zeilen_werden_xcc_zeilen():
    t = _texte()
    n = len(re.findall(r"^\txcc -X\w* -O ", t, re.M))
    assert n == 30                                   # every C module of the kernel is built with -O (plan 62 O2: dev0 too)
    neu = kprofil.cc_zeilen(t, "Q")
    assert len(re.findall(r"^\txcc -XQ -O ", neu, re.M)) == n and not re.search(r"^\tcc ", neu, re.M)
    assert kprofil.cc_zeilen(t, "").count("\txcc -X -O ") == n    # profile kopt0: -X without letters
    assert kprofil.cc_zeilen(t, None).count("\tcc -O ") == n and not re.search(r"^\txcc ", kprofil.cc_zeilen(t, None), re.M)   # profile o


def test_profil_o_aendert_nichts_und_namen():
    assert kprofil.PROFILE["o"][1] is None
    assert kprofil.PROFILE["kopt0"][:2] == ("c2xkopt", "") and kprofil.PROFILE["kopt"][1] == "QRCLNU"


def test_heisse_module_ohne_buchstabe_c():
    t = _texte()
    neu = kprofil.cc_zeilen(t, "QRCLNU", {m: "QRLNU" for m in kprofil.HEISS})
    for m in kprofil.HEISS:
        assert re.search(r"^\txcc -XQRLNU -O .*/%s\.c$" % m, neu, re.M), m
    assert len(re.findall(r"^\txcc -XQRCLNU -O ", neu, re.M)) == 30 - len(kprofil.HEISS)
    assert set(kprofil.HEISS) == {"clock", "trap", "bio", "slp", "tty", "tty2"}


def test_checked_in_makefiles_are_profile_kopt():
    """plan 62 O8: the default build of the plus kernel IS profile kopt; kprofil only reproduces it (and the o / kopt0 comparison builds)"""
    t = _texte()
    _v, buchst, je = kprofil.PROFILE["kopt"]
    assert kprofil.cc_zeilen(t, buchst, je) == t
    assert not re.search(r"^\tcc ", t, re.M)


def test_fertige_werkzeuge_passen_zu_den_quellen():
    kprofil.fertig_pruefen()          # SystemExit when userspace/{cc,c2}/fertig is older than cc.c / c20.c c21.c c2.h c28.c


def test_gastbau_default_ist_der_xcc_bau():
    """gastbau.py bauen: no option needed, the usr disk hook is armed exactly when the checked-in Makefiles use xcc; the profile `o` text does not"""
    sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
    import gastbau
    assert gastbau.nutzt_xcc()
    t = _texte()
    assert kprofil.default_usr.__doc__ and "xcc" in kprofil.default_usr.__doc__
    # profile o: plain cc lines -> no usr disk (default_usr returns None and leaves the environment alone)
    os.environ.pop("MUTOS_USR_DISK", None)
    assert kprofil.default_usr("/nonexistent", (kprofil.cc_zeilen(t, None),)) is None and "MUTOS_USR_DISK" not in os.environ
