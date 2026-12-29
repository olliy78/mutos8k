#!/usr/bin/env python3
"""Plan 64 (gleitkomma.md 8.4): the libc members ecvt.o (userspace/libc/ecvt.c) and gcvt.o (userspace/libc/gcvt.c) against the V7 originals.

  ecvtfix.py bauen [--arbeit DIR]   guest: `cc -c` of ecvt.c and gcvt.c (c1 and libc.a of plan 63/64, no -O, like libm.py); host: DIR/libc_ecvt.a = the libc_u6.a
                                    (modf/frexp/ldexp repaired, built by libm.py into work/u6/bau when missing) with the two members replaced -> exit 0.

Also the host model of the new behaviour (`cvt_neu`, `gcvt_neu`, `format_neu`; the V7 model of fpanw.py stays the reference for everything below 1e79 and for the
old library) and the guest test program (`quelle`).
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import argparse
import math
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
import fpanw as F  # noqa: E402

SKIP = 77
LIBC_DIR = pfade.ort("userspace", "libc")
LIBC_U6 = os.path.join(WURZEL, "work", "u6", "bau", "libc_u6.a")
NEU = ["ecvt", "gcvt"]
NDIG, NSIG = 80, 17


def cvt_neu(arg, ndigits, eflag):
    """userspace/libc/ecvt.c cvt() -> (digit string, decpt, sign).  Like fpanw.v7_cvt, but the integer part is collected in a long array and cut to what fits."""
    if ndigits < 0:
        ndigits = 0
    if ndigits >= NDIG - 1:
        ndigits = NDIG - 2
    r2, sign, buf, p = 0, 0, [0] * NDIG, 0
    if arg < 0:
        sign, arg = 1, -arg
    arg, fi = math.modf(arg)
    if fi != 0:
        tmp = []
        while fi != 0:
            fj, fi = math.modf(fi / 10)
            tmp.insert(0, int((fj + .03) * 10) + 48)
            r2 += 1
        nk = min(r2, NDIG - 1)
        if eflag == 0 and r2 > NSIG and r2 + ndigits > NDIG - 1:
            nk = max(NDIG - 1 - ndigits, NSIG)
            r2 = nk
        for d in tmp[:nk]:
            buf[p] = d
            p += 1
    elif arg > 0:
        while True:
            fj = arg * 10
            if not fj < 1:
                break
            arg = fj
            r2 -= 1
    p1 = ndigits
    if eflag == 0:
        p1 += r2
    decpt = r2
    if p1 < 0:
        return "", decpt, sign
    while p <= p1 and p < NDIG:
        arg *= 10
        arg, fj = math.modf(arg)
        buf[p] = int(fj) + 48
        p += 1
    if p1 >= NDIG:
        return "".join(map(chr, buf[:NDIG - 1])), decpt, sign
    p = p1
    buf[p1] += 5
    while buf[p1] > 57:
        buf[p1] = 48
        if p1 > 0:
            p1 -= 1
            buf[p1] += 1
        else:
            buf[p1] = 49
            decpt += 1
            if eflag == 0:
                if p > 0:
                    buf[p] = 48
                p += 1
    return "".join(map(chr, buf[:p])), decpt, sign


def gcvt_neu(x, ndigit):
    """userspace/libc/gcvt.c: like fpanw.v7_gcvt with ecvt.c above and a three digit exponent from 100 on"""
    p1, decpt, sign = cvt_neu(x, ndigit, 1)
    p1 = list(p1) + ["\0"] * 4
    out, k = [], 0
    if sign:
        out.append("-")
    i = ndigit - 1
    while i > 0 and p1[i] == "0":
        ndigit -= 1
        i -= 1
    if (decpt >= 0 and decpt - ndigit > 4) or (decpt < 0 and decpt < -3):
        decpt -= 1
        out.append(p1[k])
        k += 1
        out.append(".")
        for _ in range(1, ndigit):
            out.append(p1[k])
            k += 1
        out.append("e")
        if decpt < 0:
            decpt = -decpt
            out.append("-")
        else:
            out.append("+")
        if decpt >= 100:
            out.append(chr(decpt // 100 + 48))
            decpt %= 100
        out.append(chr(decpt // 10 + 48))
        out.append(chr(decpt % 10 + 48))
    else:
        if decpt <= 0:
            if p1[k] != "0":
                out.append(".")
            while decpt < 0:
                decpt += 1
                out.append("0")
        for i in range(1, ndigit + 1):
            out.append(p1[k])
            k += 1
            if i == decpt:
                out.append(".")
        if ndigit < decpt:
            while ndigit < decpt:
                ndigit += 1
                out.append("0")
            out.append(".")
    if out[-1] == ".":
        out.pop()
    return "".join(out)


def format_neu(conv, x, prec=None):
    """printf("%.<prec><conv>") with the new ecvt/gcvt: fltpr pfloat/pscien (they print what the string and decpt say) and gcvt"""
    p = 6 if prec is None else prec
    if conv == "g":
        return gcvt_neu(x, p)
    if conv == "f":
        d, decpt, sign = cvt_neu(x, p, 0)
        out = "-" if sign else ""
        k, r2 = 0, decpt
        if r2 <= 0:
            out += "0"
        if r2 > 0:
            out += d[k:k + r2]
            k += r2
        r1 = p
        if r1 != 0:
            out += "."
        r2 = -r2
        while r2 > 0 and r1 > 0:
            r1 -= 1
            out += "0"
            r2 -= 1
        if r1 > 0:
            out += d[k:k + r1]
        return out
    nd = p + 1
    d, decpt, sign = cvt_neu(x, nd, 1)
    out = "-" if sign else ""
    if d[:1] == "0":
        decpt += 1
    out += d[:1] + "." + d[1:nd]
    e = decpt - 1
    return out + "e" + ("-" if e < 0 else "+") + "%02d" % abs(e)


# test values: (name, value); the first five are "normal" and must not change at all
WERTE = [0.0, 1.5, 1e10, 2.0 ** 63, 1e-300, 12345.6789, 1e-100, 1e70, 1e78, 1e79, 1e100, 1e300, 1.7976931348623157e308, -1e200]
FORMATE = ("%f", "%.3f", "%.0f", "%e", "%g", "%.12g", "%.3e")
# the first 8 values below 1e79 hold digits < 79: unchanged for every format except %g of 3 digit exponents (1e-300, 1e-100)
NORMAL = 8


def quelle():
    """guest program: per case one forked child (the old library may crash or loop), one output line per value: no | fmt1 | fmt2 ..., plus ecvt/fcvt called directly
    (string length, decpt) so that a string beyond the buffer shows up"""
    zeilen = "\n".join("\t0x%04X, 0x%04X, 0x%04X, 0x%04X,\t/* %r */" % (F.bits(x) + (x,)) for x in WERTE)
    return """/* gleitkomma.md 8.4: ecvt/fcvt/gcvt/printf of huge values, every value in a forked child.  Line: no|%%f|%%.3f|%%.0f|%%e|%%g|%%.12g|%%.3e|ecvt len decpt|fcvt len decpt */
