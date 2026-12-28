"""Plan 68 M2: the EM1024 kernel gives a process its u page, its data and its stack as separate pieces (mutos-plus/doc/em1024.md).

  guest   test_gast_luecke    access to the gap between data and stack is SIGSEG, a pointer into it EFAULT; control: the M1 kernel
          test_gast_stapel    the stack grows over many pages (recursion, signals, copyout into the warning page); controls
                              --var nogrow (warnings are ignored) and --var warnviol (a warning is taken as violation)
          test_gast_sbrk      break up and down, new memory is zero, data running into the stack gives one flat image
          test_gast_fork      parent and child are independent after sbrk and stack growth; more than 30 processes in core; no
                              page is lost (coremap before == after), also with swapping; control --var leak
          test_gast_rohea     raw I/O across a physical 64 KB boundary (crooked buffer), read and write; control --var nosplit
          test_gast_slock     a process asleep in raw I/O holds SLOCK; control --var noslock
Guest tests need the emulator with the mapper (K1520EMU) and the CP/M tool chain.  The kernels are built in the guest on the hard
disk unless $K1520_PLUS_EM1024DIR holds <em1024|nogrow|warnviol|leak|nosplit|noslock>/mutos_1216 already.  The control with the
M1 kernel uses mutos-plus/disks/gebaut/mutos_1216.plus-m1-em1024 (skipped without it).
"""
import os
import tempfile
import subprocess
import re
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_em1024 import _kern, _lauf  # noqa: E402

gast = pytest.mark.gast
M1_KERN = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut" / "mutos_1216.plus-m1-em1024"

# the proc table and the coremap as a program sees them (export table version 3 or 4)
KOPF_C = r"""
#include <stdio.h>
extern int errno;
extern char *sbrk();
long lseek();
int kmem;
unsigned tab, rrk, cmap, nproc, psize;

kread(a, b, n)
unsigned a;
char *b;
{
	lseek(kmem, (long)a, 0);
	read(kmem, b, n);
}

kopen()
{
	unsigned w, p, nl[17];
	int x[11];

	kmem = open("/dev/kmem", 0);
	kread(0x23C, (char *)&w, 2);
	kread(w + 2, (char *)nl, sizeof nl);
	tab = nl[0];
	rrk = nl[16];
	kread(w + 2 + 22 * 2, (char *)&p, 2);
	kread(p, (char *)x, sizeof x);
	if (x[0] < 3) {
		printf("export %d\n", x[0]);
		exit(1);
	}
	nproc = x[3];
	psize = x[9];
	cmap = x[10];
}

struct pr {
	char p_stat, p_flag, p_pri, p_time, p_cpu, p_nice;
	int p_sig, p_uid, p_pgrp, p_pid, p_ppid;
	unsigned p_addr, p_size;
	char *p_wchan;
	int *p_textp, *p_link;
	int p_clktim;
	unsigned p_daddr, p_dsize, p_saddr, p_ssize;
};

/* proc entry of process pid -> 1 found */
pread(pid, q)
struct pr *q;
{
	int i;

	for (i = 0; i < nproc; i++) {
		kread(tab + i * psize, (char *)q, sizeof *q);
		if (q->p_stat && q->p_pid == pid)
			return (1);
	}
	return (0);
}

/* clicks free in coremap */
frei()
{
	struct { unsigned s, a; } m;
	int i, n;

	n = 0;
	for (i = 0; i < 200; i++) {
		kread(cmap + i * 4, (char *)&m, 4);
		if (m.s == 0)
			break;
		n += m.s;
	}
	return (n);
}
"""

LUECKE_C = r"""
#include <stdio.h>
extern int errno;
extern char *sbrk();
char puf[16];

aus(name, r)
{
	printf("%s %d %d\n", name, r, r < 0 ? errno : 0);
}

/* access in a child; -> signal */
zugriff(a, wr)
unsigned a;
{
	int st;

	fflush(stdout);
	if (fork() == 0) {
		if (wr)
			*(char *)a = 1;
		else
			puf[0] = *(char *)a;
		exit(0);
	}
	while (wait(&st) == -1)
		;
	unlink("core");
	return (st & 0177);
}

main()
{
	int fd, nul;
	unsigned loch;

	/* two pages behind the break: nothing there, far below the stack */
	loch = (((unsigned)sbrk(0) + 4095) & 0xF000) + 0x2000;
	fd = open("/etc/passwd", 0);
	nul = creat("/tmp/efw", 0666);
	aus("read", read(fd, (char *)loch, 16));
	aus("write", write(nul, (char *)loch, 16));
	aus("stat", stat("/etc/passwd", (char *)loch));
	aus("open", open((char *)loch, 0));
	aus("gut", read(fd, puf, 16));
	printf("lesen sig %d\n", zugriff(loch, 0));
	printf("schreiben sig %d\n", zugriff(loch, 1));
	printf("mitte sig %d\n", zugriff(0xA000, 1));
	printf("ende\n");
}
"""

