"""Plan 64 S1: decoder for the EPA words (tools/plus/fpbefehle.py) against measured data (host only, fast).

tests/data/gleitkomma/as_mess.txt   source line | words the GUEST `as` produced for it | decoder text  (guest run of 2026-12-15, doc/plus/gleitkomma.md section 1)
tests/data/gleitkomma/libc_epa.txt  all EPA instructions of the shipped libc.a (z8kdis code trace): member, offset, words, decoder text
"""
import re
import sys

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import fpbefehle as F  # noqa: E402

DATA = PROJECT_ROOT / "tests" / "data" / "gleitkomma"


def _zeilen(name):
    return [z.rstrip("\n").split("\t") for z in (DATA / name).read_text().splitlines() if z.strip()]


def _w(s):
    return [int(x, 16) for x in s.split()]


def _norm(s):
    s = s.lower().replace("\t", " ").replace("rr0", "r0")
    return re.sub(r"%0*([0-9a-f]+)\(", lambda m: "%" + m.group(1) + "(", s)


def test_as_gemessen_dekodiert():
    n = 0
    for quelle, worte, text in _zeilen("as_mess.txt"):
        if "?" in text or quelle.startswith(("fsettrap", "frestrap", "fldm")):
            continue      # not used by c1/libc: FSETTRAP/FRESTRAP/FLDM are listed in the doc but not decoded in full
        ws = _w(worte)
        d = F.dekodiere(ws + [0] * (3 - len(ws)))
        assert d is not None and d[1] == len(ws), quelle
        assert d[0].replace("\t", " ") == text, quelle
        # the source line: register-register forms ignore the size suffix S/D, everything else decodes to the source (modulo format)
        qm, qo = _norm(quelle).split(" ", 1)
        tm, to = _norm(text).split(" ", 1)
        assert qo == to, (quelle, text)
        assert tm == qm or (re.match(r"^f\d,f\d$", qo) and qm[:-1] == tm and qm[-1] in "sd"), (quelle, text)
        n += 1
    assert n >= 200


def test_libc_epa_vollstaendig_dekodiert():
    z = _zeilen("libc_epa.txt")
    assert len(z) == 109
    assert all(t != "?" for _m, _o, _w2, t in z)
    for _m, _o, w2, t in z:
        d = F.dekodiere(_w(w2) + [0] * 3)
        assert d[0].replace("\t", " ") == t
    mn = {t.split()[0] for _m, _o, _w2, t in z}
    assert mn == {"fadd", "faddd", "fclr", "fcpfx", "fcpzx", "fdivd", "fld", "fldctl", "fldd", "flds", "fldil", "fldiq", "fmul", "fmuld", "fneg", "fsetmode", "fsub"}, mn
    # the members: 58 places in fltpr/ecvt/modf/gcvt (+ frexp = 59, wk_w4.md), ldexp 2, atof 44 (shipped), doscan 4
    per = {}
    for m, *_ in z:
        per[m] = per.get(m, 0) + 1
    assert per == {"atof": 44, "doscan": 4, "ecvt": 45, "fltpr": 6, "frexp": 1, "gcvt": 2, "ldexp": 2, "modf": 5}


def test_tabelle_hat_alle_fp_mnemonics():
    for n in ("FLD", "FLDS", "FLDD", "FADD", "FSUB", "FMUL", "FDIV", "FNEG", "FABS", "FINT", "FSQR", "FCP", "FCPX", "FCLR", "FCPFX", "FCPZX",
              "FLDIL", "FLDIQ", "FLDTL", "FLDTQ", "FLDCTL", "FSETMODE", "FSETTRAP", "FRESTRAP", "FLDM", "FLDBCD", "FREMSTEP", "FCPF", "FCPZ"):
        assert n in F.T, n
