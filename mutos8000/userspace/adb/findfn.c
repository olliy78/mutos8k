#
/*
 *
 *	UNIX debugger
 *
 */

#include "defs.h"


MSG		NOCFN;

INT		callpc;
BOOL		localok;
SYMTAB		symbol;

STRING		errflg;


/* Not V7 (the V7 text decodes PDP-11 jsr instructions): reconstructed from the MUTOS binary, listing 1104..123F.
 * The caller's frame: [cframe] = saved r14, [cframe+2] = return address (csv, see defs.h), arguments from cframe+4.  The call
 * instruction in front of the return address is identified by its Z8000 opcode (measured):
 *	5F00 addr	CALL address			(target = word at callpc-2)
 *	5Fn0 addr	CALL address(Rn)		(indirect: the symbol is looked up for the previous callpc)
 *	1Fn0		CALL @Rn			(same)
 *	Dxxx		CALR				(target = callpc - 2*(low 12 bits))
 * The number of argument words is taken from the instruction after the call: INC R15,#n (A9Fn, n-1 in the low nibble)
 * or ADD R15,#imm (010F imm).
 * Register variables: three are declared so that inst lands in R11 as in the original (addr is R13, narg R12 is unused). */
findroutine(cframe)
	L_INT		cframe;
{
	REG INT		addr, narg, inst;
	INT		lastpc, back2;

	localok=FALSE; lastpc=callpc;
	callpc=get(cframe+2, DSP); back2=get(leng(callpc-2), ISP);
	IF (inst=get(leng(callpc-4), ISP)) == 0x5F00
	THEN	addr = back2;
	ELIF (inst&0xFF0F)==0x5F00 ORF (back2&0xFF0F)==0x1F00
	THEN	addr = lastpc;
	ELIF (back2&0xF000)==0xD000
	THEN	addr = callpc-((back2&0x0FFF)<<1);
	ELSE	errflg=NOCFN;
		return(0);
	FI
	IF findsym(addr,ISYM) == -1
	THEN	symbol.symc[0] = '?';
		symbol.symc[1] = 0;
		symbol.symv = 0;
	ELSE	localok=TRUE;
	FI
	inst = get(leng(callpc), ISP);
	IF (inst&0xFFF0)==0xA9F0
	THEN	return(((inst&0x000F)+1)/2);
	FI
	IF inst == 0x010F
	THEN	return(get(leng(callpc+2), ISP)/2);
	FI
	return(0);
}
