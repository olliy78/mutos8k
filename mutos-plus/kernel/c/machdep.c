/* machdep.c -- machine dependent code in C (kernel mutos_1216, 34F6..36A0): startup, one RET stub, sendsig, sigret.
 *
 * Origin:   partial
 * Source:   UNIX V7 usr/sys/sys/machdep.c, only in the skeleton: startup (memory sizing loop "zero and free all of core", message
 *           "mem = %D"), sendsig (push PC and PS on the user stack, set the new PC).  Both are rewritten for the Z8001
 *           (segmented memory probed through usegm, no UNIBUS map, no MAXMEM, other frame): MUTOS own text.  kstub and sigret have no V7
 *           counterpart (the PDP-11 returns from a signal with rti; V7 sigret does not exist).  The V7 functions mapalloc, dump, estabur etc.
 *           of machdep.c are not in this file (mapalloc is in bio.c).  System III PDP-11 uts/pdp11/os/machdep.c: same skeleton, no
 *           System III feature present.
 * Evidence: measured with tools/herkunft/herkunft.py (level abs): startup 23% (System III 21%), sendsig 55% (49%), sigret 14%
 *           against sendsig, kstub 100% (noise: empty function); file similarity 20% (V7), 23% (System III).  Only a weak skeleton.
 * Roundtrip: cc -O in the guest, per function against mutos_1216; see doc/herkunft/machdep.md.
 * Deviations: all four functions are Z8001 specific; the V7 text is kept as a comment where it explains the structure.
 *           mutos-plus: with -DPLUSCFG startup prints the identification string (m8kc.h, plan 54c K9.5) and calls swapcfg() (rk.c), doc/plus/abweichungen.md K6.5.
 *
 * Hand assembler (mch.s, NOT rebuilt here): csv/cret, savu/resume, spl0..spl7/splx, fuword/fubyte/suword/subyte,
 * copyin/copyout/copyseg/clearseg, idle, trap entry 030E, start 027E.
 * Data: segment selection of the user accesses usegm = 8DC0 (suword/fuword read it), maxmem = 8DDC, text 8B4E "mem = %D\n".
 * Names of the user space accesses: 04CC = fubyte (read byte), 04DA = fuword (read word), 0508 = subyte, 0514 = suword -- the map
 * (kernel_namen.md K6b) had them swapped; this assignment holds in the sources.
 * K6b called 3630 "backup"; it is the return from the signal (sigret, counterpart of sendsig, sub function 0 of sysent). */
#include "param.h"
#include "systm.h"
#include "dir.h"
#include "user.h"
#include "proc.h"
#include "map.h"
#ifdef PLUSCFG
#include "m8kc.h"
#endif

extern int usegm;
extern int maxmem;

#ifdef EM1024
/* the head of the export table of conf.c, its full form is there */
extern struct cfem {
	int	ce_ver;
	unsigned ce_uslb;
	int	ce_npage;
} cf_em;

int	memseg = 16;		/* plan 71 C4: 64 KB segments of physical memory: 16 (1 MB) or 64 (4 MB); initialised: in data */

/*
 * plan 71 C4: how many MB do the pages have?  t = click of a free page of the first megabyte; t + m * 1000H is the same page
 * of megabyte m (page bits 8 and 9).  The four cells get different words; a megabyte that does not exist (or a missing address
 * line) mirrors, then fewer than four still hold theirs.  The words found there are put back.  -> 1..4, 4 = all four apart
 */
memsize(t)
unsigned t;
{
	int old[4];
	register m, n;

	for (m = 0; m < 4; m++)
		old[m] = mpeek(t + (m << 12), 0);
	for (m = 0; m < 4; m++)
		mpoke(t + (m << 12), 0, 0x5A00 + m);
	n = 0;
	for (m = 0; m < 4; m++)
		if (mpeek(t + (m << 12), 0) == 0x5A00 + m)
			n++;
	for (m = 0; m < 4; m++)
		mpoke(t + (m << 12), 0, old[m]);
	return(n);
}
#endif

/*
 * Machine-dependent startup code
 *
 * V7: zero and free all of core by probing with fuibyte through UISA/UISD
 * until a segment does not answer; 11/70: initialize UBMAP; print
 * "mem = %D"; clip to MAXMEM.  MUTOS: the same loop over the segment
 * numbers (usegm selects the segment the user byte access reads), then
 * the swap map is freed.
 */
