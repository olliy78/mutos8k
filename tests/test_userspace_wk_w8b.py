"""Guard for W8b (doc/userspace/wk_w8b.md): libc.a, crt0.o, mcrt0.o built in the guest.

Host parts (skip without the shipped disks / emulator):
* the `~f` rule of the older assembler: in the shipped libc.a every `~f` symbol has the value of the text symbol `_f` (118 of 118);
* the five A members have compiler-output/instruction sources (no data-word text), the variant `asx` differs from `as` only by the define.
The guest build itself (`w9d.py libc` + `vergleich`) is the round-trip proof; it takes about 25 minutes and is not run here.
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
import objformat as O  # noqa: E402
import uspace as U  # noqa: E402

LIBC = pfade.pfad("userspace", "libc")


@pytest.fixture(scope="module")
def shipped(tmp_path_factory):
    try:
        U.pruefe()
        return O.Archiv.lesen(U.libc_archiv(str(tmp_path_factory.mktemp("w8b"))))
    except U.Fehlt:
        pytest.skip("emulator or disk missing")


def test_tilde_f_is_the_text_address_of_the_function(shipped):
    n = bad = 0
    for m in shipped.mitglieder:
        o = O.Objekt.lesen(m.daten)
        text = {s.name: s.wert for s in o.syms if s.typ & 0x1f == 2}
        for s in o.syms:
            if s.name.startswith(b"~"):
                n += 1
                if text.get(b"_" + s.name[1:]) != s.wert:
                    bad += 1
    assert (n, bad) == (118, 0)


def test_a_members_are_instruction_sources():
    for name in ("fltpr", "frexp", "ldexp"):
        t = (LIBC / (name + ".s")).read_text()
        assert ("\tret" in t or "jp\tcret" in t) and "WV\t%5F00" not in t      # a real instruction text, not only data words
    for name in ("atof", "ecvt"):
        t = (LIBC / (name + ".s")).read_text()
        assert "~~" + name + ":" in t and "c_ module" in t     # compiler-output form


def test_asx_is_as_plus_one_define():
    t = (pfade.pfad("userspace", "as", "as_ini.c")).read_text()
    assert "#ifdef ASX" in t and "sectab[2].se_pc" in t     # ~f rule (W8b); the W8c section-symbol rule is in the same variant


def test_asx_plan_differs_from_as_only_by_the_define():
    try:
        import w9c
        a, x = w9c.plan_von("as"), w9c.plan_von("asx")
    except Exception as e:      # work directories of the ignored build outputs missing
        pytest.skip("plan not available: %s" % e)
    assert a["name"] == x["name"] == "as"
    diff = [f for f in a["quellen"] if a["quellen"][f] != x["quellen"][f]]
    assert diff == [f for f in a["quellen"] if f.endswith(".c")]      # W8c: the define in every .c (flag across modules)
    for f in diff:
        assert x["quellen"][f] == b"#define ASX 1\n" + a["quellen"][f]
