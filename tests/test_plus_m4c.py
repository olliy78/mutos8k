"""Plan 68 M4c: overlay programs E831 under signals, fork, exec, swap and ptrace on the EM1024 kernel.

  guest   one build run (on the build kernel); runs on the kernel under test (em1024+mapper)
          test_gast_sturm         700 signals from a second process plus alarm(), handlers nested three deep (one of them in an
                                  overlay), longjmp out of a handler, calls through all overlays; control --var ovsig
          test_gast_fork          fork below a chain of overlay functions, both processes go on and switch independently, exec
                                  from an overlay (failing, same program, another one and back); control --var ovfork
          test_gast_swap          hard disk swap (2048 blocks): 8 processes of a program with 164 KB of text and 11 of another
                                  one, each group pushes the other out (images AND texts); every page of every overlay is
                                  checked after swap-in, forks with the memory full; swapmap, coremap add up exactly;
                                  control --var swapseg / txtswl
          test_gast_gross         floppy swap (244 blocks): the 164 KB text does not fit; that process stays loaded, others are
                                  swapped, its sbrk() fails cleanly; control: the M4e kernel ($K1520_M4C_VORHER) kills it
          test_gast_gross_exec    a second such program is started with the memory full: no hang, no panic
          test_gast_ptrace        read/write words of the mapped overlay, breakpoint in it, single steps over sc #80H, core
                                  after a fault in an overlay; control --var ovtxc
          test_gast_core          adb (built in the guest) reads that core file: data and registers; code in an overlay is not
                                  accessible to adb (only the base text)
Kernel: $K1520_M4C_KERNEL, else mutos-plus/disks/gebaut/mutos_1216.plus-m7-em1024; controls are built in the guest (or taken
from $K1520_PLUS_EM1024DIR/<variant>).  $M4C_ARBEIT keeps the built programs.
"""
import os
import re
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
from test_plus_aout import V7INC, _quelle  # noqa: E402
from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_e810 import _werkzeug  # noqa: E402
from test_plus_m2 import _u_offsets  # noqa: E402
from test_plus_m3 import SWP_C  # noqa: E402
import test_plus_m4b as M  # noqa: E402
import test_plus_m4e as E  # noqa: E402
import test_plus_overlay_ld as OV  # noqa: E402

gast = pytest.mark.gast
GEBAUT = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut"

# aus(), zahl(), meld(): output without stdio, so that the root of a program stays in one page
KLEIN_C = E.ROOT_C[:E.ROOT_C.index("/* register and flag")]

# ---------------------------------------------------------------------------------------------------------------- signals

ST0_C = r"""
#include <stdio.h>
#include <signal.h>

#define NSIGS	700

int jb[3];		/* jmp_buf (the guest has no setjmp.h) */
int fehler, fertig, ack, it;
int n2, n3, n10, n14, n15, nlj;
int scharf;		/* alarm() is armed (libc alarm() returns nothing usable) */
int o1a(), o2a(), o3a(), o3h(), h14();
int (*zeiger[3])() = { o1a, o2a, o3a };

/* what the chains through the overlays have to return */
s3(p)
{
	return((p + 11) + p * 3 + 7);
}

s2(m)
{
	int r;

	r = s3(m + 1);
	return(r + m * 5 + (m + 11));
}

s1(n)
{
	int r;

	r = s2(n + 2);
	return(r + (n + 1) * 3);
}

soll(k, n)
{
	if (k == 0)
		return(s1(n));
	if (k == 1)
		return(s2(n));
	return(s3(n));
}

pruef(n)
{
	int k;

	n &= 255;
	if (o1a(n) != s1(n))
		fehler++;
	if (o2a(n) != s2(n))
		fehler++;
	if (o3a(n) != s3(n))
		fehler++;
	k = n % 3;
	if ((*zeiger[k])(n) != soll(k, n))
		fehler++;
	if (o1r(9) != 45)
		fehler++;
}

bestaet()
{
	write(ack, "a", 1);
}

/* handlers in the root.  h10 ends by mapping another overlay behind the back of ovl.o: sigret() has to bring back the one of
 * h3.  Only h10: no longjmp can happen then, and SIGALRM, the one signal left, is ignored for that moment -- a handler that
 * called into overlays before sigret() would trust the stale number of ovl.o. */
h2()
{
	signal(2, h2);
	n2++;
	pruef(n2);
	kill(getpid(), 3);
	pruef(n2 + 100);
	bestaet();
}

h10()
{
	signal(10, h10);
	n10++;
	pruef(n10 + 50);
	signal(14, 1);
	scharf = 0;		/* o1loop() arms again */
	rawsw(1 + n10 % 2);
}

/* scharf first: h10 may come in anywhere here and ignores SIGALRM; its scharf = 0 has to survive (plan 71 C4: with scharf = 1
 * at the end the alarm was lost for good) */
arm()
{
	scharf = 1;
	signal(14, h14);
	alarm(1);
}

/* longjmp() of h15 may cut this handler (or arm()) anywhere: the loop arms the alarm again then */
h14()
{
	scharf = 0;
	n14++;
	arm();
	pruef(n14 * 3);
}

h15()
{
	signal(15, h15);
	n15++;
	pruef(n15 + 7);
	longjmp(jb, 1);		/* o1loop() acknowledges: a second SIGTERM before the longjmp would cut two handlers at once */
}

h1()
{
	fertig = 1;
	bestaet();
}

sender(pp, fd)
{
	register i, j;
	int k;
	char c;

	for (i = 0; i <= NSIGS; i++) {
		k = (i * 131) % 211;
		for (j = 0; j < k * 24; j++)
			;
		kill(pp, i == NSIGS ? 1 : (i % 4 == 3 ? 15 : 2));
		if (read(fd, &c, 1) != 1)
			_exit(1);
	}
	_exit(0);
}

main()
{
	int p[2], pp, pid, st, r, cur;
	long t0, t1;

	time(&t0);
	signal(1, h1);
	signal(2, h2);
	signal(3, o3h);
	signal(10, h10);
	signal(14, h14);
	signal(15, h15);
	pipe(p);
	ack = p[1];
	pp = getpid();
	if ((pid = fork()) == 0)
		sender(pp, p[0]);
	arm();
	r = o1loop();
	signal(14, 1);
	alarm(0);
	while (wait(&st) != pid)
		;
	cur = rawsw(0);
	time(&t1);
	printf("sek %ld\n", t1 - t0);
	printf("loop %d fehler %d cur %d status %d\n", r, fehler, cur, st);
	printf("sig %d %d %d %d %d longjmp %d it %d\n", n2, n3, n10, n14, n15, nlj, it > 100);
	exit(0);
}
"""

