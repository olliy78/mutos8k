"""c2x variants per rule group (Plan 52 W10aj), host checks without the guest:
(1) every program is assigned the variant whose rule group holds all of its -x letters (nothing is built with a letter the variant refuses),
(2) the preprocessed source of each variant contains a group's code exactly when the variant has the group,
(3) the refusal of foreign group letters (xdeny) is in the source for exactly the letters of the missing groups -- except group C2X_ED (W10al2):
    a guard for E in the other variants would change (and grow) every other c2x binary, so E is refused on the host side only (pipeline.xcc_einstellung)."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))

pytestmark = pytest.mark.skipif(shutil.which("cpp") is None, reason="host cpp missing")

C2DIR = pfade.ort("userspace", "c2")


def _g():
    import c2gegen
    return c2gegen


def _cpp(defs):
    cmd = ["cpp", "-P", "-I" + C2DIR] + ["-D" + d for d in defs] + [os.path.join(C2DIR, "c20.c")]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


# groups whose letter the variants without it do not refuse inside c2x (see the module docstring)
KEIN_XDENY = ()     # K2: every group letter is refused inside c2x (patch wk_k1_xdeny.patch)


def test_program_gets_variant_with_its_letters():
    import pipeline
    import xcc
    g = _g()
    alle = "".join(g.GRUPPENBUCHSTABEN.values())
    for n in pipeline.PROGRAMME:
        v = g.c2x_variante(n)
        assert v in g.VARIANTEN
        fl = g.c2x_flags(n, xcc.REGELN, ("R3",))
        fremd = set(fl) & set(alle) - set(g.variante_erlaubt(v))
        assert not fremd, (n, v, fremd)
    # the three group programs get their own variants, everything else the base variant
    assert (g.c2x_variante("ld"), g.c2x_variante("cc"), g.c2x_variante("c0"), g.c2x_variante("as"), g.c2x_variante("convert")) == ("c2xld", "c2xcc", "c2xc0", "c2xas", "c2xcv")
    assert g.c2x_variante("ed") == "c2xed"
    # ... and each of them really uses its group letters (otherwise the variant would be pointless)
    assert set("fhij") <= set(g.c2x_flags("ld", xcc.REGELN, ("R3",)))
    assert "y" in g.c2x_flags("cc", xcc.REGELN, ("R3",))
    assert set("bl") <= set(g.c2x_flags("c0", xcc.REGELN, ("R3",)))
    assert "V" in g.c2x_flags("convert", xcc.REGELN, ("R3",))      # W10ak: R72-R76 only for convert
    assert not any("V" in g.c2x_flags(n, xcc.REGELN, ("R3",)) for n in pipeline.PROGRAMME if n != "convert")
    assert "E" in g.c2x_flags("ed", xcc.REGELN, ("R3",))           # W10al2: the ed-only rules R80-R89/R91
    assert not any("E" in g.c2x_flags(n, xcc.REGELN, ("R3",)) for n in pipeline.PROGRAMME if n != "ed")
    assert "P" in g.c2x_flags("cpp", xcc.REGELN, ("R3",))           # W10am: the cpp-only rules R101-R109, R111, R112
    assert not any("P" in g.c2x_flags(n, xcc.REGELN, ("R3",)) for n in pipeline.PROGRAMME if n != "cpp")
    assert not g.c2x_flags("c1", xcc.REGELN, ("R3",))               # W6n: c1 was built by the shipped c2 (all model rules off); its letters come per module from pipeline.xcc_je_modul
    assert g.c2x_variante("c1") == "c2xc1"
    assert not any("1" in g.c2x_flags(n, xcc.REGELN, ("R3",)) for n in pipeline.PROGRAMME if g.c2x_variante(n) != "c2xc1")
    assert not any("K" in g.c2x_flags(n, xcc.REGELN, ("R3",)) for n in pipeline.PROGRAMME)   # W10ap: K belongs to the kernel modules, no userspace program


def test_variant_source_has_group_code_only_when_selected():
    g = _g()
    marken = {"C2X_LD": '"rh3,rh3"', "C2X_CC": "xccpass()", "C2X_C0": '"r2,#%16"', "C2X_CV": "xcvpass()", "C2X_ED": "xedpass()", "C2X_CPP": "xqpass()", "C2X_C1": "xc1pass()", "C2X_HZ": "hzins()", "C2X_K": "xkpass()"}   # a text only the group's code contains
    for v, defs in g.VARIANTEN.items():
        t = _cpp(defs)
        for grp, m in marken.items():
            assert (m in t) == (grp in defs), (v, grp)
        fehlt = [x for x in marken if x not in defs and x not in KEIN_XDENY]
        assert ("xdeny(c)" in t) == bool(fehlt), v


def test_deny_letters_match_missing_groups():
    g = _g()
    for v, defs in g.VARIANTEN.items():
        t = _cpp(defs)
        verlangt = "".join(g.GRUPPENBUCHSTABEN[x] for x in g.GRUPPENBUCHSTABEN if x not in defs and x not in KEIN_XDENY)
        gef = "".join(re.findall(r"c == '(\w)'", "".join(re.findall(r"if \(c == '\w'[^)]*\)\s*xdeny\(c\);", t))))
        assert sorted(gef) == sorted(verlangt), (v, gef, verlangt)


def test_c2_program_takes_no_rule_letter():
    """W10an: the program c2 itself is built by the plain `cc -O` (every host rule R1-R133 is off for it: R1, R2, R3, R4, R10, R32 ... all made it
    worse against the original, doc/userspace/wk_w10an.md); so no c2x letter is ever passed for it."""
    import xcc
    g = _g()
    assert g.c2x_flags("c2", xcc.REGELN, ("R3",)) == ""


def test_host_deny_covers_every_group_letter():
    """K1: pipeline.xcc_pruefe_flags refuses ANY group letter (also E P 1 2 M H B K D, which c2x itself ignores silently) that the variant lacks."""
    import pipeline
    import pytest
    g = _g()
    for var, defs in g.VARIANTEN.items():
        ok = g.variante_erlaubt(var)
        for grp, letters in g.GRUPPENBUCHSTABEN.items():
            for c in letters:
                if c in ok:
                    pipeline.xcc_pruefe_flags("x", c, var)
                else:
                    with pytest.raises(SystemExit):
                        pipeline.xcc_pruefe_flags("x", c, var)
    pipeline.xcc_pruefe_flags("x", {"a.c": None, "b.c": "pcm"}, "c2x")      # general letters and None are fine
