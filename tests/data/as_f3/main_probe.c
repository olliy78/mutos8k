/* Plan 53 B1a, F3: main() of `as` (as_main.c, built with -Dmain=asmain) on a DIRTY stack.  The stubs replace everything main calls; hashini() checks
 * that the table at bufp1 (loc2 of main) is all zero.  Exit code: 0 = zero, 3 = not zero (the error F3), 4 = hashini was never called. */
#include "as.h"
char *bufp1, *bufp2, *bufp3, *bufp4;
char area3[64], area4[64], symtab[13584], yysbuf[200], numcls[8];
char *yysptr, *symcur;
int pass, errcount, yylineno;
FILE *yyin;
fseek() { }
extern asmain();
static int state = 4;
static void quit(c) int c; { for (;;) __asm__ volatile ("int $0x80" : : "a"(1), "b"(c)); }
hashini() { int i; state = 0; for (i = 0; i < 1601; i++) if (((int *)bufp1)[i]) state = 3; }
clsini() { }
as_args() { }
yyparse() { pass = 1; }
oflall() { }
fatal() { quit(5); }
exit(c) int c; { quit(state); }
static void dirty() { volatile char buf[4096]; int i; for (i = 0; i < 4096; i++) buf[i] = 0x5a; }
int main(argc, argv) int argc; char **argv; { dirty(); asmain(argc, argv); return 9; }
__attribute__((used)) static void cstart(long *sp) { quit(main((int)sp[0], (char **)(sp + 1))); }
__asm__(".globl _start\n_start:\n\tmov %esp,%eax\n\tand $-16,%esp\n\tsub $12,%esp\n\tpush %eax\n\tcall cstart\n");
