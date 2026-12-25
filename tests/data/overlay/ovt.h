/*
 * Overlay test programs (plan 68 M4): root ovt0.c, overlays ovta.c (1), ovtb.c (2), ovtc.c (3).
 * Link: ld -i -X /usr/lib/crt0.o ovt0.o -Z ovta.o -Z ovtb.o -Z ovtc.o -Y ovl.o -lc
 */
#define SIGINT	2
#define SIGQUIT	3

extern int jmain[], jin[], jh[];
extern int nsig, sigbad;
long a_long(), c_long();
double b_dbl();
int (*a_ptr())();
union du { double d; long l[2]; };
