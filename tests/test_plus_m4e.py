"""Plan 68 M4e: the fast path of sc #80H in the EM1024 kernel (_ovfast, mapinit.s; table ovtab, ureg.c).

  guest   one build run (on the build kernel): two overlay programs from the same C root (no stdio, one page),
          ov15: 15 overlays of one page; ovm: overlays of 6, 1, 3 and 2 pages.  Every page of an overlay starts with
          `ld r2,#<overlay*16+page> ; ret`, so the root can see what is mapped by calling it (no prefix, no runtime).
          test_gast_register     r0 = old number; r1..r14, SP and the flags C Z S P/V D H unchanged; all 16 x 16 switches
          test_gast_seiten       all pairs of overlays of different sizes: the pages of the new one are there, every page
                                 behind it is gone (SIGSEG)
          test_gast_schleife     a program that does nothing but switching gets alarm() and kill() in time, two of them
                                 share the processor
          test_gast_prozesse     two processes with different overlays wake each other through pipes and check the pages
                                 afterwards without switching again; control --var ovproto (the fast path does not write
                                 the words of the u page, mresume then loads old ones)
          test_gast_zeit         one switch with a 6 page overlay, and the m4b timing; limits that the C path misses
Kernel: $K1520_M4E_KERNEL, else mutos-plus/disks/gebaut/mutos_1216.plus-m4e-em1024.  $M4E_ARBEIT keeps the programs,
$M4B_ARBEIT those of test_plus_m4b.py (test_gast_zeit_m4b).
"""
import os
import re
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_e810 import _werkzeug  # noqa: E402
import test_plus_m4b as M  # noqa: E402
import test_plus_overlay_ld as OV  # noqa: E402

m4b_bau = M.bau                     # fixture: the programs of test_plus_m4b.py
gast = pytest.mark.gast
GEBAUT = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut"

OVHL_S = r"""! ovhl.s: assembler part of test_plus_m4e.py (root) !
ovhl_ module
$NONSEGMENTED
constant
	G	:= global
	PR	:= procedure
	E	:= entry
	WV	:= wval
! rawsw(n): sc #80H -> the old number !
G	_rawsw	PR
E
_rawsw:
	ld	r0,%0002(r15)
	sc	#%80
	ld	r2,r0
	ret
end _rawsw
! hier(j): call page j behind the root (the root is one page) -> overlay * 16 + j of what is mapped there !
G	_hier	PR
E
_hier:
	ld	r1,%0002(r15)
	sll	r1,#12
	add	r1,#%1000
	call	@r1
	ret
end _hier
! regs(n, flags, pat, res): sc #80H with r1..r14 = pat[] and the given flag byte.  Nothing but the stack (MUTOS as and !
! ld fail on external data).  res[0] r0 behind the call, res[1..14] r1..r14, res[15] SP behind, res[16] SP before, !
! res[17] flags behind !
G	_regs	PR
E
_regs:
	dec	r15,#14
	ldm	@r15,r8,#7
	sub	r15,#%001E		! copy of pat[] (28 bytes) and one word for SP !
	ld	r2,%0032(r15)
	ld	r3,r15
	ld	r4,#14
	ldir	@r3,@r2,r4
	ld	%001C(r15),r15
	ld	r0,%002E(r15)
	ld	r1,%0030(r15)
	WV	%8C99		! ldctlb flags,rl1 !
	ldm	r1,@r15,#14
	sc	#%80
	push	@r15,r0		! push and ldm leave the flags alone !
	WV	%8C81		! ldctlb rl0,flags !
	push	@r15,r0
	sub	r15,#%001E
	ldm	@r15,r1,#14
	ld	r2,%0056(r15)
	inc	r2,#2
	ld	r3,r15
	ld	r4,#14
	ldir	@r2,@r3,r4
	ld	r4,r15
	add	r4,#%0022
	ld	@r2,r4
	ld	r4,%003E(r15)
	ld	%0002(r2),r4
	ld	r4,%001E(r15)
	ld	%0004(r2),r4
	ld	r4,%0020(r15)
	ld	r2,%0056(r15)
	ld	@r2,r4
	add	r15,#%0040
	ldm	r8,@r15,#7
	inc	r15,#14
	ret
end _regs
end ovhl_
"""

