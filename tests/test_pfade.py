"""Plan 66: the split tree (tools/pfade.py).

* mutos8000/ never refers to mutos-plus/ (the way is one-way: plus reads the original, never the other way round);
* a component exists in mutos-plus/ only when plus changed it: equal copies are not allowed (they belong to mutos8000/ only);
* the mapping of the logical paths gives each system the tree it had as its own worktree before plan 66.
"""
import os
import subprocess

import pytest

import pfade

REPO = pfade.REPO


def _git_dateien(*pfade_):
    return subprocess.run(["git", "-C", REPO, "ls-files", "--", *pfade_], capture_output=True, text=True, check=True).stdout.split()


def test_mutos8000_verweist_nicht_auf_plus():
    bad = []
    for f in _git_dateien("mutos8000"):
        p = os.path.join(REPO, f)
        if os.path.splitext(f)[1] in (".hfe", ".td0", ".zip", ".dmk", ".bin", ".a", ".com", ".img", ".gz"):
            continue
        try:
            t = open(p, encoding="latin-1").read()
        except OSError:
            continue
        if "mutos-plus/" in t:
            bad.append(f)
    assert not bad, "mutos8000/ refers to mutos-plus/: %s" % bad


def test_keine_gleichen_kopien_in_plus():
    """Every component of mutos-plus/userspace that has a counterpart in mutos8000/ differs from it (else it belongs to mutos8000/ only)."""
    gleich = []
    for base in ("userspace", "userspace/ergaenzung"):
        plus = os.path.join(REPO, pfade.PLUS, base)
        for n in sorted(os.listdir(plus)) if os.path.isdir(plus) else []:
            if base == "userspace" and n == "ergaenzung":
                continue
            a = "%s/%s/%s" % (pfade.M8K, base, n)
            b = "%s/%s/%s" % (pfade.PLUS, base, n)
            if not os.path.isdir(os.path.join(REPO, a)) or not pfade._ist_komponente(b):
                continue
            ta = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD:" + a], capture_output=True, text=True).stdout.strip()
            tb = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD:" + b], capture_output=True, text=True).stdout.strip()
            if ta and ta == tb:
                gleich.append(n)
    assert not gleich, "identical copies in mutos-plus/ (keep them in mutos8000/ only): %s" % gleich


@pytest.mark.parametrize("logisch,m8k,plus", [
    ("userspace/dd/dd.c", "mutos8000/userspace/dd/dd.c", "mutos-plus/userspace/dd/dd.c"),
    ("userspace/cat/cat.c", "mutos8000/userspace/cat/cat.c", "mutos8000/userspace/cat/cat.c"),
    ("userspace/cat/work/bau", "mutos8000/userspace/cat/work/bau", "mutos-plus/arbeit/userspace/cat/work/bau"),
    ("userspace/ergaenzung/yacc/yacc.c", "mutos8000/userspace/ergaenzung/yacc/yacc.c", "mutos8000/userspace/ergaenzung/yacc/yacc.c"),
    ("userspace/ergaenzung/yacc/fertig/yacc.bin", "mutos8000/userspace/ergaenzung/yacc/fertig/yacc.bin",
     "mutos-plus/userspace/ergaenzung/yacc/fertig/yacc.bin"),
    ("userspace/ergaenzung/sed/sed0.c", "mutos8000/userspace/ergaenzung/sed/sed0.c", "mutos-plus/userspace/ergaenzung/sed/sed0.c"),
    ("kernel/c/slp.c", "mutos8000/kernel/c/slp.c", "mutos-plus/kernel/c/slp.c"),
    ("kernel/karte/karte.txt", "mutos8000/kernel/karte/karte.txt", "mutos8000/kernel/karte/karte.txt"),
    ("kernel/plus/low.s", "mutos-plus/kernel/asm/low.s", "mutos-plus/kernel/asm/low.s"),
    ("mutos_io/cpa/src/mutoscpa.mac", "mutos-plus/mutos_io/src/mutoscpa.mac", "mutos-plus/mutos_io/src/mutoscpa.mac"),
    ("mutos_io/src/mutosio.mac", "mutos8000/mutos_io/src/mutosio.mac", "mutos8000/mutos_io/src/mutosio.mac"),
    ("disks/original", "mutos8000/disks/original", "mutos8000/disks/original"),
    ("disks/gebaut/x.hfe", "mutos8000/disks/gebaut/x.hfe", "mutos-plus/disks/gebaut/x.hfe"),
    ("versuche/plus_cpa/itest.py", "mutos-plus/versuche/cpa/itest.py", "mutos-plus/versuche/cpa/itest.py"),
    ("versuche/plus_em1024/spiegel.mac", "em1024mmu/versuche/spiegel.mac", "em1024mmu/versuche/spiegel.mac"),
    ("doc/plus/kregress.md", "mutos-plus/doc/kregress.md", "mutos-plus/doc/kregress.md"),
    ("tools/emu.py", "tools/emu.py", "tools/emu.py"),
])
def test_abbildung(logisch, m8k, plus):
    assert os.path.relpath(pfade.ort(logisch, system="mutos8000"), REPO) == m8k
    assert os.path.relpath(pfade.ort(logisch, system="plus"), REPO) == plus
    for s, phys in (("mutos8000", m8k), ("plus", plus)):
        if "arbeit" not in phys:
            assert pfade.logisch(phys) == logisch or phys == "tools/emu.py"


