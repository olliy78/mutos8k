/* kfq.c -- Plan 64 U2/U3: the floating point emulation of the mutos-plus kernel (kernel/plus/fpemu.s) from a user program.
 *
 * The floating point instructions (extended instructions of the Z8001) are executed as data words (WV-like, the C compiler of the guest cannot compile
 * floating point constants yet): kfq1.s holds a code block that kfq.c copies into a data buffer, patches with the instruction under test and calls.
 * Every case starts with random FP registers, `user`, CPU registers, flags and operand memory; after the instruction the registers, flags, FP state
 * and memory are hashed into one line "name index status hash".  The expected lines come from the model (tools/plus/fptest.py, tools/plus/fpmodell.py)
 * -- the case generator below (LCG, gdbl, gflt, the kinds) exists a second time in Python and must be changed in both places.
 * status: 0 = done, 4 SIGINS, 8 SIGFPT, 10 SIGBUS (the signal is caught, the state is dumped and hashed: nothing may have changed).
 * Further checks: ordinary odd word access, FP state in fork / exec / process switch.
 * Run as /mnt/kfq (it calls itself with an argument after exec).
 */
#include <stdio.h>
#include <signal.h>

extern qstub(), qset(), qdump(), qlong();
extern int errno;

extern unsigned qin[], qout[], qreg[], qrego[], qflg;	/* in kfq1.s (BSS): external arrays cannot be addressed from the extended instructions */
unsigned qmem[12];
unsigned code[96];
long seed;
int env[3];		/* jmp_buf of the MUTOS libc: 3 words (return address, sp, fp) */
int sig;
int dbg, quiet;		/* debug: print the details of the last case */

#define NCASE	1500
#define NRAW	300
#define NOP	0x8D07

unsigned rnd()
{
	seed = seed * 69069L + 1;
	return (unsigned)((seed >> 16) & 0xFFFFL);
}

int rn(n)
int n;
{
	return (int)(rnd() & 0x7FFF) % n;
}

/* one random double (4 words), classes as in tools/plus/fptest.py */
gdbl(w)
unsigned *w;
{
	int c, e, i;
	unsigned s, m;

	c = rn(8);
	if (c == 0) {
		w[0] = (rnd() & 1) << 15;
		w[1] = 0; w[2] = 0; w[3] = 0;
		return;
	}
	if (c == 1) {
		for (i = 0; i < 4; i++)
			w[i] = rnd();
		return;
	}
	if (c <= 4)
		e = 1003 + rn(41);
	else if (c == 5)
		e = 895 + rn(260);
	else if (c == 6)
		e = 897 + rn(254);
	else
		e = 1 + rn(2046);
	s = rnd() & 0x8000;
	m = rnd() & 15;
	w[0] = s | (e << 4) | m;
	w[1] = rnd();
	if (c == 5) {
		w[2] = (rnd() & 0xE000) | 0x1000;
		w[3] = (rn(4) == 0);
	} else if (c == 6) {
		w[2] = rnd() & 0xE000;
		w[3] = 0;
	} else {
		w[2] = rnd();
		w[3] = rnd();
	}
}

/* one random float (2 words) */
gflt(w)
unsigned *w;
{
	int c, e;
	unsigned s, m;

	c = rn(8);
	if (c == 0)
		e = 0;
	else if (c <= 2)
		e = 255;
	else
		e = 1 + rn(254);
	s = rnd() & 0x8000;
	m = rnd() & 0x7F;
	w[0] = s | (e << 7) | m;
	w[1] = rnd();
}

int ins[3];
int nw;
int fkind, fsub;	/* group mode: forced instruction kind and forced sub-choice (operation / direction), -1 = random */
int skipreg;	/* register that holds an operand address (form @Rn): not hashed */

/* memory operand: form 0 @Rn, 1 DA, 2 x(Rn); EA = qmem + 0..8 (odd too).  There is no unmapped address in a MUTOS process (the whole 64 KB segment is
 * mapped without limits; a store above the break lands in other memory), so SIGBUS cannot be provoked from here: the host harness tests that path */
