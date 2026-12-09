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

#ifdef C2X_AS
/* c2x -xD, yylex of `as` (original 0AA8): no codemove() of a block that follows `ld _g904a,#%1|4 ; jp L` (the tail `ch = *s++` loop
 * and the default block of the inner switch): the original c2 left both in source order.  The dispatch block (starts with `test r2`)
 * is still moved.  Returns 1 if the block at the target of the jump p is to stay. */
xasmove(p)
struct node *p;
{
	register struct node *a, *b;

	a = p->ref;
	while (a->op == LABEL && a->forw)
		a = a->forw;
	if (a->op == TST)
		return(0);
	a = p->ref;
	while (a->op == LABEL && a->back)
		a = a->back;
	if (a->op != JMP && a->op != JBR)
		return(0);
	if ((b = a->back) == 0 || b->op != MOV || b->code == 0)
		return(0);
	return(equstr(b->code, "_g904a,#%1") || equstr(b->code, "_g904a,#%4"));
}
#endif

#ifdef C2X_AS
/* c2x -xD, cpool of `as` (original 3EC0), early part (before the first iterate()): the original keeps the overflow block of
 *	ld r0,_gca06 ; cp r0,#_gca06 ; jp lo L ; push ; call _prmsg ; inc sp ; xor r2,r2 ; jp Lret ; L:
 * in front of this test (behind the `jp` of the '\n' case) and branches to it with `jp hs`; the code after the test then runs straight on. */
xapool1()
{
	register struct node *p, *a, *e, *t;

	for (p = first.forw; p != 0; p = p->forw) {
		if (p->op != CBR || p->subop != JLO || p->ref == 0 || (a = p->back) == 0 || a->op != CMP || a->code == 0)
			continue;
		if (!equstr(a->code, "r0,#_gca06") || (a = a->back) == 0 || a->op != MOV)
			continue;
		if ((a = p->forw) == 0 || a->op != PUSH || (e = a->forw) == 0 || e->op != CALL || (e = e->forw) == 0 || e->op != INC)
			continue;
		if ((e = e->forw) == 0 || e->op != XOR || (e = e->forw) == 0 || (e->op != JBR && e->op != JMP) || e->forw != p->ref)
			continue;
		for (t = p->back->back->back; t->op == LABEL; t = t->back)	/* the labels in front of `ld r0,_gca06` */
			;
		if (t->op != JBR && t->op != JMP)
			continue;
		p->forw = e->forw;		/* cut the block out ... */
		e->forw->back = p;
		a->back = t;			/* ... and put it behind t, in front of the labels */
		e->forw = t->forw;
		t->forw->back = e;
		t->forw = a;
		decref(p->ref);
		t = insertl(a);
		p->ref = t;
		p->labno = t->labno;
		p->subop = JHIS;
		return;
	}
}
#endif

#ifdef C2X_AS
/* a->forw = b, b->back = a */
xalink(a, b)
struct node *a, *b;
{
	a->forw = b;
	b->back = a;
}

/* first node of the label chain in front of p (p itself if no label) */
struct node *
xalab(p)
register struct node *p;
{
	while (p->back && p->back->op == LABEL)
		p = p->back;
	return(p);
}

/* node p is `cp <operand>` with the operand text s, followed by a CBR of subop sub */
xacmp(p, s, sub)
register struct node *p;
char *s;
{
	if (p == 0 || p->op != CMP || p->code == 0 || !equstr(p->code, s))
		return(0);
	return(p->forw != 0 && p->forw->op == CBR && p->forw->subop == sub);
}

/* the loop of the '!' case, `call _input ; ld r13,r2 ; cp r13,#%21 ; jp ne Lloop ; jp Lout`, is `jp eq Lout ; jp Lloop` in the original */
xapool3(z)
register struct node *z;
{
	register struct node *c, *j;
	struct node *r;
	int l;

	while (z != 0 && z->op == LABEL)
		z = z->forw;
	if (z == 0 || z->op != CALL || (c = z->forw) == 0 || c->op != MOV || (c = c->forw) == 0 || c->op != CMP || c->code == 0)
		return;
	if (!equstr(c->code, "r13,#%21") || (j = c->forw) == 0 || j->op != CBR || j->subop != JNE || (z = j->forw) == 0 || z->op != JMP)
		return;
	r = j->ref;
	l = j->labno;
	j->subop = JEQ;
	j->ref = z->ref;
	j->labno = z->labno;
	z->ref = r;
	z->labno = l;
}

/* c2x -xD, cpool of `as`, late part (behind the last jump pass, before shortjmp): the original lays the end of the `for (;;) switch`
 * out as  jp H ; N(newline case) ; B(overflow) ; D(default) ; H: ld r2,r13 ; cp r2,#10 ; jp eq N ; cp r2,#12 ; jp eq N ; cp r2,#13 ; jp eq N ;
 * cp r2,#33 ; jp ne D ; (the '!' case),  our c2 produces  jp H ; R ; D ; H: ld r2,r13 ; cp r2,#10 ; jp ne R ; N ; B ; ('!' case)  with
 * R = the remaining three compares (the last `jp eq` goes to the '!' case).  Swap the segments NB and R and reverse the two branches. */
