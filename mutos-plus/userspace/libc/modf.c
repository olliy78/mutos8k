/*
 * modf(x, ip): split x into an integer part (stored at *ip, as a double) and the fractional part (returned), both with the sign of x.
 *
 * mutos-plus (plan 64 U6): the shipped modf converted through a 64 bit integer (fldiq) and got SIGFPT for |x| >= 2^63; floor, ceil, ecvt (printf %f %e %g)
 * depend on it.  A double with |x| >= 2^52 has no fraction bits: the integer part is x itself and the fraction 0 (decision of the owner, plan 64 section 3d).
 * Below that the integer part is x with the fraction bits of the mantissa cleared (integer arithmetic on the four words, no floating point instruction
 * but the one subtraction that makes the fraction), so every case is exact.
 */
union dw {
	double d;
	unsigned w[4];
};

double
modf(x, ip)
double x;
double *ip;
{
	union dw u, v;
	register e, i;
	int n;

	u.d = x;
	e = (u.w[0] >> 4) & 03777;
	if (e >= 1023 + 52) {
		*ip = x;
		return(0);
	}
	v.w[0] = u.w[0];
	v.w[1] = u.w[1];
	v.w[2] = u.w[2];
	v.w[3] = u.w[3];
	if (e < 1023) {
		v.w[0] &= 0100000;
		v.w[1] = v.w[2] = v.w[3] = 0;
	} else {
		n = 1023 + 52 - e;
		for (i = 3; n >= 16; i--) {
			v.w[i] = 0;
			n -= 16;
		}
		if (n > 0)
			v.w[i] &= ~((1 << n) - 1);
	}
	*ip = v.d;
	return(x - v.d);
}
