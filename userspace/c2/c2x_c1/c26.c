#
/*
 *	 C object code improver (MUTOS 8000 c2), part seven: the "old c2 single sites" group of c2x (flag 1, variant c2xc1, W10ao/W10ar).
 *
 * Not part of the standard c2 and not compiled by the standard build: `c2gegen.py var c2xc1` copies this file as c26.c into the variant directory
 * of c2xc1 (own module like c22.c-c25.c: the symbol table of `as` has no room left in c20.c).  The pass xc1pass() runs last before output().
 */

#include "c2.h"

#ifdef C2X_C1
char	*xcomma(), *xhead();
/* c2x flag 1 (W10ao): R62 and R48, the two single sites of c1 (uspace.c2_emu_s, measured with the shipped c2 on c11.c / c12.c), a last pass before output.
   R62 `pop r2,@SP ; Lx: ld rN,r3 ; ld r2,X` (join of the getc() macro, r2 dead afterwards): the older c2 keeps the dead copy, `ld r2,r3 ; ld rN,r2` (c11; cmp has the same site).
   R48 `ld MEM,r2 ; pop r0,@SP ; cp r2,r0 ; jr cc ; ld r0,r2 ; cp r2,X` -> the older c2 reloads the stored variable: `ld r0,MEM ; cp r0,X` (c12; icheck has the same form).
   R61 (W10ar, cmp 3x) `ld MEM,r3 ; ld r2,r3 ; ldb rl3,@r2 ; xorb rh3,rh3 ; cp r3,#k ; jr ne L ; ld r2,MEM` -> `ld MEM,r3 ; ld r2,MEM ; ldb ; xorb ; cp ; jr ne L` (the reload behind the jump is dropped). */
int	xc1t[] = {
	XRC1, 2, XP(POP, XSA), "r2,@SP", XP(LABEL, XSA), 0, XP(MOV, 0), "r*,r3", XP(MOV, 0), "r2,~", 0,
	XRC1, 4, XP(MOV, 0), "-*,r2", XP(POP, XSA), "r0,@SP", XP(CMP, 0), "r2,r0", XP(CBRS, XSA), 0, XP(MOV, 0), "r0,r2", XP(CMP, 0), "r2,~", 0,
	XRC1, 0, XP(MOV, BYTE), "@r2,#%FF", 0,
	XRC1, 0, XP(BIC, 0), "r*,#%FF", XP(MOV, 0), "r*,r*", XP(CMP, 0), "r*,~", 0,
	XRC1, 0, XP(MOV, 0), "*,r*", XP(TST, 0), "r*", XP(CBRS, XSA), 0, XP(MOV, 0), "r0,r*", XP(CMP, 0), "r*,~", 0,
	XRC1, 0, XP(MOV, LONG), "rr0,rr2", XP(CMP, LONG), "rr2,~", XP(CBRS, XSA), 0, 0,
	XRC1, 0, XP(DIV, LONG), "rq0,rr4", XP(MOV, 0), "r*,r3", 0,
	XRC1, 0, XP(MOV, 0), "r3,~", XP(MOV, BYTE), "rl0,@r2", XP(CMP, BYTE), "rl0,@r3", XP(CBRS, JEQ), 0, XP(MOV, 0), "r2,r3", XP(TST, BYTE), "@r2", 0,
	XRC1, 0, XP(MOV, BYTE), "rl*,~", XP(XOR, BYTE), "rh*,rh*", XP(MOV, BYTE), "rl*,rl*", 0,
	XRC1, 0, XP(BIC, 0), "r*,#~", XP(BIS, 0), "r*,r*", 0,
	XRC1, 0, XP(MOV, 0), "-*,r3", XP(MOV, 0), "r2,r3", XP(MOV, BYTE), "rl3,@r2", XP(XOR, BYTE), "rh3,rh3", XP(CMP, 0), "r3,#~", XP(CBRS, JNE), 0, XP(MOV, 0), "r2,~", 0,
	XRC1, 0, XP(TST, 0), "~", XP(CBRS, XSA), 0, XP(CBRS, XSA), 0, XP(MOV, 0), "r0,r2", XP(CMP, 0), "r2,~", 0,
	0};

