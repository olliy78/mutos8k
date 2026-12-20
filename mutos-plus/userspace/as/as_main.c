/* as_main.c: reconstructed /usr/bin/as, original addresses 2DAC..3988 (function order measured).
   W7w: ONE module from setcon to symdump (formerly as_emit.c, as_main.c and the first part of as_expr.c), measured on the data:
   the switch tables of owrite (6BEE) and exprdo (6C06) come before the string pool 6C0C.. that holds the strings of symdef (2E00)
   up to symdump in function order, and lstfile/errfile/obtab (6BC6) open the module data.  The end of the module between symdump
   and prmsg (3A9C) is *Annahme* (symout, upname, upstr have no data of their own; they are in as_dir.c).
   All functions are reconstructed (no stubs since doc/userspace/wk_w7o.md). */
#include "as.h"

/* Not V7: reconstructed from the MUTOS binary */
FILE *lstfile = stderr;
FILE *errfile = stderr;

/* Not V7: reconstructed from the MUTOS binary: output buffers (owrite, oflush); file 2 is unbuffered */
struct obf obtab[6] = {
	{0, 0, 0},
	{0, gca82, gca82},
	{0, 0, 0},
	{0, gcaaa, gcaaa},
	{0, gcaaa + 40, gcaaa + 40},
	{0, gcafa, gcafa}
};

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme*. */
/* setcon (original 2DAC): the cell A becomes a constant (type 0x128); in pass 1 the high word of its value is B.  Returns 0 */
setcon(a, b)
register int *a;
register int b;
{
	if (pass == 0)
		a[1] = b;
	*a = 296;
	return (0);
}

/* symdef (original 2DCC): definition of the cell A (size B) by the directive class g8d06: 5 = type 0x12B; 32 = bit 5;
   6, 7 = (6: bit 5 and) the type bits g90d0 and the value g9046, which advances by B (pass 1 only); else message */
symdef(a, b)
register int *a;
register int b;
{
	register int t;		/* W7w: the original switches over a copy of g8d06 in r11; case order 5, 32, 6, 7 (block order) */

	if (pass == 0) {
		a[2] = b;
		switch (t = g8d06) {
		case 5:
			*a = 299;
			break;
		case 32:
			*a |= 32;
			break;
		case 6:
			*a |= 32;
		case 7:
			*a |= g90d0;
			a[1] = g9046;
			g9046 += b;
			break;
		default:
			error("error in typdf");
		}
	}
	return ((int)a);
}

/* W7w: the two 10-byte buffers D0F0 (module name) and D0FA (symdump) are this module's own BSS: ld places every module's local
   BSS behind all common symbols, in link order (measured in the original: commons .. environ D0EE, then D0F0/D0FA, then the
   static smallbuf of _filbuf D104, malloc D118, errno D124).  Names *Annahme*. */
static char modname[10];
static char symnbuf[10];

/* passini (original 2E38): start of a module with the header record P.  Common: local area stack empty, symbol limits =
   gc79e, scanner cells free.  Pass 1: constant pool at gc79e + 16, module name = the 8 bytes at P + 8 copied to curname
   (modname, D0F0), *P = 0x40.  Pass 2: section sizes rounded up to even and summed into the section bases (se_d),
   the output files are positioned at the section starts and the header words gca70..gca76 set (magic 0xE807, sizes).
   Finally the section counters 1..4 are cleared. */
passini(p)
int *p;
{
	long a, b, c, e, d;	/* e: unused, the original frame has 5 longs */
	register int i;
	register char *r;
	register char *q;

	g90c6 = 0;
	symend = symlim = gc79e;
	iniobj();
	if (pass == 0) {
		gca06 = gc79e + 16;
		curname = r = modname;
		q = (char *)p + 8;
		*p = 64;
		for (i = 0; i < 8; i++)
			*r++ = *q++;
	} else {
		for (i = 1; i < 8; i++) {
			sectab[i].se_pc++;
			sectab[i].se_pc &= ~1;
		}
		for (i = 3; i < 8; i++)
			sectab[i].se_d = sectab[i - 1].se_pc + sectab[i - 1].se_d;
		a = (unsigned)16;	/* W7w: zero-extended as in the original (xor r2,r2); *Annahme*: a sizeof of the 16-byte header */
		b = sectab[2].se_pc;
		c = sectab[3].se_pc;
		d = sectab[4].se_pc;
		lseek(fd_o, a, 0);
		lseek(fd_p, a + b, 0);
		lseek(fd_q, a + b + c, 0);
		lseek(fd_r, a + (b << 1) + c, 0);	/* W7w: c1 orders the sum (b << 1), a, c */
		lseek(fd_s, a + ((b + c) << 1), 0);
		gca70 = -6137;
		gca72 = b;
		gca74 = c;
		gca76 = d;
		gca78 = 0;
	}
	g90e2 = (int *)objtab;
	g9046 = 0;
	for (i = 1; i <= 4; i++)
		sectab[i].se_pc = 0;
	gca80 = 1;
	g90d0 = 3;
}

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme* (invented; the original had no symbols). */
/* swabw (original 2FF4): with cflag set, swap the two bytes of each of the (N + 1) / 2 words at P, in place */
swabw(n, p)
register int n;
register unsigned *p;
{
	register unsigned *q;

	if (cflag) {
		if (n & 1)
			n++;
		n >>= 1;
		for (q = p; n; n--)
			*q++ = *p >> 8 | *p++ << 8;
	}
}

