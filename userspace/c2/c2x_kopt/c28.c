#
/*
 *	 C object code improver (MUTOS 8000 c2), part nine: the size rules of the kernel build (flag Q, variant c2xkopt, plan 62 O3/O4).
 *
 * Not part of the standard c2 and not compiled by the standard build: `c2gegen.py var c2xkopt` copies this file as c28.c into the variant directory
 * of c2xkopt (own module, like c22.c..c27.c: the symbol table of `as` has no room left in c20.c).  Without the letter `Q` the variant behaves like
 * the standard c2 (with the fixes F1/F2/F6); the rule below is switched on by -xQ (xcc -XQ) and by nothing else.
 *
 * Rule A2/A3 (dead `inc SP,#n`).  The pass runs last before output(), on the node list of one c2 unit.
 *
 *   A2: `inc SP,#n` (or `add SP,#n`, n = the bytes of the call arguments) is deleted when EVERY path behind it reaches `jp cret` before anything uses
 *       the stack pointer or reads the flags the `inc` has set.  Proof of equivalence:
 *       - cret (low.s) starts with `ld r5,r14` (FP), `ldm r8,%FFF4(r5),#6`, `ld r15,r5`: SP is reloaded from the frame pointer, the value SP has
 *         when `jp cret` is reached never matters.  The frame pointer r14 is not touched by `inc SP`.
 *       - "nothing uses the stack pointer" is checked on the node text: no push/pop/call/setm/ldir/..., no operand that names SP, r15, rr14 or rq12
 *         (a pair or quad that contains r15), no jump through a register or table (the target is unknown), no label of another unit, no `E`.  So
 *         neither a stack access nor an interrupt-free change of SP between the deleted node and cret can see the difference (only the depth of the
 *         stack stays n bytes larger until `jp cret`, a few instructions: the kernel stack reserve of speicher_seg0.md section 3 is 128 B or more).
 *       - `inc` and `add` change the flags Z S V (and C for `add`).  A conditional jump (jr/jp cc) on the path is allowed only after a node that
 *         writes the flags itself (cp, test, add, sub, and, or, xor, inc, dec, neg, com, bit, shifts, mult, div); a conditional jump that would
 *         read the flags of the deleted node refuses the whole site.  `cret` and the return do not read flags (C callers test explicitly).
 *       - a loop on the path is harmless: a node reached again in the same flag state was already checked (the path is looked at once).
 *   A3: the `inc SP,#n` directly behind `call _panic` is deleted: panic() never returns (it syncs, prints and loops, prf.c), so the node is
 *       never executed.  Directly behind: no label node lies between (a label would be a second way in), the call is the node before it.
 *
 * Measured on the kernel corpus (tests/test_plus_kopt_a2.py): 190 sites (179 A2 + 11 A3), 380 bytes, nothing else changes.  The delete is an unlink of
 * the node, like c2x_k (an `inc` carries no label reference).
 */

#include "c2.h"

#ifdef C2X_KOPT
struct node *xzvis[96];		/* visited nodes of one search ... */
char	xzvfl[96];		/* ... and the flag state (1 = a node has written the flags) in which they were reached */
int	xzn;

/* s names the stack pointer: SP, r15, and the pairs/quads that contain it (rr14, rq12) */
xzsp(s)
register char *s;
{
#ifdef XZ_WRONG
	return(0);	/* deliberately wrong (tests only, variant c2xkoptx): the use of SP is not looked at */
#endif
	for (; *s; s++) {
		if (s[0] == 'S' && s[1] == 'P')
			return(1);
		if (s[0] == 'r' && ((s[1] == '1' && s[2] == '5') || (s[1] == 'r' && s[2] == '1' && s[3] == '4') || (s[1] == 'q' && s[2] == '1' && s[3] == '2')))
			return(1);
	}
	return(0);
}

/* s starts with t */
xzpre(s, t)
register char *s, *t;
{
	while (*t)
		if (*s++ != *t++)
			return(0);
	return(1);
}

/* the node writes the flags (enough of them for every condition of the jr that c1 emits behind it) */
xzflag(op)
register op;
{
	return(op == CMP || op == TST || op == ADD || op == SUB || op == BIS || op == BIC || op == XOR || op == INC || op == DEC || op == NEG
	    || op == COM || op == BIT || op == MUL || op == MULS || op == DIV || op == ASR || op == ASL || op == SDL || op == ASH || op == SRL || op == SLL);
}

/* the node leaves flags and SP alone */
xzpass1(op)
register op;
{
#ifdef XZ_WRONG
	if (op == CALL || op == PUSH || op == POP)
		return(1);	/* deliberately wrong (tests only): a call, push or pop behind the deleted node is accepted */
#endif
	return(op == MOV || op == CLR || op == LDK || op == LDIL || op == SXT || op == SET || op == RES);
}

/* every path from q (flag state fl) reaches `jp cret`; 0 if one does not or the path cannot be followed */
xzpath(q, fl)
register struct node *q;
register fl;
{
	register i;

	for (;;) {
		if (q == 0)
			return(0);
		for (i = 0; i < xzn; i++)
			if (xzvis[i] == q && xzvfl[i] == fl)
				return(1);
		if (xzn >= 96)
			return(0);
		xzvis[xzn] = q;
		xzvfl[xzn++] = fl;
		if (q->op == LABEL) {
			q = q->forw;
			continue;
		}
		if (q->op == JMP || q->op == JBR) {
			if (q->code != 0 && equstr(q->code, "cret"))
				return(1);
			if (q->ref == 0)
				return(0);	/* jump through a register or table: the target is unknown */
			q = q->ref;
			continue;
		}
		if (q->op == CBR || q->op == CBRS) {
			if (!fl || q->ref == 0)
				return(0);
			if (!xzpath(q->ref, fl))
				return(0);
			q = q->forw;
			continue;
		}
		if (q->code != 0 && xzsp(q->code))
			return(0);
		if (xzflag(q->op))
			fl = 1;
		else if (!xzpass1(q->op))
			return(0);
		q = q->forw;
	}
}

/* p is `inc SP,#n` or `add SP,#n` */
xzinc(p)
register struct node *p;
{
	return((p->op == INC || p->op == ADD) && p->subop == 0 && p->code != 0 && xzpre(p->code, "SP,#"));
}

/* c2x -xQ: A2 and A3 */
xzpass()
{
	register struct node *p, *q;

	for (p = first.forw; p != 0; p = q) {
		q = p->forw;
		if (!xzinc(p) || q == 0 || p->back == 0 || p->back == &first)
			continue;
		xzn = 0;
		if ((p->back->op == CALL && p->back->code != 0 && equstr(p->back->code, "_panic")) || xzpath(q, 0)) {
			p->back->forw = q;
			q->back = p->back;
		}
	}
}
#endif
