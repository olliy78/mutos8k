/*
 *	ecvt converts to decimal
 *	the number of digits is specified by ndigit
 *	decpt is set to the position of the decimal point
 *	sign is set to 0 for positive, 1 for negative
 *
 * mutos-plus (plan 64, doc/plus/gleitkomma.md 8.4): V7 ecvt.c with ONE change, in the integer part.
 *
 * The V7 code collects the integer digits backwards from the END of its 80 byte buf (*--p1) and copies them to the front.  A value with 80 or more
 * integer digits (1e79 .. DBL_MAX has up to 309) therefore writes in front of buf, into whatever the linker put there (the print buffer, the stdio
 * tables).  The digits are now collected in a local array that holds every double (309 digits), and only as many leading digits as fit into buf are
 * copied.  Nothing else changes: values below 1e79 give the same string, decpt and sign as before (byte for byte, see tests/test_plus_ecvt.py).
 *
 * The caller of fcvt (fltpr pfloat) prints exactly decpt characters of the string and then ndigit more, without looking for the terminating NUL; it
 * writes them into the 134 byte buffer of doprnt.  So for fcvt the string must really be that long and must stay short: when decpt+ndigit does not
 * fit into buf (and the number has more than 17 integer digits, i.e. every digit beyond the 17th is noise of the 53 bit mantissa anyway) the integer
 * part is cut to the leading digits that fit, and decpt says so.  %f of 1e78 .. DBL_MAX thus prints the leading digits of the number (no NUL bytes, no
 * memory outside buf), but not its magnitude; %e and %g (ecvt) keep the true decpt.  Later BSD versions do the same kind of cut (they clamp ndigit to
 * the buffer and give up the surplus digits).
 */

char	*cvt();

#define	NDIG	80
#define	NTMP	320	/* DBL_MAX has 309 integer digits */
#define	NSIG	17	/* decimal digits a double really carries */

char*
ecvt(arg, ndigits, decpt, sign)
double arg;
int ndigits, *decpt, *sign;
{
	return(cvt(arg, ndigits, decpt, sign, 1));
}

char*
fcvt(arg, ndigits, decpt, sign)
double arg;
int ndigits, *decpt, *sign;
{
	return(cvt(arg, ndigits, decpt, sign, 0));
}

static char*
cvt(arg, ndigits, decpt, sign, eflag)
double arg;
int ndigits, *decpt, *sign;
{
	register int r2;
	double fi, fj;
	register char *p, *p1;
	static char buf[NDIG];
	char tmp[NTMP];
	int nk;
	double modf();

	if (ndigits<0)
		ndigits = 0;
	if (ndigits>=NDIG-1)
		ndigits = NDIG-2;
	r2 = 0;
	*sign = 0;
	p = &buf[0];
	if (arg<0) {
		*sign = 1;
		arg = -arg;
	}
	arg = modf(arg, &fi);
	p1 = &buf[NDIG];
	/*
	 * Do integer part
	 */
	if (fi != 0) {
		p1 = &tmp[NTMP];
		while (fi != 0 && p1 > &tmp[0]) {
			fj = modf(fi/10, &fi);
			*--p1 = (int)((fj+.03)*10) + '0';
			r2++;
		}
		nk = r2;
		if (nk > NDIG-1)
			nk = NDIG-1;
		if (eflag==0 && r2 > NSIG && r2+ndigits > NDIG-1) {
			nk = NDIG-1-ndigits;
			if (nk < NSIG)
				nk = NSIG;
			r2 = nk;
		}
		while (nk-- > 0)
			*p++ = *p1++;
	} else if (arg > 0) {
		while ((fj = arg*10) < 1) {
			arg = fj;
			r2--;
		}
	}
	p1 = &buf[ndigits];
	if (eflag==0)
		p1 += r2;
	*decpt = r2;
	if (p1 < &buf[0]) {
		buf[0] = '\0';
		return(buf);
	}
	while (p<=p1 && p<&buf[NDIG]) {
		arg *= 10;
		arg = modf(arg, &fj);
		*p++ = (int)fj + '0';
	}
	if (p1 >= &buf[NDIG]) {
		buf[NDIG-1] = '\0';
		return(buf);
	}
	p = p1;
	*p1 += 5;
	while (*p1 > '9') {
		*p1 = '0';
		if (p1>buf)
			++*--p1;
		else {
			*p1 = '1';
			(*decpt)++;
			if (eflag==0) {
				if (p>buf)
					*p = '0';
				p++;
			}
		}
	}
	*p = '\0';
	return(buf);
}