/* owrite (original 3038): output of N bytes at P to the file FD.  Pass 2 only.  Up to 20 bytes of the files 1, 3, 4, 5
   are collected in the 40-byte buffers of obtab (flushed when full); longer pieces and file 2 are written directly.
   A write error is fatal. */
owrite(fd, p, n)
int fd;
register char *p;
int n;
{
	register char *d;

	if (pass) {
		if (n > 20)
			goto big;
		switch (fd) {
		case 1:
		case 3:
		case 4:
		case 5:
			if (obtab[fd].ob_n + n >= 40)
				goto big;
			d = obtab[fd].ob_p;
			while (n--) {
				*d++ = *p++;
				obtab[fd].ob_n++;
			}
			obtab[fd].ob_p = d;
			break;
		big:		/* W7w: big/default inside the switch -- the original keeps the `jr` to the break label behind fatal() */
			oflush(fd);
		default:
			if (write(fd, p, n) < 0) {
				error("fatal output error");
				fatal();
			}
		}
	}
}

/* oflush (original 3100): write the collected bytes of the buffer N, then empty it */
oflush(n)
int n;
{
	if (obtab[n].ob_n > 0)
		if (write(n, obtab[n].ob_b, obtab[n].ob_n) < 0) {
			error("fatal output error");
			fatal();
		}
	obtab[n].ob_n = 0;
	obtab[n].ob_p = obtab[n].ob_b;
}

/* oflall (original 3188): flush all buffers (1, 3, 4, 5) */
oflall()
{
	int i;

	oflush(1);
	for (i = 3; i < 6; i++)
		oflush(i);
}

/* fatal (original 31BA): flush, truncate the object file (creat) and leave with exit status 4 */
fatal()
{
	oflall();
	creat(oname, 0666);
	fprintf(stderr, "error exit from assembler\n");
	exit(4);
}

/* Not V7: reconstructed from the MUTOS binary.  W7w: named arrays, not literals (original data 6BF8 and 6BFE lie between the switch
   table of owrite and that of exprdo, outside the string pool at the end of the module).  Names *Annahme*. */
char segch2[] = "*ATDB";

/* Not V7: reconstructed from the MUTOS binary.  Name *Annahme*. */
/* tracel (original 31EC, called nowhere in the original): with yydebug set, prints the segment letter, the location counter and
   the text S to errfile */
tracel(s)
char *s;
{
	if (yydebug) {
		fprintf(errfile, "\t\t\t*** \t\t%c 0%o", segch2[g90d0], g9046);
		fprintf(errfile, "\t\t  text: %s \n ", s);
	}
}

/* Not V7: reconstructed from the MUTOS binary.  Name *Annahme*. */
/* default name of the object file (original 6BFE) */
char defout[] = "asm.out";

/* Not V7: reconstructed from the MUTOS binary */
main(argc, argv)
int argc;
char **argv;
{
	register int *p;
	register int i;
	char loc1[200];
	char loc2[3202];

#ifndef AS_UNFIXED
	/* F3: loc2 is the hash table of hashini()/hashins()/hashfind() (1601 words), which assume an all-zero table.  Nothing cleared it: the
	 * original relies on the kernel zeroing the stack segment at exec.  -DAS_UNFIXED gives the old text back (tests). */
	for (i = 0; i < 1601; i++)
		((int *)loc2)[i] = 0;
#endif
	bufp1 = loc2;
	bufp2 = loc1;
	bufp3 = area3;
	bufp4 = area4;
	hashini();
	clsini();
	args(argc, argv);
	goto first;
again:
	pass = 1;
	fseek(yyin, 0L, 0);
	for (p = (int *)symtab; p < (int *)symcur; p += 8)
		if (*p == 0x128)
			*p = 0x102;
	yylineno = 0;
first:
	for (i = 0; i < 8; i++)
		numcls[i] = '0';
	yysptr = yysbuf;
	yyparse();
	if (pass == 0)
		goto again;
	if (errcount)
		fatal();
	oflall();
	exit(0);
}

