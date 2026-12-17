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
 * Rule A5/A6 (letter R, xzbit below): `ldb rlN,X ; xorb rhN,rhN ; and rN,#2^k ; jr eq|ne` -> `bitb X,#k`; `ld rN,X ; and rN,#2^k ; jr` -> `bit X,#k`;
 *   `ldb rlN,X ; xorb rhN,rhN ; cp rN,#k ; jr eq|ne|ult|uge|ugt|ule` -> `cpb X,#k`; same with `test rN` -> `testb X`.  X is a memory operand.
 *   Equivalence: rN is overwritten before any read on every path behind the jump (or the jump leads to `jp cret` with N not 2/3, or a call destroys
 *   r0..r7), the flags the jump tests (Z, or C/Z for the unsigned conditions) are the same for the byte compare as for the zero-extended word compare,
 *   and no successor of the jump reads the flags again (the new nodes leave S and V different).
 *   Cycles (z8k_table.h, non-segmented, IR operand / X operand): `ldb rl,IR` 7 + `xorb rh,rh` 4 + `and r,#k` 7 = 18  ->  `bitb IR,#k` 8 (X: 10+4+7 = 21 -> 11);
 *   `... cp r,#k` 18 -> `cpb IR,#k` 11 (X: 21 -> 15); `... test r` 7+4+7 = 18 -> `testb IR` 8 (X: 21 -> 12).  The jr is unchanged.  Always fewer cycles.
 *
 * Measured on the kernel corpus (tests/test_plus_kopt_a2.py): 190 sites (179 A2 + 11 A3), 380 bytes, nothing else changes.  The delete is an unlink of
 * the node, like c2x_k (an `inc` carries no label reference).
 */

#include "c2.h"

#ifdef C2X_KOPT
char	*xcomma();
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


/* ------------------------------------------------------------------------------------------------------------------------ A5/A6 */
struct node *xzlvn[160];	/* liveness search: visited nodes ... */
char	xzlvm[160];		/* ... and the halves of the register that are live where they were reached */
int	xzln;
char	*xzdig[] = {"%0", "%1", "%2", "%3", "%4", "%5", "%6", "%7", "%8", "%9", "%A", "%B", "%C", "%D", "%E", "%F"};

/* s starts a register token rN, rlN, rhN, rrN or rqN: returns the address behind it (0 if it is none); *mp = the halves of register n it covers
   (1 low byte, 2 high byte, 3 both; 0 = n is not in it) */
char *
xztok(s, n, mp)
register char *s;
register n;
int *mp;
{
	register r, k, c;

	*mp = 0;
	if (*s != 'r')
		return(0);
	c = s[1];
	k = 1;
	if (c == 'r' || c == 'q') {
		k = c == 'r' ? 2 : 4;
		s += 2;
	} else if (c == 'l' || c == 'h')
		s += 2;
	else {
		c = 0;
		s += 1;
	}
	if (*s < '0' || *s > '9')
		return(0);
	r = *s++ - '0';
	if (*s >= '0' && *s <= '9')
		r = r * 10 + *s++ - '0';
	if (*s >= '0' && *s <= '9')
		return(0);
	if (n >= r && n < r + k)
		*mp = c == 'l' ? 1 : (c == 'h' ? 2 : 3);
	return(s);
}

/* the halves of register n that the text s mentions as a register token anywhere (operands and addresses) */
xzmen(s0, n)
char *s0;
register n;
{
	register char *s;
	register m, c;
	int a;

	m = 0;
	for (s = s0; *s; s++) {
		if (*s != 'r')
			continue;
		if (s > s0) {
			c = s[-1];
			if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_')
				continue;
		}
		xztok(s, n, &a);
		m |= a;
	}
	return(m);
}

/* effect of node q on register n: *rd = halves read, *wr = halves completely overwritten.  Returns 0 if the node cannot be judged.
   Only a move/clr/pop/ldk whose DESTINATION is exactly a register token, and `xor r,r` / `sub r,r`, overwrite; every other mention is a read. */
xzrw(q, n, rd, wr)
register struct node *q;
int *rd, *wr;
{
	register char *c, *e, *s;
	int m;

	*rd = *wr = 0;
	if ((c = q->code) == 0)
		return(1);
	if (q->op == MOV || q->op == CLR || q->op == POP || q->op == LDK) {
		e = xztok(c, n, &m);
		if (e != 0 && (*e == 0 || *e == ',')) {
			*wr = m;
			*rd = *e == ',' ? xzmen(e + 1, n) : 0;
			return(1);
		}
	} else if ((q->op == XOR || q->op == SUB) && (s = xcomma(c)) != 0) {
		e = xztok(c, n, &m);
		if (e != 0 && *e == ',' && e + 1 == s) {
			for (e = c; e < s - 1 && *e == s[e - c]; e++)
				;
			if (e == s - 1 && s[e - c] == 0) {
				*wr = m;
				return(1);
			}
		}
	}
	*rd = xzmen(c, n);
	return(1);
}

