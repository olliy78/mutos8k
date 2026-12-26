"""Plan 68 M7a: sh, ed, V7 make and the compiler passes in the format E810 (tools/plus/e810bau.py).

  host    headers, sizes and the 64 KB limit of the built files; the helpers of e810bau.py and messung.py (--ersatz, attribution
          of disk reads to program files)
  guest   test_gast_gleich   the same inputs with the E807 and the E810 programs of the same objects give the same bytes:
                             `cc -O` of six sources of very different size (500 B .. 45 KB, plus a data module without -O) up to the a.out (cc, cpp, c0, c1, c2, as, ld),
                             an ed script, a run of V7 make, a shell script with pipelines, background and here document.
                             On em256 and em1024+mapper.
The programs are read from $K1520_M7A_PROG (default mutos-plus/arbeit/e810); without them the tests skip.
Kernels: $K1520_M7A_KERNEL / $K1520_M7A_KERNEL_EM1024, else mutos-plus/disks/gebaut/mutos_1216.plus-p7 / plus-m4c-em1024.
"""
import os
import sys
from pathlib import Path

import pytest

import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import e810bau as B  # noqa: E402
import messung as M  # noqa: E402

gast = pytest.mark.gast
GEBAUT = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut"
BAUBEFEHL = "programs missing: python3 -I tools/plus/e810bau.py"
FRIST = 30_000_000_000


def _programme():
    d = Path(os.environ.get("K1520_M7A_PROG") or B.AUS)
    aus = {}
    for n in B.ZIEL:
        for art in ("e807", "e810"):
            p = d / ("%s.%s" % (n, art))
            if not p.is_file():
                pytest.skip("%s (%s)" % (BAUBEFEHL, p.name))
            aus[n, art] = p.read_bytes()
    return aus


# ---------------------------------------------------------------------------------------------------------------- host

def test_koepfe_und_grenzen():
    prog = _programme()
    for n in B.ZIEL:
        a, b = prog[n, "e807"], prog[n, "e810"]
        assert B.pruefen(a, b) is None, n
        h, k = B.kopf(a), B.kopf(b)
        assert k["text"] % B.PAGE == 0 and k["text"] + k["data"] + k["bss"] < 0x10000, n
        assert len(b) - len(a) == k["text"] - h["text"], n
        assert b[16 + h["text"]:16 + k["text"]] == bytes(k["text"] - h["text"]), n


def _aout(magic, text, data=0, bss=0):
    import struct
    return struct.pack(">8H", magic, text, data, bss, 0, 0, 0, 0) + bytes(text + data)


def test_pruefen_meldet():
    a = _aout(0xE807, 100, 10, 20)
    assert B.pruefen(a, _aout(0xE810, 4096, 10, 20)) is None
    assert "magic" in B.pruefen(a, _aout(0xE807, 4096, 10, 20))
    assert "sizes" in B.pruefen(a, _aout(0xE810, 8192, 10, 20))
    gross = _aout(0xE807, 100, 10, 0xF000)
    assert "64 KB" in B.pruefen(gross, _aout(0xE810, 4096, 10, 0xF000))
    assert [B.bloecke(n) for n in (1, 5120, 5121)] == [1, 10, 12]


def test_ersatz_und_dateilesen(tmp_path):
    f = tmp_path / "x"
    f.write_bytes(b"abc")
    assert M.ersatz_lesen(["bin/sh=%s" % f]) == {"bin/sh": (b"abc", 0o755)}
    assert M.ersatz_lesen(["usr/lib/c0=%s:1755" % f]) == {"usr/lib/c0": (b"abc", 0o1755)}
    karte = {100: ("bin/sh", "text"), 101: ("bin/sh", "rest")}
    r = dict(unit=4, dir=0, seg=0, cnt=512, takt=10, fertig=15)
    anf = [dict(r, blk=100), dict(r, blk=100), dict(r, blk=101), dict(r, blk=100, dir=1), dict(r, blk=100, unit=2),
           dict(r, blk=100, seg=3), dict(r, blk=7)]
    assert M.dateilesen(anf, karte, 4) == {"bin/sh": {"text": [2, 2, 1, 10], "rest": [1, 1, 1, 5]}}


def test_postfach_fertig():
    p = M.Postfach(0xE838)
    u = "U8001 PC=<<00>>1234"
    for off, wert in ((0, 0), (1, 4), (2, 0)):
        p.zeile("[wp16] c%d WR <<00>>%04X (em:0%04X)=%02X  %s" % (100 + off, 0xE838 + off, 0xE838 + off, wert, u))
    p.zeile("[wp16] c900 WR <<00>>E83B (em:0E83B)=01  U880 [4003] ZVE1.PC=1234")
    p.zeile("[wp16] c950 WR <<00>>E83B (em:0E83B)=00  U880 [4003] ZVE1.PC=1234")
    p.ende()
    assert p.anfragen[0]["takt"] == 102 and p.anfragen[0]["fertig"] == 900


# ---------------------------------------------------------------------------------------------------------------- guest