mem(w0, b, w1)
int w0, b, w1;
{
	int form, n, ea, u;

	form = rn(3);
	n = 1 + rn(14);
	u = rn(4);
	if (u == 0)
		ea = (int)qmem + 8 + rn(2);	/* the float of the test memory */
	else
		ea = (int)qmem + rn(9);
	ins[1] = w1;
	if (form == 0) {
		qreg[n] = ea;
		skipreg = n;
		ins[0] = 0x0F00 + (n << 4) + b;
		nw = 2;
	} else if (form == 1) {
		ins[0] = 0x4F00 + b;	/* (cc -O turned `0x4F00 | b` into b) */
		ins[2] = ea;
		nw = 3;
	} else {
		ins[0] = 0x4F00 + (n << 4) + b;
		ins[2] = ea - qreg[n];
		nw = 3;
	}
}

pick(m)
int m;
{
	if (fsub >= 0)
		return fsub;
	return rn(m);
}

/* choose and encode one instruction of the "kinds" (plan 64 section 4 of the test) */
gins()
{
	int k, a, b, c, op, f, n;

	if (fkind >= 0)
		k = fkind;
	else
		k = rn(19);
	a = rn(8);
	b = rn(8);
	nw = 2;
	ins[2] = NOP;
	skipreg = 0;
	switch (k) {
	case 0: ins[0] = 0x8E04 + (a << 4); ins[1] = 0x8000 + (b << 8); break;		/* fld */
	case 1: ins[0] = 0x8E04 + (a << 4); ins[1] = 0x8090 + (b << 8); break;		/* fneg */
	case 2: ins[0] = 0x8E04 + (a << 4); ins[1] = 0; break;				/* fclr */
	case 3: ins[0] = 0x8E00 + (a << 4); ins[1] = 0x4020 + (b << 8); break;		/* fcpfx */
	case 4: ins[0] = 0x8E00 + (a << 4); ins[1] = 0x0020; break;			/* fcpzx */
	case 5: ins[0] = 0x8E04; ins[1] = 0xC640 + (2 * rn(4)); break;			/* fsetmode */
	case 6: c = 2 * rn(7); ins[0] = 0x8F50; ins[1] = 0xC001 + (c << 8); break;	/* fldctl rr,user */
	case 7: c = 2 * rn(7); ins[0] = 0x8F58; ins[1] = 0xC001 + (c << 8); break;	/* fldctl user,rr */
	case 8: f = pick(2); mem(0, 4, (f ? 0x8003 : 0x8001) + (a << 8)); break;		/* fldd / flds load */
	case 9: f = pick(2); mem(0, 0xC, (f ? 0x8003 : 0x8001) + (a << 8)); break;	/* fldd / flds store */
	case 10: f = pick(2); mem(0, 4, (f ? 0x8093 : 0x8091) + (a << 8)); break;	/* fnegd / fnegs */
	case 11: op = pick(4); mem(0, 4, 0x4083 + (op << 4) + (a << 8)); break;		/* faddd .. fdivd (U3) */
	case 12: op = pick(4); mem(0, 4, 0x4081 + (op << 4) + (a << 8)); break;		/* fadds .. fdivs (U3) */
	case 13: op = pick(4); ins[0] = 0x8E04 + (a << 4); ins[1] = 0x4080 + (op << 4) + (b << 8); break;	/* fadd f,f (U3) */
	case 14: n = 2 * rn(7); f = pick(2); ins[0] = 0x8F00 + (a << 4) + (f ? 8 : 0); ins[1] = 0x8021 + (n << 8); break;	/* fldil (U3) */
	case 15: n = 4 * rn(3); f = pick(2); ins[0] = 0x8F00 + (a << 4) + (f ? 8 : 0); ins[1] = 0x8023 + (n << 8); break;	/* fldiq (U3) */
	case 16: ins[0] = 0x8E04 + (a << 4); ins[1] = 0x80A0 + (b << 8); break;		/* an unknown function of the class: SIGINS */
	case 17: ins[0] = 0x8E24 + (a << 4); ins[1] = 0xC031 + (b << 8); break;		/* fsettrap: SIGINS */
	case 18: ins[0] = 0x8E04 + (a << 4); ins[1] = 0x80D0 + (b << 8); break;		/* SIGINS */
	}
}

/* raw instruction words of the families 8E 8F 0E 4E (no memory forms: nothing can be written by accident) */
graw()
{
	static int hs[4];
	int h;

	hs[0] = 0x8E; hs[1] = 0x8F; hs[2] = 0x0E; hs[3] = 0x4E;
	h = hs[rn(4)];
	ins[0] = (h << 8) | (rnd() & 0xFF);
	ins[1] = rnd();
	ins[2] = rnd();
	nw = 2 + (h == 0x4E);
	if (h == 0x4E)
		nw = 3;
}