/* number of a plain register name rN, -1 if it is not one */
xrn(s)
register char *s;
{
	register n;

	if (*s++ != 'r' || *s < '0' || *s > '9')
		return(-1);
	for (n = 0; *s >= '0' && *s <= '9'; s++)
		n = n * 10 + *s - '0';
	return(*s ? -1 : n);
}

xc1pass()
{
	register struct node *p;
	register char *c;

	for (p = first.forw; p != 0; p = p->forw)
		switch (xmt(p, xc1t, xfl3)) {
		case 1:
			if (equstr(p->code, "r2,r3"))
				break;
			c = xhead(p->code, 0);
			p->code = "r2,r3";
			xins(p, copy(2, c, ",r2"));
			break;
		case 2:
			xw[4]->code = copy(2, "r0,", xhead(xw[0]->code, 0));
			xw[5]->code = copy(2, "r0,", xcomma(xw[5]->code));
			break;
		case 3:		/* R35: `ldb @r2,#%FF` -> `ld r3,#%FF ; ldb @r2,rl3` (dcheck 1x) */
			xw[0]->subop = 0;
			xw[0]->code = "r3,#%FF";
			xins(xw[0], "@r2,rl3");
			xw[0]->forw->subop = BYTE;
			break;
		case 4:		/* R36: `and rB,#%FF ; ld rA,rB ; cp rB,M` -> `cp rA,M` (dcheck 1x; M is not a register, r0 is excluded) */
			c = xcomma(xw[2]->code);
			if (!equstr(xhead(xw[0]->code, 0), xcomma(xw[1]->code)) || !equstr(xhead(xw[2]->code, 0), xcomma(xw[1]->code)))
				break;
			if (c[0] == 'r') {
				if (c[1] == '0')
					break;
				while (*c && *c != '(')
					c++;
				if (*c == 0)
					break;
			}
			xw[2]->code = copy(2, xhead(xw[1]->code, 1), xcomma(xw[2]->code));
			break;
		case 5:		/* R37: `ld M,rN ; test rN ; jr cc ; ld r0,rN ; cp rN,X` -> the memory copy M (dcheck 1x) */
			c = xhead(xw[0]->code, 0);
			if (c[0] == 'r' || c[0] == '@' || equstr(c, "sp") || equstr(c, "fp"))
				break;
			if (!equstr(xcomma(xw[0]->code), xw[1]->code) || !equstr(xcomma(xw[3]->code), xw[1]->code) || !equstr(xhead(xw[4]->code, 0), xw[1]->code))
				break;
			xw[1]->code = c;
			xw[3]->code = copy(2, "r0,", c);
			xw[4]->code = copy(2, "r0,", xcomma(xw[4]->code));
			/* R4's r0 reuse: `jr cc ; ld r0,M ; cp r0,#k` right behind the chain keeps r0 (the older c2 had no reload) */
			if (xw[4]->forw->op == CBRS && xw[4]->forw->forw->op == MOV && equstr(xw[4]->forw->forw->code, xw[3]->code)) {
				xw[4]->forw->forw->forw->back = xw[4]->forw;
				xw[4]->forw->forw = xw[4]->forw->forw->forw;
			}
			break;
		case 6:		/* R46: `ldl rr0,rr2 ; cpl rr2,M ; jr cc` -> `cpl rr0,M` (icheck, mkfs); long part: `jr cc ; ld r5,X ; xor r4,r4 ; cpl rr2,rr4 ; jr cc ; pushl @SP,rr2`
			   reloads rr2 first and pushes rr0 (icheck 1x) */
			xw[1]->code = copy(2, "rr0,", xcomma(xw[1]->code));
			{
				register struct node *q;

				q = xw[2]->forw;
				if (q->op == MOV && q->subop == 0 && q->code[0] == 'r' && q->code[1] == '5' && q->code[2] == ','
				 && q->forw->op == XOR && equstr(q->forw->code, "r4,r4")
				 && q->forw->forw->op == CMP && q->forw->forw->subop == LONG && equstr(q->forw->forw->code, "rr2,rr4")
				 && q->forw->forw->forw->op == CBRS && q->forw->forw->forw->forw->op == PUSH
				 && equstr(q->forw->forw->forw->forw->code, "@SP,rr2")) {
					q->forw->forw->forw->forw->code = "@SP,rr0";
					xins(xw[2], "rr2,rr0");
					xw[2]->forw->subop = LONG;
				}
			}
			break;
		case 7:		/* R47: `divl rq0,rr4 ; ld rN,r3` -> `ld r2,r3 ; ld rN,r2` (icheck 1x) */
			c = xhead(xw[1]->code, 0);
			if (equstr(c, "r2"))
				break;
			xw[1]->code = "r2,r3";
			xins(xw[1], copy(2, c, ",r2"));
			break;
		case 8:		/* R67: `ld r3,M ; ldb rl0,@r2 ; cpb rl0,@r3 ; jr eq ; ld r2,r3 ; testb @r2` -> `ld r2,M` (dd 1x) */
			xw[4]->code = copy(2, "r2,", xcomma(xw[0]->code));
			break;
		case 9:		/* R8: `ldb rlA,M ; xorb rhA,rhA ; ldb rlB,rlA` -> `ldb rlB,M` (getty 1x) */
			c = xcomma(xw[0]->code);
			if (c[0] == 'r' && (c[1] == 'h' || c[1] == 'l'))
				break;
			if (!equstr(xcomma(xw[2]->code), xhead(xw[0]->code, 0)) || xhead(xw[0]->code, 0)[2] != xhead(xw[1]->code, 0)[2])
				break;
			xw[2]->code = copy(2, xhead(xw[2]->code, 1), c);
			break;
		case 10:	/* R9: `and rX,#k ; or rA,rX` (X = A+2) -> `and ; ld rA+1,rX ; or rA,rA+1` (getty 1x; single-digit registers only) */
			c = xhead(xw[1]->code, 0);
			if (xrn(c) < 0 || xrn(c) > 8 || xrn(xcomma(xw[1]->code)) != xrn(c) + 2 || !equstr(xhead(xw[0]->code, 0), xcomma(xw[1]->code)))
				break;
			{
				register char *t;

				t = alloc(3);
				t[0] = 'r';
				t[1] = xrn(c) + 1 + '0';
				t[2] = 0;
				xins(xw[0], copy(2, copy(2, t, ","), xcomma(xw[1]->code)));
				xw[1]->code = copy(2, copy(2, c, ","), t);
			}
			break;
		case 12:	/* R48 (icheck, generic form): `ld M,rN ; test M ; jr cc ; jr cc ; ld r0,rN ; cp rN,X` -> `ld r0,M ; cp r0,X` */
			if (xw[0]->code[0] == 'r' || xw[0]->code[0] == '@' || xw[0]->code[0] == '#')
				break;
			xw[3]->code = copy(2, "r0,", xw[0]->code);
			xw[4]->code = copy(2, "r0,", xcomma(xw[4]->code));
			break;
		case 11:
			if (!equstr(xhead(xw[0]->code, 0), xcomma(xw[6]->code)))
				break;
			xw[1]->code = copy(2, "r2,", xcomma(xw[6]->code));
			xw[6]->back->forw = xw[6]->forw;
			xw[6]->forw->back = xw[6]->back;
			break;
		}
}

