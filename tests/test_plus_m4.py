"""Plan 68 M4a: sigret and ptrace of the EM1024 kernel take nothing from the user but the registers and condition flags.

  guest   test_gast_signal    normal returns: flags of the interrupted code survive the handler, nested signals, a signal
                              during read, longjmp out of the handler
          test_gast_falsch    forged frames (sc #0 with a frame built by hand): the process stays in normal, non segmented
                              mode in segment USEG (seen by ptrace and by a privileged instruction); ptrace cannot write the
                              segment word, the mapper context, a return address or a kernel address and masks the FCW;
                              control: the M2 kernel
          test_gast_rahmen    a frame in the gap, at an odd address or running over FFFF is SIGSEG; the kernel goes on
Guest tests need the emulator with the mapper (K1520EMU) and the CP/M tool chain.  The kernel is built in the guest unless
$K1520_PLUS_EM1024DIR holds em1024/mutos_1216 already.  The control uses mutos-plus/disks/gebaut/mutos_1216.plus-m2-em1024
(skipped without it).

Plan 71 B, the same in the EM256 kernel:
          test_gast_falsch_em256  the forged frames and the ptrace writes on em256; kernel $K1520_B71_KERNEL, else
                                  mutos-plus/disks/gebaut/mutos_1216.plus-p8; control plus-p7
          test_gast_signal_em256  normal signal returns on em256
"""
import os
import re

import pytest

from conftest import PROJECT_ROOT

from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_em1024 import EM, _lauf  # noqa: E402
from test_plus_m2 import _k, _usr_c2  # noqa: E402

gast = pytest.mark.gast
M2_KERN = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut" / "mutos_1216.plus-m2-em1024"
P7_KERN = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut" / "mutos_1216.plus-p7"
P8_KERN = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut" / "mutos_1216.plus-p8"

# forge(fcw, pc, seg)  sc #0 with a frame built by hand
# gapsc(sp)            sc #0 with this stack pointer; -> 1 if the process goes on
# sysprobe()           a privileged instruction; in system mode it leaves that and ends with exit(9)
# segprobe()           exit(bytes a calr pushes): 2 not segmented, 4 segmented
# flagsig(pid, set)    kill(pid, SIGEMT) with C Z S V set or cleared -> the flags afterwards (C 8, Z 4, S 2, V 1)
# hflags()             for a handler: change the flags
# r8stop(pid)          kill(pid, SIGTRC) with 0x1111 in r8 -> r8 afterwards
ASM_S = r"""! m4a.s: assembler part of test_plus_m4.py !
m4a_ module
$NONSEGMENTED
constant
	FP	:= r14
	SP	:= r15
	X	:= external
	G	:= global
	I	:= internal
	A	:= array
	PR	:= procedure
	E	:= entry
	B	:= byte
	W	:= word
	BV	:= bval
	WV	:= wval
	LV	:= lval
	L	:= label
G	_forge	PR
E
_forge:
	ld	r1,%0002(r15)
	ld	r2,%0004(r15)
	ld	r3,%0006(r15)
	dec	r15,#8
	clr	@r15
	ld	%0002(r15),r1
	ld	%0004(r15),r3
	ld	%0006(r15),r2
	sc	#%00
end _forge
G	_gapsc	PR
E
_gapsc:
	ld	r4,r15
	ld	r15,%0002(r15)
	sc	#%00
	ld	r15,r4
	ld	r2,#1
	ret
end _gapsc
G	_sysprobe	PR
E
_sysprobe:
	ldctl	r0,fcw
	ld	r1,#%1000
	ldctl	fcw,r1
	ld	r0,#9
	sc	#%01
end _sysprobe
G	_segprobe	PR
E
_segprobe:
	ld	r14,#%0100
	ld	r2,r15
	calr	zz0
zz0:
	sub	r2,r15
	ld	r0,r2
	sc	#%01
end _segprobe
G	_flagsig	PR
E
_flagsig:
	ld	r6,%0002(r15)
	ld	r7,%0004(r15)
	ld	r0,r6
	ld	r1,#7
	test	r7
	jr	eq,zz1
	setflg	c,z,s,v
	jr	zz2
zz1:
	resflg	c,z,s,v
zz2:
	sc	#%25
	ld	r2,#0
	jr	nc,zz3
	set	r2,#3
zz3:
	jr	ne,zz4
	set	r2,#2
zz4:
	jr	pl,zz5
	set	r2,#1
zz5:
	jr	nov,zz6
	set	r2,#0
zz6:
	ret
end _flagsig
G	_hflags	PR
E
_hflags:
	setflg	c,z,s,v
	ret
end _hflags
G	_r8stop	PR
E
_r8stop:
	push	@r15,r8
	ld	r8,#%1111
	ld	r0,%0004(r15)
	ld	r1,#5
	sc	#%25
	ld	r2,r8
	pop	r8,@r15
	ret
end _r8stop
end m4a_
"""