STAPEL_C = r"""
#include <stdio.h>
#include <signal.h>
extern int errno;
int sigs, fd;

faenger()
{
	signal(SIGINT, faenger);
	sigs++;
}

/* every level holds a checked frame and takes a signal: the frames of the handler cross all page boundaries */
tief(n, w)
{
	int f[150];
	register i;

	for (i = 0; i < 150; i++)
		f[i] = w + n * 3 + i;
	if ((n & 1) == 0)
		kill(getpid(), SIGINT);
	if (n > 0)
		tief(n - 1, w);
	for (i = 0; i < 150; i++)
		if (f[i] != w + n * 3 + i) {
			printf("frame %d bad\n", n);
			exit(2);
		}
}

main()
{
	int st;

	signal(SIGINT, faenger);
	/* the kernel writes first into the lowest page of the first stack (E000H): read() there, then use the page below */
	fd = open("/etc/passwd", 0);
	fflush(stdout);
	if (fork() == 0) {
		if (read(fd, (char *)0xE100, 100) <= 0) {
			printf("copyout errno %d\n", errno);
			exit(1);
		}
		*(char *)0xD100 = 5;
		printf("copyout ok %d\n", *(char *)0xD100);
		exit(0);
	}
	while (wait(&st) == -1)
		;
	printf("copyout sig %d\n", st & 0177);
	unlink("core");
	fflush(stdout);
	if (fork() == 0) {
		tief(120, 7);		/* more than 36 KB of stack */
		printf("tief ok sigs %d\n", sigs);
		exit(0);
	}
	while (wait(&st) == -1)
		;
	printf("tief sig %d exit %d\n", st & 0177, st >> 8);
	printf("ende\n");
}
"""

SBRK_C = r"""
#include <stdio.h>
extern int errno;
extern char *sbrk();

nix(p, n)
register char *p;
register unsigned n;
{
	while (n--)
		if (*p++)
			return (0);
	return (1);
}

/* memory gained by sbrk is cleared by whole clicks (V7): the rest of the click of the old break keeps its contents */
neu(p, n)
char *p;
unsigned n;
{
	unsigned s;

	s = -(unsigned)p & 255;
	return (nix(p + s, n - s));
}

voll(p, n, w)
register char *p;
register unsigned n;
{
	register unsigned j;

	for (j = 0; j < n; j++)
		p[j] = j * 7 + w + (j >> 8);
}

gleich(p, n, w)
register char *p;
register unsigned n;
{
	register unsigned j;

	for (j = 0; j < n; j++)
		if (p[j] != (char)(j * 7 + w + (j >> 8)))
			return (0);
	return (1);
}

tief(n)
{
	char f[500];

	f[0] = n;
	f[499] = n;
	if (n > 0)
		tief(n - 1);
	if (f[0] != (char)n || f[499] != (char)n)
		printf("frame bad\n");
}

/* data runs into the stack: the recursion needs room that 56 KB of data do not leave */
kollision()
{
	int st;

	fflush(stdout);
	if (fork() == 0) {
		sbrk(30000);	/* two calls: a constant above 32767 is a long */
		sbrk(10000);
		tief(60);
		exit(0);
	}
	while (wait(&st) == -1)
		;
	printf("kollision sig %d\n", st & 0177);
	unlink("core");
}

main()
{
	char *a, *b;
	unsigned n;

	a = sbrk(6000);
	printf("neu %d\n", neu(a, 6000));
	voll(a, 6000, 1);
	sbrk(-6000);
	sbrk(100);
	sbrk(5900);
	printf("wieder %d\n", neu(a, 6000));
	voll(a, 6000, 2);
	b = sbrk(20000);
	printf("mehr %d %d\n", neu(b, 20000), gleich(a, 6000, 2));
	voll(b, 20000, 3);
	sbrk(-20000);
	sbrk(-5000);
	printf("kleiner %d\n", gleich(a, 1000, 2));
	kollision();
	/* close to the stack: one flat image, data and stack keep their contents */
	voll(a, 1000, 4);
	tief(8);
	n = 0xE800 - (unsigned)sbrk(0);
	b = sbrk(n);
	printf("flach %d %d %d\n", b != (char *)-1, neu(b, n), gleich(a, 1000, 4));
	voll(b, n, 5);
	tief(2);
	printf("flach2 %d\n", gleich(b, n, 5));
	printf("ende\n");
}
"""

