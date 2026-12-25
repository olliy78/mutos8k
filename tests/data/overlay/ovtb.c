/* overlay 2 */
#include "ovt.h"

double gdbl = 3.25;

double
b_dbl()
{
	return(gdbl);
}

b_cross(n)
{
	return(a_add(n, c_add(n, 1)));
}

b_mut(n)
{
	if (n == 0)
		return(1);
	return(a_mut(n - 1) + 1);
}

b_apply(f, x)
int (*f)();
{
	return((*f)(x) + a_inc(x));
}

b_throw(d)
{
	if (d > 0)
		return(b_throw(d - 1) + 1);
	c_jump(9);
	return(0);
}

b_catch(d)
{
	register int v;

	if ((v = setjmp(jin)) == 0) {
		c_down(d);
		return(-1);
	}
	return(v + a_add(d, d) + b_apply(a_ptr(), 2));
}

b_viar(d)
{
	if (d > 0)
		b_viar(d - 1);
	else
		r_jump();
}

b_raise(n)
{
	kill(getpid(), n);
}

b_hjump()
{
	longjmp(jh, 21);
}