handler(s)
int s;
{
	sig = s;
	qlong(env, 1);	/* not longjmp: it walks the frame chain from r14, and r14 holds a random test value here */
}

long h;

mix(w)
unsigned w;
{
	h = (h << 5) | ((h >> 27) & 31L);
	h ^= (long)w;
}

/* run the instruction ins[0..nw-1] with the state generated for it, print and hash the result */
runcase(name, idx, raw)
char *name;
int idx, raw;
{
	int i, st;
	unsigned f;

	for (i = 0; i < 8; i++)
		gdbl(&qin[4 * i]);
	i = rn(4);
	qin[32] = 0;
	qin[33] = (i == 0) ? 2 : (i == 1) ? 0 : (i == 3) ? 6 : 0;
	if (i == 2) {
		qin[32] = rnd();
		qin[33] = rnd();
	}
	qin[34] = 0; qin[35] = 0;
	for (i = 1; i < 15; i++)
		qreg[i] = rnd();
	qreg[0] = 0; qreg[15] = 0;
	gdbl(&qmem[0]);
	gflt(&qmem[4]);
	for (i = 6; i < 12; i++)
		qmem[i] = rnd();
	f = rn(16);
	skipreg = 0;
	if (raw)
		graw();
	else
		gins();
	copy(code, (unsigned *)qstub, (char *)qset - (char *)qstub);
	for (i = 0; i < 40 && !(code[i] == 0x8D01 && code[i + 1] == NOP && code[i + 2] == NOP && code[i + 3] == NOP); i++)
		;
	if (i == 40) {
		printf("FAIL: stub layout\n");
		exit(1);
	}
	code[i] = 0x8D01 + (f << 4);
	code[i + 1] = ins[0]; code[i + 2] = ins[1]; code[i + 3] = (nw == 3) ? ins[2] : NOP;
	for (i = 0; i < 36; i++)
		qout[i] = 0;
	for (i = 0; i < 16; i++)
		qrego[i] = 0;
	qflg = 0;
	if (dbg) {
		printf("before: ins %04x %04x %04x nw %d flags %x\n", ins[0], ins[1], ins[2], nw, f);
		for (i = 0; i < 36; i++)
			printf("in%d %04x\n", i, qin[i]);
		for (i = 0; i < 16; i++)
			printf("r%d %04x\n", i, qreg[i]);
		fflush(stdout);
	}
	sig = 0;
	if (setjmp(env) == 0) {
		signal(4, handler);
		signal(10, handler);
		signal(8, handler);
		(*(int (*)())code)();
	} else
		qdump();
	signal(4, 0);
	signal(10, 0);
	signal(8, 0);
	h = 0;
	mix((unsigned)sig);
	for (i = 0; i < 36; i++)
		mix(qout[i]);
	for (i = 1; i < 15; i++)
		mix((sig || i == skipreg) ? 0 : qrego[i]);
	mix(sig ? 0 : (qflg & 0xF0));
	for (i = 0; i < 12; i++)
		mix(qmem[i]);
	if (!quiet)
		printf("%s %d %d %04x%04x\n", name, idx, sig, (unsigned)((h >> 16) & 0xFFFFL), (unsigned)(h & 0xFFFFL));
	if (dbg) {
		printf("ins %04x %04x %04x nw %d sig %d flg %x skip %d\n", ins[0], ins[1], ins[2], nw, sig, qflg, skipreg);
		for (i = 0; i < 36; i++)
			printf("in%d %04x out %04x\n", i, qin[i], qout[i]);
		for (i = 0; i < 16; i++)
			printf("r%d %04x -> %04x\n", i, qreg[i], qrego[i]);
		for (i = 0; i < 12; i++)
			printf("m%d %04x\n", i, qmem[i]);
	}
	if (!quiet)
		fflush(stdout);	/* a hang or crash must leave the lines so far in the file */
}

copy(to, from, n)
unsigned *to, *from;
int n;
{
	n = n / 2;
	while (n-- > 0)
		*to++ = *from++;
}

/* compare qout (after qdump) with qin */
same()
{
	int i;

	for (i = 0; i < 34; i++)
		if (qout[i] != qin[i])
			return 0;
	return 1;
}

