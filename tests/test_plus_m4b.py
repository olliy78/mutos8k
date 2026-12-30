"""Plan 68 M4b: the EM1024 kernel loads overlay programs E831 and switches overlays (sc #80H, signals, fork, shared text).

  guest   one build run (on the build kernel, hard disk): ld of mutos-plus (`ldn`), the runtime ovl.o, the programs of
          tests/data/overlay (also with more than 64 KB text) and the program `ovk` of this file; then runs on the kernel
          under test (floppies, em1024+mapper):
          test_gast_klein         the programs of the host test (calls root <-> overlay, function pointers, setjmp/longjmp,
                                  signals, fork) print the same as the same objects linked without -Z (E811); one with
                                  more than 64 KB text
          test_gast_nummern       sc #80H: old number returned; 16, -1, 257 and absent overlays are SIGSEG, nothing
                                  switched; a program without overlays; a forged signal frame; control --var ovnochk
          test_gast_signal        a handler that maps another overlay (also nested): sigret brings back the number of each
                                  level; control --var ovsig
          test_gast_prozesse      fork in an overlay, two execs of one program waiting in different overlays on one shared
                                  text; control --var ovfork
          test_gast_kopf          broken E831 headers are refused, the calling overlay program goes on, nothing is lost
          test_gast_zeit          time of a switch (printed; only a loose limit against a runaway, the C path is slow)
Kernel: $K1520_M4B_KERNEL, else mutos-plus/disks/gebaut/mutos_1216.plus-m4b-em1024; controls are built in the guest (or
taken from $K1520_PLUS_EM1024DIR/<variant>).  $M4B_ARBEIT keeps the built programs.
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
from kernbau import uebersetzen  # noqa: E402
from test_plus_e810 import _werkzeug  # noqa: E402
from test_plus_em1024 import _kern, _lauf  # noqa: E402
from test_plus_m3 import TEXT_C  # noqa: E402
import test_plus_overlay_ld as OV  # noqa: E402

gast = pytest.mark.gast
GEBAUT = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut"

# sm: the text table and the sum of all managed memory
SM_C = TEXT_C + r"""
main()
{
	topen();
	printf("summe %d\n", summe());
	tzeig();
}
"""

OVKR_S = r"""! ovkr.s: assembler part of test_plus_m4b.py !
ovkr_ module
$NONSEGMENTED
constant
	G	:= global
	PR	:= procedure
	E	:= entry
! rawsw(n): sc #80H without the runtime -> the old number (or n, when refused) !
G	_rawsw	PR
E
_rawsw:
	ld	r0,%0002(r15)
	sc	#%80
	ld	r2,r0
	ret
end _rawsw
! forged(word): sc #0 with a signal frame built by hand (first word as given) -> 1 if the process goes on !
G	_forged	PR
E
_forged:
	ld	r1,%0002(r15)
	sub	r15,#%0008
	ld	@r15,r1
	clr	%0002(r15)
	clr	%0004(r15)
	clr	%0006(r15)
	sc	#%00
	add	r15,#%0008
	ld	r2,#1
	ret
end _forged
end ovkr_
"""

OVK0_C = r"""
#include <stdio.h>
extern int errno;
int nsegv;
long o2flt(), o3flt();
int nums[] = { 16, -1, 4, 15, 257 };
long times();

segv()
{
	signal(11, segv);
	nsegv++;
}

h2()
{
	int r;

	signal(2, h2);
	r = rawsw(2);
	printf("h2 ein %d\n", r);
	kill(getpid(), 3);
	r = rawsw(2);
	printf("h2 nach %d\n", r);
}

h3()
{
	int r;

	signal(3, h3);
	r = rawsw(3);
	printf("h3 ein %d\n", r);
}

long
rflt(n)
{
	double a, b;
	register i;

	a = 1.5;
	b = 0.25;
	for (i = 0; i < n; i++) {
		a = a * 1.01 + b;
		b = b / 1.003 + 0.001;
	}
	return((long)(a * 100.0));
}

rfn(x)
{
	return(x);
}

nummern()
{
	register i;
	int vor, r, cur;

	signal(11, segv);
	vor = rawsw(2);
	printf("vor %d\n", vor);
	for (i = 0; i < 5; i++) {
		r = rawsw(nums[i]);
		cur = rawsw(2);
		printf("nr %d r %d cur %d segv %d\n", nums[i], r, cur, nsegv);
	}
	r = rawsw(vor);
	printf("zurueck %d\n", r);
}

