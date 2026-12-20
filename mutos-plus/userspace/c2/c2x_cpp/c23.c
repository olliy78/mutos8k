#
/*
 *	 C object code improver (MUTOS 8000 c2), part four: the cpp-only rule group of c2x (flag P, W10am).
 *
 * Not part of the standard c2 and not compiled by the standard build: `c2gegen.py var c2xcpp` copies this file as c23.c into the
 * variant directory of c2xcpp (own module for the same reason as c22.c: c20.c has no room left in the symbol table of `as`).
 */

#include "c2.h"

char	*xcomma();
#ifdef C2X_CPP
/* c2x flag P (W10am): R101-R109, R111-R115, the cpp-only rules of the older c2 (host model uspace.c2_cpp_s, same conditions, same order), a last
 * pass before output.  The model walks the text of the shipped c2; here the walk is over the nodes and `out[-1]` is p->back (already rewritten).
 * R110 (`jr` -> `jp` at one place of cotoken) is not here: the layout of c2x decides that jump (doc/userspace/wk_w10am.md).
 * State: the constant that the last R102 store loaded into r2/r3 (xqt = register number, xqk = value), xqt = -1: none. */
int	xqt = -1;
int	xqk = 0;
char	*xqe = 0;	/* behind the register name that xqn() just parsed */

/* the number N of the register rN at s (xqe stands behind the digits), else -1 */
xqn(s)
register char *s;
{
	register n;

	if (*s++ != 'r' || *s < '0' || *s > '9')
		return(-1);
	n = 0;
	while (*s >= '0' && *s <= '9')
		n = n*10 + *s++ - '0';
	xqe = s;
	return(n);
}

/* the register variable r8..r13 at s, a whole operand (ends at a comma or the end): its number, else -1 */
xqrv(s)
register char *s;
{
	register n;

	n = xqn(s);
	return((n >= 8 && n <= 13 && (*xqe == 0 || *xqe == ',')) ? n : -1);
}

/* q is `ld rA,rB` (word) */
xqrr(q, a, b)
register struct node *q;
{
	register char *c;

	if (q == 0 || q->op != MOV || q->subop != 0 || (c = q->code) == 0 || xqn(c) != a || *xqe != ',')
		return(0);
	return(xqn(xqe + 1) == b && *xqe == 0);
}

/* q is a word `ld` with exactly the code text c */
xqld(q, c)
register struct node *q;
char *c;
{
	return(q != 0 && q->op == MOV && q->subop == 0 && q->code != 0 && equstr(q->code, c));
}

/* `_name` at s (name characters [A-Za-z0-9_]): the pointer behind it, 0 if s does not start with `_` */
char *
xqnm(s)
register char *s;
{
	if (*s++ != '_')
		return(0);
	while ((*s >= '0' && *s <= '9') || (*s >= 'A' && *s <= 'Z') || (*s >= 'a' && *s <= 'z') || *s == '_')
		s++;
	return(s);
}

/* q is a word `ld _name,t` (t = the text behind the comma, to the end of the code): the pointer to the comma, else 0 */
char *
xqst(q, t)
register struct node *q;
char *t;
{
	register char *e;

	if (q == 0 || q->op != MOV || q->subop != 0 || q->code == 0 || (e = xqnm(q->code)) == 0 || *e != ',')
		return(0);
	return(equstr(e + 1, t) ? e : 0);
}

/* new code text `a,b`: a and b each up to their first comma (or the end) */
char *
xqjn(a, b)
register char *a, *b;
{
	static char buf[48];
	register char *q;

	q = buf;
	while (*a && *a != ',')
		*q++ = *a++;
	*q++ = ',';
	while (*b && *b != ',')
		*q++ = *b++;
	*q = 0;
	return(copy(1, buf));
}

/* a conditional jump (jr cc / jp cc) */
xqcb(q)
register struct node *q;
{
	return(q != 0 && (q->op == CBR || q->op == CBRS));
}

