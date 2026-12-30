#!/usr/bin/env python3
"""Plan 64 U4: guest runs for the floating-point application tests (c1 constants, printf %f, libc functions, processes, signals, timing).

All of them run on the emulating kernel (default disks/gebaut/mutos_1216.plus-u3) over CP/A (tools/plus/cpa_lauf.py), on a COPY of the usr disk
that carries the c1 under test and the libc.a with the ffltpr order (plan 63).  The helper `gast` is the only guest entry point of
tests/test_plus_fpanw.py and of the measurement scripts; the work folder is always below the given `arbeit`.

  fpanw.gast(arbeit, quellen, befehle, rueck, kernel=KERNEL, c1=None, libc=None, ...) -> {name: bytes|None}
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade (tools/pfade.py)
import pfade  # noqa: E402
import os
import re
import shutil
import subprocess
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
for p in (HIER, os.path.join(os.path.dirname(HIER), "kernel"), os.path.join(os.path.dirname(HIER), "userspace"), os.path.join(os.path.dirname(HIER))):
    sys.path.insert(0, p)

# the sessions test c1 and libc, not the kernel: plus-u3 when it is there, else (plan 71 E3b) $K1520_FP_KERNEL or the EM256
# kernel of the run ($K1520_PLUS_KERNEL)
KERNEL = pfade.ort("disks", "gebaut", "mutos_1216.plus-u3")
if not os.path.isfile(KERNEL):
    KERNEL = os.environ.get("K1520_FP_KERNEL") or os.environ.get("K1520_PLUS_KERNEL") or KERNEL
M0B = pfade.ort("disks", "gebaut", "mutos_1216.plus-m0b")
# c1 and libc.a under test: `python3 -I tools/plus/ffltpr.py c1 --arbeit work/ffltpr` builds them (stage1 = shipped c1, stage2/3 = the self-built c1 with the libc of plan 63;
# ~11 min per stage); tests skip without them.  The shipped c1 (red evidence) is c1=None.
C1_DIR = os.path.join(WURZEL, "work", "ffltpr", "c1")
# $K1520_FP_C1: another c1 under test, e.g. the delivered one (plan 71 E3b)
C1_FLTUSED = os.environ.get("K1520_FP_C1") or os.path.join(C1_DIR, "stage2.bin")
C1_STAGE1 = os.path.join(C1_DIR, "stage1.bin")
LIBC_FFLTPR = os.path.join(C1_DIR, "libc_ffltpr.a")
MTIME_1987 = "536457600"


def usr_bild(arbeit, c1=None, libc=None):
    """COPY of the usr disk with lib/c1 and/or lib/libc.a replaced (mode 0755, mtime 1987); the path of the copy."""
    import gast_as
    import uspace as U
    ziel = os.path.join(arbeit, "usr_fp.hfe")
    os.makedirs(arbeit, exist_ok=True)
    shutil.copyfile(gast_as.disk(gast_as.PLATTEN["usr.hfe"]), ziel)
    dt = U.emu.binary("k1520disktool")
    d = os.path.join(arbeit, "inst")
    shutil.rmtree(d, ignore_errors=True)
    dateien = {}
    if c1:
        dateien["lib/c1"] = c1
    if libc:
        dateien["lib/libc.a"] = libc
    for pf, q in dateien.items():
        os.makedirs(os.path.dirname(os.path.join(d, pf)), exist_ok=True)
        shutil.copyfile(q, os.path.join(d, pf))
        subprocess.run([dt, "rm", ziel, pf], check=True, capture_output=True)
    if libc:        # plan 71 A3: the new libc.a and c1 need the 2 blocks of the profiling start file (nothing here profiles)
        subprocess.run([dt, "rm", ziel, "lib/mcrt0.o"], capture_output=True)
    if dateien:
        import basisbau
        try:
            basisbau.einspielen(dt, ziel, d)
        except subprocess.CalledProcessError:       # plan 71 E3b: libc.a and c1 together also need the room of c2 (these sessions
            subprocess.run([dt, "rm", ziel, "lib/c2"], check=True, capture_output=True)     # compile without -O; cc -O would fail)
            basisbau.einspielen(dt, ziel, d)
        for pf in dateien:
            subprocess.run([dt, "attr", ziel, pf, "--mode", "0755", "--mtime", MTIME_1987], check=True, capture_output=True)
    shutil.rmtree(d, ignore_errors=True)
    return ziel


def gast(arbeit, quellen, befehle, rueck, kernel=KERNEL, c1=C1_FLTUSED, libc=LIBC_FFLTPR, frist=3_000_000_000, wanduhr=None, ausgabe=None,
         ausfuehrbar=(), schirm=False, wpa=False):
    """One guest session on `kernel` (path); `quellen` {name: bytes|str} on drive D (/mnt), `befehle` run one after the other (cwd /mnt),
    `rueck` = files of /tmp to fetch.  c1/libc: replacement files on the usr disk copy (None = shipped).
    wpa: the debugger watches the disk mailbox (all accesses end up in lauf.log; swap_last.anfragen reads the requests from it)."""
    import cpa_disk
    import cpa_lauf
    import gast_as
    arbeit = os.path.abspath(arbeit)
    os.makedirs(arbeit, exist_ok=True)
    usr = usr_bild(arbeit, c1, libc)
    orig = gast_as.disk
    gast_as.disk = lambda n: usr if n == gast_as.PLATTEN["usr.hfe"] else orig(n)
    vorher = cpa_lauf.vorspann
    if wpa:
        import seg0karte
        kbytes = open(kernel, "rb").read()

        def vorspann(a):
            z = vorher(a)
            k = z.index("keys r")
            z[k:k] = [seg0karte.wpa_postfach(kbytes)]
            return z
        cpa_lauf.vorspann = vorspann
    try:
        boot = cpa_disk.bootdiskette(arbeit, kernel=kernel)
        return cpa_lauf.gast_befehle(arbeit, quellen, befehle, rueck, frist=frist, ausgabe=ausgabe, boot_hfe=boot, schirm=schirm, ausfuehrbar=ausfuehrbar,
                                     wanduhr=wanduhr)
    finally:
        gast_as.disk = orig
        cpa_lauf.vorspann = vorher


def cmd_programme(arbeit):
    """ps and pstat (from the cmd disk) as source files for drive D"""
    import gastbau
    return gastbau._cmd_programme(arbeit, ("ps", "pstat"))


def bauen(arbeit, quellen, befehle, rueck, c1=C1_FLTUSED, libc=LIBC_FFLTPR, frist=3_000_000_000, ausgabe=None):
    """gast() for pure compile sessions (plan 72 H3): the same usr disk copy and commands, under m8krun when uspace.host_weg();
    else gast(), so a caller that has replaced gast() (libcbau: the build kernel) keeps its choice."""
    import gast_as
    import uspace as U
    if not U.host_weg():
        return gast(arbeit, quellen, befehle, rueck, c1=c1, libc=libc, frist=frist, ausgabe=ausgabe)
    arbeit = os.path.abspath(arbeit)
    os.makedirs(arbeit, exist_ok=True)
    usr = usr_bild(arbeit, c1, libc)
    orig = gast_as.disk
    gast_as.disk = lambda n: usr if n == gast_as.PLATTEN["usr.hfe"] else orig(n)
    try:
        return U.befehle_lauf(arbeit, quellen, befehle, rueck, ausgabe=ausgabe)
    finally:
        gast_as.disk = orig


# ------------------------------------------------------------------ host models of the V7 library (the expected values of the guest tests)
# The MUTOS libc.a was built from the V7 sources (original/unix-v7/usr/src/libc: gen/ecvt.c, stdio/gcvt.c, gen/atof.c, stdio/fltpr.s).  The functions below repeat
# them with Python floats (IEEE double, same operations, same order), so that a guest result can be compared EXACTLY; the difference between this model and the
# correctly rounded result (Python / C printf) is then explained by the V7 algorithm, not by the emulator.
import math
import struct

NDIG = 80


def bits(x):
    """double -> 4 big endian words"""
    return struct.unpack(">4H", struct.pack(">d", x))


def dbl(w):
    return struct.unpack(">d", struct.pack(">4H", *w))[0]


def v7_cvt(arg, ndigits, eflag):
    """ecvt.c cvt(): -> (digit string, decpt, sign)"""
    if ndigits < 0:
        ndigits = 0
    if ndigits >= NDIG - 1:
        ndigits = NDIG - 2
    r2, sign, buf, p = 0, 0, [0] * NDIG, 0
    if arg < 0:
        sign, arg = 1, -arg
    arg, fi = math.modf(arg)
    p1 = NDIG
    if fi != 0:
        while fi != 0:
            fj, fi = math.modf(fi / 10)
            p1 -= 1
            buf[p1] = int((fj + .03) * 10) + 48
            r2 += 1
        while p1 < NDIG:
            buf[p] = buf[p1]
            p += 1
            p1 += 1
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


def v7_gcvt(x, ndigit):
    p1, decpt, sign = v7_cvt(x, ndigit, 1)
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
            ndigit += 1 - 1
            out.append(".")
    if out[-1] == ".":
        out.pop()
    return "".join(out)


def v7_pfloat(x, prec):
    d, decpt, sign = v7_cvt(x, prec, 0)
    out = "-" if sign else ""
    k = 0
    r2 = decpt
    if r2 <= 0:
        out += "0"
    if r2 > 0:
        out += d[k:k + r2]
        k += r2
    r1 = prec
    if r1 != 0:
        out += "."
    r2 = -r2
    if r2 > 0:
        while r2 != 0:
            r1 -= 1
            if r1 < 0:
                break
            out += "0"
            r2 -= 1
    if r1 > 0:
        out += d[k:k + r1]
    return out


def v7_pscien(x, prec):
    nd = prec + 1
    d, decpt, sign = v7_cvt(x, nd, 1)
    out = "-" if sign else ""
    if d[:1] == "0":
        decpt += 1
    out += d[:1] + "."
    out += d[1:nd]
    e = decpt - 1
    out += "e" + ("-" if e < 0 else "+")
    return out + "%02d" % abs(e)       # (V7: chr(48 + e // 10): ':' for 100..109; the MUTOS fltpr prints all digits, measured)


def v7_pgen(x, prec):
    return v7_gcvt(x, prec)


def v7_format(conv, x, prec=None, width=0, left=False, zero=False):
    """printf("%[-][0][width][.prec]<conv>") of the MUTOS doprnt + fltpr for conv in f e g (precision None = not given: 6)"""
    p = 6 if prec is None else prec
    s = {"f": v7_pfloat, "e": v7_pscien, "g": v7_pgen}[conv](x, p)
    n = max(width - len(s), 0)
    if left:
        return s + " " * n
    if zero:
        return ("-" + "0" * n + s[1:]) if s.startswith("-") else "0" * n + s
    return " " * n + s


def c_format(conv, x, prec=None, width=0, left=False, zero=False):
    spec = "%" + ("-" if left else "") + ("0" if zero else "") + (str(width) if width else "") + ("" if prec is None else ".%d" % prec) + conv
    return spec % x


# the formats of tests/data/fpanw/pf.c in print order (conv, prec, width, left, zero)
PF_FORMATE = (("f", None, 0, 0, 0), ("e", None, 0, 0, 0), ("g", None, 0, 0, 0),
              ("f", 0, 0, 0, 0), ("f", 2, 0, 0, 0), ("f", 10, 0, 0, 0), ("f", 3, 12, 0, 0), ("f", 3, 12, 1, 0), ("f", 3, 12, 0, 1),
              ("e", 0, 0, 0, 0), ("e", 3, 0, 0, 0), ("e", 12, 0, 0, 0), ("g", 1, 0, 0, 0), ("g", 3, 0, 0, 0), ("g", 12, 0, 0, 0))

# values below 2^63: the printed ones; the big ones need modf above 2^63 (SIGFPT until plan 64 U6) and go to pfbig.c
PF_WERTE = [0.0, -0.0, 1.0, -1.0, 0.5, 1.5, 2.5, 3.5, 0.25, 0.125, 0.375, 0.1, 0.2, 0.3, 1 / 3, 2 / 3, 100.0, 12345.6789, 99.9996, 0.0005, 0.00049999999, 1e5,
            123456789.0, 1e10, 1e15, 1e16, 123456789012345678.0, 1e-5, 1e-10, 1e-100, 1e-300, 2.2250738585072014e-308, 3.14159265358979,
            2.718281828459045, 9.9999995, 0.99999995, -2.5, -0.5, 1234567.5, 0.000123456, 4503599627370496.0, 9007199254740993.0, 65536.0, 4294967296.0,
            1e-7, 9.2e18]
PF_GROSS = [1e22, 6.02214076e23, 1e100, 1e300, 1.7976931348623157e308, 9.3e18, -1e19]


def pf_quelle():
    """C source of the printf test (values as raw words)"""
    zeilen = "\n".join("\t0x%04X, 0x%04X, 0x%04X, 0x%04X,\t/* %r */" % (bits(x) + (x,)) for x in PF_WERTE)
    return """/* Plan 64 U4: printf %%f %%e %%g on real doubles.  The values come as raw words (tab), so that the c1 decimal-constant path is not part of this test;
   one line per value, 15 formats.  Expected output: tools/plus/fpanw.py (V7 model), tests/test_plus_fpanw.py. */
