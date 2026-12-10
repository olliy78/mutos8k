/*
 * format -- format a floppy of mutos-plus (plan 57 F5; own design, V7 has no formatter).
 *
 *	format [-y] [-t 3] [-b blocks] /dev/rrkN
 *
 * The raw device of unit N is formatted track by track: ioctl(fd, FMTIOC, buf) is a request of the kernel (rk.c rkioctl) to the
 * U880 side (mutoscpa), which writes track trk in the disk type configured for the unit with M8KCFG (type 1: 77 tracks of 26 x 128;
 * type 2: track 0 26 x 128 with the label, tracks 1..76 of 8 x 512; type 3: WEGA 9 x 512, 160 tracks) and in the recording of the
 * drive (FM at the 8 inch drive, else MFM).  The kernel refuses a unit that is mounted or the root (errno ENXIO).
 * The number of tracks is 77 (types 1 and 2) or, with -t 3, 160 (type 3); mutoscpa refuses a track number that does not exist for the unit's type.
 * (A probe read behind the end of the disk was dropped: on a type 3 unit it reaches the BIOS, which retries on an unformatted disk for minutes.)
 * Afterwards the first 494 blocks (all of a type 1 disk; 1440 at 160 tracks) are read once; -b gives another number of blocks (type 2: -b 608).
 * The file system is made with mkfs (mkfs /dev/rrkN <blocks>).
 * K&R C for the MUTOS cc, 7-bit ASCII, names unique in 8 characters.
 */
#include <stdio.h>

#define FMTIOC	0x6D10		/* kernel/h/m8kc.h RKFMTIOC */
#define ENXIO	6

extern int errno;

char	buf[4096];
int	trk[256];		/* argument of the ioctl: 512 bytes of the data segment (physio takes whole blocks), trk[0] = track */

main(argc, argv)
int argc;
char **argv;
{
	int fd, ntrk, t, yes, n, bad, nblk, blk, nb, wega;
	char *dev;
	char ans[16];

	yes = 0;
	nb = 0;
	wega = 0;
	while (argc > 1 && argv[1][0] == '-') {
		if (strcmp(argv[1], "-y") == 0) {
			yes = 1;
			argv++;
			argc--;
		} else if (strcmp(argv[1], "-t") == 0 && argc > 2) {
			wega = atoi(argv[2]) == 3;
			argv += 2;
			argc -= 2;
		} else if (strcmp(argv[1], "-b") == 0 && argc > 2) {
			nb = atoi(argv[2]);
			argv += 2;
			argc -= 2;
		} else
			break;
	}
	if (argc != 2) {
		fprintf(stderr, "usage: format [-y] [-t 3] [-b blocks] /dev/rrkN\n");
		exit(2);
	}
	dev = argv[1];
	fd = open(dev, 2);
	if (fd < 0) {
		perror(dev);
		exit(1);
	}
	ntrk = wega ? 160 : 77;
	if (!yes) {
		fprintf(stderr, "format: %s, %d tracks: ALL DATA ON THE DISK WILL BE LOST.  Continue (y/n)? ", dev, ntrk);
		n = read(0, ans, sizeof ans);
		if (n < 1 || (ans[0] != 'y' && ans[0] != 'Y')) {
			fprintf(stderr, "format: not done\n");
			exit(1);
		}
	}
	for (t = 0; t < ntrk; t++) {
		trk[0] = t;
		if (ioctl(fd, FMTIOC, trk) < 0) {
			fprintf(stderr, "\nformat: track %d: ", t);
			perror(errno == ENXIO ? "unit mounted, root, or no such track" : "no disk, write protected, or drive error");
			exit(1);
		}
		fprintf(stderr, "\rformatting track %d of %d", t + 1, ntrk);
	}
	fprintf(stderr, "\nverifying\n");
	nblk = ntrk == 77 ? 494 : 1440;
	if (nb > 0)
		nblk = nb;
	lseek(fd, 0L, 0);
	bad = 0;
	for (blk = 0; blk < nblk; blk += n) {
		n = blk + 8 <= nblk ? 8 : 1;
		if (read(fd, buf, n * 512) != n * 512) {
			bad++;
			fprintf(stderr, "format: read error at block %d\n", blk);
			lseek(fd, (long)(blk + n) * 512, 0);
		}
	}
	close(fd);
	if (bad) {
		fprintf(stderr, "format: %d read errors\n", bad);
		exit(1);
	}
	fprintf(stderr, "format: done, %d blocks readable.  Make the file system with mkfs.\n", nblk);
	exit(0);
}
