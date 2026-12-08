#
/*
 *	 C object code improver (MUTOS 8000 c2), part eight: rule of `as` for c2x (variant c2xas, letter D, W7w).
 *
 * Not part of the standard c2 and not compiled by the standard build: `c2gegen.py var c2xas` copies this file as c27.c into the variant directory
 * (own module: c20.c and c21.c have no room left in the symbol table of `as`).
 *
 * Rule (mkpair, original 1AB6): the older c2 dropped the word `and rN,#%FFFF` (all ones) behind `xor rM,rM` of the high word of the same pair
 * when the pair is stored by `ldl X,rrM` right after.  The first experiment of this letter (deferred label deletion in decref(), tenth step of
 * doc/userspace/wk_w7w.md) was dropped: it did not hit cpool/iniput/yylex and made yylex worse (eleventh step); its code is in commit dc71c8c and
 * the codemove experiments of the eleventh step are kept as versuch_codemove.patch.
 */

#include "c2.h"

#ifdef C2X_AS
/* number N of the word register `rN` at s (-1: no register there); *np gets the length of the name */
xasreg(s, np)
register char *s;
int *np;
{
	register n;

	if (s[0] != 'r' || s[1] < '0' || s[1] > '9')
		return(-1);
	n = s[1] - '0';
	*np = 2;
	if (s[2] >= '0' && s[2] <= '9') {
		n = n * 10 + s[2] - '0';
		*np = 3;
	}
	return(n);
}

/* c2x -xD: `xor r2,r2 ; and r3,#%FFFF ; ldl %2(r9),rr2` -> `xor r2,r2 ; ldl %2(r9),rr2`.
 * Runs once, behind the last jump pass (it changes no label). */
xasand()
{
	register struct node *p, *a, *l;
	register char *s;
	int m, n, k, k2;

	for (p = first.forw; p != 0; p = p->forw) {
		if (p->op != XOR || p->subop != 0 || p->code == 0 || (a = p->forw) == 0)
			continue;
		if (a->op != BIC || a->subop != 0 || a->code == 0 || (l = a->forw) == 0)
			continue;
		if (l->op != MOV || l->subop != LONG || l->code == 0)
			continue;
		m = xasreg(p->code, &k);			/* xor rM,rM */
		if (m < 0 || p->code[k] != ',' || xasreg(p->code + k + 1, &k2) != m || p->code[k + 1 + k2] != 0)
			continue;
		n = xasreg(a->code, &k);			/* and rN,#%FFFF with N = M+1 */
		if (n != m + 1 || !equstr(a->code + k, ",#%FFFF"))
			continue;
		for (s = l->code; *s && *s != ','; s++)		/* ldl X,rrM: the last operand is the pair */
			;
		if (s[0] != ',' || s[1] != 'r' || s[2] != 'r' || xasreg(s + 2, &k) != m || s[2 + k] != 0)
			continue;
		p->forw = l;
		l->back = p;
	}
}
#endif
