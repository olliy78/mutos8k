"""Plan 62 O3/O4: c2 variant c2xkopt and its rule A2/A3 (letter Q, userspace/c2/c2x_kopt/c28.c): dead `inc SP,#n`.
Host only (host c2 = gcc -m32).  Proof by comparison on the whole kernel corpus: without the letter c2xkopt is the plain c2; with it only
`inc SP`/`add SP` lines disappear, exactly the sites that the independent length model of kopt_zaehlen.py finds, and a deliberately wrong
variant (c2xkoptx: the use of SP is not looked at) is caught by the same comparison."""
import difflib
import os
import re
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
import kopt_zaehlen as K  # noqa: E402


def _gcc32():
    try:
        r = subprocess.run(["gcc", "-m32", "-x", "c", "-c", "-", "-o", "/dev/null"], input=b"int x;", capture_output=True)
        return r.returncode == 0
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not _gcc32(), reason="gcc -m32 (host c2) missing")

KOPF = ("c_ module\n$NONSEGMENTED\nconstant\n\tFP\t:= r14\n\tSP\t:= r15\n\tX\t:= external\n\tG\t:= global\n\tPR\t:= procedure\n\tE\t:= entry\n"
        "\tL\t:= label\nX\tcsv\tPR\nX\tcret\tPR;\nX\t_g\tPR\nX\t_panic\tPR\nG\t_f\tPR\n~~f:\nE\ncall\tcsv\n")
FUSS = "end c_\n"


def _exe(variante):
    import hostc2
    with hostc2.sperre():
        if hostc2.veraltet(variante):
            hostc2.bauen(variante)
    return hostc2.exe(variante)


def _lauf(variante, text, flags=()):
    exe = _exe(variante)
    with tempfile.TemporaryDirectory() as d:
        ein, aus = os.path.join(d, "a.s0"), os.path.join(d, "a.s")
        open(ein, "w", encoding="latin-1").write(text)
        subprocess.run([exe] + list(flags) + [ein, aus], check=True, timeout=60)
        return open(aus, encoding="latin-1").read()


def _incs(text):
    return len(re.findall(r"^(?:inc|add)\tSP,#", text, re.M))


# ----------------------------------------------------------------------------------------------------------- hand-made sites
def _kern_fall(rumpf):
    return KOPF + rumpf + "end _f\n" + FUSS


def test_flags_werden_gelesen_dann_bleibt_inc():
    """`inc SP` followed by a conditional jump with no flag writer in between: the jump would read the flags of the deleted node"""
    t = _kern_fall("push\t@SP,%4(FP)\ncall\t_g\ninc\tSP,#%2\njp\teq\tL1\nldk\tr2,#1\nL1:\njp\tcret\n")
    assert _incs(_lauf("c2xkopt", t, ["-xQ"])) == _incs(_lauf("c2xkopt", t)) == 1


def test_flags_vom_naechsten_knoten_geschrieben_dann_weg():
    t = _kern_fall("push\t@SP,%4(FP)\ncall\t_g\ninc\tSP,#%2\ntest\tr2\njp\teq\tL1\nldk\tr2,#1\nL1:\njp\tcret\n")
    assert _incs(_lauf("c2xkopt", t)) == 1 and _incs(_lauf("c2xkopt", t, ["-xQ"])) == 0


def test_aufruf_dahinter_bleibt_der_erste_inc():
    t = _kern_fall("push\t@SP,%4(FP)\ncall\t_g\ninc\tSP,#%2\nld\tr3,@SP\ncall\t_g\ninc\tSP,#%2\njp\tcret\n")
    assert _incs(_lauf("c2xkopt", t)) == 2 and _incs(_lauf("c2xkopt", t, ["-xQ"])) == 1


def test_a3_hinter_panic_auch_mit_aufruf_dahinter():
    t = _kern_fall("push\t@SP,#%1\ncall\t_panic\ninc\tSP,#%2\nld\tr3,@SP\ncall\t_g\ninc\tSP,#%2\njp\tcret\n")
    assert _incs(_lauf("c2xkopt", t)) == 2 and _incs(_lauf("c2xkopt", t, ["-xQ"])) == 0


