"""Plan 68 F1 part 2: the programs that look at an a.out header know E810 (ld -n), E811 (ld -i) and E831 (overlays).

nm, size, strip, adb, nlist (libc) are built in the guest from the plus sources (cc -O -s), ranlib, vmake and file come from their
checked-in builds (erg.py).  Every program runs next to its previous version (the programs of the MUTOS disks; for ranlib, vmake and
file the builds of commit OLD) on the same files:

  E807   both print the same
  E810   the new one handles it, the old one refuses it (ranlib/vmake/nm/size/strip/nlist), adb finds no symbols
  E811   as E810 (nm, size, strip know it already)
  E831   a file made on the host from the E811 one: overlay header of 32 bytes behind the a.out header, two overlays

One build run on the build kernel, one run per kernel (em256, em1024+mapper).  Kernels as test_plus_e810.py.
$AOUT_ARBEIT keeps the work files (a finished build run there is used again).
"""
import os
import re
import struct
import subprocess

import pytest

import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
from kernbau import uebersetzen  # noqa: E402
from conftest import PROJECT_ROOT
from test_plus_e810 import (E807, E810, E811, E831, LINK, FRIST, PROG_C, V7INC, _kernel, _laden, _lauf, _speichern, _text,
                            _werkzeug, kopf, symbole)

gast = pytest.mark.gast
OLD = "374cb6d"                     # last commit before plan 68 F1 part 2
NEU = ("nm", "size", "strip", "adb", "nl")
ERG = ("ranlib", "vmake", "file")
FORMATE = ("807", "810", "811", "831")

NL_C = r"""#include <a.out.h>
struct nlist nl[] = { { "_main" }, { "_zahlen" }, { "_summe" }, { "_frei" }, { "nosuch" }, { "" } };

main(argc, argv)
char **argv;
{
	register i;

	printf("%d\n", nlist(argv[1], nl));
	for (i = 0; i < 5; i++)
		printf("%.8s %x %x\n", nl[i].n_name, nl[i].n_type, nl[i].n_value);
}
"""
ABRT_C = "int v = 4711;\nmain()\n{\n\tabort();\n}\n"
# one command per line; the debuggee writes into its own file
ADB_CMDS = """zahlen?8d
main?4i
$m
summe:b
:r x yz >run_ad
$c
zahlen/8d
summe:d
:c
$q
"""


# the separate-space formats (not runnable): text with ?, data through the second map with ?*
ADB_SEP = """main?4i
zahlen?*8d
$m
$q
"""


def _runden(n, g=4096):
    return (n + g - 1) // g * g


def e831(b811, overlays=(4096, 8192)):
    """E831 file from an E811 one: base text filled up to 4 KB, overlay header, overlays, data, symbols.  The data addresses stay
    (separate data space)."""
    h = kopf(b811)
    text, t = b811[16:16 + h["text"]], _runden(h["text"])
    ovh = [max(overlays)] + list(overlays) + [0] * (15 - len(overlays))
    kopfw = [E831, t, h["data"], h["bss"], h["syms"], h["entry"], h["pad"], h["flag"]]
    return (struct.pack(">8H", *kopfw) + struct.pack(">16H", *ovh) + text.ljust(t, b"\0")
            + b"".join(bytes([0xA0 + i]) * n for i, n in enumerate(overlays)) + b811[16 + h["text"]:])


def gestrippt(b):
    """what strip must produce"""
    w = list(struct.unpack(">8H", b[:16]))
    ende = len(b) - w[4]
    w[4], w[7] = 0, w[7] | 1
    return struct.pack(">8H", *w) + b[16:ende]


def _platte(disk, pfad_, arbeit):
    import sys
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
    import uspace
    return uspace.platte_holen(disk, pfad_, str(arbeit))


def _alt(tmp):
    """the previous versions of the programs"""
    aus = {"nm": _platte("cmd", "bin/nm", tmp), "size": _platte("cmd", "bin/size", tmp), "strip": _platte("cmd", "bin/strip", tmp),
           "adb": _platte("bin", "adb", tmp), "ar": _platte("cmd", "bin/ar", tmp)}
    for n in ERG:
        p = "%s:mutos-plus/userspace/ergaenzung/%s/fertig/%s.bin" % (OLD, n, n)
        aus[n] = subprocess.run(["git", "-C", str(PROJECT_ROOT), "show", p], capture_output=True, check=True).stdout
    return aus


