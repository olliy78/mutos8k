#
/*
 *
 *	UNIX debugger - common definitions
 *
 */



/*	Layout of a.out file (fsym):
 *
 *	header of 8 words	magic number 405, 407, 410, 411
 *				text size	)
 *				data size	) in bytes but even
 *				bss size	)
 *				symbol table size
 *				entry point
 *				{unused}
 *				flag set if no relocation
 *
 *
 *	header:		0
 *	text:		16
 *	data:		16+textsize
 *	relocation:	16+textsize+datasize
 *	symbol table:	16+2*(textsize+datasize) or 16+textsize+datasize
 *
 */


/* Differs from V7: the MUTOS /usr/include has no sys/param.h, sys/dir.h, sys/reg.h, sys/user.h, setjmp.h; the headers
 * of the MUTOS kernel (kernel/h) and V7 setjmp.h travel flat next to the sources (PROGRAMME entry of adb) */
#include "param.h"
#include "dir.h"
#include "reg.h"
#include "user.h"
#include <sgtty.h>
#include "mac.h"
#include "mode.h"


#define VARB	11
#define VARD	13
#define VARE	14
#define VARM	22
#define VARS	28
#define VART	29

#define COREMAGIC 0140000

#define RD	0
#define WT	1
#define NSP	0
#define	ISP	1
#define	DSP	2
#define STAR	4
#define STARCOM 0200
#define DSYM	7
#define ISYM	2
#define ASYM	1
#define NSYM	0
#define ESYM	(-1)
#define BKPTSET	1
#define BKPTEXEC 2
#define	SYMSIZ	100
#define MAXSIG	20

#define USERPS	2*(512-1)
#define USERPC	2*(512-2)
#define BPT	03
#define FD	0200
#define	SETTRC	0
#define	RDUSER	2
#define	RIUSER	1
#define	WDUSER	5
#define WIUSER	4
#define	RUREGS	3
#define	WUREGS	6
#define	CONTIN	7
#define	SINGLE	9
#define	EXIT	8

/* Differs from V7: no floating point register printing; the state is still read: words FROFF..FROFF+FRLEN-1 (measured in readregs:
 * loop 4..0x35).  OPEN (A2): meaning of the words. */
#define FROFF	4
#define FRLEN	50

/* Not V7, OPEN (A2 measures the trap frame): offsets of the saved registers in the core header / ptrace register area,
 * PROVISIONAL values taken from the reglist table of the original adb (68A4: "ps" FFFD, "pc" FFFF, "sp" FFFB, "fp" FFEF,
 * "r13" FFEE .. "r8" FFE9, "r7" FFFA .. "r0" FFF3).  `rfp` is the frame pointer (R14); `fp` itself is a local name in format.c. */
#define	ps	-3
#define	pc	-1
#define	sp	-5
#define	rfp	-17
#define	r13	-18
#define	r12	-19
#define	r11	-20
#define	r10	-21
#define	r9	-22
#define	r8	-23
#define	r7	-6
#define	r6	-7
#define	r5	-8
#define	r4	-9
#define	r3	-10
#define	r2	-11
#define	r1	-12
#define	r0	-13

/* Not V7, OPEN (A2): size of the user block in clicks and the click size (kernel/h/param.h: click 256 bytes, user block 0x400 bytes) */
#define USIZE	4
#define ctob(x)	((x)<<8)

#define MAXOFF	255
/* Differs from V7: 72 columns (measured: main stores #0048 into maxpos, 1C86) */
#define MAXPOS	72
#define MAXLIN	128
#define EOF	0
#define EOR	'\n'
#define TB	'\t'
#define QUOTE	0200
#define STRIP	0177
#define LOBYTE	0377
#define EVEN	-2


/* long to ints and back (puns) */
union {
	INT	I[2];
	L_INT	L;
} itolws;

#define leng(a)		((long)((unsigned)(a)))
#define shorten(a)	((int)(a))
#define itol(a,b)	(itolws.I[0]=(a), itolws.I[1]=(b), itolws.L)



/* result type declarations */
L_INT		inkdot();
SYMPTR		lookupsym();
SYMPTR		symget();
POS		get();
POS		chkget();
STRING		exform();
L_INT		round();
BKPTR		scanbkpt();
VOID		fault();

typedef struct sgttyb TTY;
TTY	adbtty, usrtty;
#include "setjmp.h"
jmp_buf erradb;