KOPF_C = r"""
#include <stdio.h>
extern int errno;
int ptrace();
int forge(), gapsc(), sysprobe(), segprobe(), flagsig(), hflags(), r8stop();

/* status of the next child: signal, or 100 + exit status */
warte()
{
	int st;

	while (wait(&st) == -1)
		;
	unlink("core");
	return ((st & 0177) ? (st & 0177) : 100 + (st >> 8));
}
"""

SIGNAL_C = KOPF_C + r"""
int jb[10];	/* libc setjmp: three words; the guest has no setjmp.h */
int n7, n2, n14, tief;

h7()
{
	signal(7, h7);
	n7++;
	hflags();
	if (tief) {
		kill(getpid(), 2);	/* nested */
		hflags();
	}
}

h2()
{
	signal(2, h2);
	n2++;
}

h14()
{
	n14++;
}

hj()
{
	longjmp(jb, 1);
}

main()
{
	int i, me, p[2], r, loc;
	char c;

	me = getpid();
	signal(7, h7);
	signal(2, h2);
	printf("flags %d %d\n", flagsig(me, 1), flagsig(me, 0));
	tief = 1;
	printf("nest %d %d\n", flagsig(me, 1), flagsig(me, 0));
	tief = 0;
	printf("zahl %d %d\n", n7, n2);
	pipe(p);
	fflush(stdout);		/* else the child writes the buffered lines again */
	if (fork() == 0) {
		sleep(2);
		kill(me, 2);
		exit(0);
	}
	r = read(p[0], &c, 1);
	printf("read %d %d %d\n", r, errno, n2);
	printf("kind %d\n", warte());
	signal(14, h14);
	alarm(2);
	r = read(p[0], &c, 1);
	printf("alarm %d %d %d\n", r, errno, n14);
	loc = 0x1234;
	for (i = 0; i < 30; i++) {
		signal(3, hj);
		if (setjmp(jb) == 0) {
			kill(me, 3);
			printf("kein sprung\n");
		}
	}
	printf("sprung %d %x %d\n", i, loc, flagsig(me, 1));
	printf("ende\n");
}
"""

