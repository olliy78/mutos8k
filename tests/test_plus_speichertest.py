"""Plan 53 B2a step 3: the checked memory requests (doc/plus/speichermangel.md).

Host: every case of tools/plus/speichertest.py has sources that differ between the fixed tree and the commit before the fix, and the
test stubs exist.  Guest (`gast`, one case per test, minutes to ~1 h for sh/adb): the fixed program passes the case, the program built from the
unfixed sources (git show BASE) does not (red/green); both are linked with the failing malloc/sbrk of tests/data/speichermangel.
Keep the work files: SPEICHER_ARBEIT=<dir>."""
import os
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import speichertest as S   # noqa: E402

FAELLE = sorted(S.FAELLE)


def test_stubs_vorhanden():
    s = open(S.STUB, encoding="latin-1").read()
    assert "@K@" in s and "jp\tcerror" in s and "ld\tr4,#%000C" in s
    m = open(S.MSTUB, encoding="latin-1").read()
    assert "MFAILAT" in m and "MFAILSZ" in m and 'include "libmalloc.h"' in m
    for z in s.split("\n")[:3]:
        assert z.endswith("!"), z       # a comment of the guest assembler is closed by `!`


@pytest.mark.parametrize("name", FAELLE)
def test_quellen_fix_und_alt_unterscheiden_sich(name):
    var, koepfe = S.varianten(name, S.FAELLE[name]["k"])
    f, u = sorted(var)
    assert var[f] != var[u]
    # only the files of the program differ, the stub is the same text
    gleich = [k for k in var[f] if var[f][k] == var[u][k]]
    assert any(k in ("sbfail.s", "mfail.c") for k in gleich)
    assert len(gleich) < len(var[f])


@pytest.mark.gast
@pytest.mark.parametrize("name", FAELLE)
def test_fix_gruen_alt_rot(name, tmp_path):
    import uspace as U
    try:
        U.pruefe()
    except U.Fehlt as e:
        pytest.skip("missing: %s" % e)
    arbeit = os.environ.get("SPEICHER_ARBEIT") or str(tmp_path)
    gruen, rot, outs, _gr = S.lauf(name, os.path.join(arbeit, name))
    assert gruen, outs
    if S.FAELLE[name]["rot"]:
        assert rot, outs