ST1_C = r"""
extern int jb[];
extern int fehler, fertig, it, nlj, scharf;
extern int (*zeiger[])();

o1a(n)
{
	int a[4], r;

	a[0] = n + 1;
	r = o2a(n + 2);
	return(r + a[0] * 3);
}

o1c(n)
{
	return(n + 11);
}

o1r(d)
{
	int r;

	if (d == 0)
		return(0);
	r = o2r(d - 1);
	return(r + d);
}

/* the setjmp frame lies in this overlay: longjmp out of a handler has to map it again */
o1loop()
{
	int n, k, r;

	if (setjmp(jb)) {
		nlj++;
		scharf = 0;
		bestaet();
	}
	while (fertig == 0) {
		if (scharf == 0)
			arm();
		it++;
		n = it & 127;
		if (o2a(n) != s2(n))
			fehler++;
		if (o3a(n) != s3(n))
			fehler++;
		if (o1a(n) != s1(n))
			fehler++;
		k = n % 3;
		r = (*zeiger[k])(n);
		if (r != soll(k, n))
			fehler++;
	}
	return(77);
}
"""

ST2_C = r"""
o2a(m)
{
	int x, r, s;

	x = m * 5;
	r = o3a(m + 1);
	s = o1c(m);
	return(r + x + s);
}

o2c(n)
{
	return(n * 3);
}

o2r(d)
{
	int r;

	if (d == 0)
		return(0);
	r = o3r(d - 1);
	return(r + d);
}
"""

ST3_C = r"""
extern int n3, fehler;

o3a(p)
{
	int a, b;

	a = o1c(p);
	b = o2c(p);
	return(a + b + 7);
}

o3r(d)
{
	int r;

	if (d == 0)
		return(0);
	r = o1r(d - 1);
	return(r + d);
}

/* handler in an overlay (its address is a thunk in the root), takes another signal inside */
o3h()
{
	int x[4];

	signal(3, o3h);
	n3++;
	x[0] = n3;
	x[3] = ~n3;
	pruef(n3 + 7);
	kill(getpid(), 10);
	pruef(n3 + 90);
	if (x[0] != n3 || x[3] != ~n3)
		fehler++;
}
"""

# ------------------------------------------------------------------------------------------------- longjmp keeps SP

# lj0.c is the root, lj1.c / lj2.c are overlays. Each kind of longjmp() runs in its own process and stops at the first
# return from setjmp() with another stack pointer (address of a local of probe()) or with damaged variables.
# Kind 4 (signal inside the libc stub kill()) does not check the register variable: the stub builds a frame of r14
# only, longjmp() reads r8..r13 from below it (the libc.a of the disks; the one of plan 71 A1 uses csv, test_plus_libc_a1).
# Kind 6 is the same without that frame.
LJ0_C = r"""
#include <stdio.h>
#include <signal.h>

int jb[3];		/* jmp_buf (the guest has no setjmp.h) */
int art, runde, soll, ist, lokal, reg, pid;

probe()
{
	int x;

	return(&x);
}

f0()
{
	longjmp(jb, 1);
}

f1(a)
{
	longjmp(jb, a);
}

f5(a, b, c, d, e)
{
	longjmp(jb, 1);
}

h()
{
	signal(2, h);
	longjmp(jb, 1);
}

main()
{
	int st;

	for (art = 0; art < 7; art++) {
		fflush(stdout);
		if (fork() == 0) {
			pid = getpid();
			signal(2, h);
			lauf();
			printf("art %d runde %d drift %d lokal %d reg %d\n", art, runde, ist - soll, lokal, reg);
			exit(0);
		}
		wait(&st);
		if (st)
			printf("art %d status %d\n", art, st & 127);
	}
	exit(0);
}
"""

LJ1_C = r"""
extern int jb[];
extern int art, runde, soll, ist, lokal, reg, pid;

lauf()
{
	register r;
	int w[3];

	r = 4711;
	w[0] = 1;
	w[1] = 2;
	w[2] = 3;
	soll = probe();
	setjmp(jb);
	ist = probe();
	if (r != 4711)
		reg = 1;
	if (w[0] != 1 || w[1] != 2 || w[2] != 3)
		lokal = 1;
	if (ist != soll || lokal || reg && art != 4 || runde >= 100)
		return;
	runde++;
	if (art == 0)
		f0();
	if (art == 1)
		f1(1);
	if (art == 2)
		f5(1, 2, 3, 4, 5);
	if (art == 3)
		g0();
	if (art == 4)
		kill(pid, 2);		/* a system call stub has no frame: the signal hits this one */
	if (art == 5)
		longjmp(jb, 1);
	if (art == 6)
		mykill(pid, 2);
	lokal = 99;
}
"""

LJ2_C = r"""
extern int jb[];

g0()
{
	longjmp(jb, 1);
}
"""

LJ3_S = r"""! lj3.s: kill() without a frame !
lj3_ module
$NONSEGMENTED
constant
	G	:= global
	PR	:= procedure
	E	:= entry
G	_mykill	PR
E
_mykill:
	ld	r0,%0002(r15)
	ld	r1,%0004(r15)
	sc	#%25
	ret
end _mykill
end lj3_
"""

LJ_GUT = ["art %d runde 100 drift 0 lokal 0 reg %s" % (a, "-" if a == 4 else "0") for a in range(7)]
LJ_NEU = """\tldm\tr8,%FFF4(r14),#6
\tld\tr3,%0004(r1)
\tld\tr4,%0002(r1)
\tld\tr14,@r1
\tld\tr15,r4
\tinc\tr15,#2
\tjp\t@r3
"""
LJ_ALT = """\tld\tr0,%0004(r1)
\tld\t%0002(r14),r0
\tjp\tcret
"""


@gast
def test_gast_longjmp(tmp_path):
    """longjmp() of ovl.o: SP and variables of the setjmp caller; control: the old end of _longjmp (libc) in the same run.
    The values of the same program without overlays (libc setjmp.s) are printed only."""
    _need()
    hdrun = _werkzeug()
    ovl = pfade.pfad("userspace", "ovl", "ovl.s", system="plus").read_text()
    assert ovl.count(LJ_NEU) == 1
    alt = ovl.replace(LJ_NEU, LJ_ALT)
    dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes(), "b/ovl.s": ovl.encode(),
               "b/ovla.s": alt.encode(), "b/ovkr.s": M.OVKR_S, "b/lj0.c": LJ0_C, "b/lj1.c": LJ1_C, "b/lj2.c": LJ2_C, "b/lj3.s": LJ3_S}
    ld = "/tmp/ldn -u _etext " + OV.LINK
    b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1", "cc -O -c lj0.c lj1.c lj2.c >/tmp/cc.log 2>&1",
         "as -u -o ovl.o ovl.s >>/tmp/cc.log 2>&1", "as -u -o ovla.o ovla.s >>/tmp/cc.log 2>&1",
         "as -u -o ovkr.o ovkr.s >>/tmp/cc.log 2>&1",
         "as -u -o lj3.o lj3.s >>/tmp/cc.log 2>&1"]
    for n, o in (("lj", "ovl.o"), ("lja", "ovla.o")):
        b.append("%s -i -o /tmp/%s lj0.o ovkr.o lj3.o -Z lj1.o -Z lj2.o -Y %s -lc >>/tmp/cc.log 2>&1" % (ld, n, o))
    b.append("cc -s -o /tmp/ljp lj0.o lj1.o lj2.o lj3.o >>/tmp/cc.log 2>&1")
    progs = ["lj", "lja", "ljp"]
    kern = _neu()
    erg = hdrun.lauf(str(tmp_path / "bau"), dateien, b, progs + ["cc.log"], frist=20_000_000_000)     # build kernel
    assert all(erg[n] is not None for n in progs), (erg["cc.log"] or b"").decode("latin-1")[-2000:]
    rueck = [n + ".out" for n in progs]
    erg = hdrun.lauf(str(tmp_path / "lauf"), {"b/" + n: erg[n] for n in progs},
                     ["/b/%s >/tmp/%s.out 2>&1" % (n, n) for n in progs], rueck, kernel=kern, em="em1024+mapper",
                     ausfuehrbar=["b/" + n for n in progs], frist=10_000_000_000)
    aus = {n: (erg[n] or b"").decode("latin-1") for n in rueck}
    print(aus)
    zeilen = re.sub(r"(art 4 .* reg )\d", r"\g<1>-", aus["lj.out"]).splitlines()
    assert zeilen == LJ_GUT
    assert "art 0 runde 1 drift 2 " in aus["lja.out"]