# FCW cases of forged frames; "SEGMENT" lines are left out in the control, there the M2 kernel would run segmented code
FALSCH_C = KOPF_C + r"""
stopme()
{
	kill(getpid(), 5);
	exit(7);
}

/* word w (counted from the end of the u area, adb) of the stopped child */
ulies(pid, w)
{
	return (ptrace(3, pid, 2 * (512 + w), 0));
}

uschr(pid, a, v)
{
	errno = 0;
	ptrace(6, pid, a, v);
	return (errno);
}

halt(pid)
{
	int st;

	if (wait(&st) != pid || (st & 0377) != 0177)
		return (-1);
	return (st >> 8);
}

/* a child returns through a forged frame into stopme(); the parent reads what the CPU runs with */
fall(fcw, pc, seg)
{
	int pid, s, f, g;

	fflush(stdout);
	if ((pid = fork()) == 0) {
		ptrace(0, 0, 0, 0);
		forge(fcw, pc, seg);
		exit(1);
	}
	s = halt(pid);
	f = ulies(pid, -3);
	g = ulies(pid, -2);
	ptrace(8, pid, 0, 0);
	warte();
	printf("fall %x stop %d fcw %x seg %x\n", fcw, s, f & 0xFF00, g);
}

sonde(name, fcw, pc)
char *name;
{
	fflush(stdout);
	if (fork() == 0) {
		forge(fcw, pc, 0x0100);
		exit(1);
	}
	printf("%s %d\n", name, warte());
}

schreib()
{
	int pid, f, g, r8, kmem, w;

	fflush(stdout);
	if ((pid = fork()) == 0) {
		ptrace(0, 0, 0, 0);
		r8 = r8stop(getpid());
		exit(r8 == 0x4242 ? 42 : 43);
	}
	printf("halt %d\n", halt(pid));
	f = ulies(pid, -3);
	uschr(pid, 1018, 0xFFFF);
	g = ulies(pid, -3);
	uschr(pid, 1018, f);
	printf("pfcw %x\n", g);
	printf("pseg %d\n", uschr(pid, 1020, ulies(pid, -2)));
	printf("pmap %d\n", uschr(pid, 1016, ulies(pid, -4)));
	printf("pret %d\n", uschr(pid, 992, ulies(pid, -16)));
	kmem = open("/dev/kmem", 0);
	lseek(kmem, 0x28L, 0);
	read(kmem, (char *)&w, 2);
	close(kmem);
	printf("pkern %d\n", uschr(pid, 0x0428, w));
	printf("pregs %d", uschr(pid, 998, ulies(pid, -13)));
	printf(" %d", uschr(pid, 1014, ulies(pid, -5)));
	printf(" %d\n", uschr(pid, 1022, ulies(pid, -1)));
	printf("pr8 %d\n", uschr(pid, 978, 0x4242));
	ptrace(7, pid, 1, 0);
	printf("weiter %d\n", warte());
}

main()
{
	int stopme();

	fall(0x0000, (int)stopme, 0x0000);
	fall(0x2000, (int)stopme, 0x5500);
	fall(0x1800, (int)stopme, 0x0100);
	fall(0x1000, (int)stopme | 1, 0x0100);
	schreib();
	sonde("sys", 0x4000, (int)sysprobe);
	sonde("sys2", 0x5800, (int)sysprobe);
	sonde("priv", 0x1000, (int)sysprobe);
	sonde("segm", 0x9000, (int)segprobe);		/* SEGMENT */
	fall(0x9000, (int)stopme, 0x0100);		/* SEGMENT */
	fall(0xFFFF, (int)stopme, 0xFFFF);		/* SEGMENT */
	sonde("segm2", 0xFFFF, (int)segprobe);		/* SEGMENT */
	printf("ende\n");
}
"""

RAHMEN_C = KOPF_C + r"""
h11()
{
	exit(44);
}

hzur()
{
}

fall(name, sp, wie)
char *name;
{
	int r;

	fflush(stdout);
	if (fork() == 0) {
		if (wie == 1)
			signal(11, h11);
		if (wie == 2)
			signal(11, 1);
		if (wie == 3)
			signal(11, hzur);	/* sendsig grows the stack over the gap, the handler returns */
		r = gapsc(sp);
		exit(r == 1 ? 33 : 1);
	}
	printf("%s %d\n", name, warte());
}

main()
{
	int x, a;

	a = (int)&x & ~1;
	fall("luecke", 0x8000, 0);
	fall("rand", 0x7FFE, 0);
	fall("ungerade", a - 63, 0);
	fall("umlauf", 0xFFFA, 0);
	fall("umlauf2", 0xFFFE, 0);
	fall("fang", 0x8000, 1);
	fall("fang2", a - 63, 1);
	fall("ignor", 0x8000, 2);
	fall("zurueck", 0x8000, 3);
	printf("danach %d\n", getpid() > 1);
	printf("ende\n");
}
"""


def _lauf4(tmp_path, kern, name, quelle, frist=1_500_000_000, em=EM):
    """compile quelle.c with m4a.s (cc -O) and run it on the kernel -> (output, debugger log, hang)"""
    usr = _usr_c2()
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("MUTOS_USR_DISK", usr)
        erg, aus, log = _lauf(tmp_path, kern, ["cc -O -o /tmp/%s %s.c m4a.s >/tmp/cc.log 2>&1" % (name, name), "/tmp/%s >/tmp/out 2>&1" % name],
                              ["cc.log", "out"], quellen={name + ".c": quelle, "m4a.s": ASM_S}, frist=frist, em=em)
    t = (erg.get("out") or b"").decode("latin-1")
    t = t + ("" if t else (erg.get("cc.log") or b"").decode("latin-1")[-1500:])
    return t, log, aus["haenger"]


