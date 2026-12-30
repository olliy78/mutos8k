/* malloc.c -- core and swap map allocation (kernel mutos_1216, 2DF0..2F48): malloc, mfree.
 *
 * Origin:   complete
 * Source:   UNIX V7 usr/sys/sys/malloc.c in the form of the TUHS collection Research/Torsten_Hippe_v7 (the closest known relative, assembled 1995 from unknown sources; "Hippe" names the
 *           collection, not the author), standard configuration of usr/sys/conf/m.h (PROC_MAX, EXIT, LRUI on;
 *           SYSACCT, SYSPHYS, SYSLOCK, DISKMON, INSTRM, MX, SGTTY, SEPID, UNIBMAP, XBUF off; tools/herkunft/ifdef_resolve.py).
 *           Both functions carry the text of the collection (map limit "< MAPSIZ", panic "map overflow"; MAPSIZ = NPROC/2 = 15).
 * Evidence: measured with tools/herkunft/herkunft.py (level abs): file 83% V7 and 83% System III, malloc 71%, mfree 91%
 *           before the restoration.  Same call graph (wakeup on runin when freeing core).  The only parts that are in
 *           neither source are the two map-size checks (see Deviations).
 * Roundtrip: cc -O in the guest, per function against mutos_1216; see doc/herkunft/malloc.md.
 * Deviations: panic text "map overflow\n" (the kernel string at 8AE4 has the newline; the collection has none).  Otherwise the text is the collection's
 *           (diff -w against the switch-resolved tree).  Before 2026-11-03: break at bp - mp >= 15 and bp - mp > 15 as literals.
 *
 * Plan 71 C6 (mutos-plus, -DPLUSCFG): a full map no longer panics, mapfull() drops the smallest hole.
 * Data: coremap = A09C, swapmap = A0DC (16 entries each), runin = 8DD6, text 8AE4 "map overflow\n".
 * An entry is {m_size, m_addr}, 4 bytes. */
#include "param.h"
#include "systm.h"
#include "map.h"

#ifdef EM1024
/* plan 68 M2: coremap has more entries than swapmap (param.h) */
#define	MAPLIM(mp)	((mp) == coremap ? CMAPSIZ : SMAPSIZ)
#else
#define	MAPLIM(mp)	MAPSIZ
#endif

#ifdef PLUSCFG
/* plan 71 C6: units of the dropped holes, [0] core clicks, [1] swap blocks (initialized: not in the BSS of bss.s) */
unsigned maplost[2] = { 0, 0 };
struct map *mapfull();
#endif

/*
 * Allocate 'size' units from the given
 * map. Return the base of the allocated
 * space.
 * In a map, the addresses are increasing and the
 * list is terminated by a 0 size.
 * The core map unit is 64 bytes; the swap map unit
 * is 512 bytes.
 * Algorithm is first-fit.
 */
/* KERNEL 2DF0 */
malloc(mp, size)
struct map *mp;
{
	register unsigned int a;
	register struct map *bp;

#ifdef EM1024
again:
#endif
	for(bp=mp;bp->m_size && ((bp-mp) < MAPLIM(mp));bp++) {
		if (bp->m_size >= size) {
			a = bp->m_addr;
			bp->m_addr += size;
			if ((bp->m_size -= size) == 0) {
				do {
					bp++;
					(bp-1)->m_addr = bp->m_addr;
				} while ((bp-1)->m_size = bp->m_size);
			}
			return(a);
		}
	}
#ifdef EM1024
	/* plan 71 C7: the disk cache gives pages back before a process goes out or gets ENOMEM (rk.c) */
	if (mp == coremap && kcroom((unsigned)size))
		goto again;
#endif
	return(0);
}

/*
 * Free the previously allocated space aa
 * of size units into the specified map.
 * Sort aa into map and combine on
 * one or both ends if possible.
 */