# ------------------------------------------------------------------------------------------------------------ fork, exec

FX0_C = r"""
#include <stdio.h>
int bad;
int pa[2], pb[2];

main(argc, argv)
char **argv;
{
	int pid, st, c;

	c = argv[1][0];
	st = rawsw(0);		/* a new image has no overlay mapped */
	if (st != 0)
		bad++;
	switch (c) {
	case 'F':
		pipe(pa);
		pipe(pb);
		fflush(stdout);
		pid = o1f();
		if (pid == 0) {
			o3pp(pa[1], pb[0]);
			printf("kind %d\n", bad);
			exit(bad != 0);
		}
		o2pp(pb[1], pa[0]);
		while (wait(&st) != pid)
			;
		printf("vater %d status %d\n", bad, st);
		break;
	case 'X':
		o2x(argv[0]);
		printf("X %d\n", bad);
		break;
	case 'y':
		printf("y %d\n", bad);
		fflush(stdout);
		o3x();
		break;
	case 'z':
		printf("z %d\n", bad);
		fflush(stdout);
		o1x();
		break;
	case 'w':
		printf("w %d\n", bad);
		break;
	}
	exit(0);
}
"""

FX1_C = r"""
extern int bad;

o1v(x)
{
	return(x + 100);
}

o1f()
{
	int loc, pid;

	loc = 4711;
	pid = o2f();
	if (loc != 4711 || o1v(1) != 101)
		bad++;
	return(pid);
}

o1x()
{
	execl("fx", "fx", "w", 0);
	bad++;
}
"""

FX2_C = r"""
#include <stdio.h>
extern int bad;

o2v(x)
{
	return(x + 200);
}

o2f()
{
	int pid, r;

	pid = o3f();
	r = o2v(5);
	if (r != 205)
		bad++;
	return(pid);
}

/* parent: reads first; blocks in read() with overlay 2 mapped while the child switches */
o2pp(w, r)
{
	register i;
	char c;

	for (i = 0; i < 30; i++) {
		if (read(r, &c, 1) != 1 || c != 'k')
			bad++;
		if (o3v(i) != i + 300 || o1v(i) != i + 100 || o2v(i) != i + 200)
			bad++;
		if (write(w, "v", 1) != 1)
			bad++;
	}
}

o2x(prog)
char *prog;
{
	int st, pid;

	if (execl("nix", "nix", 0) != -1 || o2v(1) != 201 || o3v(1) != 301)
		bad++;
	fflush(stdout);
	if ((pid = fork()) == 0) {
		execl(prog, prog, "y", 0);
		_exit(9);
	}
	while (wait(&st) != pid)
		;
	if (st != 0 || o1v(2) != 102 || o2v(2) != 202)
		bad++;
}
"""

FX3_C = r"""
extern int bad;

o3v(x)
{
	return(x + 300);
}

o3f()
{
	int pid, r;

	pid = fork();
	r = rawsw(3);		/* both processes go on in overlay 3 */
	if (r != 3)
		bad++;
	return(pid);
}

o3pp(w, r)
{
	register i;
	char c;

	for (i = 0; i < 30; i++) {
		if (write(w, "k", 1) != 1)
			bad++;
		if (read(r, &c, 1) != 1 || c != 'v')
			bad++;
		if (o1v(i) != i + 100 || o2v(i) != i + 200 || o3v(i) != i + 300)
			bad++;
	}
}

o3x()
{
	execl("fy", "fy", "z", 0);
	bad++;
}
"""

# ------------------------------------------------------------------------------------------------------------------ swap

# helpers of the workers and of the ptrace program: rawsw(n), hier(address), schr()
WKH_S = r"""! wkh.s: assembler part of test_plus_m4c.py !
wkh_ module
$NONSEGMENTED
constant
	G	:= global
	PR	:= procedure
	E	:= entry
G	_rawsw	PR
E
_rawsw:
	ld	r0,%0002(r15)
	sc	#%80
	ld	r2,r0
	ret
end _rawsw
G	_hier	PR
E
_hier:
	ld	r1,%0002(r15)
	call	@r1
	ret
end _hier
! sc #80H to overlay 3 with a known layout for the single steps: +0 ld (4 bytes), +4 sc, +6 ld !
G	_schr	PR
E
_schr:
	ld	r0,#%0003
	sc	#%80
	ld	r2,r0
	ret
end _schr
end wkh_
"""

# worker: wk ID PROG CMD1 CMD2 REPORT OVERLAY-PAGES DATA-KB.  Root in one page, overlays of marker pages (seiten_s)
WK_C = KLEIN_C + r"""
extern char *sbrk();
int id, prog, nov, fehl;
int gr[16];
char *dat;
unsigned lang;

zahlein(s)
register char *s;
{
	register n;

	for (n = 0; *s; s++)
		n = n * 10 + *s - '0';
	return(n);
}

/* all pages of overlay k, which has to be mapped: first and last instructions of each */
ovpruef(k)
{
	register j;
	register unsigned a;
	int m;

	a = 0x1000;
	for (j = 0; j < gr[k]; j++) {
		m = (prog << 12) | (k << 6) | (j << 1);
		if (hier(a) != m || hier(a + 0x0FFA) != m + 1)
			fehl++;
		a += 0x1000;
	}
}

pruef()
{
	register k;
	register unsigned i;

	for (k = 1; k <= nov; k++) {
		rawsw(k);
		ovpruef(k);
	}
	for (i = 0; i < lang; i += 64)
		if (dat[i] != (char)(id + (i >> 6) + (i >> 8)))
			fehl++;
}

main(argc, argv)
char **argv;
{
	int fd[2], rep, r, cur, pid, st;
	register unsigned i;
	char c, a;

	id = zahlein(argv[1]);
	prog = zahlein(argv[2]);
	fd[0] = zahlein(argv[3]);
	fd[1] = zahlein(argv[4]);
	rep = zahlein(argv[5]);
	for (nov = 0; argv[6][nov]; nov++)
		gr[nov + 1] = argv[6][nov] - '0';
	lang = zahlein(argv[7]) << 10;
	/* in two steps: sbrk() takes an int, 32 KB and more at once are a negative one (ENOMEM since plan 53 B2a) */
	dat = sbrk(lang / 2);
	if ((int)dat == -1 || (int)sbrk(lang - lang / 2) == -1) {
		write(rep, "m", 1);
		_exit(2);
	}
	for (i = 0; i < lang; i += 64)
		dat[i] = id + (i >> 6) + (i >> 8);
	pruef();
	a = fehl ? 'x' : 'r';
	write(rep, &a, 1);
	for (r = 0;; r++) {
		cur = 1 + id % nov;
		rawsw(cur);
		if (read(fd[r & 1], &c, 1) != 1)
			break;
		ovpruef(cur);		/* the mapped overlay has survived the sleep (and a swap) */
		pruef();
		if (c == 'q')
			break;
		a = 'r';
		if (c == 'f') {		/* fork with an overlay mapped and the memory full */
			rawsw(cur);
			if ((pid = fork()) == 0) {
				ovpruef(cur);
				pruef();
				_exit(fehl != 0);
			}
			if (pid == -1)
				a = 'k';
			else {
				while (wait(&st) != pid)
					;
				if (st != 0)
					fehl++;
				ovpruef(cur);
			}
		}
		if (c == 'e')		/* more memory: the text may be too big to leave */
			a = (int)sbrk(8192) == -1 ? 'n' : 'g';
		if (fehl)
			a = 'x';
		write(rep, &a, 1);
	}
	_exit(fehl != 0);
}
"""

