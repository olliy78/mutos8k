#
/*
 *	 C object code improver (MUTOS 8000 c2), part six: the kernel rule group of c2x (flag K, variant c2xk, W10ap).
 *
 * Not part of the standard c2 and not compiled by the standard build: `c2gegen.py var c2xk` copies this file as c25.c into the variant directory
 * of c2xk (own module, like c22.c/c23.c/c24.c: the symbol table of `as` has no room left in c20.c).
 * Not V7: node-level version of the rules K1-K6 of tools/kernel/c2_modell.py (doc/plan/43_c_nachbau.md section 15), which rewrite the text of the
 * shipped c2 for the kernel modules.  Same patterns, same conditions, bound to the same twelve functions (xknam below); a function that is not in
 * the list is not touched.  The pass runs last before output(), like the other c2x groups, on the node list of one c2 unit.
 */

#include "c2.h"

#ifdef C2X_K
char	*xcomma(), *xhead();

/* rule bits of xkbit[]: K1 1, K2 2, K3 4, K4 8, K5 16, K6 32 (c2_modell.RULES; names cut to 8 characters as in the .s file) */
char	*xknam[] = {"mfree", "malloc", "exece", "ttyretyp", "ttread", "readi", "alloc", "ialloc", "bmap", "lpintr", "ttioccom", "ttyinput", 0};
int	xkbit[] = {1, 3, 1, 1, 1, 2, 4, 4, 4, 8, 17, 32};
int	xkmask = 0;	/* rules of the function that the current unit continues (see xkpass) */

/* rules of the function named by the label comment `~~name:` (node code c), 0 if c is none of the twelve */
xkfun(c)
register char *c;
{
	register char *n, *s;
	register i;

	if (c[0] != '~' || c[1] != '~')
		return(0);
	for (i = 0; (n = xknam[i]) != 0; i++) {
		for (s = c + 2; *n && *n == *s; n++)
			s++;
		if (*n == 0 && s[0] == ':' && s[1] == 0)
			return(xkbit[i]);
	}
	return(0);
}

/* s is exactly rN (k 0) or rrN (k 1) */
xkreg(s, k)
register char *s;
{
	if (*s++ != 'r' || (k && *s++ != 'r') || *s < '0' || *s > '9')
		return(0);
	while (*s >= '0' && *s <= '9')
		s++;
	return(*s == 0);
}

/* second operand of a code text with exactly one comma and a non-empty first operand, else 0 */
char *
xkop2(s)
register char *s;
{
	register char *c;

	if (*s == ',' || (c = xcomma(s)) == 0 || xcomma(c) != 0)
		return(0);
	return(c);
}

/* s starts with h followed by t */
xkst(s, h, t)
register char *s, *h, *t;
{
	while (*h)
		if (*s++ != *h++)
			return(0);
	while (*t)
		if (*s++ != *t++)
			return(0);
	return(1);
}

/* node p is `jr cc,L` or `jr L` (text `jr\t...`) */
xkjr(p)
register struct node *p;
{
	return(p != 0 && (p->op == CBRS || p->op == JBR));
}

/* K1: `ld r2,r3 ; cp r2,#k` -> `cp r3,#k` (compare the original, not the copy) */
xk1()
{
	register struct node *p, *q;

	for (p = first.forw; p != 0; p = p->forw)
		if (XN(p, MOV, 0) && equstr(p->code, "r2,r3") && (q = p->forw) != 0 && XN(q, CMP, 0) && xkst(q->code, "r2,#", ""))
			q->code = copy(2, "r3,", q->code + 3);
}

/* K2: `sub[l] rN,X ; ld[l] MEM,rN ; jr..` -> `test[l] rN` inserted before the jump (the older c2 keeps the test behind the store) */
xk2()
{
	register struct node *p, *q;
	register char *r;

	for (p = first.forw; p != 0; p = p->forw) {
		if (p->op != MOV || (p->subop != 0 && p->subop != LONG) || !xkjr(p->forw) || (q = p->back) == 0
		 || q->op != SUB || q->subop != p->subop || (r = xkop2(p->code)) == 0 || !(xkreg(r, 0) || xkreg(r, 1)))
			continue;
		if (!xkst(q->code, r, ","))
			continue;
		xins(p, copy(1, r));
		p->forw->op = TST;
		p->forw->subop = p->subop;
	}
}

/* K3: `ldl MEM,rrN ; testl rrN` -> `testl MEM`; `ld MEM,rN ; cp MEM,#k ; jr cc L ; push @SP,rN` -> `push @SP,MEM` (the older c2 does not replace the
   stack slot by the register just stored) */
xk3()
{
	register struct node *p, *q;
	register char *r, *h;

	for (p = first.forw; p != 0; p = p->forw) {
		if (p->op != MOV || (r = xkop2(p->code)) == 0 || (q = p->forw) == 0)
			continue;
		if (p->subop == LONG) {
			if (xkreg(r, 1) && XN(q, TST, LONG) && equstr(q->code, r))
				q->code = xhead(p->code, 0);
			continue;
		}
		if (p->subop != 0 || !xkreg(r, 0))
			continue;
		for (h = p->code; *h != ','; h++)
			if (*h == '@')
				break;
		if (*h != ',')
			continue;
		h = xhead(p->code, 0);
		if (XN(q, CMP, 0) && xkst(q->code, h, ",#") && xkjr(q->forw) && q->forw->forw != 0 && XN(q->forw->forw, PUSH, 0) && xkst(q->forw->forw->code, "@SP,", "")
		 && equstr(q->forw->forw->code + 4, r))
			q->forw->forw->code = copy(2, "@SP,", h);
	}
}

