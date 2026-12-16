"""Plan 64 U6: the libm test: the cases (argument tables), the C driver (libmt.c, one forked child per call, raw words in and out) and the reference.

The reference of a regular case is the exact value (mpmath, 50 digits) rounded to double; the error of the guest is measured in ulp of that value
(`ulp_fehler`).  The cases with a domain or range error carry the result and the errno the V7 sources define (EDOM 33, ERANGE 34; HUGE = the largest double):
sqrt(<0) = 0 EDOM, log(<=0) = -HUGE EDOM, asin/acos(|x|>1) = 0 EDOM, pow(0, y<=0) and pow(<0, non-integer) = 0 EDOM, y0/y1/yn(<=0) = -HUGE EDOM,
exp(> ln HUGE) = HUGE ERANGE (through ldexp), exp(< -745) = 0.
"""
import math
import os
import struct
import sys

import mpmath

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import fpanw as F  # noqa: E402

mpmath.mp.dps = 50
HUGE = F.v7_atof("1.7e308")        # math.h of the libm: what the c1 makes of the constant
DBLMAX = 1.7976931348623157e308    # what ldexp returns on overflow
EDOM, ERANGE = 33, 34
E = math.e

# name -> (id, arity, [(args...)]) ; jn/yn: args = (n, x)
FALLE = {
    "sin": (0, 1, [(x,) for x in (0.0, 1e-5, 0.5, 1.0, 1.5707963267948966, 3.0, 6.28, 10.0, 100.0, 1e5, -2.5, -100.0)]),
    "cos": (1, 1, [(x,) for x in (0.0, 1e-5, 0.5, 1.0, 1.5707963267948966, 3.0, 6.28, 10.0, 100.0, 1e5, -2.5, -100.0)]),
    "tan": (2, 1, [(x,) for x in (0.0, 0.1, 0.5, 1.0, 1.5, -1.0, 2.0, 10.0, 100.0, -3.0)]),
    "asin": (3, 1, [(x,) for x in (0.0, 0.1, 0.5, -0.5, 0.9, 1.0, -1.0, 0.999999, 1.5, -2.0)]),
    "acos": (4, 1, [(x,) for x in (0.0, 0.1, 0.5, -0.5, 0.9, 1.0, -1.0, 0.999999, 1.5, -2.0)]),
    "atan": (5, 1, [(x,) for x in (0.0, 0.1, 1.0, -1.0, 10.0, 1e5, 1e-5, -50.0)]),
    "atan2": (6, 2, [(1.0, 1.0), (1.0, -1.0), (-1.0, 1.0), (-1.0, -1.0), (0.0, 1.0), (0.0, -1.0), (1.0, 0.0), (-1.0, 0.0), (3.0, 4.0), (1e-5, 1.0), (1e5, 1.0)]),
    "sinh": (7, 1, [(x,) for x in (0.0, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, -3.0, 20.0)]),
    "cosh": (8, 1, [(x,) for x in (0.0, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, -3.0, 20.0)]),
    "tanh": (9, 1, [(x,) for x in (0.0, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, -3.0, 20.0, 100.0)]),
    "exp": (10, 1, [(x,) for x in (0.0, 1.0, -1.0, 0.5, 2.5, 10.0, -10.0, 100.0, -100.0, 700.0, 709.0, 710.0, 1000.0, -740.0, -1000.0)]),
    "log": (11, 1, [(x,) for x in (1.0, 2.0, 0.5, 10.0, 0.1, 1e-5, 1e5, E, 1e300, 1e-300, 0.0, -1.0)]),
    "log10": (12, 1, [(x,) for x in (1.0, 10.0, 100.0, 0.001, 2.0, 0.5, 1e300, 1e-10, 0.0, -5.0)]),
    "pow": (13, 2, [(2.0, 10.0), (2.0, 0.5), (10.0, -2.0), (2.5, 3.5), (0.5, 0.5), (-2.0, 3.0), (-2.0, 2.0), (-2.0, 0.5), (0.0, 0.0), (0.0, 2.0), (0.0, -1.0),
                    (1.0001, 10000.0), (10.0, 300.0), (10.0, -300.0), (7.0, 0.0), (2.0, 1000.0), (10.0, 400.0)]),
    "sqrt": (14, 1, [(x,) for x in (0.0, 1.0, 2.0, 4.0, 0.25, 1e10, 1e-10, 3.14159, 1e300, 1e-300, -1.0, 123456.789)]),
    "hypot": (15, 2, [(3.0, 4.0), (1.0, 1.0), (1e10, 1e-10), (0.0, 0.0), (5.0, 12.0), (1e150, 1e150), (-3.0, 4.0)]),
    "floor": (16, 1, [(x,) for x in (2.5, -2.5, 0.5, -0.5, 0.0, 2.0, -2.0, 10000000000.5, 4503599627370495.5, 4503599627370496.0, 9007199254740992.0, 2.0 ** 63, -(2.0 ** 63),
                                     2.0 ** 64, 1e300, -1e300)]),
    "ceil": (17, 1, [(x,) for x in (2.5, -2.5, 0.5, -0.5, 0.0, 2.0, -2.0, 10000000000.5, 4503599627370495.5, 4503599627370496.0, 9007199254740992.0, 2.0 ** 63, -(2.0 ** 63),
                                    2.0 ** 64, 1e300, -1e300)]),
    "fabs": (18, 1, [(x,) for x in (-3.0, 3.0, 0.0, -0.0, -1e300, 1e-300)]),
    "j0": (19, 1, [(x,) for x in (0.0, 0.5, 1.0, 2.0, 2.404825557695773, 5.0, 8.0, 10.0, 50.0, 100.0, -1.0, -5.0)]),
    "j1": (20, 1, [(x,) for x in (0.0, 0.5, 1.0, 2.0, 3.8317059702075125, 5.0, 8.0, 10.0, 50.0, 100.0, -1.0, -5.0)]),
    "y0": (21, 1, [(x,) for x in (0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 50.0, 0.0, -1.0)]),
    "y1": (22, 1, [(x,) for x in (0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 50.0, 0.0, -1.0)]),
    "jn": (23, 2, [(0, 1.0), (1, 2.0), (2, 3.0), (3, 5.0), (5, 10.0), (10, 10.0), (2, 0.5), (-1, 2.0), (-3, 1.0)]),
    "yn": (24, 2, [(2, 1.0), (3, 5.0), (5, 10.0), (2, 0.5), (10, 10.0)]),
}
NAMEN = sorted(FALLE, key=lambda n: FALLE[n][0])


