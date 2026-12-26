/* overlay 2 */
#include "ovi.h"

int a_leaf();

int (*bfp)() = a_leaf;

b_leaf(x)
{
	return(x + x);
}

b_down(d)
{
	a_back(d);
}

b_run(i)
{
	return((*bfp)(i) + c_mid(i + 1) + b_leaf(i));
}

b_hjump(d, jb)
int *jb;
{
	a_hjump(d, jb);
}
