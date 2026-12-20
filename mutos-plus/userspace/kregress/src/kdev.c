/* kdev.c -- Plan 60 R3, group DEV (stage 1 part): character devices through the file system calls.
 *
 * One output line per check:  "name: ok"  |  "name: rc=-1 errno=N"  |  "name: FAIL got=X want=Y".
 * Run as /mnt/kdev.  Not here (stage 2, plan 60 section 3): raw reads of /dev/rrkN and /dev/rkN against file contents.
 * Sections: 1 /dev/null  2 /dev/tty and the terminal parameters (ioctl, stty)  3 /dev/mem and /dev/kmem (read only, only
 * addresses that are known to be harmless)  4 /dev/lp  5 device nodes (type, major/minor, access for an ordinary user).
 * Parameter: a string of section digits (/mnt/kdev 25) runs only those sections (debugging aid).
 * Numbers that depend on the machine state go to stderr (the infofile).
 */
#include <stdio.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <sgtty.h>

#define EPERM	1
#define ENOENT	2
#define EIO	5
#define ENXIO	6
#define EBADF	9
#define EACCES	13
#define ENODEV	19
#define ENOTTY	25

extern int errno;
long lseek();
char *sel;
char buf[2048], buf2[2048];

want(k)
int k;
{
	return sel == 0 || index(sel, '0' + k) != 0;
}

ok(n)
char *n;
{
	printf("%s: ok\n", n);
	fflush(stdout);
}

chk(n, got, want)
char *n;
int got, want;
{
	if (got == want)
		ok(n);
	else {
		printf("%s: FAIL got=%d want=%d\n", n, got, want);
		fflush(stdout);
	}
}

/* rc must be -1 and errno must be want (errno is read first) */
chkerr(n, rc, want)
char *n;
int rc, want;
{
	int e;

	e = errno;
	if (rc == -1 && e == want)
		ok(n);
	else {
		printf("%s: FAIL rc=%d errno=%d want errno=%d\n", n, rc, e, want);
		fflush(stdout);
	}
}

chkok(n, rc)
char *n;
int rc;
{
	int e;

	e = errno;
	if (rc != -1)
		ok(n);
	else {
		printf("%s: rc=-1 errno=%d\n", n, e);
		fflush(stdout);
	}
}

reap(pid)
int pid;
{
	int st, w;

	for (;;) {
		w = wait(&st);
		if (w == pid)
			return st;
		if (w == -1)
			return -1;
	}
}

/* as uid 1000 and group gid: open(name, mode); 0 = worked, else errno (child exit status) */
useropen(name, mode, gid)
char *name;
int mode, gid;
{
	int pid, st, fd;

	pid = fork();
	if (pid == 0) {
		if (setgid(gid) < 0 || setuid(1000) < 0)
			exit(200);
		fd = open(name, mode);
		exit(fd < 0 ? errno : 0);
	}
	st = reap(pid);
	if (st == -1)
		return -1;
	return (st >> 8) & 0377;
}

/* read n bytes at kernel space address a through the device; returns the count */
kread(dev, a, b, n)
char *dev, *b;
long a;
int n;
{
	int fd, rc;

	fd = open(dev, 0);
	if (fd < 0)
		return -1;
	lseek(fd, a, 0);
	rc = read(fd, b, n);
	close(fd);
	return rc;
}

mcmp(a, b, n)
char *a, *b;
int n;
{
	while (n-- > 0)
		if (*a++ != *b++)
			return 1;
	return 0;
}

