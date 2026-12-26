"""The MUTOS-plus shell never touches memory beyond the break.

V7 sh writes beyond the break and relies on the memory fault to extend it.  This machine cannot restart a faulting
instruction: memory beyond the break was cleared when the break grew over it (the plus shell built with `cc -O' hung at its
first command), is not swapped, and is invalid from plan 68 M2 on.

  host    the writers of the shell stack extend the break first; a memory fault ends the shell
  guest   test_gast_neu    the shell built with `cc -O' as E807 and E810: a script with pipelines, background, here
                           documents, loops, case, substitution, trap, long words, variables, paths and argument lists;
                           the check build (-DBRKTEST: setbrk fails if something stands beyond the break) runs it too
          test_gast_wip    red: the check build of the shell of commit WIP (writes beyond the break, setbrk saves it)
          with K1520_SH_LAGE=1 also `end' on and behind a click boundary, `cc -n -O', and test_gast_alt: the shell of
          commit BASE hangs.
Kernels: $K1520_SH_KERNEL (default mutos-plus/disks/gebaut/mutos_1216.plus-p7) and $K1520_SH_KERNEL_EM1024 (plus-m1-em1024).
$SH_ARBEIT keeps the built programs (they are used again).
"""
import os
import struct
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT
import pfade

gast = pytest.mark.gast
BASE = "374cb6d"                    # the shell before the fix: hangs
WIP = "9724dd3"                     # first fix: writes beyond the break
WIPMODS = ("blok", "expand", "io", "macro", "name", "service", "stak", "word")    # the modules that write there
LAGE = os.environ.get("K1520_SH_LAGE") == "1"
V7INC = PROJECT_ROOT / "original" / "unix-v7" / "usr" / "include"
GEBAUT = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut"
CLICK = 256
MITTE = 130                         # `end' of the variant that is not on a click boundary
LINK = "-s -X /usr/lib/crt0.o"
FRIST = 3_000_000_000               # cycles of a test run: a hang ends early
KERNELS = (("K1520_SH_KERNEL", "mutos_1216.plus-p7", None), ("K1520_SH_KERNEL_EM1024", "mutos_1216.plus-m1-em1024", "em1024+mapper"))

# long words, many words, a substitution above 4 KB, many variables: all of it lives on the shell's stak and heap
ZEILE = "abcdefghij0123456789"
BIG1 = "".join("w%03d %s\n" % (i, ZEILE) for i in range(100))            # 2600 bytes, 200 words
BIG2 = "".join("%s%s\n" % (ZEILE, ZEILE) for i in range(150))            # 6150 bytes
WORT = "q" * 2500
ARGS = " ".join(["xx"] * 400)
PFAD = ":".join(["/n%02d/%s" % (i, "p" * 30) for i in range(30)] + ["/" + "l" * 700, "/bin", "/usr/bin"])
PUNKT = "./" * 600

SKRIPT = """echo start
echo a b c | wc -w
(echo back1 >bg1) &
(echo back2 | cat >bg2) &
wait
cat bg1 bg2
for i in 1 2 3; do echo $i; done | cat | cat | wc -l
x=`echo sub | cat`
echo $x
cat <<!
here $x
!
case abc.c in *.h) echo H;; *.c) echo C;; *) echo O;; esac
while :; do i=x$i; case $i in xxxxx) break;; esac; done
echo $i
for k in 1 2 3 4 5 6 7 8 9; do j=y$j; case $j in yyy) break;; esac; done
echo $j
trap 'echo trapped' 15
kill -15 $$
echo after
a=0123456789abcdef
a=$a$a$a$a
a=$a$a$a$a
a=$a$a$a$a
echo $a | wc -c
w=%s
echo $w | wc -c
c=`cat /t/big1`
echo $c | wc -w
d=`cat /t/big2`
cat >o <<!
$d
!
wc -c <o
cat >o <<!
$a
!
wc -c <o
cat >o <<!
%s
!
wc -c <o
v1=$a; v2=$a; v3=$a; v4=$a
echo $v1$v2$v3$v4 | wc -c
>gl1; >gl2; >gl3
echo gl*
echo one two three | (read p q; echo "$q.$p")
echo `echo $w` | wc -c
d=; v1=; v2=; v3=; v4=
b=$a$a$a${a}0123456789
cat >o <<!
$b
!
wc -c <o
c=${u-$b}
cat >o <<!
$c
!
wc -c <o
set %s
b=; c=
echo $#
echo $* | wc -w
old=$PATH
PATH=%s
echo p | cat
PATH=$old
for i in 0 1 2; do for j in 0 1 2 3 4 5 6 7 8 9; do >gg_abcdefgh$i$j; done; done
echo gg_* | wc -w
echo %sgg_abcdefgh0[01] | wc -c
e=$a$a
export e
echo $e | wc -c
trap 'echo bye' 0
echo end
""" % (WORT, WORT, ARGS, PFAD, PUNKT)
ERWARTET = ["start", "3", "back1", "back2", "3", "sub", "here sub", "C", "xxxxx", "yyy", "trapped", "after",
            "1025", "2501", "200", "6150", "1025", "2501", "4097", "gl1 gl2 gl3", "two three.one", "2501", "4107", "4107",
            "400", "400", "p", "30", "2428", "2049", "end", "bye"]


