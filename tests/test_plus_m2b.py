"""Plan 68 M2b: many processes exec the same program file while memory and swap area are full (EM1024 kernel).

exec holds the lock of the program file while expand()/xexpand() swap the process out.  All other exec'ers of the file
sleep on that lock (PINOD), the rest of the core is held by ballast processes that wait on a pipe and do not fit into the
free swap area.  Nobody can move, swfull() has to notice it.

  guest   test_gast_execvoll[ziel7|ziel11]    every exec ends, the books of swapmap and coremap are exact
          test_gast_execvoll_gegenprobe       control --var swpinod: swfull() counts lock sleepers as progress -> standstill
Kernel: $K1520_M2B_KERNEL, else mutos-plus/disks/gebaut/mutos_1216.plus-m2b-em1024.  $M2B_ARBEIT keeps the built programs.
"""
import os
import re
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_e810 import _werkzeug  # noqa: E402
from test_plus_m3 import _DRAUSSEN, _SWM, GEBAUT, _gast, _u_offsets, _variante  # noqa: E402

gast = pytest.mark.gast

# the program that is executed: more data than a ballast process leaves free
ZIEL_C = r"""
char g1[30000], g2[26000];

main()
{
	register i;

	for (i = 0; i < 20000; i += 256)
		g1[i] = g2[i] = 1;
	exit(0);
}
"""

# dl PROGRAM: NEX children wait, ballast (48 KB of data each) fills core until one is swapped out (a second image does not
# fit into the free swap area), small processes fill the rest of the core, then all children exec PROGRAM at once
DL_C = _SWM + _DRAUSSEN + r"""
#define NEX	6
#define NBAL	30
#define NFILL	8

extern int errno;

ballast(w, r)
{
	char c, *p;
	int i;

	for (i = 0; i < 2; i++) {
		if ((int)(p = sbrk(24000)) == -1)
			break;		/* core and swap full: keep what is there */
		p[0] = p[23999] = 1;
	}
	write(w, "r", 1);
	read(r, &c, 1);
	exit(0);
}

main(argc, argv)
char **argv;
{
	int rep[2], go1[2], go2[2], i, n, st, pid, aus, ok, sonst, weg, ex[NEX];
	unsigned kern;
	char c;

	topen();
	if (!suche()) {
		printf("swapmap not found\n");
		exit(1);
	}
	fprintf(stderr, "m%x ", smap);
	bilanz();
	pipe(rep);
	pipe(go1);
	pipe(go2);
	fflush(stdout);
	for (i = 0; i < NEX; i++)
		if ((ex[i] = fork()) == 0) {
			close(go1[1]);
			close(go2[1]);
			read(go1[0], &c, 1);
			execl(argv[1], argv[1], 0);
			exit(errno == 12 ? 2 : 3);
		}
	aus = 0;
	kern = 0;
	for (n = 0; n < NBAL && aus == 0; n++) {
		if ((kid[n] = fork()) == 0) {
			close(go1[1]);
			close(go2[1]);
			ballast(rep[1], go2[0]);
		}
		if (kid[n] == -1)
			break;
		read(rep[0], &c, 1);
		aus = draussen(n + 1);
		fprintf(stderr, "s%d:%d ", n, aus);
	}
	/* small ones (a copy of this program) until the program to be executed does not fit any more, even with the core of
	 * the process that executes it */
	for (i = 0; i < NFILL && n < MAXK && (kern = frei()) >= 170; i++, n++) {
		if ((kid[n] = fork()) == 0) {
			close(go1[1]);
			close(go2[1]);
			write(rep[1], "r", 1);
			read(go2[0], &c, 1);
			exit(0);
		}
		if (kid[n] == -1)
			break;
		read(rep[0], &c, 1);
		fprintf(stderr, "f%u ", kern);
	}
	printf("frei %u\n", frei());
	bilanz();
	printf("voll %d out %d\n", n, aus);
	fflush(stdout);
	for (i = 0; i < NEX; i++)
		write(go1[1], "g", 1);
	ok = sonst = weg = 0;
	for (i = 0; i < NEX; ) {
		pid = wait(&st);
		if (pid == -1)
			break;
		for (n = 0; n < NEX; n++)
			if (ex[n] == pid)
				break;
		if (n == NEX) {
			weg++;		/* a ballast process that the kernel has killed */
			continue;
		}
		i++;
		fprintf(stderr, "w%d ", st);
		if (st == 0)
			ok++;
		else
			sonst++;
	}
	printf("execs ok %d sonst %d ballast %d\n", ok, sonst, weg);
	close(go2[1]);
	close(go2[0]);
	while (wait(&st) != -1)
		if (st != 0)
			weg++;
	fprintf(stderr, "\n");		/* the marker of the test script starts on a new line */
	printf("ende weg %d\n", weg);
	sleep(10);
	bilanz();
}
"""