# programs of the workers: name -> (program number, pages of the overlays)
ARBEITER = {"wa": (1, "4444444444"), "wb": (2, "632"), "wc": (3, "1")}


def seiten_s(prog, k, seiten):
    """overlay k of worker program prog: each page starts and ends with `ld r2,#marker ; ret`"""
    t = "ov_ module\n$NONSEGMENTED\nconstant\n\tG\t:= global\n\tPR\t:= procedure\n\tE\t:= entry\nG\t_v%d\tPR\nE\n_v%d:\n" % (k, k)
    for j in range(seiten):
        m = (prog << 12) | (k << 6) | (j << 1)
        t += "ld\tr2,#%d\nret\n" % m + "nop\n" * 2042 + "ld\tr2,#%d\nret\n" % (m + 1)
    return t + "end _v%d\nend ov_\n" % k


def _buecher(sw, geraet, basis):
    """the books of swapmap/coremap of test_plus_m3.py for a swap area of sw blocks behind block `basis` of `geraet`"""
    t = SWP_C[:SWP_C.index("#define NSW")]
    assert "#define SWAPW\t244" in t and '"/dev/rrk2"' in t and "249 + q.p_addr" in t
    t = t.replace("#define SWAPW\t244", "#define SWAPW\t%d" % sw).replace('"/dev/rrk2"', '"%s"' % geraet)
    return _u_offsets(t.replace("249 + q.p_addr", "%d + q.p_addr" % basis))


# common part of the two controllers
CT_C = r"""
extern int errno;
int rep[2], ga[2][2], gb[2][2];
int nr;
int kpid[48];		/* who was started, printed with each stand: the kernel reports a killed process by number */

/* start worker `name`, its report pipe fd[1], wait for its first answer -> the answer, 0 = it is gone */
starte(name, prog, g, ov, kb, fd)
char *name, *prog, *ov, *kb;
int g[2][2], *fd;
{
	char a[8], b[8], c[8], d[8], e;
	int pid;

	sprintf(a, "%d", nr++);
	sprintf(b, "%d", g[0][0]);
	sprintf(c, "%d", g[1][0]);
	sprintf(d, "%d", fd[1]);
	fflush(stdout);
	if ((pid = fork()) == 0) {
		execl(name, name, a, prog, b, c, d, ov, kb, 0);
		printf("exec %d\n", errno);
		fflush(stdout);
		write(fd[1], "X", 1);
		_exit(9);
	}
	if (pid == -1) {
		printf("fork %d\n", errno);
		return('k');
	}
	kpid[nr - 1] = pid;
	if (read(fd[0], &e, 1) != 1)
		return(0);
	return(e);
}

sende(g, r, c, n)
int g[2][2];
{
	char x;

	x = c;
	while (n--)
		write(g[r & 1][1], &x, 1);
}

ernte(was, n)
char *was;
{
	char c;

	printf("%s ", was);
	while (n-- && read(rep[0], &c, 1) == 1)
		printf("%c", c);
	printf("\n");
	fflush(stdout);
}

/* one answer from a single worker, "-" when it is gone */
hole(was, fd)
char *was;
{
	char c;

	if (read(fd, &c, 1) != 1)
		c = '-';
	printf("%s %c\n", was, c);
	fflush(stdout);
}

stand(s, t)
char *s;
{
	sleep(t);
	printf("stand %s\n", s);
	printf("ich %d, started", getpid());
	for (t = 0; t < nr; t++)
		printf(" %d", kpid[t]);
	printf("\n");
	bilanz();
	tzeig();
	fflush(stdout);
}

ende(n)
{
	int st, gut, tot;

	gut = tot = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
		else {
			tot++;
			printf("status %x\n", st);
		}
	printf("kinder %d gut %d rest %d\n", n, gut, tot);
}

anfang()
{
	int i;

	topen();
	if (!suche()) {
		printf("swapmap not found\n");
		exit(1);
	}
	pipe(rep);
	for (i = 0; i < 2; i++) {
		pipe(ga[i]);
		pipe(gb[i]);
	}
	stand("leer", 2);
}
"""

# hard disk: groups of wa (164 KB text) and wb push each other out
CTL_C = _buecher(2048, "/dev/rrk4", 13951) + CT_C + r"""
#define NA	8
#define NB	11

main()
{
	int i;

	anfang();
	printf("a ");
	for (i = 0; i < NA; i++)
		printf("%c", starte("wa", "1", ga, "4444444444", "52", rep));
	printf("\n");
	stand("a", 10);
	printf("b ");
	for (i = 0; i < NB; i++)
		printf("%c", starte("wb", "2", gb, "632", "52", rep));
	printf("\n");
	stand("b", 20);
	sende(ga, 0, 'v', NA);
	ernte("av", NA);
	stand("av", 20);
	sende(gb, 0, 'f', NB);
	ernte("bf", NB);
	stand("bf", 20);
	sende(ga, 1, 'f', NA);
	ernte("af", NA);
	stand("af", 20);
	sende(gb, 1, 'v', NB);
	ernte("bv", NB);
	stand("bv", 20);
	sende(ga, 2, 'q', NA);
	sende(gb, 2, 'q', NB);
	ende(NA + NB);
	stand("ende", 10);
	printf("fertig\n");
}
"""

