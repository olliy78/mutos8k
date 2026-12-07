/* Host harness for tests/test_c2x_k.py (W10ap): compiles the real xkpass() of userspace/c2/c2x_k/c25.c (extracted text, included below as
 * xk_body.c) against a minimal node list.  stdin: one node per line `op subop labno code` (code `-` = none); stdout: the nodes after the pass.
 * c2 hands the optimiser one UNIT at a time (input() stops behind the `E` node of the next function); the harness does the same: xkpass()
 * runs after every EROU node and at the end, the list is emptied in between. */
#include "c2.h"
#include <stdlib.h>
#include <string.h>
#define C2X_K 1
#define XN(n, o, s) ((n)->op == (o) && (n)->subop == (s))
char *alloc(n) { return calloc(1, n + 8); }
char *copy(na, a, b) char *a, *b; { char *r; if (na < 2) b = ""; r = malloc(strlen(a) + strlen(b) + 1); strcpy(r, a); strcat(r, b); return r; }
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
char *xhead(s, inc) register char *s;
{
	int n = 0; char *r;
	while (s[n] && s[n] != ',') n++;
	n += inc;
	r = malloc(n + 1); memcpy(r, s, n); r[n] = 0;
	return(r);
}
xins(p, s) register struct node *p; char *s;
{
	register struct node *np;
	np = (struct node *)alloc(sizeof first);
	np->op = MOV; np->subop = 0; np->labno = 0; np->ref = 0; np->refc = 0;
	np->code = s; np->forw = p->forw; np->back = p; p->forw->back = np; p->forw = np;
}
#include "xk_body.c"
struct node *last = &first;
void flush(void)
{
	struct node *p;
	xkpass();
	for (p = first.forw; p; p = p->forw)
		printf("%d %d %d %s\n", p->op, p->subop, p->labno, p->code ? p->code : "-");
	first.forw = 0; last = &first;
}
int main()
{
	char buf[1024]; struct node *p;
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
		if (op == EROU) flush();
	}
	flush();
	return 0;
}