#include <stdio.h>

int w[] = {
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

docase(c)
{
	double x;
	char *ecvt(), *fcvt(), *s;
	int decpt, sign;

	x = mk(w + 4*c);
	printf("%%d|", c);
	printf("%%f|%%.3f|%%.0f|%%e|%%g|%%.12g|%%.3e|", x, x, x, x, x, x, x);
	s = ecvt(x, 17, &decpt, &sign);
	printf("ecvt %%d %%d|", strlen(s), decpt);
	s = fcvt(x, 3, &decpt, &sign);
	printf("fcvt %%d %%d\\n", strlen(s), decpt);
}

main()
{
	int c, pid, st;

	for (c = 0; c < %d; c++) {
		fflush(stdout);
		if ((pid = fork()) == 0) {
			alarm(400);
			docase(c);
			exit(0);
		}
		wait(&st);
		if (st)
			printf("case %%d status %%x\\n", c, st);
	}
	exit(0);
}
""" % (zeilen, len(WERTE))


def cmd_bauen(a):
    import libm as L
    import uspace as U
    try:
        U.pruefe()
    except U.Fehlt as e:
        print("skipped: %s missing" % e)
        return SKIP
    arbeit = os.path.abspath(a.arbeit)
    os.makedirs(arbeit, exist_ok=True)
    if not os.path.isfile(LIBC_U6):
        if L.main(["bauen", "--arbeit", os.path.dirname(LIBC_U6)]) != 0:
            return 1
    quellen, bef, rueck = {}, [], []
    for n in NEU:
        quellen[n + ".c"] = open(os.path.join(LIBC_DIR, n + ".c"), "rb").read()
        bef.append("cc -c %s.c >/tmp/%s.err 2>&1; cat %s.o >/tmp/%s.o" % (n, n, n, n))
        rueck += [n + ".err", n + ".o"]
    r = F.bauen(os.path.join(arbeit, "gast"), quellen, bef, rueck, c1=F.C1_FLTUSED, libc=F.LIBC_FFLTPR, frist=1_000_000_000)
    fehl = [n for n in rueck if n.endswith(".err") and (r.get(n) or b"").strip()]
    for n in fehl:
        print("%s: %s" % (n, r[n].decode("latin-1").strip()[:300]))
    objs = {n + ".o": r.get(n + ".o") for n in NEU}
    if fehl or not all(objs.values()):
        print("ecvtfix: build failed")
        return 1
    neu = L.libc_ersetzen(open(LIBC_U6, "rb").read(), {n: L.ohne_fltused(b) for n, b in objs.items()})
    open(os.path.join(arbeit, "libc_ecvt.a"), "wb").write(neu)
    print("libc_ecvt.a %d B; %s" % (len(neu), ", ".join("%s %d B" % (k, len(v)) for k, v in sorted(objs.items()))))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["bauen"])
    ap.add_argument("--arbeit", default=os.path.join(WURZEL, "work", "ecvt", "bau"))
    a = ap.parse_args(argv)
    return cmd_bauen(a)


if __name__ == "__main__":
    sys.exit(main())
