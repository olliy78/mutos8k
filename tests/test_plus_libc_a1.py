"""Plan 71 A1: setjmp/longjmp, alarm(), sleep(), times()/ftime() of the mutos-plus libc.

The programs are linked twice in one guest build run: with the shipped libc.a ("alt", the counter test, red) and with
the delivered libc.a (tools/plus/libcbau.py, "neu"), once without and once with overlays
(E831, ovl.o; EM1024 only).  Every kind of jump or sleep runs in its own child under a watchdog of the parent.

  sj  SP, locals and register variables of the setjmp caller after longjmp(): from functions with 0, 1 and 5 arguments, from
      a deeper one, out of a signal handler that hit pause(), kill(), read(), the setjmp caller itself, a function below
      it, and a second handler inside a first one
  sl  sleep(): repeated, with foreign signals, with a longer and a shorter alarm() of the caller, no alarm left behind
  tm  times()/ftime(): valid pointer -> 0; pointer into the unmapped gap -> -1 EFAULT (EM1024; the EM256 has no memory
      protection, the call succeeds there)

Kernels: $K1520_A1_KERNEL / $K1520_A1_KERNEL_EM1024, else mutos-plus/disks/gebaut/mutos_1216.plus-p7 / .plus-m7-em1024.
$A1_ARBEIT keeps the built libc and programs.  Guest tests need the emulator and the CP/M tool chain.
"""
import os
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import basisbau as B                                    # noqa: E402
from test_plus_e810 import _kernel, _werkzeug           # noqa: E402
import test_plus_overlay_ld as OV                       # noqa: E402

gast = pytest.mark.gast

# one child per kind, killed by the parent after a minute (a broken longjmp() may loop for ever)
WD_C = r"""
int wdpid;

wd()
{
	kill(wdpid, 9);
}

kind(art)
{
	int st, pid;

	fflush(stdout);
	if ((pid = fork()) == 0) {
		lauf(art);
		exit(0);
	}
	wdpid = pid;
	signal(14, wd);
	alarm(60);
	while (wait(&st) != pid)
		;
	signal(14, 1);
	alarm(0);
	if (st)
		printf("art %d status %d\n", art, st & 127);
}
"""

SJ_C = r"""
#include <stdio.h>
#include <signal.h>

int jb[3];		/* jmp_buf (the guest has no setjmp.h) */
int runde, pid, zaehl;
int pa[2];

probe()
{
	int x;

	return(&x);
}

h()
{
	signal(14, h);
	signal(2, h);
	longjmp(jb, 1);
}

h3()
{
	signal(3, h3);
	kill(pid, 2);
}

lauf(art)
{
	register a, b, c, d, e, f;
	int w[3], soll, ist, lok, reg, n;
	char z;

	a = 101;
	b = 102;
	c = 103;
	d = 104;
	e = 105;
	f = 106;
	w[0] = 1;
	w[1] = 2;
	w[2] = 3;
	pid = getpid();
	pipe(pa);
	signal(14, h);
	signal(2, h);
	signal(3, h3);
	n = art < 4 ? 100 : art == 4 || art == 6 || art == 7 || art == 9 ? 4 : 50;
	soll = probe();
	setjmp(jb);
	ist = probe();
	reg = a != 101 || b != 102 || c != 103 || d != 104 || e != 105 || f != 106;
	lok = w[0] != 1 || w[1] != 2 || w[2] != 3;
	if (ist != soll || reg || lok || runde >= n) {
		printf("art %d n %d drift %d lok %d reg %d\n", art, runde, ist - soll, lok, reg);
		return;
	}
	runde++;
	switch (art) {
	case 0:
		f0();
		break;
	case 1:
		f1(1);
		break;
	case 2:
		f5(1, 2, 3, 4, 5);
		break;
	case 3:
		d1(7);
		break;
	case 4:
		alarm(1);
		pause();
		break;
	case 5:
		kill(pid, 2);
		break;
	case 6:
		alarm(1);
		for (;;)
			zaehl++;
	case 7:
		alarm(1);
		tief();
		break;
	case 8:
		kill(pid, 3);
		break;
	case 9:
		alarm(1);
		read(pa[0], &z, 1);
		break;
	}
	printf("art %d n %d fell through\n", art, runde);
}

main()
{
	int art;

	for (art = 0; art < 10; art++)
		kind(art);
	printf("ende\n");
	exit(0);
}
""" + WD_C

