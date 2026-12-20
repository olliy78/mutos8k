/*
 * settime FILE SECS -- set the modification time of FILE to SECS (decimal seconds since 1970).
 *
 * Build helper of the libc.a build (W8b, tools/userspace/w9d.py): `ar q` takes the member date from the
 * modification time of the object file; the dates of the shipped libc.a are measured data (libc.dates).
 * Not part of the MUTOS system disks.  K&R C as the MUTOS cc takes it.
 */
long	tv[2];

main(argc, argv)
int argc;
char **argv;
{
	long atol();

	if (argc != 3) {
		write(2, "usage: settime file secs\n", 25);
		exit(1);
	}
	tv[0] = tv[1] = atol(argv[2]);
	if (utime(argv[1], tv) < 0) {
		write(2, "settime: cannot set time\n", 25);
		exit(1);
	}
	exit(0);
}
