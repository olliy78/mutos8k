"""Plan 68 M3: the EM1024 kernel shares the read-only text of E810/E811 programs and runs E811 with separate spaces.

  guest   one build run (on the build kernel, hard disk): every test program of this file (cc, as, `ldn` = ld of mutos-plus), then
          runs on the kernel under test (floppies, em1024+mapper):
          test_gast_teilen      8 copies of one E810 / E811 program use ONE text (text table, coremap); control --var noshare
          test_gast_schreib     the text is read only (E810: signal; E811: a store cannot reach it), ETXTBSY both ways, sticky bit;
                                control --var textrw
          test_gast_gross       E811 with 47 KB text and 51 KB of data: function pointers, switch, signals, floating point (fpemu),
                                sbrk; the same objects as E807 print the same; deep recursion
          test_gast_last        concurrent exec of a loading program, signals during the load, swapping of texts, no page and no
                                entry is lost; control --var txtleak
          test_gast_kopf        broken headers are refused, nothing is lost
          test_gast_umount      umount with a sticky text in core
          test_gast_ptrace      read/write of I and D, breakpoint in a shared text does not reach the other process
          test_gast_adb         adb: breakpoint, back trace and data of an E811 program, core file of one
          test_gast_swapvoll    swap area full with six shared texts, books of swapmap and coremap
          test_gast_yacc        yacc with the MEDIUM tables (E811) on a grammar that the SMALL tables do not hold
Kernel: $K1520_M3_KERNEL, else mutos-plus/disks/gebaut/mutos_1216.plus-m3-em1024; controls are built in the guest (or taken from
$K1520_PLUS_EM1024DIR/<variant>).  $M3_ARBEIT keeps the built programs.
"""
import os
import re
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
from test_plus_aout import _zahlen, bau as aoutbau  # noqa: E402,F401
from kernbau import uebersetzen  # noqa: E402
from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_e810 import _pad_s, _werkzeug  # noqa: E402
from test_plus_em1024 import _kern, _lauf  # noqa: E402
from test_plus_m2 import KOPF_C, SWAPB_C, _u_offsets  # noqa: E402

gast = pytest.mark.gast
GEBAUT = PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut"

# KOPF_C of M2 (proc table, coremap) plus the text table (export table version 4) and the sum of all managed memory
TEXT_C = KOPF_C + r"""
struct tx { int x_daddr; unsigned x_caddr, x_size; char *x_iptr; char x_count, x_ccount, x_flag; };
unsigned ntext, ttab, tsize;

topen()
{
	int x[14];
	unsigned w, p;

	kopen();
	kread(0x23C, (char *)&w, 2);
	kread(w + 2 + 22 * 2, (char *)&p, 2);
	kread(p, (char *)x, sizeof x);
	ntext = x[11];
	ttab = x[12];
	tsize = x[13];
}

tread(i, t)
struct tx *t;
{
	kread(ttab + i * tsize, (char *)t, sizeof *t);
	return (t->x_iptr != 0);
}

/* used entries of the text table */
tanz()
{
	struct tx t;
	int i, n;

	for (i = n = 0; i < ntext; i++)
		if (tread(i, &t))
			n++;
	return (n);
}

/* free clicks + pieces of the loaded processes + texts in core: constant as long as nothing is lost */
summe()
{
	struct pr q;
	struct tx t;
	int i, n;

	n = frei();
	for (i = 0; i < nproc; i++) {
		kread(tab + i * psize, (char *)&q, sizeof q);
		if (q.p_stat && q.p_stat != 5 && (q.p_flag & 1))
			n += q.p_size;
	}
	for (i = 0; i < ntext; i++)
		if (tread(i, &t) && t.x_ccount)
			n += t.x_size;
	return (n);
}

tzeig()
{
	struct tx t;
	int i;

	printf("texte %d\n", tanz());
	for (i = 0; i < ntext; i++)
		if (tread(i, &t))
			printf("text size %x count %d ccount %d flag %o daddr %d\n", t.x_size, t.x_count, t.x_ccount, t.x_flag, t.x_daddr);
}
"""

# `tz`: print the text table and whether a file can be opened for writing; `tz -m OCTAL FILE` is chmod (the floppy root has none)
TZ_C = TEXT_C + r"""
extern int errno;
main(argc, argv)
char **argv;
{
	int fd, m;
	char *p;

	if (argc > 3 && strcmp(argv[1], "-m") == 0) {
		for (p = argv[2], m = 0; *p; p++)
			m = m * 8 + *p - '0';
		exit(chmod(argv[3], m) < 0);
	}
	topen();
	tzeig();
	if (argc > 1) {
		fd = open(argv[1], 1);
		printf("oeffnen %d\n", fd < 0 ? errno : 0);
	}
}
"""

# teil: the program execs 8 copies of itself, which wait on a pipe; the parent looks at the tables
TEIL_C = TEXT_C + r"""
#define N 8
main(argc, argv)
char **argv;
{
	int go[2], rdy[2], i, k, st, gut, vor, mit;
	char c, a[8], b[8];
	struct pr q;
	int *txt, gleich;

	if (argc > 1) {		/* the copy: report, wait, go */
		write(atoi(argv[2]), "r", 1);
		read(atoi(argv[3]), &c, 1);
		exit(0);
	}
	topen();
	vor = summe();
	pipe(go);
	pipe(rdy);
	sprintf(a, "%d", rdy[1]);
	sprintf(b, "%d", go[0]);
	fflush(stdout);
	for (k = 0; k < N; k++)
		if (fork() == 0) {
			close(go[1]);
			execl(argv[0], argv[0], "k", a, b, 0);
			exit(1);
		}
	for (k = 0; k < N; k++)
		read(rdy[0], &c, 1);
	sleep(2);
	tzeig();
	pread(getpid(), &q);
	txt = q.p_textp;
	gleich = 0;
	for (i = 0; i < nproc; i++) {
		kread(tab + i * psize, (char *)&q, sizeof q);
		if (q.p_stat && q.p_textp == txt)
			gleich++;
	}
	printf("gleich %d\n", gleich);
	mit = summe();
	close(go[1]);
	close(go[0]);
	gut = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
	printf("gut %d\n", gut);
	printf("summe %d %d %d\n", vor, mit, summe());
	printf("ende\n");
}
"""