FORK_C = KOPF_C + r"""
#define KINDER 32
#define DICK 20
#define DSB 7000	/* bytes of sbrk() of a thick child */
int aus, nomem, sig;
unsigned maxd, maxs;

/* free clicks plus the pieces of all loaded processes: constant as long as no page is lost (sh and init may be swapped
 * out in between) */
summe()
{
	struct pr q;
	int i, n;

	n = frei();
	for (i = 0; i < nproc; i++) {
		kread(tab + i * psize, (char *)&q, sizeof q);
		if (q.p_stat && (q.p_flag & 1))
			n += q.p_size;
	}
	return (n);
}
char feld[2000];

bloat(n)
int n;
{
	char f[1000];

	f[0] = n;
	f[999] = n;
	if (n > 0)
		bloat(n - 1);
	return (f[0] + f[999]);
}

pruef(k)
{
	register i;

	for (i = 0; i < 2000; i++)
		if (feld[i] != (char)(k + i))
			return (0);
	return (1);
}

fuell(k)
{
	register i;

	for (i = 0; i < 2000; i++)
		feld[i] = k + i;
}

/* n children wait on a pipe with their own contents -> number of good ones; *kern = processes in core while all wait */
runde(n, dick, kern)
int *kern;
{
	int go[2], rdy[2], k, st, gut, i;
	char c;
	char *p;
	struct pr q;

	fflush(stdout);		/* the children inherit the buffer and exit() writes it */
	pipe(go);
	pipe(rdy);
	for (k = 0; k < n; k++)
		if (fork() == 0) {
			close(go[1]);
			close(rdy[0]);
			fuell(k);
			p = sbrk(dick ? DSB : 0);
			if (dick && (int)p == -1) {	/* no memory: report it, do not leave the parent waiting */
				write(rdy[1], "m", 1);
				exit(2);
			}
			for (i = 0; dick && i < DSB; i++)
				p[i] = k * 3 + i;
			bloat(dick);
			write(rdy[1], "r", 1);
			close(rdy[1]);		/* the parent sees the end of the pipe even if a child dies */
			read(go[0], &c, 1);
			bloat(2);
			for (i = 0; dick && i < DSB; i++)
				if (p[i] != (char)(k * 3 + i))
					exit(1);
			exit(pruef(k) ? 0 : 1);
		}
	fuell(100);		/* the parent writes its own pattern */
	close(rdy[1]);
	for (k = 0; k < n; k++)
		if (read(rdy[0], &c, 1) != 1)
			break;
	sleep(2);
	*kern = 0;
	aus = 0;
	maxd = maxs = 0;
	for (i = 0; i < nproc; i++) {
		kread(tab + i * psize, (char *)&q, sizeof q);
		if (q.p_stat && q.p_ppid == getpid()) {
			if (q.p_dsize > maxd)
				maxd = q.p_dsize;
			if (q.p_ssize > maxs)
				maxs = q.p_ssize;
		}
		if (q.p_stat && (q.p_flag & 1))
			(*kern)++;
		else if (q.p_stat && q.p_ppid == getpid())
			aus++;		/* a child that is swapped out */
	}
	close(go[1]);
	close(go[0]);
	gut = nomem = sig = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
		else if (st >> 8 == 2)
			nomem++;
		else if (st & 0177)
			sig++;
	close(rdy[0]);
	return (gut);
}

main()
{
	int v, g, kern;

	kopen();
	runde(1, 0, &kern);
	v = summe();
	g = runde(KINDER, 0, &kern);
	printf("klein %d good %d incore %d eltern %d\n", KINDER, g, kern, pruef(100));
	if (summe() != v) {		/* pages lost: no load on what is left */
		printf("coremap %d %d\n", v, summe());
		exit(1);
	}
	/* 36 KB each (u 4, data 20, stack 12), more than the core holds: some are swapped out.  Measured (plan 68 M2c, M2a
	 * and M2c kernel): 21 children all get their memory, of 22 one does not (the 244 blocks of swap space hold only a
	 * few images).  20 leaves one child (9 pages) for a growing kernel and still swaps */
	g = runde(DICK, 4, &kern);
	printf("dick %d good %d out %d eltern %d\n", DICK, g, aus, pruef(100));
	printf("fehl nomem %d sig %d data %u stack %u\n", nomem, sig, maxd, maxs);
	printf("coremap %d %d\n", v, summe());
	printf("ende\n");
}
"""