/* R111: `ld r2,r10 ; ld r3,r2` -> `ld r3,r10` (the hash of lookup) */
struct node *
xq111(p)
register struct node *p;
{
	if (xqld(p, "r3,r2") && xqld(p->back, "r2,r10")) {
		p->code = "r3,r10";
		return(p);
	}
	return(0);
}

/* R112: `call _strdex ; inc SP,#4 ; ld rV,r2 ; test rV` -> `test r2` */
struct node *
xq112(p)
register struct node *p;
{
	register struct node *q;
	register n;

	if (p->op == TST && p->subop == 0 && xcomma(p->code) == 0 && (n = xqrv(p->code)) >= 0 && xqrr(p->back, n, 2)
	    && XN(q = p->back->back, INC, 0) && equstr(q->code, "SP,#%4") && q->back && q->back->op == CALL && q->back->code
	    && equstr(q->back->code, "_strdex")) {
		p->code = "r2";
		return(p);
	}
	return(0);
}

/* R106: `ld r2,@rK ; ld rV,r2 ; test rV` -> `test r2` */
struct node *
xq106(p)
register struct node *p;
{
	register struct node *q;
	register char *c;
	register n;

	if (p->op == TST && p->subop == 0 && xcomma(p->code) == 0 && (n = xqrv(p->code)) >= 0 && xqrr(p->back, n, 2)
	    && (q = p->back->back) && q->op == MOV && q->subop == 0 && (c = q->code) && xg(c, "r2,@r~") && c[5] >= '0' && c[5] <= '9') {
		for (c += 5; *c >= '0' && *c <= '9'; c++)
			;
		if (*c == 0) {
			p->code = "r2";
			return(p);
		}
	}
	return(0);
}

/* R105: `ld r2,rV ; ld _M,r2 ; cp rV,X` -> `cp r2,X` */
struct node *
xq105(p)
register struct node *p;
{
	register n;

	if (p->op == CMP && p->subop == 0 && (n = xqrv(p->code)) >= 0 && xcomma(p->code) && xqst(p->back, "r2")
	    && xqrr(p->back->back, 2, n)) {
		p->code = xqjn("r2", xcomma(p->code));
		return(p);
	}
	return(0);
}

/* R113: `ldb rl0,rlN ; cpb rlN,X` -> `cpb rl0,X` (strdex) */
struct node *
xq113(p)
register struct node *p;
{
	register struct node *q;
	register char *c, *d;

	if (p->op == CMP && p->subop == BYTE && (c = p->code) && c[0] == 'r' && c[1] == 'l' && c[2] > '0' && c[2] <= '9' && (d = xcomma(c))
	    && (q = p->back) && q->op == MOV && q->subop == BYTE && q->code && xg(q->code, "rl0,rl~") && xhdeq(q->code + 4, c)
	    && xcomma(q->code + 4) == 0) {
		p->code = xqjn("rl0", d);
		return(p);
	}
	return(0);
}

/* R114: `and rX,#k ; ld rN,rX ; ld MEM,rN ; jr|jp eq|ne L` -> `test rN` before the jump (the rule R85 of ed, W10al2, for the long jump too) */
struct node *
xq114(p)
register struct node *p;
{
	register struct node *q;
	register char *d;
	register i, j;

	if ((p->op == CBR || p->op == CBRS) && (p->subop == JEQ || p->subop == JNE) && (q = p->back) && q->op == MOV && q->subop == 0 && q->code
	    && q->code[0] != 'r' && (d = xcomma(q->code)) && (i = xqn(d)) >= 0 && *xqe == 0 && (q = q->back) && q->op == MOV && q->subop == 0
	    && q->code && xqn(q->code) == i && *xqe == ',' && (j = xqn(xqe + 1)) >= 0 && *xqe == 0 && (q = q->back) && q->op == BIC
	    && q->subop == 0 && q->code && xqn(q->code) == j && xqe[0] == ',' && xqe[1] == '#') {
		xins(p->back, d);
		p->back->op = TST;
		return(p);
	}
	return(0);
}