/* K4: shared tail `call A ; Lt: inc SP,#k ; Lr: jp cret ... call B ; jr Lt` -> `call A ; jr Lt ... call B ; Lt: inc SP,#k ; Lr: jp cret`
   (the older c2 places the merged tail behind the LAST call that uses it; once per function, like the model) */
xk4()
{
	register struct node *p, *j;
	struct node *t1, *t4, *t5, *jr, *nx;

	for (p = first.forw; p != 0; p = p->forw) {
		if (p->op != CALL || (t1 = p->forw) == 0 || t1->op != LABEL || t1->forw == 0 || t1->forw->op != INC || t1->forw->subop != 0
		 || !xkst(t1->forw->code, "SP,", "") || (t4 = t1->forw->forw) == 0 || t4->op != LABEL || t4->forw == 0)
			continue;
		if (!(t4->forw->op == JMP && t4->forw->code != 0 && equstr(t4->forw->code, "cret")))
			continue;
		t4 = t4->forw;
		for (j = t4->forw; j != 0 && j->forw != 0; j = j->forw)
			if (j->op == CALL && j->forw->op == JBR && j->forw->code == 0 && j->forw->labno == t1->labno) {
				jr = j->forw;
				t5 = t4->forw;
				nx = jr->forw;
				p->forw = jr;
				jr->back = p;
				jr->forw = t5;
				t5->back = jr;
				j->forw = t1;
				t1->back = j;
				t4->forw = nx;
				nx->back = t4;
				return;
			}
	}
}

/* K5 (ttioccomm, 2 sites): `call _copyin ; inc SP,#k ; test r2 ; jp ne L` -> `jr ne L` written as the word -%117F (= %EE81; the guest `as` rejects the
   displacement, ILLEGAL VALUE, like userspace R16); then the backward `clrb %2C(rN) ; jp L` becomes `jr L` (the older c2/as take the short jump at -254 bytes) */
xk5()
{
	register struct node *p, *q;

	for (p = first.forw; p != 0; p = p->forw) {
		if (!(XN(p, CBR, JNE) && p->code == 0 && p->labno != 0 && (q = p->back) != 0 && XN(q, TST, 0) && equstr(q->code, "r2")
		 && (q = q->back) != 0 && q->op == INC && xkst(q->code, "SP,", "") && (q = q->back) != 0 && q->op == CALL && equstr(q->code, "_copyin")))
			continue;
		p->op = 0;
		p->subop = 0;
		p->code = "wval\t-%117F";
		for (q = p->forw; q != 0 && q->forw != 0; q = q->forw)
			if (XN(q, CLR, BYTE) && xkst(q->code, "%2C(r", "") && q->forw->op == JMP && q->forw->code == 0 && q->forw->labno != 0) {
				q->forw->op = JBR;
				break;
			}
		return;
	}
}

/* K6: `ld r2,X(rN) ; xor r2,#k ; ld X(rN),r2` -> the load is dropped.  This reproduces a FAULT of the original c2, not an optimisation: r2 does not
   hold X(rN) at the xor (ttyinput, `t_xstate ^= XPAGE`; doc/herkunft/tty2.md), so the kernel built with this rule has the original's bug on purpose
   (the original bytes are the goal of the reconstruction; the correct kernel is the one built without -xK).  Same condition as the host model k6(). */
xk6()
{
	register struct node *p, *q;
	register char *r, *e;

	for (p = first.forw; p != 0; p = p->forw) {
		if (!XN(p, MOV, 0) || !xkst(p->code, "r2,", "") || (r = xcomma(p->code)) == 0 || xcomma(r) != 0 || *r == 0)
			continue;
		for (e = r; *e; e++)
			;
		if (e[-1] != ')' || e[-2] < '0' || e[-2] > '9')
			continue;
		for (e -= 2; e > r && *e >= '0' && *e <= '9'; e--)
			;
		if (e <= r + 1 || e[0] != 'r' || e[-1] != '(')
			continue;
		if ((q = p->forw) == 0 || !XN(q, XOR, 0) || !xkst(q->code, "r2,#", "") || q->forw == 0 || !XN(q->forw, MOV, 0)
		 || !equstr(q->forw->code, copy(2, r, ",r2")))
			continue;
		p->back->forw = q;
		q->back = p->back;
	}
}

/* c2x -xK: the unit of c2 (input() stops behind the `E` node of the NEXT function) continues the function whose `~~name:` comment ended the unit before,
   so the rule bits are those found at the tail of the previous unit; the tail of this unit is looked at afterwards */
xkpass()
{
	register struct node *p;
	register i;

	if (xkmask & 1)
		xk1();
	if (xkmask & 2)
		xk2();
	if (xkmask & 4)
		xk3();
	if (xkmask & 8)
		xk4();
	if (xkmask & 16)
		xk5();
	if (xkmask & 32)
		xk6();
	xkmask = 0;
	for (p = first.forw; p != 0 && p->forw != 0; p = p->forw)
		;
	if (p != 0 && p->op == EROU)
		for (i = 0, p = p->back; i < 4 && p != 0 && p != &first; i++, p = p->back)
			if (p->op == 0 && p->code != 0 && p->code[0] == '~' && p->code[1] == '~') {
				xkmask = xkfun(p->code);
				break;
			}
}
#endif