def _erg_neu():
    import sys
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
    import erg
    aus = {}
    for n in ERG:
        with open(erg.bereitstellen(n), "rb") as f:
            aus[n] = f.read()
    return aus


def _quelle(*teile):
    return pfade.pfad(*teile, system="plus").read_bytes()


def _bau(hdrun, arbeit):
    """test programs (E807/E810/E811 of the same object) and the new programs"""
    d = {"b/ld.c": _quelle("userspace", "ld", "ld.c"), "b/prog.c": PROG_C, "b/abrt.c": ABRT_C, "b/nl.c": NL_C,
         "b/nlist.c": _quelle("userspace", "libc", "nlist.c"), "b/nlist0.c": pfade.pfad("userspace", "libc", "nlist.c", system="mutos8000").read_bytes()}
    for n, f in (("nm", "nm.c"), ("size", "size.c"), ("strip", "strip.c")):
        d["b/" + f] = _quelle("userspace", n, f)
    adb = pfade.pfad("userspace", "adb", system="plus")
    for p in sorted(adb.iterdir()):
        if p.suffix in (".c", ".h"):
            d["b/adb/" + p.name] = p.read_bytes()
    for h in ("types.h", "param.h", "dir.h", "reg.h", "user.h"):
        d["b/adb/" + h] = _quelle("kernel", "h", h)
    d["b/adb/setjmp.h"] = (V7INC / "setjmp.h").read_bytes()
    b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1", "cc -O -c prog.c >/tmp/prog.log 2>&1",
         "cc -O -c abrt.c >>/tmp/prog.log 2>&1"]
    for m, o in (("807", ""), ("810", "-n"), ("811", "-i")):
        b.append("/tmp/ldn %s %s -o /tmp/p%s prog.o -lc" % (o, LINK, m))
        b.append("/tmp/ldn %s %s -o /tmp/a%s abrt.o -lc" % (o, LINK, m))
    b += ["cc -O -s -o /tmp/nm nm.c >/tmp/nm.log 2>&1", "cc -O -s -o /tmp/size size.c >/tmp/size.log 2>&1",
          "cc -O -s -o /tmp/strip strip.c >/tmp/strip.log 2>&1", "cc -O -s -o /tmp/nl nl.c nlist.c >/tmp/nl.log 2>&1",
          "cc -O -s -o /tmp/nl0 nl.c nlist0.c >>/tmp/nl.log 2>&1", "cd adb && cc -O -s -I. -o /tmp/adb *.c >/tmp/adb.log 2>&1"]
    rueck = ["p807", "p810", "p811", "a807", "a810", "a811", "nm", "size", "strip", "adb", "nl", "nl0"]
    return uebersetzen(arbeit, d, b, rueck)


@pytest.fixture(scope="module")
def bau(tmp_path_factory):
    hdrun = _werkzeug()
    wurzel = os.environ.get("AOUT_ARBEIT") or str(tmp_path_factory.mktemp("aout"))
    fertig = os.path.join(wurzel, "fertig")
    namen = ["p807", "p810", "p811", "a807", "a810", "a811", "nm", "size", "strip", "adb", "nl", "nl0"]
    erg = _laden(fertig, namen)
    if erg is None:
        erg = _bau(hdrun, os.path.join(wurzel, "bau"))
        _speichern(fertig, erg)
    erg["p831"] = e831(erg["p811"])
    erg["alt"] = _alt(os.path.join(wurzel, "alt"))
    erg["alt"]["nl"] = erg.pop("nl0")
    erg["neu"] = dict({n: erg[n] for n in NEU}, **_erg_neu())
    return erg


@pytest.fixture(scope="module", params=[("K1520_E810_KERNEL", "mutos_1216.plus-p7", "em256"),
                                        ("K1520_E810_KERNEL_EM1024", "mutos_1216.plus-p7-em1024", "em1024+mapper")],
                ids=["em256", "em1024"])