ROHEA_C = KOPF_C + r"""
#define NB 8
#define LEN 4096
char sect[512], ref[LEN], chk[LEN];
long blk0;
int fdr;

pat(b, n, gen)
register char *b;
register unsigned n;
{
	register unsigned j;

	for (j = 0; j < n; j++)
		b[j] = j * 5 + gen * 77 + (j >> 8);
	strcpy(b, "ROHE");
}

same(a, b, n)
register char *a, *b;
register unsigned n;
{
	while (n--)
		if (*a++ != *b++)
			return (0);
	return (1);
}

xfer(fd, b, buf, n, wr)
int fd, wr;
long b;
char *buf;
unsigned n;
{
	lseek(fd, b * 512L, 0);
	return wr ? write(fd, buf, n) : read(fd, buf, n);
}

/* NB free blocks at the end of the disk of /mnt (a file would not lie on consecutive blocks), filled with a known pattern */
setup()
{
	struct { unsigned short s_isize; long s_fsize; } *sb;
	int k, ok;

	xfer(fdr, 1L, sect, 512, 0);
	sb = (char *)sect;
	blk0 = sb->s_fsize - 2 * NB;
	ok = 1;
	for (k = 0; k < NB; k++) {
		pat(ref + 512 * k, 512, 50 + k);
		if (xfer(fdr, blk0 + k, ref + 512 * k, 512, 1) != 512)
			ok = 0;
	}
	return (ok);
}

/* a child with a 48 KB data piece across a physical 64 KB boundary -> 1 done */
versuch()
{
	struct pr q;
	unsigned grenze, off, i;
	char *p, *rest;
	int n;

	rest = sbrk(0);
	sbrk(0xC000 - (unsigned)rest);
	pread(getpid(), &q);
	off = q.p_daddr & 0xFF;
	if (q.p_dsize < 192 || off + q.p_dsize <= 0x100 + 16 || off == 0)
		return (0);
	grenze = (0x100 - off) << 8;		/* this address of the program lies on a physical 64 KB boundary */
	if (grenze < (unsigned)rest + 2000 || grenze > 0xC000 - LEN)
		return (0);
	/* the sector across the boundary in the middle of the transfer, then one that ends on the boundary */
	for (n = 0; n < 2; n++) {
		p = (char *)(grenze - (n ? 512 : 512 + 130));
		for (i = 0; i < LEN; i++)
			p[i] = 0;
		p[-1] = p[LEN] = 0x33;
		i = xfer(fdr, blk0, p, LEN, 0);		/* not in the printf: cc evaluates the last argument first */
		printf("lesen%d %d %d %d\n", n, i, same(p, ref, LEN), p[-1] == 0x33 && p[LEN] == 0x33);
		pat(p, LEN, n + 1);
		printf("schreiben%d %d", n, xfer(fdr, blk0, p, LEN, 1));
		printf(" %d\n", xfer(fdr, blk0, chk, LEN, 0) == LEN && same(chk, p, LEN));
		for (i = 0; i < NB; i++)
			xfer(fdr, blk0 + i, ref + 512 * i, 512, 1);
	}
	printf("grenze %x daddr %x\n", grenze, q.p_daddr);
	return (1);
}

main()
{
	int i, n, st, go[2], rdy[2];
	char c;

	kopen();
	fdr = open("/dev/rrk3", 2);
	printf("bloecke %d\n", setup());
	/* upper bound, as before M2: a buffer that ends exactly at FFFFH (base + count wraps to 0) is refused */
	n = xfer(fdr, blk0, (char *)0xF000, 4096, 0);
	printf("oben %d %d\n", n, errno);
	fflush(stdout);
	pipe(go);
	pipe(rdy);
	/* children keep their memory until one of them got a piece that crosses a boundary */
	for (i = 0; i < 12; i++) {
		if (fork() == 0) {
			close(go[1]);
			c = versuch() ? 'y' : 'n';
			fflush(stdout);
			write(rdy[1], &c, 1);
			read(go[0], &c, 1);
			exit(0);
		}
		if (read(rdy[0], &c, 1) != 1 || c == 'y')
			break;
	}
	close(go[1]);
	close(go[0]);
	while (wait(&st) != -1)
		;
	printf("ende\n");
}
"""

SLOCK_C = KOPF_C + r"""
char puf[4096];

main()
{
	struct pr q;
	int pid, fd, i, st, n, lock;

	kopen();
	fd = open("/dev/rrk3", 0);
	fflush(stdout);
	if ((pid = fork()) == 0) {
		for (i = 0; i < 600; i++) {
			lseek(fd, (long)(i % 40) * 4096L, 0);
			if (read(fd, puf, 4096) != 4096)
				exit(1);
		}
		exit(0);
	}
	n = lock = 0;
	for (i = 0; i < 4000; i++) {
		if (!pread(pid, &q) || q.p_stat == 5)
			break;
		if (q.p_stat == 1 && q.p_wchan == (char *)rrk) {
			n++;
			if ((q.p_flag & 5) == 5)
				lock++;
		}
	}
	while (wait(&st) == -1)
		;
	printf("schlaf %d slock %d exit %d\n", n, lock, st);
	printf("ende\n");
}
"""