SKRIPT = """echo start
echo a b c | wc -w
(echo back1 >bg1) &
(echo back2 | cat >bg2) &
wait
cat bg1 bg2
for i in 1 2 3; do echo $i; done | cat | wc -l
x=`echo sub | cat`
echo $x
cat <<!
here $x
!
case abc.c in *.h) echo H;; *.c) echo C;; esac
echo end
"""
SH_AUS = ["start", "3", "back1", "back2", "3", "sub", "here sub", "C", "end"]
TEXT = "".join("line %04d the quick brown fox\n" % i for i in range(400))
ED = """1,$s/quick/slow/
g/00[0-9]7 /d
/0100/,/0110/m$
$a
appended
.
1,5t$
g/fox/s/fox/dog/
w edres
q
"""
MF = """all: eins zwei drei
\t@echo all done
eins: /q/wc.c
\tcp /q/wc.c eins
zwei: eins
\tcat eins eins >zwei
drei: zwei
\twc -l <zwei >drei; echo built drei
"""
ORTE = {"cc": "/usr/bin/cc", "cpp": "/usr/lib/cpp", "c0": "/usr/lib/c0", "c1": "/usr/lib/c1", "c2": "/usr/lib/c2",
        "as": "/usr/bin/as", "ld": "/usr/bin/ld"}
QUELLEN = ("wc", "ed", "c04", "c10", "c20", "c21")
NOOPT = ("as_y",)                                      # data module, compiled without -O (as in the as build)
ERGEBNISSE = tuple(n + ".o" for n in QUELLEN + NOOPT) + ("wc.out", "ed.out", "c2.out", "o_wc", "o_ed", "edres", "o_mk", "drei", "o_sh")


def _quellen():
    def lies(*teile):
        with open(pfade.ort("userspace", *teile), "rb") as f:
            return f.read()
    v7 = PROJECT_ROOT / "original" / "unix-v7" / "usr" / "include"
    d = {"q/wc.c": M.P_WC, "q/setjmp.h": (v7 / "setjmp.h").read_bytes(), "q/scr": SKRIPT, "q/text": TEXT, "q/ed.scr": ED,
         "q/mf": MF}
    for komp, dateien in (("ed", ("ed.c",)), ("c0", ("c04.c", "c0.h")), ("c1", ("c10.c", "c1.h")), ("c2", ("c20.c", "c21.c", "c2.h")),
                          ("as", ("as_y.c", "as.h", "as_tabd.h"))):
        d.update({"q/" + n: lies(komp, n) for n in dateien})
    return d


def _befehle(f):
    """the guest commands for the programs of folder /t/f, results in /tmp/f"""
    b = ["cp /t/%s/%s %s" % (f, n, p) for n, p in ORTE.items()]
    b.append("cd /tmp/%s" % f)
    b += ["cc -O -c -I/q /q/%s.c >>cc.log 2>&1" % n for n in QUELLEN]
    b += ["cc -c -I/q /q/%s.c >>cc.log 2>&1" % n for n in NOOPT]
    b += ["cc -o wc.out wc.o >>cc.log 2>&1", "cc -o ed.out ed.o >>cc.log 2>&1", "cc -o c2.out c20.o c21.o >>cc.log 2>&1",
          "./wc.out </q/text >o_wc", "cp /q/text text", "/t/%s/ed text </q/ed.scr >o_ed" % f,
          "/t/%s/vmake -f /q/mf >o_mk 2>&1" % f, "/t/%s/vmake -f /q/mf >>o_mk 2>&1" % f, "/t/%s/sh /q/scr >o_sh 2>&1" % f,
          "cd /tmp"]
    return b


@gast
@pytest.mark.parametrize("env,name,em", [("K1520_M7A_KERNEL", "mutos_1216.plus-p7", "em256"),
                                         ("K1520_M7A_KERNEL_EM1024", "mutos_1216.plus-m4c-em1024", "em1024+mapper")],
                         ids=["em256", "em1024"])
def test_gast_gleich(tmp_path, env, name, em):
    prog = _programme()
    import cpa
    import hdrun
    if cpa.fehlt(True) or not os.path.isfile(hdrun.BAUKERNEL):
        pytest.skip("emulator, CP/M tool chain or build kernel missing")
    kern = os.environ.get(env) or str(GEBAUT / name)
    if not os.path.isfile(kern):
        pytest.skip("kernel %s missing" % kern)
    d = dict(_quellen())
    for (n, art), b in prog.items():
        d["t/%s/%s" % (art, n)] = b
    d.update({"tmp/e807/.d": "", "tmp/e810/.d": ""})
    befehle = _befehle("e807") + _befehle("e810")
    erg = hdrun.lauf(str(tmp_path), d, befehle, ["%s/%s" % (a, r) for a in ("e807", "e810") for r in ERGEBNISSE],
                     ausfuehrbar=[p for p in d if p.startswith("t/")], kernel=kern, em=em, programme=False, frist=FRIST)
    os.remove(os.path.join(str(tmp_path), "platte.img.gz"))
    for r in ERGEBNISSE:
        a, b = erg["e807/" + r], erg["e810/" + r]
        assert a and b, r
        assert a == b, r
    assert erg["e810/wc.out"][:2] == b"\xe8\x07"
    lese = lambda r: erg["e810/" + r].decode("latin-1").replace("\r", "")
    assert lese("o_wc").split() == ["400", "2400", str(len(TEXT))]
    assert [z.strip() for z in lese("o_sh").split("\n") if z] == SH_AUS
    assert "appended" in lese("edres") and "slow" in lese("edres") and "quick" not in lese("edres")
    assert "all done" in lese("o_mk") and "built drei" in lese("o_mk")
    assert lese("drei").split() == [str(2 * M.P_WC.count("\n"))]