/* Not V7: reconstructed from the MUTOS binary */
/* argument handling and opening of the files (original 32E6, 706 B) */
args(argc, argv)
int argc;
char **argv;
{
	char *p;
	char *q;

	oname = defout;
	argv[argc] = 0;
	argv++;
	while (*argv && **argv == '-') {
		p = *argv++;
		for (; *p; p++) {
			switch (*p) {
			case '-':
				if (**argv != 0)	/* W7w: `!= 0` gives `testb @r3` as in the original */
					break;
			case 'u':
				uflag++;
				break;
			case 'd':
				yydebug++;
				break;
			case 'c':
				cflag++;
				cflag &= 1;
				break;
			case 'l':
				lflag++;
				break;
			case 'o':
				oname = *argv++;
				break;
			}
		}
	}
	close(1);
	if ((fd_o = creat(oname, 0666)) < 0) {
		fprintf(errfile, " I can not creat %s \n", oname);
		exit(1);
	}
	if ((fd_p = open(oname, 2)) < 0) {
		fprintf(errfile, " I can not open %s \n", oname);
		exit(1);
	}
	if ((fd_q = open(oname, 2)) < 0) {
		fprintf(errfile, " I can not open %s \n", oname);
		exit(1);
	}
	if ((fd_r = open(oname, 2)) < 0) {
		fprintf(errfile, " I can not open %s \n", oname);
		exit(1);
	}
	if ((fd_s = open(oname, 2)) < 0) {
		fprintf(errfile, " I can not open %s \n", oname);
		exit(1);
	}
	cp_o = fd_o;
	cp_q = fd_q;
	cp_p = fd_p;
	cp_r = fd_r;
	if (*argv) {
		if (freopen(*argv++, "r", yyin) == 0) {
			fprintf(errfile, " I can not open %s \n", argv[-1]);
			exit(1);
		}
		if (lflag) {
			p = lname;
			q = argv[-1];
			while (*p++ = *q++)
				;
			p[-1] = '.';
			*p++ = 'l';
			*p = 0;
			lstfile = fopen(lname, "w");
			if (lstfile == 0) {
				fprintf(errfile, " I can not open %s \n", lname);
				exit(1);
			}
			errfile = lstfile;
			lstflush();
			fprintf(lstfile, "\nPLZ/ASM  -  ASSEMBLER\t\tV 1.0\t%s\n", argv[-1]);
		}
	}
}

/* Not V7: reconstructed from the MUTOS binary */
/* error message: counts the error, prints module name, line number and text (original 35A8, 86 B) */
error(s)
char *s;
{
	errcount++;
	fprintf(errfile, "\n %s : ", curname);
	fprintf(errfile, "  line: %d. ", yylineno);
	fprintf(errfile, " %s \n", s);
	return (0);
}

/* Not V7: reconstructed from the MUTOS binary */
defla()
{
	error("defla not implemented");
}

/* Not V7: reconstructed from the MUTOS binary.  Name is *Annahme*. */
/* valobj (original 35FE): restore the parser state (stpop); a new cell with the (unsigned) word at +4 of A as value */
valobj(a)
register unsigned *a;
{
	register struct obj *r12;

	stpop();
	r12 = getobj();
	r12->o_val = a[2];
	return ((int)r12);
}

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme* (the name follows the message text or the use). */
/* exprdo (original 3620): evaluates the operation OP on the value cells A and B (B == 0: unary); A is the result, B is
   marked free.  Cell: o_val = value (long), o_ref = relocation reference (0 = absolute).  The original cc compiles the switch
   through a 3-bucket hash (op / 3 compared, op % 3 selects the chain: measured from the table at 6C06), so the case values
   are plain numbers: the ASCII operators, 0x11E..0x124 (Annahme: | &~ & % << >> ~ of the grammar) and 0x3D3C, 0x3D3E
   (the character constants '<=' and '>=').  W7w (snippets in the guest, instruction-equal): one error call for both
   branches (string 6DAD once), the binary cases leave with goto out, case order as the blocks of the original, unary
   minus as *= -1 (MULTL #-1), 0x3D3C instead of the misread 0x3D3B (that one changed the hash of c1 to 4 chains). */
