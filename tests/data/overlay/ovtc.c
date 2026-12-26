/* overlay 3 */
#include "ovt.h"

c_add(x, y)
{
	return(x + y);
}

c_neg(x)
{
	return(-x);
}

long
c_long(x)
long x;
{
	return(x * 3 + a_long(0));
}

c_jump(v)
{
	longjmp(jin, v);
}

c_down(d)
{
	if (d > 0)
		a_down(d - 1);
	else
		longjmp(jin, 40);
}

a_down(d)
{
	c_down(d);
}

c_deep(n)
{
	if (n > 0)
		return(c_deep(n - 1) + b_cross(1));
	longjmp(jmain, 33);
}

x_out(n)
{
	nsig++;
	b_cross(5);
	longjmp(jin, 50);
}

/* a handler with its own setjmp/longjmp across overlays */
int c_hand();

c_sighj()
{
	signal(SIGINT, c_hand);
	kill(getpid(), SIGINT);
	return(c_add(nsig, 0) + b_cross(2) + a_add(1, 2));
}

c_hand(n)
{
	register int v;

	nsig++;
	if ((v = setjmp(jh)) == 0) {
		a_hjump(4);
		sigbad++;
	}
	if (v != 21 || b_cross(2) != 5 || c_add(v, 1) != 22)
		sigbad++;
}

