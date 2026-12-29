"""Plan 55 / 56 (plan 71 E2): man(1), /usr/man and the large V7 programs on the hard disk of mutos-plus.

  test_seiten        host: which pages go on the image (derived from its programs), .so resolved, names of 14 characters
  test_setzen        host, m8krun: every selected page set with the original nroff: no message, not empty
  test_platte        guest (`gast`): man and the programs from the hard disk, EM256 and EM1024, then fsck -n of the root
  test_bildschirm    guest: man on the terminal stops at --More--, Return goes on, q ends
"""
import os
import re
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "disks"))
import manbau  # noqa: E402

pytestmark = pytest.mark.skipif(pfade.system() != "plus", reason="man and the large programs: mutos-plus only (plan 66)")


def _abbild(em1024=True):
    import emu
    if emu.fehlt():
        pytest.skip("emulator project missing (MUTOS disks)")
    return manbau.abbild_pfade(em1024)


def test_seiten():
    pfade_abbild, fs = _abbild()
    d = manbau.dateien(pfade_abbild, lambda p: fs.inodes[fs.pfade[p]]["data"])
    seiten = {p: t for p, (t, _m) in d.items() if p.startswith("usr/man/man")}
    for p in seiten:
        assert len(d["usr/man/cat" + p[len("usr/man/man"):]][0]) > 100, p
    for p in ("man1/ls.1", "man1/cat.1", "man1/awk.1", "man1/make.1", "man1/cd.1", "man1/man.1", "man1/more.1", "man1/uname.1",
              "man1/kstat.1", "man1/hex.1", "man1/format.1", "man1/convert.1", "man2/open.2", "man3/printf.3s", "man4/tty.4",
              "man5/a.out.5", "man5/filsys.5"):
        assert "usr/man/" + p in seiten, p
    basis = manbau.auswahl({x.rsplit("/", 1)[1] for x, e in _abbild(False)[0].items() if e})[0]
    assert "man1/tbl.1" in basis and "man1/awk.1" not in basis and "man1/lint.1" not in basis     # E811: supplement only
    for p in ("man1/f77.1", "man1/factor.1", "man4/rk.4", "man2/phys.2"):     # no such program, device or call
        assert "usr/man/" + p not in seiten, p
    assert b"E811" in seiten["usr/man/man5/a.out.5"]                          # own page instead of the PDP-11 one
    for p, t in seiten.items():
        assert len(p.rsplit("/", 1)[1]) <= 14, p
        for ziel in re.findall(rb"^\.so +(\S+)", t, re.M):
            assert ziel.decode().lstrip("/") in pfade_abbild, (p, ziel)
    assert d["usr/bin/man"][1] == 0o755
    assert d["usr/lib/term/tab37"][0][:2] == b"\xe8\x07"


def test_setzen():
    """every selected page: set by the original nroff without a message, not empty, NAME section there"""
    _abbild()
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "m8krun"))
    import m8krun
    try:
        m8krun.programm()
    except m8krun.Fehlt as e:
        pytest.skip(str(e))
    assert manbau.pruefen() == 0


T_C = """main()
{
	int x;
	printf("%d\\n", x);
}
"""
AWK = "awk 'BEGIN { x[1] = 2; x[2] = 3; for (k in x) s += x[k]; print s, 7/2 }' </dev/null\n"   # a script: the shell's `too big` in the output
TABELLE = ".TS\nallbox;\nl r.\nitem\tcost\napple\t1.5\n.TE\n"


def _kern(em):
    if em == "em256":           # the current kernel: it refuses E811 with `too big` (plan 68 F1), the build kernel does not
        k = os.environ.get("K1520_PLUS_KERNEL")
        return dict(kernel=k) if k else {}
    k = os.environ.get("K1520_E831_KERNEL")
    if not k:
        pytest.skip("K1520_E831_KERNEL is not set")
    return dict(kernel=k, em=em)


