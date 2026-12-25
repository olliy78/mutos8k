"""The MUTOS-plus shell: its storage must survive the growth of the break.

V7 sh writes beyond the break and relies on the memory fault to extend it.  This machine has no fault and the kernel clears
every click it adds to the break, so the shell of the V7 sources lost what it had written there.  With `end' on a 256-byte
boundary (which happens with `cc -O') it hung at its first command.

  host    setbrk/stak/blok keep the written memory (source check)
  guest   the shell built with `cc -O', `end' of the file padded to a click boundary (E807 and E810) or behind one
          (shmid), and by `cc -n -O':
          a script with pipelines, background, here documents, loops, case, substitution, trap and long stak items
          red (test_gast_alt): the shell sources of commit BASE, built and padded the same way, print nothing.
Kernels: $K1520_SH_KERNEL / $K1520_SH_KERNEL_EM1024, else mutos-plus/disks/gebaut/mutos_1216.plus-p7[-em1024].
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
BASE = "374cb6d"                    # the shell before the fix
V7INC = PROJECT_ROOT / "original" / "unix-v7" / "usr" / "include"
GEBAUT = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut"
CLICK = 256
MITTE = 130                         # `end' of the variant that is not on a click boundary
LINK = "-s -X /usr/lib/crt0.o"
FRIST = 3_000_000_000               # cycles of a test run: a hang ends early
KERNELS = (("K1520_SH_KERNEL", "mutos_1216.plus-p7", None), ("K1520_SH_KERNEL_EM1024", "mutos_1216.plus-p7-em1024", "em1024+mapper"))

# long words, many words, a substitution above 4 KB, many variables: all of it lives on the shell's stak and heap
ZEILE = "abcdefghij0123456789"
BIG1 = "".join("w%03d %s\n" % (i, ZEILE) for i in range(100))            # 2600 bytes, 200 words
BIG2 = "".join("%s%s\n" % (ZEILE, ZEILE) for i in range(150))            # 6150 bytes
WORT = "q" * 1500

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
trap 'echo bye' 0
echo end
""" % (WORT, WORT)
ERWARTET = ["start", "3", "back1", "back2", "3", "sub", "here sub", "C", "xxxxx", "yyy", "trapped", "after",
            "1025", "1501", "200", "6150", "1025", "1501", "4097", "gl1 gl2 gl3", "two three.one", "1501", "end", "bye"]


def test_quellen():
    sh = lambda n: pfade.pfad("userspace", "sh", n, system="plus").read_text(encoding="latin-1")
    assert "brksav" in sh("setbrk.c")                       # the break grows without losing what stands beyond it
    assert "stakfit" in sh("blok.c") and "stakfit(staktop)" in sh("stak.c")