#include <stdio.h>

int tab[] = {
%s
};

union dw {
	double d;
	int w[4];
};

main()
{
	union dw u;
	int i, j;

	for (i = 0; i < %d; i++) {
		for (j = 0; j < 4; j++)
			u.w[j] = tab[4*i+j];
		printf("%%d|%%f|%%e|%%g|", i, u.d, u.d, u.d);
		printf("%%.0f|%%.2f|%%.10f|%%12.3f|%%-12.3f|%%012.3f|", u.d, u.d, u.d, u.d, u.d, u.d);
		printf("%%.0e|%%.3e|%%.12e|%%.1g|%%.3g|%%.12g\\n", u.d, u.d, u.d, u.d, u.d, u.d);
	}
	exit(0);
}
""" % (zeilen, len(PF_WERTE))


def pf_erwartet(modell):
    """expected output lines of pf.c; modell = v7_format or c_format"""
    z = []
    for i, x in enumerate(PF_WERTE):
        z.append("|".join([str(i)] + [modell(c, x, p, w, l, n) for c, p, w, l, n in PF_FORMATE]))
    return z


# ------------------------------------------------------------------ libc functions: atof ecvt fcvt gcvt modf frexp ldexp (one forked child per case)
ATOF_TEXTE = ["0", "1", "-1.5", "2.5", "0.1", "123.456", ".5", "5.", "1e10", "1e-10", "1E3", "+3.25e2", "  42", "abc", "1e300", "1e-300", "123456789012345678",
              "0.000001", "9007199254740993", "3.14159265358979", "-0.0", "1e22", "6.02214076e23", "2.2250738585072014e-308", "0.3", "1e15", "12345.6789",
              "1.7976931348623157e308"]
MF_WERTE = [2.5, -2.5, 0.75, 0.0, -0.0, 1.0, 1e10, 12345.6789, 4503599627370496.0, 4503599627370497.0, 9007199254740992.0, 2.0 ** 62, -(2.0 ** 62),
            9.2e18, 2.0 ** 63, -(2.0 ** 63), 2.0 ** 64, 1e22, 1e300, 1e-5, 1e-300, 0.1]
LDEXP_PAARE = [(1.0, 0), (1.0, 10), (1.0, -10), (0.75, 5), (-2.5, 3), (1.0, 1023), (1.0, 1024), (1.0, -1022), (1.0, -1023), (1.0, -1100), (0.0, 5), (1e300, 10), (3.0, 1000)]
CVT_PAARE = [(0.0, 5), (1.0, 1), (1.0, 6), (-2.5, 3), (0.1, 10), (123.456, 5), (1e10, 12), (1e-10, 6), (0.5, 0), (9.9999, 3), (99.99, 3), (1 / 3, 15), (2 / 3, 17),
             (1e15, 16), (123456789.0, 8), (0.000123456, 4), (4503599627370496.0, 20), (1e-300, 8)]
GCVT_PAARE = [(0.0, 6), (1.0, 6), (-2.5, 6), (0.1, 6), (123.456, 6), (1e10, 6), (1e-10, 6), (100000.0, 6), (123456789.0, 6), (0.0001, 6), (0.00001, 6), (1 / 3, 15),
              (99999.5, 5), (1e15, 16), (12345.6789, 3)]
FPE_STATUS = 0x88      # wait() status of a child killed by SIGFPT (8) with a core image


def lib_quelle():
    """C source of the libc test: case number -> one line (or a signal status line printed by the parent)"""
    def zeilen(ws):
        return "\n".join("\t0x%04X, 0x%04X, 0x%04X, 0x%04X,\t/* %r */" % (bits(x) + (x,)) for x in ws)
    atofs = ",\n".join('\t"%s"' % t for t in ATOF_TEXTE)
    ld = "\n".join("\t0x%04X, 0x%04X, 0x%04X, 0x%04X, %d," % (bits(x) + (n,)) for x, n in LDEXP_PAARE)
    cv = "\n".join("\t0x%04X, 0x%04X, 0x%04X, 0x%04X, %d," % (bits(x) + (n,)) for x, n in CVT_PAARE)
    gc = "\n".join("\t0x%04X, 0x%04X, 0x%04X, 0x%04X, %d," % (bits(x) + (n,)) for x, n in GCVT_PAARE)
    return """/* Plan 64 U4: atof ecvt fcvt gcvt modf frexp ldexp; every case runs in a forked child (a SIGFPT of one case must not end the others).
   Values as raw words.  Expected output: tools/plus/fpanw.py (V7 models), tests/test_plus_fpanw.py. */