# wr: store into the text, ETXTBSY
WR_C = r"""
#include <stdio.h>
extern int errno;

f()
{
	return (42);
}

main(argc, argv)
char **argv;
{
	int st, fd, r;

	if (argc > 1)		/* just run */
		exit(0);
	fflush(stdout);
	if (fork() == 0) {
		*(int *)f = 0;
		r = f();
		printf("f %d\n", r);
		exit(0);
	}
	while (wait(&st) == -1)
		;
	printf("schreib sig %d\n", st & 0177);
	unlink("core");
	printf("f nachher %d\n", f());
	r = open(argv[0], 1);
	printf("open %d\n", r < 0 ? errno : 0);
	r = creat(argv[0], 0755);
	printf("creat %d\n", r < 0 ? errno : 0);
	/* a file that is open for writing is not executed */
	fd = open("kopie", 1);
	printf("kopie %d\n", fd >= 0);
	fflush(stdout);
	if (fork() == 0) {
		execl("kopie", "kopie", "x", 0);
		printf("exec %d\n", errno);
		exit(0);
	}
	while (wait(&st) == -1)
		;
	close(fd);
	printf("ende\n");
}
"""

# gross: big.c (data) + pad.o (text) + far.c (functions above the pad)
BIG_C = r"""
#include <stdio.h>
#include <signal.h>
int tab[] = { 3, 1, 4, 1, 5, 9, 2, 6 };
char *worte[] = { "alpha", "beta", "gamma" };
char gross[0xBB80];
int (*fkt[])() = { 0, 0 };

main(argc, argv)
char **argv;
{
	register unsigned i, s;
	extern int quadrat(), summe(), faenger(), sigs;
	extern char *sbrk();
	char *p;

	fkt[0] = quadrat;
	fkt[1] = summe;
	for (i = 0; i < 0xBB80; i++)
		gross[i] = i * 7 + (i >> 8);
	for (i = 0, s = 0; i < 8; i++)
		s += tab[i];
	printf("sum %d\n", s);
	for (i = 0; i < 3; i++)
		printf("word %s\n", worte[i]);
	for (i = 0; i < 2; i++)
		printf("fkt %d %d\n", i, (*fkt[i])(10 + i));
	for (i = 0; i < 8; i++)
		printf("fall %d %s\n", i, fall(i));
	signal(SIGINT, faenger);
	kill(getpid(), SIGINT);
	kill(getpid(), SIGINT);
	printf("sigs %d\n", sigs);
	gleit();
	p = sbrk(1500);
	for (i = 0; i < 1500; i++)
		p[i] = i;
	printf("heap %d\n", p[1499] & 0377);
	for (i = 0, s = 0; i < 0xBB80; i++)
		if (gross[i] != (char)(i * 7 + (i >> 8)))
			s++;
	printf("gross %d tief %d\n", s, tief(40));
	printf("ende\n");
}
"""
FAR_C = r"""
#include <signal.h>
int sigs;

quadrat(x)
{
	return (x * x);
}

summe(x)
{
	register i, s;

	for (i = s = 0; i <= x; i++)
		s += i;
	return (s);
}

char *
fall(i)
{
	switch (i) {
	case 0: return ("null");
	case 1: return ("eins");
	case 2: return ("zwei");
	case 3: return ("drei");
	case 4: return ("vier");
	case 5: return ("fuenf");
	case 6: return ("sechs");
	}
	return ("viele");
}

faenger()
{
	signal(SIGINT, faenger);
	sigs++;
}

gleit()
{
	double a, b;
	register i;

	a = 1.5;
	b = 0.25;
	for (i = 0; i < 200; i++) {
		a = a * 1.01 + b;
		b = b / 1.003 + 0.001;
	}
	printf("gleit %ld %ld\n", (long)(a * 100.0), (long)(b * 1000000.0));
}

tief(n)
{
	char f[100];

	f[0] = n;
	f[99] = n;
	if (n > 0)
		tief(n - 1);
	return (f[0] + f[99]);
}
"""
# `tie`: small data, deep recursion through 40 KB of stack with signals
TIE_C = r"""
#include <stdio.h>
#include <signal.h>
int sigs;
faenger()
{
	signal(SIGINT, faenger);
	sigs++;
}
tief(n)
{
	char f[300];

	f[0] = n;
	f[299] = n;
	if ((n & 15) == 0)
		kill(getpid(), SIGINT);
	if (n > 0)
		tief(n - 1);
	if (f[0] != (char)n || f[299] != (char)n) {
		printf("frame bad\n");
		exit(1);
	}
}
main()
{
	signal(SIGINT, faenger);
	tief(120);
	printf("tief ok %d\n", sigs);
}
"""

