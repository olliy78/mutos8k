"""Swap load and swap checks shared by tests/test_plus_cpa_k65.py and the kernel regression runner (plan 60 R5, tools/plus/kregress.py).

Moved here unchanged from tests/test_plus_cpa_k65.py (SWL_C, SWV_C, anfragen, pruefe_zugriffe), so that the regression runner calls the
same logic instead of copying it:
  SWL_C / SWV_C   guest programs (K&R C): the load (n children with 12 KB each, ps/pstat while they wait) and the reader of swplo/nswap
  SWAP            disk type of the root -> (first swap block, swap blocks)
  anfragen(log)   disk requests of the kernel from the writes to the disk mailbox (seg0karte.postfach(), E802..E80F) of an emulator log
  pruefe_zugriffe(anfragen, fmt)   every request of the root unit lies in the buffer cache or inside the swap area
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seg0karte  # noqa: E402

# disk type of the root -> (first swap block, swap blocks); 4 = root on a hard disk unit (rk.c swapcfg)
SWAP = {4: (13952, 2048), 3: (1026, 414), 2: (352, 256), 1: (250, 244)}

SWL_C = """/* load: n children with 12 KB of data each; they wait on a pipe until the parent has run ps and pstat (so all of them
   exist then, however slow the swapping is), then check their data.  On a kernel with more than 4 memory segments (it exports
   the number, plan 61) there are as many children more, so that the load still swaps. */
char feld[12288];
int kind[16];
int n, gut, schlecht;
int fd[2];
long lseek();

#ifdef FAT
/* plan 68 M2: a kernel of export version 3 hands out memory as it is used; a grown stack (about 36 KB, kept by fork) makes
   every process as large as the fixed 64 KB segments made it before */
int fat;

bloat(n)
int n;
{
	char f[1000];

	f[0] = n;
	f[999] = n;
	if (n > 0)
		bloat(n - 1);
	return (f[0] + f[999]);
}
#endif

#ifdef FAT
/* plan 71 C4: more than 1 MB (228 pages): the load would not swap.  Cut the surplus off the front of the largest free
   block of coremap (lost until the next boot): what is left, about as much as 1 MB has, lies at the top of the memory */
knapp(weg, cmap)
unsigned weg, cmap;
{
	struct { unsigned s, a; } m, g;
	int f, i, k;

	f = open("/dev/kmem", 2);
	g.s = 0;
	for (i = 0; i < 200; i++) {
		lseek(f, (long)(cmap + i * 4), 0);
		read(f, (char *)&m, 4);
		if (m.s == 0)
			break;
		if (m.s > g.s) {
			g = m;
			k = i;
		}
	}
	g.s -= weg * 16;
	g.a += weg * 16;
	lseek(f, (long)(cmap + k * 4), 0);
	write(f, (char *)&g, 4);
	close(f);
}
#endif

/* memory segments for processes (and the kernel) beyond the 4 of the EM256 */
mehr()
{
#ifdef FAT
	int f, t[11];
#else
	int f, t[3];
#endif
	unsigned w, p;

	f = open("/dev/kmem", 0);
	w = p = 0;
	t[0] = 0;
	lseek(f, (long)0x23C, 0);
	read(f, (char *)&w, 2);
	lseek(f, (long)(unsigned)(w + 2 + 22 * 2), 0);
	read(f, (char *)&p, 2);
	if (p != 0) {
		lseek(f, (long)p, 0);
		read(f, (char *)t, sizeof t);
	}
	close(f);
#ifdef FAT
	if (t[0] >= 3) {
		fat = 35;
		if (t[2] > 256) {
			knapp(t[2] - 228, t[10]);
			t[2] = 228;
		}
		return ((t[2] >> 4) - 4);
	}
	if (t[0] != 0 && t[0] != 1 && t[0] != 2) {
		printf("unknown export table\\n");
		exit(1);
	}
	return (t[0] ? t[2] - 4 : 0);
#else
	return (t[0] == 1 ? t[2] - 4 : 0);
#endif
}

zaehle(p, st)
{
	int i;

	for (i = 0; i < n; i++)
		if (kind[i] == p)
			if (st == 0)
				gut++;
			else
				schlecht++;
}

rufe(prog, arg, aus)
char *prog, *arg, *aus;
{
	int p, q, st;

	if ((p = fork()) == 0) {
		close(1);
		creat(aus, 0644);
		execl(prog, prog, arg, 0);
		exit(9);
	}
	while ((q = wait(&st)) != p && q != -1)
		zaehle(q, st);
}

