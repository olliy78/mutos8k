/*
 * rawline -- an 8 bit transparent line for the packet protocol (mutos-plus).
 *
 * In MUTOS the raw mode alone is not transparent: ttyoutput() still maps newline to
 * CR NL (CRMOD), expands tabs (XTABS) and folds lines after sg_width characters, so the
 * width and the page length are set to 0 with TIOCSETA (seriell.md 2.6).
 * speed >= 0 also sets the speed fields.  Returns the result of ioctl().
 */
#include <sgtty.h>

rawline(fd, speed)
int fd, speed;
{
	struct sgttyb b;

	if (ioctl(fd, TIOCGETA, &b) < 0)
		return(-1);
	b.sg_flags |= ANYP | RAW;
	b.sg_flags &= ~(ECHO | CRMOD | XTABS | LCASE | TANDEM | CBREAK | INDCTL);
	b.sg_nldly = b.sg_crdly = b.sg_htdly = b.sg_vtdly = 0;
	b.sg_width = 0;
	b.sg_length = 0;
	if (speed >= 0)
		b.sg_ispeed = b.sg_ospeed = speed;
	return(ioctl(fd, TIOCSETA, &b));
}