# last: many execs of the same loading file at once, signals during the load, swapping of texts
LAST_C = TEXT_C + r"""
#include <signal.h>
char puf[24000];

pruef(k)
{
	register unsigned i;

	for (i = 0; i < sizeof puf; i++)
		puf[i] = i * 3 + k;
	sleep(3);
	for (i = 0; i < sizeof puf; i++)
		if (puf[i] != (char)(i * 3 + k))
			return (0);
	return (quadrat(k) == k * k);
}

quadrat(x)
{
	return (x * x);
}

/* n copies of the files last0, last1 -> good ones */
runde(n)
{
	int k, st, gut;
	char a[8], f[8];

	fflush(stdout);
	for (k = 0; k < n; k++)
		if (fork() == 0) {
			sprintf(a, "%d", k);
			sprintf(f, "last%d", k & 1);
			execl(f, f, "k", a, 0);
			printf("exec %d\n", errno);
			exit(1);
		}
	gut = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
	return (gut);
}

extern int errno;

main(argc, argv)
char **argv;
{
	int k, st, pid, vor, weg, n, i, go[2], rdy[2], fds, loch;
	long kc;
	unsigned d;
	char a[8], b[8], f[8], c;
	struct tx t;

	if (argc > 1 && *argv[1] == 'k')
		exit(pruef(atoi(argv[2])) ? 0 : 1);
	if (argc > 1 && *argv[1] == 'w') {	/* a single copy that sleeps: its text is swapped out first */
		write(atoi(argv[2]), "r", 1);
		read(atoi(argv[3]), &c, 1);
		exit(quadrat(9) == 81 ? 0 : 1);
	}
	topen();
	vor = summe();
	printf("gleichzeitig %d\n", runde(2));
	printf("gleichzeitig %d\n", runde(8));
	/* signals while the text is being read */
	n = 0;
	for (d = 0; d < 24; d++) {
		fflush(stdout);
		if ((pid = fork()) == 0) {
			execl("last0", "last0", "k", "1", 0);
			exit(1);
		}
		for (i = 0; i < d * 4; i++)
			for (k = 0; k < 50; k++)
				;
		kill(pid, (d & 1) ? SIGINT : SIGKILL);
		while (wait(&st) == -1)
			;
		if (st & 0177)
			n++;
	}
	printf("abbrueche %d\n", n);
	printf("nach signalen texte %d\n", tanz());
	/* sleeping singles with their own text, then crowds: sched swaps the sleepers and their texts */
	pipe(go);
	pipe(rdy);
	sprintf(a, "%d", rdy[1]);
	sprintf(b, "%d", go[0]);
	fflush(stdout);
	for (k = 0; k < 4; k++)
		if (fork() == 0) {
			close(go[1]);
			sprintf(f, "solo%d", k);
			execl(f, f, "w", a, b, 0);
			exit(1);
		}
	for (k = 0; k < 4; k++)
		read(rdy[0], &c, 1);
	weg = 0;
	fflush(stdout);
	for (k = 0; k < 24; k++)
		if ((pid = fork()) == 0) {
			sprintf(a, "%d", k);
			sprintf(f, "last%d", k & 1);
			close(go[0]);
			close(go[1]);
			execl(f, f, "k", a, 0);
			printf("exec %d\n", errno);
			exit(1);
		}
		else if (pid < 0)
			printf("fork %d\n", errno);
	for (i = 0; i < 6; i++) {
		sleep(2);
		n = 0;
		for (k = 0; k < ntext; k++)
			if (tread(k, &t) && t.x_ccount == 0 && t.x_daddr)
				n++;
		if (n > weg)
			weg = n;
	}
	printf("ausgelagert %d\n", weg > 0);
	close(go[1]);
	close(go[0]);
	n = 0;
	while ((pid = wait(&st)) != -1)
		if (st == 0)
			n++;
		else
			printf("status %x\n", st);
	printf("last gut %d\n", n);
	printf("texte %d\n", tanz());
	printf("summe %d %d\n", vor, summe());
	printf("ende\n");
}
"""

# kopf: broken headers
KOPFH_C = TEXT_C + r"""
extern int errno;
int h[8];

fall(name, magic, text, data, bss, lang)
char *name;
unsigned text, data, bss, lang;
{
	int fd, st;
	register unsigned i;
	char z[256];

	h[0] = magic;
	h[1] = text;
	h[2] = data;
	h[3] = bss;
	h[7] = 1;
	fd = creat("kp", 0755);
	write(fd, (char *)h, sizeof h);
	for (i = 0; i < sizeof z; i++)
		z[i] = 0;
	for (i = 0; i < lang; i += 256)
		write(fd, z, 256);
	close(fd);
	fflush(stdout);
	if (fork() == 0) {
		execl("kp", "kp", 0);
		printf("%s %d\n", name, errno);
		exit(0);
	}
	while (wait(&st) == -1)
		;
	if (st)
		printf("%s status %x\n", name, st);
	unlink("core");
	unlink("kp");
}

main()
{
	int vor;

	topen();
	vor = summe();
	fall("leer", 0xE811, 0, 256, 0, 512);
	fall("schief", 0xE810, 100, 0, 0, 512);
	fall("kurz", 0xE811, 8000, 0, 0, 512);
	fall("kurzd", 0xE810, 4096, 4000, 0, 4096);
	fall("riesig", 0xE811, 0xFFFF, 0, 0, 512);
	fall("bss", 0xE811, 512, 0x8000, 0x8000, 0x8200);
	fall("voll", 0xE810, 4096, 0, 0xF000, 4096);
	printf("texte %d\n", tanz());
	printf("summe %d %d\n", vor, summe());
	printf("ende\n");
}
"""

