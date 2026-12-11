/* kmount.c -- Plan 60 R5, group MOUNT: mount(2) and umount(2) on /dev/rk3 (drive D, /mnt) and their error paths.
 *
 * Run as /tmp/kmount (a copy: the program must not be a file of the file system it unmounts) with the shell's current
 * directory outside /mnt:   cd /; /tmp/kmount; cd /mnt.   /mnt is mounted at the start and again at the end.
 * Output: "name: ok" | "name: FAIL got=X want=Y" | "name: rc=-1 errno=N"; last line "end: ok".
 *
 * V7 has no privilege check in mount(2)/umount(2) (sys3.c: no suser()): the commands /etc/mount and /etc/umount are protected by
 * their file mode only.  An ordinary user (setuid(1000) in a child, plan 60 section 8 item 2) can therefore umount and mount; the
 * test records that as the behaviour of the kernel ("user_umount", "user_mount").  Errors are as in sys3.c getmdev: a device that
 * is not a block device gets ENOTBLK, but a character device number is also beyond nblkdev, so ENXIO wins (checked second).
 *
 * NMOUNT (5): there are four disk units and every unit can be mounted only once (the same device twice is EBUSY), so the
 * mount table (root + /usr + /tmp + /mnt = 4 slots) cannot be exhausted from the guest.  What can be checked is that a slot
 * is given back: 8 umount/mount cycles (more than NMOUNT) all work.
 */
#include <stdio.h>
#include <sys/types.h>
#include <sys/stat.h>

#define EPERM	1
#define ENOENT	2
#define ENXIO	6
#define ENOTBLK	15
#define EBUSY	16
#define EINVAL	22

extern int errno;
char buf[64], cmpb[64];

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

/* in a child as uid 1000: 0 = worked, else errno of the failed call (what = 0 mount, 1 umount) */
asuser(what)
int what;
{
	int pid, st, rc;

	pid = fork();
	if (pid == 0) {
		if (setuid(1000) < 0)
			_exit(200);
		if (what == 0)
			rc = mount("/dev/rk3", "/mnt", 0);
		else
			rc = umount("/dev/rk3");
		_exit(rc < 0 ? errno : 0);
	}
	wait(&st);
	return (st >> 8) & 0377;
}

busy()
{
	int fd, rc;

	chdir("/mnt");
	rc = umount("/dev/rk3");
	chkerr("busy_cwd", rc, EBUSY);
	chdir("/");
	fd = open("/mnt/kmount", 0);
	rc = umount("/dev/rk3");
	chkerr("busy_open", rc, EBUSY);
	close(fd);
	chk("busy_user_mount", asuser(0), EBUSY);		/* no privilege check; the device is already mounted */
	rc = umount("/dev/rk2");
	chkerr("busy_root_dev", rc, EBUSY);
	rc = mount("/dev/rk2", "/mnt", 0);
	chkerr("busy_root_mount", rc, EBUSY);
}

/* /mnt is unmounted: the error paths of both calls */
errors()
{
	int rc;

	chkerr("umount_twice", umount("/dev/rk3"), EINVAL);
	chkerr("umount_chr", umount("/dev/rrk3"), ENXIO);
	chkerr("umount_file", umount("/etc/passwd"), ENOTBLK);
	chkerr("umount_noent", umount("/dev/nodev"), ENOENT);
	chkerr("mount_chr", mount("/dev/rrk3", "/mnt", 0), ENXIO);
	chkerr("mount_file", mount("/etc/passwd", "/mnt", 0), ENOTBLK);
	chkerr("mount_noent_dev", mount("/dev/nodev", "/mnt", 0), ENOENT);
	chkerr("mount_noent_dir", mount("/dev/rk3", "/nodir", 0), ENOENT);
	unlink("/tmp/krk7");
	rc = mknod("/tmp/krk7", 060600, (4 << 8) | 7);		/* block device 4, unit 7: no such unit */
	chk("mknod_unit7", rc, 0);
	chkerr("mount_unit7", mount("/tmp/krk7", "/mnt", 0), ENXIO);
	unlink("/tmp/krk7");
	chdir("/mnt");						/* the (empty) mount point is somebody's current directory */
	chkerr("mount_point_busy", mount("/dev/rk3", "/mnt", 0), EBUSY);
	chdir("/");
}

/* count the mount/umount pairs that worked and left the disk readable */
cycles(n)
int n;
{
	int i, good, fd, k;
	struct stat st;

	good = 0;
	for (i = 0; i < n; i++) {
		if (umount("/dev/rk3") < 0)
			break;
		if (mount("/dev/rk3", "/mnt", 0) < 0)
			break;
		if (stat("/mnt/kmount", &st) < 0)
			break;
		good++;
	}
	return good;
}

main(argc, argv)
int argc;
char **argv;
{
	int rc, fd, fd2, n;

	chdir("/");
	chk("mounted_start", access("/mnt/kmount", 0), 0);
	busy();
	chk("user_umount", asuser(1), 0);
	chkerr("user_umount_gone", access("/mnt/kmount", 0), ENOENT);
	errors();
	chk("user_mount", asuser(0), 0);
	chk("user_mount_visible", access("/mnt/kmount", 0), 0);
	rc = umount("/dev/rk3");
	chk("umount_ok", rc, 0);
	chkerr("umount_gone", access("/mnt/kmount", 0), ENOENT);
	rc = mount("/dev/rk3", "/mnt", 0);
	chk("mount_ok", rc, 0);
	chk("mount_visible", access("/mnt/kmount", 0), 0);
	fd = open("/mnt/kmount", 0);
	fd2 = open("/tmp/kmount", 0);
	n = (read(fd, buf, 64) == 64) && (read(fd2, cmpb, 64) == 64);
	for (rc = 0; n && rc < 64; rc++)
		if (buf[rc] != cmpb[rc])
			n = 0;
	chk("mount_data", n, 1);
	close(fd);
	close(fd2);
	chkerr("mount_twice", mount("/dev/rk3", "/mnt", 0), EBUSY);
	chk("mount_cycles", cycles(8), 8);
	chk("mounted_end", access("/mnt/kmount", 0), 0);
	ok("end");
	exit(0);
}
