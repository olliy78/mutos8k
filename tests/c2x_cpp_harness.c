/* Host harness for tests/test_c2x_cpp.py (W10am): compiles the real xqpass() of userspace/c2/c20.c (extracted text, included below as
 * xcpp_body.c) against a minimal node list.  stdin: one node per line `op subop labno code` (code `-` = none); stdout: the nodes after the pass. */
#include "c2.h"
#include <stdlib.h>
#include <string.h>
#define C2X_CPP 1
#define XN(n, o, s) ((n)->op == (o) && (n)->subop == (s))
char *alloc(n) { return calloc(1, n + 8); }
char *copy(na, a) char *a; { char *r = malloc(strlen(a) + 1); strcpy(r, a); return r; }
equstr(ap1, ap2) char *ap1, *ap2;
{
	register char *p1, *p2;
	p1 = ap1; p2 = ap2;
	if (*p1 == '#' && *p2 == '#') { if (*++p1 == '%') p1++; if (*++p2 == '%') p2++; }
	do { if (*p1++ != *p2) return(0); } while (*p2++);
	return(1);
}
char *xcomma(s) register char *s;
{ while (*s && *s != ',') s++; return(*s ? s + 1 : 0); }
xhdeq(a, b) register char *a, *b;
{
	while (*a && *a != ',' && *a == *b) { a++; b++; }
	return((*a == 0 || *a == ',') && (*b == 0 || *b == ','));
}
xg(s, c) register char *s, *c;
{
	for (;;) {
		if (*c == '~') return(1);
		if (*c == '*') { c++; while (*s && *s != ',') s++; }
		else if (*c != *s) return(0);
		else if (*c == 0) return(1);
		else { c++; s++; }
	}
}
xins(p, s) register struct node *p; char *s;
{
	register struct node *np;
	np = (struct node *)alloc(sizeof first);
	np->op = MOV; np->subop = 0; np->labno = 0; np->ref = 0; np->refc = 0;
	np->code = s; np->forw = p->forw; np->back = p; p->forw->back = np; p->forw = np;
}
delnode(p) register struct node *p; { p->back->forw = p->forw; p->forw->back = p->back; nchange++; }
#include "xcpp_body.c"
int main()
{
	char buf[1024]; struct node *last = &first, *p;
	int op, sub, lab, k;
	char *t, *c;
	while (fgets(buf, sizeof buf, stdin)) {
		if ((t = strchr(buf, '\n')) != 0) *t = 0;
		if (sscanf(buf, "%d %d %d", &op, &sub, &lab) != 3) return 1;
		for (c = buf, k = 0; k < 3; k++) { c = strchr(c, ' '); c++; }
		p = (struct node *)alloc(sizeof first);
		p->op = op; p->subop = sub; p->labno = lab;
		p->code = (c[0] == '-' && c[1] == 0) ? 0 : copy(1, c);
		p->back = last; last->forw = p; last = p;
	}
	xqpass();
	for (p = first.forw; p; p = p->forw)
		printf("%d %d %d %s\n", p->op, p->subop, p->labno, p->code ? p->code : "-");
	return 0;
}