/* KERNEL 34F6 */
startup()
{
	register unsigned c;
#ifndef EM1024
	register char t;	/* char: the kernel loads t into r3 before the compare with the fubyte() result */
#else
	register i;
	int n, nmb;
	unsigned first, top;
	extern char etext[];	/* UCLICK0 */
#endif

	mchinit();
#ifdef EM1024
	/*
	 * plan 68 M2: all 4 KB pages of segments 1..15 behind the kernel text and the u page of process 0, which lie at
	 * the start of block 1 (plan 71 C4), go into coremap (clicks).  The mapper words of process 0 are zero.
	 * Plan 71 C4: a card of 4 MB is used as such only when the kernel finds it itself AND the loader says so (mc_nmb,
	 * m8kc.h); else 1 MB: segments 16..63 then never go to the U880 side, which would mirror them.
	 */
	clearseg(UCLICK0);
	n = memsize(UCLICK0 + PGCL);
	nmb = 0;		/* no table, or an older loader */
	if (M8KC->mc_mag[0] == 'M' && M8KC->mc_ver == 1)
		nmb = M8KC->mc_nmb;
	if (n != nmb)
		printf("EM1024: %d MB found, %d MB from the loader: 1 MB used\n", n, nmb);
	else if (n == 4)
		memseg = 64;
	first = UCLICK0 + PGCL;
	top = (unsigned)memseg << 8;
	kcinit(top);		/* plan 71 C7: the disk cache grows down from here, into free memory only */
	for (c = first; c < top; c += PGCL) {
		for (i = 0; i < PGCL; i++)
			clearseg(c + i);
		maxmem += PGCL;
		mfree(coremap, PGCL, c);
	}
	cf_em.ce_npage = maxmem / PGCL;
	{	/* plan 69: process 0 starts with the default dispositions, the u page is not all zero there */
		register i;

		for (i = 0; i < NSIGX - NSIG; i++)
			u.u_sig2[i] = 0;
		for (i = 0; i < 4; i++)
			u.u_jres[i] = 0;
	}
#else
	c = 0xFCFF;
	c >>= 8;
	c += 4;
	t = 0x55;
	for (; c < 0x400; c++) {
		usegm = c & 0x7F00;
		subyte((int)c << 8, t);	/* (int): signed shift SLA, not SLL */
		if (fubyte((int)c << 8) != t)
			break;
		clearseg(c);
		maxmem++;
		mfree(coremap, 1, c);
	}
#endif
#ifdef PLUSCFG
	/* plan 54c K9.5: the identification string on the same line.  Measured: as a separate printf line it made mutoscpa stop with
	 * fatal error B (busy DCB) under CP/A, putchar() waits at most 10000 rounds for the previous character (presumably the BIOS
	 * scroll of the full screen takes longer). */
#ifdef EM1024
	printf("mem = %D %s EM1024\n", (long)maxmem << 8, M8KID);
#else
	printf("mem = %D %s\n", (long)maxmem << 8, M8KID);
#endif
#else
	printf("mem = %D\n", (long)maxmem << 8);
#endif
#ifdef EM1024
	usegm = USEG;	/* the running process, set once: resume() does not change it */
#else
	usegm = 0;
#endif
#ifndef EM1024
	if (maxmem > 256)
		maxmem = 256;
#endif
#ifdef PLUSCFG
	swapcfg();	/* mutos-plus (plan 54a 7): swplo/nswap by the format of the root disk (rk.c) */
#endif
	mfree(swapmap, nswap, 1);
	swplo--;
}

/*
 * MUTOS: empty function (V7 has no counterpart; position between startup and sendsig).
 * mutos-plus (plan 62 O2): left out with -DPLUSCFG, together with its call in main().
 */
#ifndef PLUSCFG
/* KERNEL 35AC */
kstub()
{
}
#endif

/*
 * Let a process handle a signal by simulating an interrupt
 *
 * V7 text (PDP-11: push PS and PC, clear the trace bit, set the new PC):
 *
 * sendsig(p, signo)
 * caddr_t p;
 * {
 *	register unsigned n;
 *
 *	n = u.u_ar0[R6] - 4;
 *	grow(n);
 *	suword((caddr_t)n+2, u.u_ar0[RPS]);
 *	suword((caddr_t)n, u.u_ar0[R7]);
 *	u.u_ar0[R6] = n;
 *	u.u_ar0[RPS] &= ~TBIT;
 *	u.u_ar0[R7] = (int)p;
 * }
 *
 * MUTOS: pushes four words (ar0[-1], ar0[10], ar0[11], ar0[12]) on the user
 * stack, which is grown first; user SP is ar0[8], the new PC goes to ar0[12].
 * (Assumed from the code: ar0[12] is the saved PC, ar0[10..11] the saved
 * FCW / segment word; not measured against the entry code.)
 */
