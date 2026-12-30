"""Plan 71 A2: program of all forms "function result as factor or dividend" for c1, with the expected values computed here
(16-bit int, 32-bit long, division truncates towards zero).  programm() -> (C source, {label: value}, [float labels])."""


def div(a, b):
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def mod(a, b):
    return a - b * div(a, b)


KOPF = r"""
/* plan 71 A2: function result as factor / dividend; every line prints "label value" */
struct S { int a, b, c; } st[10];
int	v 7;
int	w 5;
int	x 100;
int	c;
int	arr[10];
unsigned uv;
long	lv;
char	cv;

fi(n) { return(n); }
unsigned ui(n) unsigned n; { return(n); }
long lf(n) long n; { return(n); }
char cf(n) { return(n); }
struct S *sp(n) { return(&st[n]); }
int *ip(n) { return(&arr[n]); }
two(a, b) { return(a*100+b); }
#ifdef FLOAT
double df(d) double d; { return(d); }
#endif

pr(s, n) char *s; long n; { printf("%s %ld\n", s, n); }

"""

# (label, statements, expression printed afterwards, expected)
INT = [
    # factor
    ("m1", "", "fi(6)*3", 18),
    ("m2", "", "3*fi(6)", 18),
    ("m3", "", "v*fi(6)", 42),
    ("m4", "", "fi(6)*v", 42),
    ("m5", "", "fi(6)*fi(9)", 54),
    ("m6", "r = fi(6)*11;", "r", 66),
    ("m7", "", "fi(-6)*v", -42),
    ("m8", "", "fi(300)*v", 2100),
    # dividend and divisor
    ("d1", "", "fi(100)/7", 14),
    ("d2", "", "1000/fi(7)", 142),
    ("d3", "", "v*100/fi(7)", 100),
    ("d4", "", "fi(1000)/fi(7)", 142),
    ("d5", "", "fi(-100)/7", div(-100, 7)),
    ("d6", "", "x/fi(7)", 14),
    ("d7", "r = fi(1000)/w;", "r", 200),
    ("r1", "", "fi(100)%7", 2),
    ("r2", "", "1000%fi(7)", 6),
    ("r3", "", "x%fi(7)", 2),
    ("r4", "", "fi(100)%fi(7)", 2),
    ("r5", "", "fi(-100)%7", mod(-100, 7)),
    ("r6", "r = fi(1000)%w + fi(1000)%v;", "r", 0 + 6),
    # powers of two become shifts
    ("p1", "", "fi(6)*4", 24),
    ("p2", "", "fi(100)/8", 12),
    ("p3", "", "fi(100)%16", 4),
    # op= with a global, automatic, register, array, member, pointer lvalue
    ("a1", "c = 1000; c *= fi(3);", "c", 3000),
    ("a2", "c = 1000; c /= fi(7);", "c", 142),
    ("a3", "c = 1000; c %= fi(13);", "c", 12),
    ("a4", "c = 10; c += fi(3)*v;", "c", 31),
    ("a5", "c = 100; c -= fi(3)*w;", "c", 85),
    ("a6", "c = 100; c *= fi(3)*fi(2);", "c", 600),
    ("l1", "a = 1000; a *= fi(3);", "a", 3000),
    ("l2", "a = 1000; a /= fi(7);", "a", 142),
    ("l3", "a = 1000; a %= fi(13);", "a", 12),
    ("g1", "g = 1000; g *= fi(3);", "g", 3000),
    ("g2", "g = 1000; g /= fi(7);", "g", 142),
    ("g3", "g = 1000; g %= fi(13);", "g", 12),
    ("g4", "g = fi(6)*g;", "g", 72),
    ("h1", "arr[2] = 50; arr[2] *= fi(3);", "arr[2]", 150),
    ("h2", "arr[2] = 50; arr[2] /= fi(3);", "arr[2]", 16),
    ("h3", "arr[2] = 50; arr[2] %= fi(3);", "arr[2]", 2),
    ("h4", "st[1].b = 90; st[1].b /= fi(4);", "st[1].b", 22),
    ("h5", "st[1].b = 90; st[1].b *= fi(4);", "st[1].b", 360),
    ("h6", "p = &x; a = 99; p = &a; *p %= fi(8);", "a", 3),
    ("h7", "a = 7; p = &a; *p *= fi(8);", "a", 56),
    ("h8", "arr[1] = 5; arr[fi(1)] *= fi(6);", "arr[1]", 30),
    # the other op= forms on lvalues whose value is loaded before the right operand is computed
    ("o1", "g = 100; g += fi(3);", "g", 103),
    ("o2", "g = 100; g -= fi(3);", "g", 97),
    ("o3", "g = 100; g |= fi(3);", "g", 103),
    ("o4", "g = 100; g &= fi(7);", "g", 4),
    ("o5", "g = 100; g ^= fi(3);", "g", 103),
    ("o6", "g = 100; g <<= fi(3);", "g", 800),
    ("o7", "g = 100; g >>= fi(3);", "g", 12),
    ("o8", "arr[3] = 100; p = &arr[3]; *p += fi(3);", "arr[3]", 103),
    ("o9", "arr[3] = 100; p = &arr[3]; *p -= fi(3);", "arr[3]", 97),
    ("o10", "arr[3] = 100; p = &arr[3]; *p <<= fi(3);", "arr[3]", 800),
    ("o11", "arr[3] = 100; p = &arr[3]; *p /= fi(3)+fi(4);", "arr[3]", 14),
    ("o12", "arr[3] = 100; arr[fi(3)] %= fi(3)*fi(5);", "arr[3]", 10),
    ("o13", "cv = 10; cv += fi(3);", "cv", 13),
    ("o14", "cv = 100; cv /= fi(2)+fi(3);", "cv", 20),
    ("o15", "g = 1000; g /= fi(3)*fi(5);", "g", 66),
    ("o16", "c = 1000; c /= fi(3)+fi(5);", "c", 125),
    ("o17", "st[1].c = 1000; sq = &st[1]; sq->c /= fi(7);", "st[1].c", 142),
    ("o18", "g = 1000; g *= v + fi(3);", "g", 10000),
    ("o19", "a = 1000; a %= fi(7)*fi(2);", "a", 1000 % 14),
    # nested and mixed
    ("n1", "", "fi(fi(3)*4)*fi(2)", 24),
    ("n2", "", "(fi(3)+1)*5", 20),
    ("n3", "", "fi(3)*(v+1)", 24),
    ("n4", "", "fi(2)*fi(3)*fi(4)", 24),
    ("n5", "", "v*w + fi(3)*w", 50),
    ("n6", "", "fi(3)*w + fi(4)*v", 43),
    ("n7", "", "(v+w)*(fi(3)+fi(4))", 84),
    ("n8", "", "fi(100)/fi(3)*fi(2)", 66),
    ("n9", "", "(fi(100)%7 + fi(100)/7)*fi(2)", 32),
    ("n10", "", "v*w*fi(2) + fi(9)/fi(2)", 74),
    ("n11", "", "two(fi(3)*3, fi(10)%3)", 901),
    ("n12", "", "(*fp)(6)*3", 18),
    ("n13", "", "v > 0 ? fi(3)*3 : fi(4)/2", 9),
    ("n14", "", "v < 0 ? fi(3)*3 : fi(40)%7", 5),
    ("n15", "r = 0; if (fi(3)*3 == 9) r = 1;", "r", 1),
    ("n16", "r = 0; if (fi(100)%7 == 2) r = 1;", "r", 1),
    ("n17", "r = 0; while (fi(r)*2 < 10) r++;", "r", 5),
    ("n18", "switch (fi(3)*v) { case 21: r = 1; break; default: r = 0; }", "r", 1),
    # char
    ("c1", "", "cf(-3)*3", -9),
    ("c2", "", "cf(100)/3", 33),
    ("c3", "", "cf(100)%7", 2),
    ("c4", "", "3*cf(-100)/7", div(-300, 7)),
    ("c5", "cv = 5; cv *= fi(3);", "cv", 15),
    ("c6", "cv = 100; cv /= cf(3);", "cv", 33),
    ("c7", "cv = 100; cv %= cf(7);", "cv", 2),
    ("c8", "cv = 4; cv *= cf(5)*3;", "cv", 60),
    # pointer arithmetic (element size 6: multiplication and division)
    ("q1", "st[2].b = 22;", "(st + fi(2))->b", 22),
    ("q2", "st[3].c = 33;", "st[fi(3)].c", 33),
    ("q3", "", "sp(5) - st", 5),
    ("q4", "", "sp(7) - sp(2)", 5),
    ("q5", "sq = st; sq += fi(4); st[4].a = 44;", "sq->a", 44),
    ("q6", "sq = st + 8; sq -= fi(3); st[5].a = 55;", "sq->a", 55),
    ("q7", "arr[6] = 66; p = arr + fi(3)*2;", "*p", 66),
    ("q8", "p = arr; p += fi(2)*3; arr[6] = 67;", "*p", 67),
    ("q9", "", "ip(7) - arr", 7),
    ("q10", "", "sp(fi(2)*3) - st", 6),
]

