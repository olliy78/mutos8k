/* param.h -- tunable variables, priorities, signals, fundamental constants.
 *
 * Origin:   partial
 * Source:   UNIX V7 usr/sys/h/param.h in the form of the TUHS collection Research/Torsten_Hippe_v7 (the closest known relative, assembled
 *           1995 from unknown sources; "Hippe" names the collection, not the author): names, order, comments; signal names SIGINS, SIGTRC,
 *           SIGFPT, SIGKIL, SIGCLK as there (the System III aliases SIGILL, SIGTRAP, ... were removed 2026-11-03).  MAPSIZ (NPROC/2),
 *           TIMEZONE (0), DSTFLAG 0, NPROC 30, NINODE 50, NFILE 50, NMOUNT 5, MAXUPRC 15, HZ 50 are the collection's values
 *           (Spencer V7: 150 / 200 / 175 / 8 / 25 / 60 / 5*60 / 1); NBUF 20 and NCALL 9 differ (Hippe 12 / 10; measured in the kernel).
 * Evidence: H2 file similarity 52% V7 / 44% System III.  Measured in the kernel: NOFILE 20, BSIZE 512, NINODE 50, NFILE 50,
 *           NBUF 20, NMOUNT 5, NPROC 30 (proc A11C..A464, 0x348/0x1C), MAXUPRC 15 (fork compares with 15), NCALL 9 (callout
 *           CE58..CE8E), sleep queue 64 chains (slpque, hash (chan>>5)&63), clock 50 Hz, PZERO 25, NZERO 20, DIRSIZ 14,
 *           NSIG 17 (psignal: sig < 17; u_signal[17]), error numbers ENFILE 23 / EMFILE 24 / EBADF 9 / EPERM 1.
 *           Marked "guessed" below: not measured (taken from V7/WEGA, check before use).
 * Deviations: the tunables have MUTOS values; the click is 256 bytes (V7: 64), hence ctod; macros V7 has but the kernel does
 *           not use are not defined (SINCR, CANBSIZ, NTEXT, NCLIST, MSGBUFS, BSLOP, USIZE, UBASE,
 *           INFSIZE, CBSIZE, CROUND, ctos, stoc, ctob, btoc, UMODE, USERMODE, INTPRI, BASEPRI); the typedefs are in types.h.
 */
#ifndef PARAM_H
#define PARAM_H
#include "types.h"
/*
 * tunable variables
 */

#ifdef EM1024			/* plan 61: the EM1024 kernel, start values (the tables lie below the end of the text) */
#define	NBUF	48
#define	NINODE	100
#define	NFILE	100
#define	KCMIN	28		/* plan 71 C7b: pages of the disk cache that processes do not take away (rk.c) */
#define	KCTHRF	0		/* plan 71 C7: the disk cache takes new blocks only in its sample sets when fewer than 1 of 2^KCTHR */
#define	KCTHRH	2		/* lookups there hit (floppy, hard disk; 0 = never), rk.c */
#else
#define	NBUF	20		/* size of buffer cache */
#define	NINODE	50		/* number of in core inodes */
#define	NFILE	50		/* number of in core file structures */
#endif
/* plan 71 C6 (mutos-plus): 10 mount slots; no limit per user below the table itself (the last entry stays root's, sys1.c);
 * the core and swap maps hold 32 holes (bound: one hole more than pieces, NPROC + 1), see mfree() for a full map */
#ifndef PLUSCFG
#define	NMOUNT	5		/* number of mountable file systems */
#define	MAXUPRC	15		/* max processes per user */
#else
#define	NMOUNT	10		/* number of mountable file systems */
#define	MAXUPRC	NPROC		/* max processes per user */
#endif
#define	MAXMEM	64		/* max core per process (guessed) */
#define	SSIZE	5		/* initial stack size (guessed) */
#define	NOFILE	20		/* max open files per process */
#ifndef PLUSCFG
#define	MAPSIZ	(NPROC/2)	/* size of core/swap allocation area (the maps hold MAPSIZ+1 = 16 entries, coremap A09C, swapmap A0DC) */
#else
#define	MAPSIZ	32		/* holes of the core and of the swap map (MAPSIZ+1 entries with the end mark) */
#endif
#define	NCALL	9		/* max simultaneous time callouts (callout CE58..CE8E, 6 bytes per entry) */
#ifdef EM1024
#define	NPROC	50
#else
#define	NPROC	30		/* max number of processes (proc[] A11C..A464) */
#endif
#define	HZ	50		/* Ticks/second of the clock */
#define	TIMEZONE (0)		/* Minutes westward from Greenwich */
#define	DSTFLAG	0		/* Daylight Saving Time applies in this locality */
#define	NCARGS	5120		/* # characters in exec arglist (guessed) */