/* every path from q (halves lv of register n live) overwrites them before reading them, or leaves the function (`jp cret`: r2/r3 are the result) */
xzlive(q, n, lv)
register struct node *q;
register n, lv;
{
	register i;
	int rd, wr;

#ifdef XZ_WRONG
	return(1);	/* deliberately wrong (tests only, variant c2xkoptx): the register is declared dead everywhere */
#endif
	for (;;) {
		if (q == 0)
			return(0);
		for (i = 0; i < xzln; i++)
			if (xzlvn[i] == q && xzlvm[i] == lv)
				return(1);
		if (xzln >= 160)
			return(0);
		xzlvn[xzln] = q;
		xzlvm[xzln++] = lv;
		i = q->op;
		if (i == LABEL) {
			q = q->forw;
			continue;
		}
		if (i == 0) {
			if (q->code != 0 && q->code[0] == '~') {	/* the `~name:=...` comments of c1 */
				q = q->forw;
				continue;
			}
			return(0);
		}
		if (i == JMP || i == JBR) {
			if (q->code != 0 && equstr(q->code, "cret"))
				return(!(lv && (n == 2 || n == 3)));
			if (q->ref == 0)
				return(0);
			q = q->ref;
			continue;
		}
		if (i == CBR || i == CBRS || i == SOB) {
			if (i == SOB && q->code != 0 && (xzmen(q->code, n) & lv))
				return(0);
			if (q->ref == 0 || !xzlive(q->ref, n, lv))
				return(0);
			q = q->forw;
			continue;
		}
		if (i == CALL) {
			if (q->code != 0 && (xzmen(q->code, n) & lv))
				return(0);
			if (n < 8)
				return(1);	/* the callee destroys r0..r7; the arguments are on the stack */
			q = q->forw;
			continue;
		}
		if (i == JSW || i == EROU || i == TEXT || i == CODE || i == DSEC || i == SDEF || i == BSS || i == DLABEL || i == EVEN || i == DATA || i == END)
			return(0);
		if (!xzrw(q, n, &rd, &wr) || (rd & lv))
			return(0);
		lv &= ~wr;
		if (lv == 0)
			return(1);
		q = q->forw;
	}
}

/* the first real node at or behind q is a conditional jump (it would read the flags of the old sequence) */
xzcb(q)
register struct node *q;
{
	while (q != 0 && q->op == LABEL)
		q = q->forw;
	return(q != 0 && (q->op == CBR || q->op == CBRS));
}

/* the text s is the immediate #v with 0 <= v <= 65535 (decimal or %hex): returns v, else -1 */
xzimm(s)
register char *s;
{
	register unsigned v;
	register c, h;

	if (*s++ != '#')
		return(-1);
	h = 0;
	if (*s == '%') {
		h = 1;
		s++;
	}
	if (*s == 0)
		return(-1);
	v = 0;
	for (; (c = *s) != 0; s++) {
		if (c >= '0' && c <= '9')
			c -= '0';
		else if (h && c >= 'A' && c <= 'F')
			c -= 'A' - 10;
		else
			return(-1);
		v = v * (h ? 16 : 10) + c;
		if (v > 65535 || (v & 0x8000 && 0))
			return(-1);
	}
	return((int)v);
}

/* the node text is exactly `rN` or begins with `rN,` (word register N) */
xzisr(c, n)
register char *c;
{
	register char *e;
	int m;

	if (c == 0 || c[1] < '0' || c[1] > '9')
		return(0);
	e = xztok(c, n, &m);
	return(e != 0 && m == 3 && (*e == 0 || *e == ','));
}

/* c2x -xR: A5 bit test and A6 byte compare.
     ldb rlN,X ; xorb rhN,rhN ; and rN,#2^k ; jr eq|ne   ->  bitb X,#k ; jr
     ld  rN,X  ;               and rN,#2^k ; jr eq|ne   ->  bit  X,#k ; jr
     ldb rlN,X ; xorb rhN,rhN ; cp rN,#k (k<256) ; jr eq|ne|ult|uge|ugt|ule   ->  cpb X,#k ; jr
     ldb rlN,X ; xorb rhN,rhN ; test rN ; jr eq|ne                            ->  testb X ; jr */