ROOT_C = r"""
int pat[14], res[18];
int fehler, got;
int groesse[16];		/* pages of each overlay, 0 = none */

aus(s)
char *s;
{
	register char *p;

	for (p = s; *p; p++)
		;
	write(1, s, p - s);
}

zahl(n)
long n;
{
	char b[14];
	register i;

	i = 13;
	b[i] = 0;
	if (n < 0) {
		aus("-");
		n = -n;
	}
	do {
		b[--i] = '0' + (int)(n % 10);
		n /= 10;
	} while (n);
	aus(b + i);
}

meld(s, n)
char *s;
long n;
{

	aus(s);
	aus(" ");
	zahl(n);
	aus("\n");
}

/* register and flag preservation: from every overlay into every overlay */
static int fl[] = { 0xFC, 0x00, 0xA8, 0x54 };

regtest()
{
	register i, vor, n;
	int f, k, n2;
	static int cnt;

	for (vor = 0; vor < 16; vor++)
		for (n = 0; n < 16; n++) {
			rawsw(vor);
			for (i = 0; i < 14; i++)
				pat[i] = 0x1111 * (i + 1) ^ (vor << 4) ^ n;
			f = fl[(vor + n) & 3];
			regs(n, f, pat, res);
			k = 0;
			if (res[0] != vor)
				k = 1;
			for (i = 0; i < 14; i++)
				if (res[i + 1] != pat[i])
					k = 2;
			if (res[15] != res[16])
				k = 3;
			if ((res[17] & 0xFC) != f)
				k = 4;
			if (n && hier(0) != (n << 4))
				k = 5;
			n2 = rawsw(0);
			if (n2 != n)
				k = 6;
			if (k && fehler++ < 8) {
				meld("vor", (long)vor);
				meld("n", (long)n);
				meld("art", (long)k);
			}
			cnt++;
		}
	meld("wechsel", (long)cnt);
	meld("fehler", (long)fehler);
}

weg()
{
	_exit(3);
}

/* page j is not mapped: the call ends the child with the handler */
fehlt(j)
{
	int pid, st;

	if ((pid = fork()) == 0) {
		signal(11, weg);
		hier(j);
		_exit(4);
	}
	while (wait(&st) != pid)
		;
	return(st == (3 << 8));
}

seiten(k)
{
	register j, n;

	n = 0;
	for (j = 0; j < groesse[k]; j++)
		if (hier(j) != (k << 4) + j)
			n++;
	return(n);
}

seitest()
{
	register a, b, j;
	int cnt;

	cnt = 0;
	for (a = 0; a < 5; a++)
		for (b = 0; b < 5; b++) {
			rawsw(a);
			if (rawsw(b) != a)
				fehler++;
			fehler += seiten(b);
			for (j = groesse[b]; j < 7; j++) {
				if (fehlt(j) == 0) {
					fehler++;
					meld("da", (long)(a * 100 + b * 10 + j));
				}
				cnt++;
			}
		}
	meld("proben", (long)cnt);
	meld("fehler", (long)fehler);
}

ende()
{
	got = 1;
}

kil()
{
	aus("kill kam\n");
	_exit(7);
}

dreh(l)
long *l;
{

	while (got == 0) {
		rawsw(1);
		rawsw(2);
		++*l;
	}
}

schleife()
{
	long n, t0, t;
	int pid, st, i;
	long z;

	n = 0;
	signal(14, ende);
	time(&t0);
	alarm(3);
	dreh(&n);
	time(&t);
	meld("alarm", t - t0);
	meld("lief", (long)(n > 1000));

	if ((pid = fork()) == 0) {
		signal(2, kil);
		got = 0;
		n = 0;
		dreh(&n);
		_exit(0);
	}
	time(&t0);
	sleep(2);
	kill(pid, 2);
	while (wait(&st) != pid)
		;
	time(&t);
	meld("status", (long)st);
	meld("kill", t - t0);

	time(&t0);
	for (i = 0; i < 2; i++)
		if (fork() == 0) {
			got = 0;
			n = 0;
			signal(14, ende);
			alarm(6);
			dreh(&n);
			meld("kind", n);
			_exit(0);
		}
	sleep(2);
	time(&t);
	meld("vater", t - t0);
	while (wait(&st) != -1)
		;
}

/* two processes, overlays a/b and c/d, take turns; the pages are checked behind the sleep without another switch */
runde(a, b, lese, schreib, n)
{
	register i, k;
	int nf;
	char c;

	nf = 0;
	c = 'x';
	for (i = 0; i < n; i++) {
		k = (i & 1) ? a : b;
		rawsw(k);
		if (write(schreib, &c, 1) != 1 || read(lese, &c, 1) != 1)
			return(-1);
		nf += seiten(k);
	}
	return(nf);
}

wechseln()
{
	int hin[2], her[2], pid, st, k;

	pipe(hin);
	pipe(her);
	if ((pid = fork()) == 0) {
		close(hin[1]);
		close(her[0]);
		k = runde(3, 4, hin[0], her[1], 60);
		meld("kind", (long)k);
		_exit(k != 0);
	}
	close(hin[0]);
	close(her[1]);
	k = runde(1, 2, her[0], hin[1], 60);
	meld("vater", (long)k);
	close(hin[1]);
	while (wait(&st) != pid)
		;
	meld("status", (long)st);
}

#define N 30000

struct tbuf { long ut, st, cu, cs; };

long
jetzt()
{
	struct tbuf t;

	times(&t);
	return(t.ut + t.st);
}

leer(x)
{
	return(x);
}

zeit()
{
	register unsigned i;
	long a, b, c;

	a = jetzt();
	for (i = 0; i < N / 2; i++) {	/* overlay 1 has 6 pages */
		rawsw(1);
		rawsw(2);
	}
	b = jetzt();
	for (i = 0; i < N / 2; i++) {
		leer(1);
		leer(2);
	}
	c = jetzt();
	meld("sc", b - a);
	meld("call", c - b);
}

main(argc, argv)
char **argv;
{
	register i;

	for (i = 1; argv[2][i - 1]; i++)
		groesse[i] = argv[2][i - 1] - '0';
	switch (argv[1][0]) {
	case 'r':
		regtest();
		break;
	case 's':
		seitest();
		break;
	case 'a':
		schleife();
		break;
	case 'p':
		wechseln();
		break;
	case 'z':
		zeit();
		break;
	}
	aus("ende\n");
	_exit(0);
}
"""