# pt: ptrace on E811 and E810
PT_C = r"""
#include <stdio.h>
#include <signal.h>
extern int errno;
int marke = 4711;

ziel(x)
{
	return (x + 1);
}

kind()
{
	exit(ziel(6));
}

main(argc, argv)
char **argv;
{
	int pid, andere, st, altw, v, go[2];
	char c;

	if (argc > 2) {		/* a second, untraced process with the same text */
		read(atoi(argv[2]), &c, 1);
		exit(ziel(6));
	}
	if (argc > 1) {		/* traced */
		kind();
	}
	pipe(go);
	fflush(stdout);
	if ((andere = fork()) == 0) {
		char a[8];

		sprintf(a, "%d", go[0]);
		close(go[1]);
		execl(argv[0], argv[0], "a", a, 0);
		exit(99);
	}
	sleep(2);
	if ((pid = fork()) == 0) {
		ptrace(0, 0, 0, 0);
		execl(argv[0], argv[0], "t", 0);
		exit(98);
	}
	while (wait(&st) != pid)
		;
	printf("halt %d\n", st & 0177 ? (st >> 8) : -1);
	errno = 0;
	altw = ptrace(1, pid, ziel, 0);
	printf("lesen I %d D marke %d\n", errno, ptrace(2, pid, &marke, 0));
	v = ptrace(2, pid, &marke, 0);
	ptrace(5, pid, &marke, v + 1);
	printf("D neu %d errno %d\n", ptrace(2, pid, &marke, 0), errno);
	ptrace(4, pid, ziel, 0x7C06);		/* breakpoint word of adb */
	printf("I geschrieben %x errno %d\n", ptrace(1, pid, ziel, 0), errno);
	ptrace(7, pid, 1, 0);
	while (wait(&st) != pid)
		;
	printf("bpt %d\n", st >> 8);
	ptrace(4, pid, ziel, altw);
	printf("I zurueck %d\n", ptrace(1, pid, ziel, 0) == altw);
	ptrace(8, pid, 0, 0);
	while (wait(&st) != pid)
		;
	/* the other process runs the unchanged text */
	close(go[1]);
	while (wait(&st) != andere)
		;
	printf("andere %x\n", st);
	printf("eigen %d\n", ziel(1));
	printf("ende\n");
}
"""

# swap area full with shared texts: `swm` starts processes of the programs sw0..sw5 (E810/E811, five texts with one user, the
# others share sw0) until some are out; books of swapmap (images of swapped processes and text copies) and coremap (M2 program)
_SWM = TEXT_C + SWAPB_C[len(KOPF_C):].split("kind(nr, rep, go)")[0]
_SWM = _SWM.replace("\tfd = open(\"/dev/rrk2\", 0);", """\ttxt = 0;
	for (i = 0; i < ntext; i++)
		if (tread(i, &x)) {
			if (x.x_daddr) {
				txt += (x.x_size + 1) / 2;		/* ctod: 2 clicks a block */
				ueber += marke(x.x_daddr, (x.x_size + 1) / 2);
			}
			if (x.x_ccount)
				geladen += x.x_size;
		}
	fd = open("/dev/rrk2", 0);""").replace("\t\td = W(OFF_TSIZE) + W(OFF_DSIZE);", "\t\td = W(OFF_DSIZE);") \
    .replace("\t\tsp = W(W(OFF_AR0) - 0xFC00 + 16);\n", """\t\tsp = W(OFF_AR0) - 0xFC00 + 16;
\t\tif (sp > 1022) {\n\t\t\tfprintf(stderr, "bad ar0 %x pid %d blk %u flag %o\\n", W(OFF_AR0), q.p_pid, q.p_addr, q.p_flag);
\t\t\tueber++;\n\t\t\tcontinue;\n\t\t}\n\t\tsp = W(sp);\n""") \
    .replace('printf("bilanz swap %u %u %u core %u %u\\n", fr, bild, ueber, frei(), geladen);',
             'printf("bilanz swap %u %u %u core %u %u text %u\\n", fr, bild, ueber, frei(), geladen, txt);') \
    .replace("\tstruct pr q;\n\tstatic unsigned m[124];", "\tstruct pr q;\n\tstruct tx x;\n\tstatic unsigned m[124];") \
    .replace("int i, fd;\n\n\tfor (i = 0; i <= SWAPW", "int i, fd;\n\tunsigned txt;\n\n\tfor (i = 0; i <= SWAPW")
_DRAUSSEN = SWAPB_C[SWAPB_C.index("/* children that are swapped out"):SWAPB_C.index("zeig(t)") if "zeig(t)" in SWAPB_C
                    else SWAPB_C.rindex("main()")]