# floppy: one wa (too big for the swap area) with many small workers; GC x: then a second program like wa
GC_C = _buecher(244, "/dev/rrk2", 249) + CT_C + r"""
#define NC	13

char kbuf[512];

/* the second big program: wa as another file */
kopie()
{
	int a, b, n;

	a = open("wa", 0);
	b = creat("/tmp/wa2", 0755);
	while ((n = read(a, kbuf, 512)) > 0)
		if (write(b, kbuf, n) != n)
			break;
	if (a < 0 || b < 0 || n != 0) {
		printf("copy failed %d\n", errno);
		exit(1);
	}
	close(a);
	close(b);
}

main(argc, argv)
char **argv;
{
	int i, eigen[2], gross[2], n;
	char e;

	if (argc > 1)
		kopie();
	anfang();
	pipe(gross);		/* its own report pipe: end of file when it is gone */
	e = starte("wa", "1", ga, "4444444444", "52", gross);
	close(gross[1]);
	printf("big %c\n", e ? e : '-');
	stand("big", 5);
	printf("c ");
	for (i = 0; i < NC; i++) {
		printf("%c", starte("wc", "3", gb, "1", "32", rep));
		fflush(stdout);
	}
	printf("\n");
	stand("c", 10);
	sende(gb, 0, 'v', NC);
	ernte("cv", NC);
	stand("cv", 10);
	sende(ga, 0, 'e', 1);
	hole("mehr", gross[0]);
	sende(ga, 1, 'v', 1);
	hole("bigv", gross[0]);
	n = NC + 1;
	if (argc > 1) {
		pipe(eigen);
		e = starte("/tmp/wa2", "1", ga, "4444444444", "8", eigen);
		printf("zweit %c\n", e ? e : '-');
		fflush(stdout);
		n++;
		if (e)
			sende(ga, 0, 'q', 1);	/* the second one waits on ga[0] */
		if (e)
			stand("zweit", 40);
		sende(gb, 1, 'v', NC);
		ernte("cv2", NC);
		sende(gb, 2, 'q', NC);
		sende(ga, 2, 'q', 1);
	} else {
		sende(gb, 1, 'q', NC);
		sende(ga, 2, 'q', 1);
	}
	ende(n);
	stand("ende", 10);
	printf("fertig\n");
}
"""

# ------------------------------------------------------------------------------------------------------------------ ptrace

PT_C = KLEIN_C + r"""
extern int errno;
int schr();
int marke;		/* read by adb in the core file */

struct sbuf { int dev, ino, mode, nl, uid, gid, rdev; long size; long a, m, c; };

kind()
{
	int r;

	rawsw(2);
	kill(getpid(), 2);	/* stops: overlay 2 is mapped */
	meld("z", (long)hier(0x1000));
	r = schr();
	meld("alt", (long)r);
	meld("jetzt", (long)hier(0x1000));
	rawsw(0);
	_exit(5);
}

halt(pid)
{
	int st;

	while (wait(&st) != pid)
		;
	if ((st & 0377) != 0177) {
		meld("tot", (long)st);
		_exit(1);
	}
	return((st >> 8) & 0377);
}

main(argc, argv)
char **argv;
{
	int pid, st, a0, pcp, w0, s;
	struct sbuf sb;

	if (argc > 1)
		kind();
	if ((pid = fork()) == 0) {
		ptrace(0, 0, 0, 0);
		execl(argv[0], argv[0], "t", 0);
		_exit(8);
	}
	meld("halt", (long)halt(pid));
	errno = 0;
	ptrace(1, pid, 0x1000, 0);
	meld("leer", (long)errno);	/* no overlay mapped: nothing there */
	ptrace(7, pid, 1, 0);
	meld("halt", (long)halt(pid));
	errno = 0;
	w0 = ptrace(1, pid, 0x1000, 0);
	meld("w0", (long)w0);
	meld("w1", (long)ptrace(1, pid, 0x1002, 0));
	ptrace(4, pid, 0x1002, 299);
	meld("neu", (long)ptrace(1, pid, 0x1002, 0));
	meld("errno", (long)errno);
	ptrace(4, pid, 0x1000, 0x7C06);		/* breakpoint in the overlay */
	ptrace(7, pid, 1, 0);
	meld("halt", (long)halt(pid));
	a0 = ptrace(3, pid, OFF_AR0, 0);
	pcp = a0 - 0xFC00 + 24;
	meld("pc", (long)ptrace(3, pid, pcp, 0));
	ptrace(4, pid, 0x1000, w0);
	ptrace(6, pid, pcp, 0x1000);
	s = ptrace(1, pid, schr, 0);
	ptrace(4, pid, schr, 0x7C06);
	ptrace(7, pid, 1, 0);
	meld("halt", (long)halt(pid));
	ptrace(4, pid, schr, s);
	ptrace(6, pid, pcp, schr);
	ptrace(9, pid, 1, 0);			/* single step: ld r0,#3 */
	meld("halt", (long)halt(pid));
	meld("s1", (long)(ptrace(3, pid, pcp, 0) - (int)schr));
	meld("w1", (long)ptrace(1, pid, 0x1002, 0));
	ptrace(9, pid, 1, 0);			/* single step over sc #80H: the C way */
	meld("halt", (long)halt(pid));
	meld("s2", (long)(ptrace(3, pid, pcp, 0) - (int)schr));
	meld("r0", (long)ptrace(3, pid, a0 - 0xFC00, 0));
	meld("nun", (long)ptrace(1, pid, 0x1002, 0));
	ptrace(9, pid, 1, 0);
	meld("halt", (long)halt(pid));
	meld("s3", (long)(ptrace(3, pid, pcp, 0) - (int)schr));
	ptrace(7, pid, 1, 0);
	while (wait(&st) != pid)
		;
	meld("ende", (long)st);
	if ((pid = fork()) == 0) {
		marke = 4711;
		rawsw(3);
		hier(0x1006);		/* access into the gap from overlay 3 */
		_exit(9);
	}
	while (wait(&st) != pid)
		;
	meld("core", (long)st);
	sb.size = 0;
	stat("core", &sb);
	meld("gross", (long)(sb.size > 1024L));
	aus("fertig\n");
	_exit(0);
}
"""


def _pt_s(k, mehr=""):
    return ("ov_ module\n$NONSEGMENTED\nconstant\n\tG\t:= global\n\tPR\t:= procedure\n\tE\t:= entry\nG\t_v%d\tPR\nE\n_v%d:\n"
            "ld\tr2,#%d\nret\n%send _v%d\nend ov_\n" % (k, k, k * 101, mehr, k))


PROGRAMME = ["sturm", "fx", "fy", "wa", "wb", "wc", "pt", "ctl", "gc"]