# the callees; with overlays they are two of them
SJ1_C = r"""
extern int jb[], zaehl;

f0()
{
	longjmp(jb, 1);
}

f1(x)
{
	longjmp(jb, x);
}

f5(p, q, r, s, t)
{
	longjmp(jb, 1);
}

d1(x)
{
	register a, b, c, d, e, f;

	a = b = c = d = e = f = x;
	d2(a, b, c);
	zaehl += d + e + f;
}
"""

SJ2_C = r"""
extern int jb[], zaehl;

d2(x, y, z)
{
	register a, b, c, d, e, f;

	a = b = c = 201;
	d = e = f = 202;
	d3();
	zaehl += a + b + c + d + e + f;
}

d3()
{
	longjmp(jb, 1);
}

/* register variables with other values than the caller of setjmp has */
tief()
{
	register a, b, c, d, e, f;

	a = b = c = d = e = f = 301;
	for (;;)
		zaehl += a + b + c + d + e + f;
}
"""

SJ_N = [100, 100, 100, 100, 4, 50, 4, 4, 50, 4]
SJ_GUT = ["art %d n %d drift 0 lok 0 reg 0" % (a, n) for a, n in enumerate(SJ_N)] + ["ende"]

SL_C = r"""
#include <stdio.h>
#include <signal.h>

int zwei, vierzehn;

probe()
{
	int x;

	return(&x);
}

h2()
{
	signal(2, h2);
	zwei++;
}

h14()
{
	vierzehn++;
}

warte(s)
{
	long t, u;

	time(&t);
	do
		time(&u);
	while (u < t + s);
}

lauf(art)
{
	register a, b, c, d, e, f;
	int soll, i, r, alt, pid, st, drift, reg;
	long t0, t1;

	a = 101;
	b = 102;
	c = 103;
	d = 104;
	e = 105;
	f = 106;
	drift = 0;
	soll = probe();
	time(&t0);
	switch (art) {
	case 0:
		for (i = 0; i < 5; i++) {
			sleep(1);
			if (probe() != soll)
				drift++;
		}
		break;
	case 1:
		signal(2, h2);
		pid = getpid();
		if (fork() == 0) {
			warte(1);
			kill(pid, 2);
			warte(1);
			kill(pid, 2);
			_exit(0);
		}
		sleep(5);
		while (wait(&st) == -1)
			;
		break;
	case 2:
		signal(14, h14);
		alarm(30);
		sleep(2);
		break;
	case 3:
		signal(14, h14);
		alarm(1);
		sleep(5);
		break;
	case 4:
		signal(14, 0);		/* SIG_DFL: the watchdog of the parent left SIG_IGN */
		sleep(2);
		break;
	}
	time(&t1);
	if (probe() != soll)
		drift++;
	reg = a != 101 || b != 102 || c != 103 || d != 104 || e != 105 || f != 106;
	printf("art %d drift %d reg %d sek %d", art, drift, reg, t1 - t0 >= (art == 0 ? 4 : art == 3 ? 0 : 1) && t1 - t0 < 20);
	if (art == 1)
		printf(" sig %d", zwei);
	if (art == 2) {
		r = alarm(0);
		alt = signal(14, 1);
		printf(" rest %d handler %d rufe %d", r >= 25 && r <= 29, alt == (int)h14, vierzehn);
	}
	if (art == 3) {
		/* V7: the shorter alarm of the caller ends sleep() and is delivered about a second later */
		warte(3);
		printf(" rufe %d", vierzehn);
	}
	if (art == 4) {
		warte(3);
		r = alarm(0);
		alt = signal(14, 1);
		printf(" rest %d handler %d", r, alt);
	}
	printf("\n");
}

main()
{
	int art;

	for (art = 0; art < 5; art++)
		kind(art);
	printf("ende\n");
	exit(0);
}
""" + WD_C