def liste():
    """[(name, index within the function, args)]"""
    return [(n, i, a) for n in NAMEN for i, a in enumerate(FALLE[n][2])]


def quelle():
    zeilen, namen = [], ",\n".join('\t"%s"' % n for n in NAMEN)
    for n, i, a in liste():
        fid, ar, _ = FALLE[n]
        if n in ("jn", "yn"):
            zeilen.append("\t%d, %d, 0, 0, 0, 0, 0x%04X, 0x%04X, 0x%04X, 0x%04X," % ((fid, a[0]) + tuple(F.bits(a[1]))))
        else:
            b0 = F.bits(a[0])
            b1 = F.bits(a[1]) if ar == 2 else (0, 0, 0, 0)
            zeilen.append("\t%d, 0, 0x%04X, 0x%04X, 0x%04X, 0x%04X, 0x%04X, 0x%04X, 0x%04X, 0x%04X," % ((fid,) + tuple(b0) + tuple(b1)))
    return """/* Plan 64 U6: libm driver.  Row of ct: id, n (jn/yn), a0 (4 words), a1 (4 words); one forked child per row prints
   name index result-words errno.  Expected values: tools/plus/libmtest.py.  Link: cc -o libmt libmt.c /mnt/libm.a */
#include <stdio.h>

extern int errno;
double sin(), cos(), tan(), asin(), acos(), atan(), atan2(), sinh(), cosh(), tanh(), exp(), log(), log10(), pow(), sqrt(), hypot(), floor(), ceil(), fabs();
double j0(), j1(), y0(), y1(), jn(), yn();

char *nm[] = {
%s
};
int ct[] = {
%s
};
int idx[%d];

union dw {
	double d;
	int w[4];
};

double mk(p)
int *p;
{
	union dw u;
	int j;

	for (j = 0; j < 4; j++)
		u.w[j] = p[j];
	return u.d;
}

docase(c)
{
	int *p, id, n;
	double a, b, r;
	union dw u;

	p = ct + 10 * c;
	id = p[0];
	n = p[1];
	a = mk(p + 2);
	b = mk(p + 6);
	errno = 0;
	switch (id) {
	case 0: r = sin(a); break;
	case 1: r = cos(a); break;
	case 2: r = tan(a); break;
	case 3: r = asin(a); break;
	case 4: r = acos(a); break;
	case 5: r = atan(a); break;
	case 6: r = atan2(a, b); break;
	case 7: r = sinh(a); break;
	case 8: r = cosh(a); break;
	case 9: r = tanh(a); break;
	case 10: r = exp(a); break;
	case 11: r = log(a); break;
	case 12: r = log10(a); break;
	case 13: r = pow(a, b); break;
	case 14: r = sqrt(a); break;
	case 15: r = hypot(a, b); break;
	case 16: r = floor(a); break;
	case 17: r = ceil(a); break;
	case 18: r = fabs(a); break;
	case 19: r = j0(a); break;
	case 20: r = j1(a); break;
	case 21: r = y0(a); break;
	case 22: r = y1(a); break;
	case 23: r = jn(n, mk(p + 6)); break;
	case 24: r = yn(n, mk(p + 6)); break;
	}
	u.d = r;
	printf("%%s %%d %%04x %%04x %%04x %%04x %%d\\n", nm[id], c, u.w[0], u.w[1], u.w[2], u.w[3], errno);
}

main()
{
	int c, pid, st;

	for (c = 0; c < %d; c++) {
		fflush(stdout);
		if ((pid = fork()) == 0) {
			alarm(40);
			docase(c);
			exit(0);
		}
		wait(&st);
		if (st)
			printf("case %%d status %%x\\n", c, st);
	}
	exit(0);
}
""" % (namen, "\n".join(zeilen), len(zeilen), len(zeilen))


