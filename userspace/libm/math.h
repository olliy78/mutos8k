/* plus (plan 64 U6): math.h for the IEEE double of MUTOS (the V7 PDP-11 header has HUGE = largest PDP float 1.7e38 and LOGHUGE 39; HUGE here is 1.7e308, slightly below the largest double: the c1 atof gives exponent 7FF, a NaN, for 1.7976931348623157e308) */
extern double fabs(), floor(), ceil(), fmod(), ldexp();
extern double sqrt(), hypot(), atof();
extern double sin(), cos(), tan(), asin(), acos(), atan(), atan2();
extern double exp(), log(), log10(), pow();
extern double sinh(), cosh(), tanh();
extern double gamma();
extern double j0(), j1(), jn(), y0(), y1(), yn();

#define HUGE	1.7e308
#define LOGHUGE 709