main(argc, argv)
int argc;
char **argv;
{
	struct stat st, st2;
	struct sgttyb sg, sg0, sg1;
	struct tchars tc;
	int fd, fd2, i, rc, n, k;
	long l;

	sel = argc > 1 ? argv[1] : 0;

	if (want(1)) {
	/* 1: /dev/null swallows every write completely and is at end of file for every read. */
	fd = open("/dev/null", 2);
	chkok("null_open", fd);
	chk("null_write", write(fd, buf, 1000), 1000);
	chk("null_write_big", write(fd, buf, 2048), 2048);
	chk("null_write_zero", write(fd, buf, 0), 0);
	chk("null_read_eof", read(fd, buf, 100), 0);
	chk("null_read_eof2", read(fd, buf, 100), 0);
	chk("null_seek", lseek(fd, 12345L, 0) == 12345L, 1);	/* a character device keeps no offset, but lseek is accepted */
	n = 0;
	for (i = 0; i < 40; i++)
		n += write(fd, buf, 2048) == 2048;
	chk("null_write_many", n, 40);
	close(fd);
	/* as standard input: the program sees an empty file */
	fd2 = dup(0);
	close(0);
	fd = open("/dev/null", 0);
	chk("null_as_stdin_fd", fd, 0);
	chk("null_as_stdin_read", read(0, buf, 10), 0);
	close(0);
	chk("null_stdin_back", dup(fd2), 0);		/* the terminal is stdin again */
	close(fd2);
	/* mode 0664 root group 1 (root disk): users of group 1 may read and write, other users only read (!) */
	chk("null_group_rw", useropen("/dev/null", 2, 1), 0);
	chk("null_other_read", useropen("/dev/null", 0, 77), 0);
	chk("null_other_write", useropen("/dev/null", 1, 77), EACCES);
	/* ioctl on a character device that is not a terminal */
	fd = open("/dev/null", 2);
	rc = ioctl(fd, TIOCGETP, &sg);
	chkerr("null_ioctl", rc, ENODEV);
	close(fd);
	stat("/dev/null", &st);
	chk("null_type", st.st_mode & S_IFMT, S_IFCHR);
	chk("null_rdev", st.st_rdev, 0x0202);	/* cdevsw[2] = mm, minor 2 */
	}

	if (want(2)) {
	/* 2: the controlling terminal.  stdin is the console the shell runs on; /dev/tty is the same terminal by another name.
	   The mode bits of the line are read, changed (erase, kill, page length, width), read back and put back. */
	fd = open("/dev/tty", 2);
	chkok("tty_open", fd);
	chk("tty_write_zero", write(fd, buf, 0), 0);
	chk("tty_isatty", isatty(fd), 1);
	chk("tty_stdin_isatty", isatty(0), 1);
	chk("tty_stdout_not_tty", isatty(1), 0);	/* the harness redirects stdout to a file */
	stat("/dev/tty", &st);
	chk("tty_type", st.st_mode & S_IFMT, S_IFCHR);
	chk("tty_group_rw", useropen("/dev/tty", 2, 1), 0);
	/* terminal parameters */
	chk("tty_geta", ioctl(fd, TIOCGETA, &sg0), 0);		/* all of sgttyb (12 bytes) */
	chk("tty_getp", ioctl(fd, TIOCGETP, &sg1) == 0 && mcmp(&sg0, &sg1, 6) == 0, 1);	/* TIOCGETP gives the first 6 bytes of it */
	fprintf(stderr, "sgttyb: ispeed %d ospeed %d erase %d kill %d flags %o width %d length %d\n", sg0.sg_ispeed, sg0.sg_ospeed,
	    sg0.sg_erase & 0377, sg0.sg_kill & 0377, sg0.sg_flags, sg0.sg_width & 0377, sg0.sg_length & 0377);
	chk("tty_speeds_equal", sg0.sg_ispeed == sg0.sg_ospeed, 1);
	chk("tty_erase_kill_set", sg0.sg_erase != 0 && sg0.sg_kill != 0 && sg0.sg_erase != sg0.sg_kill, 1);
	chk("tty_flags_echo_crmod", (sg0.sg_flags & (ECHO | CRMOD)) == (ECHO | CRMOD), 1);
	chk("tty_flags_not_raw", sg0.sg_flags & (RAW | CBREAK), 0);
	/* the same terminal through fd 0 gives the same parameters (when stdin is that terminal) */
	chk("tty_getp_stdin", ioctl(0, TIOCGETP, &sg1) == 0 && mcmp(&sg0, &sg1, 6) == 0, 1);	/* TIOCGETP fills the first 6 bytes only */
	/* special characters (the end of file character ^Z is what the harness uses, kernel/h/tty.h) */
	chk("tty_getc", ioctl(fd, TIOCGETC, &tc), 0);
	chk("tty_intr_quit", tc.t_intrc == 03 && tc.t_quitc == 034, 1);
	chk("tty_start_stop", tc.t_startc == 021 && tc.t_stopc == 023, 1);
	chk("tty_eof_brk", tc.t_eofc == 032 && (tc.t_brkc & 0377) == 0377, 1);
	/* TIOCSETN / TIOCSETP carry the first six bytes only (speeds, erase, kill, flags); TIOCGETA / TIOCSETA the whole sgttyb (delays,
	   width, length).  Change with SETN (no flush of the input queue), read back, restore.  The page length is left alone: a
	   length other than 0 makes the line wait for a key at the end of each page (XPAGE). */
	sg = sg0;
	sg.sg_erase = '#';
	sg.sg_kill = '@';
	chk("tty_setn", ioctl(fd, TIOCSETN, &sg), 0);
	rc = ioctl(fd, TIOCGETP, &sg1);
	chk("tty_setn_back", rc == 0 && sg1.sg_erase == '#' && sg1.sg_kill == '@', 1);
	chk("tty_setn_rest_same", sg1.sg_ispeed == sg0.sg_ispeed && sg1.sg_ospeed == sg0.sg_ospeed && sg1.sg_flags == sg0.sg_flags, 1);
	rc = ioctl(fd, TIOCGETA, &sg1);
	chk("tty_seta_unchanged", rc == 0 && sg1.sg_width == sg0.sg_width && sg1.sg_length == sg0.sg_length, 1);
	chk("tty_restore", ioctl(fd, TIOCSETN, &sg0), 0);
	chk("tty_restored", ioctl(fd, TIOCGETP, &sg1) == 0 && sg1.sg_erase == sg0.sg_erase && sg1.sg_kill == sg0.sg_kill, 1);
	/* the whole structure: width 80 (wrap column), read back, restore */
	sg = sg0;
	sg.sg_width = 80;
	chk("tty_seta", ioctl(fd, TIOCSETA, &sg), 0);
	rc = ioctl(fd, TIOCGETA, &sg1);
	chk("tty_seta_back", rc == 0 && sg1.sg_width == 80 && sg1.sg_length == sg0.sg_length && sg1.sg_erase == sg0.sg_erase, 1);
	chk("tty_seta_restore", ioctl(fd, TIOCSETA, &sg0), 0);
	chk("tty_seta_restored", ioctl(fd, TIOCGETA, &sg1) == 0 && mcmp(&sg0, &sg1, sizeof sg0) == 0, 1);
	/* ioctl on a regular file: ENOTTY */
	fd2 = open("/etc/passwd", 0);
	rc = ioctl(fd2, TIOCGETP, &sg);
	chkerr("file_ioctl", rc, ENOTTY);
	chk("file_not_tty", isatty(fd2), 0);
	close(fd2);
	rc = ioctl(99, TIOCGETP, &sg);
	chkerr("ioctl_ebadf", rc, EBADF);
	close(fd);
	}

	if (want(3)) {
	/* 3: /dev/kmem (minor 1) reads kernel segment 0 byte for byte, /dev/mem (minor 0) the segment given by bits 16..23 of the
	   offset (here 0, the same memory).  Only memory that is known and stable is read: the table M8KBOOT leaves at EB80
	   (24 bytes, "M8KC"), and a block from the free range D586..EC00 (the count is checked, the content is not). */
	n = kread("/dev/kmem", 0xEB80L, buf, 24);
	chk("kmem_read_count", n, 24);
	chk("kmem_table_magic", mcmp(buf, "M8KC", 4), 0);
	n = kread("/dev/mem", 0xEB80L, buf2, 24);
	chk("mem_read_count", n, 24);
	chk("mem_equals_kmem", mcmp(buf, buf2, 24), 0);
	n = kread("/dev/kmem", 0xEB80L, buf2, 24);
	chk("kmem_stable", mcmp(buf, buf2, 24), 0);
	chk("kmem_big_read", kread("/dev/kmem", 0xD600L, buf2, 2048), 2048);
	/* reading in pieces gives the same bytes as in one piece */
	fd = open("/dev/kmem", 0);
	lseek(fd, 0xEB80L, 0);
	n = read(fd, buf2, 5);
	n += read(fd, buf2 + 5, 19);
	close(fd);
	chk("kmem_pieces", n == 24 && mcmp(buf, buf2, 24) == 0, 1);
	/* the kernel text starts with the vector table: not all zero (the first 256 bytes) */
	n = kread("/dev/kmem", 0L, buf2, 256);
	k = 0;
	for (i = 0; i < 256; i++)
		k += buf2[i] != 0;
	chk("kmem_text_not_zero", n == 256 && k > 0, 1);
	/* the nodes are mode 0664 (readable for everybody, writable for root and group 1): an ordinary user may read, not write */
	chk("kmem_other_read", useropen("/dev/kmem", 0, 77), 0);	/* mode 0664 root group 1: everybody may read (ps and pstat run as a user) */
	chk("kmem_other_write", useropen("/dev/kmem", 1, 77), EACCES);	/* ... and only root and group 1 may write kernel memory */
	stat("/dev/mem", &st);
	fprintf(stderr, "mem mode %o uid %d gid %d\n", st.st_mode, st.st_uid, st.st_gid);
	chk("mem_other_read", useropen("/dev/mem", 0, 77), 0);
	chk("mem_other_write", useropen("/dev/mem", 1, 77), EACCES);
	/* /dev/mem minor 2 is /dev/null, see 1 */
	stat("/dev/kmem", &st);
	fprintf(stderr, "kmem mode %o uid %d gid %d\n", st.st_mode, st.st_uid, st.st_gid);
	chk("kmem_rdev", st.st_rdev, 0x0201);
	stat("/dev/mem", &st);
	chk("mem_rdev", st.st_rdev, 0x0200);
	}

	if (want(4)) {
	/* 4: /dev/lp: output to the printer.  The line printer driver is exclusive (a second open fails with EIO while the first is
	   open), takes all bytes, and sends a form feed at close.  The work tests (b11) already print through it. */
	fd = open("/dev/lp", 1);
	chkok("lp_open", fd);
	fd2 = open("/dev/lp", 1);
	chkerr("lp_open_twice", fd2, EIO);
	chk("lp_write", write(fd, "kdev lp\n", 8), 8);
	chk("lp_close", close(fd), 0);
	stat("/dev/lp", &st);
	chk("lp_type", st.st_mode & S_IFMT, S_IFCHR);
	/* the printer is a write only device: no read routine (nodev) */
	fd = open("/dev/lp", 2);
	rc = read(fd, buf, 10);
	chkerr("lp_read", rc, ENODEV);
	close(fd);
	/* free again after the close */
	fd = open("/dev/lp", 1);
	chkok("lp_reopen", fd);
	close(fd);
	}

	if (want(5)) {
	/* 5: the device nodes of the root disk: type and device number (cdevsw / bdevsw of conf.c) */
	nodes();
	}

	printf("end: ok\n");
	fflush(stdout);
	exit(0);
}