def _ref(n, a):
    mp = mpmath.mp
    x = mp.mpf(a[0]) if n not in ("jn", "yn") else mp.mpf(a[1])
    y = mp.mpf(a[1]) if len(a) > 1 and n not in ("jn", "yn") else None
    f = {"sin": mp.sin, "cos": mp.cos, "tan": mp.tan, "asin": mp.asin, "acos": mp.acos, "atan": mp.atan, "sinh": mp.sinh, "cosh": mp.cosh, "tanh": mp.tanh,
         "exp": mp.exp, "log": mp.log, "log10": mp.log10, "sqrt": mp.sqrt, "floor": mp.floor, "ceil": mp.ceil, "fabs": abs,
         "j0": lambda v: mp.besselj(0, v), "j1": lambda v: mp.besselj(1, v), "y0": lambda v: mp.bessely(0, v), "y1": lambda v: mp.bessely(1, v)}
    if n == "atan2":
        return mp.atan2(x, y)
    if n == "hypot":
        return mp.sqrt(x * x + y * y)
    if n == "pow":
        return x ** y
    if n == "jn":
        return mp.besselj(a[0], x)
    if n == "yn":
        return mp.bessely(a[0], x)
    return f[n](x)


def erwartet(n, a):
    """-> (kind, value, errno): kind "exakt" (value = the double, errno), "wert" (value = mpmath reference, compared in ulp), "fpe" (SIGFPT status) """
    x = a[0]
    if n == "sqrt" and x < 0:
        return ("exakt", 0.0, EDOM)
    if n == "log" and x <= 0:
        return ("exakt", -HUGE, EDOM)
    if n == "log10" and x <= 0:
        return ("naeher", -HUGE * 0.43429448190325182765, EDOM)        # V7 log10 = log(x) * log10(e): -HUGE times 0.434... (within 2 ulp: the constant of log.c is the c1 atof of 20 digits)
    if n in ("asin", "acos") and abs(x) > 1:
        return ("exakt", 0.0, EDOM)
    if n == "pow":
        if x == 0 and a[1] <= 0:
            return ("exakt", 0.0, EDOM)
        if x < 0 and a[1] != int(a[1]):
            return ("exakt", 0.0, EDOM)
        if x != 0 and abs(a[1] * math.log(abs(x))) > 709.7:
            return ("exakt", DBLMAX if (x > 0 or a[1] % 2 == 0) else -DBLMAX, ERANGE) if a[1] * math.log(abs(x)) > 0 else ("exakt", 0.0, 0)
    if n in ("y0", "y1") and x <= 0:
        return ("exakt", -HUGE, EDOM)
    if n == "yn" and a[1] <= 0:
        return ("exakt", -HUGE, EDOM)
    if n == "exp":
        if x > 709.78:
            return ("exakt", HUGE if x > 10000 else DBLMAX, ERANGE)
        if x < -745.2:
            return ("exakt", 0.0, 0)
    if n == "fabs":
        return ("exakt", abs(x), 0)
    if n in ("floor", "ceil"):
        return ("exakt", float(math.floor(x) if n == "floor" else math.ceil(x)) if abs(x) < 2.0 ** 52 else x, 0)
    ref = _ref(n, a)
    if ref != 0 and abs(ref) < 2.2250738585072014e-308:       # the kernel emulator has no denormals: underflow is 0
        return ("exakt", 0.0, 0)
    return ("wert", ref, 0)