SL_GUT = ["art 0 drift 0 reg 0 sek 1", "art 1 drift 0 reg 0 sek 1 sig 2", "art 2 drift 0 reg 0 sek 1 rest 1 handler 1 rufe 0",
          "art 3 drift 0 reg 0 sek 1 rufe 1", "art 4 drift 0 reg 0 sek 1 rest 0 handler 0", "ende"]

TM_C = r"""
#include <stdio.h>
extern int errno;
extern char *sbrk();

int buf[16];

/* a page well above the break and far below the stack: not mapped on the EM1024 */
gap()
{
	return((int)((char *)(((unsigned)sbrk(0) + 4095) & ~4095) + 4096));
}

zeig(n, r)
char *n;
{
	printf("%s r %d errno %d\n", n, r, errno);
	errno = 0;
}

main()
{
	zeig("times", times(buf));
	zeig("ftime", ftime(buf));
	zeig("times_gap", times(gap()));
	zeig("ftime_gap", ftime(gap()));
	exit(0);
}
"""


def _tm_gut(em1024):
    r = "-1 errno 14" if em1024 else "0 errno 0"
    return ["times r 0 errno 0", "ftime r 0 errno 0", "times_gap r " + r, "ftime_gap r " + r]


FLACH = ["sj", "sl", "tm"]
OVER = ["sjo", "slo"]          # the same programs as overlay programs (EM1024)
PROGRAMME = [n + v for n in FLACH + OVER for v in ("", "_n")]


def test_quellen():
    """host: the sources are ASCII and every stub that can be interrupted by a signal builds its frame with csv"""
    for s in (SJ_C, SJ1_C, SJ2_C, SL_C, TM_C):
        s.encode("ascii")
    namen = B.libc_quellen()
    for n in ("alarm", "csv", "kill", "pause", "read", "setjmp", "signal", "times", "time", "wait"):
        assert n in namen
    for n in namen:
        s = pfade.pfad("userspace", "libc", n + ".s", system="plus").read_text(encoding="latin-1")
        assert "push\t@r15,r14" not in s, n
    ovl = pfade.pfad("userspace", "ovl", "ovl.s", system="plus").read_text(encoding="latin-1")
    assert "push\t@r15,r14" not in ovl


@pytest.fixture(scope="module")
def bau(tmp_path_factory):
    wurzel = os.environ.get("A1_ARBEIT") or str(tmp_path_factory.mktemp("a1"))
    fertig = os.path.join(wurzel, "fertig")
    if not all(os.path.isfile(os.path.join(fertig, n)) for n in PROGRAMME):
        hdrun = _werkzeug()
        import libcbau
        import uspace as U
        with open(libcbau.fertig_pfad("libc"), "rb") as fh:          # plan 71 A3: the delivered libc.a
            dateien = {"b/libc.a": fh.read()}
        dateien["b/libcship.a"] = U.libc_archiv(wurzel)            # the hard disk image carries the delivered one as -lc
        dateien.update({"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes(),
                        "b/ovl.s": pfade.pfad("userspace", "ovl", "ovl.s", system="plus").read_bytes(),
                        "b/sj.c": SJ_C, "b/sj1.c": SJ1_C, "b/sj2.c": SJ2_C, "b/sl.c": SL_C, "b/tm.c": TM_C})
        # sl for the overlay build: the sleeping code is moved into an overlay
        dateien["b/slm.c"] = "main()\n{\n\tslmain();\n}\n"
        dateien["b/slo1.c"] = SL_C.replace("\nmain()\n", "\nslmain()\n")
        ld = "/tmp/ldn -u _etext " + OV.LINK + " -i"
        b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1", "as -u -o ovl.o ovl.s >/tmp/as.log 2>&1",
             "cc -O -c sj.c sj1.c sj2.c sl.c tm.c slm.c slo1.c >/tmp/cc.log 2>&1"]
        for v, lib in (("", "/b/libcship.a"), ("_n", "/b/libc.a")):
            for n, o in (("sj", "sj.o sj1.o sj2.o"), ("sl", "sl.o"), ("tm", "tm.o")):
                objekte = " ".join("/b/" + x for x in o.split())
                b.append("cc -s -o /tmp/%s%s %s %s >>/tmp/cc.log 2>&1" % (n, v, objekte, lib))
            b.append("%s -o /tmp/sjo%s sj.o -Z sj1.o -Z sj2.o -Y ovl.o %s >>/tmp/cc.log 2>&1" % (ld, v, lib))
            b.append("%s -o /tmp/slo%s slm.o -Z slo1.o -Y ovl.o %s >>/tmp/cc.log 2>&1" % (ld, v, lib))
        erg = hdrun.lauf(os.path.join(wurzel, "bau"), dateien, b, PROGRAMME + ["cc.log"], frist=20_000_000_000)
        os.remove(os.path.join(wurzel, "bau", "platte.img.gz"))
        assert all(erg[n] is not None for n in PROGRAMME), (erg["cc.log"] or b"").decode("latin-1")[-2000:]
        os.makedirs(fertig, exist_ok=True)
        for n in PROGRAMME:
            with open(os.path.join(fertig, n), "wb") as fh:
                fh.write(erg[n])
    aus = {}
    for n in PROGRAMME:
        with open(os.path.join(fertig, n), "rb") as fh:
            aus[n] = fh.read()
    return aus


