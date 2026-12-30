/* m8kc.h -- configuration table of the CP/A loader M8KBOOT in EM segment 0 (plan 54a 2.1 / 2.2), 44 bytes at EB80.
 *
 * Origin:   none
 * Source:   none (mutos-plus addition; written by mutos_io/cpa/src/m8kboot.mac, routine WRTAB; mc_nseg, mc_nmb by mutoscpa.mac, INIT_NSEG).
 * Evidence: layout and address measured by tests/test_plus_cpa_k5.py (loader side), tests/test_plus_cpa_k61.py (kernel side).
 * Deviations: whole file.
 */
struct m8kcu {
	char		mu_fmt;		/* +0 disk type (1 = 26x128, 2 = 8x512 single sided: 608 blocks; 3 = WEGA 9x512: 1440 blocks;
					 *    4 = GIDE drive: 16000 blocks, units 4..7; 0 = no such unit) */
	char		mu_drv;		/* +1 CP/A drive, information only */
	unsigned	mu_blks;	/* +2 number of blocks, 0 = standard */
};
struct m8kc {
	char		mc_mag[4];	/* +00 "M8KC" */
	char		mc_ver;		/* +04 version, 1 */
	char		mc_n;		/* +05 number of units */
	int		mc_res;		/* +06 high byte: root unit on the hard disk, 4..7 (plan 51 P5, patch block byte 60), 0 = unit 2;
					 *     low byte: bit 0 = use the real time clock (plan 50 R3, patch block byte 51); rest 0 */
	struct m8kcu	mc_u[8];	/* +08 (mc_n entries: 8 since plan 51, older loaders 4) */
	int		mc_nseg;	/* +28 (plan 61 M2) EM segments the U880 side can address: 4 or 16, written by mutoscpa
					 *     after its mirror test; 0 = an older loader, means 4.  The kernel may use at most this many */
	int		mc_nmb;		/* +2A (plan 71 C3) MB of an EM1024: 1 or 4 (segments 16..63 reachable); 0 = EM256 or older loader */
};
#define M8KC	((struct m8kc *)0xEB80)
/* Identification string of a mutos-plus kernel (plan 54c K9.3): "MUTOS-PLUS <version> <capability digit>", NUL, 24 bytes at the fixed
 * address 023EH, in the text of low.s behind the vector table (file offset == address).  M8KBOOT reads it from the file, startup
 * prints it, uname reads it through /dev/kmem.  Capability: 1 = disk type 3 on any unit, 2 = also a root on type 2 or 3 (swapcfg),
 * 3 = also block delivery of received characters (plan 65 L4), 4 = also a root on the hard disk (type 4, plan 51 P5). */
#define M8KID	((char *)0x023E)
/* Plan 57 F4: format request through the raw device: ioctl(fd, RKFMTIOC, &trk) = raw write at block RKFMT + trk (see rk.c) */
#define RKFMT		0x4000
#define RKFMTIOC	0x6D10
