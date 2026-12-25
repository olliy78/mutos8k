/* overlay 1 */
#include "ovi.h"

a_leaf(x)
{
	return(x + 1);
}

a_run(i)
{
	register int r;

	if ((r = setjmp(jin)) == 0) {
		b_down(3);
		return(-1);
	}
	return(r + b_leaf(i) + a_leaf(i) + c_mid(i));
}

a_back(d)
{
	if (d > 0)
		b_down(d - 1);
	else
		longjmp(jin, 11);
}

a_hjump(d, jb)
int *jb;
{
	if (d > 0)
		b_hjump(d - 1, jb);
	else
		longjmp(jb, 21);
}
