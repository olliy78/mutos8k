#
/*
 *
 *	UNIX debugger - common definitions
 *
 */



/*	Layout of a.out file (fsym):
 *
 *	header of 8 words	magic number 0xE807 (A_MAGIC1), 0xE811 (A_MAGIC3), 0xE805 (A_MAGIC4)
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
 *	Differs from V7: big-endian 16-bit words as in V7, but the magic numbers are the MUTOS ones (include/a.out.h of the
 *	disk, struct exec: a_magic a_text a_data a_bss a_syms a_entry a_unused a_flag; measured in setsym 45AC: read 16 bytes
 *	then CP #E807, #E811, #E805).  Symbol entry = struct nlist of the same file: n_name[8], n_type, n_unused, n_value = 12 bytes
 *	(measured: setsym divides the symbol table size by 12, 4618).
 *	Core file (setcor 47BA): the 0x400-byte user block (kernel/h/user.h, written by core() in kernel/c/sig.c 0D56), then the
 *	data segment u_dsize clicks of 256 bytes from user address 0 (the kernel folds text into data, see sys1.c getxfile: u_tsize
 *	is 0 for E807), then the stack segment from (saved SP & 0xFF00) up to 0x10000.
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

/* V7 constant, not referenced by the MUTOS adb (no immediate 0xC000 as a magic in the listing) */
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
/* V7 constant, not referenced in the MUTOS adb (the signal name table has 16 entries, the kernel has NSIG 17: signal 16 is not named) */
#define MAXSIG	20

/* a.out magic numbers (measured: setsym 45AC compares with #E807 #E811 #E805; the same values are in include/a.out.h of the
 * disk: A_MAGIC1 0xE807 normal, A_MAGIC3 0xE811 separate I and D, A_MAGIC4 0xE805 overlay).  mutos-plus (plan 68) adds
 * A_MAGIC2 and A_MAGIC5 below.  The EM1024 kernel runs E810 and E811 (plan 68 M3), no kernel runs 0xE831 yet; adb knows neither the
 * large 40-byte header nor 0xE707. */
#define A_MAGIC1	0xE807
#define A_MAGIC3	0xE811
#define A_MAGIC4	0xE805
/* mutos-plus (plan 68): E810 = pure text (ld -n), E831 = separate spaces with overlays (ld -i -Z): a header of 16 words
 * (largest overlay, 15 overlay lengths) behind the a.out header, the overlays between base text and data */
#define A_MAGIC2	0xE810
#define A_MAGIC5	0xE831

/* Differs from V7: byte offsets into the user block of the saved PS and PC for ptrace(RUREGS) are not used (no 0x3FA / 0x3FE
 * immediate in the listing; registers are read through reglist[].roffs, see below).  Values for reference: the user block
 * is 0x400 bytes, ps is word -3 and pc word -1 counted from its end (measured, see ps and pc below). */
#define USERPS	2*(512-3)
#define USERPC	2*(512-1)

/* Differs from V7: breakpoint instruction.  A privileged instruction executed in user mode makes the kernel (trap.c, case 2+USER)
 * send SIGTRC when its opcode word is 0x7C06 (0x7C04 gives SIGEMT, 0x7C05 SIGIOT).  Measured: PUSH #7C06 as the third
 * argument of ptrace(WIUSER,..) in setbp 43D8 (4402) and execbkpt 41DA (4230).  The saved PC is behind the instruction:
 * runpcs looks for the breakpoint at PC-2 (listing 4008; *assumption* that this is what the Z8001 hardware saves,
 * the kernel does not change the PC for this trap). */
#define BPT	0x7C06
#define FD	0200

/* ptrace requests: the numbers are those of V7 (kernel/c/sig.c procxmt: case 1..9).  Argument order of the system call
 * (kernel/c/sig.c ptrace, sysent 26 with 4 arguments, listing _ptrace 527A: LDM R0,4(R14),#4 ; SC #1A): request, pid, address, data,
 * as the adb source calls it (V7 libc swaps them).  Addresses are 16-bit (int); the value is a 16-bit word, the reply is the
 * first return value (R4).  There is no separate I space: requests 1 and 2 read the same word (fuword), 4 and 5 write one word,
 * 4 only differs in making the text segment writable (estabur ..6) and marking the text XWRIT.  Odd addresses: adb reads
 * the word at the even address (access: adr&~01) and the next one for the second byte. */