struct obj *exprdo(a, op, b)
register struct obj *a;
register int op;
register struct obj *b;
{
	register int *r1, *r2;

	if (b == 0) {
		if (op != '+' && a->o_ref)
			error("illegal expression");
		switch (op) {
		case '+':
			return (a);
		case '-':
			a->o_val *= -1;
			return (a);
		case 0x124:
			a->o_val = ~a->o_val;
			return (a);
		}
	} else {
		if (op != '-' && op != '+' && a->o_ref)
			error("illegal expression");
		switch (op) {
		case '<':
			a->o_val = a->o_val < b->o_val;
			goto out;
		case 0x3D3C:
			a->o_val = a->o_val <= b->o_val;
			goto out;
		case '>':
			a->o_val = a->o_val > b->o_val;
			goto out;
		case 0x3D3E:
			a->o_val = a->o_val >= b->o_val;
			goto out;
		case '=':
			a->o_val = a->o_val == b->o_val;
			goto out;
		case '+':
			if (a->o_ref && b->o_ref)
				error("illegal expression");
			a->o_val += b->o_val;
			if (a->o_ref == 0)
				a->o_ref = b->o_ref;
			goto out;
		case '-':
			a->o_val -= b->o_val;
			if (a->o_ref && b->o_ref) {
				r1 = (int *)a->o_ref;
				r2 = (int *)b->o_ref;
				if (*r1 != *r2)
					error("illegal expr");
				else
					a->o_ref = 0;
			}
			goto out;
		case 0x11E:
			a->o_val = a->o_val | b->o_val;
			goto out;
		case 0x11F:
			a->o_val = a->o_val & ~b->o_val;
			goto out;
		case '*':
			a->o_val = a->o_val * b->o_val;
			goto out;
		case '/':
			a->o_val = a->o_val / b->o_val;
			goto out;
		case 0x121:
			a->o_val = a->o_val % b->o_val;
			goto out;
		case 0x123:
			a->o_val = a->o_val >> (int)b->o_val;
			goto out;
		case 0x122:
			a->o_val = a->o_val << (int)b->o_val;
			goto out;
		case 0x120:
			a->o_val = a->o_val & b->o_val;
			goto out;
		}
	}
	error("unimplemented operation in exprdo");
out:
	b->o_t = -1;
	return (a);
}

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme*. */
/* modend (original 3844): end of a module (after END): pass 2 writes the 16-byte header (gca70..) at the start of the
   object file; then the section is closed and, with the listing on, the last line and the symbol table are printed */
modend()
{
	if (pass == 1) {
		gca78 *= 12;
		oflush(fd_o);
		lseek(fd_o, (long)0, 0);
		swabw(16, &gca70);
		owrite(fd_o, &gca70, 16);
	}
	secsave();
	if (lflag) {
		lstflush();
		if (pass == 1)
			symdump();
	}
}

/* symdump (original 38B6): listing of the symbol table: all symbols, then the local ones (name copied to the buffer symnbuf, D0FA) */
symdump()
{
	register struct sym *p;
	register int i;
	register char *d;
	register char *s;

	fprintf(lstfile, "\tSYMBOL - TABLE \n");
	for (p = (struct sym *)symtab; p < (struct sym *)symcur; p++) {
		d = symnbuf;
		s = p->s_name;
		for (i = 0; i < 8; i++)
			*d++ = *s++;
		fprintf(lstfile, "0x%x\t0x%x\t0x%x\t0x%x\t\t%s\n", p->s_t, p->s_v, p->s_x, p->s_w, symnbuf);
	}
	fprintf(lstfile, "\n\tLOCAL SYMBOLS:\n");
	/* W7w (15th step): goto form, measured with the host c2 (0 differing lines): the body stands BEFORE the final fprintf (c0 writes
	   the string literals in source order: second "0x%x" before "Number"), the body ends with a jump to the test (the preceding
	   instruction of the test label is then a jump, so c2's codemove moves the test block together with the Number call and the
	   return up to the entry jump instead of inverting the loop). */
	p = (struct sym *)symend;
	goto test;
loop:
	d = symnbuf;
	s = p->s_name;
	for (i = 0; i < 8; i++)
		*d++ = *s++;
	fprintf(lstfile, "0x%x\t0x%x\t0x%x\t0x%x\t\t%s\n", p->s_t, p->s_v, p->s_x, p->s_w, symnbuf);
	goto test;
test:
	if ((char *)++p < gc79e + 16)
		goto loop;
	fprintf(lstfile, "\n\n\tNumber of input lines:\n");
}