_USR = []


def _usr_c2():
    """usr disk copy whose /usr/lib/c2 is the c2 of mutos-plus (basisbau.usr_em1024, plan 68 M2): the shipped one reads through a
    null pointer and dies in the gap below the stack."""
    if not _USR:
        import basisbau
        with pytest.MonkeyPatch.context() as mp:          # usr_em1024() sets the environment: undo it after the call
            for n in ("MUTOS_USR_DISK", "MUTOS_USR_C2"):
                if os.environ.get(n):
                    mp.setenv(n, os.environ[n])
                else:
                    mp.setenv(n, "")
            _USR.append(basisbau.usr_em1024(tempfile.mkdtemp(prefix="m2c2_")))
    return _USR[0]


def test_usr_em1024_without_c2_build_names_the_command(tmp_path, monkeypatch):
    import basisbau
    monkeypatch.delenv("MUTOS_USR_DISK", raising=False)
    monkeypatch.setenv("K1520_PLUS_C2", str(tmp_path / "missing.bin"))
    with pytest.raises(SystemExit, match="basisbau.py c2 --stufen 1"):
        basisbau.usr_em1024(str(tmp_path))
    assert "MUTOS_USR_DISK" not in os.environ


def test_usr_em1024_keeps_the_disk_of_the_caller(tmp_path, monkeypatch):
    import basisbau
    monkeypatch.setenv("MUTOS_USR_DISK", str(tmp_path / "own.hfe"))
    assert basisbau.usr_em1024(str(tmp_path)) == str(tmp_path / "own.hfe")


SWAPB_C = KOPF_C + r"""
/* several rounds of a load that swaps: after each one swapmap holds all 244 blocks again in one entry */
#define MAXK	40
#define SWAPW	244

unsigned smap;
int kid[MAXK];
char dat[1500] = { 1 };

/* swapmap has no export: at the start nothing is swapped and it holds {244, 1}, {0, 0} */
suche()
{
	static unsigned b[260];
	unsigned a;
	int i;

	for (a = 0x8000; a < 0xC800; a += 512) {
		kread(a, (char *)b, sizeof b);
		for (i = 0; i < 256; i++)
			if (b[i] == SWAPW && b[i + 1] == 1 && b[i + 2] == 0)
				return (smap = a + i * 2);
	}
	return (0);
}

/* the books of swapmap and coremap: free blocks + images of the swapped processes are the 244 blocks, without overlap;
 * free clicks + pieces of the loaded processes are all managed clicks */
#define W(o)	(*(unsigned *)(ub + (o)))

char belegt[SWAPW + 1];
char ub[1024];

marke(a, n)
unsigned a, n;
{
	int r;

	r = 0;
	while (n--) {
		if (a < 1 || a > SWAPW || belegt[a])
			r++;
		else
			belegt[a] = 1;
		a++;
	}
	return (r);
}

bilanz()
{
	struct pr q;
	static unsigned m[124];
	unsigned fr, bild, ueber, geladen, c, sp, d, bl;
	int i, fd;

	for (i = 0; i <= SWAPW; i++)
		belegt[i] = 0;
	fr = bild = ueber = geladen = 0;
	kread(smap, (char *)m, sizeof m);
	for (i = 0; i < 122 && m[i]; i += 2) {
		fr += m[i];
		ueber += marke(m[i + 1], m[i]);
	}
	fd = open("/dev/rrk2", 0);
	for (i = 0; i < nproc; i++) {
		kread(tab + i * psize, (char *)&q, sizeof q);
		if (q.p_stat == 0 || q.p_stat == 5)
			continue;
		if (q.p_flag & 1) {
			geladen += q.p_size;
			continue;
		}
		lseek(fd, (long)(249 + q.p_addr) * 512, 0);	/* startup() does swplo--, map addresses start at 1 */
		read(fd, ub, 1024);
		sp = W(W(OFF_AR0) - 0xFC00 + 16);
		c = (sp >> 8) & ~1;
		if (c < W(OFF_STKB))
			c = W(OFF_STKB);
		d = W(OFF_TSIZE) + W(OFF_DSIZE);
		bl = 2 + ((d + 1) >> 1) + ((256 - c + 1) >> 1);
		bild += bl;
		ueber += marke(q.p_addr, bl);
		printf("aus %d blk %u %u\n", q.p_pid, q.p_addr, bl);
	}
	close(fd);
	printf("bilanz swap %u %u %u core %u %u\n", fr, bild, ueber, frei(), geladen);
	fflush(stdout);
}

tief(n)
int n;
{
	char f[1000];

	f[0] = n;
	f[999] = n;
	if (n > 0)
		tief(n - 1);
	return (f[0] == n && f[999] == n);
}

kind(nr, rep, go)
int nr, *rep, *go;
{
	char c, *p;
	int i, st, bad;

	close(go[1]);
	for (i = 0; i < 1500; i++)
		dat[i] = nr + i;
	write(rep[1], "r", 1);
	read(go[0], &c, 1);
	p = sbrk(8192);		/* expand with the memory full */
	bad = (int)p == -1;
	for (i = 0; !bad && i < 8192; i += 256)
		p[i] = i >> 8;
	if (!tief(12))		/* the stack grows by 3 pages */
		bad = 1;
	if (nr % 3 == 0) {	/* fork with the memory full */
		if (fork() == 0)
			exit(0);
		wait(&st);
	}
	for (i = 0; i < 1500; i++)
		if (dat[i] != (char)(nr + i))
			bad = 1;
	exit(bad);
}

/* children that are swapped out.  The proc table is read with ONE read(): a read per entry and child took up to 9 s per
 * fork with 36 children and three rounds did not end within the time limit of the test (plan 68 M2). */
char ptab[64 * sizeof(struct pr)];

draussen(n)
int n;
{
	struct pr *q;
	int i, k, r;

	kread(tab, ptab, nproc * psize);
	r = 0;
	for (i = 0; i < nproc; i++) {
		q = (struct pr *)(ptab + i * psize);
		if (q->p_stat == 0 || (q->p_flag & 1))
			continue;
		for (k = 0; k < n; k++)
			if (q->p_pid == kid[k])
				r++;
	}
	return (r);
}

main()
{
	int rep[2], go[2], r, i, n, st, gut, aus;
	char c;

	kopen();
	if (!suche()) {
		printf("swapmap not found\n");
		exit(1);
	}
	bilanz();
	for (r = 0; r < 3; r++) {
		pipe(rep);
		pipe(go);
		aus = 0;
		for (n = 0; n < MAXK && aus < 2; n++) {
			fflush(stdout);
			if ((kid[n] = fork()) == 0)
				kind(n, rep, go);
			if (kid[n] == -1)
				break;
			read(rep[0], &c, 1);
			aus = draussen(n + 1);
		}
		gut = 0;
		for (i = 0; i < n; i++) {
			write(go[1], "g", 1);
			if (wait(&st) != -1 && st == 0)
				gut++;
		}
		close(rep[0]);
		close(rep[1]);
		close(go[0]);
		close(go[1]);
		printf("runde %d alle %d out %d\n", r, gut == n, aus);
		sleep(5);
		bilanz();
	}
	printf("ende\n");
}
"""