SWP_C = _SWM + _DRAUSSEN + r"""
#define NSW	40
#define BALLAST	24576	/* a positive int: the argument of sbrk() */

extern int errno;

/* the copy: sw? k number report-fd wait-fd */
kind(nr, w, r)
{
	char c, *p;
	int i, st, bad;

	for (i = 0; i < 1500; i++)
		dat[i] = nr + i;
	if ((int)(p = sbrk(BALLAST)) == -1) {
		write(w, "x", 1);	/* the parent waits for one character of each child */
		exit(errno == 12 ? 2 : 3);
	}
	for (i = 0; i < BALLAST; i += 256)
		p[i] = i >> 8;
	write(w, "r", 1);
	read(r, &c, 1);
	p = sbrk(8192);		/* expand with memory and swap full */
	if ((int)p == -1)
		exit(errno == 12 ? 2 : 3);
	for (i = 0; i < 8192; i += 256)
		p[i] = i >> 8;
	chdir("/tmp");		/* a core of a child must not replace one of the parent */
	bad = !tief(8);
	if (nr % 3 == 0) {
		if ((i = fork()) == 0)
			exit(0);
		if (i != -1)
			wait(&st);
	}
	for (i = 0; i < 1500; i++)
		if (dat[i] != (char)(nr + i))
			bad = 1;
	exit(bad);
}

main(argc, argv)
char **argv;
{
	int rep[2], go[2], i, n, st, ok, segv, nomem, rest, aus;
	char c, f[8], a[8], b[8], d[8];

	if (argc > 1)
		kind(atoi(argv[2]), atoi(argv[3]), atoi(argv[4]));
	topen();
	if (!suche()) {
		printf("swapmap not found\n");
		exit(1);
	}
	bilanz();
	pipe(rep);
	pipe(go);
	aus = 0;
	for (n = 0; n < NSW && aus < 2; n++) {
		fflush(stdout);
		if ((kid[n] = fork()) == 0) {
			close(go[1]);
			sprintf(f, "sw%d", n < 5 ? n + 1 : 0);	/* five texts with one user: the oldest go out first */
			sprintf(a, "%d", n);
			sprintf(b, "%d", rep[1]);
			sprintf(d, "%d", go[0]);
			execl(f, f, "k", a, b, d, 0);
			write(rep[1], "x", 1);
			exit(2);
		}
		if (kid[n] == -1)
			break;
		read(rep[0], &c, 1);
		aus = draussen(n + 1);
		fprintf(stderr, "s%d:%d ", n, aus);	/* progress on the console: no lines, output stops after a page until a key is hit */
	}
	bilanz();
	printf("voll %d out %d\n", n, aus);
	fflush(stdout);
	for (i = 0; i < n; i++)
		write(go[1], "g", 1);
	ok = segv = nomem = rest = 0;
	while (wait(&st) != -1) {
		fprintf(stderr, "w%d ", st);
		if (st == 0)
			ok++;
		else if ((st & 0177) == 11)
			segv++;
		else if (st == 2 << 8 || (st & 0177) == 9)
			nomem++;
		else
			rest++;
	}
	fprintf(stderr, "\n");		/* the marker of the test script starts on a new line */
	printf("ende %d ok %d segv %d nomem %d rest %d\n", n, ok, segv, nomem, rest);
	sleep(10);
	bilanz();
}
"""

# programs built in the guest: name -> (objects, link kind); kind: 7 = E807, 0 = E810, 1 = E811
QUELLEN = {"swp": _u_offsets(SWP_C), "tz": TZ_C, "teil": TEIL_C, "wr": WR_C, "big": BIG_C, "far": FAR_C, "tie": TIE_C, "last": LAST_C, "kopfh": KOPFH_C,
           "pt": PT_C}
PADS = {"pbig": 45056, "plast": 28672, "psolo": 8192, "psw": 4096}
BAUTEN = {
    "tz": ("tz", 7), "teil10": ("teil", 0), "teil11": ("teil", 1), "wr10": ("wr", 0), "wr11": ("wr", 1), "ref": ("big far", 7),
    "big11": ("big pbig far", 1), "big10": ("big pbig far", 0), "tie11": ("tie", 1), "tie10": ("tie", 0),
    "last0": ("last plast", 1), "last1": ("last plast", 0), "solo0": ("last psolo", 1), "solo1": ("last psolo", 0),
    "solo2": ("last psolo", 1), "solo3": ("last psolo", 0), "kopfh": ("kopfh", 7), "pt10": ("pt", 0), "pt11": ("pt", 1),
    "swm": ("swp", 7), "sw0": ("swp psw", 1), "sw1": ("swp psw", 0), "sw2": ("swp psw", 1), "sw3": ("swp psw", 0),
    "sw4": ("swp psw", 1), "sw5": ("swp psw", 0),
    "kcf": ("kcf", 7),
}
ART = {7: "", 0: "-n", 1: "-i"}
ERWARTET_BIG = None


@pytest.fixture(scope="module")
def bau(tmp_path_factory):
    hdrun = _werkzeug()
    wurzel = os.environ.get("M3_ARBEIT") or str(tmp_path_factory.mktemp("m3"))
    fertig = os.path.join(wurzel, "fertig")
    fehlt = [n for n in BAUTEN if not os.path.isfile(os.path.join(fertig, n))]
    if fehlt:
        objs = sorted({o for n in fehlt for o in BAUTEN[n][0].split()})
        dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes()}
        b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1"]
        for o in objs:
            if o == "kcf":      # plan 71 C7: switches the disk cache off (imported here: test_plus_m4c imports this module)
                from test_plus_m4c import KCFREI_C
                dateien["b/kcf.c"] = KCFREI_C
                b.append("cd /b && cc -O -c kcf.c >/tmp/cc_kcf.log 2>&1")
            elif o in QUELLEN:
                dateien["b/%s.c" % o] = QUELLEN[o]
                b.append("cd /b && cc -O -c %s.c >/tmp/cc_%s.log 2>&1" % (o, o))
            else:
                dateien["b/%s.s" % o] = _pad_s(PADS[o]).replace("pad_ module", "%s_ module" % o) \
                    .replace("end pad_", "end %s_" % o).replace("_pad", "_%s" % o)
                b.append("cd /b && as -u -o %s.o %s.s >/tmp/as.log 2>&1" % (o, o))
        for n in fehlt:
            objekte, art = BAUTEN[n]
            b.append("cd /b && /tmp/ldn %s -X /usr/lib/crt0.o -o /tmp/%s %s -lc" % (ART[art], n,
                                                                                 " ".join(o + ".o" for o in objekte.split())))
        erg = uebersetzen(os.path.join(wurzel, "bau"), dateien, b, fehlt)
        assert all(erg[n] is not None for n in fehlt), fehlt
        os.makedirs(fertig, exist_ok=True)
        for n in fehlt:
            with open(os.path.join(fertig, n), "wb") as f:
                f.write(erg[n])
    aus = {}
    for n in BAUTEN:
        with open(os.path.join(fertig, n), "rb") as f:
            aus[n] = f.read()
    return aus


