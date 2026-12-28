/* plan 72: file system calls of the kernel; runs in an empty directory; the output is the same under m8krun and MUTOS.
   No inode numbers, times or process numbers are printed. */
#include <sys/types.h>
#include <sys/stat.h>

extern int errno;
long lseek();
long time();

#define V(x)	(errno = 0, r = (x), pr(r))

char buf[600];
int r;

pr(v)
{
	printf(" %d", v);
	if (v == -1)
		printf("(e%d)", errno);
}

t(s)
char *s;
{
	printf("\n%s:", s);
}

st(name)
char *name;
{
	struct stat b;

	errno = 0;
	if (stat(name, &b) < 0) {
		printf(" [%s e%d]", name, errno);
		return;
	}
	printf(" [%s %o n%d u%d g%d", name, b.st_mode, b.st_nlink, b.st_uid, b.st_gid);
	if ((b.st_mode & S_IFMT) == S_IFREG)
		printf(" s%ld", b.st_size);
	printf("]");
}

mkdir(d)
char *d;
{
	char n[64];

	if (mknod(d, 040755, 0) < 0)
		return(-1);
	sprintf(n, "%s/.", d);
	link(d, n);
	sprintf(n, "%s/..", d);
	link(".", n);
	return(0);
}

main()
{
	int fd, fd2, i;
	struct stat a, b;
	long tv[2];

	umask(0);
	t("creat");
	V(fd = creat("f", 0644));
	V(write(fd, "hello, world\n", 13));
	V(read(fd, buf, 10));
	V(close(fd));
	V(close(fd));
	V(open("nix", 0));
	V(open("f", 3));
	st("f");
	t("lseek");
	V(fd = open("f", 2));
	printf(" %ld", lseek(fd, 0L, 2));
	printf(" %ld", lseek(fd, -6L, 1));
	V(read(fd, buf, 100));
	buf[5] = 0;
	printf(" %s", buf);
	printf(" %ld", lseek(fd, 1000L, 0));
	V(write(fd, "x", 1));
	st("f");
	V(lseek(fd, 500L, 0) == 500L);
	V(read(fd, buf, 4));
	printf(" %d %d", buf[0], buf[3]);
	errno = 0;
	printf(" %ld", lseek(fd, -2000L, 0));
	V(lseek(17, 0L, 0) == -1L);
	V(dup(fd));
	V(dup2(fd, 9));
	V(write(9, "y", 1));
	V(close(9));
	V(close(4));
	V(dup(19));
	V(close(fd));
	t("fds");
	for (i = 0; (fd = open("f", 0)) >= 0; i++)
		;
	printf(" %d e%d", i, errno);
	for (i = 3; i < 20; i++)
		close(i);
	t("link");
	V(link("f", "g"));
	V(link("f", "g"));
	V(link("nix", "h"));
	st("g");
	V(stat("f", &a));
	V(stat("g", &b));
	printf(" %d", a.st_ino == b.st_ino);
	V(unlink("f"));
	st("g");
	st("f");
	V(unlink("f"));
	t("chmod");
	V(chmod("g", 0400));
	st("g");
	V(chmod("g", 04755));
	st("g");
	V(chmod("g", 0644));
	V(chmod("nix", 0644));
	V(chown("g", 3, 4));
	st("g");
	V(chown("g", 0, 0));
	V(umask(027));
	V(fd = creat("u", 0777));
	close(fd);
	st("u");
	V(umask(0));
	V(access("g", 0));
	V(access("g", 4));
	V(access("g", 1));
	V(access("nix", 0));
	t("dir");
	V(mkdir("d"));
	st("d");
	V(mkdir("d"));
	V(open("d", 1));
	V(open("d", 2));
	V(fd = open("d", 0));
	V(read(fd, buf, 64));
	printf(" %s %s", buf + 2, buf + 18);
	close(fd);
	V(chdir("d"));
	V(fd = creat("in", 0600));
	close(fd);
	st("../g");
	V(chdir(".."));
	st("d/in");
	st("d/.");
	st("d/..");
	V(chdir("g"));
	V(chdir("nix"));
	V(link("d/in", "d/in2"));
	V(unlink("d/in"));
	V(unlink("d/in2"));
	V(unlink("d/."));
	V(unlink("d/.."));
	V(unlink("d"));
	st("d");
	t("names");
	V(fd = creat("abcdefghijklmnopq", 0600));
	close(fd);
	st("abcdefghijklmn");
	st("abcdefghijklmnzz");
	V(unlink("abcdefghijklmn"));
	V(creat("g/x", 0600));
	V(open("", 0) >= 0);
	V(creat("", 0600));
	V(creat("no/such", 0600));
	V(open("g/", 0) >= 0);
	for (i = 3; i < 20; i++)
		close(i);
	t("dev");
	V(fd = open("/dev/null", 2));
	V(read(fd, buf, 10));
	V(write(fd, buf, 10));
	st("/dev/null");
	V(ioctl(fd, ('t' << 8) | 8, buf));
	V(close(fd));
	V(fd = open("g", 0));
	V(ioctl(fd, ('t' << 8) | 8, buf));
	V(ioctl(fd, ('f' << 8) | 1, 0));
	V(ioctl(19, ('t' << 8) | 8, buf));
	V(fstat(fd, &a));
	printf(" %o %ld", a.st_mode, a.st_size);
	V(fstat(19, &a));
	V(isatty(fd));
	close(fd);
	V(read(fd, buf, 1));
	V(write(fd, buf, 1));
	V(fd = open("g", 0));
	V(write(fd, buf, 1));
	close(fd);
	V(fd = open("g", 1));
	V(read(fd, buf, 1));
	close(fd);
	t("time");
	tv[0] = 1000000L;
	tv[1] = 2000000L;
	V(utime("g", tv));
	stat("g", &a);
	printf(" %ld %ld", a.st_atime, a.st_mtime);
	V(utime("nix", tv));
	V(time((long *)0) > 400000000L);
	t("id");
	V(getuid());
	V(geteuid());
	V(getgid());
	V(setuid(0));
	V(setgid(0));
	V(nice(1));
	V(sync());
	V(mount("g", "d", 0));
	V(umount("g"));
	V(chroot("nix"));
	t("unlink open");
	V(fd = creat("o", 0600));
	V(write(fd, "abc", 3));
	close(fd);
	V(fd = open("o", 0));
	V(unlink("o"));
	V(read(fd, buf, 10));
	close(fd);
	unlink("g");
	unlink("u");
	printf("\ndone\n");
	exit(0);
}
