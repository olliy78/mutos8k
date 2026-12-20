/* as_ini.c: reconstructed /usr/bin/as, original addresses 40A4..43C5 (iniput, inibyte, textsec, labtyp, nodeset).
   W7w (15th step): this is a MODULE of its own, measured on the data: the string pool of as_dir.c (up to "overflow of __constk__")
   ends at 6F64, then come the zero long zl1 (6F66, even), the switch tables of iniput/inibyte/nodeset and only then the strings
   of these functions (6F82 "'?' not supported").  One module could not produce this order (c1 puts strings at the module end). */
#include "as.h"

/* zero block of the original (6F66): the data written to the relocation file of an initializer */
long zl1 = 0;

/* iniput (original 40A4): one initializer item from the operand cell A (value +2..+5, word +4): pass 2 writes it (1 byte,
   2/3 bytes as the word of opreg(), 4 bytes) to the file pair of the section (TEXT or DATA) and prints the listing
   line; the location counter advances by g9048.  The cell becomes -1 */
iniput(a)
register int *a;
{
	register int *p;
	register int fa;
	register int fb;
	int w;
	char cb;

	/* W7w: block order as in the original (goto form): the gccba test is behind the return, the "longer" error in front of
	   the main part; the shipped c2 then yields the original instruction sequence (snippet: 0 differing lines) */
	if (a == 0)
		error("'?' not supported");
	else
		goto tst;
	goto fin;	/* W7w (15th step): the original jumps to the final return (427A), not a return of its own */
lng:
	error("longer then long not supported");
	goto done;
rest:
	if (g9048 > 4)
		goto lng;
	else {
		if (pass == 1) {
			switch (g90d0) {
			case 2:
				fa = fd_o;
				fb = fd_q;
				break;
			case 3:
				fa = fd_p;
				fb = fd_r;
				break;
			default:
				error("initialization only in TEXT or DATA!");
			}
			p = a + 1;
			if (g9048 < 4) {
				if (g9048 == 1) {
					cb = ((char *)a)[5];
					owrite(fa, &cb, 1);
					owrite(fb, &zl1, 1);
				} else {
					p++;
					g90e2 = a;
					w = opreg();
					swabw(g9048, &w);
					swabw(g9048, p);
					owrite(fa, p, g9048);
					owrite(fb, &w, g9048);
					swabw(g9048, &w);
					swabw(g9048, p);
				}
				if (lflag)
					fprintf(lstfile, "%04x%c %04x\n", g9046, segch[g90d0], a[2]);
			} else {
				swabw(g9048, p);
				swabw(g9048, &zl1);
				owrite(fa, p, g9048);
				owrite(fb, &zl1, g9048);
				swabw(g9048, p);
				swabw(g9048, &zl1);
				if (lflag)
					fprintf(lstfile, "%04x%c %08lx\n", g9046, segch[g90d0], *(long *)(a + 1));
			}
		}
		g9046 += g9048;
	}
done:
	*a = -1;
fin:
	return;
tst:
	if (gccba-- != 0)
		goto rest;
	gccba = 0;
	error("more initiators then expected");
	goto done;
}

/* zero block of the original (6F6E) */
long zl2 = 0;

/* inibyte (original 4298): one initializer item with the value C (a byte, from a character constant) in the data file
   pair of section 3: pass 2 writes it as word (units 1 and 2) or long (unit 4) */
inibyte(c)
char c;
{
	int w;
	long l;

	if (gccba-- != 0) {
		if (g9048 > 4)
			error("longer then 'long' not supported");
		else {
			if (pass == 1 && lflag)
				fprintf(lstfile, "%04x%c %04x\n", g9046, segch[g90d0], c);
			w = c;
			l = c;
			switch (g9048) {
			case 1:
			case 2:
				owrite(fd_p, &w, g9048);
				break;
			case 4:
				owrite(fd_p, &l, g9048);
				break;
			default:
				error("type longer LVAL");
				return;
			}
			owrite(fd_r, &zl2, g9048);
			g9046 += g9048;
		}
	} else {
		gccba = 0;
		error("more initiators then expected");
		/* W7w: explicit return: c2 then keeps the common error call in the first error block, as in the original */
		return;
	}
}

/* textsec (original 4372): selects section 2 (TEXT); the cell A is defined there in pass 1 (type 2, bit 5 with g8d06 == 6);
   returns A */
textsec(a)
register int *a;
{
	secsel(2);
	if (pass == 0) {
		a[1] = g9046;
		*a = 2;
		if (g8d06 == 6)
			*a |= 32;
	}
	g8d10 = 0;
	d831e = 0;
	return ((int)a);
}

#ifdef ASX
/* W8c, ASSUMPTION (owner decision 2026-12-15; evidence only crt0.o/mcrt0.o): asxend = 1 when the LAST section directive of the module
   was a named `$SECTION` (not `$CODE`/`$SDEFAULT`); set in pass 0 (secdir), cleared by every other section switch (secsel),
   read in pass 1 (as_hash.c: the section symbols, type 0x1E, then get the total module size sectab[5].se_d instead of 0).
   Evidence: the 2 positives crt0.o/mcrt0.o end in `$SECTION`; the 140 libc.a members end in `$CODE` and keep 0. */
int asxend;
#endif

/* labtyp (original 43AE): the symbol of the cell A with the token 0x1B (see labsym) */
labtyp(a)
register int a;
{
	labsym(a, 27);
}

/* nodeset (original 43C6; W7w: last function of this module -- optimized in the original and its jump table 6F7A lies
   before this module's strings 6F82): fills the symbol/value cell A by the kind K (pass 2: only iniobj()): 0 = location counter
   (type 2), 1 = copy of the 8 bytes of cell B, 2 = value from B+4 (type 1), 3 = pointer B as value (type 20); the word at +4 is
   set to -1 first (measured: switch through the 4-entry table at 6F7A, not error) */
nodeset(a, k, b)
struct sym *a;
int k;
struct sym *b;
{
	char *p;
	char *q;
	int n;

	if (pass == 1) {
		iniobj();
		return;
	}
	a->s_x = -1;
	switch (k) {
	case 0:
		secsave();
		a->s_t = 2;
#ifdef ASX
		/* W8b: variant asx (assembler state that built the shipped libc.a): a label before the entry marker (the `~~f:`
		   debug label of cc's output) gets the TEXT location counter, wherever the current section is */
		a->s_v = sectab[2].se_pc;
#else
		a->s_v = g9046;
#endif
		break;
	case 1:
		p = (char *)a;
		q = (char *)b;
		n = 8;
		while (n > 0) {
			*p++ = *q++;
			n--;
		}
		a->s_x = -1;
		break;
	case 2:
		a->s_t = 1;
		a->s_v = b->s_x;
		iniobj();
		break;
	case 3:
		a->s_t = 20;
		a->s_v = (int)b;
		break;
	}
}

/* Not V7: reconstructed from the MUTOS binary.  Names are *Annahme*. */