/* c2x flag M (W10ar): R49-R58, the mkfs-only rules of the older c2 (uspace.c2_mkfs_s, doc/userspace/cmd_b3.md), node-level port of that text pass
   (same order, same state: xfwd = memory operand mirrored in r0 (R51), xali = register whose next use becomes r0 (R49)).  The long R46/R59 part of mkfs
   is done by xc1pass (R46) in the other group; this pass runs after the other c2x passes, on their final node list.
   R49 `ld M,rN [; test rN ; jr ..] ; ld r0,M ; cp r0,#k` -> `ld r0,rN ; cp r0,#k` (and the first `push @SP,rN` / `test rN` behind it uses r0);  R50 `cp @rN,#k` -> `ld r0,@rN ; cp r0,#k`;
   R51 after `ld r0,M ; cp r0,#k` a later `ld rN,M` -> `ld rN,r0`;  R52 `mult rr4,#k ; ld r4,r5 ; sub rX,r5` -> `sub rX,r4`;  R53 `call _getnum ; ld M,r3` -> `ld r2,r3 ; ld M,r2`;
   R54 `ldl M,rr4 ; testl rr4` -> `testl M`;  R55 `dp = x; dp += y` reloads rN behind the first store;  R56 `ld r4,@r3 ; sla r4,#4 ; add r2,r4` -> via r3;
   R57 `ld r3,M ; .. ; ld r2,r3 ; inc @r2,#1` -> `ld r2,M`;  R58 three nops behind a long load before the divl by 25 and the load again behind the store. */