#include <stdio.h>

char *ecvt(), *fcvt(), *gcvt();
double atof(), modf(), frexp(), ldexp();

union dw {
	double d;
	int w[4];
};

char *atofs[] = {
%s
};
int mf[] = {
%s
};
int ldx[] = {
%s
};
int cvx[] = {
%s
};
int gcx[] = {
%s
};
int gb[] = {
%s
};

pw(tag, i, x)
char *tag;
double x;
{
	union dw u;

	u.d = x;
	printf("%%s %%d %%04x %%04x %%04x %%04x", tag, i, u.w[0], u.w[1], u.w[2], u.w[3]);
}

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
	double x, ip;
	int e, dec, sg, *p;
	char buf[64];

	if (c < %d) {
		pw("atof", c, atof(atofs[c]));
		printf("\\n");
		return;
	}
	c -= %d;
	if (c < %d) {
		x = modf(mk(mf + 4*c), &ip);
		pw("modf", c, x);
		pw(" ip", c, ip);
		printf("\\n");
		return;
	}
	c -= %d;
	if (c < %d) {
		x = frexp(mk(mf + 4*c), &e);
		pw("frexp", c, x);
		printf(" %%d\\n", e);
		return;
	}
	c -= %d;
	if (c < %d) {
		p = ldx + 5*c;
		pw("ldexp", c, ldexp(mk(p), p[4]));
		printf("\\n");
		return;
	}
	c -= %d;
	if (c < %d) {
		p = cvx + 5*c;
		printf("ecvt %%d %%s", c, ecvt(mk(p), p[4], &dec, &sg));
		printf(" %%d %%d\\n", dec, sg);
		printf("fcvt %%d %%s", c, fcvt(mk(p), p[4], &dec, &sg));
		printf(" %%d %%d\\n", dec, sg);
		return;
	}
	c -= %d;
	if (c < %d) {
		p = gcx + 5*c;
		printf("gcvt %%d %%s\\n", c, gcvt(mk(p), p[4], buf));
		return;
	}
	c -= %d;
	printf("pfbig %%d %%e\\n", c, mk(gb + 4*c));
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
""" % (atofs, zeilen(MF_WERTE), ld, cv, gc, zeilen(PF_GROSS),
       len(ATOF_TEXTE), len(ATOF_TEXTE), len(MF_WERTE), len(MF_WERTE), len(MF_WERTE), len(MF_WERTE), len(LDEXP_PAARE), len(LDEXP_PAARE), len(CVT_PAARE), len(CVT_PAARE),
       len(GCVT_PAARE), len(GCVT_PAARE),
       len(ATOF_TEXTE) + 2 * len(MF_WERTE) + len(LDEXP_PAARE) + len(CVT_PAARE) + len(GCVT_PAARE) + len(PF_GROSS))


class Fpe(Exception):
    """the guest would die of SIGFPT (overflow / division by zero / exponent 7FF operand)"""


def _w(x):
    if math.isinf(x) or math.isnan(x):
        raise Fpe()
    return x


def v7_atof(t, loghuge=300):
    """gen/atof.c with the emulator's rules (overflow -> SIGFPT)"""
    t = t + "\0"
    i = 0
    while t[i] == " ":
        i += 1
    neg = 1
    if t[i] == "-":
        neg = -1
        i += 1
    elif t[i] == "+":
        i += 1
    exp, fl, nd, big = 0, 0.0, 0, 9007199254740992.0   # 2^53: the constant D0 (4340 0000 ..) of the MUTOS atof, not 2^56 of the V7 text
    while t[i] in "0123456789":
        if fl < big:
            fl = _w(10 * fl) + (ord(t[i]) - 48)
        else:
            exp += 1
        nd += 1
        i += 1
    if t[i] == ".":
        i += 1
        while t[i] in "0123456789":
            if fl < big:
                fl = _w(10 * fl) + (ord(t[i]) - 48)
                exp -= 1
            nd += 1
            i += 1
    negexp, eexp = 1, 0
    if t[i] in "Ee":
        i += 1
        if t[i] == "+":
            i += 1
        elif t[i] == "-":
            negexp = -1
            i += 1
        while t[i] in "0123456789":
            eexp = 10 * eexp + ord(t[i]) - 48
            i += 1
        if negexp < 0:
            eexp = -eexp
        exp += eexp
    negexp = 1
    if exp < 0:
        negexp, exp = -1, -exp
    if nd + exp * negexp < -loghuge:
        fl, exp = 0.0, 0
    flexp, exp5, bexp = 1.0, 5.0, exp
    while True:
        if exp & 1:
            flexp = _w(flexp * exp5)
        exp >>= 1
        if exp == 0:
            break
        exp5 = _w(exp5 * exp5)
    fl = _w(fl / flexp) if negexp < 0 else _w(fl * flexp)
    try:
        fl = math.ldexp(fl, negexp * bexp)
    except OverflowError:
        raise Fpe()
    return -fl if neg < 0 else fl