def lauf(request, bau, tmp_path_factory):
    env, name, em = request.param
    hdrun = _werkzeug()
    kern = _kernel(env, name)
    d, x = {}, []
    for n, b in bau["neu"].items():
        d["t/n" + n] = b
    for n, b in bau["alt"].items():
        d["t/o" + n] = b
    for n in ("p807", "p810", "p811", "p831", "a807", "a810", "a811"):
        d["t/" + n] = bau[n]
    x = list(d)
    d["t/cmds"] = ADB_CMDS
    d["t/cmdsx"] = ADB_SEP
    for f in FORMATE:
        d["t/mk%s" % f] = "x: l%s.a((_summe))\n\techo made %s\n" % (f, f)
    b = ["cp /t/* /tmp"]
    rueck = []

    def cmd(aus, c):
        b.append("%s >%s 2>&1; echo $? >r%s" % (c, aus, aus))
        rueck.extend((aus, "r" + aus))

    for f in FORMATE:
        for v in "no":
            b.append("echo step %s %s" % (v, f))
            cmd("%snm%s" % (v, f), "./%snm -n p%s" % (v, f))
            cmd("%ssi%s" % (v, f), "./%ssize p%s" % (v, f))
            cmd("%snl%s" % (v, f), "./%snl p%s" % (v, f))
            cmd("%sfi%s" % (v, f), "./%sfile p%s" % (v, f))
            b.append("cp p%s %ss%s" % (f, v, f))
            cmd("%sst%s" % (v, f), "./%sstrip %ss%s" % (v, v, f))
            rueck.append("%ss%s" % (v, f))
            # vmake first: V7 make reads every member as an object, a __.SYMDEF stops it
            b.append("rm -f l%s.a; ./oar r l%s.a p%s >ar.log 2>&1" % (f, f, f))
            cmd("%smk%s" % (v, f), "./%svmake -f mk%s" % (v, f))
            # ranlib works in the current directory and calls ar
            cmd("%sra%s" % (v, f), "./%sranlib l%s.a" % (v, f))
            cmd("%ssy%s" % (v, f), "./oar p l%s.a __.SYMDEF | wc -c" % f)
    for f in ("807", "810"):
        cmd("run%s" % f, "./ns%s x yz" % f)
    for f in FORMATE:
        for v in "no":
            cmd("%sad%s" % (v, f), "./%sadb p%s <%s" % (v, f, "cmds" if f in ("807", "810") else "cmdsx"))
            if f in ("807", "810"):
                b.append("cp run_ad %sdbg%s; rm -f run_ad" % (v, f))
                rueck.append("%sdbg%s" % (v, f))
    for f in ("807", "810"):
        b.append("rm -f core; sh -c './a%s' >ab.log 2>&1; echo $? >ab.rc" % f)
        cmd("core%s" % f, "echo 'v/d' | ./nadb a%s core" % f)
    erg = _lauf(hdrun, tmp_path_factory.mktemp("lauf") / "l", d, b, rueck, ausfuehrbar=x, kernel=kern, em=em, frist=FRIST * 3)
    if os.environ.get("AOUT_ARBEIT"):                                              # the results, for looking at them
        _speichern(os.path.join(os.environ["AOUT_ARBEIT"], "aus"), erg)
    return {n: (v if re.match(r"[no]s\d", n) else _text(v)) for n, v in erg.items()}


def _zahlen(t):
    return "3 1 4 1 5 9 2 6" in " ".join(t.split())


@gast
def test_dateien(bau):
    assert [kopf(bau["p" + f])["magic"] for f in FORMATE] == [E807, E810, E811, E831]
    assert kopf(bau["p810"])["text"] % 4096 == 0 and kopf(bau["p831"])["text"] % 4096 == 0


@gast
def test_nm(bau, lauf):
    assert lauf["nnm807"] == lauf["onm807"] and lauf["nnm811"] == lauf["onm811"]
    for f, quelle in (("810", "p810"), ("831", "p811")):
        aus = {z.split()[2]: int(z.split()[0], 16) for z in lauf["nnm" + f].split("\n") if len(z.split()) == 3 and z.split()[1].isupper()}
        s = symbole(bau[quelle])
        assert s and all(aus.get(n) == w for n, w in s.items()), f
        assert "bad format" in lauf["onm" + f]


@gast
def test_size(bau, lauf):
    assert lauf["nsi807"] == lauf["osi807"] and lauf["nsi811"] == lauf["osi811"]
    for f in ("810", "831"):
        h = kopf(bau["p" + f])
        z = lauf["nsi" + f].split("\n")
        assert z[0].lower().startswith("%x+%x+%x = %d" % (h["text"], h["data"], h["bss"], h["text"] + h["data"] + h["bss"])), z
        assert "not an object file" in lauf["osi" + f]
    assert lauf["nsi831"].split("\n")[1].lower() == "overlays: 1000+2000 = 12288b = 03000b"