def test_a3_nicht_mit_marke_dazwischen():
    """a label between `call _panic` and the `inc` is a second way in: the node is executed"""
    t = _kern_fall("test\t%4(FP)\njp\teq\tL2\npush\t@SP,#%1\ncall\t_panic\nL2:\ninc\tSP,#%2\nld\tr3,@SP\ncall\t_g\ninc\tSP,#%2\njp\tcret\n")
    assert _incs(_lauf("c2xkopt", t)) == 2 and _incs(_lauf("c2xkopt", t, ["-xQ"])) == 1


# --------------------------------------------------------------------------------------------------------------- the corpus
def _korpus_diff(variante, flags):
    """-> {module: (text without rule, text with rule, [ordinal (among all inc/add SP lines of the module) of every deleted line], other changed lines)}"""
    s0, _fl, _o = K.korpus_lesen()
    erg = {}
    for m, t in sorted(s0.items()):
        b, c = _lauf("c2xkopt", t).splitlines(), _lauf(variante, t, flags).splitlines()
        nr, ordn = 0, {}
        for i, z in enumerate(b):
            if re.match(r"(?:inc|add)\tSP,#", z):
                ordn[i] = nr
                nr += 1
        weg, andere = [], 0
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, b, c, autojunk=False).get_opcodes():
            if tag == "delete" and all(i in ordn for i in range(i1, i2)):
                weg += [ordn[i] for i in range(i1, i2)]
            elif tag != "equal":
                andere += 1
        erg[m] = ("\n".join(b), "\n".join(c), weg, andere)
    return erg


def _modell(erg):
    """sites (module, ordinal) that the independent model of kopt_zaehlen.py finds in the output without the rule: A2 (every path to cret) and A3
    (behind call _panic, no label between: the model itself does not look at the label, so a labelled one is removed here)"""
    kern = K.Kern({m: v[0] for m, v in erg.items()})
    soll = set()
    for m in kern.c:
        code = m.items["text"]
        nr = 0
        for i, it in enumerate(code):
            if not (it.mn in ("inc", "add") and len(it.ops) == 2 and it.ops[0] == "SP" and it.ops[1].startswith("#")):
                continue
            if K.ist_inc_sp(it) and (K.pfad_nur_cret(m, i) or (i and code[i - 1].mn == "call" and code[i - 1].ops == ["_panic"] and not it.labels)):
                soll.add((m.name, nr))
            nr += 1
    return soll


def test_ohne_buchstabe_ist_c2xkopt_der_standard_c2():
    import hostc2
    s0, _fl, _o = K.korpus_lesen()
    plain = hostc2.exe(None)
    with hostc2.sperre():
        if hostc2.veraltet(None):
            hostc2.bauen(None)
    for m, t in sorted(s0.items()):
        with tempfile.TemporaryDirectory() as d:
            ein = os.path.join(d, "a.s0")
            open(ein, "w", encoding="latin-1").write(t)
            subprocess.run([plain, ein, os.path.join(d, "p.s")], check=True, timeout=60)
            assert open(os.path.join(d, "p.s"), encoding="latin-1").read() == _lauf("c2xkopt", t), m


def test_regel_loescht_genau_die_stellen_des_modells():
    erg = _korpus_diff("c2xkopt", ["-xQ"])
    weg = {(m, o) for m, v in erg.items() for o in v[2]}
    assert all(v[3] == 0 for v in erg.values())             # nothing else changes: no line added, no other line removed
    assert weg == _modell(erg)
    assert len(weg) == 190                                   # measured: 179 A2 + 11 A3 (the 12th A3 of the model has a label)
    kern0 = K.Kern({m: v[0] for m, v in erg.items()})
    kern1 = K.Kern({m: v[1] for m, v in erg.items()})
    assert (kern0.text + kern0.data) - (kern1.text + kern1.data) == 380   # 190 x 2 B; the Kern of kopt_zaehlen without the guest correction of 3 djnz loops (+6 B)


def test_falsche_regel_wird_erkannt():
    """c2xkoptx does not look at the use of SP: it deletes sites in front of calls/pushes, which the independent model does not find"""
    erg = _korpus_diff("c2xkoptx", ["-xQ"])
    weg = {(m, o) for m, v in erg.items() for o in v[2]}
    assert weg - _modell(erg)                                # sites the model refuses
    assert len(weg) > 190