xzbit()
{
	register struct node *p, *n2, *n3, *n4;
	register char *s;
	char *d;
	int n, v, b, w, k, cc, m;

	for (p = first.forw; p != 0; p = p->forw) {
		if (p->op != MOV || (p->subop != BYTE && p->subop != 0) || p->code == 0)
			continue;
		w = p->subop == 0;
		if (w)
			d = xztok(p->code, 0, &m);
		else
			d = xztok(p->code, 0, &m);
		if (d == 0 || *d != ',' || p->code[w ? 1 : 2] < '0' || p->code[w ? 1 : 2] > '9')
			continue;
		if (!w && !(p->code[1] == 'l' && p->code[0] == 'r'))
			continue;
		if (w && p->code[1] == 'r')
			continue;
		n = p->code[w ? 1 : 2] - '0';
		if (p->code[w ? 2 : 3] != ',') {
			n = n * 10 + p->code[w ? 2 : 3] - '0';
			if (p->code[w ? 3 : 4] != ',')
				continue;
		}
		if (w ? 0 : n > 7)
			continue;
		s = d + 1;
		if (*s == 'r' || *s == '#' || *s == 0)
			continue;	/* the source must be memory */
		n2 = p->forw;
		if (n2 == 0)
			continue;
		if (!w) {
			if (n2->op != XOR || n2->subop != BYTE || n2->code == 0 || n2->code[0] != 'r' || n2->code[1] != 'h' || n2->code[2] != '0' + n)
				continue;
			n3 = n2->forw;
		} else
			n3 = n2;
		if (n3 == 0 || n3->forw == 0 || n3->code == 0 || n3->subop != 0)
			continue;
		n4 = n3->forw;
		if ((n4->op != CBR && n4->op != CBRS) || !xzisr(n3->code, n))
			continue;
		cc = n4->subop;
		k = -1;
		if (n3->op == BIC && (cc == JEQ || cc == JNE)) {
			v = xzimm(xcomma(n3->code) == 0 ? "" : xcomma(n3->code));
			if (v <= 0 || (v & (v - 1)) != 0 || (!w && v > 128))
				continue;
			for (b = 0; (1 << b) != v; b++)
				;
			k = 5;
		} else if (!w && n3->op == TST && (cc == JEQ || cc == JNE) && xcomma(n3->code) == 0)
			k = 6;
		else if (!w && n3->op == CMP && (cc == JEQ || cc == JNE || cc == JLO || cc == JHI || cc == JLOS || cc == JHIS) && xcomma(n3->code) != 0) {
			v = xzimm(xcomma(n3->code));
			if (v < 0 || v > 255)
				continue;
			k = 7;
		}
		if (k < 0)
			continue;
		if (xzcb(n4->forw) || xzcb(n4->ref))
			continue;
		xzln = 0;
		if (!xzlive(n4->forw, n, 3))
			continue;
		xzln = 0;
		if (n4->ref == 0 || !xzlive(n4->ref, n, 3))
			continue;
		if (k == 5) {
			p->op = BIT;
			p->code = copy(2, copy(2, s, ",#"), xzdig[b]);
		} else if (k == 6) {
			p->op = TST;
			p->code = s;
		} else {
			p->op = CMP;
			p->code = copy(2, copy(2, s, ","), xcomma(n3->code));
		}
		p->subop = w ? 0 : BYTE;
		p->forw = n4;
		n4->back = p;
	}
}


/* ------------------------------------------------------------------------------------------------------------------------ A4 */
/* node p is the unconditional `jp cret` */
xzjc(p)
register struct node *p;
{
	return(p->op == JMP && p->code != 0 && equstr(p->code, "cret"));
}

/* c2x -xC: A4, the shared return.  c2 optimises one function at a time and prints it before it reads the next, so a `jp cret` can only jump BACKWARD to
   the one before it: every `jp cret` that stays gets a label (insertl, no bytes), and a later `jp cret` that lies within jr range of the label of the
   latest such one becomes `jr L` to it (2 bytes less; the target is itself a `jp cret`, never a chain).  State across the units of one c2 run:
   xzlab = label of the latest staying `jp cret` (0 = none), xzcar = bytes from its start to the end of the nodes seen so far (ilen of c2, the length
   model that c2 uses for its own jr/jp decision; a converted jump counts 2).  jr reaches -256..+254 from the end of the jr: the rule allows a jump
   whose own start lies at most 248 bytes behind the label, 8 bytes of margin for ilen.  A new section (data, bss) ends the sequence. */
int	xzlab;
int	xzcar;
int	xzlno = 30000;

xzcret()
{
	register struct node *p;
	struct node *lp;

	for (p = first.forw; p != 0; p = p->forw) {
		if (p->op == DSEC || p->op == SDEF || p->op == BSS || p->op == DLABEL || p->op == DATA) {
			xzlab = 0;
			continue;
		}
		if (!xzjc(p)) {
			xzcar += ilen(p);
			continue;
		}
#ifdef XZ_WRONG
		if (xzlab != 0) {	/* deliberately wrong (tests only): the range is not looked at */
#else
		if (xzlab != 0 && xzcar <= 248) {
#endif
			p->op = JBR;
			p->subop = 0;
			p->code = 0;
			p->labno = xzlab;
			p->ref = 0;
			xzcar += 2;
		} else {
			if (p->back->op == LABEL)
				xzlab = p->back->labno;
			else {
				/* own numbers (30000 up): the labels of c2 (isn, 9000 up) keep their names, so the output differs only by the rule */
				lp = (struct node *)alloc(sizeof first);
				lp->op = LABEL;
				lp->subop = 0;
				lp->labno = xzlno++;
				lp->ref = 0;
				lp->code = 0;
				lp->refc = 1;
				lp->back = p->back;
				lp->forw = p;
				p->back->forw = lp;
				p->back = lp;
				xzlab = lp->labno;
			}
			xzcar = ilen(p);
		}
	}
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

/* c2x -xR: A5/A6 */
xzpassr()
{
	xzbit();
}

/* c2x -xC: A4 */
xzpasss()
{
	xzcret();
}
#endif
