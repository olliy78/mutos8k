"""Plan 68 M2c: what the EM1024 kernel does with memory and swap area full (mutos-plus/doc/em1024.md).

The full state is made through /dev/kmem: coremap and/or swapmap are emptied for a moment and then written back, while the
other processes sleep.  That is exact and takes seconds instead of the minutes a real load needs.

  guest   test_gast_warnung     a growth from the warning page waits once, not for each access; sbrk still waits (control --var
                                warnwait)
          test_gast_tief        memory comes back while the warning waits: the stack grows on (control --var warnimm: SIGSEGV)
          test_gast_execswap    exece without swap blocks for the arguments waits and then fails with ENOMEM, or goes on when
                                blocks come back (control --var execpanic: panic "Out of swap")
The kernels are built in the guest unless $K1520_PLUS_EM1024DIR holds <em1024|warnwait|warnimm|execpanic>/mutos_1216 already.
"""
import re
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_em1024 import _lauf  # noqa: E402
from test_plus_m2 import KOPF_C, _k, _programm, _usr_c2  # noqa: E402

gast = pytest.mark.gast

# maps: swapmap has no export, at the start nothing is swapped and it holds {244, 1}, {0, 0}.  Only the entries that are
# overwritten are saved and written back: the maps are short, what follows them must not get stale data
MAPS_C = KOPF_C + r"""
#define SWAPW	244

unsigned smap;
int kw;
char score[4], sswap[8], leer[4];

suche()
{
	static unsigned b[260];
	unsigned a;
	int i;

	for (a = 0x8000; a < 0xC800; a += 512) {
		kread(a, (char *)b, sizeof b);
		for (i = 0; i < 256; i++)
			if (b[i] == SWAPW && b[i + 1] == 1 && b[i + 2] == 0)
				return (smap = a + i * 2);
	}
	return (0);
}

kwrite(a, b, n)
unsigned a;
char *b;
{
	lseek(kw, (long)a, 0);
	write(kw, b, n);
}

start()
{
	kopen();
	kw = open("/dev/kmem", 1);
	if (!suche()) {
		printf("swapmap not found\n");
		exit(1);
	}
}
"""

WARN_C = MAPS_C + r"""
long time();

main()
{
	long t0, t1, t2;
	char *p, *q;
	int i, r, gut;

	start();
	printf("start\n");
	fflush(stdout);		/* stdio takes its buffer before the maps are empty */
	kread(cmap, score, 4);
	kread(smap, sswap, 4);
	kwrite(cmap, leer, 4);
	kwrite(smap, leer, 4);
	p = (char *)0xE100;	/* the warning page below the first page of the arguments */
	t0 = time((long *)0);
	for (i = 0; i < 4; i++)
		p[i] = i + 5;		/* four warnings */
	t1 = time((long *)0);
	q = sbrk(8192);
	r = (int)q == -1 ? errno : 0;
	t2 = time((long *)0);
	kwrite(cmap, score, 4);
	kwrite(smap, sswap, 4);
	for (i = 0, gut = 0; i < 4; i++)
		if (p[i] == i + 5)
			gut++;
	printf("warn %ld gut %d\n", t1 - t0, gut);
	printf("sbrk %d sec %ld\n", r, t2 - t1);
	printf("ende\n");
}
"""

TIEF_C = MAPS_C + r"""
/* a child gives the memory back after 6 seconds; the stack then has to be three pages deeper */
main()
{
	int pp[2], st;

	start();
	printf("start\n");
	fflush(stdout);
	pipe(pp);
	if (fork() == 0) {
		read(pp[0], score, 4);
		read(pp[0], sswap, 4);
		sleep(6);
		kwrite(cmap, score, 4);
		kwrite(smap, sswap, 4);
		_exit(0);
	}
	kread(cmap, score, 4);		/* after the fork, which took memory */
	kread(smap, sswap, 4);
	write(pp[1], score, 4);
	write(pp[1], sswap, 4);
	kwrite(cmap, leer, 4);
	kwrite(smap, leer, 4);
	*(char *)0xE100 = 1;
	*(char *)0xD100 = 2;
	*(char *)0xC100 = 3;
	wait(&st);
	printf("tief %d %d %d\nende\n", *(char *)0xE100, *(char *)0xD100, *(char *)0xC100);
}
"""