char	*xfwd = 0, *xali = 0;

xisop(q, o, s)
register struct node *q;
{
	return(q != 0 && q->op == o && q->subop == s && q->code != 0);
}

/* s starts with t */
xpre(s, t)
register char *s, *t;
{
	while (*t)
		if (*s++ != *t++)
			return(0);
	return(1);
}

xlen(s)
register char *s;
{
	register n;

	for (n = 0; s[n]; n++)
		;
	return(n);
}

/* s ends with t */
xend(s, t)
register char *s, *t;
{
	register n, m;

	for (n = 0; s[n]; n++)
		;
	for (m = 0; t[m]; m++)
		;
	return(n >= m && equstr(s + n - m, t));
}

/* register operand or @-operand: the text the model's `reg` expression matches */
xregop(s)
register char *s;
{
	return(s[0] == '@' || xisreg2(s));
}

/* `rN,` (N = 1..9 followed by digits) at the start of c: the text behind the comma, else 0 */
char *
xrg(c)
register char *c;
{
	if (c[0] != 'r' || c[1] < '1' || c[1] > '9')
		return(0);
	for (c++; *c >= '0' && *c <= '9'; c++)
		;
	return(*c == ',' ? c + 1 : 0);
}

/* operand starts with a register of r0 (r0, rr0, rl0, rh0, rq0) as a whole word */
xr0(s)
register char *s;
{
	if (s[0] != 'r')
		return(0);
	s++;
	if (*s == 'r' || *s == 'l' || *s == 'h' || *s == 'q')
		s++;
	if (*s++ != '0')
		return(0);
	return(!((*s >= '0' && *s <= '9') || (*s >= 'A' && *s <= 'Z') || (*s >= 'a' && *s <= 'z') || *s == '_'));
}