/* KERNEL 35AE */
#ifdef EM1024
/*
 * plan 69 J3: ext 1 = the frame carries the mask (hi, lo) that sigret() restores: two words above the frame of the four,
 * marked by bit 15 of its first word.  The first word is the mapped overlay (0 without overlays).
 */
sendsig(p, n, ext, hi, lo)
#else
sendsig(p, n)
#endif
{
	register sp;
#ifdef EM1024
	int k, all;
#endif

	sp = u.u_ar0[8];
	sp -= 8;
#ifdef EM1024
	if (ext)
		sp -= 4;
#endif
#ifndef PLUSCFG
	grow(sp);	/* mutos-plus: grow() only returns 0, the result is not used (plan 62 O2) */
#endif
#ifdef EM1024
	/* plan 68 M2 (V7: grow(n)); a frame that cannot be written (stack into the data) ends the process */
	grow((unsigned)sp >> 12);
	/* plan 68 M4: the first word of the frame keeps the mapped overlay of an overlay program, one for each signal level */
	k = 0;
	all = ovsum(&u, 16);
	if (all)
		k = u.u_curov;
	if (ext)
		k |= 0x8000;
	if (suword(sp+6, u.u_ar0[12]) || suword(sp+4, u.u_ar0[11]) || suword(sp+2, u.u_ar0[10]) || suword(sp, k)
	    || ext && (suword(sp+8, hi) || suword(sp+10, lo))) {
		n = SIGSEG;
		if (core())
			n += 0200;
		exit(n);
	}
#else
	suword(sp+6, u.u_ar0[12]);
	suword(sp+4, u.u_ar0[11]);
	suword(sp+2, u.u_ar0[10]);
	suword(sp, u.u_ar0[-1]);
#endif
	u.u_ar0[8] = sp;
	u.u_ar0[12] = p;
}

/*
 * MUTOS: return from a signal (sysent entry 0, called from trap() in
 * case 6+USER): reloads ar0[12], ar0[11] and ar0[10] from the user stack and
 * drops the frame built by sendsig.  No V7 counterpart (PDP-11: rti).
 */
/* KERNEL 3630 */
sigret()
{
	register sp;
#ifdef EM1024
	int frame[4];	/* overlay and flag, FCW, segment, PC */
	int mask[2];	/* plan 69 J3: high, low, behind the frame when bit 15 of the first word is set */
	int k, all;

	/*
	 * plan 68 M4a: the frame is user data (any program may issue sc #0).  An odd stack pointer, a frame running over FFFF
	 * or one that cannot be read is SIGSEG; only the condition flags and the PC offset are taken from it.
	 * Plan 68 M4: an overlay program also gets its overlay back, checked (a missing one is SIGSEG).
	 */
	sp = u.u_ar0[8];
	if ((sp & 1) || (unsigned)sp > 0xFFF8 || copyin((caddr_t)sp, (caddr_t)frame, 8)
	    || (frame[0] & 0x8000) && ((unsigned)sp > 0xFFF4 || copyin((caddr_t)(sp+8), (caddr_t)mask, 4))) {
		jfault(SIGSEG);
		psignal(u.u_procp, SIGSEG);
		return;
	}
	all = ovsum(&u, 16);
	if (all) {
		k = frame[0] & 15;
		if (ovok(k) == 0) {
			jfault(SIGSEG);
			psignal(u.u_procp, SIGSEG);
			return;
		}
		u.u_curov = k;
		ovmap();
	}
	u.u_ar0[10] = USERFCW | (u.u_ar0[10] & STEPBIT) | (frame[1] & FCWFLAG);
	u.u_ar0[11] = USEG;
	u.u_ar0[12] = frame[3] & ~1;
	if (frame[0] & 0x8000) {
		jsetmk(mask[0], mask[1]);
		sp += 4;
	}
	u.u_ar0[8] = sp + 8;
#else

	sp = u.u_ar0[8];
#ifdef PLUSCFG
	/*
	 * plan 71 B: as the EM1024 kernel, only the condition flags and the PC offset come from the user stack; the PC
	 * segment of the trap frame stays
	 */
	u.u_ar0[12] = fuword(sp+6) & ~1;
	u.u_ar0[10] = USERFCW | (u.u_ar0[10] & STEPBIT) | (fuword(sp+2) & FCWFLAG);
#else
	u.u_ar0[12] = fuword(sp+6);
	u.u_ar0[11] = fuword(sp+4);
	u.u_ar0[10] = fuword(sp+2);
#endif
	u.u_ar0[8] = sp + 8;
#endif
}