def ulp_fehler(ist, ref):
    """|ist - ref| in units of the last place of ref (ref an mpf; ist a float)"""
    if ref == 0:
        return 0.0 if ist == 0 else float("inf")
    e = int(mpmath.floor(mpmath.log(abs(ref), 2)))
    u = mpmath.mpf(2) ** (e - 52)
    return float(abs(mpmath.mpf(ist) - ref) / u)


def zerlege(zeile):
    """'name i w0 w1 w2 w3 errno' -> (name, i, float, errno) or ('case', c, status, None)"""
    t = zeile.split()
    if t[0] == "case":
        return ("case", int(t[1]), int(t[3], 16), None)
    return (t[0], int(t[1]), F.dbl([int(v, 16) for v in t[2:6]]), int(t[6]))


# ------------------------------------------------------------------ modf / frexp / ldexp and printf of values >= 2^63 (the libc members repaired in plan 64 U6)
P52, P63 = 2.0 ** 52, 2.0 ** 63
MF_WERTE = [2.5, -2.5, 0.75, 0.0, -0.0, 1.0, -1.0, 1e10, 12345.6789, 4503599627370495.5, -4503599627370495.5, P52, -P52, P52 + 1, 2.0 ** 53, 2.0 ** 62, -(2.0 ** 62),
            9.2e18, P63, -P63, 2.0 ** 64, 1e22, 1e300, -1e300, 1.7976931348623157e308, 0.5, -0.5, 1e-300, 0.1, 1e15 + 0.5]
LD_PAARE = [(1.0, 0), (1.0, 10), (1.0, -10), (0.75, 5), (-2.5, 3), (1.0, 1023), (1.0, 1024), (1.0, -1022), (1.0, -1023), (1.0, -1100), (-1.0, 2000), (0.0, 5), (-0.0, 5),
            (1e300, 10), (3.0, 1000), (1.0, 30000), (1.0, -30000), (-1.0, -1100), (1.5, 1023), (1.5, 1024)]