@gast
def test_strip(bau, lauf):
    for f in FORMATE:
        assert lauf["rnst" + f].strip() == "0", lauf["nst" + f]
        assert lauf["ns" + f] == gestrippt(bau["p" + f]), f
    assert lauf["os807"] == lauf["ns807"] and lauf["os811"] == lauf["ns811"]
    for f in ("810", "831"):
        assert "not in a.out format" in lauf["ost" + f] and lauf["os" + f] == bau["p" + f]
    # the stripped programs still run
    assert "sum 31 zz 1" in lauf["run807"] and lauf["run810"] == lauf["run807"]


@gast
def test_nlist(bau, lauf):
    assert lauf["nnl807"] == lauf["onl807"] and lauf["nnl811"] == lauf["onl811"]
    for f, quelle in (("807", "p807"), ("810", "p810"), ("811", "p811"), ("831", "p811")):
        s = symbole(bau[quelle])
        z = [x.split() for x in lauf["nnl" + f].split("\n")[1:6]]
        assert lauf["nnl" + f].split("\n")[0] == "0"
        assert [int(x[2], 16) for x in z[:4]] == [s[n] for n in ("_main", "_zahlen", "_summe", "_frei")], (f, z)
    for f in ("810", "831"):
        assert lauf["onl" + f].split("\n")[0] == "-1"


@gast
def test_file(lauf):
    assert lauf["nfi807"] == lauf["ofi807"]
    for f, wort in (("810", "pure executable"), ("811", "separate executable"), ("831", "separate overlaid executable")):
        assert lauf["nfi" + f].strip() == "p%s:\t%s not stripped" % (f, wort)
        assert "executable" not in lauf["ofi" + f]


@gast
def test_ranlib_vmake(bau, lauf):
    for f, quelle in (("807", "p807"), ("810", "p810"), ("811", "p811"), ("831", "p811")):
        assert "made %s" % f in lauf["nmk" + f] and lauf["rnmk" + f].strip() == "0", lauf["nmk" + f]
        assert lauf["rnra" + f].strip() == "0", lauf["nra" + f]
        assert int(lauf["nsy" + f]) == 12 * len([n for n in symbole(bau[quelle])]), (f, lauf["nsy" + f])
    for f in ("807", "811"):
        assert "made %s" % f in lauf["omk" + f] and lauf["osy" + f] == lauf["nsy" + f]
    for f in ("810", "831"):
        assert int(lauf["osy" + f]) == 0, lauf["osy" + f]
        assert "made %s" % f not in lauf["omk" + f] and "is not an object module" in lauf["omk" + f], lauf["omk" + f]


def _leer(t):
    """one blank for every run of blanks and tabs: the c1 of the original miscompiles `charpos()%width`, the old adb fills its
    columns wrongly; the new one is right (plan 71 A2/A3, abweichungen.md)"""
    return re.sub(r"[ \t]+", " ", t)


@gast
def test_adb(lauf):
    assert _leer(lauf["nad807"]) == _leer(lauf["oad807"])
    for f in ("807", "811"):        # the columns: every number starts at a multiple of 8
        assert ":\t3\t1\t4\t1\t5\t9\t2\n\t6\n" in lauf["nad" + f], lauf["nad" + f]
    for f in ("807", "810"):
        t = lauf["nad" + f]
        assert "breakpoint" in t, t
        assert _zahlen(t), t
        assert "summe" in t and "symbol not found" not in t, t
        assert "sum 31 zz 1" in lauf["ndbg" + f] and "arg yz" in lauf["ndbg" + f]
    assert "symbol not found" in lauf["oad810"] or "bad" in lauf["oad810"], lauf["oad810"]
    assert _leer(lauf["nad811"]) == _leer(lauf["oad811"]) and _zahlen(lauf["nad811"]), lauf["nad811"]
    assert "overlaid program: only the base text" in " ".join(lauf["nad831"].split()) and _zahlen(lauf["nad831"]), lauf["nad831"]
    # the instructions of main are those of the E811 file
    anfang = lambda t: [z for z in t.split("\n") if z.startswith("_main")]
    assert anfang(lauf["nad831"]) == anfang(lauf["nad811"]) != []
    for f in ("807", "810"):
        assert "4711" in lauf["core" + f] and "bad core" not in lauf["core" + f], lauf["core" + f]