@pytest.fixture(scope="module")
def bau(tmp_path_factory):
    wurzel = os.environ.get("M4C_ARBEIT") or str(tmp_path_factory.mktemp("m4c"))
    fertig = os.path.join(wurzel, "fertig")
    fehlt = [n for n in PROGRAMME if not os.path.isfile(os.path.join(fertig, n))]
    if fehlt:
        hdrun = _werkzeug()
        dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes(),
                   "b/ovl.s": pfade.pfad("userspace", "ovl", "ovl.s", system="plus").read_bytes(),
                   "b/ovkr.s": M.OVKR_S, "b/wkh.s": WKH_S, "b/wk.c": WK_C, "b/ctl.c": CTL_C, "b/gc.c": GC_C,
                   "b/pt.c": _u_offsets(PT_C), "b/pt_1.s": _pt_s(1), "b/pt_2.s": _pt_s(2),
                   "b/pt_3.s": _pt_s(3, "ld\tr2,#%A000\nld\tr3,@r2\nret\n")}
        for n, t in (("st0", ST0_C), ("st1", ST1_C), ("st2", ST2_C), ("st3", ST3_C), ("fx0", FX0_C), ("fx1", FX1_C),
                     ("fx2", FX2_C), ("fx3", FX3_C)):
            dateien["b/%s.c" % n] = t
        ld = "/tmp/ldn -u _etext " + OV.LINK
        b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1"]
        wk = [n for n in ARBEITER if n in fehlt]
        cq = (["st0", "st1", "st2", "st3"] if "sturm" in fehlt else []) + (["fx0", "fx1", "fx2", "fx3"]
              if "fx" in fehlt or "fy" in fehlt else []) + (["wk"] if wk else []) + (["pt"] if "pt" in fehlt else [])
        for n in cq:
            b.append("cc -O -c %s.c >>/tmp/cc.log 2>&1" % n)
        for n in ["ovl", "ovkr", "wkh"] + (["pt_1", "pt_2", "pt_3"] if "pt" in fehlt else []):
            b.append("as -u -o %s.o %s.s >>/tmp/cc.log 2>&1" % (n, n))
        ovl = "-Y ovl.o -lc"
        links = {"sturm": "st0.o ovkr.o -Z st1.o -Z st2.o -Z st3.o", "fx": "fx0.o ovkr.o -Z fx1.o -Z fx2.o -Z fx3.o",
                 "fy": "fx0.o ovkr.o -Z fx3.o -Z fx1.o -Z fx2.o", "pt": "pt.o wkh.o -Z pt_1.o -Z pt_2.o -Z pt_3.o"}
        for name in wk:
            prog, gr = ARBEITER[name]
            objs = []
            for k, n in enumerate(gr, 1):
                q = "%s_%d" % (name, k)
                dateien["b/%s.s" % q] = seiten_s(prog, k, int(n))
                b.append("as -u -o %s.o %s.s >>/tmp/cc.log 2>&1" % (q, q))
                objs.append("-Z %s.o" % q)
            links[name] = "wk.o wkh.o " + " ".join(objs)
        for name, objs in links.items():
            if name not in fehlt:
                continue
            b.append("%s -i -o /tmp/%s %s %s >>/tmp/cc.log 2>&1" % (ld, name, objs, ovl))
        b += ["cc -s -o /tmp/%s %s.c >>/tmp/cc.log 2>&1" % (n, n) for n in ("ctl", "gc") if n in fehlt]
        erg = hdrun.lauf(os.path.join(wurzel, "bau"), dateien, b, fehlt + ["cc.log"], frist=40_000_000_000)
        os.remove(os.path.join(wurzel, "bau", "platte.img.gz"))
        assert all(erg[n] is not None for n in fehlt), (erg["cc.log"] or b"").decode("latin-1")[-3000:]
        os.makedirs(fertig, exist_ok=True)
        for n in fehlt:
            with open(os.path.join(fertig, n), "wb") as f:
                f.write(erg[n])
    aus = {}
    for n in PROGRAMME:
        with open(os.path.join(fertig, n), "rb") as f:
            aus[n] = f.read()
    return aus


def _neu():
    k = os.environ.get("K1520_M4C_KERNEL") or str(GEBAUT / "mutos_1216.plus-m7-em1024")
    if not os.path.isfile(k):
        pytest.skip("kernel %s missing" % k)
    return k


def test_quellen():
    for s in (ST0_C, ST1_C, ST2_C, ST3_C, FX0_C, FX1_C, FX2_C, FX3_C, WKH_S, WK_C, CTL_C, GC_C, PT_C):
        s.encode("ascii")