def _lauf(tmp_path, bau, em1024, programme):
    """run the programs on the kernel under test -> {name: lines of its output}"""
    hdrun = _werkzeug()
    if em1024:
        kern, em = _kernel("K1520_A1_KERNEL_EM1024", "mutos_1216.plus-m7-em1024"), "em1024+mapper"
    else:
        kern, em = _kernel("K1520_A1_KERNEL", "mutos_1216.plus-p7"), None
    erg = hdrun.lauf(str(tmp_path / "lauf"), {"b/" + n: bau[n] for n in programme},
                     ["/b/%s >/tmp/%s.out 2>&1" % (n, n) for n in programme], [n + ".out" for n in programme],
                     kernel=kern, em=em, ausfuehrbar=["b/" + n for n in programme], frist=20_000_000_000)
    os.remove(str(tmp_path / "lauf" / "platte.img.gz"))
    aus = {n: (erg[n + ".out"] or b"").decode("latin-1").splitlines() for n in programme}
    print(aus)
    return aus


@gast
@pytest.mark.parametrize("em1024", [False, True], ids=["em256", "em1024"])
def test_gast_neu(tmp_path, bau, em1024):
    namen = [n + "_n" for n in FLACH + (OVER if em1024 else [])]
    aus = _lauf(tmp_path, bau, em1024, namen)
    for n in namen:
        if n.startswith("sj"):
            assert aus[n] == SJ_GUT, n
        elif n.startswith("sl"):
            assert aus[n] == SL_GUT, n
        else:
            assert aus[n] == _tm_gut(em1024), n


@gast
@pytest.mark.parametrize("em1024", [False, True], ids=["em256", "em1024"])
def test_gast_alt(tmp_path, bau, em1024):
    """counter test: the same programs with the libc.a of the disks"""
    namen = FLACH + (OVER if em1024 else [])
    aus = _lauf(tmp_path, bau, em1024, namen)
    for n in ["sj"] + (["sjo"] if em1024 else []):
        # kill() and pause() stubs: wrong register variables (or worse)
        for art in (4, 5):
            assert SJ_GUT[art] not in aus[n], (n, art)
    # SP moves by an amount that depends on the callee (0 for one argument); the longjmp() of ovl.o was right already (plan 68 M4c)
    for art in (0, 2):
        assert SJ_GUT[art] not in aus["sj"], art
    for n in ["sl"] + (["slo"] if em1024 else []):
        assert aus[n] != SL_GUT, n
    if em1024:
        assert aus["tm"] != _tm_gut(True)