xapool2()
{
	register struct node *p, *hb, *r1a, *r1b, *da, *db, *ha, *na, *nb, *z, *c;
	struct node *ln, *ld, *lr;

	for (hb = first.forw; hb != 0; hb = hb->forw) {
		if (hb->op != CBR || hb->subop != JNE || hb->ref == 0 || hb->back == 0 || hb->back->op != CMP || hb->back->code == 0)
			continue;
		if (!equstr(hb->back->code, "r2,#%A") || (p = hb->back->back) == 0 || p->op != MOV || !equstr(p->code, "r2,r13"))
			continue;
		ha = xalab(p);				/* H starts with its labels */
		lr = hb->ref;				/* R follows `jp H` and starts with this label */
		r1a = xalab(lr);
		if ((p = r1a->back) == 0 || p->op != JMP)
			continue;
		for (c = lr; c->op == LABEL; c = c->forw)
			;
		if (!xacmp(c, "r2,#%C", JEQ) || !xacmp(c->forw->forw, "r2,#%D", JEQ) || !xacmp(c->forw->forw->forw->forw, "r2,#%21", JEQ))
			continue;
		ln = c->forw->ref;			/* the label of the newline case (target of the first compare) */
		r1b = c->forw->forw->forw->forw->forw;	/* the last `jp eq` of R */
		da = r1b->forw;
		if (da == ha || (db = ha->back) == 0 || da->op != MOV || !equstr(da->code, "r0,_gca06"))
			continue;
		na = hb->forw;
		for (nb = na; nb != 0 && nb->op != PUSH; nb = nb->forw)
			;
		for (; nb != 0 && nb->op != JMP && nb->op != JBR; nb = nb->forw)
			;
		if (nb == 0 || nb->forw == 0 || ln == 0)
			continue;
		z = nb->forw;				/* the '!' case */
		if (nonlab(r1b->ref) != nonlab(z))
			continue;
		/* old: p R D H NB z   new: p NB D H R z */
		xalink(p, na);
		xalink(nb, da);
		xalink(db, ha);
		xalink(hb, r1a);
		xalink(r1b, z);
		xapool3(z);
		for (c = na; c != nb; c = c->forw)	/* cpool: the `jp cret` block behind the newline case moves behind the overflow block */
			if (c->op == JMP && c->code != 0 && equstr(c->code, "cret") && c->back->op == LABEL && c->back == nb->ref)
				break;
		if (c != nb)
			xamove(c, nb);
		decref(hb->ref);
		hb->subop = JEQ;
		hb->ref = ln;
		hb->labno = ln->labno;
		ln->refc++;
		decref(r1b->ref);
		ld = insertl(da);
		r1b->subop = JNE;
		r1b->ref = ld;
		r1b->labno = ld->labno;
		return;
	}
}
#endif

#ifdef C2X_AS
/* the block f..q (labels and `jp cret`, q) moves to the place of the jump j to its first label; where it stood, `jp <label>` takes over */
xamove(q, j)
register struct node *q, *j;
{
	register struct node *f, *n;

	f = xalab(q);
	n = (struct node *)alloc(sizeof first);
	n->op = JMP;
	n->subop = 0;
	n->labno = j->labno;
	n->ref = j->ref;
	n->code = 0;
	n->refc = 0;
	xalink(n, q->forw);
	xalink(f->back, n);
	xalink(j->back, f);
	xalink(q, j->forw);
}
#endif

#ifdef C2X_AS
/* c2x -xD, yylex of `as` (original 0AA8), late part: the original keeps the shared `jp cret` block (label Lr) of the function not at the top
 * but behind `ld r2,#%24` (the `jp Lr` there falls into it), so that the returns around it reach it with `jr`; at the top `xor r2,r2`
 * is followed by `jp Lr`.  Ours:  xor r2,r2 ; Lr: jp cret ... ld r2,#%24 ; jp Lr.  Moves the block (labels and jp cret) to the `jp Lr`. */
xaret()
{
	register struct node *q, *t, *r, *j;

	for (q = first.forw; q != 0; q = q->forw) {
		if (q->op != JMP || q->code == 0 || !equstr(q->code, "cret") || q->back == 0 || q->back->op != LABEL)
			continue;
		if ((t = xalab(q)->back) == 0 || t->op != XOR || t->code == 0 || !equstr(t->code, "r2,r2"))
			continue;
		for (r = q->forw; r != 0; r = r->forw)
			if (r->op == MOV && r->code != 0 && equstr(r->code, "r2,#%24"))
				break;
		if (r == 0 || (j = r->forw) == 0 || j->op != JMP || j->ref != q->back)
			continue;
		xamove(q, j);
		return;
	}
}
#endif