/* R115: `ld r2,#ADDR ; ld _M,r2 ; add r2,#k` -> `ld r2,_M` behind the store (the older c2 reloads the stored value) */
struct node *
xq115(p)
register struct node *p;
{
	if (xqst(p, "r2") && p->back && p->back->op == MOV && p->back->subop == 0 && p->back->code && xg(p->back->code, "r2,#~")
	    && (p->forw && p->forw->op == ADD && p->forw->subop == 0 && p->forw->code && xg(p->forw->code, "r2,#~"))) {
		xins(p, xqjn("r2", p->code));
		return(p->forw);
	}
	return(0);
}

/* Differs from V7 (reconstructed from the MUTOS cpp binary, listing 249E): R116: `add r2,#_ARRAY ; cp @r2,#k` -> `add r2,#_ARRAY ; ld r0,@r2 ; cp r0,#k` (the older c2 loads R0 first also for an indexed array element: cpy.c yyparse,
 * yychk[yyact[yyn]] == YYERRCODE, 1 site; elsewhere R4 leaves `cp @rN,#k` alone (adb, tar)) */
struct node *
xq116(p)
register struct node *p;
{
	register struct node *q;

	if (p->op == CMP && p->subop == 0 && p->code && xg(p->code, "@r2,#~") && (q = p->back) && q->op == ADD && q->subop == 0 && q->code
	    && xg(q->code, "r2,#_~")) {
		p->code = xqjn("r0", xcomma(p->code));
		xins(q, "r0,@r2");
		return(p);
	}
	return(0);
}

/* R108: `sla r4,#1 ; sub r2,r4` -> `sla r4,#1 ; ld r3,r4 ; sub r2,r3` */
struct node *
xq108(p)
register struct node *p;
{
	if (p->op == SUB && p->subop == 0 && equstr(p->code, "r2,r4") && XN(p->back, ASL, 0) && equstr(p->back->code, "r4,#%1")) {
		xins(p->back, "r3,r4");
		p->code = "r2,r3";
		return(p);
	}
	return(0);
}

/* R109: `ld r13,r9 ; ld r2,r13` -> `ld r13,r9 ; ld r2,r9` */
struct node *
xq109(p)
register struct node *p;
{
	if (xqld(p, "r2,r13") && xqld(p->back, "r13,r9")) {
		p->code = "r2,r9";
		return(p);
	}
	return(0);
}

/* R107, first form: `ld r0,_M ; cp r0,#k ; jcc L ; ld r2,_M` -> the last one is `ld r2,r0` */
struct node *
xq107(p)
register struct node *p;
{
	register struct node *q;
	register char *c, *e;

	if (p->op == MOV && p->subop == 0 && (c = p->code) && xg(c, "r2,_~") && (e = xqnm(c + 3)) && *e == 0 && xqcb(p->back)
	    && (q = p->back->back) && q->op == CMP && q->subop == 0 && xg(q->code, "r0,#~")
	    && (q = q->back) && q->op == MOV && q->subop == 0 && xg(q->code, "r0,_~") && equstr(q->code + 3, c + 3)) {
		p->code = "r2,r0";
		return(p);
	}
	return(0);
}

/* the end of a frame variable `-%HEX(FP)` at s, 0 if there is none */
char *
xqfp(s)
register char *s;
{
	register n;

	if (s[0] != '-' || s[1] != '%')
		return(0);
	for (s += 2, n = 0; (*s >= '0' && *s <= '9') || (*s >= 'A' && *s <= 'F'); n++)
		s++;
	return((n > 0 && s[0] == '(' && s[1] == 'F' && s[2] == 'P' && s[3] == ')') ? s + 4 : 0);
}