gefaelscht()
{
	register i;
	int r, cur;
	static int w[] = { 4, 15, 0x19 };

	signal(11, segv);
	rawsw(1);
	for (i = 0; i < 3; i++) {
		r = forged(w[i]);
		cur = rawsw(1);
		printf("frame %d r %d cur %d segv %d\n", w[i], r, cur, nsegv);
	}
	rawsw(0);
}

main(argc, argv)
char **argv;
{
	long r, s;
	int x, c;

	c = argv[1][0];
	switch (c) {
	case 'n':
		nummern();
		break;
	case 'f':
		gefaelscht();
		break;
	case 'h':
		signal(2, h2);
		signal(3, h3);
		x = o1sig();
		c = rawsw(0);
		printf("o1sig %d danach %d\n", x, c);
		break;
	case 'p':
		r = rflt(100);
		printf("root %ld\n", r);
		r = o2flt(100);
		printf("ov2 %ld\n", r);
		r = o3flt(100);
		printf("ov3 %ld\n", r);
		break;
	case 'F':
		o1fork();
		break;
	case 'g':
		gleich(argv[0]);
		break;
	case 'w':
		x = atoi(argv[3]) == 2 ? o2warte(atoi(argv[2])) : o3warte(atoi(argv[2]));
		exit(x != 10007);
	case 'k':
		koepfe();
		break;
	case 'z':
		zeit();
		break;
	}
	printf("ende\n");
	exit(0);
}
"""

OVK1_C = r"""
#include <stdio.h>
o1v(x)
{
	return(x + 10000);
}

/* a signal whose handler maps other overlays: the code behind kill() runs in this overlay again */
o1sig()
{
	int x, r;

	x = 1000;
	kill(getpid(), 2);
	x += 111;
	r = rawsw(1);
	printf("cur %d\n", r);
	return(x);
}

o1fork()
{
	int pid, st, r;
	register i;
	long s;

	fflush(stdout);
	pid = fork();
	s = 0;
	for (i = 0; i < 6; i++) {
		r = o2sum(i);
		s += r;
		sleep(1);
		r = o3sum(i);
		s += r;
	}
	if (pid == 0) {
		printf("kind %ld\n", s);
		exit(0);
	}
	while (wait(&st) != pid)
		;
	printf("vater %ld status %d\n", s, st);
}
"""

OVK2_C = r"""
#include <stdio.h>
o2sum(i)
{
	int r;

	r = o3sum(i);
	return(r + 1000);
}

long
o2flt(n)
{
	double a, b;
	register i;

	a = 1.5;
	b = 0.25;
	for (i = 0; i < n; i++) {
		a = a * 1.01 + b;
		b = b / 1.003 + 0.001;
	}
	return((long)(a * 100.0));
}

o2warte(fd)
{
	char c;
	int r;

	write(1, "bereit 2\n", 9);
	read(fd, &c, 1);
	r = o1v(7);
	return(r);
}

o2v(x)
{
	return(x);
}
"""

OVK3_C = r"""
#include <stdio.h>
extern int errno;
int h[24];
char z[256];

o3sum(i)
{
	return(i + 100);
}

long
o3flt(n)
{
	double a, b;
	register i;

	a = 1.5;
	b = 0.25;
	for (i = 0; i < n; i++) {
		a = a * 1.01 + b;
		b = b / 1.003 + 0.001;
	}
	return((long)(a * 100.0));
}

o3warte(fd)
{
	char c;
	int r;

	write(1, "bereit 3\n", 9);
	read(fd, &c, 1);
	r = o1v(7);
	return(r);
}

/* two more copies of this program (exec) wait in different overlays */
gleich(prog)
char *prog;
{
	int go[2], rdy[2], st, k, gut;
	char a[8], b[8];

	pipe(go);
	fflush(stdout);
	sprintf(a, "%d", go[0]);
	for (k = 2; k < 4; k++)
		if (fork() == 0) {
			close(go[1]);
			sprintf(b, "%d", k);
			execl(prog, prog, "w", a, b, 0);
			exit(2);
		}
	sleep(5);
	if (fork() == 0) {
		execl("sm", "sm", 0);
		exit(2);
	}
	wait(&st);
	write(go[1], "xx", 2);
	gut = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
		else
			printf("status %x\n", st);
	printf("gut %d\n", gut);
}