BAUTEN = {"dl": ("dl", ""), "ziel7": ("ziel", ""), "ziel11": ("ziel", "-i")}


@pytest.fixture(scope="module")
def bau(tmp_path_factory):
    hdrun = _werkzeug()
    wurzel = os.environ.get("M2B_ARBEIT") or str(tmp_path_factory.mktemp("m2b"))
    fertig = os.path.join(wurzel, "fertig")
    fehlt = [n for n in BAUTEN if not os.path.isfile(os.path.join(fertig, n))]
    if fehlt:
        dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes(),
                   "b/dl.c": _u_offsets(DL_C), "b/ziel.c": ZIEL_C}
        b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1",
             "cd /b && cc -O -c dl.c >/tmp/cc_dl.log 2>&1", "cd /b && cc -O -c ziel.c >/tmp/cc_ziel.log 2>&1"]
        for n in fehlt:
            obj, art = BAUTEN[n]
            b.append("cd /b && /tmp/ldn %s -X /usr/lib/crt0.o -o /tmp/%s %s.o -lc" % (art, n, obj))
        erg = hdrun.lauf(os.path.join(wurzel, "bau"), dateien, b, fehlt)
        os.remove(os.path.join(wurzel, "bau", "platte.img.gz"))
        assert all(erg[n] is not None for n in fehlt), fehlt
        os.makedirs(fertig, exist_ok=True)
        for n in fehlt:
            with open(os.path.join(fertig, n), "wb") as f:
                f.write(erg[n])
    aus = {}
    for n in BAUTEN:
        with open(os.path.join(fertig, n), "rb") as f:
            aus[n] = f.read()
    return aus


def _neu():
    k = os.environ.get("K1520_M2B_KERNEL") or str(GEBAUT / "mutos_1216.plus-m2b-em1024")
    if not os.path.isfile(k):
        pytest.skip("kernel %s missing" % k)
    return k


def _execvoll(tmp_path, kern, bau, ziel):
    t = _gast(tmp_path, kern, bau, ["dl", ziel], ["./dl %s >/tmp/out" % ziel], frist=8_000_000_000)
    z = [tuple(map(int, x)) for x in
         re.findall(r"(?m)^bilanz swap (\d+) (\d+) (\d+) core (\d+) (\d+) text (\d+)", t)]
    return t, z


@gast
@pytest.mark.parametrize("ziel", ["ziel7", "ziel11"])
def test_gast_execvoll(tmp_path, bau, ziel):
    _need()
    t, z = _execvoll(tmp_path, _neu(), bau, ziel)
    v = re.search(r"frei (\d+)\n(?s:.*)voll (\d+) out [1-9]\n", t)
    m = re.search(r"execs ok 6 sonst 0 ballast (\d+)\n", t)
    assert v and m and "ende weg" in t, t
    assert len(z) == 3, t
    for fr, bild, ueber, frei, geladen, text in z:
        assert fr + bild + text == 244 and ueber == 0 and frei + geladen == z[0][3] + z[0][4], t
    assert z[1][0] < z[1][1] and z[1][3] < 190, t       # no room for a ballast image in swap, none for the program in core
    assert "out of swap space" not in t


@gast
def test_gast_execvoll_gegenprobe(tmp_path, bau):
    """control: without the change in swfull() the machine stands still"""
    _need()
    with pytest.raises(AssertionError, match="'grund': 'cap'"):
        _execvoll(tmp_path, _variante(tmp_path, "swpinod"), bau, "ziel7")