/* KERNEL 2E5A */
mfree(mp, size, a)
struct map *mp;
register int a;
{
	register struct map *bp;
	register unsigned int t;

	if ((bp = mp)==coremap && runin) {
		runin = 0;
		wakeup((caddr_t)&runin);	/* Wake scheduler when freeing core */
	}
	for (; bp->m_addr<=a && bp->m_size!=0; bp++);
	if (bp>mp && (bp-1)->m_addr+(bp-1)->m_size == a) {
		(bp-1)->m_size += size;
		if (a+size == bp->m_addr) {
			(bp-1)->m_size += bp->m_size;
			while (bp->m_size) {
				bp++;
				(bp-1)->m_addr = bp->m_addr;
				(bp-1)->m_size = bp->m_size;
			}
		}
	} else {
		if (a+size == bp->m_addr && bp->m_size) {
			bp->m_addr -= size;
			bp->m_size += size;
		} else if (size) {
#ifdef PLUSCFG
			if ((bp = mapfull(mp, bp, size, a)) == NULL)
				return;
#endif
			do {
#ifndef PLUSCFG
				if((bp-mp) > MAPLIM(mp))
					panic("map overflow\n");	/* Hippe: panic("map overflow"); MUTOS text has the newline (8AE4) */
#endif
				t = bp->m_addr;
				bp->m_addr = a;
				a = t;
				t = bp->m_size;
				bp->m_size = size;
				bp++;
			} while (size = t);
		}
	}
}

#ifdef PLUSCFG
/*
 * plan 71 C6: a new hole of `size` units is to be entered before bp (V7 and MUTOS: panic "map overflow" when the list is
 * full).  A full list drops its smallest hole, which may be the new one: the units are lost until the next start, nothing
 * is handed out twice.  -> place for the new hole, NULL: it is the one dropped.  One message per map, the rest is counted
 * in maplost (mfree() runs with interrupts off too).
 */
struct map *
mapfull(mp, bp, size, a)
struct map *mp, *bp;
int size;
unsigned a;
{
	register struct map *p, *min;
	int i;

	min = mp;
	for (p = mp; p->m_size; p++)
		if (p->m_size < min->m_size)
			min = p;
	if (p - mp < MAPLIM(mp))
		return(bp);
	i = mp != coremap;
	if (maplost[i] == 0)
		printf(i ? "swap map full: swap space lost\n" : "core map full: memory lost\n");
	if (size <= min->m_size) {
		maplost[i] += size;
		return(NULL);
	}
	maplost[i] += min->m_size;
	if (min < bp)
		bp--;
	for (p = min; p->m_size; p++) {
		p->m_addr = (p+1)->m_addr;
		p->m_size = (p+1)->m_size;
	}
	return(bp);
}
#endif

#ifdef EM1024
/*
 * plan 68 M2: allocate exactly the units a .. a+size-1 of the map (to grow a piece in place).  -> 1 done, 0 not free.
 * The free block that holds them is cut: the part in front stays, the part behind goes back with mfree().
 */
mallocat(mp, size, a)
struct map *mp;
int size;
unsigned a;
{
	register struct map *bp;
	register unsigned t, e;

	if (mp == coremap)
		kcat(a, (unsigned)size);	/* plan 71 C7: the disk cache may lie in the piece */
	for (bp = mp; bp->m_size && (bp-mp) < MAPLIM(mp); bp++) {
		if (bp->m_addr > a)
			break;
		e = bp->m_addr + bp->m_size;
		if (a + size > e)
			continue;
		t = a - bp->m_addr;
		if (t) {
			bp->m_size = t;
			t = e - (a + size);
			if (t)
				mfree(mp, t, a + size);
		} else {
			bp->m_addr += size;
			if ((bp->m_size -= size) == 0) {
				do {
					bp++;
					(bp-1)->m_addr = bp->m_addr;
				} while ((bp-1)->m_size = bp->m_size);
			}
		}
		return(1);
	}
	return(0);
}
#endif
