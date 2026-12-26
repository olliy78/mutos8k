"""Plan 68 F1: the program format E810 (`ld -n`: text filled up to 4 KB in the file, data behind it in the same 64 KB).

  host    the sources: ld has option -n and the magic E810; getxfile accepts E810 and gives ENOMEM for E811/E831, both only under
          -DPLUSCFG
  guest   one build run (on the build kernel): ld of mutos-plus (`ldn`), a test program (initialised data, BSS, pointers to data and
          functions) as E807, E810 and E811, the same program with a text of exactly 4096*n bytes, the shell as E807 and E810, and the
          same links with the shipped ld and `ldn` without -n (byte compare).  Then
          test_gast_dateien    header, fill, symbols and data of the files of that run (parsed on the host)
          test_gast_neu        the new kernel (em256 and em1024+mapper): E807 and E810 print the same, the E810 shell runs a script,
                               E811 and E831 give "too big" (EM1024 from plan 68 M3 on: E811 prints the same)
          test_gast_alt        counter-check: the kernels before plan 68 (plus-p6, plus-k0-em1024) do not run E810 and do not say
                               "too big"
Kernels: $K1520_E810_KERNEL / $K1520_E810_KERNEL_EM1024, else mutos-plus/disks/gebaut/mutos_1216.plus-p7[-em1024].
$E810_ARBEIT keeps the work files (a finished build run there is used again).
"""
import os
import struct
import sys

import pytest

import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
from conftest import PROJECT_ROOT

gast = pytest.mark.gast
GEBAUT = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut"
V7INC = PROJECT_ROOT / "original" / "unix-v7" / "usr" / "include"
E807, E810, E811, E831 = 0xE807, 0xE810, 0xE811, 0xE831
PAGE = 4096

PROG_C = r"""/* initialised data, BSS, pointers to data and to functions; the output must not depend on the addresses */
extern int etext, edata, end;
char *malloc();

int zahlen[] = { 3, 1, 4, 1, 5, 9, 2, 6 };
char *worte[] = { "alpha", "beta", "gamma" };
int *zz = &zahlen[3];
char gross[3000];
int feld[1000];
int frei;

quadrat(x)
{
	return(x * x);
}

summe(x)
{
	register i, s;

	s = 0;
	for (i = 0; i <= x; i++)
		s =+ i;
	return(s);
}

int (*fkt[])() = { quadrat, summe };

main(argc, argv)
char **argv;
{
	register i, s;
	char *p;

	for (i = 0, s = 0; i < 8; i++)
		s =+ zahlen[i];
	printf("sum %d zz %d\n", s, *zz);
	for (i = 0; i < 3; i++)
		printf("word %s\n", worte[i]);
	for (i = 0; i < 2; i++)
		printf("fkt %d %d\n", i, (*fkt[i])(10 + i));
	for (i = 0, s = 0; i < 3000; i++)
		s =| gross[i];
	for (i = 0; i < 1000; i++)
		s =| feld[i];
	printf("bss %d %d\n", s, frei);
	for (i = 0; i < 1000; i++)
		feld[i] = i;
	printf("feld %d\n", feld[999]);
	p = malloc(6000);
	for (i = 0; i < 6000; i++)
		p[i] = i;
	printf("heap %d %d\n", p != 0, p[5999] & 0377);
	printf("order %d %d\n", (char *)&edata <= (char *)&end, (char *)feld >= (char *)&edata);
	for (i = 1; i < argc; i++)
		printf("arg %s\n", argv[i]);
}
"""
ERWARTET = ("sum 31 zz 1\nword alpha\nword beta\nword gamma\nfkt 0 100\nfkt 1 66\nbss 0 0\nfeld 999\nheap 1 111\n"
            "order 1 1\narg x\narg yz\n")

