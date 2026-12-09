/* Host shell for c2 (tools/userspace/hostc2.py): replaces <stdio.h> for the old K&R sources.
 * No libc is linked (gcc -m32 has no 32-bit libc here); everything below lives in shim.c on raw Linux system calls. */
#ifndef HOSTC2_STDIO_H
#define HOSTC2_STDIO_H
#define NULL	0
#define EOF	(-1)
#define stdin	0
#define stdout	1
#define stderr	2
extern int printf(), fprintf(), sprintf(), putchar(), getchar(), freopen(), exit();
extern char *sbrk();
/* NULL deref of the guest (address 0 is readable there) replaced by a zeroed node, see hostc2.py */
extern char hostnull[64];
#define hostnl(p)	((p) ? (p) : (void *)hostnull)
#endif