/* R107, second form: `ld M,r2 ; ld r0,M ; cp r0,#k ; jcc L ; sla r2,#1` (M a frame variable) -> `ld r0,r2 ; cp r0,#k ; jcc L ; ld r2,r0 ; sla r2,#1` */
struct node *
xq107b(p)
register struct node *p;
{
	register struct node *q;
	register char *c, *e;

	if (p->op == MOV && p->subop == 0 && (c = p->code) && xg(c, "r0,-~") && (e = xqfp(c + 3)) && *e == 0
	    && (q = p->back) && q->op == MOV && q->subop == 0 && q->code && (e = xqfp(q->code)) && equstr(e, ",r2")) {
		for (c += 3, e = q->code; *c != 0 && *c == *e; c++, e++)
			;
		if (*c == 0 && *e == ',' && (q = p->forw) && q->op == CMP && xg(q->code, "r0,#~") && xqcb(q->forw)
		    && XN(q->forw->forw, ASL, 0) && equstr(q->forw->forw->code, "r2,#%1")) {
			p->code = "r0,r2";
			q = q->forw;
			xins(q, "r2,r0");
			return(q->forw);
		}
	}
	return(0);
}

/* R103: `ld r2,r3 ; cp r2,#k ; jp ugt L ; add r2,r3 ; ld r1,Ltab(r2)` -> `add r2,r2` (switch on a char value) */
struct node *
xq103(p)
register struct node *p;
{
	register struct node *q;

	if (p->op == ADD && p->subop == 0 && equstr(p->code, "r2,r3") && XN(p->back, CBR, JHI) && (q = p->back->back) && q->op == CMP
	    && q->subop == 0 && xg(q->code, "r2,#~") && xqld(q->back, "r2,r3") && p->forw && p->forw->op == MOV && p->forw->code
	    && xg(p->forw->code, "r1,L~")) {
		p->code = "r2,r2";
		return(p);
	}
	return(0);
}

/* R101, form 1: `ld r2,rV ; ld _M1,r2 ; ld _M2,rV` -> the last one stores r2 */
struct node *
xq101(p)
register struct node *p;
{
	register struct node *q;
	register char *d;

	if (p->op == MOV && p->subop == 0 && xg(p->code, "r2,r~") && (d = xcomma(p->code)) && xqrv(d) >= 0 && xqst(p->forw, "r2")
	    && (q = p->forw->forw) && xqst(q, d)) {
		q->code = xqjn(q->code, "r2");
		return(q);
	}
	return(0);
}

/* R101, form 2: `ld _M1,rV ; ld _M2,rV` -> `ld r2,rV ; ld _M1,r2 ; ld _M2,r2` (two stores of one register variable, `outp = inp = p`) */
struct node *
xq101b(p)
register struct node *p;
{
	register struct node *q;
	register char *e;

	if (p->op == MOV && p->subop == 0 && p->code && (e = xqnm(p->code)) && *e == ',' && xqrv(e + 1) >= 0 && (q = p->forw)
	    && xqst(q, e + 1) && !xhdeq(p->code, q->code)) {
		xins(p->back, xqjn("r2", e + 1));
		p->code = xqjn(p->code, "r2");
		q->code = xqjn(q->code, "r2");
		return(q);
	}
	return(0);
}

/* q starts the store of a constant through a pointer in r2: `ldb @r2,#k`, or the form of R102, `ldk|ld r3,#k ; ldb @r2,rl3` */
xqpst(q)
register struct node *q;
{
	register char *c;

	if (q == 0 || q->code == 0)
		return(0);
	c = q->code;
	if (q->op == MOV && q->subop == BYTE && xg(c, "@r2,#%~") && c[6]) {
		for (c += 6; (*c >= '0' && *c <= '9') || (*c >= 'A' && *c <= 'F'); c++)
			;
		return(*c == 0);
	}
	return((q->op == LDK || (q->op == MOV && q->subop == 0)) && xg(c, "r3,#%~") && q->forw && q->forw->op == MOV && q->forw->subop == BYTE
	    && q->forw->code && equstr(q->forw->code, "@r2,rl3"));
}

/* R104: `inc rV,#1 ; ldb @r2,#k` (post-increment store) where r2 was not loaded from rV right before: `ld r2,rV` goes in front of the inc */
struct node *
xq104(p)
register struct node *p;
{
	register char *c;
	register n;

	if (p->op == INC && p->subop == 0 && (n = xqrv(p->code)) >= 0 && (c = xcomma(p->code)) && equstr(c, "#%1") && xqpst(p->forw)
	    && !xqrr(p->back, 2, n)) {
		xins(p->back, xqjn("r2", p->code));
		return(p);
	}
	return(0);
}

