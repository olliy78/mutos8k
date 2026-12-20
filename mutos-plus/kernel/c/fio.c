/* fio.c -- file descriptor and file access helpers (kernel mutos_1216, 2AD4..2DEF): getf, closef, openi, access, owner,
 * suser, ufalloc, falloc.
 *
 * Origin:   complete
 * Source:   UNIX V7 usr/sys/sys/fio.c (all 8 functions).  System III PDP-11 uts/os/fio.c differs (IFIFO, closep, FIFOs);
 *           only access, owner and (partly) ufalloc/falloc agree.
 * Evidence: measured with tools/herkunft/herkunft.py (level abs): file 90% V7 / 65% System III PDP-11 (before the
 *           restoration).  closef uses the V7 multiplexor logic (IFMPC/IFMPB, FMP, struct chan * in f_un), which System III
 *           no longer has; "no file\n" is V7.
 * Roundtrip: cc -O in the guest, per function against mutos_1216; see doc/herkunft/fio.md.
 * Deviations: suser without the accounting flag (no acct), see doc/herkunft/fio.md.
 *
 * Data: file[] = 9EEE..A07E (50 entries of 8 bytes), u_ofile = FC62, text 8ADA "no file\n", nchrdev 8DD2, nblkdev 8DD0,
 * cdevsw 8796 (14 bytes per entry: d_open +0, d_close +2), bdevsw 8766 (8 bytes: d_open +0, d_close +2). */
#include "param.h"
#include "systm.h"
#include "dir.h"
#include "user.h"
#include "inode.h"
#include "file.h"
#include "conf.h"
#include "filsys.h"

/*
 * Convert a user supplied
 * file descriptor into a pointer
 * to a file structure.
 * Only task is to check range
 * of the descriptor.
 */
/* KERNEL 2AD4 */
struct file *
getf(f)
register int f;
{
	register struct file *fp;

	if(0 <= f && f < NOFILE) {
		fp = u.u_ofile[f];
		if(fp != NULL)
			return(fp);
	}
	u.u_error = EBADF;
	return(NULL);
}

/*
 * Internal form of close.
 * Decrement reference count on
 * file structure.
 * Also make sure the pipe protocol
 * does not constipate.
 *
 * Decrement reference count on the inode following
 * removal to the referencing file structure.
 * Call device handler on last close.
 */
/* KERNEL 2B06 */
closef(fp)
register struct file *fp;
{
	register struct inode *ip;
	int flag, mode;
	dev_t dev;
	register int (*cfunc)();
	struct chan *cp;

	if(fp == NULL)
		return;
	if (fp->f_count > 1) {
		fp->f_count--;
		return;
	}
	ip = fp->f_inode;
	flag = fp->f_flag;
	cp = fp->f_un.f_chan;
	dev = (dev_t)ip->i_un.i_rdev;
	mode = ip->i_mode;

	plock(ip);
	fp->f_count = 0;
	if(flag & FPIPE) {
		ip->i_mode &= ~(IREAD|IWRITE);
		wakeup((caddr_t)ip+1);
		wakeup((caddr_t)ip+2);
	}
	iput(ip);

	switch(mode&IFMT) {

	case IFCHR:
	case IFMPC:
		cfunc = cdevsw[major(dev)].d_close;
		break;

	case IFBLK:
	case IFMPB:
		cfunc = bdevsw[major(dev)].d_close;
		break;
	default:
		return;
	}

	if ((flag & FMP) == 0)
		for(fp=file; fp < &file[NFILE]; fp++)
			if (fp->f_count && fp->f_inode==ip)
				return;
	(*cfunc)(dev, flag, cp);
}

/*
 * openi called to allow handler
 * of special files to initialize and
 * validate before actual IO.
 */
/* KERNEL 2C0C */
openi(ip, rw)
register struct inode *ip;
{
	dev_t dev;
	register unsigned int maj;

	dev = (dev_t)ip->i_un.i_rdev;
	maj = major(dev);
	switch(ip->i_mode&IFMT) {

	case IFCHR:
	case IFMPC:
		if(maj >= nchrdev)
			goto bad;
		(*cdevsw[maj].d_open)(dev, rw);
		break;

	case IFBLK:
	case IFMPB:
		if(maj >= nblkdev)
			goto bad;
		(*bdevsw[maj].d_open)(dev, rw);
	}
	return;

bad:
	u.u_error = ENXIO;
}

/*
 * Check mode permission on inode pointer.
 * Mode is READ, WRITE or EXEC.
 * In the case of WRITE, the
 * read-only status of the file
 * system is checked.
 * Also in WRITE, prototype text
 * segments cannot be written.
 * The mode is shifted to select
 * the owner/group/other fields.
 * The super user is granted all
 * permissions.
 */
/* KERNEL 2C8C */
access(ip, mode)
register struct inode *ip;
{
	register m;

	m = mode;
	if(m == IWRITE) {
		if(getfs(ip->i_dev)->s_ronly != 0) {
			u.u_error = EROFS;
			return(1);
		}
/* mutos-plus (plan 62 O2): ITEXT is never set (xalloc is empty), xrele is an empty stub */
#ifndef PLUSCFG
		if (ip->i_flag&ITEXT)		/* try to free text */
			xrele(ip);
		if(ip->i_flag & ITEXT) {
			u.u_error = ETXTBSY;
			return(1);
		}
#endif
	}
	if(u.u_uid == 0)
		return(0);
	if(u.u_uid != ip->i_uid) {
		m >>= 3;
		if(u.u_gid != ip->i_gid)
			m >>= 3;
	}
	if((ip->i_mode&m) != 0)
		return(0);

	u.u_error = EACCES;
	return(1);
}

/*
 * Look up a pathname and test if
 * the resultant inode is owned by the
 * current user.
 * If not, try for super-user.
 * If permission is granted,
 * return inode pointer.
 */
/* KERNEL 2D0A */
struct inode *
owner()
{
	register struct inode *ip;

	ip = namei(uchar, 0);
	if(ip == NULL)
		return(NULL);
	if(u.u_uid == ip->i_uid)
		return(ip);
	if(suser())
		return(ip);
	iput(ip);
	return(NULL);
}

/*
 * Test if the current user is the
 * super user.
 */
/* KERNEL 2D48 */
suser()
{

	if(u.u_uid == 0) {
		/* MUTOS: no accounting, so no u.u_acflag |= ASU (V7) */
		return(1);
	}
	u.u_error = EPERM;
	return(0);
}

/*
 * Allocate a user file descriptor.
 */
/* KERNEL 2D62 */
ufalloc()
{
	register i;

#ifdef KREGV_NF
	for(i=0; i<NOFILE-1; i++)
#else
	for(i=0; i<NOFILE; i++)
#endif
		if(u.u_ofile[i] == NULL) {
			u.u_r.r_val1 = i;
			u.u_pofile[i] = 0;
			return(i);
		}
	u.u_error = EMFILE;
	return(-1);
}

/*
 * Allocate a user file descriptor
 * and a file structure.
 * Initialize the descriptor
 * to point at the file structure.
 *
 * no file -- if there are no available
 * 	file structures.
 */
/* KERNEL 2D9A */
struct file *
falloc()
{
	register struct file *fp;
	register i;

	i = ufalloc();
	if(i < 0)
		return(NULL);
	for(fp = &file[0]; fp < &file[NFILE]; fp++)
		if(fp->f_count == 0) {
			u.u_ofile[i] = fp;
			fp->f_count++;
			fp->f_un.f_offset = 0;
			return(fp);
		}
	printf("no file\n");
	u.u_error = ENFILE;
	return(NULL);
}
