#
/*
 *	UNIX shell
 *
 *	S. R. Bourne
 *	Bell Telephone Laboratories
 *
 */

#include	"defs.h"

/* mutos-plus: V7 sh writes beyond the break and lets the memory fault extend it.  This machine has no fault:
 * the write succeeds, but the kernel clears every 256-byte click it adds to the break later.  So the break grows by
 * at most one click at a time, and what already stands from the break to the end of the new click is saved and put back.
 */
#define CLICK	256

LOCAL INT	brksav[CLICK];	/* up to two clicks: the break is not on a click boundary */

setbrk(incr)
{
	REG BYTPTR	a;
	REG INT		n, i;
	INT		len;

	/* shrinking, or the first call (nothing is written beyond `end' yet) */
	IF incr<=0 ORF brkend==0
	THEN	a=sbrk(incr);
		IF a==(BYTPTR)-1	/* mutos-plus: refused (plan 53 B2a step 3); brkend stays right */
		THEN	return(-1);
		FI
		brkend=a+incr;
		return(0);
	FI
	WHILE incr>0
	DO	n=(incr>CLICK ? CLICK : incr);
		/* words from the break to the end of the last click of the new break */
		len=((((int)brkend+n+CLICK-1)&~(CLICK-1))-(int)brkend)>>1;
		len &= 0377;
		i=len;
		WHILE --i>=0 DO brksav[i]=((INT *)brkend)[i] OD
		a=sbrk(n);
		IF a==(BYTPTR)-1
		THEN	return(-1);
		FI
		i=len;
		WHILE --i>=0 DO ((INT *)brkend)[i]=brksav[i] OD
		brkend=a+n;
		incr -= n;
	OD
	return(0);
}
