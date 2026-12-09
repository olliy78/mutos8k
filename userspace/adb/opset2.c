/* opset2.c, part 2 of the Z8000 disassembler: operand table, system call names, operand and register output.
   The tables were read from the original image (data 62F4..65FB) by a host script; this C text is the source. */

/* Not V7: reconstructed from the MUTOS binary (listing address 20AE-2B2D, data 62F4-67E9, doc/userspace/wk_a4.md).
 * Second module of the original opset (see opset.c).  The functions are PLACEHOLDERS (A5), names are role names; they carry the
 * switches (table words 65FC: 12, 6614: 2, 6618: 18) and the string literals in the original order, so that the pool lies at
 * the original addresses (663C: system call names, then 678C: the literals of the functions). */

#include "defs.h"

/* operand table entry: class code and four mask/shift words (meaning: wk_a4.md) */
struct opnd {
	int	od_class;
	int	od_w[4];
};

/* system call name entry (index = system call number of MUTOS: sysent.c, 0 = clearsig) */
struct sysnam {
	int	sy_nargs;
	char	*sy_name;
};

/* 62F4: operand classes */
struct opnd opndtab[] = {
	{ 0xA, { 0xFFFE, 0xFFFE, 0x0, 0x0 } },
	{ 0xB, { 0xFFFF, 0x0, 0xF0, 0x0 } },
	{ 0xC, { 0xFFFF, 0x3, 0xF0, 0xF } },
	{ 0xD, { 0x8, 0xFFFF, 0xF, 0xF0 } },
	{ 0xE, { 0x8, 0x1, 0xF, 0xF0 } },
	{ 0xF, { 0xFFFF, 0xD, 0xF0, 0xF } },
	{ 0x10, { 0xFFFE, 0xFFFE, 0x0, 0x0 } },
	{ 0x11, { 0xF, 0x0, 0xF0, 0x0 } },
	{ 0x12, { 0xF, 0xF, 0xF0, 0xF00 } },
	{ 0x14, { 0x1, 0xFFFF, 0xF, 0xF0 } },
	{ 0x15, { 0x1, 0xFFFF, 0xF, 0xF0 } },
	{ 0x16, { 0xFFFF, 0x1, 0xF0, 0xF } },
	{ 0x17, { 0xFFFF, 0x0, 0xF0, 0x0 } },
	{ 0x18, { 0xFFFF, 0x0, 0xF0, 0x0 } },
	{ 0x19, { 0x2, 0xFFFF, 0xF0, 0xF } },
	{ 0x1A, { 0xFFFF, 0x2, 0xF, 0xF0 } },
	{ 0x1B, { 0x11, 0x0, 0xF, 0x0 } },
	{ 0x1C, { 0x10, 0x0, 0xF, 0x0 } },
	{ 0x1D, { 0xFFFE, 0xFFFE, 0xF, 0x0 } },
	{ 0x33, { 0xFFFF, 0x3, 0xF0, 0xFFFF } },
	{ 0x34, { 0x1, 0x3, 0xF0, 0x3 } },
	{ 0x35, { 0xFFFF, 0x3, 0xF0, 0xFFFF } },
	{ 0x3D, { 0x1, 0xFFFF, 0xF00, 0xF0 } },
	{ 0x3E, { 0xFFFF, 0x1, 0xF0, 0xF00 } },
	{ 0x42, { 0x1, 0x1, 0xF0, 0xF00 } },
	{ 0x1F, { 0x1, 0xC, 0xF00, 0x7F } },
	{ 0x20, { 0x1, 0x3, 0xF00, 0xFF } },
	{ 0x21, { 0x8, 0xC, 0xF00, 0xFF } },
	{ 0x22, { 0xC, 0x0, 0xFFF, 0x0 } },
	{ 0x29, { 0x7, 0x1, 0xF0, 0xF } },
	{ 0x2A, { 0x6, 0x1, 0xF0, 0xF } },
	{ 0x2B, { 0x1, 0x7, 0xF, 0xF0 } },
	{ 0x2C, { 0x1, 0x6, 0xF, 0xF0 } },
	{ 0x2D, { 0xC, 0x1, 0xFFFF, 0xF } },
	{ 0x2E, { 0x1, 0xC, 0xF, 0xFFFF } },
	{ 0x40, { 0x2, 0x2, 0xF0, 0xF0 } },
	{ 0x41, { 0x1, 0x2, 0xF0, 0xF0 } },
	{ 0x43, { 0x2, 0x2, 0xF0, 0xF0 } },
	{ 0x44, { 0x2, 0x2, 0xF0, 0xF0 } },
	{ 0x3F, { 0x1, 0x1, 0xF00, 0xF } },
	{ 0x47, { 0x1, 0x4, 0xF0, 0xFFFF } },
	{ 0x48, { 0x4, 0x1, 0xFFFF, 0xF0 } },
	{ 0x49, { 0x1, 0x2, 0xF, 0xF0 } },
	{ 0x4A, { 0x2, 0x1, 0xF0, 0xF } },
	{ 0x51, { 0x9, 0x1, 0xF, 0xF0 } },
	{ 0x52, { 0x1, 0x9, 0xF0, 0xF } },
	{ 0x53, { 0x1, 0x0, 0xF0, 0x0 } },
	{ 0x5B, { 0xA, 0x0, 0xF0, 0x0 } },
	{ 0x5C, { 0xB, 0x0, 0x3, 0x0 } },
	{ 0x5D, { 0x0, 0x0, 0x0, 0x0 } },
	{ 0x5E, { 0x8, 0x0, 0xF, 0x0 } },
	{ 0x5F, { 0xE, 0x0, 0xFF, 0x0 } },
};