DICK_C = SWAPB_C.split("kind(nr, rep, go)")[0] + r"""
/* many processes with thick, growing stacks at the same time: the memory and the swap area are not enough for all */
#define NDICK	18

extern int errno;

/* 36 KB of stack; at the bottom the others get the same, then every frame is checked */
rek(n, k)
int n, k;
{
	char f[1000];

	f[0] = n + k;
	f[999] = n - k;
	if (n > 0) {
		if (!rek(n - 1, k))
			return (0);
	} else
		sleep(20);
	return (f[0] == (char)(n + k) && f[999] == (char)(n - k));
}

kind(k)
int k;
{
	char *p;
	int i;

	p = sbrk(8192);
	if ((int)p == -1)
		exit(errno == 12 ? 2 : 3);
	for (i = 0; i < 8192; i += 256)
		p[i] = k + i / 256;
	if (!rek(35, k))
		exit(1);
	for (i = 0; i < 8192; i += 256)
		if (p[i] != (char)(k + i / 256))
			exit(1);
	exit(0);
}

main()
{
	int i, n, st, ok, segv, nomem, rest;

	kopen();
	if (!suche()) {
		printf("swapmap not found\n");
		exit(1);
	}
	bilanz();
	for (n = 0; n < NDICK; n++) {
		fflush(stdout);
		if ((i = fork()) == 0)
			kind(n);
		if (i == -1)
			break;
	}
	ok = segv = nomem = rest = 0;
	while (wait(&st) != -1) {
		if (st == 0)
			ok++;
		else if ((st & 0177) == 11)
			segv++;
		else if (st == 2 << 8)
			nomem++;
		else
			rest++;
	}
	printf("dick %d fork %d ok %d segv %d nomem %d rest %d\n", NDICK, n, ok, segv, nomem, rest);
	sleep(30);
	bilanz();
	printf("ende\n");
}
"""

