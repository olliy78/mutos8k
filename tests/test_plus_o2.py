"""Plan 62 O2: source savings in segment 0 of the plus kernel (dev0 with -O, empty stubs and dead text-sharing code under -DPLUSCFG).
Host only (the corpus run needs gcc -m32 = host c2).  The guest proof of the changes is the regression set (plan 60); these tests keep the
savings from silently coming back and check the device accesses of dev0 in the c2 output (doc/plus/kopt.md section 3)."""
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
import kopt_korpus  # noqa: E402
import kopt_zaehlen as K  # noqa: E402

STUBS = ("kstub", "expand", "sureg", "xalloc", "xstub1", "xstub2", "xlock", "xunlock", "xccdec", "xumount", "xrele", "grow", "xfree", "lpsgtty")
STAYS = ("nulldev", "nodev", "nullsys")          # their addresses stand in the tables of conf.c / sysent.c
PLUSCFG_MODULES = ("fio", "sig", "lp", "sys4", "text", "ureg", "dev0", "slp", "sys1", "trap", "main", "machdep", "sys3")
# measured on the O2 kernel (doc/plus/kopt.md section 3): text + data of the guest-built kernel; a new c2 rule or a new module may lower it,
# anything above means a saving was lost.
TEXT_DATA_MAX = 35786   # plan 70 P1: +6 (waits for 8 MHz)


def _gcc32():
    try:
        r = subprocess.run(["gcc", "-m32", "-x", "c", "-c", "-", "-o", "/dev/null"], input=b"int x;", capture_output=True)
        return r.returncode == 0
    except OSError:
        return False


needs_gcc = pytest.mark.skipif(not _gcc32(), reason="gcc -m32 (host c2) missing")


def test_dev0_mit_O_und_pluscfg_in_den_bauregeln():
    flags = kopt_korpus.module_flags()
    assert "-O" in flags["dev0"].split()
    for m in PLUSCFG_MODULES:
        assert "-DPLUSCFG" in flags[m].split(), m


@needs_gcc
def test_stummel_weg_und_tabelleneintraege_bleiben():
    kern = K.kern_aus_korpus()
    namen = {f[:8].lstrip("_") for m in kern.c for f in m.funktionen}
    for s in STUBS:
        assert s[:8] not in namen, s
    for s in STAYS:
        assert s in namen, s
    # no call is left either (the linker would not find the function)
    aufrufe = {it.ops[0].lstrip("_")[:8] for m in kern.module for it in m.items["text"] if it.mn == "call" and it.ops}
    assert not aufrufe & set(s[:8] for s in STUBS)


@needs_gcc
def test_groesse_haelt_die_ersparnis():
    kern = K.kern_aus_korpus()
    assert TEXT_DATA_MAX and kern.text + kern.data <= TEXT_DATA_MAX


# --------------------------------------------------------------------------------------------- device accesses of dev0 (c2 with -O)
def _funktionen(text):
    """{function: [instruction lines]} of a c2 output (marker `~~name:`)"""
    d, cur = {}, None
    for ln in text.splitlines():
        m = re.match(r"^~~(\w+):", ln)
        if m:
            cur = m.group(1)
            d[cur] = []
        elif cur:
            d[cur].append(ln.strip())
    return d


def _mailbox(zeilen, reg):
    """the accesses through the mailbox pointer register (`%N(rK)` or `@rK`), in order"""
    return [z for z in zeilen if "(%s)" % reg in z or re.search(r"@%s\b" % reg, z)]


@needs_gcc
def test_dev0_postfachzugriffe_mit_und_ohne_O():
    s0, flags, _ = K.korpus_lesen()
    ohne = _funktionen(K.c2_lauf({"dev0": s0["dev0"]}, {"dev0": "-DPLUSCFG"})["dev0"])
    mit = _funktionen(K.c2_lauf({"dev0": s0["dev0"]}, {"dev0": "-O -DPLUSCFG"})["dev0"])
    assert list(ohne) == list(mit)
    if "fdopen" not in mit:
        pytest.skip("dev0 is switched off in the plus build (plan 65 L1, FDDRV): the corpus module holds no function; the check stays for a corpus with FDDRV")
    # the mailbox pointer is r12 in fdopen/fdstart, r13 in fdintr (register variable order of the source)
    for f, r in (("fdopen", "r12"), ("fdintr", "r13")):
        assert _mailbox(mit[f], r) == _mailbox(ohne[f], r), f      # every load and store identical, in order
    # fdstart: the loads are identical; of the stores to mb_cnt (%8) only duplicates of one path are merged (the tails of the
    # seek paths are shared), the doorbell sequence of the issue block is intact and last: mb_cmd, mb_unit, mb_dir, mb_stat = 0, mapalloc
    a, b = _mailbox(ohne["fdstart"], "r12"), _mailbox(mit["fdstart"], "r12")
    laden = lambda z: [x for x in z if x.startswith(("ldb\trl2", "ld\tr2"))]       # noqa: E731
    assert laden(a) == laden(b)
    assert b[-4:] == ["ldb\t@r12,#%6", "ldb\t%1(r12),rl2", "ldb\t%2(r12),rl2", "clrb\t%3(r12)"] == a[-4:]
    ende = mit["fdstart"]
    i = ende.index("clrb\t%3(r12)")
    assert ende[i + 1:i + 5] == ["push\t@SP,#%6", "push\t@SP,r12", "call\t_mapallo", "inc\tSP,#%4"]