/* 64FC: system calls (argument count, name) */
struct sysnam systab[] = {
	{ 0, "clearsig" },
	{ 1, "exit" },
	{ 0, "fork" },
	{ 3, "read" },
	{ 3, "write" },
	{ 2, "open" },
	{ 1, "close" },
	{ 0, "wait" },
	{ 2, "creat" },
	{ 2, "link" },
	{ 1, "unlink" },
	{ 2, "exec" },
	{ 1, "chdir" },
	{ 0, "time" },
	{ 3, "mknod" },
	{ 2, "chmod" },
	{ 3, "chown" },
	{ 1, "break" },
	{ 2, "stat" },
	{ 4, "seek" },
	{ 0, "getpid" },
	{ 3, "mount" },
	{ 1, "umount" },
	{ 1, "setuid" },
	{ 0, "getuid" },
	{ 2, "stime" },
	{ 4, "ptrace" },
	{ 1, "alarm" },
	{ 2, "fstat" },
	{ 0, "pause" },
	{ 2, "utime" },
	{ 2, "stty" },
	{ 2, "gtty" },
	{ 2, "access" },
	{ 1, "nice" },
	{ 1, "ftime" },
	{ 0, "sync" },
	{ 2, "kill" },
	{ 0, "38" },
	{ 0, "39" },
	{ 0, "40" },
	{ 2, "dup" },
	{ 0, "pipe" },
	{ 1, "times" },
	{ 4, "profil" },
	{ 0, "45" },
	{ 1, "setgid" },
	{ 0, "getgid" },
	{ 2, "signal" },
	{ 0, "49" },
	{ 0, "50" },
	{ 0, "51" },
	{ 0, "52" },
	{ 0, "53" },
	{ 3, "ioctl" },
	{ 0, "55" },
	{ 0, "56" },
	{ 0, "57" },
	{ 0, "58" },
	{ 3, "exece" },
	{ 1, "umask" },
	{ 1, "chroot" },
	{ 0, "62" },
	{ 0, "63" },
};

/* 20AE, 38 bytes: fetch the next instruction word (inkdot + chkget) */
opnextw()
{
	return(0);
}

/* 20D4, 1272 bytes: operand class decoder (calls opoperand).  PLACEHOLDER: two switches with 12 (65FC) and 2 (6614) table words */
opclass(x)
{
	switch (x) {
	case 0: return(1);
	case 1: return(2);
	case 2: return(3);
	case 11: return(4);
	}
	switch (x) {
	case 0: return(5);
	case 1: return(6);
	}
	return(0);
}

/* 25CC, 910 bytes: operand output.  PLACEHOLDER: a switch with 18 table words (6618) and the format literals in original order */
opoperand(x)
{
	switch (x) {
	case 0: return(1);
	case 1: return(2);
	case 2: return(3);
	case 3: return(4);
	case 4: return(5);
	case 17: return(6);
	}
	printf("");
	printf("f%d");
	printf("@SP");
	printf("@FP");
	printf("@r%d");
	printf("nvi,vi");
	printf("vi");
	printf("nvi");
	printf("#%x");
	printf("");
	printf("");
	printf("%x(FP)");
	printf("%x(r%d)");
	printf("r%d(#");
	printf("%x)");
	printf("r%d(r%d)");
	printf("def %x");
	return(0);
}

/* 295A, 36 bytes: sign helper (prints '-', negates) */
opsign()
{
	return(0);
}

/* 297E, 146 bytes: register name output (r%d, rr, rl/rh, SP/FP) */
opreg()
{
	printf("SP");
	printf("FP");
	printf("%d");
	return(0);
}

/* 2A10, 160 bytes: immediate operand #%x */
opimm()
{
	printf("#%x");
	printf("");
	return(0);
}

/* 2AB0, 126 bytes: condition / flag names (7 x printc) */
opcond()
{
	return(0);
}