setpat(v)
unsigned v;
{
	int i;

	for (i = 0; i < 34; i++)
		qin[i] = v + i;
	qin[32] = 0; qin[33] = v;
}

main(argc, argv)
int argc;
char **argv;
{
	int i, p, st, q1[2], q2[2];
	char c;

	if (argc > 4 && argv[1][0] == 'g') {	/* group mode: kfq g KIND SUB N  = N cases of one instruction kind with one operation (SUB), summary lines */
		int k, n, sg[3], ci;
		long hh;

		fkind = atoi(argv[2]);
		fsub = atoi(argv[3]);
		n = atoi(argv[4]);
		seed = 1000L + fkind * 16 + fsub;
		for (ci = 0; ci * 250 < n; ci++) {
			sg[0] = sg[1] = sg[2] = 0;
			hh = 0;
			for (i = 0; i < 250 && ci * 250 + i < n; i++) {
				quiet = 1;
				runcase("g", ci * 250 + i, 0);
				sg[sig == 0 ? 0 : sig == 4 ? 1 : 2]++;
				hh = (hh << 5) | ((hh >> 27) & 31L);
				hh ^= h;
			}
			printf("g%d_%d chunk %d done %d sigins %d other %d %04x%04x\n", fkind, fsub, ci, sg[0], sg[1], sg[2], (unsigned)((hh >> 16) & 0xFFFFL), (unsigned)(hh & 0xFFFFL));
			fflush(stdout);
		}
		printf("end: ok\n");
		exit(0);
	}
	if (argc > 2 && argv[1][0] == 'd') {	/* debug: kfq d N  runs the cases 0..N and prints the details of case N */
		int n;

		n = atoi(argv[2]);
		seed = 64L;
		for (i = 0; i <= n; i++) {
			dbg = (i == n);
			runcase("c", i, 0);
		}
		exit(0);
	}
	if (argc > 1) {		/* after exec: the FP state must be cleared (all registers 0, user = 2) */
		qdump();
		st = 0;
		for (i = 0; i < 32; i++)
			if (qout[i])
				st = 1;
		if (qout[32] != 0 || qout[33] != 2)
			st = 1;
		printf("exec: %s\n", st ? "FAIL" : "ok");
		exit(0);
	}
	signal(14, 0);
	alarm(650);	/* a hung test ends the program (the lines printed so far stay in the file) instead of the whole session */
	fkind = fsub = -1;
	seed = 64L;
	/* ordinary word access at an odd address ignores bit 0 (CPU); the emulator follows that */
	qmem[0] = 0x1234; qmem[1] = 0x5678;
	printf("odd: %s\n", *(unsigned *)((char *)qmem + 1) == 0x1234 ? "ok" : "FAIL");
	for (i = 0; i < NCASE; i++)
		runcase("c", i, 0);
	for (i = 0; i < NRAW; i++) {
		runcase("r", i, 1);
	}
	/* FP state across fork, exec and process switches */
	setpat(0x1111);
	qset();
	fflush(stdout);
	p = fork();
	if (p == 0) {
		qdump();
		printf("fork_child: %s\n", same() ? "ok" : "FAIL");
		fflush(stdout);
		setpat(0x2222);
		qset();
		_exit(0);
	}
	wait(&st);
	qdump();
	printf("fork_parent: %s\n", same() ? "ok" : "FAIL");
	fflush(stdout);
	p = fork();
	if (p == 0) {
		execl("/mnt/kfq", "kfq", "post", 0);
		printf("exec: FAIL (no exec)\n");
		_exit(1);
	}
	wait(&st);
	pipe(q1);
	pipe(q2);
	fflush(stdout);
	p = fork();
	if (p == 0) {
		setpat(0x3333);
		qset();
		st = 0;
		for (i = 0; i < 20; i++) {
			read(q1[0], &c, 1);
			qdump();
			if (!same())
				st++;
			write(q2[1], &c, 1);
		}
		printf("switch_child: %s\n", st ? "FAIL" : "ok");
		fflush(stdout);
		_exit(0);
	}
	setpat(0x4444);
	qset();
	st = 0;
	for (i = 0; i < 20; i++) {
		write(q1[1], &c, 1);
		read(q2[0], &c, 1);
		qdump();
		if (!same())
			st++;
	}
	wait(&i);
	printf("switch_parent: %s\n", st ? "FAIL" : "ok");
	printf("end: ok\n");
	return 0;
}