GROESSEN = {"ov15": [1] * 15, "ovm": [6, 1, 3, 2]}
PROGRAMME = list(GROESSEN)


def ov_s(k, seiten):
    """overlay k: `seiten` pages, each starts with `ld r2,#k*16+page ; ret`"""
    t = "ov_ module\n$NONSEGMENTED\nconstant\n\tG\t:= global\n\tPR\t:= procedure\n\tE\t:= entry\nG\t_v%d\tPR\nE\n_v%d:\n" % (k, k)
    for j in range(seiten):
        t += "ld\tr2,#%d\nret\n" % (k * 16 + j)
        if j + 1 < seiten:
            t += "nop\n" * 2045
    return t + "end _v%d\nend ov_\n" % k


@pytest.fixture(scope="module")
def bau(tmp_path_factory):
    wurzel = os.environ.get("M4E_ARBEIT") or str(tmp_path_factory.mktemp("m4e"))
    fertig = os.path.join(wurzel, "fertig")
    if not all(os.path.isfile(os.path.join(fertig, n)) for n in PROGRAMME):
        hdrun = _werkzeug()
        dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes(),
                   "b/ovl.s": pfade.pfad("userspace", "ovl", "ovl.s", system="plus").read_bytes(),
                   "b/ovhl.s": OVHL_S, "b/root.c": ROOT_C}
        b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1", "cc -O -c root.c >/tmp/cc.log 2>&1",
             "as -u -o ovl.o ovl.s >/tmp/ovl.log 2>&1", "as -u -o ovhl.o ovhl.s >/tmp/ovhl.log 2>&1"]
        for name, gr in GROESSEN.items():
            objs = []
            for k, n in enumerate(gr, 1):
                q = "%s_%d" % (name, k)
                dateien["b/%s.s" % q] = ov_s(k, n)
                b.append("as -u -o %s.o %s.s >>/tmp/ovl.log 2>&1" % (q, q))
                objs.append("-Z %s.o" % q)
            b.append("/tmp/ldn -u _etext %s -i -o /tmp/%s root.o ovhl.o %s -Y ovl.o -lc" % (OV.LINK, name, " ".join(objs)))
        erg = hdrun.lauf(os.path.join(wurzel, "bau"), dateien, b, PROGRAMME, frist=20_000_000_000)
        os.remove(os.path.join(wurzel, "bau", "platte.img.gz"))
        assert all(erg[n] is not None for n in PROGRAMME), erg
        os.makedirs(fertig, exist_ok=True)
        for n in PROGRAMME:
            with open(os.path.join(fertig, n), "wb") as f:
                f.write(erg[n])
    aus = {}
    for n in PROGRAMME:
        with open(os.path.join(fertig, n), "rb") as f:
            aus[n] = f.read()
    return aus