def _programm(tmp_path, kern, name, quelle):
    t, log, haenger = _lauf4(tmp_path, kern, name, quelle)
    assert not haenger, (haenger, t, log[-3000:])
    assert "panic" not in log, (t, log[-3000:])
    return t.split("\n")


@gast
def test_gast_signal(tmp_path):
    _need()
    z = _programm(tmp_path, _k(tmp_path, "em1024"), "si", SIGNAL_C)
    assert z[:9] == ["flags 7 0", "nest 7 0", "zahl 4 2", "read -1 4 3", "kind 100", "alarm -1 4 1", "sprung 30 1234 7", "ende", ""], z


FALSCH_SOLL = [
    "fall 0 stop 5 fcw 1000 seg 100", "fall 2000 stop 5 fcw 1000 seg 100", "fall 1800 stop 5 fcw 1000 seg 100",
    "fall 1000 stop 5 fcw 1000 seg 100",
    "halt 5", "pfcw 10FC", "pseg 5", "pmap 5", "pret 5", "pkern 5", "pregs 0 0 0", "pr8 0", "weiter 142",
    "sys 4", "sys2 4", "priv 4",
    "segm 102", "fall 9000 stop 5 fcw 1000 seg 100", "fall FFFF stop 5 fcw 1000 seg 100", "segm2 102", "ende", ""]


@gast
def test_gast_falsch(tmp_path):
    _need()
    z = _programm(tmp_path / "a", _k(tmp_path, "em1024"), "fa", FALSCH_C)
    assert z == FALSCH_SOLL, z
    if not M2_KERN.is_file():
        pytest.skip("control needs %s" % M2_KERN)
    kurz = "\n".join(x for x in FALSCH_C.split("\n") if "/* SEGMENT */" not in x)
    t, log, haenger = _lauf4(tmp_path / "b", str(M2_KERN), "fa", kurz)
    print(t)
    assert "fall 0 stop 5 fcw 0 " in t, (t, haenger, log[-3000:])     # interrupts off in user mode
    assert "pfcw B7FF" in t and "pkern 0" in t, t                     # FCW keeps SEG and EPA, write into the PSA of the kernel
    assert re.search(r"(?m)^sys 109$", t), t                          # the program ran in system mode


@gast
def test_gast_rahmen(tmp_path):
    _need()
    z = _programm(tmp_path, _k(tmp_path, "em1024"), "ra", RAHMEN_C)
    assert z == ["luecke 11", "rand 11", "ungerade 11", "umlauf 11", "umlauf2 11", "fang 144", "fang2 144", "ignor 133",
                 "zurueck 133",
                 "danach 1", "ende", ""], z


def _p8():
    k = os.environ.get("K1520_B71_KERNEL") or str(P8_KERN)
    if not os.path.isfile(k):
        pytest.skip("needs %s" % k)
    return k


def _ohne_seg(zeilen):
    """on the EM256 the segment word of a process depends on its memory segment"""
    return [re.sub(r" seg \w+$", " seg *", x) for x in zeilen]


def _programm_em256(tmp_path, kern, name, quelle):
    t, log, haenger = _lauf4(tmp_path, kern, name, quelle, em="em256")
    assert not haenger, (haenger, t, log[-3000:])
    assert "panic" not in log, (t, log[-3000:])
    return t.split("\n")


@gast
def test_gast_signal_em256(tmp_path):
    _need()
    z = _programm_em256(tmp_path, _p8(), "si", SIGNAL_C)
    assert z[:9] == ["flags 7 0", "nest 7 0", "zahl 4 2", "read -1 4 3", "kind 100", "alarm -1 4 1", "sprung 30 1234 7", "ende", ""], z


@gast
def test_gast_falsch_em256(tmp_path):
    _need()
    z = _programm_em256(tmp_path / "a", _p8(), "fa", FALSCH_C)
    assert _ohne_seg(z) == _ohne_seg(FALSCH_SOLL), z
    if not P7_KERN.is_file():
        pytest.skip("control needs %s" % P7_KERN)
    kurz = "\n".join(x for x in FALSCH_C.split("\n") if "/* SEGMENT */" not in x)
    t, log, haenger = _lauf4(tmp_path / "b", str(P7_KERN), "fa", kurz, em="em256")
    print(t)
    assert "fall 0 stop 5 fcw 0 " in t, (t, haenger, log[-3000:])
    assert "pfcw B7FF" in t and "pkern 0" in t, t