PFB_WERTE = [P63, 9.3e18, -1e19, 1e22, 6.02214076e23, 12345678901234567890.0, 2.0 ** 100, -2.0 ** 70, 1e30, 1.5e45, 7.77e60]
PFB_LIMIT = [1e78, 1e100, 1e300, 1.7976931348623157e308]      # more than 79 integer digits: the V7 ecvt writes in front of its 80 byte buffer (measured, doc gleitkomma.md)
PFB_FORMATE = (("e", None, 0, 0, 0), ("g", None, 0, 0, 0), ("e", 12, 0, 0, 0), ("g", 12, 0, 0, 0), ("e", 0, 0, 0, 0), ("f", 0, 0, 0, 0), ("f", 3, 0, 0, 0))


def _zeilen_worte(ws):
    return "\n".join("\t0x%04X, 0x%04X, 0x%04X, 0x%04X,\t/* %r */" % (F.bits(x) + (x,)) for x in ws)


def u6_quelle():
    ld = "\n".join("\t0x%04X, 0x%04X, 0x%04X, 0x%04X, %d," % (F.bits(x) + (n,)) for x, n in LD_PAARE)
    # %f only for values below 1e100: the 134 byte buffer of doprnt holds no 300 digits
    pfb = _zeilen_worte(PFB_WERTE + PFB_LIMIT)
    return """/* Plan 64 U6: modf, frexp, ldexp and printf of values >= 2^63.  Every case in a forked child (the old library dies of SIGFPT or loops).  Output:
   modf i <frac words> ip <int words> / frexp i <words> e / ldexp i <words> errno / pfb i <printf of the formats>.  Expected: tools/plus/libmtest.py */
#include <stdio.h>

extern int errno;
double modf(), frexp(), ldexp();

int mf[] = {
%s
};
int ldx[] = {
%s
};
int pfbw[] = {
%s
};

union dw {
	double d;
	int w[4];
};

double mk(p)
int *p;
{
	union dw u;
	int j;

	for (j = 0; j < 4; j++)
		u.w[j] = p[j];
	return u.d;
}

pw(x)
double x;
{
	union dw u;

	u.d = x;
	printf(" %%04x %%04x %%04x %%04x", u.w[0], u.w[1], u.w[2], u.w[3]);
}

docase(c)
{
	double x, ip;
	int e, *p;

	if (c < %d) {
		x = modf(mk(mf + 4*c), &ip);
		printf("modf %%d", c); pw(x); printf(" ip"); pw(ip); printf("\\n");
		return;
	}
	c -= %d;
	if (c < %d) {
		x = frexp(mk(mf + 4*c), &e);
		printf("frexp %%d", c); pw(x); printf(" %%d\\n", e);
		return;
	}
	c -= %d;
	if (c < %d) {
		p = ldx + 5*c;
		errno = 0;
		x = ldexp(mk(p), p[4]);
		e = errno;
		printf("ldexp %%d", c); pw(x); printf(" %%d\\n", e);
		return;
	}
	c -= %d;
	x = mk(pfbw + 4*c);
	printf("pfb %%d|", c);
	printf("%%e|%%g|%%.12e|%%.12g|%%.0e|", x, x, x, x, x);
	if (c < %d)
		printf("%%.0f|%%.3f", x, x);
	printf("\\n");
}

main()
{
	int c, pid, st;

	for (c = 0; c < %d; c++) {
		fflush(stdout);
		if ((pid = fork()) == 0) {
			alarm(40);
			docase(c);
			exit(0);
		}
		wait(&st);
		if (st)
			printf("case %%d status %%x\\n", c, st);
	}
	exit(0);
}
""" % (_zeilen_worte(MF_WERTE), ld, pfb, len(MF_WERTE), len(MF_WERTE), len(MF_WERTE), len(MF_WERTE), len(LD_PAARE), len(LD_PAARE),
       len(PFB_WERTE), 2 * len(MF_WERTE) + len(LD_PAARE) + len(PFB_WERTE) + len(PFB_LIMIT))


