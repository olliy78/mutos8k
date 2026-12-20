/*
 * ldexp(x, n): returns x * 2^n.
 *
 * mutos-plus (plan 64 U6): V7 (ldexp11.s) returns +-HUGE with errno = ERANGE on overflow and zero on underflow.  The shipped ldexp multiplied by a
 * 2^n built from the exponent field without a range test: ldexp(1, -1100) returned a wrapped exponent field, ldexp(1, 1024) SIGFPT.
 * HUGE is the largest double.
 */
extern int errno;

union dw {
	double d;
	unsigned w[4];
};

double
ldexp(x, n)
double x;
int n;
{
	union dw u;
	long e;

	u.d = x;
	e = (u.w[0] >> 4) & 03777;
	if (e == 0)
		return(x);
	e += n;
	if (e <= 0)
		return(0);
	if (e >= 03777) {
		errno = 34;			/* ERANGE */
		u.w[0] = (u.w[0] & 0100000) | 0x7FEF;
		u.w[1] = u.w[2] = u.w[3] = 0xFFFF;
		return(u.d);
	}
	u.w[0] = (u.w[0] & 0100017) | ((unsigned)e << 4);
	return(u.d);
}