#define	SETTRC	0
#define	RDUSER	2
#define	RIUSER	1
#define	WDUSER	5
#define	WIUSER	4
/* 3 and 6: read and write the user block (u) at a BYTE offset below 0x400 (procxmt: ((int *)&u)[i>>1]).  The write only reaches the
 * 16 registers (regloc[], 88CC), the PS word (ar0[10]; the kernel clears 0x4800 and sets 0x1000 in it) and the floating point
 * save area u_fparea (15C..1EB). */
#define	RUREGS	3
#define	WUREGS	6
/* 7 = continue, 9 = single step (sets 0x0800 in the saved PS, the trace trap clears it again), 8 = force exit.  The ADDRESS
 * argument is the new PC unless it is 1; the DATA argument is the signal to deliver (0 = none). */
#define	CONTIN	7
#define	SINGLE	9
#define	EXIT	8

/* Differs from V7: no floating point register printing, but the state is still read (readregs 451E, loop 4..0x35 with an
 * UNSIGNED compare, i.e. the limit is a pointer expression as in V7: FROFF is &(0->fpsr) there, here the same value 4 typed
 * as int *, FRLEN 25 words = 50 bytes).  Each ptrace(RUREGS,pid,i,0) with i = 4..53 reads the u word at byte offset i
 * (twice per word); the values land in corhdr[4..53] and are never printed (measured: no reference to them in print.c).
 * The user block has no floating point state there (u_rsav, kernel/h/user.h): the loop is a leftover of the V7 text. */
#define FROFF	((int *)4)
#define FRLEN	25

/* Register offsets: WORD indexes counted from the END of the 0x400-byte user block (endhdr = &corhdr[512]; the byte offset for
 * ptrace(RUREGS/WUREGS) is 2*(512+offset), runpcs 3F6E / command: ADD #0200).  Measured twice:
 *  (a) the reglist table of the original adb (68A4, 18 entries: ps FFFD, pc FFFF, sp FFFB, fp FFEF, r13 FFEE .. r8 FFE9, r7 FFFA .. r0 FFF3),
 *  (b) the kernel: the trap frame is at the top of the kernel stack in the user block.  trap() (kernel/c/trap.c) has the arguments
 *      dev, ident, r0..r7, sp, xx, ps, pcseg, pc and u_ar0 = &r0, so r0..r7 = ar0[0..7], sp = ar0[8], ps (FCW) = ar0[10],
 *      segment of the PC = ar0[11], pc = ar0[12] = the last word of the block.  r8..r13 and r14 are not in the entry frame: they
 *      are pushed by csv at the entry of trap() (csv 53D6 / kernel csv: LDM @R15,R8,#7), directly below dev: r14 = ar0[-4],
 *      r13 = ar0[-5] .. r8 = ar0[-10].  regloc[] in the kernel (88CC) lists the same: 0..7, -10..-4, 8 for r0..r15.
 * With ar0 = word -13: r0 -13 .. r7 -6, sp -5, (-4 unused word), ps -3, (-2 = segment of pc), pc -1, r14 -17, r13 -18 .. r8 -23.
 * `rfp` is r14, the frame pointer of the Z8000 C code (csv); `fp` itself is a local name in format.c.
 * r15 is the user stack pointer, named sp. */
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

/* Differs from V7: the user block is 0x400 bytes (kernel core(): u_count = 0x400; procxmt: i >= 0x400 is refused) = 4 clicks of
 * 256 bytes.  The click size is measured by the shifts of setcor (SLL #8 of u_tsize, u_dsize) and the stack from the saved SP & 0xFF00.
 * kernel/h/param.h does not define USIZE or ctob, so adb has to. */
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