def _u_offsets(quelle):
    """the u area offsets the books need, from the plus headers"""
    import test_header_layout
    off = test_header_layout.build(em1024=True).structs["user"][1]
    for n, o in (("OFF_AR0", off["u_ar0"]), ("OFF_STKB", 0x54), ("OFF_TSIZE", off["u_tsize"]), ("OFF_DSIZE", off["u_dsize"])):
        quelle = quelle.replace(n, str(o))
    return quelle


def _bilanzen(t):
    """-> [(free swap, images, overlaps, free clicks, clicks of loaded processes)]"""
    return [tuple(map(int, z)) for z in re.findall(r"(?m)^bilanz swap (\d+) (\d+) (\d+) core (\d+) (\d+)", t)]


STILL = "'grund': 'cap'"       # the record of a standstill in the message of _programm()


GEMELDET = []       # the "mem = " of the last _programm(): what the kernel of that run has for processes


def _stimmt(z, n):
    frei = GEMELDET[-1] // 4096                       # pages; the EM1024 kernel takes the disk cache off before (plan 71 C5)
    assert len(z) == n and all(a + b == 244 and c == 0 and d + e == frei * 16 for a, b, c, d, e in z), (frei, z)


def _programm(tmp_path, kern, name, quelle, extra=(), frist=3_000_000_000):
    """compile (cc -O) and run `quelle` on the kernel -> output of the program"""
    usr = _usr_c2()
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("MUTOS_USR_DISK", usr)
        erg, aus, log = _lauf(tmp_path, kern, ["cc -O -o /tmp/%s %s.c >/tmp/cc.log 2>&1" % (name, name), "/tmp/%s >/tmp/out 2>&1" % name],
                              ["cc.log", "out"] + list(extra), quellen={name + ".c": quelle}, frist=frist)
    t = (erg.get("out") or b"").decode("latin-1")
    assert not aus["haenger"], (aus["haenger"], t, (erg.get("cc.log") or b"")[-1500:], log[-3000:])
    assert "panic" not in log, log[-3000:]
    GEMELDET.append(int(re.search(r"mem = (\d+) MUTOS-PLUS", log).group(1)))
    return t


def _k(tmp_path, var):
    return os.path.join(_kern(tmp_path, var), "mutos_1216")


@gast
def test_gast_luecke(tmp_path):
    _need()
    t = _programm(tmp_path / "a", _k(tmp_path, "em1024"), "lu", LUECKE_C)
    z = t.split("\n")
    assert z[:4] == ["read -1 14", "write -1 14", "stat -1 14", "open -1 14"], t
    assert z[4] == "gut 16 0" and z[5:9] == ["lesen sig 11", "schreiben sig 11", "mitte sig 11", "ende"], t
    if not M1_KERN.is_file():
        pytest.skip("control needs %s" % M1_KERN)
    t = _programm(tmp_path / "b", str(M1_KERN), "lu", LUECKE_C)     # there the whole 64 KB are valid
    assert "lesen sig 0" in t and "schreiben sig 0" in t and "read 16 0" in t, t


@gast
def test_gast_stapel(tmp_path):
    _need()
    t = _programm(tmp_path / "a", _k(tmp_path, "em1024"), "st", STAPEL_C)
    assert "copyout ok 5" in t and "copyout sig 0" in t, t
    assert "tief ok sigs 61" in t and "tief sig 0 exit 0" in t and t.rstrip().endswith("ende"), t
    t = _programm(tmp_path / "b", _k(tmp_path, "nogrow"), "st", STAPEL_C)
    assert "copyout sig 11" in t and "tief sig 11" in t, t


@gast
def test_gast_stapel_warnung(tmp_path):
    """control: a kernel that takes the warning as violation"""
    _need()
    t = _programm(tmp_path, _k(tmp_path, "warnviol"), "st", STAPEL_C)
    assert "copyout ok 5" not in t and "tief ok" not in t, t


@gast
def test_gast_sbrk(tmp_path):
    _need()
    t = _programm(tmp_path, _k(tmp_path, "em1024"), "sb", SBRK_C)
    assert t.split("\n")[:9] == ["neu 1", "wieder 1", "mehr 1 1", "kleiner 1", "kollision sig 11", "flach 1 1 1", "flach2 1", "ende", ""], t


