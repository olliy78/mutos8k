#
/*
 *	 C object code improver (MUTOS 8000 c2), part three: the ed-only rule group of c2x (flag E, W10al2).
 *
 * Not part of the standard c2 and not compiled by the standard build: `c2gegen.py var c2xed` copies this file as c22.c into the
 * variant directory of c2xed (own module, because c20.c alone has no room left in the symbol table of `as`, W10ak).
 */

#include "c2.h"

char	*xcomma();
#ifdef C2X_ED
/* c2x flag E (W10al2): R80-R89 and R91, the ed-only rules of the older c2 (host model uspace.c2_ed_s, same conditions, same order), a last pass before
 * output.  The model walks the text of the shipped c2; here the walk is over the nodes, `out[-1]` is p->back (already rewritten).  The state `mir` of the
 * model is xemm/xemo: slot k (0-15 word rN, 16-31 long rrN) holds the memory operand xemm[k] (text up to a comma or the end), xemo[k] is 1 after a load,
 * 2 after a store, 3 after a byte store (`xorb` before it).  R90 (loop test at the top) is not here: x4cnt() makes codemove() leave that loop alone. */
#define	XEND(c)	((c) == 0 || (c) == ',')
char	*xemm[32] = {0};
char	xemo[32] = {0};
char	xeb[] = "rh0,rh0";

/* mask of the word registers an operand names (rN, rlN, rhN: N; rrN: N, N+1; rqN: N..N+3); 0 if the operand is not a register */
xeregs(s)
register char *s;
{
	register k, n;

	if (*s++ != 'r')
		return(0);
	k = 1;
	if (*s == 'r')
		k = 3;
	else if (*s == 'q')
		k = 15;
	if (*s == 'h' || *s == 'l' || *s == 'r' || *s == 'q')
		s++;
	if (*s < '0' || *s > '9')
		return(0);
	n = 0;
	while (*s >= '0' && *s <= '9')
		n = n*10 + *s++ - '0';
	return(XEND(*s) ? k << n : 0);
}

/* number N of the operand at s when it is exactly rN (k = 0) or rrN (k = 1), else -1 */
xernum(s, k)
register char *s;
{
	register n;

	if (*s++ != 'r' || (k && *s++ != 'r') || *s < '0' || *s > '9')
		return(-1);
	n = 0;
	while (*s >= '0' && *s <= '9')
		n = n*10 + *s++ - '0';
	return(XEND(*s) ? n : -1);
}

/* the model's _ED_MEM: `[-]%HEX(FP)` or `_name`, ending at a comma or the end */
xeismem(s)
register char *s;
{
	register n;

	if (*s == '_') {
		s++;
		for (n = 0; (*s >= '0' && *s <= '9') || (*s >= 'A' && *s <= 'Z') || (*s >= 'a' && *s <= 'z') || *s == '_'; n++)
			s++;
		return(n > 0 && XEND(*s));
	}
	if (*s == '-')
		s++;
	if (*s++ != '%')
		return(0);
	for (n = 0; (*s >= '0' && *s <= '9') || (*s >= 'A' && *s <= 'F'); n++)
		s++;
	return(n > 0 && s[0] == '(' && s[1] == 'F' && s[2] == 'P' && s[3] == ')' && XEND(s[4]));
}

/* forget the slots that overlap the registers in mask m */
xekill(m)
register m;
{
	register i;

	for (i = 0; i < 32; i++)
		if (xemm[i] && ((i < 16 ? 1 << i : 3 << (i - 16)) & m))
			xemm[i] = 0;
}

/* forget the slots that hold the memory operand s */
xekmem(s)
register char *s;
{
	register i;

	for (i = 0; i < 32; i++)
		if (xemm[i] && xhdeq(xemm[i], s))
			xemm[i] = 0;
}

xeclr()
{
	register i;

	for (i = 0; i < 32; i++)
		xemm[i] = 0;
}

/* new code text `a,b` (a up to its first comma, b up to its comma or end) */
char *
xejoin(a, b)
register char *a, *b;
{
	static char buf[48];
	register char *q;

	q = buf;
	while (!XEND(*a))
		*q++ = *a++;
	*q++ = ',';
	while (!XEND(*b))
		*q++ = *b++;
	*q = 0;
	return(copy(1, buf));
}

/* does the operand text s name r3 (a register operand covering r3, `@r3`, or `r3)` inside an operand)? */
xerd3(s)
register char *s;
{
	register t;

	t = 1;
	for (; *s; s++) {
		if (t && ((xeregs(s) & 8) || (s[0] == '@' && s[1] == 'r' && s[2] == '3' && XEND(s[3]))))
			return(1);
		if (s[0] == 'r' && s[1] == '3' && s[2] == ')')
			return(1);
		t = *s == ',';
	}
	return(0);
}

/* o is the opcode of an instruction that writes its first operand (the complement of the model's _ED_NOWRITE) */
xewr(o)
{
	return((o >= LDIL && o <= XOR && o != TST && o != CMP) || (o >= MULS && o <= RES) || o == EX || o == POP || (o >= SRL && o <= LDCTL));
}

