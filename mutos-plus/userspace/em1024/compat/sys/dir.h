/* mutos-plus (plan 68 M5): 4BSD header the MUTOS disks do not have, only what ex and hack use */
#define DIRSIZ 14
struct direct {
	ino_t	d_ino;
	char	d_name[DIRSIZ];
};