main(argc, argv)
char **argv;
{
	int i, j, p, st;
	char c;

	n = atoi(argv[1]) + mehr();
	if (n > 16)
		n = 16;
#ifdef FAT
	if (fat)
		bloat(fat);
#endif
	pipe(fd);
	for (i = 0; i < n; i++) {
		if ((kind[i] = fork()) == 0) {
			for (j = 0; j < sizeof feld; j++)
				feld[j] = i * 7 + j + (j >> 8);
			close(fd[1]);
			read(fd[0], &c, 1);
			for (j = 0; j < sizeof feld; j++)
				if (feld[j] != (char)(i * 7 + j + (j >> 8)))
					exit(1);
			exit(0);
		}
		if (kind[i] < 0)
			printf("fork %d failed\\n", i);
	}
	rufe("/mnt/ps", 0, "/tmp/psl");
	rufe("/mnt/pstat", "-p", "/tmp/pstl");
	for (i = 0; i < n; i++)
		write(fd[1], "x", 1);
	while ((p = wait(&st)) != -1)
		zaehle(p, st);
	printf("children %d good %d bad %d\\n", n, gut, schlecht);
}
"""

# the kernel's table of addresses as ps reads it; entry 20 = &swplo, nswap lies behind it (conf.c)


def swl_c(em=None):
    """The load for the board `em` (None: the EM256).  Only the EM1024 gets the part FAT: 4 children fill the 244 swap blocks of a type 1
    root so tightly that the EM256 kernel ran out of swap and stood still with the longer program (plan 68 M7c, measured)."""
    return ("#define FAT\n" if em and em.startswith("em1024") else "") + SWL_C


SWV_C = """long lseek();

main()
{
	int fd, ns;
	unsigned w, a[29];
	long sl;

	fd = open("/dev/kmem", 0);
	lseek(fd, (long)0x23C, 0);
	read(fd, (char *)&w, 2);
	lseek(fd, (long)(w + 2), 0);
	read(fd, (char *)a, sizeof a);
	lseek(fd, (long)a[20], 0);
	read(fd, (char *)&sl, 4);
	read(fd, (char *)&ns, 2);
	printf("swplo=%ld nswap=%d\\n", sl, ns);
}
"""


def anfragen(log):
    """Disk requests of the kernel from the writes to the disk mailbox (seg0karte.postfach()) -> [(unit, dir, seg, addr, cnt, blk)].
    rkstart writes cmd first and the direction (+2) last."""
    aus, box = [], {}
    von, bis = seg0karte.postfach_aus_log(log)
    for m in re.finditer(r"^\[wp16\] .* WR .*?em:0?([0-9A-F]{4})\)?=([0-9A-F]{2}).*U8001", log, re.M):
        a, v = int(m.group(1), 16) - von, int(m.group(2), 16)
        if not 0 <= a <= bis - von:
            continue
        if a == 0:
            box = {}
        box[a] = v
        if a == 2:
            if all(i in box for i in (1, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13)):
                w = lambda i, k=2: int.from_bytes(bytes(box[j] for j in range(i, i + k)), "big")
                aus.append((box[1], v, w(4), w(6), w(8), w(10, 4)))
            box = {}
    return aus


def pruefe_zugriffe(anfragen, fmt, unit=2):
    """Root unit: buffer cache requests (segment 0, 512 B) anywhere on the disk; every other request is swap I/O and must
    lie inside the swap area.  -> (swap writes, highest swap block + 1)."""
    ab, zahl = SWAP[fmt]
    platte = [r for r in anfragen if r[0] == unit]
    swap = [r for r in platte if not (r[2] == 0 and r[4] == 512)]
    schreiben = [r for r in swap if r[1] == 1]
    lesen = [r for r in swap if r[1] == 0]
    enden = [r[5] + (r[4] + 511) // 512 for r in swap]
    print("requests root unit %d: %d, swap writes %d, swap reads %d, swap blocks %s..%s, highest block of all %d" % (
        unit, len(platte), len(schreiben), len(lesen), min((r[5] for r in swap), default=None), max(enden, default=None),
        max(r[5] for r in platte)))
    assert len(schreiben) > 20 and len(lesen) > 20, "swap was not used"
    assert min(r[5] for r in swap) >= ab, [r for r in swap if r[5] < ab][:5]
    assert max(enden) <= ab + zahl, [r for r in swap if r[5] + (r[4] + 511) // 512 > ab + zahl][:5]
    assert max(r[5] for r in platte) < ab + zahl
    return len(schreiben), max(enden)
