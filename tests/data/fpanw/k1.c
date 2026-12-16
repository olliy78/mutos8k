/* Plan 64 U4: decimal constants through the c1 (its own atof).  Expected words: tools/plus/fpanw.py (v7_atof, the algorithm of c1's atof). */
double d25 = 2.5;
double dm25 = -2.5;
double tiny = 1e-300;
double big = 1e300;
double d01 = 0.1;
double dten = 10;
double dh = 123456.789;
double dz = 0.0;
double d15 = 1.5e10;
double f1() { return 2.5; }
double f2() { double y; y = -0.1; return y; }
double f3(x) double x; { return x * 3.25 + 0.5; }
