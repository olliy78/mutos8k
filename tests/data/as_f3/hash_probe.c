/* Plan 53 B1a, F3: the hash table of `as` (loc2 of main) must start all zero.  Host probe (gcc -m32, freestanding): hashini() fills the table
 * at bufp1 with the mnemonic/keyword/condition tables of as_tab.c, then hashfind("CALL") is looked up.
 * argc == 1: cleared table (what the original gets from the kernel's zeroed stack, and what ASFIX makes of main): exit code 1 = found.
 * argc == 2: table filled with 0x5a5a words (a dirty stack, any other run-time system): hashins() finds no free slot, "HASHSZ too small": exit code 2. */
#include "as.h"
char *bufp1;
static int tab[1601];
static void quit(c) int c; { for (;;) __asm__ volatile ("int $0x80" : : "a"(1), "b"(c)); }
prmsg(s) char *s; { }
fatal() { quit(2); }
cmp8(a, b) char *a, *b; { int i; for (i = 0; i < 8; i++) { if (a[i] != b[i]) return 0; if (!a[i]) return 1; } return 1; }
int main(argc, argv) int argc; char **argv; {
	int i;
	for (i = 0; i < 1601; i++) tab[i] = argc > 1 ? 0x5a5a : 0;
	bufp1 = (char *)tab;
	hashini();
	return hashfind("CALL", 1) != 0;
}
__attribute__((used)) static void cstart(long *sp) { quit(main((int)sp[0], (char **)(sp + 1))); }
__asm__(".globl _start\n_start:\n\tmov %esp,%eax\n\tand $-16,%esp\n\tsub $12,%esp\n\tpush %eax\n\tcall cstart\n");