def test_quellen():
    sh = lambda n: pfade.pfad("userspace", "sh", n, system="plus").read_text(encoding="latin-1")
    assert "brksav" not in sh("setbrk.c")
    for n, was in (("blok.c", "length(item)"), ("stak.c", "stakfit(argp)"), ("stak.c", "stakfit(p+length(x))"),
                   ("word.c", "stakfit(argp)"), ("service.c", "stakfit(argp)"), ("expand.c", "stakfit(s2)"),
                   ("io.c", "stakfit(clinep)"), ("macro.c", "stakfit(stakbot+length(savptr))"), ("name.c", "stakfit(staktop+")):
        assert was in sh(n), (n, was)
    assert "sh: memory fault" in sh("fault.c")              # no setbrk and retry: the instruction cannot be restarted


def _quellen(rev=None):
    d = {}
    for p in sorted(pfade.pfad("userspace", "sh", system="plus").iterdir()):
        if p.suffix not in (".c", ".h"):
            continue
        b = p.read_bytes()
        if rev:
            b = subprocess.run(["git", "show", "%s:mutos-plus/userspace/sh/%s" % (rev, p.name)], cwd=str(PROJECT_ROOT),
                               check=True, stdout=subprocess.PIPE).stdout
        d[p.name] = b
    d["setjmp.h"] = (V7INC / "setjmp.h").read_bytes()
    d["dir.h"] = (V7INC / "sys" / "dir.h").read_bytes()
    return d


def _ende(b):
    """end of the BSS: E807 data follows the text, E810 too (text filled up to 4 KB)"""
    k = struct.unpack(">8H", b[:16])
    return k[1] + k[2] + k[3]


def _pad(b, rest):
    """bytes of BSS to add so that `end' is `rest' behind a click boundary"""
    return (rest - _ende(b)) % CLICK


def _werkzeug():
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
    import cpa
    import hdrun
    if cpa.fehlt(True) or not os.path.isfile(hdrun.BAUKERNEL):
        pytest.skip("emulator, CP/M tool chain or build kernel missing")
    return hdrun


def _lauf(hdrun, arbeit, dateien, befehle, rueck, **kw):
    erg = hdrun.lauf(str(arbeit), dateien, befehle, rueck, **kw)
    os.remove(os.path.join(str(arbeit), "platte.img.gz"))
    fehlt = [n for n in rueck if erg[n] is None]
    assert not fehlt, fehlt
    return erg


NEU = ("sh807", "sh810", "chk") + (("sh807p", "sh810p", "shmid", "shcc") if LAGE else ())
NAMEN = NEU + ("wip",) + (("old807", "old810") if LAGE else ())
KOPIE = "for i in /b/new/*.o; do cp $i .; done"