def _wort(x):
    return " ".join("%04X" % v for v in bits(x))


def lib_erwartet():
    """expected lines of lib.c (list of strings): the V7 models plus the measured behaviour of the MUTOS library where it differs from C (each of these is
    listed in doc/plus/gleitkomma.md section 8):  a computed zero is +0 (modf of -0.0 and of -2^62 give +0 as fraction), modf at and above +2^63 and below -2^63
    ends with SIGFPT (plan 64 U6 fixes it), frexp(-0.0) never returns (SIGALRM after 40 s), ldexp below 2^-1022 returns 0 or, for a result exponent <= 0 after the
    addition, a wrapped exponent field (no underflow check)"""
    erg = []
    c = 0
    for i, t in enumerate(ATOF_TEXTE):
        try:
            erg.append("atof %d %s" % (i, _wort(v7_atof(t))))
        except Fpe:
            erg.append("case %d status %X" % (c, FPE_STATUS))
        c += 1
    for i, x in enumerate(MF_WERTE):
        if x >= 2.0 ** 63 or x < -(2.0 ** 63):
            erg.append("case %d status %X" % (c, FPE_STATUS))
        else:
            f, ip = math.modf(x)
            erg.append("modf %d %s ip %d %s" % (i, _wort(f + 0.0), i, _wort(ip + 0.0 if ip == 0 else ip)))
        c += 1
    for i, x in enumerate(MF_WERTE):
        if x == 0 and math.copysign(1, x) < 0:
            erg.append("case %d status %X" % (c, 0x0E))
        else:
            m, e = math.frexp(x)
            erg.append("frexp %d %s %d" % (i, _wort(m), e))
        c += 1
    for i, (x, n) in enumerate(LDEXP_PAARE):
        try:
            w = list(bits(math.ldexp(x, n)))
            e = (bits(x)[0] >> 4) & 0x7FF
            if x != 0 and e + n <= 0:
                w = list(bits(x))
                w[0] = (((e + n) & 0xFFF) << 4 | (w[0] & 0xF)) if e + n < 0 else 0
                if e + n == 0:
                    w = [0, 0, 0, 0]
            erg.append("ldexp %d %s" % (i, " ".join("%04X" % v for v in w)))
        except OverflowError:
            erg.append("case %d status %X" % (c, FPE_STATUS))
        c += 1
    for i, (x, n) in enumerate(CVT_PAARE):
        d, dp, sg = v7_cvt(x, n, 1)
        erg.append("ecvt %d %s %d %d" % (i, d, dp, sg))
        d, dp, sg = v7_cvt(x, n, 0)
        erg.append("fcvt %d %s %d %d" % (i, d, dp, sg))
        c += 1
    for i, (x, n) in enumerate(GCVT_PAARE):
        erg.append("gcvt %d %s" % (i, v7_gcvt(x, n)))
        c += 1
    for i, x in enumerate(PF_GROSS):
        erg.append("case %d status %X" % (c, FPE_STATUS))      # modf above 2^63: SIGFPT (fixed in plan 64 U6)
        c += 1
    return erg