xmkpass()
{
	register struct node *p, *q, *r;
	register char *c, *m;
	register i, n;

	xfwd = xali = 0;
	for (p = first.forw; p != 0; p = p->forw) {
		if (p->op == LABEL || p->op == CALL || p->op == JMP || p->op == CBR || (p->op == 0 && p->code && equstr(p->code, "ret")))
			xfwd = xali = 0;
		if (xali && !(p->op == CBRS || p->op == JBR || (xisop(p, CMP, 0) && xpre(p->code, "r0,#")))) {
			if (xisop(p, PUSH, 0) && xpre(p->code, "@SP,") && equstr(p->code + 4, xali))
				p->code = "@SP,r0";
			else if (xisop(p, TST, 0) && equstr(p->code, xali))
				p->code = "r0";
			xali = 0;
		}
		if (xfwd && xisop(p, MOV, 0) && (m = xrg(p->code)) != 0 && equstr(m, xfwd)) {	/* R51 */
			p->code = copy(2, xhead(p->code, 1), "r0");
			continue;
		}
		if (xisop(p, MOV, 0) && (m = xcomma(p->code)) != 0 && xrn(m) >= 0 && !(p->back->op == XOR && p->back->subop == BYTE)) {	/* R49 */
			c = xhead(p->code, 0);
			if (!xregop(c)) {
				q = p->forw;
				while (q != 0 && ((q->op == TST && q->subop == 0 && q->code && equstr(q->code, m)) || q->op == CBRS || q->op == JBR))
					q = q->forw;
				if (q != 0 && q->forw != 0 && xisop(q, MOV, 0) && xpre(q->code, "r0,") && equstr(q->code + 3, c)
				 && xisop(q->forw, CMP, 0) && xpre(q->forw->code, "r0,#")) {
					q->code = copy(2, "r0,", m);
					xali = m;
					xfwd = c;
					p = q->forw;
					continue;
				}
			}
		}
		if (xisop(p, CMP, 0) && p->code[0] == '@' && p->code[1] == 'r' && (c = xhead(p->code, 0)) && xrn(c + 1) >= 0
		 && (m = xcomma(p->code)) != 0 && m[0] == '#') {	/* R50 */
			p->op = MOV;
			p->code = copy(2, "r0,", c);
			xins(p, copy(2, "r0,", m));
			p->forw->op = CMP;
			p = p->forw;
			continue;
		}
		if (xisop(p, MOV, 0) && xpre(p->code, "r0,") && p->code[3] != '@' && p->code[3] != ',' && xcomma(p->code + 3) == 0
		 && xisop(p->forw, CMP, 0) && xpre(p->forw->code, "r0,#") && !xregop(p->code + 3))	/* R51 start */
			xfwd = p->code + 3;
		else if (xfwd && p->code && !(p->op == CMP || p->op == TST || p->op == CBRS || p->op == JBR || p->op == PUSH)
		 && (xr0(p->code) || (xpre(p->code, xfwd) && (p->code[xlen(xfwd)] == ',' || p->code[xlen(xfwd)] == 0))))
			xfwd = 0;
		if (p->back->op == MUL && p->back->code && xpre(p->back->code, "rr4,#") && xisop(p, MOV, 0) && equstr(p->code, "r4,r5")
		 && xisop(p->forw, SUB, 0) && xend(p->forw->code, ",r5") && xrn(xhead(p->forw->code, 0)) >= 0) {	/* R52 */
			p->forw->code = copy(2, xhead(p->forw->code, 1), "r4");
			p = p->forw;
			continue;
		}
		if (p->back->op == CALL && p->back->code && equstr(p->back->code, "_getnum") && xisop(p, MOV, 0) && p->code[0] == '-'
		 && xend(xhead(p->code, 0), "(FP)") && equstr(xcomma(p->code), "r3")) {	/* R53 */
			c = xhead(p->code, 1);
			p->code = "r2,r3";
			xins(p, copy(2, c, "r2"));
			p = p->forw;
			continue;
		}
		if (xisop(p, MOV, LONG) && p->code[0] != 'r' && equstr(xcomma(p->code), "rr4") && xisop(p->forw, TST, LONG) && equstr(p->forw->code, "rr4")) {	/* R54 */
			p->forw->code = xhead(p->code, 0);
			p = p->forw;
			continue;
		}
		if (xisop(p, MOV, 0) && p->code[0] == '-' && p->code[1] == '%' && xend(xhead(p->code, 0), "(FP)") && (m = xcomma(p->code)) != 0 && xrn(m) >= 0
		 && xisop(p->back, MOV, 0) && xpre(p->back->code, m) && p->back->code[xlen(m)] == ',' && xisop(p->forw, MOV, 0) && xpre(p->forw->code, "r3,")) {	/* R55 */
			n = 0;
			c = 0;
			for (q = p->forw, i = 0; q != 0 && i < 9; q = q->forw, i++) {
				if (q->op == LABEL || q->op == CALL || q->op == JMP || q->op == CBR || q->op == CBRS || q->op == JBR)
					break;
				if (xisop(q, ADD, 0) && xpre(q->code, m) && q->code[xlen(m)] == ',')
					n = 1;
				if (n && xisop(q, MOV, 0) && equstr(q->code, p->code)) {
					c = m;
					break;
				}
			}
			if (c) {
				xins(p, copy(2, copy(2, m, ","), xhead(p->code, 0)));
				p = p->forw;
				continue;
			}
		}
		if (xisop(p, ASL, 0) && equstr(p->code, "r4,#%4") && xisop(p->back, MOV, 0) && equstr(p->back->code, "r4,@r3")
		 && xisop(p->forw, ADD, 0) && equstr(p->forw->code, "r2,r4")) {	/* R56 */
			p->forw->code = "r2,r3";
			xins(p, "r3,r4");
			p = p->forw->forw;
			continue;
		}
		if (xisop(p, MOV, 0) && equstr(p->code, "r2,r3") && xisop(p->forw, INC, 0) && equstr(p->forw->code, "@r2,#%1")) {	/* R57 */
			for (q = p->back, i = 0; q != 0 && q->op != 0 && i < 7; q = q->back, i++)
				if (xisop(q, MOV, 0) && xpre(q->code, "r3,%") && xend(q->code, "(FP)")) {
					p->code = copy(2, "r2,", q->code + 3);
					p = p->forw;
					break;
				}
			if (q != 0 && q->op != 0 && i < 7)
				continue;
		}
		if (xisop(p, MOV, LONG) && xpre(p->code, "rr2,") && p->code[4] != 'r' && xisop(p->forw, MOV, LONG) && p->forw->code[0] != 'r'
		 && equstr(xcomma(p->forw->code), "rr2")) {	/* R58 */
			q = p->forw;
			r = q->forw;
			if (xisop(r, MOV, 0) && equstr(r->code, "r5,#%19") && xisop(r->forw, SXT, 0) && equstr(r->forw->code, "rr4")
			 && xisop(r->forw->forw, SXT, LONG) && equstr(r->forw->forw->code, "rq0")
			 && xisop(r->forw->forw->forw, DIV, LONG) && equstr(r->forw->forw->forw->code, "rq0,rr4")) {
				xins(q, p->code);
				q->forw->subop = LONG;
				for (i = 0; i < 3; i++) {
					xins(p, "");
					p->forw->op = XNOP;
					p->forw->code = 0;
				}
				p = q->forw;
				continue;
			}
		}
		if (xisop(p, MOV, LONG) && equstr(p->code, "rr0,rr2") && xisop(p->forw, CMP, LONG) && xpre(p->forw->code, "rr2,") && p->forw->code[4] != 'r'
		 && p->forw->forw->op == CBRS) {	/* R59 (mkfs): the same long form as R46 of icheck */
			q = p->forw->forw->forw;
			if (xisop(q, MOV, 0) && xpre(q->code, "r5,") && xisop(q->forw, XOR, 0) && equstr(q->forw->code, "r4,r4")
			 && xisop(q->forw->forw, CMP, LONG) && equstr(q->forw->forw->code, "rr2,rr4") && q->forw->forw->forw->op == CBRS
			 && xisop(q->forw->forw->forw->forw, PUSH, LONG) && equstr(q->forw->forw->forw->forw->code, "@SP,rr2")) {
				p->forw->code = copy(2, "rr0,", xcomma(p->forw->code));
				q->forw->forw->forw->forw->code = "@SP,rr0";
				xins(p->forw->forw, "rr2,rr0");
				p->forw->forw->forw->subop = LONG;
			}
		}
	}
}
#endif