def _neu():
    k = os.environ.get("K1520_M3_KERNEL") or str(GEBAUT / "mutos_1216.plus-m3-em1024")
    if not os.path.isfile(k):
        pytest.skip("kernel %s missing" % k)
    return k


def _variante(tmp_path, var):
    return os.path.join(_kern(tmp_path, var), "mutos_1216")


def _gast(tmp_path, kern, bau, programme, befehle, rueck=("out",), frist=3_000_000_000, ohne_kc=False):
    """run the commands (cwd /mnt, output to /tmp/out) with the built programs on /mnt; ohne_kc: the disk cache is switched off
    first (plan 71 C7: tests that add up coremap and the processes, between which the cache would grow or give pages back)"""
    if ohne_kc:
        programme, befehle = list(programme) + ["kcf"], ["./kcf"] + befehle
    erg, aus, log = _lauf(tmp_path, kern, befehle, list(rueck), quellen={n: bau[n] for n in programme}, ausfuehrbar=list(programme),
                          frist=frist)
    t = (erg.get("out") or b"").decode("latin-1")
    assert not aus["haenger"], (aus["haenger"], t, log[-3000:])
    assert "panic" not in log, (t, log[-3000:])
    return t


def _teil(t):
    m = re.search(r"texte (\d+)\n((?:text .*\n)*)gleich (\d+)\ngut (\d+)\nsumme (\d+) (\d+) (\d+)\nende", t)
    assert m, t
    return m


@gast
@pytest.mark.parametrize("name", ["teil10", "teil11"])
def test_gast_teilen(tmp_path, bau, name):
    _need()
    t = _gast(tmp_path, _neu(), bau, [name], ["./%s >/tmp/out 2>&1" % name], ohne_kc=True)
    m = _teil(t)
    assert m.group(1) == "1" and re.search(r"count 9 ccount 9 ", m.group(2)) and m.group(3) == "9" and m.group(4) == "8", t
    assert m.group(5) == m.group(7) and m.group(5) == m.group(6), t       # nothing lost, the sum holds while they run


@gast
def test_gast_teilen_gegenprobe(tmp_path, bau):
    _need()
    t = _gast(tmp_path, _variante(tmp_path, "noshare"), bau, ["teil11"], ["./teil11 >/tmp/out 2>&1"])
    m = _teil(t)
    assert int(m.group(1)) == 9 and m.group(3) == "1", t


def _wr_befehle(n):
    # all in /mnt: the root disk of the floppy run has no cp, chmod, echo or true; `kopie` is a second copy of the program
    return ["./%s >/tmp/out 2>&1" % n, "./tz %s >>/tmp/out 2>&1" % n,
            "./tz -m 1755 %s" % n, "./%s x" % n, "./tz >>/tmp/out 2>&1", "./tz %s >>/tmp/out 2>&1" % n, "./tz >>/tmp/out 2>&1"]


def _wr(tmp_path, kern, bau, name):
    programme = [name, "tz", "kopie"]
    erg, aus, log = _lauf(tmp_path, kern, _wr_befehle(name), ["out"], quellen={name: bau[name], "tz": bau["tz"], "kopie": bau[name]},
                          ausfuehrbar=programme)
    t = (erg.get("out") or b"").decode("latin-1")
    assert not aus["haenger"] and "panic" not in log, (aus["haenger"], t, log[-3000:])
    return t


@gast
@pytest.mark.parametrize("name", ["wr10", "wr11"])
def test_gast_schreib(tmp_path, bau, name):
    _need()
    t = _wr(tmp_path, _neu(), bau, name)
    if name == "wr10":
        assert "schreib sig 11" in t, t
    else:       # separate spaces: the store goes to data (or faults), never into the code
        assert re.search(r"(f 42\n.*schreib sig 0)|schreib sig 11", t, re.S), t
    assert "f nachher 42\nopen 26\ncreat 26\nkopie 1\nexec 26\nende\n" in t, t
    rest = t.split("ende\n", 1)[1]
    # after the end the file is writable again; a sticky text stays (on the swap device) after the program ended; opening its
    # file for writing releases it (V7 access(): xrele)
    m = re.match(r"texte 0\noeffnen 0\ntexte 1\ntext size \w+ count 0 ccount 0 flag (?:0|40) daddr ([1-9]\w*)\ntexte 1\n"
                 r"text size .*\noeffnen 0\ntexte 0\n$", rest)
    assert m, t


@gast
def test_gast_schreib_gegenprobe(tmp_path, bau):
    _need()
    t = _wr(tmp_path, _variante(tmp_path, "textrw"), bau, "wr10")
    assert "schreib sig 11" not in t, t


