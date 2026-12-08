#
/*
 *	 C object code improver (MUTOS 8000 c2), part eight: late label deletion of c2x (variant c2xas, W7w).
 *
 * Not part of the standard c2 and not compiled by the standard build: `c2gegen.py var c2xas` copies this file as c27.c into the variant directory
 * (own module: c20.c and c21.c have no room left in the symbol table of `as`).
 * Hypothesis under test (doc/userspace/wk_w7w.md, tenth step): the older c2 did not delete a label whose count fell to 0 at once in decref(), but
 * only in the next refcount().  So `jp L5` behind such a label is not unreachable code for the preceding `jp`, and codemove() finds its loop end.
 */

#include "c2.h"

#ifdef C2X_AS
/* refcount(): the deletion of an unreferenced label; under -xD decref() would only count down */
xadecr(p)
register struct node *p;
{
	if (xfl3 & XRAS) {
		nrlab++;
		delnode(p);
	} else
		decref(p);
}

/* c2x -xD: after the last iteration, delete the labels that decref() only counted down (the same test as the last loop of refcount) */
xaslate()
{
	register struct node *p, *lp;

	for (p = first.forw; p != 0; p = p->forw)
		if (p->op == LABEL && p->refc <= 0 && (lp = nonlab(p)) != 0 && lp->op && lp->op != JSW) {
			nrlab++;
			delnode(p);
		}
}
#endif
