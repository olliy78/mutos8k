#
/*
 *	UNIX shell
 *
 *	S. R. Bourne
 *	Bell Telephone Laboratories
 *
 */

#include	"defs.h"

setbrk(incr)
{
	REG BYTPTR	a=sbrk(incr);
	IF a==(BYTPTR)-1	/* mutos-plus: refused (plan 53 B2a step 3); brkend stays right */
	THEN	return(-1);
	FI
	brkend=a+incr;
	return(a);
}