@gast
def test_gast_gross(tmp_path, bau):
    _need()
    k = _neu()
    n = ["ref", "big11", "big10", "tie11", "tie10"]
    erg, aus, log = _lauf(tmp_path, k, ["./ref >/tmp/oref 2>&1", "./big11 >/tmp/obig11 2>&1",
                                        "sh -c ./big10 >/tmp/obig10 2>&1 || cat /dev/null", "./tie11 >/tmp/otie11 2>&1",
                                        "./tie10 >/tmp/otie10 2>&1"],
                          ["o" + x for x in n], quellen={x: bau[x] for x in n}, ausfuehrbar=n)
    t = {x: (erg.get("o" + x) or b"").decode("latin-1") for x in n}
    assert not aus["haenger"] and "panic" not in log, (aus["haenger"], t)
    ref, big, rest = t["ref"], t["big11"], t["big10"] + t["tie11"] + t["tie10"]
    assert ref == big and ref.rstrip().endswith("ende"), t
    for z in ("sum 31", "word gamma", "fkt 0 100", "fkt 1 66", "fall 6 sechs", "fall 7 viele", "sigs 2", "heap 219", "gross 0 tief 80"):
        assert z in big.split("\n"), (z, t)
    assert re.search(r"gleit [1-9]\d+ [1-9]\d+", big), t
    assert "too big" in rest and rest.count("tief ok 8") == 2, t                # E810: text + data do not fit one space


@gast
def test_gast_last(tmp_path, bau):
    _need()
    namen = ["kopfh", "last0", "last1", "solo0", "solo1", "solo2", "solo3"][1:]
    t = _gast(tmp_path, _neu(), bau, namen, ["./last0 >/tmp/out 2>&1"], ohne_kc=True)
    assert "gleichzeitig 2\ngleichzeitig 8\n" in t, t
    m = re.search(r"abbrueche (\d+)\nnach signalen texte (\d+)\n((?:fork 12\n)*)ausgelagert (\d)\nlast gut (\d+)\ntexte (\d+)\nsumme (\d+) (\d+)\nende", t)
    assert m, t
    assert int(m.group(1)) > 0 and m.group(2) == "1" and m.group(4) == "1", t       # the parent's own text only
    # 4 single copies and 24 more; a fork may get ENOMEM (no memory and no swap), every process that started is good
    assert int(m.group(5)) + m.group(3).count("fork") == 28 and "status" not in t, t
    assert m.group(6) == "1" and m.group(7) == m.group(8), t


@gast
def test_gast_last_gegenprobe(tmp_path, bau):
    _need()
    namen = ["last0", "last1", "solo0", "solo1", "solo2", "solo3"]
    erg, aus, log = _lauf(tmp_path, _variante(tmp_path, "txtleak"), ["./last0 >/tmp/out 2>&1"], ["out"],
                          quellen={n: bau[n] for n in namen}, ausfuehrbar=namen)
    t = (erg.get("out") or b"").decode("latin-1")
    m = re.search(r"summe (\d+) (\d+)", t)
    assert not m or m.group(1) != m.group(2), t


@gast
def test_gast_kopf(tmp_path, bau):
    _need()
    t = _gast(tmp_path, _neu(), bau, ["kopfh"], ["./kopfh >/tmp/out 2>&1"], ohne_kc=True)
    assert t.split("\n")[:9] == ["leer 8", "schief 8", "kurz 8", "kurzd 8", "riesig 8", "bss 12", "voll 12", "texte 0",
                                 t.split("\n")[8]], t
    m = re.search(r"summe (\d+) (\d+)\nende", t)
    assert m and m.group(1) == m.group(2), t


@gast
def test_gast_umount(tmp_path, bau):
    """a sticky text stays in core after the program; umount frees it (xumount); a running one keeps the file system busy"""
    _need()
    t = _gast(tmp_path, _neu(), bau, ["wr11", "tz"],
              ["./tz -m 1755 wr11", "./wr11 x", "./tz >/tmp/out 2>&1", "cat tz >/tmp/tz", "./tz -m 755 /tmp/tz",
               "cd /tmp; /etc/umount /dev/rk3 >>out 2>&1; ./tz >>out 2>&1; /etc/mount /dev/rk3 /mnt >/dev/null; cd /mnt"])
    assert re.match(r"texte 1\ntext size \w+ count 0 ccount 0 ", t) and t.rstrip().endswith("texte 0"), t
    assert "busy" not in t.lower(), t


@gast
@pytest.mark.parametrize("name", ["pt10", "pt11"])
def test_gast_ptrace(tmp_path, bau, name):
    _need()
    t = _gast(tmp_path, _neu(), bau, [name], ["./%s >/tmp/out 2>&1" % name])
    soll = ["halt 5", "lesen I 0 D marke 4711", "D neu 4712 errno 0", "I geschrieben 7C06 errno 0", "bpt 5", "I zurueck 1",
            "andere 700", "eigen 2", "ende"]
    assert t.split("\n")[:len(soll)] == soll, t


# yacc with the V7 size class MEDIUM does not fit one 64 KB segment (text+data+bss 78 KB): it runs as E811
def _grammatik(n=110):
    t = ["%token A B C D E F G H I J", "%%", "s : " + "\n  | ".join("n%d" % i for i in range(n)), "  ;"]
    for i in range(n):
        t.append("n%d : %s ;" % (i, " ".join("ABCDEFGHIJ"[int(z)] for z in "%03d" % i)))
    return "\n".join(t) + "\n"


