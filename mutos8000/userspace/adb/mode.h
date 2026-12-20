#include "machine.h"
/*
 *	UNIX debugger
 */

#define MAXCOM	64
#define MAXARG	32
#define LINSIZ	256
TYPE	int		INT;
TYPE	int		VOID;
TYPE	long int	L_INT;
/* Differs from V7: floating point is gone from the MUTOS adb, but the original binary still allocates the V7 locals of type
 * REAL/L_REAL (item: union real, exform: fw, printf: rptr), so the types stay (declarations only, no float code is generated) */
TYPE	float		REAL;
TYPE	double		L_REAL;
TYPE	unsigned	POS;
TYPE	char		BOOL;
TYPE	char		CHAR;
TYPE	char		*STRING;
TYPE	char		MSG[];
TYPE	struct map	MAP;
TYPE	MAP		*MAPPTR;
TYPE	struct symtab	SYMTAB;
TYPE	SYMTAB		*SYMPTR;
TYPE	struct symslave SYMSLAVE;
TYPE	struct bkpt	BKPT;
TYPE	BKPT		*BKPTR;


/* file address maps; 6 longs and the file descriptor = 26 bytes (measured: txtmap at 6C8C, f2 at 6CA0, ufd at 6CA4; datmap at 6CA6, f2 at 6CBA, ufd at 6CBE, setsym 45AC / setcor 47BA) */
struct map {
	L_INT	b1;
	L_INT	e1;
	L_INT	f1;
	L_INT	b2;
	L_INT	e2;
	L_INT	f2;
	INT	ufd;
};


/* slave table for symbols */
struct symslave {
	SYMV	valslave;
	INT	typslave;
};

/* breakpoint: measured layout (runpcs 3F6E, setbp 43D8: loc +0, ins +2, count +4, initcnt +6, flag +8, comm +10 (MAXCOM 64), nxtbkpt +0x4A) */
struct bkpt {
	INT	loc;
	INT	ins;
	INT	count;
	INT	initcnt;
	INT	flag;
	CHAR	comm[MAXCOM];
	BKPT	*nxtbkpt;
};

TYPE	struct reglist	REGLIST;
TYPE	REGLIST		*REGPTR;
/* one entry of reglist[]: name pointer, word offset from the end of the user block (4 bytes, measured: stride 4 in printregs 3E3A) */
struct reglist {
	STRING	rname;
	INT	roffs;
};