# ------------------------------------------------------------------ c1 constants (k1.c k3.c): the expected words
K1_GLOBAL = ["2.5", "-2.5", "1e-300", "1e300", "0.1", "10", "123456.789", "0.0", "1.5e10"]
K1_CODE = ["2.5", "-0.1", "0.5", "3.25"]           # f1, f2, f3 in the order c1 pools them
K3_FLOAT = ["2.5", "1.5", "-2.5", "0.1", "0", "100", None, "3e38", "1e-10"]    # None = `int after` (not a float)


def c1_konstante(t):
    """the double the c1 makes of the decimal constant t (its own atof: the V7 algorithm, big = 2^53)"""
    return float(int(t)) if t.lstrip("-").isdigit() else v7_atof(t)


def wv_zeilen(text):
    """all `WV a;WV b;..` data lines of a .s text -> list of lists of words (ints)"""
    import re
    return [[int(w, 16) for w in re.findall(r"%([0-9A-F]+)", z)] for z in re.findall(r"^WV [^\n]*", text, re.M)]


def single_worte(x):
    return struct.unpack(">2H", struct.pack(">f", x))


def marken_zyklen(logtext):
    """cycles of the emulated machine the debugger needed until each marker END<n> (one marker per guest command): {n: cycles}; the value is the time
    from the typed command to its end marker, so the difference of two commands of the same kind is what the longer one spends on the extra work"""
    aus, nr = {}, None
    for z in logtext.split("\n"):
        m = re.search(r'\(dbg\) gscreen "END(\d+)" \d+', z)
        if m:
            nr = int(m.group(1))
            continue
        if nr is None:
            continue
        m = re.search(r"screen matched after (\d+) cyc", z)
        if m:
            aus[nr] = int(m.group(1))
            nr = None
    return aus