UNSIGNED = [
    ("u1", "", "(long)(unsigned)(ui(-25536)/3)", 13333),
    ("u2", "", "(long)(unsigned)(ui(-25536)%7)", 40000 % 7),
    ("u3", "", "(long)(unsigned)(ui(3)*ui(20000))", 60000),
    ("u4", "uv = 50000; uv /= ui(7);", "(long)uv", 7142),
    ("u5", "uv = 50000; uv %= ui(11);", "(long)uv", 50000 % 11),
    ("u6", "uv = 7; uv *= ui(9000);", "(long)uv", 63000),
    ("u7", "uv = 50000;", "(long)(unsigned)(uv/ui(9))", 5555),
    ("u8", "", "(long)(unsigned)(65000/ui(7))", 65000 // 7),
    ("u9", "", "(long)(unsigned)(ui(-25536)/8)", 5000),
]

LONG = [
    ("k1", "", "lf(100000L)*3L", 300000),
    ("k2", "", "lf(100000L)/7L", 14285),
    ("k3", "", "lf(100000L)%7L", 100000 % 7),
    ("k4", "lv = 100000L; lv *= lf(3L);", "lv", 300000),
    ("k5", "lv = 100000L; lv /= lf(7L);", "lv", 14285),
    ("k6", "lv = 100000L; lv %= lf(7L);", "lv", 100000 % 7),
    ("k7", "lv = 300L;", "lv*lf(1000L)", 300000),
    ("k8", "lv = 1000000L;", "lv/lf(7L)", 142857),
    ("k9", "lv = 1000000L;", "lv%lf(7L)", 1000000 % 7),
    ("k10", "", "lf(1000L)*lf(1000L)", 1000000),
    ("k11", "", "fi(3)*100000L", 300000),
    ("k12", "", "100000L/fi(7)", 14285),
    ("k13", "", "lf(100000L)*fi(3)", 300000),
    ("k14", "", "(long)fi(1000)*fi(1000)", 1000000),
    ("k15", "lv = 5L; lv *= fi(7);", "lv", 35),
    ("k16", "", "lf(-100000L)/fi(7)", div(-100000, 7)),
    ("k17", "", "lf(-100000L)%fi(7)", mod(-100000, 7)),
    ("k18", "arr[0] = 0; lp = &lv; lv = 300000L; *lp /= fi(3);", "lv", 100000),
    ("k19", "lp = &lv; lv = 300000L; *lp *= lf(2L);", "lv", 600000),
    ("k20", "lp = &lv; lv = 300001L; *lp %= lf(7L);", "lv", 300001 % 7),
    ("k21", "lp = &lv; lv = 300000L; *lp += lf(2L);", "lv", 300002),
    ("k22", "lp = &lv; lv = 300000L; *lp += fi(3);", "lv", 300003),
    ("k23", "lp = &lv; lv = 300000L; *lp = fi(3);", "lv", 3),
    ("k24", "lp = &lv; lv = 300000L; *lp *= fi(3);", "lv", 900000),
    ("k25", "lp = &lv; lv = 300000L;", "*lp/fi(3)", 100000),
    # the same wrong register without a call: a deep int operand of a long operator while a pointer register is live
    ("k26", "lp = &lv; lv = 300000L; a = 3; r = 1; *lp /= a*a+r;", "lv", 30000),
    ("k27", "lp = &lv; lv = 300000L; a = 3; r = 1;", "*lp + (a*r+a)", 300006),
]

FLOAT = [
    ("f1", "", "(long)(df(2.0)*3.0)", 6),
    ("f2", "", "(long)(3.0*df(2.5)*2.0)", 15),
    ("f3", "", "(long)(df(9.0)/df(3.0))", 3),
    ("f4", "d = 4.0; d *= df(2.5);", "(long)d", 10),
    ("f5", "d = 40.0; d /= df(8.0);", "(long)d", 5),
    ("f6", "", "(long)(fi(3)*2.5)", 7),
    ("f7", "", "(long)(df(7.0)*fi(2))", 14),
    ("f8", "", "(long)(fi(10)/df(4.0)*2.0)", 5),
    ("f9", "d = df(1.5);", "(long)(d*df(4.0))", 6),
    ("f10", "", "(long)df(7.5)", 7),
    ("f11", "r = df(7.5);", "r", 7),
    ("f12", "a = 5;", "a + (int)df(3.5)", 8),
    ("f13", "d = 4.0;", "(long)(d*fi(3) + fi(2)*d)", 20),
    ("f14", "d = fi(3)*2.5 + fi(2)*1.5;", "(long)d", 10),
    ("f15", "d = fi(7);", "(long)d", 7),
    ("f16", "c = 3; c *= fi(2)*df(2.5);", "c", 15),
]


def programm():
    """(source, {label: value}, [labels only present with -DFLOAT])."""
    z = [KOPF]
    soll, gleit = {}, []
    faelle = [(x, False) for x in INT + UNSIGNED + LONG] + [(x, True) for x in FLOAT]
    for i in range(0, len(faelle), 8):          # small functions: c0/c1 have limited tables
        z.append("t%d()\n{\n\tint a, r;\n\tregister int g;\n\tint *p;\n\tlong *lp;\n\tstruct S *sq;\n\tint (*fp)();\n#ifdef FLOAT\n\tdouble d;\n#endif\n\n\tfp = fi;\n\tg = 12;\n" % (i // 8))
        for (lab, stm, ex, val), fl in faelle[i:i + 8]:
            if fl:
                gleit.append(lab)
                z.append("#ifdef FLOAT\n")
            z.append("\t%s\n\tpr(\"%s\", (long)(%s));\n" % (stm, lab, ex))
            if fl:
                z.append("#endif\n")
            soll[lab] = val
        z.append("}\n\n")
    z.append("main()\n{\n" + "".join("\tt%d();\n" % i for i in range(len(range(0, len(faelle), 8)))) + "}\n")
    return "".join(z), soll, gleit


def auswerten(text):
    """{label: value} of the output of the program."""
    aus = {}
    for z in text.split("\n"):
        t = z.split()
        if len(t) == 2:
            aus[t[0]] = int(t[1])
    return aus
