"""Plan 62 O3: profile switch tools/plus/kprofil.py (host part): which lines of mk1/Makefile it rewrites."""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
import kprofil  # noqa: E402

PLUS = os.path.join(ROOT, "kernel", "plus")


def _texte():
    return open(os.path.join(PLUS, "mk1")).read() + open(os.path.join(PLUS, "Makefile")).read()


def test_alle_cc_zeilen_werden_xcc_zeilen():
    t = _texte()
    n = len(re.findall(r"^\tcc -O ", t, re.M))
    assert n == 30                                   # every C module of the kernel is built with -O (plan 62 O2: dev0 too)
    neu = kprofil.cc_zeilen(t, "Q")
    assert len(re.findall(r"^\txcc -XQ -O ", neu, re.M)) == n and not re.search(r"^\tcc ", neu, re.M)
    assert kprofil.cc_zeilen(t, "").count("\txcc -X -O ") == n    # profile kopt0: -X without letters


def test_profil_o_aendert_nichts_und_namen():
    assert kprofil.PROFILE["o"] is None
    assert kprofil.PROFILE["kopt0"][:2] == ("c2xkopt", "") and kprofil.PROFILE["kopt"][1] == "QRCLNU"


def test_heisse_module_ohne_buchstabe_c():
    t = _texte()
    neu = kprofil.cc_zeilen(t, "QRCLNU", {m: "QRLNU" for m in kprofil.HEISS})
    for m in kprofil.HEISS:
        assert re.search(r"^\txcc -XQRLNU -O .*/%s\.c$" % m, neu, re.M), m
    assert len(re.findall(r"^\txcc -XQRCLNU -O ", neu, re.M)) == 30 - len(kprofil.HEISS)
    assert set(kprofil.HEISS) == {"clock", "trap", "bio", "slp", "tty", "tty2"}
