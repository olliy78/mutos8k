/*
 * frexp(x, ip): returns m with 0.5 <= |m| < 1 and stores e at *ip so that x = m * 2^e; zero gives zero and 0.
 *
 * mutos-plus (plan 64 U6): the shipped frexp tested the whole first word including the sign for zero, so frexp(-0.0) normalised forever.  A double with an
 * exponent field of 0 is zero here (the kernel emulator knows no denormals).
 */
union dw {
	double d;
	unsigned w[4];
};

double
frexp(x, ip)
double x;
int *ip;
{
	union dw u;
	register e;

	u.d = x;
	e = (u.w[0] >> 4) & 03777;
	if (e == 0) {
		*ip = 0;
		return(x);
	}
	*ip = e - 1022;
	u.w[0] = (u.w[0] & 0100017) | (1022 << 4);
	return(u.d);
}
