/* main.c -- system start (kernel mutos_1216, 0674..087A): main, iinit, binit.  cinit (3D04) is behind pipe.c in the kernel,
 * see ureg.c.
 *
 * Origin:   complete
 * Source:   UNIX V7 usr/sys/sys/main.c (main, iinit) and usr/sys/dev/bio.c (binit, kept here by the kernel's module order;
 *           V7 has "char buffers[NBUF][BSIZE+BSLOP]" before binit in main.c).  System III PDP-11 uts/os/main.c differs
 *           (var.h, sysinfo, user area set-up) and is not used.
 * Evidence: measured with tools/herkunft/herkunft.py (level abs): file 79% V7 / 44% System III PDP-11 (before the
 *           restoration); main 83%, iinit 75%, binit 93% against V7 (System III 74%, 40%, 26%).
 * Roundtrip: cc -O in the guest, per function against mutos_1216; see doc/herkunft/main.md.
 * Deviations: Z8001 start-up (proc[0] has no core image: p_addr 0, p_size 0; kstub() instead of clkstart()); icode/szicode
 *           placement; binit clears b_error and uses a devtab pointer; see doc/herkunft/main.md.
 *           mutos-plus: with -DPLUSCFG iinit panics when the root file system reaches into the swap area (plan 54b).
 *
 * Data: proc[0] = A11C, rootdir = 8DC6, szicode = 8B4C, icode = 8B32 (the string "/etc/init" starts at 8B42), rootdev 887C,
 * text 88C6 "iinit", buffers: buf = 8E9A (24 bytes each), data buffers buffers = A628 (512 bytes each), bfreelist = A518,
 * mount[0] = A07E (m_dev, m_bufp), time = 8DCC. */
#include "param.h"
#include "systm.h"
#include "dir.h"
#include "user.h"
#include "filsys.h"
#include "mount.h"
#include "map.h"
#include "proc.h"
#include "inode.h"
#include "text.h"
#include "file.h"
#include "conf.h"
#include "buf.h"

#define btoc(x)		((unsigned)((x)+255)>>8)	/* MUTOS: 256-byte click (V7: 64 bytes); not in param.h */
#define USIZE		4	/* MUTOS: 4 clicks (1 KB) user area; not in param.h */
#define RO		2	/* MUTOS: estabur protection argument, the kernel passes 2 */

extern char icode[];
extern int szicode;
extern struct inode *rootdir;
extern char buffers[NBUF][512];	/* MUTOS: defined in the data module; V7: char buffers[NBUF][BSIZE+BSLOP] */
#ifdef EM1024
extern char etext[];	/* UCLICK0 */
#endif

/*
 * Initialization code.
 * Called from cold start routine as
 * soon as a stack and segmentation
 * have been established.
 * Functions:
 *	clear and free user core
 *	turn on clock
 *	hand craft 0th process
 *	call all initialization routines
 *	fork - process 0 to schedule
 *	     - process 1 execute bootstrap
 *
 * loop at low address in user mode -- /etc/init
 *	cannot be executed.
 */
/* KERNEL 0674 */
main()
{

#ifdef MAPPROBE
	mapinit();	/* plan 61 T3 probe (kernel/probe/mapinit.s): before anything uses the old text area */
#endif
#ifdef MAPBAD
	mapinit();	/* control of the probe: the same with one wrong entry */
#endif
#ifdef EM1024
	mapinit();	/* plan 61: kernel text from block 1, before anything uses the old text area */
#endif
	startup();
	/*
	 * set up system process
	 */

#ifdef EM1024
	proc[0].p_addr = UCLICK0;	/* plan 68 M2: its u page (mapinit.s), no data and no stack piece */
	u.u_stkb = 256;
#else
	proc[0].p_addr = 0;	/* MUTOS: V7 ka6->r[0] */
#endif
	proc[0].p_size = 0;	/* MUTOS: V7 USIZE */
	proc[0].p_stat = SRUN;
	proc[0].p_flag |= SLOAD|SSYS;
	proc[0].p_nice = NZERO;
	u.u_procp = &proc[0];
	u.u_cmask = CMASK;

	/*
	 * Initialize devices and
	 * set up 'known' i-nodes
	 */

#ifndef PLUSCFG
	kstub();	/* MUTOS: V7 clkstart(); the Z8001 clock is started elsewhere (empty stub; left out with -DPLUSCFG, plan 62 O2) */
#endif
	spl0();	/* MUTOS: not in V7 (purpose assumed: enable interrupts after the clock is started) */
	cinit();
	binit();
	iinit();
	rootdir = iget(rootdev, (ino_t)ROOTINO);
	rootdir->i_flag &= ~ILOCK;
	u.u_cdir = iget(rootdev, (ino_t)ROOTINO);
	u.u_cdir->i_flag &= ~ILOCK;
	u.u_rdir = NULL;

	/*
	 * make init process
	 * enter scheduling loop
	 * with system process
	 */

	if(newproc()) {
#ifndef PLUSCFG
		expand(USIZE + (int)btoc(szicode));	/* empty stub, left out with -DPLUSCFG (plan 62 O2) */
#endif
		estabur((unsigned)0, btoc(szicode), (unsigned)0, 0, RO);
#ifdef EM1024
		expand(PGUP(btoc(szicode)), 0);		/* plan 68 M2: init runs in one data page, without stack */
		u.u_dsize = btoc(szicode);
#endif
		copyout((caddr_t)icode, (caddr_t)0, szicode);
		/*
		 * Return goes to loc. 0 of user init
		 * code just copied out.
		 */
		return;
	}
	sched();
}