@gast
def test_dateien(bau):
    """overlay programs with the intended layout; wa holds more text than the floppy swap area (244 blocks)"""
    for n in ("sturm", "fx", "fy", "pt") + tuple(ARBEITER):
        assert OV.Aus(bau[n]).magic == OV.E831, n
    for n, (_, gr) in list(ARBEITER.items()) + [("pt", (0, "111"))]:
        a = OV.Aus(bau[n])
        assert 0 < a.tsize <= 4096, (n, a.tsize)
        assert [(x + 4095) // 4096 for x in a.ovh[1:1 + len(gr)]] == [int(x) for x in gr], (n, a.ovh)
    assert (1 + sum(map(int, ARBEITER["wa"][1]))) * 8 > 244


# ---------------------------------------------------------------------------------------------------------------- signals

def _sturm_gut(t):
    m = re.match(r"sek \d+\nloop 77 fehler 0 cur 0 status 0\nsig (\d+) (\d+) (\d+) (\d+) (\d+) longjmp (\d+) it 1\n$", t)
    assert m, t
    n2, n3, n10, n14, n15, nlj = map(int, m.groups())
    # 525 SIGINT, 175 SIGTERM with longjmp (more than the 128 entries of the side table); a handler cut off by longjmp
    # (only h14 can be) does not disturb the sums
    assert n2 == 525 and n3 == n2 and n10 == n3 and n15 == 175 and nlj == 175 and n14 >= 3, t


def _sturm(tmp_path, kern, bau, frei=True):
    return M._gast(tmp_path, kern, bau, ["sturm"], ["./sturm >/tmp/out 2>&1 || cat /dev/null"], ["out"],
                   frist=8_000_000_000, frei=frei)["out"]


@gast
def test_gast_sturm(tmp_path, bau):
    _need()
    t = _sturm(tmp_path, _neu(), bau)
    print(t)
    _sturm_gut(t)


@gast
def test_gast_sturm_gegenprobe(tmp_path, bau):
    """control: sigret does not map the saved overlay"""
    _need()
    t = _sturm(tmp_path, M._variante(tmp_path, "ovsig"), bau, frei=False)
    with pytest.raises(AssertionError):
        _sturm_gut(t)


# ------------------------------------------------------------------------------------------------------------ fork, exec

FORK = "kind 0\nvater 0 status 0\n"
EXEC = "y 0\nz 0\nw 0\nX 0\n"


def _fork(tmp_path, kern, bau, frei=True):
    return M._gast(tmp_path, kern, bau, ["fx", "fy"],
                   ["./fx F >/tmp/f 2>&1 || cat /dev/null", "./fx X >/tmp/x 2>&1 || cat /dev/null"], ["f", "x"], frei=frei)


@gast
def test_gast_fork(tmp_path, bau):
    _need()
    t = _fork(tmp_path, _neu(), bau)
    assert t["f"] == FORK and t["x"] == EXEC, t


@gast
def test_gast_fork_gegenprobe(tmp_path, bau):
    _need()
    t = _fork(tmp_path, M._variante(tmp_path, "ovfork"), bau, frei=False)
    assert t["f"] != FORK, t


# ------------------------------------------------------------------------------------------------------------------ swap

def _stand(t):
    """-> [(name, (free swap, images, overlaps, free clicks, loaded clicks, text copies), [(size, ccount, daddr)])]"""
    aus = []
    for teil in re.split(r"(?m)^stand ", t)[1:]:
        z = re.search(r"(?m)^bilanz swap (\d+) (\d+) (\d+) core (\d+) (\d+) text (\d+)", teil)
        if not z:
            break
        texte = [(int(s, 16), int(c), int(d)) for s, c, d in
                 re.findall(r"(?m)^text size (\w+) count \d+ ccount (\d+) flag \w+ daddr (\d+)", teil)]
        aus.append((teil.split()[0], tuple(map(int, z.groups())), texte))
    return aus


def _bilanz(st, sw):
    kern = st[0][1][3] + st[0][1][4]
    for name, (fr, bild, ueber, frei, geladen, text), _ in st:
        assert fr + bild + text == sw and ueber == 0 and frei + geladen == kern, (name, st)
    # at the end no text and no text copy is left; a shell may still be swapped out (its image is in the sum)
    assert st[-1][1][5] == 0 and st[-1][2] == [], st


# the controller is sized for the whole memory of a 1 MB board: the disk cache (plan 71 C5) is switched off for good and its
# pages (they end where the free memory of the kernel ends) go back into coremap, as in test_plus_em1024.py
KCFREI_C = r"""/* give the pages of the disk cache back */
long lseek();
struct map { unsigned s, a; } cm[200];
int fk;

kr(a, b, n)
unsigned a;
char *b;
{
	lseek(fk, (long)a, 0);
	read(fk, b, n);
}

main()
{
	register i;
	unsigned w, tab, cmap, kc, k[4];

	fk = open("/dev/kmem", 2);
	kr(0x23C, (char *)&w, 2);
	kr(w + 2 + 22 * 2, (char *)&tab, 2);
	kr(tab + 10 * 2, (char *)&cmap, 2);
	kr(tab + 14 * 2, (char *)&kc, 2);
	kr(kc, (char *)k, 8);		/* on, pages, sets, data */
	if (k[1] == 0)
		exit(0);
	w = k[3];
	tab = k[1] * 16;
	k[1] = k[2] = 0;
	lseek(fk, (long)(kc + 2), 0);
	write(fk, (char *)&k[1], 4);
	for (i = 0; i < 198; i++) {
		kr(cmap + i * 4, (char *)&cm[i], 4);
		if (cm[i].s == 0)
			break;
	}
	if (i && cm[i - 1].a + cm[i - 1].s == w)
		cm[--i].s += tab;
	else {
		cm[i].a = w;
		cm[i].s = tab;
	}
	cm[++i].s = 0;
	cm[i].a = 0;
	lseek(fk, (long)cmap, 0);
	write(fk, (char *)cm, (i + 1) * 4);
	exit(0);
}
"""


def _swap(tmp_path, kern, bau):
    """-> (output, console log) of the controller on the hard disk (swap area of 2048 blocks)"""
    hdrun = _werkzeug()
    namen = ["ctl", "wa", "wb"]
    aus = {}
    try:
        dateien = {"b/" + n: bau[n] for n in namen}
        dateien["b/kcf.c"] = KCFREI_C
        erg = hdrun.lauf(str(tmp_path / "hd"), dateien, ["cd /b && cc -o kcf kcf.c && ./kcf && ./ctl >/tmp/out 2>&1"], ["out"],
                         kernel=kern, ausfuehrbar=["b/" + n for n in namen], em="em1024+mapper", frist=40_000_000_000,
                         ausgabe=aus)
    finally:
        bild = tmp_path / "hd" / "platte.img.gz"
        if bild.is_file():
            bild.unlink()
    with open(aus["log"], errors="replace") as f:
        log = f.read()
    return (erg["out"] or b"").decode("latin-1"), log


def _swap_gut(t, log):
    assert "panic" not in log and "killed" not in log, (t, log[-3000:])
    z = dict(x.split(" ", 1) for x in t.split("\n") if re.match(r"(a|b|av|bf|af|bv) \S+$", x))
    assert z["a"] == z["av"] == "r" * 8 and z["b"] == z["bv"] == "r" * 11, t
    # with memory and swap full a fork may fail cleanly (k = ENOMEM), but some have to come through
    for name, n in (("af", 8), ("bf", 11)):
        assert len(z[name]) == n and set(z[name]) <= set("rk") and "r" in z[name], t
    assert "kinder 19 gut 19 rest 0" in t and t.rstrip().endswith("fertig"), t
    st = _stand(t)
    assert [n for n, _, _ in st] == ["leer", "a", "b", "av", "bf", "af", "bv", "ende"], t
    _bilanz(st, 2048)
    # the big text (41 pages = 290H clicks) has left the core and come back; the other one got a swap copy too
    orte = [(c, d) for _, _, texte in st for g, c, d in texte if g == 0x290]
    assert any(c == 0 and d for c, d in orte) and any(c for c, d in orte), t
    assert any(d for _, _, texte in st for g, c, d in texte if g == 0xC0), t
    assert max(b for _, (_, b, _, _, _, _), _ in st) > 500, t          # images were out as well


@gast
def test_gast_swap(tmp_path, bau):
    _need()
    t, log = _swap(tmp_path, _neu(), bau)
    print(t)
    _swap_gut(t, log)


@gast
@pytest.mark.parametrize("var", ["txtswl", "swapseg"])
def test_gast_swap_gegenprobe(tmp_path, bau, var):
    """controls: the swap copy of a dropped text stays allocated; swap() sends segment n to n & 3"""
    _need()
    hdrun = _werkzeug()
    try:
        t, log = _swap(tmp_path, M._variante(tmp_path, var), bau)
    except hdrun.HdRunError as e:
        print(str(e)[-1500:])
        return
    print(t)
    with pytest.raises(AssertionError):
        _swap_gut(t, log)


def _gross(tmp_path, kern, bau, zweit):
    namen = ["gc", "wa", "wc"]
    # the second big program is a copy that gc makes (another file, another text): both do not fit on the source disk,
    # and the guest has no cp
    befehl = "./gc %s>/tmp/out 2>&1" % ("x " if zweit else "")
    quellen = {n: bau[n] for n in namen}
    quellen["kcf.c"] = KCFREI_C                  # sized for the whole memory, as the swap controller above
    erg, aus, log = M._lauf(tmp_path, kern, ["cc -o /tmp/kcf kcf.c >/tmp/kcf.log 2>&1 && /tmp/kcf", befehl], ["out"],
                            quellen=quellen, ausfuehrbar=namen, frist=30_000_000_000)
    return (erg.get("out") or b"").decode("latin-1"), aus, log


def _gross_gut(t, aus, log):
    assert not aus["haenger"] and "panic" not in log, (aus["haenger"], t, log[-3000:])
    assert "killed" not in log, (t, log[-3000:])
    assert "big r\n" in t and "c %s\n" % ("r" * 13) in t and "cv %s\n" % ("r" * 13) in t, t
    assert re.search(r"(?m)^mehr [ng]\nbigv r$", t), t
    assert "kinder 14 gut 14 rest 0" in t and t.rstrip().endswith("fertig"), t
    st = _stand(t)
    _bilanz(st, 244)
    # the big text never left, its process stayed; others were swapped
    assert all(c == 1 and not d for n, _, texte in st[1:-1] for s, c, d in texte if s == 0x290), t
    assert max(b for _, (_, b, _, _, _, _), _ in st) > 0, t


@gast
def test_gast_gross(tmp_path, bau):
    _need()
    t, aus, log = _gross(tmp_path, _neu(), bau, False)
    print(t)
    _gross_gut(t, aus, log)


@gast
def test_gast_gross_gegenprobe(tmp_path, bau):
    """control: the kernel before this package (sched() picks the process whose text cannot leave again and again)"""
    _need()
    k = os.environ.get("K1520_M4C_VORHER") or str(GEBAUT / "mutos_1216.plus-m4e-em1024")
    if not os.path.isfile(k):
        pytest.skip("kernel %s missing" % k)
    t, aus, log = _gross(tmp_path, k, bau, False)
    print(t, re.findall(r"out of swap space.*", log))
    with pytest.raises(AssertionError):
        _gross_gut(t, aus, log)


@gast
def test_gast_gross_exec(tmp_path, bau):
    """a second program of this size with the memory full: it runs, somebody is killed or exec fails cleanly with ENOMEM
    (12; its text needs a swap copy and the swap area is too full); the system goes on"""
    _need()
    t, aus, log = _gross(tmp_path, _neu(), bau, True)
    print(t, re.findall(r"out of swap space.*", log))
    assert not aus["haenger"] and "panic" not in log, (aus["haenger"], t, log[-3000:])
    assert re.search(r"(?m)^(zweit [r\-mk]|exec 12\nzweit X)$", t) and t.rstrip().endswith("fertig"), (t, log[-3000:])
    if "zweit X" in t:          # only the refused child ends with a status
        assert "status 900\nkinder 15 gut 14 rest 1\n" in t, t
    assert re.search(r"(?m)^cv2 r+$", t), t
    _bilanz(_stand(t), 244)


# ------------------------------------------------------------------------------------------------------------------ ptrace

PTRACE = ["halt 5", "leer 5", "halt 2", "w0 8450", "w1 202", "neu 299", "errno 0", "halt 5", "pc 4098", "z 299", "halt 5",
          "halt 5", "s1 4", "w1 299", "halt 5", "s2 6", "r0 2", "nun 303", "halt 5", "s3 8", "alt 2", "jetzt 303",
          "ende 1280", "core 139", "gross 1", "fertig"]


def _ptrace(tmp_path, kern, bau, frei=True):
    return M._gast(tmp_path, kern, bau, ["pt"], ["./pt >/tmp/out 2>&1 || cat /dev/null"], ["out"], frei=frei)["out"]


# Single step (request 9) does not get anywhere on this hardware: the kernel arms the NVI counter of the EM card (A53, load
# value 11, measured on the device) and makes four stack accesses before the iret, so NVI is taken before the first
# instruction of the user.  Not a matter of overlays or of this kernel: `:s` of the original adb stays at its breakpoint
# (tests/laufprobe/adb/soll.txt).  The values that depend on a step are checked by test_gast_ptrace_schritt (xfail).
SCHRITT = ("s1", "s2", "s3", "r0", "nun")


def _ohne_schritt(zeilen):
    return [z for z in zeilen if z.split(" ")[0] not in SCHRITT]


@pytest.fixture(scope="module")
def ptlauf(tmp_path_factory, bau):
    """one run of pt on the kernel under test for both tests of ptrace -> its output lines"""
    _need()
    return _ptrace(tmp_path_factory.mktemp("m4cpt"), _neu(), bau).split("\n")[:-1]


@gast
def test_gast_ptrace(ptlauf):
    """all but the progress of the single steps; every step still has to stop with SIGTRC (halt 5)"""
    assert _ohne_schritt(ptlauf) == _ohne_schritt(PTRACE), ptlauf


@gast
@pytest.mark.xfail(strict=True, reason="single step: NVI of the EM card comes before the user instruction (load value 11)")
def test_gast_ptrace_schritt(ptlauf):
    assert ptlauf == PTRACE, ptlauf


@gast
def test_gast_ptrace_gegenprobe(tmp_path, bau):
    """control: ptrace reads and writes through overlay 1, whatever is mapped"""
    _need()
    t = _ptrace(tmp_path, M._variante(tmp_path, "ovtxc"), bau, frei=False)
    print(t)
    assert _ohne_schritt(t.split("\n")[:-1]) != _ohne_schritt(PTRACE), t


# ------------------------------------------------------------------------------------------------------------------- core

@pytest.fixture(scope="module")
def adbbau(tmp_path_factory):
    """adb of the plus sources, built in the guest (as test_plus_aout.py does)"""
    wurzel = os.environ.get("M4C_ARBEIT") or str(tmp_path_factory.mktemp("m4cadb"))
    ziel = os.path.join(wurzel, "fertig", "adb")
    if not os.path.isfile(ziel):
        hdrun = _werkzeug()
        dateien = {}
        for p in sorted(pfade.pfad("userspace", "adb", system="plus").iterdir()):
            if p.suffix in (".c", ".h"):
                dateien["b/adb/" + p.name] = p.read_bytes()
        for h in ("types.h", "param.h", "dir.h", "reg.h", "user.h"):
            dateien["b/adb/" + h] = _quelle("kernel", "h", h)
        dateien["b/adb/setjmp.h"] = (V7INC / "setjmp.h").read_bytes()
        erg = hdrun.lauf(os.path.join(wurzel, "bauadb"), dateien,
                         ["cd /b/adb && cc -O -s -I. -o /tmp/adb *.c >/tmp/adb.log 2>&1"], ["adb", "adb.log"],
                         frist=40_000_000_000)
        os.remove(os.path.join(wurzel, "bauadb", "platte.img.gz"))
        assert erg["adb"] is not None, (erg["adb.log"] or b"").decode("latin-1")[-3000:]
        os.makedirs(os.path.dirname(ziel), exist_ok=True)
        with open(ziel, "wb") as f:
            f.write(erg["adb"])
    with open(ziel, "rb") as f:
        return f.read()


@gast
def test_gast_core(tmp_path, bau, adbbau):
    """the core file of a process that faults in overlay 3 exists and adb reads its data and registers"""
    _need()
    erg, aus, log = M._lauf(tmp_path, _neu(), ["./pt >/tmp/out 2>&1 || cat /dev/null",
                                               "./adb pt core <cmds >/tmp/adb 2>&1 || cat /dev/null"], ["out", "adb"],
                            quellen={"pt": bau["pt"], "adb": adbbau, "cmds": "$r\nmarke/d\n$c\n$q\n"},
                            ausfuehrbar=["pt", "adb"], frist=3_000_000_000)
    t = {n: (erg.get(n) or b"").decode("latin-1") for n in ("out", "adb")}
    print(t["adb"])
    assert not aus["haenger"] and "panic" not in log, (aus["haenger"], t, log[-3000:])
    assert "core 139\ngross 1\n" in t["out"], t
    assert "overlaid program" in t["adb"] and "bad core" not in t["adb"], t["adb"]
    assert re.search(r"(?m)^_marke:\s+4711\b", t["adb"]), t["adb"]
    # registers at the fault: the address 1006H called in overlay 3 and the pointer A000H loaded there
    assert re.search(r"(?m)^r1\s+#1006$", t["adb"]) and re.search(r"(?m)^r2\s+#a000$", t["adb"]), t["adb"]