@pytest.mark.gast
@pytest.mark.parametrize("em", ["em256", "em1024+mapper"])
def test_platte(tmp_path, em):
    import hdrun
    befehle = ["PATH=/m1/bin:$PATH:/v7/bin; export PATH",
               "man ls >m1", "man 1 ls >m2", "cmp m1 m2", "man nichtda >m3 2>e3 || :", "man uname >m4",
               "man -w ls a.out >w", "man 5 filsys >m5", "man -T1152 cat >m6",
               "sh a.sh >awk 2>&1 || :",
               "tbl tab >t1", "nroff -T1152 t1 >t2", "prep t.c >prep", "echo 'a mistaks here' >sp", "spell sp >spell 2>&1 || :",
               "lint t.c >lint 2>&1 || :", "sync || :", "/etc/fsck -n /dev/rrk4 >fsck 2>&1 || :"]
    rueck = ["m1", "m3", "e3", "m4", "w", "m5", "m6", "awk", "t2", "prep", "spell", "lint", "fsck"]
    dateien, x = {"tmp/tab": TABELLE, "tmp/t.c": T_C, "tmp/a.sh": AWK}, ()
    if em != "em256":                                    # the sh of the MUTOS disks does not run on the EM1024 kernel
        dateien["bin/sh"], x = hdrun.BAU.EM1024_ERSATZ["bin/sh"](None), ("bin/sh",)
        for p, (b, mode) in hdrun.BAU.grossprog_dateien(em1024=True).items():       # the E811 programs of the supplement
            dateien[p] = b
            x += (p,) if mode & 0o111 else ()
    r = hdrun.lauf(str(tmp_path), dateien, befehle, rueck, programme=False, ausfuehrbar=x, **_kern(em))
    t = {n: re.sub(".\x08", "", (r[n] or b"").decode("latin-1")) for n in rueck}
    assert "LS(1)" in t["m1"] and "ls - list contents of directory" in " ".join(t["m1"].split()), t["m1"][:600]
    assert t["e3"].strip() == "nichtda not found" and not t["m3"].strip(), (t["e3"], t["m3"])
    assert "uname - name of the system" in " ".join(t["m4"].split()), t["m4"]
    assert t["w"].split() == ["man1/ls.1", "man5/a.out.5"], t["w"]
    assert "FILSYS(5)" in t["m5"] and "s_isize" in t["m5"], t["m5"][:600]
    assert "catenate and print" in " ".join(t["m6"].split()), t["m6"][:600]      # with an option nroff sets the page
    assert "apple" in t["t2"] and "1.5" in t["t2"], t["t2"]
    assert t["prep"].split() == ["main", "int", "x", "printf", "d", "n", "x"], t["prep"]
    if em == "em256":                                    # E811 programs (awk, spell, lint) are not on the standard root
        assert "5 3.5" not in t["awk"] and "mistaks" not in t["spell"], (t["awk"], t["spell"])
    else:
        assert t["awk"] == "5 3.5\n", t["awk"]
        assert t["spell"] == "mistaks\n", t["spell"]
        assert '"t.c", line 4: warning: x may be used before set' in t["lint"], t["lint"]
    assert "Phase 5" in t["fsck"], t["fsck"]
    for wort in ("BAD", "DUP", "UNREF", "INCORRECT", "POSSIBLY", "FIX?", "CANNOT"):
        assert wort not in t["fsck"], t["fsck"]


@pytest.mark.gast
def test_nroff_gleich(tmp_path):
    """the host check of the pages holds for the guest: five pages set in both places give the same bytes"""
    import hdrun
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "m8krun"))
    import m8krun
    seiten = ["man1/ls.1", "man1/sh.1", "man1/tbl.1", "man3/printf.3s", "man5/filsys.5"]
    pfade_abbild, fs = _abbild()
    inhalt = lambda p: fs.inodes[fs.pfade[p]]["data"]
    try:
        d = manbau.dateien(pfade_abbild, inhalt)
        host = manbau.formatieren({p: d["usr/man/" + p][0] for p in seiten}, inhalt)
    except m8krun.Fehlt as e:
        pytest.skip(str(e))
    befehle = ["cd /usr/man"] + ["nroff -man %s >/tmp/o%d" % (p, i) for i, p in enumerate(seiten)]
    r = hdrun.lauf(str(tmp_path / "g"), {}, befehle, ["o%d" % i for i in range(len(seiten))], programme=False)
    for i, p in enumerate(seiten):
        assert r["o%d" % i] == host[p] and len(host[p]) > 200, p


@pytest.mark.gast
def test_bildschirm(tmp_path):
    import cpa
    import hdrun
    bild = str(tmp_path / "platte.img.gz")
    hdrun.BAU.bauen(bild, None, ausgabe=lambda *a: None)
    boot = hdrun.boot_disk(str(tmp_path), hdrun.BAUKERNEL)
    zeilen = ['gscreen "A>" 300000000', "keys M8KBOOT\\r", 'gscreen "login:" 1800000000', "g 10000000", "keys root\\r",
              "g 200000000", "keys man\\sls\\r", 'gscreen "More--" 3000000000', "g 20000000", "screen", "keys \\r",
              "g 100000000", "screen", "keys q\\r", "g 100000000", "keys echo\\sFERTIG\\r", 'gscreen "FERTIG" 600000000',
              "g 20000000", "screen"]
    log, haenger = hdrun.emulate(str(tmp_path), zeilen, bild, boot, 1200)
    assert not haenger, haenger
    schirm = cpa.schirm(log)
    assert "--More--" in log and "FERTIG" in schirm, schirm