def _neu():
    k = os.environ.get("K1520_M4E_KERNEL") or str(GEBAUT / "mutos_1216.plus-m4e-em1024")
    if not os.path.isfile(k):
        pytest.skip("kernel %s missing" % k)
    return k


def _lauf(tmp_path, kern, bau, name, art, frei=True, frist=3_000_000_000):
    befehl = "./%s %s %s >/tmp/out 2>&1 || cat /dev/null" % (name, art, "".join(str(n) for n in GROESSEN[name]))
    return M._gast(tmp_path, kern, bau, [name], [befehl], ["out"], frist=frist, frei=frei)["out"]


def _werte(t):
    return {z.split()[0]: int(z.split()[1]) for z in t.split("\n") if re.match(r"\w+ -?\d+$", z)}


def test_quellen():
    OVHL_S.encode("ascii")
    ROOT_C.encode("ascii")


@gast
def test_dateien(bau):
    """the root is one page (hier() relies on it) and every overlay has the intended pages"""
    for n, gr in GROESSEN.items():
        a = OV.Aus(bau[n])
        assert a.magic == OV.E831 and 0 < a.tsize <= 4096, (n, a.tsize)
        assert [(x + 4095) // 4096 for x in a.ovh[1:1 + len(gr)]] == gr, (n, a.ovh)


@gast
def test_gast_register(tmp_path, bau):
    _need()
    t = _lauf(tmp_path, _neu(), bau, "ov15", "r")
    assert t == "wechsel 256\nfehler 0\nende\n", t


@gast
def test_gast_seiten(tmp_path, bau):
    _need()
    t = _lauf(tmp_path, _neu(), bau, "ovm", "s")
    # for every old overlay the pages behind the new one: 7 - its size, sizes 0 6 1 3 2
    assert t == "proben %d\nfehler 0\nende\n" % (5 * sum(7 - n for n in [0] + GROESSEN["ovm"])), t


@gast
def test_gast_schleife(tmp_path, bau):
    _need()
    t = _lauf(tmp_path, _neu(), bau, "ovm", "a")
    w = _werte(t)
    assert t.endswith("ende\n") and "kill kam\n" in t, t
    assert 2 <= w["alarm"] <= 5 and w["lief"] == 1, t
    assert w["status"] == 7 << 8 and 2 <= w["kill"] <= 6, t
    assert 2 <= w["vater"] <= 5, t
    kinder = [int(z.split()[1]) for z in t.split("\n") if z.startswith("kind ")]
    assert len(kinder) == 2 and min(kinder) > 1000 and max(kinder) < 3 * min(kinder), t


PROZESSE = ["kind 0", "status 0", "vater 0"]


@gast
def test_gast_prozesse(tmp_path, bau):
    _need()
    t = _lauf(tmp_path, _neu(), bau, "ovm", "p")
    assert sorted(t.split("\n")[:-2]) == PROZESSE and t.endswith("ende\n"), t


@gast
def test_gast_prozesse_gegenprobe(tmp_path, bau):
    _need()
    t = _lauf(tmp_path, M._variante(tmp_path, "ovproto"), bau, "ovm", "p", frei=False)
    assert sorted(t.split("\n")[:-2]) != PROZESSE, t


@gast
def test_gast_zeit(tmp_path, bau):
    _need()
    t = _lauf(tmp_path, _neu(), bau, "ovm", "z")
    w = _werte(t)
    us = (w["sc"] - w["call"]) * 1e6 / 50 / 30000
    print("sc #80H (overlays of 6 and 1 pages) %.0f us" % us)
    assert 0 < us < 800, t          # the C path of M4b needs 3 700 us


@gast
def test_gast_zeit_m4b(tmp_path, m4b_bau):
    """the timing of test_plus_m4b.py with limits that its C path misses (3.7 ms per switch, 7.6 ms per overlay call)"""
    _need()
    t = M._gast(tmp_path, _neu(), m4b_bau, ["ovk"], ["./ovk z >/tmp/out 2>&1"])["out"]
    m = re.match(r"sc (\d+)\ncall (\d+)\noverlay (\d+)\nroot (\d+) n (\d+)\nende\n", t)
    assert m, t
    sc, call, ovl, root, n = map(int, m.groups())
    us = 1e6 / 50 / n
    sw, ruf = (sc - call) * us, (ovl - root) * us
    print("sc #80H %.0f us, call into an overlay and back %.0f us more than a call in the root" % (sw, ruf))
    assert 0 < sw < 800 and 0 < ruf < 3000, t