/*
 * mutos-plus (plan 50 R3): real time clock RTC 72421, via mutos_io (class 3 unit 1).  Used only with mc_res bit 0 of the
 * table of M8KBOOT.  No time zone conversion.  Digits, one per byte: S1 S10 MI1 MI10 H1 H10 D1 D10 MO1 MO10 Y1 Y10
 * (to set also the weekday, 0 = Sunday).  Years 70..99 = 19yy, 00..37 = 20yy, others invalid.
 */
#ifdef PLUSCFG
#include "m8kc.h"
#include "mbx.h"

/* RTC CONVERSION BEGIN (tests/test_plus_rtc.py compiles this block on the host) */
static char rtcmon[12] = { 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 };
static char rtclim[6] = { 59, 59, 23, 31, 12, 99 };

/* days of month m (1..12) of year 1900+y; in 1970..2037 every 4th year is a leap year (2000 included) */
rtcdays(m, y)
{
	if (m == 2 && (y & 3) == 0)
		return (29);
	return (rtcmon[m - 1]);
}

/* 12 digits -> seconds since 1970; -1 = not a valid date */
long
rtcsecs(d)
register char *d;
{
	int v[6], days;
	register int i, y;

	for (i = 0; i < 6; i++, d += 2) {
		v[i] = d[1] * 10 + d[0];
		if (d[0] > 9 || d[1] > 9 || v[i] > rtclim[i])
			return (-1L);
	}
	y = v[5];			/* years since 1900: 70..137 */
	if (y <= 37)
		y += 100;
	if (y < 70 || v[4] < 1 || v[3] < 1 || v[3] > rtcdays(v[4], y))
		return (-1L);
	days = (y - 70) * 365 + (y - 69) / 4 + v[3] - 1;	/* 25000 at most */
	for (i = 1; i < v[4]; i++)
		days += rtcdays(i, y);
	return (((days * 24L + v[2]) * 60 + v[1]) * 60 + v[0]);
}

/* seconds since 1970 (not negative) -> 12 digits and the weekday, 13 bytes */
rtcdigs(t, d)
long t;
register char *d;
{
	int v[6], days;
	register int i, y;

	for (i = 0; i < 2; i++) {
		v[i] = t % 60;
		t /= 60;
	}
	v[2] = t % 24;
	days = t / 24;
	d[12] = (days + 4) % 7;		/* 1970-01-01 was a Thursday */
	for (y = 70; days >= (i = (y & 3) ? 365 : 366); y++)
		days -= i;
	for (i = 1; days >= rtcdays(i, y); i++)
		days -= rtcdays(i, y);
	v[3] = days + 1;
	v[4] = i;
	v[5] = y % 100;
	for (i = 0; i < 6; i++) {
		*d++ = v[i] % 10;
		*d++ = v[i] / 10;
	}
}
/* RTC CONVERSION END */

/* polls of the status byte until the clock is given up (seconds; mutos_io may be busy with a disk).  plan 70 P1: doubled, the
 * loop runs twice as fast on a U8001 with 8 MHz */
#define RTCWAIT	1200000L

extern struct rkmbx rtcmbx;		/* bss.s */
extern char rtcbuf[14];			/* bss.s */
extern int rtcoff;			/* bss.s: a request got no answer, its mailbox stays busy */

rtcuse()
{
	register struct m8kc *p;

	p = M8KC;
	return (rtcoff == 0 && p->mc_mag[0] == 'M' && p->mc_mag[1] == '8' && p->mc_mag[2] == 'K' && p->mc_mag[3] == 'C'
	    && p->mc_ver == 1 && (p->mc_res & 1));
}