def _bauen(hdrun, wurzel):
    """one guest run: the shell as E807 and E810 and the two check builds; with LAGE the objects for a second link run"""
    neu, wip = _quellen(), _quellen(WIP)
    dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes()}
    dateien.update({"b/new/" + n: v for n, v in neu.items()})
    dateien.update({"b/chk/" + n: v for n, v in neu.items() if n.endswith(".h") or n in ("setbrk.c", "error.c")})
    dateien.update({"b/wip/" + n: v for n, v in wip.items() if n.endswith(".h") or n[:-2] in WIPMODS})
    b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1",
         "cd /b/new && cc -I. -O -c *.c >/tmp/new.log 2>&1",
         "/usr/bin/ld %s -o /tmp/sh807 *.o -lc" % LINK, "/tmp/ldn -n %s -o /tmp/sh810 *.o -lc" % LINK,
         "cd /b/chk && %s" % KOPIE, "cc -I. -O -DBRKTEST -c setbrk.c error.c >/tmp/chk.log 2>&1",
         "/usr/bin/ld %s -o /tmp/chk *.o -lc" % LINK,
         "cd /b/wip && %s" % KOPIE, "cp /b/chk/setbrk.o .", "cp /b/chk/error.o .",
         "cc -I. -O -c %s >/tmp/wip.log 2>&1" % " ".join(m + ".c" for m in WIPMODS),
         "/usr/bin/ld %s -o /tmp/wip *.o -lc" % LINK]
    rueck = ["sh807", "sh810", "chk", "wip"]
    mods = sorted(n[:-2] for n in neu if n.endswith(".c"))
    if LAGE:
        alt = _quellen(BASE)
        dateien.update({"b/old/" + n: v for n, v in alt.items()})
        b += ["cd /b/old && cc -I. -O -c *.c >/tmp/old.log 2>&1"]
        b += ["cp /b/%s/%s.o /tmp/%s_%s" % (art, m, art, m) for art in ("new", "old") for m in mods]
        b += ["/usr/bin/ld %s -o /tmp/old807 *.o -lc" % LINK, "/tmp/ldn -n %s -o /tmp/old810 *.o -lc" % LINK,
              "cp /tmp/ldn /usr/bin/ld", "cd /b/new && cc -I. -n -O -o /tmp/shcc *.c >/tmp/cc.log 2>&1"]
        rueck += ["ldn", "old807", "old810", "shcc"] + ["%s_%s" % (art, m) for art in ("new", "old") for m in mods]
    erg = _lauf(hdrun, os.path.join(wurzel, "bau1"), dateien, b, rueck)
    if not LAGE:
        return erg
    # second run: link again with a common block that puts `end' on or behind a click boundary
    dateien = {"b/ldn": erg["ldn"]}
    dateien.update({"b/%s/%s.o" % (art, m): erg["%s_%s" % (art, m)] for art in ("new", "old") for m in mods})
    b = []
    lagen = (("new", "sh807", "sh807p", 0), ("new", "sh810", "sh810p", 0), ("new", "sh807", "shmid", MITTE),
             ("old", "old807", "old807", 0), ("old", "old810", "old810", 0))
    for art, von, ziel, rest in lagen:
        ld = "/b/ldn -n" if von.endswith("810") else "/usr/bin/ld"
        n = _pad(erg[von], rest)
        if n:
            dateien["b/%s/zz.c" % ziel] = "int zzpad[%d];\n" % (n // 2)
            b.append("cd /b/%s && cc -c zz.c && %s %s -o /tmp/%s /b/%s/*.o zz.o -lc" % (ziel, ld, LINK, ziel, art))
        else:
            b.append("cd /b/%s && %s %s -o /tmp/%s *.o -lc" % (art, ld, LINK, ziel))
    erg.update(_lauf(hdrun, os.path.join(wurzel, "bau2"), dateien, b, [z for _, _, z, _ in lagen], ausfuehrbar=["b/ldn"]))
    return erg


@pytest.fixture(scope="module")
def shells(tmp_path_factory):
    """{name: program file}"""
    hdrun = _werkzeug()
    wurzel = os.environ.get("SH_ARBEIT") or str(tmp_path_factory.mktemp("sh"))
    fertig = os.path.join(wurzel, "fertig")
    if all(os.path.isfile(os.path.join(fertig, n)) for n in NAMEN):
        return {n: open(os.path.join(fertig, n), "rb").read() for n in NAMEN}
    erg = _bauen(hdrun, wurzel)
    os.makedirs(fertig, exist_ok=True)
    for n in NAMEN:
        with open(os.path.join(fertig, n), "wb") as f:
            f.write(erg[n])
    return {n: erg[n] for n in NAMEN}


def _kernel(env, name):
    k = os.environ.get(env) or str(GEBAUT / name)
    if not os.path.isfile(k):
        pytest.skip("kernel %s missing" % k)
    return k


def _zeilen(b):
    return [z.strip() for z in b.decode("latin-1").split("\n") if z]


@gast
def test_gast_lage(shells):
    if not LAGE:
        pytest.skip("set K1520_SH_LAGE=1")
    for n in ("sh807p", "sh810p", "old807", "old810"):
        assert _ende(shells[n]) % CLICK == 0, n
    assert _ende(shells["shmid"]) % CLICK == MITTE


@gast
@pytest.mark.parametrize("env,name,em", KERNELS, ids=["em256", "em1024"])
def test_gast_neu(shells, tmp_path, env, name, em):
    hdrun = _werkzeug()
    kernel = _kernel(env, name)
    dateien = {"t/" + n: shells[n] for n in NEU}
    dateien.update({"t/big1": BIG1, "t/big2": BIG2, "t/scr": SKRIPT})
    b = ["/t/%s /t/scr >/tmp/o_%s 2>&1 || cat /dev/null" % (n, n) for n in NEU]    # a dead shell must not hide the others
    b.append("/t/sh807 -c 'kill -11 $$; echo no' >/tmp/o_f 2>&1 || cat /dev/null")
    erg = _lauf(hdrun, tmp_path, dateien, b, ["o_" + n for n in NEU] + ["o_f"], kernel=kernel,
                ausfuehrbar=["t/" + n for n in NEU], em=em, frist=FRIST)
    assert _zeilen(erg.pop("o_f")) == ["sh: memory fault"]
    for n, v in erg.items():
        assert _zeilen(v) == ERWARTET, n


@gast
def test_gast_wip(shells, tmp_path):
    """the check build is able to see a write beyond the break"""
    hdrun = _werkzeug()
    kernel = _kernel(*KERNELS[0][:2])
    erg = _lauf(hdrun, tmp_path, {"t/wip": shells["wip"], "t/big1": BIG1, "t/big2": BIG2, "t/scr": SKRIPT},
                ["/t/wip /t/scr >/tmp/o_wip 2>&1 || cat /dev/null"], ["o_wip"], kernel=kernel, ausfuehrbar=["t/wip"],
                frist=FRIST)
    assert b"BRKTEST: written beyond the break" in erg["o_wip"]


@gast
def test_gast_alt(shells, tmp_path):
    if not LAGE:
        pytest.skip("set K1520_SH_LAGE=1")
    hdrun = _werkzeug()
    kernel = _kernel(*KERNELS[0][:2])
    # the old shell hangs: run it in the background and kill it (the guest has no `sleep')
    skript = "".join("/t/%s -c 'echo hi' >o_%s 2>&1 &\np=$!\n/tmp/zz\nkill -9 $p\n" % (n, n) for n in ("old807", "old810", "sh807p"))
    dateien = {"t/" + n: shells[n] for n in ("old807", "old810", "sh807p")}
    dateien.update({"t/zz.c": "main() { sleep(20); }\n", "t/kill.sh": skript + "exit 0\n"})
    b = ["cd /t && cc -o /tmp/zz zz.c", "cd /tmp", "sh /t/kill.sh >k.log 2>&1"]
    erg = _lauf(hdrun, tmp_path, dateien, b, ["o_old807", "o_old810", "o_sh807p"], kernel=kernel,
                ausfuehrbar=["t/old807", "t/old810", "t/sh807p"])
    assert erg["o_sh807p"] == b"hi\n"
    assert erg["o_old807"] == b"" and erg["o_old810"] == b""