/*
 * plan 65 L1: switches for hardware the A5120.16 does not have or the plus build does not serve.  They are the single place of the
 * configuration: kernel/c, kernel/conf and kernel/plus/daten.c read them; kernel/plus/abs.s and bss.s are generated from them
 * (tools/plus/seg0karte.py, checked by tests/test_plus_schalter.py).
 *   FDDRV  defined: the raw floppy driver dev0 (bdevsw[0], cdevsw[10], vector 1AH) is built; not defined: both rows are nodev, dev0.c is only
 *          the empty interrupt routine the vector table of low.s refers to.
 *   NLP    printer slots in memory (lpt, lpbuf, lpmbx); lp.c refuses unit >= NLP.
 *   NTTY   lines including the console (ttyt, ttyhw, ttyobuf); tcopen refuses minor >= NTTY.
 * Without PLUSCFG (the original) everything is on and the code is unchanged.  The plus build has all three off: FDDRV not defined, NLP 1, NTTY 3.
 * To build "on" (today's scope before plan 65) define FDDRV, NLP 2, NTTY 4 before this header and use the "on" abs.s/bss.s of seg0karte.py.
 */
#ifdef PLUSCFG
#ifndef NLP
#define	NLP	1
#endif
#ifndef NTTY
#define	NTTY	3
#endif
#else
#define	FDDRV
#define	NLP	2
#define	NTTY	4
#endif

/* plan 68 M4a, plan 71 B (both kernels): the only FCW a user program runs with: normal mode, not segmented, VI on (start code
 * of main: ldps); FCWFLAG = C Z S P/V D H, the only bits sigret and ptrace take over, STEPBIT = single step, set by the kernel
 * only (ptrace 9) */
#define	USERFCW	0x1000
#define	STEPBIT	0x0800
#define	FCWFLAG	0x00FC

/*
 * plan 61: two kernels from one source tree.  EM1024 (only together with PLUSCFG, on the cc line of EVERY module:
 * gastbau.py --ziel em1024) builds the kernel for the EM1024 with mapper; without it the EM256 kernel.
 * USLBAS is the address in segment 0 of the u area slot of memory segment 0; the slot of the process with core address
 * p_addr is USLBAS + 4 * p_addr (1 KB each), NSLOT slots (segments 0..NSLOT-1).  USLBAS must be a multiple of 256.
 * C uses USLBAS, low.s the symbol _uslot of abs.s, which tools/plus/seg0karte.py makes from this value.
 * KREGV_UB: spoiled kernel of the regression set (gastbau.py --var uslbas, EM256 only), the slots at D400.
 *
 * plan 68 M1/M2, EM1024: no slots and no fixed process segments.  The mapper shows the running process as segment USEG
 * and its u page as page F of segment 0 (u stays at FC00).  Memory is handed out from coremap in whole 4 KB pages
 * (PGCL clicks): per process a u page (the u area in its last 1 KB, the mapper prototype at its start), a data piece
 * (text + data + bss) and a stack piece (slp.c, doc/em1024.md).  UWIN is a page of segment 0 the kernel uses as a window on
 * the u page of another process (uwin(page), asm/mapinit.s); resume, copyseg and clearseg are replaced by name.
 */
#ifdef EM1024
#define	NTEXT	24		/* plan 68 M3: entries of the text table (text.c) */
#define	PGCL	16		/* clicks per mapper page */
#define	PGUP(c)	(((c) + 15) & ~15)	/* clicks rounded up to whole pages */
#define	UCLOFF	12		/* click of the u area inside the u page */
#define	TEXTCL	0x0100		/* click of the kernel text: physical block 1 (mapinit.s, plan 71 C4) */
#define	UCLICK0	(TEXTCL + ((((unsigned)etext + 0x0FFF) >> 12) << 4))	/* u page of process 0: behind the text */
/* entries of coremap: a list has at most one hole more than allocations, and at most 3 pieces per process (u page, data,
 * stack), NTEXT texts and a piece being moved exist at a time (3 * NPROC + NTEXT + 4 = 178) */
#define	CMAPSIZ	180
/* plan 71 C4: the word of the mapper table for physical page pg (10 bits, 4 MB) with the protection v (1 valid, 2 write,
 * 4 warning): page bits 0..7 are the frame byte, bits 8 and 9 go to bits 3 and 4 of the protection byte.  The only place in
 * C that puts a page into such a word; asm/mapinit.s does the same in pgword.  pg is evaluated twice. */
#define	MAPW(pg,v)	(((pg) << 8) | (((pg) >> 5) & 030) | (v))
/* plan 71 C6: swap holds per process an image and the arguments of its exece, and NTEXT text copies (2 * NPROC + NTEXT + 1
 * = 125 holes) */
#define	SMAPSIZ	180		/* entries of swapmap */
/*
 * plan 69: page B (until then D): the BSS of job control passed D000.  B is the page below the data: they start at the
 * text length (at least UWIN + 1000H), the tables below the text end at UWIN at most (or skip the page); the BSS may grow
 * up to the fixed objects (E672H).  A lower page would take room below the text away from buffers (plan D2).
 */