/* head: magic text data bss - entry(7)=1; overlay header: longest, 15 lengths; then lang bytes of zeros */
fall(name, text, data, bss, max, ov, nov, lang)
char *name;
unsigned text, data, bss, max, ov, lang;
{
	int fd, st, r, s;
	register unsigned i;

	for (i = 0; i < 24; i++)
		h[i] = 0;
	h[0] = 0xE831;
	h[1] = text;
	h[2] = data;
	h[3] = bss;
	h[7] = 1;
	h[8] = max;
	for (i = 1; i <= nov; i++)
		h[8 + i] = ov;
	fd = creat("kp", 0755);
	write(fd, (char *)h, sizeof h);
	for (i = 0; i < lang; i += 256)
		write(fd, z, 256);
	close(fd);
	fflush(stdout);
	if (fork() == 0) {
		execl("kp", "kp", 0);
		r = errno;
		s = o1v(1);		/* the overlays of the caller are untouched */
		s = o2sum(s);
		printf("%s %d %d\n", name, r, s);
		exit(0);
	}
	while (wait(&st) == -1)
		;
	if (st)
		printf("%s status %x\n", name, st);
	unlink("core");
	unlink("kp");
}

koepfe()
{
	fall("krumm", 100, 0, 0, 4096, 4096, 1, 8192);
	fall("ovkrumm", 4096, 0, 0, 100, 100, 1, 8192);
	fall("maxfalsch", 4096, 0, 0, 8192, 4096, 1, 8192);
	fall("keine", 4096, 0, 0, 0, 0, 0, 4096);
	fall("zulang", 0x8000, 0, 0, 0x9000, 0x9000, 1, 512);
	fall("kurz", 4096, 0, 0, 4096, 4096, 2, 8192);
	fall("kurzd", 4096, 4096, 0, 4096, 4096, 1, 8192);
	fall("daten", 4096, 256, 0xFF00, 4096, 4096, 1, 8448);
	fall("gross", 4096, 0, 0xF000, 0xF000, 0xF000, 15, 512);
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

zeit()
{
	register unsigned i;
	long a, b, c, d, e;

	a = jetzt();
	for (i = 0; i < N; i++)		/* this code is in overlay 3: map it again */
		rawsw(3);
	b = jetzt();
	printf("sc %ld\n", b - a);
	fflush(stdout);
	for (i = 0; i < N; i++)
		rfn(0);
	c = jetzt();
	printf("call %ld\n", c - b);
	fflush(stdout);
	for (i = 0; i < N; i++)
		o1v(0);
	d = jetzt();
	printf("overlay %ld\n", d - c);
	fflush(stdout);
	for (i = 0; i < N; i++)
		rfn(0);
	e = jetzt();
	printf("root %ld n %u\n", e - d, N);
}
"""

PROGRAMME = ["t831", "t811", "big831", "ovk", "ovk11", "sm", "kcf"]
OVK = "ovk0.o ovkr.o -Z ovk1.o -Z ovk2.o -Z ovk3.o -Y ovl.o -lc"


@pytest.fixture(scope="module")
def bau(tmp_path_factory):
    wurzel = os.environ.get("M4B_ARBEIT") or str(tmp_path_factory.mktemp("m4b"))
    fertig = os.path.join(wurzel, "fertig")
    if not all(os.path.isfile(os.path.join(fertig, n)) for n in PROGRAMME):
        hdrun = _werkzeug()
        from test_plus_m4c import KCFREI_C      # here: test_plus_m4c imports this module
        dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes(),
                   "b/ovl.s": pfade.pfad("userspace", "ovl", "ovl.s", system="plus").read_bytes(),
                   "b/ovkr.s": OVKR_S, "b/sm.c": SM_C, "b/kcf.c": KCFREI_C, "b/pad.s": OV.pad_s(),
                   "b/ovk0.c": OVK0_C, "b/ovk1.c": OVK1_C, "b/ovk2.c": OVK2_C, "b/ovk3.c": OVK3_C}
        for p in sorted(OV.DATEN.iterdir()):
            if p.suffix in (".c", ".h") and p.name.startswith("ovt"):
                dateien["b/" + p.name] = p.read_bytes()
        ld = "/tmp/ldn -u _etext " + OV.LINK
        b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1",
             "cc -O -c ovt0.c ovta.c ovtb.c ovtc.c ovk0.c ovk1.c ovk2.c ovk3.c sm.c >/tmp/cc.log 2>&1",
             "as -u -o ovl.o ovl.s >/tmp/ovl.log 2>&1", "as -u -o ovkr.o ovkr.s >/tmp/ovkr.log 2>&1",
             "as -u -o pad.o pad.s >/tmp/pad.log 2>&1",
             "%s -i -o /tmp/t831 %s" % (ld, OV.T831), "%s -i -o /tmp/t811 %s -lc" % (ld, " ".join(OV.T)),
             "%s -i -o /tmp/big831 %s" % (ld, OV.BIG), "%s -i -o /tmp/ovk %s" % (ld, OVK),
             "%s -i -o /tmp/ovk11 ovk0.o ovkr.o ovk1.o ovk2.o ovk3.o -lc" % ld,
             "cc -s -o /tmp/sm sm.o >/tmp/sm.log 2>&1", "cc -s -o /tmp/kcf kcf.c >/tmp/kcf.log 2>&1"]
        erg = uebersetzen(os.path.join(wurzel, "bau"), dateien, b, PROGRAMME, frist=20_000_000_000)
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
    k = os.environ.get("K1520_M4B_KERNEL") or str(GEBAUT / "mutos_1216.plus-m4b-em1024")
    if not os.path.isfile(k):
        pytest.skip("kernel %s missing" % k)
    return k


def _variante(tmp_path, var):
    return os.path.join(_kern(tmp_path, var), "mutos_1216")


def _gast(tmp_path, kern, bau, programme, befehle, rueck=("out",), frist=3_000_000_000, frei=True):
    """run the commands (cwd /mnt) with the built programs on /mnt -> {name: text of /tmp/name}"""
    erg, aus, log = _lauf(tmp_path, kern, befehle, list(rueck), quellen={n: bau[n] for n in programme},
                          ausfuehrbar=list(programme), frist=frist)
    t = {n: (erg.get(n) or b"").decode("latin-1") for n in rueck}
    if frei:
        assert not aus["haenger"], (aus["haenger"], t, log[-3000:])
        assert "panic" not in log, (t, log[-3000:])
    return t


def test_quellen():
    for s in (OVKR_S, OVK0_C, OVK1_C, OVK2_C, OVK3_C, SM_C):
        s.encode("ascii")


@gast
def test_dateien(bau):
    """the files are overlay programs; big831 holds more than 64 KB of text"""
    for n in ("t831", "big831", "ovk"):
        assert OV.Aus(bau[n]).magic == OV.E831, n
    big = OV.Aus(bau["big831"])
    assert big.tsize + sum(big.ovh[1:]) > 0x10000
    assert OV.Aus(bau["ovk11"]).magic == OV.E811


@gast
def test_gast_klein(tmp_path, bau):
    _need()
    t = _gast(tmp_path, _neu(), bau, ["t831", "t811", "big831"],
              ["./t811 >/tmp/ref 2>&1", "./t831 >/tmp/out 2>&1", "./big831 >/tmp/big 2>&1"], ["ref", "out", "big"])
    assert t["ref"].startswith(OV.AUSGABE) and t["ref"].endswith("bad 0\n") and "noreach" not in t["ref"], t
    assert t["out"] == t["ref"] and t["big"] == t["ref"], t


def _nummern(z, segv_ab=0, cur=2):
    return "".join("nr %d r %d cur %d segv %d\n" % (n, n, cur, segv_ab + i + 1)
                   for i, n in enumerate((16, -1, 4, 15, 257)))


@gast
def test_gast_nummern(tmp_path, bau):
    _need()
    t = _gast(tmp_path, _neu(), bau, ["ovk", "ovk11"],
              ["./ovk n >/tmp/out 2>&1", "./ovk f >/tmp/frame 2>&1", "./ovk11 n >/tmp/e811 2>&1"], ["out", "frame", "e811"])
    assert t["out"] == "vor 0\n" + _nummern(t) + "zurueck 2\nende\n", t
    assert t["frame"] == "".join("frame %d r 1 cur 1 segv %d\n" % (w, i + 1) for i, w in enumerate((4, 15, 25))) + "ende\n", t
    # without overlays every sc #80H is refused, also with 0
    e = t["e811"].split("\n")
    assert e[0] == "vor 2" and e[6] == "zurueck 2" and e[7] == "ende", t
    assert [x.split()[3] for x in e[1:6]] == ["16", "-1", "4", "15", "257"], t
    assert [x.split()[5] for x in e[1:6]] == ["2"] * 5 and [int(x.split()[7]) for x in e[1:6]] == [3, 5, 7, 9, 11], t


@gast
def test_gast_nummern_gegenprobe(tmp_path, bau):
    _need()
    t = _gast(tmp_path, _variante(tmp_path, "ovnochk"), bau, ["ovk"], ["./ovk n >/tmp/out 2>&1 || cat /dev/null"], frei=False)
    assert t["out"] != "vor 0\n" + _nummern(t) + "zurueck 2\nende\n", t


SIGNAL = "h2 ein 1\nh3 ein 2\nh2 nach 2\ncur 1\no1sig 1111 danach 0\nende\n"


@gast
def test_gast_signal(tmp_path, bau):
    _need()
    t = _gast(tmp_path, _neu(), bau, ["ovk"], ["./ovk h >/tmp/out 2>&1", "./ovk p >/tmp/flt 2>&1"], ["out", "flt"])
    assert t["out"] == SIGNAL, t
    m = re.match(r"root (\d+)\nov2 (\d+)\nov3 (\d+)\nende\n", t["flt"])      # floating point emulation in overlays
    assert m and m.group(1) == m.group(2) == m.group(3) != "0", t


@gast
def test_gast_signal_gegenprobe(tmp_path, bau):
    _need()
    t = _gast(tmp_path, _variante(tmp_path, "ovsig"), bau, ["ovk"], ["./ovk h >/tmp/out 2>&1 || cat /dev/null"], frei=False)
    assert t["out"] != SIGNAL, t


FORK = "kind 7230\nvater 7230 status 0\nende\n"


def _prozesse(tmp_path, kern, bau, frei=True):
    return _gast(tmp_path, kern, bau, ["ovk", "sm"],
                 ["./ovk F >/tmp/out 2>&1 || cat /dev/null", "./ovk g >/tmp/gl 2>&1 || cat /dev/null", "./sm >/tmp/nach"],
                 ["out", "gl", "nach"], frei=frei)


@gast
def test_gast_prozesse(tmp_path, bau):
    _need()
    t = _prozesse(tmp_path, _neu(), bau)
    assert t["out"] == FORK, t
    g = t["gl"]
    assert "bereit 2\n" in g and "bereit 3\n" in g and g.endswith("gut 2\nende\n"), t
    m = re.search(r"texte (\d+)\n((?:text .*\n)*)", g)
    assert m and m.group(1) == "1" and re.search(r"text size \w+ count 3 ccount 3 ", m.group(2)), t   # one text, 3 users
    assert "texte 0\n" in t["nach"], t


@gast
def test_gast_prozesse_gegenprobe(tmp_path, bau):
    _need()
    t = _prozesse(tmp_path, _variante(tmp_path, "ovfork"), bau, frei=False)
    assert t["out"] != FORK or not t["gl"].endswith("gut 2\nende\n"), t


@gast
def test_gast_kopf(tmp_path, bau):
    _need()
    # plan 71 C7: `summe` counts coremap and the processes, not the disk cache, which grows between the two: switch it off
    t = _gast(tmp_path, _neu(), bau, ["ovk", "sm", "kcf"], ["./kcf", "./sm >/tmp/vor", "./ovk k >/tmp/out 2>&1", "./sm >/tmp/nach"],
              ["vor", "out", "nach"])
    soll = ["%s 8 11101" % n for n in ("krumm", "ovkrumm", "maxfalsch", "keine", "zulang", "kurz", "kurzd")]
    soll += ["daten 12 11101", "gross 12 11101", "ende"]
    assert t["out"].split("\n")[:len(soll)] == soll, t
    v, n = [re.match(r"summe (\d+)\ntexte (\d+)\n", t[x]) for x in ("vor", "nach")]
    assert v and n and v.group(1) == n.group(1), t


@gast
def test_gast_zeit(tmp_path, bau):
    _need()
    t = _gast(tmp_path, _neu(), bau, ["ovk"], ["./ovk z >/tmp/out 2>&1"])
    m = re.match(r"sc (\d+)\ncall (\d+)\noverlay (\d+)\nroot (\d+) n (\d+)\nende\n", t["out"])
    assert m, t
    sc, call, ovl, root, n = map(int, m.groups())
    us = 1e6 / 50 / n
    print("sc #80H %.0f us, call into an overlay and back %.0f us more than a call in the root" %
          ((sc - call) * us, (ovl - root) * us))
    assert 0 < (sc - call) * us < 10000, t
