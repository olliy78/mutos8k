"""Plan 53 B2a step 2: libc `sbrk` (userspace/libc/sbrk.s) detects the 16-bit wrap-around of break + increment.

Host (fast): the source has the checks (ENOMEM = 12 into r4, jump to cerror).
Guest (`gast`, original kernel, guest tool chain): tests/data/speichermangel/ksbrk.c is linked with the fixed sbrk.s (that object first) and
with the unfixed one (the shipped libc member via -lc); the unfixed run must show the wrap, the fixed run -1/ENOMEM with the break unchanged.
The guest `cc` takes the .s file; the run needs the emulator (skips without it).  Keep the work files: SBRK_ARBEIT=<dir>."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import sys

import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SBRK_S = pfade.ort("userspace", "libc", "sbrk.s")
KSBRK_C = os.path.join(ROOT, "tests", "data", "speichermangel", "ksbrk.c")
gast = pytest.mark.gast


def test_quelle_prueft_ueberlauf():
    s = open(SBRK_S, encoding="latin-1").read()
    assert "ld\tr4,#%000C" in s and "jp\tcerror" in s
    assert "jp\tult,$3" in s and "jp\tuge,$3" in s


def _lauf(tmp_path, mit_fix):
    sys.path.insert(0, os.path.join(ROOT, "tools", "kernel"))
    sys.path.insert(0, os.path.join(ROOT, "tools", "userspace"))
    import uspace as U
    import gast_as
    try:
        U.pruefe()
    except U.Fehlt as e:
        pytest.skip("missing: %s" % e)
    arbeit = os.environ.get("SBRK_ARBEIT") or str(tmp_path)
    arbeit = os.path.join(arbeit, "fix" if mit_fix else "orig")
    q = {"ksbrk.c": open(KSBRK_C, encoding="latin-1").read()}
    cc = "cd /tmp;cc -s -o ksbrk /mnt/ksbrk.c >/tmp/cc.err 2>&1;cd /mnt"
    if mit_fix:
        q["sbrk.s"] = open(SBRK_S, encoding="latin-1").read()
        cc = "cd /tmp;cc -s -o ksbrk /mnt/ksbrk.c /mnt/sbrk.s >/tmp/cc.err 2>&1;cd /mnt"
    befehle = [cc, "cd /tmp;/tmp/ksbrk >/tmp/out 2>&1;cd /mnt"]
    r = gast_as.gast_befehle(arbeit, q, befehle, ["out", "cc.err"], frist=6_000_000_000)
    return (r.get("out") or b"").decode("latin-1").replace("\r", ""), (r.get("cc.err") or b"").decode("latin-1")


@gast
def test_sbrk_ueberlauf_ohne_und_mit_behebung(tmp_path):
    ohne, err0 = _lauf(tmp_path, False)
    mit, err1 = _lauf(tmp_path, True)
    assert "done" in ohne, (ohne, err0)
    assert "done" in mit, (mit, err1)
    # without the fix: the wrap is not seen (returns a break, or the child dies without a line)
    assert "wrap_up: -1 errno=12 break_unchanged" not in ohne
    # with the fix
    assert "plain: ok" in mit
    assert "wrap_up: -1 errno=12 break_unchanged" in mit
    assert "wrap_down: -1 errno=12 break_unchanged" in mit