@gast
def test_gast_fork(tmp_path):
    _need()
    t = _programm(tmp_path / "a", _k(tmp_path, "em1024"), "fk", FORK_C)
    m = re.search(r"klein 32 good 32 incore (\d+) eltern 1", t)
    assert m and int(m.group(1)) > 30, t
    m = re.search(r"dick 20 good 20 out (\d+) eltern 1", t)
    assert m and int(m.group(1)) > 0, t            # some were swapped out
    assert "fehl nomem 0 sig 0 " in t, t
    m = re.search(r"coremap (\d+) (\d+)", t)
    assert m and m.group(1) == m.group(2) and "ende" in t, t
    t = _programm(tmp_path / "b", _k(tmp_path, "leak"), "fk", FORK_C)
    m = re.search(r"coremap (\d+) (\d+)", t)
    assert not m or m.group(1) != m.group(2), t


@gast
def test_gast_swapbilanz(tmp_path):
    """plan 68 M2: expand over swap, the swap branch of fork and sched leave no swap block and no page behind, over three
    rounds with the swap area full; no panic, no hang (single children may fail with SIGSEGV or ENOMEM, or be killed by
    swfull() when all wait for each other).  Kernel eab2adccd129 without swfull() stands still in round 2.  About 1030 s
    of guest time, most of it with the core full: hence the longer limit."""
    _need()
    t = _programm(tmp_path / "a", _k(tmp_path, "em1024"), "sb", _u_offsets(SWAPB_C), frist=8_000_000_000)
    z = re.findall(r"runde \d alle [01] out (\d+)", t)      # a child may get no memory (clean error)
    assert len(z) == 3 and all(int(x) > 0 for x in z) and "ende" in t, t
    _stimmt(_bilanzen(t), 4)
    with pytest.raises(AssertionError, match=r"%s|\(244" % STILL):     # the books are wrong or the swap area runs out
        _stimmt(_bilanzen(_programm(tmp_path / "b", _k(tmp_path, "swleak"), "sb", _u_offsets(SWAPB_C), frist=8_000_000_000)), 4)


@gast
def test_gast_dick(tmp_path):
    """plan 68 M2: many growing stacks do not stop the system; every process ends right or with a clean error (SIGSEGV from
    grow(), ENOMEM from sbreak()), swapmap and coremap add up as before.  Control: the kernel before expand() reserved the
    swap area."""
    _need()
    t = _programm(tmp_path / "a", _k(tmp_path, "em1024"), "di", _u_offsets(DICK_C))
    m = re.search(r"dick (\d+) fork (\d+) ok (\d+) segv (\d+) nomem (\d+) rest 0", t)
    assert m and int(m.group(3)) > 0 and int(m.group(3)) + int(m.group(4)) + int(m.group(5)) == int(m.group(2)) and "ende" in t, t
    _stimmt(_bilanzen(t), 2)
    vorher = os.path.join(os.environ.get("K1520_PLUS_EM1024DIR", ""), "vorher", "mutos_1216")
    if not os.path.isfile(vorher):
        pytest.skip("control kernel (kernel 1a565724) not given: $K1520_PLUS_EM1024DIR/vorher")
    with pytest.raises(AssertionError, match="panic|out of swap|%s" % STILL):
        _programm(tmp_path / "b", vorher, "di", _u_offsets(DICK_C))


@gast
def test_gast_rohea(tmp_path):
    _need()
    soll = ["lesen0 4096 1 1", "schreiben0 4096 1", "lesen1 4096 1 1", "schreiben1 4096 1"]
    t = _programm(tmp_path / "a", _k(tmp_path, "em1024"), "ro", ROHEA_C)
    assert "oben -1 14" in t, t
    assert "bloecke 1" in t and [z for z in t.split("\n") if z.startswith(("lesen", "schreiben"))] == soll, t
    # control: the transfer wraps to the start of the 64 KB block.  In block 1 that is the kernel text (plan 71 C4): the kernel
    # dies with a trap; in another block the program sees wrong data
    try:
        t = _programm(tmp_path / "b", _k(tmp_path, "nosplit"), "ro", ROHEA_C)
    except AssertionError:
        log = (tmp_path / "b" / "lauf" / "boot" / "lauf.log").read_text(errors="replace")
        assert "trap type 6" in log, log[-3000:]
        return
    assert "grenze" in t and [z for z in t.split("\n") if z.startswith(("lesen", "schreiben"))] != soll, t


@gast
def test_gast_slock(tmp_path):
    _need()
    t = _programm(tmp_path / "a", _k(tmp_path, "em1024"), "sl", SLOCK_C)
    m = re.search(r"schlaf (\d+) slock (\d+) exit 0", t)
    assert m and int(m.group(1)) > 10 and m.group(1) == m.group(2), t
    t = _programm(tmp_path / "b", _k(tmp_path, "noslock"), "sl", SLOCK_C)
    m = re.search(r"schlaf (\d+) slock (\d+)", t)
    assert m and int(m.group(1)) > 10 and int(m.group(2)) == 0, t
