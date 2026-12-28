/* plan 72: directories read as V7 entries of 16 bytes; names sorted here, inode numbers only compared */
#include <stdio.h>
#include <sys/types.h>
#include <sys/stat.h>

struct ent {
	int ino;
	char name[14];
} e, tab[40];

mk(d)
char *d;
{
	char n[64];

	mknod(d, 040755, 0);
	sprintf(n, "%s/.", d);
	link(d, n);
	sprintf(n, "%s/..", d);
	link(".", n);
}

/* sz: print the size too; a directory of V7 never shrinks, the one of m8krun does, so only before the first removal */
list(d, sz)
char *d;
{
	int fd, n, i, j;
	char path[64];
	struct stat s;

	fd = open(d, 0);
	n = 0;
	while (read(fd, (char *)&e, 16) == 16)
		if (e.ino) {
			for (i = n++; i > 0 && strncmp(tab[i-1].name, e.name, 14) > 0; i--) {
				tab[i].ino = tab[i-1].ino;
				strncpy(tab[i].name, tab[i-1].name, 14);
			}
			tab[i].ino = e.ino;
			strncpy(tab[i].name, e.name, 14);
		}
	close(fd);
	printf("%s: %d:", d, n);
	for (i = 0; i < n; i++) {
		sprintf(path, "%s/%.14s", d, tab[i].name);
		j = stat(path, &s);
		printf(" %.14s(%d%d)", tab[i].name, j, j == 0 && s.st_ino == tab[i].ino);
	}
	stat(d, &s);
	if (sz)
		printf(" [%ld %d]\n", s.st_size, s.st_nlink);
	else
		printf(" [%d]\n", s.st_nlink);
}

main()
{
	int fd;
	struct stat a, b;

	mk("w");
	chdir("w");
	close(creat("zz", 0600));
	close(creat("aa", 0600));
	close(creat("a-name-of-over-14-characters", 0600));
	mk("sub");
	close(creat("sub/x", 0600));
	list(".", 1);
	list("sub", 1);
	stat(".", &a);
	stat("sub/..", &b);
	printf("same %d\n", a.st_ino == b.st_ino);
	stat("/", &a);
	stat("/..", &b);
	printf("root %d %d\n", a.st_ino == b.st_ino, (a.st_mode & S_IFMT) == S_IFDIR);
	unlink("zz");
	unlink("aa");
	list(".", 0);
	unlink("sub/x");
	unlink("sub/.");
	unlink("sub/..");
	unlink("sub");
	unlink("a-name-of-over-14-characters");
	list(".", 0);
	exit(0);
}