#define	UWIN	0xB000
#define	USEG	0x0100
#define	resume	mresume
#define	copyseg	mcopyseg
#define	clearseg	mclrseg
#define	NSLOT	14		/* only for the resume of low.s, which this kernel does not call */
#else
#define	NSLOT	4
#endif
#ifdef KREGV_UB
#define	USLBAS	0xD400
#else
#ifdef EM1024
#define	USLBAS	0xB000		/* only for _uslot of abs.s, used by the resume of low.s which this kernel does not call */
#else
#define	USLBAS	0xEC00
#endif
#endif

/*
 * plan 68 M3: SHTEXT = the kernel calls the shared text routines of text.c (xfree, xccdec, xumount, xrele): the EM1024
 * kernel, and the original form (without PLUSCFG, where they are stubs).  The EM256 plus kernel leaves the calls out.
 */
#ifdef EM1024
#define	SHTEXT
#endif
#ifndef PLUSCFG
#define	SHTEXT
#endif

/*
 * priorities
 * probably should not be
 * altered too much
 */

#define	PSWP	0
#define	PINOD	10
#define	PRIBIO	20
#define	PZERO	25
#define	NZERO	20
#define	PPIPE	26
#define	PWAIT	30
#define	PSLEP	40
#define	PUSER	50

/*
 * signals
 * dont change
 */

#define	NSIG	17
/*
 * No more than 16 signals (1-16) because they are
 * stored in bits in a word.
 */
#define	SIGHUP	1	/* hangup */
#define	SIGINT	2	/* interrupt (rubout) */
#define	SIGQUIT	3	/* quit (FS) */
#define	SIGINS	4	/* illegal instruction */
#define	SIGTRC	5	/* trace or breakpoint */
#define	SIGIOT	6	/* iot */
#define	SIGEMT	7	/* emt */
#define	SIGFPT	8	/* floating exception */
#define	SIGKIL	9	/* kill, uncatchable termination */
#define	SIGBUS	10	/* bus error */
#define	SIGSEG	11	/* segmentation violation */
#define	SIGSYS	12	/* bad system call */
#define	SIGPIPE	13	/* end of pipe */
#define	SIGCLK	14	/* alarm clock */
#define	SIGTRM	15	/* Catchable termination */

#ifdef EM1024
/*
 * plan 69 J1 (EM1024 kernel): job control signals, numbers of 2.11BSD.  1..16 stay in p_sig and u_signal[NSIG]; the
 * signals NSIG..NSIGX-1 are bit (n - NSIG) of pj_sig (h/proc.h) and u_sig2[n - NSIG] (h/user.h).
 */
#define	NSIGX	23
#define	SIGSTOP	17	/* stop, uncatchable */
#define	SIGTSTP	18	/* stop from the terminal */
#define	SIGCONT	19	/* continue a stopped process */
#define	SIGCHLD	20	/* to the parent: a child stopped or ended */
#define	SIGTTIN	21	/* background read of the terminal (J2) */
#define	SIGTTOU	22	/* background write of the terminal (J2) */
#define	SBIT(n)	(1 << ((n) - NSIG))
#define	STOPSET	(SBIT(SIGSTOP)|SBIT(SIGTSTP)|SBIT(SIGTTIN)|SBIT(SIGTTOU))
/* options of wait3 */
#define	WNOHANG	1	/* do not wait */
#define	WUNTRACED 2	/* report stopped children that are not traced */
#endif

/*
 * fundamental constants of the implementation--
 * cannot be changed easily
 */

#define	NBPW	sizeof(int)	/* number of bytes in an integer */
#define	BSIZE	512		/* size of secondary block (bytes) */
#define	NINDIR	(BSIZE/sizeof(daddr_t))
#define	BMASK	0777		/* BSIZE-1 */
#define	BSHIFT	9		/* LOG2(BSIZE) */
#define	NMASK	0177		/* NINDIR-1 */
#define	NSHIFT	7		/* LOG2(NINDIR) */
#define	NODEV	(dev_t)(-1)
#define	CMASK	0		/* default mask for file creation */
#define	ROOTINO	((ino_t)2)	/* i number of all roots */
#define	SUPERB	1		/* block number of the super block (V7: ((daddr_t)1); with it ialloc grows by 2 bytes: measured) */
#define	DIRSIZ	14		/* max characters per directory */
#define	NICINOD	100		/* number of superblock inodes */
#define	NICFREE	50		/* number of superblock free blocks */
#define	ISIG	1		/* signal flag in tty (guessed) */

/*
 * Some macros for units conversion
 */
/* Core clicks to disk blocks (MUTOS: click = 256 bytes; V7: ((x+7)>>3) for 64-byte clicks) */
#define	ctod(x)		(((x)+1)>>1)

/* inumber to disk address */
#define	itod(x)	(daddr_t)((((unsigned)(x)+15)>>3))

/* inumber to disk offset */
#define	itoo(x)	(int)(((x)+15)&07)

/* major part of a device */
#define	major(x)	(int)(((unsigned)(x)>>8))

/* minor part of a device */
#define	minor(x)	(int)((x)&0377)

/* make a device number */
#define	makedev(x,y)	(dev_t)((x)<<8 | (y))
#endif
