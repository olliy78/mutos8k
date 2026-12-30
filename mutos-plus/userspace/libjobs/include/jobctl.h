/*
 * MUTOS-plus (plan 69): job control of the EM1024 kernel -- process groups, the terminal and wait3().  The ioctl codes
 * are those of kernel/h/tty.h.  Not installed yet (E3b).
 */
#define	TIOCGLTC	(('t'<<8)|116)
#define	TIOCSLTC	(('t'<<8)|117)
#define	TIOCSPGRP	(('t'<<8)|118)
#define	TIOCGPGRP	(('t'<<8)|119)
#define	TIOCLGET	(('t'<<8)|124)
#define	TIOCLSET	(('t'<<8)|125)
#define	TIOCLBIC	(('t'<<8)|126)
#define	TIOCLBIS	(('t'<<8)|127)
#define	LTOSTOP		0100		/* local mode: stop background jobs that write */

/* 4.3BSD; only t_suspc is kept by the kernel (-1 = off, the state at open), the others read as -1 */
struct ltchars {
	char	t_suspc;
	char	t_dsuspc;
	char	t_rprntc;
	char	t_flushc;
	char	t_werasc;
	char	t_lnextc;
};

/* wait3(&status, options): status of a stopped child (signal << 8) | 0177 */
#define	WNOHANG		1
#define	WUNTRACED	2