def _quellen(alt):
    d = {}
    for p in sorted(pfade.pfad("userspace", "sh", system="plus").iterdir()):
        if p.suffix not in (".c", ".h"):
            continue
        b = p.read_bytes()
        if alt:
            b = subprocess.run(["git", "show", "%s:mutos-plus/userspace/sh/%s" % (BASE, p.name)], cwd=str(PROJECT_ROOT),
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


NEU = ("sh807", "sh810", "shmid", "shcc")
NAMEN = NEU + ("old807", "old810")


@pytest.fixture(scope="module")
def shells(tmp_path_factory):
    """{name: program file}; `end' is on a click boundary, except shmid (MITTE behind one) and shcc (as linked)"""
    hdrun = _werkzeug()
    wurzel = os.environ.get("SH_ARBEIT") or str(tmp_path_factory.mktemp("sh"))
    fertig = os.path.join(wurzel, "fertig")
    if all(os.path.isfile(os.path.join(fertig, n)) for n in NAMEN):
        return {n: open(os.path.join(fertig, n), "rb").read() for n in NAMEN}
    dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes()}
    b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1"]
    obj = []
    for art, alt in (("new", False), ("old", True)):
        quellen = _quellen(alt)
        dateien.update({"b/%s/%s" % (art, n): v for n, v in quellen.items()})
        mods = sorted(n[:-2] for n in quellen if n.endswith(".c"))
        b += ["cd /b/%s && cc -I. -O -c *.c >/tmp/%s.log 2>&1" % (art, art),
              "/usr/bin/ld %s -o /tmp/%s807 *.o -lc" % (LINK, art), "/tmp/ldn -n %s -o /tmp/%s810 *.o -lc" % (LINK, art)]
        obj += [(art, m) for m in mods]
    for art, m in obj:
        b.append("cp /b/%s/%s.o /tmp/%s_%s" % (art, m, art, m))
    b += ["cp /tmp/ldn /usr/bin/ld", "cd /b/new && cc -I. -n -O -o /tmp/shcc *.c >/tmp/cc.log 2>&1"]
    rueck = ["ldn", "new807", "new810", "old807", "old810", "shcc"] + ["%s_%s" % o for o in obj]
    erg = _lauf(hdrun, os.path.join(wurzel, "bau1"), dateien, b, rueck)
    # second run: link again with a common block that fills `end' up to the next click
    dateien = {"b/ldn": erg["ldn"]}
    b = []
    for art, m in obj:
        dateien["b/%s/%s.o" % (art, m)] = erg["%s_%s" % (art, m)]
    lagen = (("new", "807", "sh807", 0), ("new", "810", "sh810", 0), ("new", "807", "shmid", MITTE),
             ("old", "807", "old807", 0), ("old", "810", "old810", 0))
    for art, f, ziel, rest in lagen:
        ld = "/usr/bin/ld" if f == "807" else "/b/ldn -n"
        n = _pad(erg[art + f], rest)
        if n:
            dateien["b/%s/zz.c" % ziel] = "int zzpad[%d];\n" % (n // 2)
            b.append("cd /b/%s && cc -c zz.c && %s %s -o /tmp/%s /b/%s/*.o zz.o -lc" % (ziel, ld, LINK, ziel, art))
        else:
            b.append("cd /b/%s && %s %s -o /tmp/%s *.o -lc" % (art, ld, LINK, ziel))
    aus = _lauf(hdrun, os.path.join(wurzel, "bau2"), dateien, b, [z for _, _, z, _ in lagen], ausfuehrbar=["b/ldn"])
    aus["shcc"] = erg["shcc"]
    os.makedirs(fertig, exist_ok=True)
    for n, v in aus.items():
        with open(os.path.join(fertig, n), "wb") as f:
            f.write(v)
    return aus


def _kernel(env, name):
    k = os.environ.get(env) or str(GEBAUT / name)
    if not os.path.isfile(k):
        pytest.skip("kernel %s missing" % k)
    return k


@gast
def test_gast_lage(shells):
    for n in ("sh807", "sh810", "old807", "old810"):
        assert _ende(shells[n]) % CLICK == 0, n
    assert _ende(shells["shmid"]) % CLICK == MITTE


@gast
@pytest.mark.parametrize("env,name,em", KERNELS, ids=["em256", "em1024"])
def test_gast_neu(shells, tmp_path, env, name, em):
    hdrun = _werkzeug()
    kernel = _kernel(env, name)
    dateien = {"t/" + n: shells[n] for n in NEU}
    dateien.update({"t/big1": BIG1, "t/big2": BIG2, "t/scr": SKRIPT})
    b = ["/t/%s /t/scr >/tmp/o_%s 2>&1" % (n, n) for n in NEU]
    erg = _lauf(hdrun, tmp_path, dateien, b, ["o_" + n for n in NEU], kernel=kernel,
                ausfuehrbar=["t/" + n for n in NEU], em=em, frist=FRIST)
    for n, v in erg.items():
        assert [z.strip() for z in v.decode("latin-1").split("\n") if z] == ERWARTET, n


@gast
def test_gast_alt(shells, tmp_path):
    hdrun = _werkzeug()
    kernel = _kernel(*KERNELS[0][:2])
    # the old shell hangs: run it in the background and kill it (the guest has no `sleep')
    skript = "".join("/t/%s -c 'echo hi' >o_%s 2>&1 &\np=$!\n/tmp/zz\nkill -9 $p\n" % (n, n) for n in ("old807", "old810", "sh807"))
    dateien = {"t/" + n: shells[n] for n in ("old807", "old810", "sh807")}
    dateien.update({"t/zz.c": "main() { sleep(20); }\n", "t/kill.sh": skript + "exit 0\n"})
    b = ["cd /t && cc -o /tmp/zz zz.c", "cd /tmp", "sh /t/kill.sh >k.log 2>&1"]
    erg = _lauf(hdrun, tmp_path, dateien, b, ["o_old807", "o_old810", "o_sh807"], kernel=kernel,
                ausfuehrbar=["t/old807", "t/old810", "t/sh807"])
    assert erg["o_sh807"] == b"hi\n"
    assert erg["o_old807"] == b"" and erg["o_old810"] == b""
