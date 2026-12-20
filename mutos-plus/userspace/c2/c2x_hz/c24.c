#
/*
 *	 C object code improver (MUTOS 8000 c2), part five: the late xorb insertion of c2x (variant c2xhz, W10am2).
 *
 * Not part of the standard c2 and not compiled by the standard build: `c2gegen.py var c2xhz` copies this file as c24.c into the variant directory
 * of c2xhz (own module: c21.c has no room left in the symbol table of `as`).
 * Not V7: reconstructed from the MUTOS binaries (doc/userspace/wk_w10am2.md).
 */

#include "c2.h"

#ifdef C2X_HZ
/*
 * c2x -x3 / -xt / -xr (R3, R10, R32), late part (W10am2): `xorb rhN,rhN ; cp rN,.. ; jr cc L ; add rN,.. | cp rN,.. | jr M` gets its second xorb behind the
 * jr cc also where the pattern exists only after the jump optimisation (c21: `ldb ; xorb ; jp L180`, the block at L180 `cp ; jr ugt ; add` is copied into the
 * jump, so hzkeep could not see it in rmove).  Same conditions as hzkeep, but only the short forms (jr cc, jr M: after shortjmp a jp stays a jp in the original): the first xorb does not follow a jr cc itself (no third member of a chain).
 * Run after hzpass; a second xorb that rmove kept is already there (the node behind the jr cc is an XOR then).
 */
hzins()
{
	register struct node *p, *q, *j, *n;
	register r;

	for (p = first.forw; p != 0; p = p->forw) {
		if (p->op != XOR || (q = p->forw) == 0 || q->op != CMP || (j = q->forw) == 0 || j->op != CBRS
		 || (n = j->forw) == 0 || p->back->op == CBR || p->back->op == CBRS)
			continue;
		dualop(p);
		if (rsz[RT1] != 'h' || (r = isreg(regs[RT1])) < 0 || !equstr(regs[RT1], regs[RT2]))
			continue;
		dualop(q);
		if (isreg(regs[RT1]) != r || rsz[RT1] != 0)
			continue;
		if (n->op == JBR)
			r = xfl & XR3;
		else if (n->op == ADD || n->op == CMP) {
			dualop(n);
			r = (isreg(regs[RT1]) == r && rsz[RT1] == 0) ? (xfl & (n->op == ADD ? XR10 : XR32)) : 0;
		} else
			r = 0;
		if (r) {
			xins(j, p->code);
			j->forw->op = XOR;
			j->forw->subop = BYTE;
		}
	}
}
#endif
