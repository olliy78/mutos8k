/* overlay 3 */
#include "ovi.h"

c_leaf(x)
{
	return(x + 3);
}

c_mid(x)
{
	return(a_leaf(x) + b_leaf(x) + c_leaf(x));
}

c_run(i)
{
	return(c_mid(i) + a_leaf(i));
}

c_h(n)
{
	signal(SIGINT, c_h);
	check();
}

/* leaves the signal with longjmp; the second delivery returns normally */
c_hj(n)
{
	signal(SIGINT, c_hj);
	if (once)
		check();
	else {
		once++;
		a_leaf(1);
		longjmp(jmain, 1);
	}
}