/* name, type (S_IFCHR / S_IFBLK), rdev, permission bits (root disk: 0664 root group 1; console and tty1 0622) */
struct node {
	char *n_name;
	int n_type;
	int n_rdev;
	int n_mode;
};

struct node tab[] = {
	{ "/dev/console", S_IFCHR, 0x0000, 0622 },
	{ "/dev/tty1", S_IFCHR, 0x0001, 0622 },
	{ "/dev/tty", S_IFCHR, 0x0100, 0664 },
	{ "/dev/mem", S_IFCHR, 0x0200, 0664 },
	{ "/dev/kmem", S_IFCHR, 0x0201, 0664 },
	{ "/dev/null", S_IFCHR, 0x0202, 0664 },
	{ "/dev/lp", S_IFCHR, 0x0500, 0664 },
	{ "/dev/lp0", S_IFCHR, 0x0500, 0664 },
	{ "/dev/rlp", S_IFCHR, 0x0504, 0664 },
	{ "/dev/rlp0", S_IFCHR, 0x0504, 0664 },
	{ "/dev/rk0", S_IFBLK, 0x0400, 0664 },
	{ "/dev/rk1", S_IFBLK, 0x0401, 0664 },
	{ "/dev/rk2", S_IFBLK, 0x0402, 0664 },
	{ "/dev/rk3", S_IFBLK, 0x0403, 0664 },
	{ "/dev/rrk0", S_IFCHR, 0x0D00, 0664 },
	{ "/dev/rrk1", S_IFCHR, 0x0D01, 0664 },
	{ "/dev/rrk2", S_IFCHR, 0x0D02, 0664 },
	{ "/dev/rrk3", S_IFCHR, 0x0D03, 0664 },
	{ 0, 0, 0, 0 }
};

nodes()
{
	struct stat st;
	struct node *p;
	char n[40];
	int i, rc;

	for (p = tab; p->n_name; p++) {
		rc = stat(p->n_name, &st);
		/* the check name is made from the node name: "dev_rk2" */
		sprintf(n, "dev_%s", p->n_name + 5);
		if (rc != 0) {
			printf("%s: rc=-1 errno=%d\n", n, errno);
		} else if ((st.st_mode & S_IFMT) != p->n_type || st.st_rdev != p->n_rdev || (st.st_mode & 0777) != p->n_mode) {
			printf("%s: FAIL type=%o rdev=%04x mode=%o want type=%o rdev=%04x mode=%o\n", n, st.st_mode & S_IFMT, st.st_rdev,
			    st.st_mode & 0777, p->n_type, p->n_rdev, p->n_mode);
		} else
			printf("%s: ok\n", n);
		fflush(stdout);
	}
}