def u6_erwartet(neu=True):
    """expected lines of u6.c.  neu: the repaired library; else the shipped one as measured in plan 64 U4 (SIGFPT status 88, frexp(-0.0) SIGALRM 0E, ldexp garbage)"""
    z = []
    c = 0
    for i, x in enumerate(MF_WERTE):
        if not neu and (x >= P63 or x < -P63):
            z.append("case %d status 88" % c)
        else:
            f, ip = math.modf(x)
            z.append("modf %d %s ip %s" % (i, F._wort(f + 0.0), F._wort(ip)))
        c += 1
    for i, x in enumerate(MF_WERTE):
        if not neu and x == 0 and math.copysign(1, x) < 0:
            z.append("case %d status E" % c)
        else:
            m, e = math.frexp(x)
            z.append("frexp %d %s %d" % (i, F._wort(m), e))
        c += 1
    for i, (x, n) in enumerate(LD_PAARE):
        ex = (F.bits(x)[0] >> 4) & 0x7FF
        if x == 0:
            z.append("ldexp %d %s 0" % (i, F._wort(x)))
        elif ex + n <= 0:
            z.append("ldexp %d %s 0" % (i, F._wort(0.0)))
        elif ex + n >= 0x7FF:
            z.append("ldexp %d %s %d" % (i, F._wort(math.copysign(DBLMAX, x)), ERANGE))
        else:
            z.append("ldexp %d %s 0" % (i, F._wort(math.ldexp(x, n))))
        c += 1
    return z


def pfb_erwartet():
    """expected lines of the pfb cases of u6.c.  Values below 1e78 are compared completely with the V7 model; the three PFB_LIMIT values (1e78 .. DBL_MAX, 79 or
    more integer digits) overflow the 80 byte buffer of the V7 ecvt (it writes in front of it, `%f` appends NUL bytes, `%g` writes `:0` / `N0` as exponent):
    only the prefix up to the first `%g` is expected (the `%e` of c_format, which is right)."""
    z = []
    for i, x in enumerate(PFB_WERTE):
        z.append("pfb %d|" % i + "|".join(F.v7_format(cv, x, p, w, l, n) for cv, p, w, l, n in PFB_FORMATE))
    for j, x in enumerate(PFB_LIMIT):
        z.append("pfb %d|" % (len(PFB_WERTE) + j) + F.c_format("e", x) + "|")
    return z


# ------------------------------------------------------------------ stated tolerances (absolute, from the argument and the exact value)
def _ulp(ref):
    r = float(ref)
    return math.ulp(r) if r else 0.0


def toleranz(n, a, ref):
    """allowed absolute error of the guest result.  The V7 algorithms (Hart & Cheney coefficients, argument reduction by modf) are not correctly rounded:
    ordinary functions a few ulp; sin/cos/tan carry the error of the argument reduction (proportional to |x|, tan amplified by 1 + tan^2); exp and pow
    carry the rounding of their argument (|x| resp. |y ln x| times 2^-52); acos/asin lose digits near 1; the Bessel functions are accurate in absolute terms (1e-14)."""
    u = _ulp(ref)
    x = abs(a[0]) if n not in ("jn", "yn") else abs(a[1])
    r = abs(float(ref))
    if n in ("sin", "cos"):
        return 4 * u + 2.0e-16 * max(1.0, x)
    if n == "tan":
        return 8 * u + 3.0e-16 * max(1.0, x) * (1 + r * r)
    if n in ("asin", "acos"):
        return 4 * u + 1e-14
    if n in ("atan", "atan2", "tanh"):
        return 4 * u
    if n in ("sinh", "cosh"):
        return 16 * u
    if n == "exp":
        return 4 * u + 2.0e-16 * x * r
    if n == "log":
        return 8 * u + 1e-15
    if n == "log10":
        return 4 * u + 1e-15
    if n == "pow":
        y = abs(a[1] * math.log(abs(a[0]))) if a[0] else 0.0
        return 4 * u + 2.5e-16 * y * r
    if n == "sqrt":
        return 2 * u
    if n == "hypot":
        return 3 * u
    return 4 * u + 1e-14          # j0 j1 y0 y1 jn yn