/*
 * One request without interrupt (bit 7 of mb_dir), polled: dir 0x80 read, 0x81 set; cnt digits in rtcbuf.
 * Sent through mapalloc() like the other mailboxes (slot of the floppy driver).  -> 1 done, 0 failed.
 * A request without an answer is not repeated (mutos_io halts on a second request to a busy unit).
 */
rtcreq(dir, cnt)
{
	register struct rkmbx *mp;
	long n;

	mp = &rtcmbx;
	mp->mb_cmd = 6;			/* class 3 */
	mp->mb_unit = 1;
	mp->mb_dir = dir;
	mp->mb_stat = 0;
	mp->mb_seg = 0;
	mp->mb_addr = rtcbuf;
	mp->mb_cnt = cnt;
	mapalloc(mp, 6);
	for (n = RTCWAIT; mp->mb_stat == 0; )
		if (--n == 0L) {
			rtcoff = 1;
			return (0);
		}
	return (mp->mb_stat == 1);
}

/* called by iinit() after the time of the super block has been taken: the clock wins when it holds a valid date */
rtcboot()
{
	long t, rtcsecs();

	if (!rtcuse())
		return;
	if (rtcreq(0x80, 12) && (t = rtcsecs(rtcbuf)) >= 0L)
		time = t;
	else
		printf("rtc: not read\n");
}
/* for stime() (sys4.c); not a time before 1970 */
rtcstime(t)
long t;
{
	if (t >= 0L && rtcuse()) {
		rtcdigs(t, rtcbuf);
		rtcreq(0x81, 13);
	}
}
#endif

/*
 * iinit is called once (from main)
 * very early in initialization.
 * It reads the root's super block
 * and initializes the current date
 * from the last modified date.
 *
 * panic: iinit -- cannot read the super
 * block. Usually because of an IO error.
 */
/* KERNEL 0746 */
iinit()
{
	register struct buf *cp, *bp;
	register struct filsys *fp;

	(*bdevsw[major(rootdev)].d_open)(rootdev, 1);
	bp = bread(rootdev, (daddr_t)SUPERB);	/* MUTOS: cast, SUPERB is an int here (see param.h) */
	cp = geteblk();
	if(u.u_error)
		panic("iinit");
	bcopy(bp->b_un.b_addr, cp->b_un.b_addr, sizeof(struct filsys));
	brelse(bp);
#ifdef PLUSCFG
	/*
	 * mutos-plus (plan 54b 6): swap lies on the root disk behind the file system; refuse a root that reaches into it.
	 * startup() has done swplo-- already and swap map addresses start at 1: the first swap block is swplo + 1.
	 * Before mount[0] is set, so that the update() of panic() writes nothing.
	 */
	if(swapdev == rootdev && cp->b_un.b_filsys->s_fsize > swplo + 1)
		panic("root fs reaches into swap");
#endif
	mount[0].m_bufp = cp;
	mount[0].m_dev = rootdev;
	fp = cp->b_un.b_filsys;
	fp->s_flock = 0;
	fp->s_ilock = 0;
	fp->s_ronly = 0;
	time = fp->s_time;
#ifdef PLUSCFG
	rtcboot();	/* mutos-plus (plan 50 R3, above): the real time clock, when configured */
#endif
}

/*
 * Initialize the buffer I/O system by freeing
 * all buffers and setting all device buffer lists to empty.
 */
/* KERNEL 07D2 */
binit()
{
	register struct buf *bp;
	register struct devtab *dp;	/* MUTOS: devtab pointer (V7: struct buf *) */
	register int i;
	struct bdevsw *bdp;

	bfreelist.b_forw = bfreelist.b_back =
	    bfreelist.av_forw = bfreelist.av_back = &bfreelist;
	for (i=0; i<NBUF; i++) {
		bp = &buf[i];
		bp->b_dev = NODEV;
		bp->b_un.b_addr = buffers[i];
		bp->b_xmem = 0;	/* MUTOS: not in V7 (kernel: clears the byte at +14) */
		bp->b_back = &bfreelist;
		bp->b_forw = bfreelist.b_forw;
		bfreelist.b_forw->b_back = bp;
		bfreelist.b_forw = bp;
		bp->b_flags = B_BUSY;
		brelse(bp);
	}
	for (bdp = bdevsw; bdp->d_open; bdp++) {
		dp = bdp->d_tab;
		if(dp) {
			dp->b_forw = (struct buf *)dp;
			dp->b_back = (struct buf *)dp;
		}
		nblkdev++;
	}
}