EXEC_C = MAPS_C + r"""
long time();
unsigned fuenf[4] = { 5, 1, 0, 0 };	/* 5 free blocks: less than the 10 of the arguments */

/* a child execs this program again; the parent gives the blocks back after `nach` seconds, 0: when the child is gone */
versuch(name, nach)
char *name;
{
	int pid, st;
	long t0;

	fflush(stdout);
	kread(smap, sswap, 8);
	t0 = time((long *)0);
	if ((pid = fork()) == 0) {
		/* only now: fork itself wants swap space for the child */
		kwrite(smap, (char *)fuenf, sizeof fuenf);
		execl(name, name, "kind", 0);
		printf("exec errno %d\n", errno);
		fflush(stdout);
		_exit(3);
	}
	if (pid < 0) {
		printf("fork errno %d\n", errno);
		return;
	}
	if (nach) {
		sleep(nach);
		kwrite(smap, sswap, 8);
	}
	while (wait(&st) == -1)
		;
	if (!nach)
		kwrite(smap, sswap, 8);
	printf("fork %d sig %d exit %d sec %ld\n", pid > 0, st & 0177, st >> 8, time((long *)0) - t0);
}

main(argc, argv)
char **argv;
{
	if (argc > 1) {
		printf("kind laeuft\n");
		exit(0);
	}
	start();
	versuch(argv[0], 0);
	versuch(argv[0], 5);
	printf("ende\n");
}
"""

def _warn(tmp_path, var):
    t = _programm(tmp_path, _k(tmp_path, var), "wa", WARN_C)
    w = re.search(r"warn (\d+) gut (\d+)", t)
    s = re.search(r"sbrk (\d+) sec (\d+)", t)
    assert w and s and "ende" in t, t
    return int(w.group(1)), int(w.group(2)), int(s.group(1)), int(s.group(2)), t


@gast
def test_gast_warnung(tmp_path):
    _need()
    warn, gut, err, sek, t = _warn(tmp_path, "em1024")
    assert gut == 4 and 25 <= warn <= 60, t           # four warnings, one wait
    assert err == 12 and 25 <= sek <= 60, t           # real demand: ENOMEM after XTRIES seconds as before


@gast
def test_gast_warnung_gegenprobe(tmp_path):
    _need()
    warn, gut, err, sek, t = _warn(tmp_path, "warnwait")
    assert gut == 4 and warn >= 100, t                # 30 s for each access


@gast
def test_gast_tief(tmp_path):
    _need()
    t = _programm(tmp_path, _k(tmp_path, "em1024"), "ti", TIEF_C)
    assert "tief 1 2 3" in t and "ende" in t, t


@gast
def test_gast_tief_gegenprobe(tmp_path):
    _need()
    t = _programm(tmp_path, _k(tmp_path, "warnimm"), "ti", TIEF_C)
    assert "start" in t and "ende" not in t, t


@gast
def test_gast_execswap(tmp_path):
    _need()
    t = _programm(tmp_path, _k(tmp_path, "em1024"), "ex", EXEC_C)
    z = re.findall(r"fork (\d) sig (\d+) exit (\d+) sec (\d+)", t)
    assert len(z) == 2 and "exec errno 12" in t and t.count("kind laeuft") == 1 and "ende" in t, t
    assert z[0][:3] == ("1", "0", "3") and 25 <= int(z[0][3]) <= 60, t      # ENOMEM after the bounded wait
    assert z[1][:3] == ("1", "0", "0") and int(z[1][3]) <= 25, t            # the blocks came back: exec goes on


@gast
def test_gast_execswap_gegenprobe(tmp_path):
    _need()
    usr = _usr_c2()
    k = _k(tmp_path, "execpanic")           # before MUTOS_USR_DISK is set: the hard disk build refuses it
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("MUTOS_USR_DISK", usr)
        erg, aus, log = _lauf(tmp_path, k, ["cc -O -o /tmp/ex ex.c >/tmp/cc.log 2>&1", "/tmp/ex >/tmp/out 2>&1"],
                              ["out"], quellen={"ex.c": EXEC_C}, frist=800_000_000)
    # "panic: Out of swap": the first characters are lost on the console
    assert aus["haenger"] and "ut of swap" in log, log[-3000:]