TAKT_HZ = 4_000_000        # the A5120.16 U8001 clock (doc/referenz/a5120_16.md); the emulator counts cycles of this machine


def zeit_je_befehl(z, n, ba, mo, ad, mu, di, co, pf, npf):
    """-> {name: (cycles, ms at 4 MHz)} from the cycles of the command series of fpt.c (n loop iterations, npf printf calls)"""
    r = {"move (fldd)": (z[mo] - z[ba]) / n / 2, "faddd": (z[ad] - z[mo]) / n, "fmuld": (z[mu] - z[mo]) / n, "fdivd": (z[di] - z[mo]) / n,
         "ld+exts+fldil (conv)": (z[co] - z[ba]) / n / 2, "printf %f": (z[pf] - z[ba]) / npf}
    return {k: (round(v), round(v / TAKT_HZ * 1000, 3)) for k, v in r.items()}


def _zahl(s):
    s = s.strip()
    try:
        return float(s)
    except ValueError:
        return None


def klasse(conv, x, prec, a, b):
    """class of the difference of the guest string a to the correctly rounded C string b of the same format:
    gleich | stil (the same number, V7 notation: leading zero missing, `1.e+05`) | rundung (decimal tie up instead of the exact binary value: one unit of the last digit)
    | ziffern (digits behind the 15th..17th significant one: V7 digit extraction by repeated multiplication) | unerklaert"""
    if a == b:
        return "gleich"
    m = re.fullmatch(r"(-?[0-9.]*)e([-+])(.)([0-9])", a)
    if conv == "g" and m and not m.group(3).isdigit():
        # gcvt of V7 writes the exponent as two characters decpt/10+'0' and decpt%10+'0': 100..109 gives ':' + digit, 300 gives 'N0'
        a = "%se%s%d" % (m.group(1), m.group(2), (ord(m.group(3)) - 48) * 10 + int(m.group(4)))
        if _zahl(a) == _zahl(b):
            return "exp3"
    va, vb = _zahl(a), _zahl(b)
    if va is None or vb is None:
        return "unerklaert"
    if va == vb:
        return "stil"
    p = 6 if prec is None else prec
    if conv == "f":
        ulp_dez = 10.0 ** -p
    else:
        e = math.floor(math.log10(abs(x))) if x else 0
        ulp_dez = 10.0 ** (e - (p if conv == "e" else p - 1)) if conv == "e" else 10.0 ** (e - max(p, 1) + 1)
    if abs(va - vb) <= ulp_dez * 1.0001 and abs(x) < 1e15:
        return "rundung"
    if abs(va - vb) <= abs(vb) * 1e-14:
        return "ziffern"
    return "unerklaert"


