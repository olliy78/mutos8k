/* overlay 1 */
#include "ovt.h"

static int sq(x)
{
	return(x * x);
}

static int dbl(x)
{
	return(x + x);
}

a_inc(x)
{
	return(x + 1);
}

int c_neg();

/* static functions and a function of another overlay, addresses in data */
int (*ftab[])() = { sq, dbl, a_inc, c_neg };

a_fcall(i, x)
{
	return((*ftab[i])(x));
}

int (*a_ptr())()
{
	return(sq);
}

int (*a_ptr2())()
{
	return(ftab[0]);
}

a_add(x, y)
{
	return(x + y);
}

a_many(a, b, c, d, e)
{
	return(a * 10000 + b * 1000 + c * 100 + d * 10 + e);
}

a_rec(n)
{
	if (n <= 0)
		return(0);
	return(n + a_rec(n - 1));
}

a_mut(n)
{
	if (n == 0)
		return(1);
	return(b_mut(n - 1) + 1);
}

long
a_long(n)
{
	return(0x12345678L + n);
}

a_sw(x)
{
	switch (x) {
	case 0: return(10);
	case 1: return(11);
	case 2: return(13);
	case 3: return(17);
	case 4: return(19);
	case 5: return(23);
	case 6: return(29);
	case 7: return(31);
	default: return(-1);
	}
}

/* setjmp in this overlay, longjmp from deep in overlay 2 and 3 */
a_catch(d)
{
	register int v;
	int r;

	r = 0;
	if ((v = setjmp(jin)) == 0) {
		r = b_throw(d);
		return(-1);
	}
	return(v * 100 + a_add(r, 1) + b_cross(1) + a_inc(0));
}

a_cat3(d)
{
	register int v;

	if ((v = setjmp(jin)) == 0) {
		b_viar(d);
		return(-1);
	}
	return(v * 10 + a_add(1, 1) + c_add(1, 1));
}

int a_hand();

a_sig(n)
{
	signal(n, a_hand);
	kill(getpid(), n);
	return(a_add(nsig, 0) + b_cross(2));
}

/* handler in overlay 1: calls into overlays 2 and 3 */
a_hand(n)
{
	nsig++;
	if (b_cross(3) != b_cross(3) || c_add(2, 3) != 5 || a_add(2, 2) != 4)
		sigbad++;
}

int x_out();

/* the handler longjmps out of the signal to this overlay */
a_sigout()
{
	register int v;

	if ((v = setjmp(jin)) == 0) {
		signal(SIGQUIT, x_out);
		b_raise(SIGQUIT);
		return(-1);
	}
	return(v + a_rec(3) + b_cross(3) + c_add(1, 1));
}

/* called by the handler in overlay 3: down here, up to overlay 2, longjmp back */
a_hjump(d)
{
	if (d > 0)
		a_hjump(d - 1);
	else
		b_hjump();
}