/* `~name:=rN` comment: N, else -1 */
xecmt(s)
register char *s;
{
	register n;

	if (*s++ != '~')
		return(-1);
	for (n = 0; (*s >= '0' && *s <= '9') || (*s >= 'A' && *s <= 'Z') || (*s >= 'a' && *s <= 'z') || *s == '_'; n++)
		s++;
	if (n == 0 || s[0] != ':' || s[1] != '=' || s[2] != 'r' || s[3] < '0' || s[3] > '9')
		return(-1);
	for (n = 0, s += 3; *s >= '0' && *s <= '9'; s++)
		n = n*10 + *s - '0';
	return(*s == 0 ? n : -1);
}

/* the line is a jump, a call, a label or `end`: the model forgets everything there */
xeedge(p)
register struct node *p;
{
	register char *c;

	c = p->code;
	return(p->op == LABEL || p->op == CALL || p->op == JMP || p->op == CBR || p->op == JBR || (p->op == 0 && c && c[0] == 'e' && c[1] == 'n' && c[2] == 'd'));
}

xedpass()
{
	register struct node *p, *q;
	register char *c, *d;
	struct node *lc, *b2, *b3;
	char *m, *r3m;
	int i, j, k, dr, sr, cs, ls, hx;

	xeclr();
	r3m = 0;
	ls = -1;
	lc = 0;
	for (p = first.forw; p != 0; p = p->forw) {
		cs = ls;			/* the model's `copy`: the register copy made by the line before */
		ls = -1;
		c = p->code;
		/* R87: a pending reload of r3 */
		if (r3m) {
			if (xeedge(p) || p->op == CBRS || (XN(p, MOV, 0) && c && xernum(c, 0) == 3))
				r3m = 0;
			else if (c && p->op != 0 && xerd3(c)) {
				xins(p->back, xejoin("r3", r3m));
				xemm[3] = r3m;
				xemo[3] = 1;
				r3m = 0;
			}
		}
		/* R91: a `jp eq` behind `cp r2,#%1FFF` fits a jr */
		if (p->op == CBR && p->subop == JEQ && XN(p->back, CMP, 0) && equstr(p->back->code, "r2,#%1FFF")) {
			p->op = CBRS;
			xeclr();
			continue;
		}
		if (xeedge(p)) {
			xeclr();
			continue;
		}
		if (p->op == 0) {
			if (c && (i = xecmt(c)) >= 0)
				xekill(1 << i);
			continue;
		}
		/* R85: `and rX,#k ; ld rN,rX ; ld MEM,rN ; jr eq|ne` -> `test rN` before the jump */
		if (p->op == CBRS && (p->subop == JEQ || p->subop == JNE) && (q = p->back) && (b2 = q->back) && (b3 = b2->back)
		    && XN(q, MOV, 0) && q->code[0] != 'r' && (d = xcomma(q->code)) && (j = xernum(d, 0)) >= 0 && xcomma(d) == 0
		    && XN(b2, MOV, 0) && xernum(b2->code, 0) == j && (d = xcomma(b2->code)) && (i = xernum(d, 0)) >= 0 && xcomma(d) == 0
		    && b3->op == BIC && b3->subop == 0 && xernum(b3->code, 0) == i && (d = xcomma(b3->code)) && d[0] == '#') {
			xins(q, xcomma(q->code));
			q->forw->op = TST;
			continue;
		}
		if (c == 0)
			continue;
		/* R82: `ld r3,rX ; xor r2,r2 ; div rr2,#k ; ex r2,r3` -> `ld r2,rX ; ld r3,r2 ; ...` */
		if (XN(p, MOV, 0) && xernum(c, 0) == 3 && (d = xcomma(c)) && xernum(d, 0) >= 0 && xcomma(d) == 0 && p->forw && XN(p->forw, XOR, 0)
		    && equstr(p->forw->code, "r2,r2") && (q = p->forw->forw) && XN(q, DIV, 0) && xg(q->code, "rr2,#~")
		    && (q = q->forw) && XN(q, EX, 0) && equstr(q->code, "r2,r3")) {
			p->code = xejoin("r2", d);
			xins(p, "r3,r2");
			xeclr();
			p = q;
			continue;
		}
		/* R84: `ld r3,r5 | div rr4,#k ; add|sub r2,r5` -> the difference is taken from r3 */
		if ((p->op == ADD || p->op == SUB) && p->subop == 0 && equstr(c, "r2,r5")
		    && ((XN(p->back, MOV, 0) && equstr(p->back->code, "r3,r5")) || (XN(p->back, DIV, 0) && xg(p->back->code, "rr4,#~")))) {
			if (p->back->op == DIV)
				xins(p->back, "r3,r5");
			p->code = "r2,r3";
			xekill(12);
			continue;
		}
		if (XN(p, CMP, 0) && (j = xernum(c, 0)) >= 0 && (d = xcomma(c))) {
			/* R86: while r0 holds the memory operand, compare with r0 */
			if (j != 0 && xeismem(d) && xemm[0] && xhdeq(xemm[0], d)) {
				p->code = xejoin(c, "r0");
				continue;
			}
			/* R81: `ld rA,rB ; cp rB,X` -> `cp rA,X` */
			if (cs >= 0 && j == cs) {
				p->code = xejoin(lc->code, d);
				continue;
			}
		}
		/* R88: `ldb rl2,X ; [xorb rh2,rh2] ; ld rV,r2` (V = 8..13) goes through r0 */
		if (XN(p, MOV, BYTE) && c[0] == 'r' && c[1] == 'l' && c[2] == '2' && c[3] == ',' && c[4] != 'r' && c[4]) {
			q = p->forw;
			hx = XN(q, XOR, BYTE) && equstr(q->code, "rh2,rh2");
			b2 = hx ? q->forw : q;
			if (XN(b2, MOV, 0) && (j = xernum(b2->code, 0)) >= 8 && j <= 13 && (d = xcomma(b2->code)) && equstr(d, "r2")) {
				p->code = xejoin("rl0", xcomma(c));
				if (hx)
					q->code = "rh0,rh0";
				else {
					xins(p, "rh0,rh0");
					p->forw->op = XOR;
					p->forw->subop = BYTE;
				}
				b2->code = xejoin(b2->code, "r0");
				xekill(1 | 1 << j);
				p = b2;
				continue;
			}
		}
		/* R89: `ldb rlN,X ; inc rN,#k ; ldb Y,rlN` keeps the `xorb rhN` behind the load */
		if (XN(p, MOV, BYTE) && c[0] == 'r' && c[1] == 'l' && c[2] >= '0' && c[2] <= '9' && c[3] == ',' && c[4]
		    && (q = p->forw) && q->op == INC && q->subop == 0 && q->code[0] == 'r' && q->code[1] == c[2] && q->code[2] == ',' && q->code[3] == '#'
		    && (b2 = q->forw) && XN(b2, MOV, BYTE) && (d = xcomma(b2->code)) && d - b2->code > 1 && d[0] == 'r' && d[1] == 'l' && d[2] == c[2] && d[3] == 0) {
			xeb[2] = xeb[6] = c[2];
			xins(p, copy(1, xeb));
			p->forw->op = XOR;
			p->forw->subop = BYTE;
			xekill(1 << (c[2] - '0'));
			p = p->forw;
			continue;
		}
		/* R87: `div rr2,.. | ldl rr2,rr4 ; ld -%X(FP),r3` -> `ld r2,r3 ; ld MEM,r2`, the next read of r3 reloads it */
		if (XN(p, MOV, 0) && c[0] == '-' && xeismem(c) && (d = xcomma(c)) && equstr(d, "r3")
		    && ((XN(p->back, DIV, 0) && xg(p->back->code, "rr2,~")) || (XN(p->back, MOV, LONG) && equstr(p->back->code, "rr2,rr4")))) {
			m = xejoin(c, "r2");
			xins(p, m);
			p->code = "r2,r3";
			xekmem(m);
			xekill(12);
			xemm[2] = m;
			xemo[2] = 2;
			r3m = m;
			p = p->forw;
			continue;
		}
		/* R80 and the bookkeeping behind it: `ld rB,rA` where rA holds MEM becomes `ld rB,MEM` */
		if (p->op == MOV && (p->subop == 0 || p->subop == LONG) && (d = xcomma(c)) && xcomma(d) == 0) {
			k = p->subop ? 16 : 0;
			sr = xernum(d, k != 0);
			dr = xernum(c, k != 0);
			if (sr >= 0 && dr >= 0 && sr != dr) {
				if (k == 0) {
					lc = p;
					ls = sr;
				}
				m = xemm[k + sr];
				if (m && !((q = p->forw) && q->op == INC && q->subop == 0 && xhdeq(q->code, d))
				    && ((xemo[k + sr] == 1 && (m[0] != '_' || dr < 8)) || xemo[k + sr] == 2)) {
					p->code = xejoin(c, m);
					d = xcomma(p->code);
					sr = -1;
				}
			}
			if (dr >= 0) {
				xekill(xeregs(c));
				if (xeismem(d)) {
					xemm[k + dr] = d;
					xemo[k + dr] = 1;
				} else if (sr >= 0 && xemm[k + sr]) {
					xemm[k + dr] = xemm[k + sr];
					xemo[k + dr] = xemo[k + sr];
				}
			} else if (xeismem(c)) {
				xekmem(c);
				if (sr >= 0 && xemm[k + sr] == 0) {
					xemm[k + sr] = c;
					xemo[k + sr] = XN(p->back, XOR, BYTE) ? 3 : 2;
				}
			} else
				xeclr();
			continue;
		}
		/* any other instruction: forget what it writes */
		if (xewr(p->op)) {
			if (i = xeregs(c)) {
				xekill(i);
				if (p->op == EX && (d = xcomma(c)))
					xekill(xeregs(d));
			} else if (xeismem(c))
				xekmem(c);
			else {
				for (d = c; !XEND(*d) && *d != '('; d++)
					;
				if (c[0] == '@' || *d == '(')
					xeclr();
			}
		}
	}
}
#endif