def fpz_summe(k, nit=1500):
    """fpz.c sum(k) in Python floats (the same operations in the same order)"""
    y = float(1 + k // 8)
    y = y + (k % 8) / 8.0
    s = 0.0
    for i in range(1, nit + 1):
        s = s + i * y / (i + k)
    return s


def fpz_erwartet():
    z = ["parent 0 " + _wort(fpz_summe(0))]
    z += ["run %d %s" % (k, _wort(fpz_summe(k))) for k in (1, 2, 3)]
    return z


# the output of fpsig.c, measured on plus-u3 (doc/plus/gleitkomma.md section 9)
FPSIG_ERWARTET = ["case 0 status 88", "h1 signal", "case 1 status 700", "case 2 status 100",
                  "try 1 (setjmp 0)", "try 2 (setjmp 1)", "try 3 (setjmp 1)", "after, calls 3", "case 3 status 500",
                  "back 0 1", "back 1 2", "back 2 3", "case 4 status 400",
                  "back5 0 1 calls 1", "back5 1 1 calls 2", "back5 2 1 calls 3", "case 5 status 300",
                  "x 3 calls 1", "case 6 status 0"]


# ------------------------------------------------------------------ long shifts of the cc (plan 64 U6 item 4): constant and variable counts, left/right, signed/unsigned
SHL_LV, SHL_LVN, SHL_UV = 0x12345678, -0x12345678, 0x92345678
SHL_GROSS = (0, 0xFFFFFFFF)   # lv << 32, lvn >> 32 as measured with the fixed c1 (E33/E40/F32/F40 also with the shipped one)


def shl_quelle():
    z = []
    for c in range(1, 32):
        z.append("\tr = lv << %d; pr(\"Lc\", %d, r);\n\tr = lvn >> %d; pr(\"Rc\", %d, r);\n\tr = 1L << %d; pr(\"Kc\", %d, r);" % ((c,) * 6))
    return """/* Plan 64 U6: shifts of long by 16 or more.  Lc = lv << const, Rc = lvn >> const, Kc = 1L << const (constant folded), Lv/Rv = the same with a variable count.
   (`unsigned long` does not exist in this cc: "Misplaced 'long'".) */
long lv, lvn, r;
int n, iv, ir;

pr(t, c, v)
char *t;
long v;
{
	printf("%%s %%d %%lx\\n", t, c, v);
}

main()
{
	lv = 0x12345678L;
	lvn = -0x12345678L;
%s
	for (n = 1; n < 32; n++) {
		r = lv << n; pr("Lv", n, r);
		r = lvn >> n; pr("Rv", n, r);
	}
	/* counts at and above 32 (clamped to 32 by c1: the long is shifted out completely) and int shifts (cut at 16) */
	r = lv << 32; pr("E32", 32, r);
	r = lv << 33; pr("E33", 33, r);
	r = lv << 40; pr("E40", 40, r);
	r = lvn >> 32; pr("F32", 32, r);
	r = lvn >> 40; pr("F40", 40, r);
	iv = 0x1235;
	ir = iv << 15; pr("I15", 15, (long)ir & 0xFFFFL);
	ir = iv << 16; pr("I16", 16, (long)ir & 0xFFFFL);
	ir = iv << 17; pr("I17", 17, (long)ir & 0xFFFFL);
	ir = iv >> 17; pr("J17", 17, (long)ir & 0xFFFFL);
	exit(0);
}
""" % "\n".join(z)


def shl_erwartet():
    m = 0xFFFFFFFF
    z = []
    for c in range(1, 32):
        z += ["Lc %d %X" % (c, (SHL_LV << c) & m), "Rc %d %X" % (c, (SHL_LVN >> c) & m), "Kc %d %X" % (c, (1 << c) & m)]
    for n in range(1, 32):
        z += ["Lv %d %X" % (n, (SHL_LV << n) & m), "Rv %d %X" % (n, (SHL_LVN >> n) & m)]
    # counts >= 32: the c1 clamps them to 32; what slal/sral #32 do is MEASURED (see SHL_GROSS), not assumed
    z += ["E32 32 %X" % SHL_GROSS[0], "E33 33 %X" % SHL_GROSS[0], "E40 40 %X" % SHL_GROSS[0], "F32 32 %X" % SHL_GROSS[1], "F40 40 %X" % SHL_GROSS[1],
          "I15 15 8000", "I16 16 0", "I17 17 0", "J17 17 0"]
    return z