/* R102: `ldb DST,#k` -> the constant is loaded first, `ldk rT,#k ; ldb DST,rlT` (`ld` for k > 15); T = 3 when DST uses r2 (`@r2`), else 2.
 * The later passes of c2 see the loaded constant: it is the form in which the older c2 optimised cpp (its tail merging of `ldb @r2,rl3`, jump
 * distances and loop windows follow from it), so xqunf() runs on the input of every function (xqpre) and not behind the optimiser. */
xqunf(p)
register struct node *p;
{
	register char *c, *d;
	register t;
	char rt[4];

	if (p->op != MOV || p->subop != BYTE || (d = xcomma(p->code)) == 0 || d[0] != '#' || d[1] != '%' || d[2] == 0)
		return(0);
	for (c = d + 2; (*c >= '0' && *c <= '9') || (*c >= 'A' && *c <= 'F'); c++)
		;
	if (*c)
		return(0);
	t = 2;
	for (c = p->code; c < d - 1; c++)
		if (c[0] == 'r' && c[1] == '2')
			t = 3;
	rt[0] = 'r';
	rt[1] = '0' + t;
	rt[2] = 0;
	xins(p->back, xqjn(rt, d));
	if (xhex(d + 2) <= 15)
		p->back->op = LDK;
	rt[1] = 'l';
	rt[2] = '0' + t;
	rt[3] = 0;
	p->code = xqjn(p->code, rt);
	return(t);
}

/* the value of the hexadecimal digits at s */
xhex(s)
register char *s;
{
	register k;

	for (k = 0; (*s >= '0' && *s <= '9') || (*s >= 'A' && *s <= 'F'); s++)
		k = k*16 + (*s <= '9' ? *s - '0' : *s - 'A' + 10);
	return(k);
}

/* late form of R102 (host model, same conditions): the constant is not loaded again when the last store left it in rT */
struct node *
xq102(p)
register struct node *p;
{
	register char *d;
	register k, t;

	if (p->op != MOV || p->subop != BYTE || (d = xcomma(p->code)) == 0 || d[0] != '#' || d[1] != '%')
		return(0);
	k = xhex(d + 2);
	if (t = xqunf(p)) {
		if (xqt == t && xqk == k)
			delnode(p->back);
		xqt = t;
		xqk = k;
		return(p);
	}
	return(0);
}

/* c2x flag P, early part: R102 on the input of one function (see xqunf) */
xqpre()
{
	register struct node *p;

	for (p = first.forw; p != 0; p = p->forw)
		if (p->code && p->op == MOV && p->subop == BYTE)
			xqunf(p);
}

/* every other node: the constant of R102 stays valid only across `ld r2,rN` and `inc rN,#1` */
xqrst(p)
register struct node *p;
{
	if (xg(p->code, "r2,r~") && p->op == MOV && p->subop == 0 && xcomma(p->code) && xqn(xcomma(p->code)) >= 0 && *xqe == 0)
		return;
	if (p->op == INC && p->subop == 0 && xqn(p->code) >= 0 && equstr(xqe, ",#%1"))
		return;
	xqt = -1;
}

xqpass()
{
	register struct node *p, *q;

	xqt = -1;
	for (p = first.forw; p != 0; p = p->forw) {
		if (p->code == 0) {		/* a label or a jump: no other rule applies, R114 does not touch the constant of R102 */
			if (xq114(p) == 0)
				xqt = -1;
			continue;
		}
		if ((q = xq111(p)) || (q = xq112(p)) || (q = xq106(p)) || (q = xq105(p)) || (q = xq113(p)) || (q = xq114(p)) || (q = xq115(p)) || (q = xq108(p)) || (q = xq109(p)) || (q = xq107(p))
		    || (q = xq116(p)) || (q = xq107b(p)) || (q = xq103(p)) || (q = xq101(p)) || (q = xq101b(p)) || (q = xq104(p)) || (q = xq102(p))) {
			p = q;
			continue;
		}
		xqrst(p);
	}
}
#endif