def test_ueberlagerung_braucht_eintraege():
    with pytest.raises(ValueError):
        pfade.ort("userspace", system="plus")
    namen = pfade.eintraege("userspace", "ergaenzung", system="plus")
    assert "yacc" in namen and "sed" in namen and "chgrp" in namen
    assert pfade.eintraege("userspace", "ergaenzung", system="mutos8000") == ["chgrp", "yacc"]
    assert "cat" in pfade.eintraege("userspace", system="plus") and "kregress" in pfade.eintraege("userspace", system="plus")


@pytest.mark.parametrize("skript,erwartet", [("tools/plus/kregress.py", "plus"), ("mutos-plus/versuche/seg0/seg0_analyse.py", "plus"),
                                             ("em1024mmu/x.py", "plus"), ("tools/userspace/pipeline.py", "mutos8000"),
                                             ("mutos8000/mutos_io/build.py", "mutos8000")])
def test_vorgabe_nach_skript(monkeypatch, skript, erwartet):
    """Without MUTOS_SYSTEM a plus script works on plus, everything else on the original; the variable always wins."""
    monkeypatch.delenv("MUTOS_SYSTEM", raising=False)
    monkeypatch.setattr("sys.argv", [os.path.join(REPO, skript)])
    assert pfade.system() == erwartet
    monkeypatch.setenv("MUTOS_SYSTEM", "mutos8000")
    assert pfade.system() == "mutos8000"


def test_shellskripte_nutzen_pfade():
    """Shell scripts in tools/ reach system files only through `tools/pfade.py --ort` (the U2 rewrite covered Python only:
    gast_lauf.sh still read $REPO/kernel/h after the move)."""
    import re
    alt = re.compile(r'(REPO|ROOT|WURZEL)\}?"?/(kernel|mutos_io|userspace|disks|versuche|doc/plus)\b')
    bad = [f for f in _git_dateien("tools", "mk") if (f.endswith(".sh") or f == "mk")
           and alt.search(open(os.path.join(REPO, f), encoding="latin-1").read())]
    assert not bad, bad


def test_pfade_kommandozeile():
    r = subprocess.run(["python3", "-I", os.path.join(REPO, "tools", "pfade.py"), "--ort", "kernel/h"], capture_output=True, text=True,
                       env=dict(os.environ, MUTOS_SYSTEM="plus"), check=True)
    assert r.stdout.strip() == os.path.join(REPO, "mutos-plus", "kernel", "h")