# the script for both shells: pipelines, background processes, wait, command substitution, a loop, a here document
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
/tmp/p810 x yz | wc -l
echo end
"""
SH_AUS = ["start", "3", "back1", "back2", "3", "sub", "here sub", "12", "end"]

# link variants without -n: ldn must produce what the shipped ld produces; "-r -n": -r switches -n off, as in V7
GLEICH = (("plain", "", ""), ("s", "-s", "-s"), ("is", "-i -s", "-i -s"), ("i", "-i", "-i"), ("r", "-r", "-r"), ("rd", "-r -d", "-r -d"),
          ("rn", "-r", "-r -n"), ("in", "-i -s", "-i -n -s"))
LINK = "-X /usr/lib/crt0.o"
FRIST = 2_000_000_000              # cycles for the script of a test run (seconds of guest time are enough): a hang ends early


def _z(b, i):
    return struct.unpack(">H", b[i:i + 2])[0]


def kopf(b):
    k = struct.unpack(">8H", b[:16])
    return dict(zip(("magic", "text", "data", "bss", "syms", "entry", "pad", "flag"), k))


def symbole(b):
    h = kopf(b)
    ab = 16 + h["text"] + h["data"]
    aus = {}
    for i in range(ab, ab + h["syms"], 12):
        name, typ, _, wert = struct.unpack(">8sBBH", b[i:i + 12])
        if typ & 0o40:
            aus[name.rstrip(b"\0").decode("latin-1")] = wert
    return aus


# ---------------------------------------------------------------------------------------------------------------- host

def test_quellen():
    ld = pfade.pfad("userspace", "ld", "ld.c", system="plus").read_text()
    assert "#define\tNMAGIC\t0xE810" in ld and "case 'n':" in ld
    sys1 = pfade.pfad("kernel", "c", "sys1.c", system="plus").read_text()
    stapel, gesehen = [], set()
    for z in sys1.split("\n"):
        w = z.split()
        if w and w[0] in ("#ifdef", "#ifndef", "#if"):
            stapel.append(w[1] if w[0] == "#ifdef" else "")
        elif w and w[0] == "#else":
            stapel[-1] = ""
        elif w and w[0] == "#endif":
            stapel.pop()
        for wort in ("0xE810", "0xE811", "0xE831"):
            if "(int)" + wort in z:           # both plus kernels, or EM1024 (plan 68 M3): never the original
                assert "PLUSCFG" in stapel or "EM1024" in stapel, z
                gesehen.add(wort)
    assert len(gesehen) == 3, gesehen
    assert "0xE810" not in pfade.pfad("kernel", "c", "sys1.c", system="mutos8000").read_text()


# ---------------------------------------------------------------------------------------------------------------- guest

def _werkzeug():
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
    import cpa
    import hdrun
    if cpa.fehlt(True) or not os.path.isfile(hdrun.BAUKERNEL):
        pytest.skip("emulator, CP/M tool chain or build kernel missing")
    return hdrun


def _kernel(env, name):
    k = os.environ.get(env) or str(GEBAUT / name)
    if not os.path.isfile(k):
        pytest.skip("kernel %s missing" % k)
    return k


def _lauf(hdrun, arbeit, dateien, befehle, rueck, **kw):
    erg = hdrun.lauf(str(arbeit), dateien, befehle, rueck, **kw)
    os.remove(os.path.join(str(arbeit), "platte.img.gz"))
    fehlt = [n for n in rueck if erg[n] is None]
    assert not fehlt, fehlt
    return erg


def _laden(ordner, namen):
    aus = {}
    for n in namen:
        p = os.path.join(ordner, n)
        if not os.path.isfile(p):
            return None
        with open(p, "rb") as f:
            aus[n] = f.read()
    return aus


def _speichern(ordner, erg):
    os.makedirs(ordner, exist_ok=True)
    for n, b in erg.items():
        with open(os.path.join(ordner, n), "wb") as f:
            f.write(b)


def _bau1(hdrun, arbeit):
    """compile and link everything"""
    dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes(), "b/prog.c": PROG_C}
    sh = pfade.pfad("userspace", "sh", system="plus")
    for p in sorted(sh.iterdir()):
        if p.suffix in (".c", ".h"):
            dateien["b/sh/" + p.name] = p.read_bytes()
    dateien["b/sh/setjmp.h"] = (V7INC / "setjmp.h").read_bytes()
    dateien["b/sh/dir.h"] = (V7INC / "sys" / "dir.h").read_bytes()
    b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1",
         "cc -O -c prog.c >/tmp/prog.log 2>&1", "cp prog.o /tmp/prog.o",
         # WITHOUT -O: the plus shell compiled with `cc -O` hangs at its first command, also as E807 (measured 2026-12-25);
         # not a matter of E810, reported separately
         "cd sh && cc -I. -c *.c >/tmp/sh.log 2>&1",
         "/tmp/ldn -s %s -o /tmp/sh807 *.o -lc" % LINK, "/tmp/ldn -n -s %s -o /tmp/sh810 *.o -lc" % LINK,
         "cd /b",
         "/tmp/ldn %s -o /tmp/p807 prog.o -lc" % LINK, "/tmp/ldn -n %s -o /tmp/p810 prog.o -lc" % LINK,
         "/tmp/ldn -i %s -o /tmp/p811 prog.o -lc" % LINK]
    for name, alt, neu in GLEICH:
        b.append("/usr/bin/ld %s %s -o /tmp/a_%s prog.o -lc >/tmp/a_%s.log 2>&1" % (alt, LINK, name, name))
        b.append("/tmp/ldn %s %s -o /tmp/n_%s prog.o -lc >/tmp/n_%s.log 2>&1" % (neu, LINK, name, name))
    # cc hands -n on to ld: the installed ld of this disk copy is replaced by ldn
    b += ["cp /tmp/ldn /usr/bin/ld", "cc -n -O -o /tmp/pcc prog.c >/tmp/cc.log 2>&1"]
    rueck = ["ldn", "prog.o", "p807", "p810", "p811", "sh807", "sh810", "pcc"] + [x + n for n, _, _ in GLEICH for x in ("a_", "n_")]
    return _lauf(hdrun, arbeit, dateien, b, rueck)


def _pad_s(n):
    """assembler module with n bytes of text"""
    return ("pad_ module\n$NONSEGMENTED\nconstant\n\tG\t:= global\n\tPR\t:= procedure\n\tE\t:= entry\n"
            "G\t_pad\tPR\nE\n_pad:\n" + "nop\n" * (n // 2) + "end _pad\nend pad_\n")


ZWEI = ("q807", "q810", "e807", "e810")


def _bau2(hdrun, arbeit, eins):
    """the same program with a text of exactly 4096*n bytes"""
    n = -kopf(eins["p807"])["text"] % PAGE
    b = ["cd /b && as -u -o pad.o pad.s >/tmp/as.log 2>&1", "/tmp/ldn %s -o /tmp/q807 prog.o pad.o -lc" % LINK,
         "/tmp/ldn -n %s -o /tmp/q810 prog.o pad.o -lc" % LINK,
         # _etext only exists when somebody asks for it
         "/tmp/ldn -u _etext %s -o /tmp/e807 prog.o -lc" % LINK, "/tmp/ldn -n -u _etext %s -o /tmp/e810 prog.o -lc" % LINK]
    return _lauf(hdrun, arbeit, {"b/pad.s": _pad_s(n), "b/prog.o": eins["prog.o"], "tmp/ldn": eins["ldn"]}, b, list(ZWEI),
                 ausfuehrbar=["tmp/ldn"])


@pytest.fixture(scope="module")
def bau(tmp_path_factory):
    hdrun = _werkzeug()
    wurzel = os.environ.get("E810_ARBEIT") or str(tmp_path_factory.mktemp("e810"))
    fertig = os.path.join(wurzel, "fertig")
    namen = ["ldn", "prog.o", "p807", "p810", "p811", "sh807", "sh810", "pcc"] + list(ZWEI)
    namen += [x + n for n, _, _ in GLEICH for x in ("a_", "n_")]
    eins = [n for n in namen if n not in ZWEI]
    erg = _laden(fertig, eins)
    if erg is None:
        erg = _bau1(hdrun, os.path.join(wurzel, "bau1"))
        _speichern(fertig, erg)
    zwei = _laden(fertig, ZWEI)
    if zwei is None:
        zwei = _bau2(hdrun, os.path.join(wurzel, "bau2"), erg)
        _speichern(fertig, zwei)
    erg.update(zwei)
    return erg


def _paar_pruefen(a, b):
    """a = E807 file, b = E810 file of the same objects"""
    h7, h0 = kopf(a), kopf(b)
    t = h7["text"]
    assert (h7["magic"], h0["magic"]) == (E807, E810)
    assert h0["text"] == (t + PAGE - 1) // PAGE * PAGE
    assert (h0["data"], h0["bss"], h0["syms"], h0["entry"]) == (h7["data"], h7["bss"], h7["syms"], h7["entry"])
    assert len(b) - len(a) == h0["text"] - t
    assert b[16 + t:16 + h0["text"]] == bytes(h0["text"] - t)                       # the fill is zero
    delta = h0["text"] - t
    for ab, lang, ab0 in ((16, t, 16), (16 + t, h7["data"], 16 + h0["text"])):     # text and data: only data references move
        unterschied = {(_z(b, ab0 + i) - _z(a, ab + i)) & 0xFFFF for i in range(0, lang, 2)}
        assert unterschied <= {0, delta}, sorted(unterschied)
        if delta:
            assert delta in unterschied


@gast
def test_gast_dateien(bau):
    assert kopf(bau["p807"])["text"] % PAGE, "the test program must not be aligned by chance"
    assert kopf(bau["q807"])["text"] % PAGE == 0
    for a, b in (("p807", "p810"), ("q807", "q810"), ("sh807", "sh810")):
        _paar_pruefen(bau[a], bau[b])
    assert kopf(bau["q810"])["text"] == kopf(bau["q807"])["text"] and len(bau["q810"]) == len(bau["q807"])
    s7, s0 = symbole(bau["p807"]), symbole(bau["p810"])
    t7, t0 = kopf(bau["p807"])["text"], kopf(bau["p810"])["text"]
    e7, e0 = symbole(bau["e807"]), symbole(bau["e810"])
    assert e0["_etext"] == e7["_etext"] == kopf(bau["e807"])["text"] < kopf(bau["e810"])["text"]    # as V7: not rounded
    assert s0["_zahlen"] - t0 == s7["_zahlen"] - t7 >= 0
    assert s0["_edata"] - t0 == s7["_edata"] - t7
    assert s0["_end"] - t0 == s7["_end"] - t7
    assert s0["_main"] == s7["_main"]
    assert kopf(bau["p811"])["magic"] == E811
    assert kopf(bau["pcc"])["magic"] == E810                                        # cc -n reaches ld
    for name, _, neu in GLEICH:
        assert bau["a_" + name] == bau["n_" + name], "ld and ldn differ: %s" % neu


def _programme(bau):
    d = {"t/" + n: bau[n] for n in ("p807", "p810", "q807", "q810", "p811", "sh807", "sh810")}
    d["t/p831"] = struct.pack(">H", E831) + bau["p810"][2:]
    return d


def _text(b):
    return b.decode("latin-1").replace("\r", "")


@gast
@pytest.mark.parametrize("ziel,env,name,em", [("em256", "K1520_E810_KERNEL", "mutos_1216.plus-p7", "em256"),
                                              ("em1024", "K1520_E810_KERNEL_EM1024", "mutos_1216.plus-m3-em1024", "em1024+mapper")])
def test_gast_neu(bau, tmp_path, ziel, env, name, em):
    hdrun = _werkzeug()
    kern = _kernel(env, name)
    d = _programme(bau)
    d["t/scr"] = SKRIPT
    b = ["cp /t/* /tmp"]
    for p in ("p807", "p810", "q807", "q810"):
        b.append("echo step %s" % p)
        b.append("./%s x yz >o_%s 2>&1; echo $? >r_%s" % (p, p, p))
    for s in ("sh807", "sh810"):
        b.append("echo step %s" % s)
        b.append("./%s scr >o_%s 2>&1; echo $? >r_%s" % (s, s, s))
    for p in ("p811", "p831"):
        # an inner shell: the message of the shell that failed the exec goes to the fd 2 it was started with
        b.append("sh -c './%s x' >o_%s 2>&1; echo $? >r_%s" % (p, p, p))
    alle = ("p807", "p810", "q807", "q810", "sh807", "sh810", "p811", "p831")
    erg = _lauf(hdrun, tmp_path / "lauf", d, b, [x + p for p in alle for x in ("o_", "r_")],
                ausfuehrbar=list(d), kernel=kern, em=em, frist=FRIST)
    aus = {n: _text(v) for n, v in erg.items()}
    for p in ("p807", "p810", "q807", "q810"):
        assert aus["o_" + p] == ERWARTET, (p, aus["o_" + p])
    assert aus["o_sh807"].split("\n")[:-1] == aus["o_sh810"].split("\n")[:-1]
    assert [z.strip() for z in aus["o_sh810"].split("\n")[:-1]] == SH_AUS, aus["o_sh810"]
    if ziel == "em1024":                                                            # plan 68 M3: separate spaces
        assert aus["o_p811"] == ERWARTET.replace("arg yz\n", ""), aus["o_p811"]      # run as `p811 x`
    if ziel == "em1024":
        # plan 68 M4b: E831 is the overlay format here; p831 has no overlay header, so exec says ENOEXEC and the shell reads the
        # file as a script (kernel without E831: "too big", as the EM256 kernel below)
        assert "syntax error" in aus["o_p831"] and "arg x" not in aus["o_p831"], aus["o_p831"]
        assert aus["r_p831"].strip() != "0"
    else:
        for p in ("p811", "p831"):
            assert aus["o_" + p].strip().endswith("%s: too big" % p), (p, aus["o_" + p])
            assert aus["r_" + p].strip() != "0"


@gast
@pytest.mark.parametrize("name,em", [("mutos_1216.plus-p6", "em256"), ("mutos_1216.plus-k0-em1024", "em1024+mapper")])
def test_gast_alt(bau, tmp_path, name, em):
    hdrun = _werkzeug()
    kern = str(GEBAUT / name)
    if not os.path.isfile(kern):
        pytest.skip("kernel %s missing" % kern)
    d = _programme(bau)
    b = ["cp /t/* /tmp"]
    for p in ("p807", "p810", "p811"):
        b.append("./%s x yz >o_%s 2>&1; echo $? >r_%s" % (p, p, p))
    erg = _lauf(hdrun, tmp_path / "lauf", d, b, [x + p for p in ("p807", "p810", "p811") for x in ("o_", "r_")],
                ausfuehrbar=list(d), kernel=kern, em=em, frist=FRIST)
    aus = {n: _text(v) for n, v in erg.items()}
    assert aus["o_p807"] == ERWARTET                                                # the control
    assert aus["o_p810"] != ERWARTET and aus["r_p810"].strip() != "0", aus["o_p810"]
    assert "too big" not in aus["o_p810"] + aus["o_p811"]
    assert aus["r_p811"].strip() != "0"
