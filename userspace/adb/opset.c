#
/*
 *	UNIX debugger -- instruction disassembly (Z8000)
 */

/* Not V7: reconstructed from the MUTOS binary (listing address 1E10-2B2D, doc/userspace/wk_a0.md).
 * TEMPORARY STUBS: the Z8000 disassembler of MUTOS adb has no V7 counterpart.  The function names other than printins
 * are role names (the original names are unknown); the tables (opcodes 58D0, FPU opcodes 5E2A, operand classes 62F4,
 * system call names 64FC, conditions 58A6, "kein code %x" 62E6) come with A4/A5.  The stubs exist so that the other
 * modules link; their addresses in the original are in the comments. */

#include "defs.h"

/* 1E10, 670 bytes: V7 name, Z8000 body */
printins(f,idsp,ins)
{
	return(0);
}

/* 20AE, 38 bytes: fetch the next instruction word (inkdot + chkget) */
opnextw()
{
	return(0);
}

/* 20D4, 1272 bytes: operand class decoder (calls 25CC) */
opclass()
{
	return(0);
}

/* 25CC, 910 bytes: operand output (f%d @SP @FP @r%d #%x ...) */
opoperand()
{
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
	return(0);
}

/* 2A10, 160 bytes: immediate operand #%x */
opimm()
{
	return(0);
}

/* 2AB0, 126 bytes: condition / flag names (7 x printc) */
opcond()
{
	return(0);
}
