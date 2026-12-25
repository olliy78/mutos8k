/*
 * Signal injection program (plan 68 M4): root ovi0.c, overlays ovia.c (1), ovib.c (2), ovic.c (3).
 * The test delivers SIGINT at every instruction boundary of the runtime; the output must not change.
 * argv[1]: "c" handler in overlay 3, "r" handler in the root, "j" the handler longjmps to main.
 */
#define SIGINT	2

extern int jmain[], jin[];
extern int sigbad, once;