@pytest.fixture(scope="module")
def yaccbau(tmp_path_factory):
    """-> {"yaccS": E807 binary with SMALL tables, "yaccM": E811 with MEDIUM, "yaccpar": text}"""
    hdrun = _werkzeug()
    wurzel = os.environ.get("M3_ARBEIT") or str(tmp_path_factory.mktemp("m3y"))
    fertig = os.path.join(wurzel, "fertig")
    quelle = pfade.pfad("userspace", "ergaenzung", "yacc", system="plus")
    namen = ["yaccS", "yaccM"]
    if not all(os.path.isfile(os.path.join(fertig, n)) for n in namen):
        files = (quelle / "files").read_text(encoding="latin-1").replace('"/v7/lib/yaccpar"', '"yaccpar"')
        assert "# define SMALL" in files
        dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes()}
        b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1"]
        for n, klasse, art in (("yaccS", "SMALL", ""), ("yaccM", "MEDIUM", "-i")):
            for f in ("y1.c", "y2.c", "y3.c", "y4.c", "dextern"):
                dateien["%s/%s" % (n, f)] = (quelle / f).read_bytes()
            dateien["%s/files" % n] = files.replace("# define SMALL", "# define " + klasse)
            # without -O: cc -O of y1.c with the MEDIUM tables did not end within 40 minutes in the guest (not looked into)
            b.append("cd /%s && cc -c y1.c y2.c y3.c y4.c >/tmp/cc_%s.log 2>&1" % (n, n))
            b.append("cd /%s && /tmp/ldn %s -s -X /usr/lib/crt0.o -o /tmp/%s y1.o y2.o y3.o y4.o -lc" % (n, art, n))
        erg = uebersetzen(os.path.join(wurzel, "bauy"), dateien, b, namen)
        assert all(erg[n] is not None for n in namen), namen
        os.makedirs(fertig, exist_ok=True)
        for n in namen:
            with open(os.path.join(fertig, n), "wb") as f:
                f.write(erg[n])
    aus = {"yaccpar": (quelle / "yaccpar").read_bytes()}
    for n in namen:
        with open(os.path.join(fertig, n), "rb") as f:
            aus[n] = f.read()
    return aus


@gast
def test_gast_yacc(tmp_path, yaccbau):
    _need()
    quellen = dict(yaccbau, **{"g.y": _grammatik()})
    erg, aus, log = _lauf(tmp_path, _neu(), ["./yaccS g.y >/tmp/klein 2>&1 || cat /dev/null", "./yaccM g.y >/tmp/out 2>&1",
                                             "cat y.tab.c >/tmp/tab"], ["klein", "out", "tab"], quellen=quellen,
                          ausfuehrbar=["yaccS", "yaccM"])
    t = {n: (erg.get(n) or b"").decode("latin-1") for n in ("klein", "out", "tab")}
    assert not aus["haenger"] and "panic" not in log, (aus["haenger"], t)
    assert "too many nonterminals" in t["klein"], t
    assert "error" not in t["out"] and "yyparse" in t["tab"], t["out"]


# adb on an E811 program: breakpoint in the shared text, registers, back trace, data; a core file with separate spaces
ADB811 = """main?4i
summe:b
:r x yz >run_ad
$c
zahlen/8d
summe:d
:c
$q
"""


@gast
def test_gast_adb(tmp_path, aoutbau):
    _need()
    namen = ["p811", "a811", "adb"]
    erg, aus, log = _lauf(tmp_path, _neu(), ["./adb p811 <cmds >/tmp/out 2>&1", "cat run_ad >/tmp/dbg",
                                             "sh -c ./a811 >/tmp/ab 2>&1 || cat /dev/null", "./adb a811 core <cmdsc >/tmp/core"],
                          ["out", "dbg", "core"], quellen=dict({n: aoutbau[n] for n in namen}, cmds=ADB811, cmdsc="v/d\n$q\n"),
                          ausfuehrbar=namen)
    t = {n: (erg.get(n) or b"").decode("latin-1") for n in ("out", "dbg", "core")}
    assert not aus["haenger"] and "panic" not in log, (aus["haenger"], t)
    assert "breakpoint" in t["out"] and "_summe" in t["out"] and _zahlen(t["out"]), t["out"]
    assert "sum 31 zz 1" in t["dbg"] and "arg yz" in t["dbg"], t
    assert "4711" in t["core"] and "bad core" not in t["core"], t["core"]


def _swapvoll(tmp_path, kern, bau):
    namen = ["swm"] + ["sw%d" % i for i in range(6)]
    t = _gast(tmp_path, kern, bau, namen, ["./swm >/tmp/out"], frist=24_000_000_000, ohne_kc=True)     # swapping on floppy is slow
    z = [tuple(map(int, x)) for x in
         re.findall(r"(?m)^bilanz swap (\d+) (\d+) (\d+) core (\d+) (\d+) text (\d+)", t)]
    return t, z


def _bilanz_gut(z):
    assert len(z) == 3, z
    for fr, bild, ueber, frei, geladen, text in z:
        assert fr + bild + text == 244 and ueber == 0 and frei + geladen == z[0][3] + z[0][4], z


@gast
def test_gast_swapvoll(tmp_path, bau):
    """the swap area full with shared texts: no panic, no hang, nothing lost"""
    _need()
    t, z = _swapvoll(tmp_path, _neu(), bau)
    m = re.search(r"ende (\d+) ok (\d+) segv (\d+) nomem (\d+) rest 0", t)
    assert m and int(m.group(2)) > 0 and sum(map(int, m.groups()[1:])) == int(m.group(1)), t
    _bilanz_gut(z)
    assert z[1][5] > 0, t       # texts were on the swap device while the load was on


@gast
def test_gast_swapvoll_gegenprobe(tmp_path, bau):
    """control: a kernel that keeps the swap copy of a dropped text"""
    _need()
    t, z = _swapvoll(tmp_path, _variante(tmp_path, "txtswl"), bau)
    with pytest.raises(AssertionError):
        _bilanz_gut(z)
