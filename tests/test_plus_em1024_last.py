"""Plan 61 T7: the EM1024 kernel under load.  Every test boots on em1024+mapper, runs a program that checks patterns in its memory
and reads the disk requests of the run (tools/plus/messung.py): mb_seg of a swap or raw request names the memory segment.

  host    test_fixpunkt_vergleich      the comparison of the self build and its boot message check are not always true
          test_param_und_quellvarianten  gastbau.py --param and the spoiled source variants change what they say
          test_programm_cache_fertige_programme  hdrun.programm_cache() with programs that are checked in ready built
  guest   test_gast_voll[floppy,hd]    13 processes in segments 1..13 without swapping, then more: swapped out of and into 4..13
          test_gast_voll_kaputt        control: one word of one child is spoiled, the same program must report it
          test_gast_voll_gegenprobe    controls: --var slot4 (four u pages) and --var swapseg (swap() sends segment n to n & 3)
          test_gast_hoch[floppy,hd]    fork, pipes and raw I/O of processes in the segments 4..13
          test_gast_hoch_kaputt        control: one byte of the pipe stream is spoiled
          test_gast_physseg            control: --var physseg (physio() sends segment n to n & 3) must fail
          test_gast_f9[em1024,f9]      fault F9 (swapped out during exec): the kernel is right, --var f9 is not
          test_gast_fixpunkt           gastbau.py fixpunkt --ziel em1024 (K1 == K2), then K1 builds the EM256 kernel = plus-p7
Guest tests need the emulator with the mapper (K1520EMU) and the CP/M tool chain; $K1520_PLUS_EM1024DIR/<em1024|slot4|swapseg|
physseg|f9>/mutos_1216 saves the kernel builds, $K1520_PLUS_KERNEL names plus-p6.  The EM256 kernel the fixpoint is compared with
is plus-p7 since plan 68 F1 (E810): $K1520_PLUS_KERNEL_P7 or mutos-plus/disks/gebaut/mutos_1216.plus-p7.
"""
import hashlib
import os
import re
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import gastbau  # noqa: E402
import messung as M  # noqa: E402
from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_em1024 import _kern  # noqa: E402

gast = pytest.mark.gast
HOCH = set(range(4, 14))      # plan 68 M1: process segments 1..13

# ------------------------------------------------------------------------------------------------ the guest programs

KOPF = r"""#include <stdio.h>
long lseek();
int kfd;		/* /dev/kmem */
unsigned proct, cnt;	/* proc[], kcnt[] */
int psize;			/* size of struct proc */
int nproc;

kread(a, b, n)
unsigned a;
char *b;
{
	lseek(kfd, (long)a, 0);
	read(kfd, b, n);
}

kopen()
{
	unsigned w, tab, t[11];

	kfd = open("/dev/kmem", 0);
	kread(0x23C, (char *)&w, 2);
	kread(w + 2, (char *)&proct, 2);
	kread(w + 2 + 22 * 2, (char *)&tab, 2);
	if (tab == 0) {
		printf("no export table\n");
		exit(1);
	}
	kread(tab, (char *)t, 22);
	if (t[0] != 3) {
		printf("export %d\n", t[0]);
		exit(1);
	}
	psize = t[9];
	nproc = t[3];
	cnt = t[8];
}

long zaehl(n)
{
	long z;

	kread(cnt + 4 * n, (char *)&z, 4);
	return(z);
}

/* plan 68 M2: a process has a u page, a data piece and a stack piece (p_addr, p_daddr/p_dsize at 1CH, p_saddr/p_ssize at
   20H); -> the segments they touch */
unsigned stueck(a, n)
unsigned a, n;
{
	unsigned m;
	int s;

	m = 0;
	if (n)
		for (s = a >> 8; s <= (a + n - 1) >> 8; s++)
			m |= 1 << s;
	return(m);
}

unsigned segs(pr)
char *pr;
{
	unsigned *w;

	w = (unsigned *)pr;
	return(stueck(w[8], 16) | stueck(w[14], w[15]) | stueck(w[16], w[17]));
}

/* segment of the data of the process pid when it is in core, else 0; *m collects the occupied segments */
segvon(pid, m)
unsigned *m;
{
	int i, r;
	int w[18];
	char *pr;

	pr = (char *)w;
	r = 0;
	for (i = 0; i < nproc; i++) {
		kread(proct + i * psize, pr, psize);
		if (pr[0] == 0 || (pr[1] & 1) == 0 || w[9] == 0)	/* free, swapped, process 0 */
			continue;
		*m |= segs(pr);
		if (((pr[12] & 0377) << 8 | pr[13] & 0377) == pid)
			r = (unsigned)w[14] >> 8;
	}
	return(r);
}
"""

# voll EXTRA KAPUTT: children until the segments 1..13 are occupied (all in core, nothing swapped), one round; then EXTRA more
# children and two rounds under swapping.  A round: every child checks its data and stack and writes a new pattern.
VOLL_C = r"""#ifndef WORT
#define	WORT	24000
#endif
#define	MAXK	30
#define	LETZT	6
#define	BESETZT	5	/* so many of the first children spin instead of sleeping: sched() then takes the higher segments */
#define	SPINZEIT 20L
long time();
""" + KOPF + r"""
unsigned feld[WORT];
int rep[2], go[LETZT + 1][2];
int kid[MAXK], nkid, kaputt;

fuelle(i, r, st)
unsigned *st;
{
	register unsigned j;

	for (j = 0; j < WORT; j++)
		feld[j] = i * 4099 + r * 8191 + j;
	for (j = 0; j < 200; j++)
		st[j] = i * 257 + r + j * 3;
}

pruefe(i, r, st)
unsigned *st;
{
	register unsigned j;

	for (j = 0; j < WORT; j++)
		if (feld[j] != i * 4099 + r * 8191 + j)
			return(0);
	for (j = 0; j < 200; j++)
		if (st[j] != i * 257 + r + j * 3)
			return(0);
	return(1);
}

char marke[] = "/tmp/v0";

/* wait for the start of round r: some children stay runnable for a while (not a choice for sched() as long as others sleep).
 * Only for SPINZEIT seconds: processes of equal priority can starve one another for ever in V7 (swtch() takes the first of runq,
 * setrq() puts in front), and one that has not finished the round before would never run. */
warte(i, r)
{
	char c;
	long t, ende;

	if ((i + 4 * r) % 11 < BESETZT) {	/* another group every round */
		marke[6] = '0' + r;
		time(&t);
		ende = t + SPINZEIT;
		while (access(marke, 0) != 0 && t < ende)
			time(&t);
	}
	read(go[r][0], &c, 1);	/* end of file when the parent closes the write end */
}

gib(r)
{
	marke[6] = '0' + r;
	close(creat(marke, 0644));
	close(go[r][1]);
}

kind(i, von)
{
	unsigned st[200];
	int r, bad;
	char c;

	for (r = 0; r <= LETZT; r++)
		close(go[r][1]);
	close(rep[0]);
	bad = 0;
	fuelle(i, von, st);
	write(rep[1], "r", 1);
	for (r = von; r < LETZT; r++) {
		warte(i, r);
		if (!pruefe(i, r, st))
			bad = 1;	/* go on: the parent waits for one reply of every child in every round */
		fuelle(i, r + 1, st);
		if (kaputt && i == 1 && r == 1)
			feld[WORT - 1]++;
		write(rep[1], bad ? "x" : "r", 1);
	}
	warte(i, LETZT);
	exit(!bad && pruefe(i, LETZT, st) ? 0 : 1);
}

unsigned alle, kinder;		/* occupied segments / segments a child was seen in */
int schlecht;

neu(von)
{
	int pid;
	char c;

	if ((pid = fork()) == 0)
		kind(nkid, von);
	if (pid == -1) {
		printf("fork failed at child %d\n", nkid);
		exit(1);
	}
	kid[nkid++] = pid;
	read(rep[0], &c, 1);
}

int tafel[50 * 18];	/* proc[] in one read: one read per child would take minutes under load */

schau()
{
	register char *pr;
	register int i;
	unsigned s;
	int k, pid;

	kread(proct, (char *)tafel, nproc * psize);
	for (i = 0, pr = (char *)tafel; i < nproc; i++, pr += psize) {
		if (pr[0] == 0 || (pr[1] & 1) == 0 || ((int *)pr)[9] == 0)
			continue;
		s = segs(pr);
		alle |= s;
		pid = (pr[12] & 0377) << 8 | pr[13] & 0377;
		for (k = 0; k < nkid; k++)
			if (kid[k] == pid)
				kinder |= s;
	}
}

runde(r)
{
	int i;
	char c;

	gib(r);
	for (i = 0; i < nkid; i++) {
		read(rep[0], &c, 1);
		if (c != 'r')
			schlecht++;
		schau();
	}
}

main(argc, argv)
char **argv;
{
	int extra, i, r, st, gut;
	unsigned m, mst[200];

	extra = atoi(argv[1]);
	kaputt = atoi(argv[2]);
	kopen();
	for (r = 0; r <= LETZT; r++) {
		marke[6] = '0' + r;
		unlink(marke);
	}
	fuelle(99, 0, mst);
	pipe(rep);
	for (r = 0; r <= LETZT; r++)
		pipe(go[r]);
	m = 0;
	while ((m & 037776) != 037776 && nkid < MAXK) {
		neu(0);
		sleep(1);
		m = 0;
		segvon(0, &m);
	}
	alle = 0;
	schau();
	printf("full %d children segments %x kids %x swout %ld\n", nkid, m, kinder, zaehl(3));
	fflush(stdout);	/* or the children forked below write the line again */
	runde(0);
	printf("round0 bad %d swout %ld\n", schlecht, zaehl(3));
	fflush(stdout);
	for (i = 0; i < extra; i++)
		neu(1);
	for (r = 1; r < LETZT; r++)
		runde(r);
	gib(LETZT);
	gut = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
	printf("good %d of %d bad %d\n", gut, nkid, schlecht);
	printf("seen %x swout %ld swin %ld parent %d\n", kinder, zaehl(3), zaehl(4), pruefe(99, 0, mst));
}
"""

# hoch DEV BLOCK KAPUTT: 9 stages one after the other (each lands in the next free segment, 4..12) plus a feeder (13).  Every one
# checks the copy fork() made of 48 KB, writes TEILE x 4 KB raw to DEV and reads them back; then ROHR blocks run through the pipes.
HOCH_C = r"""#define	STUFEN	9
#define	WORT	24000
""" + KOPF + r"""
unsigned feld[WORT];
unsigned puf[2048];		/* one raw transfer: 4 KB, the limit of physio() */
int dev, blk, kaputt, teile, rohr;	/* raw transfers of 4 KB per process, blocks through the pipes */
int rep[2], erst[2];

long summe(p, n, s)
register char *p;
long s;
{
	while (n--)
		s = s * 31 + (*p++ & 0377);
	return(s);
}

/* -> 1: the copy of fork() and the raw write/read of this process are right */
arbeit(i)
{
	register unsigned j;
	int k, ok;

	ok = 1;
	for (j = 0; j < WORT; j++)
		if (feld[j] != j * 7 + (j >> 9))
			ok = 0;
	for (k = 0; k < teile; k++) {
		for (j = 0; j < 2048; j++)
			puf[j] = i * 1021 + k * 2048 + j;
		lseek(dev, (long)(blk + (i * teile + k) * 8) * 512, 0);
		if (write(dev, (char *)puf, 4096) != 4096)
			ok = 0;
	}
	for (k = 0; k < teile; k++) {
		for (j = 0; j < 2048; j++)
			puf[j] = 0;
		lseek(dev, (long)(blk + (i * teile + k) * 8) * 512, 0);
		if (read(dev, (char *)puf, 4096) != 4096)
			ok = 0;
		for (j = 0; j < 2048; j++)
			if (puf[j] != i * 1021 + k * 2048 + j)
				ok = 0;
	}
	return(ok);
}

melde(i, ok)
{
	int m[2];

	m[0] = i;
	m[1] = ok;
	write(rep[1], (char *)m, 4);
}

lies(i, pid)
{
	int m[2], s;
	unsigned a;

	read(rep[0], (char *)m, 4);
	a = 0;
	s = segvon(pid, &a);
	printf("stage %d seg %d ok %d\n", i, s, m[1]);
	fflush(stdout);
}

main(argc, argv)
char **argv;
{
	int in, aus[2], i, n, k, pid, st, gut, schnee[2];
	register unsigned j;
	long s, soll;
	unsigned a;
	char b[512], c;

	blk = atoi(argv[2]);
	kaputt = atoi(argv[3]);
	teile = atoi(argv[4]);
	rohr = atoi(argv[5]);
	kopen();
	for (j = 0; j < WORT; j++)
		feld[j] = j * 7 + (j >> 9);
	/* the parent's own segment (the stages get the free ones behind it) */
	dev = open(argv[1], 2);
	k = arbeit(STUFEN + 1);
	a = 0;
	s = segvon(getpid(), &a);
	printf("parent seg %d ok %d\n", (int)s, k);
	fflush(stdout);
	close(dev);
	pipe(rep);
	pipe(erst);
	in = erst[0];
	for (i = 0; i < STUFEN; i++) {
		pipe(aus);
		if ((pid = fork()) == 0) {
			close(aus[0]);
			close(erst[1]);
			dev = open(argv[1], 2);
			melde(i, arbeit(i));
			while ((n = read(in, b, 512)) > 0) {
				if (kaputt && i == 4 && b[0] == 'q')
					b[1]++;
				write(aus[1], b, n);
			}
			exit(0);
		}
		close(in);
		close(aus[1]);
		in = aus[0];
		lies(i, pid);
	}
	pipe(schnee);
	if ((pid = fork()) == 0) {
		close(in);
		close(schnee[1]);
		dev = open(argv[1], 2);
		melde(STUFEN, arbeit(STUFEN));
		read(schnee[0], &c, 1);
		for (i = 0; i < rohr; i++) {
			for (j = 0; j < 512; j++)
				b[j] = i * 3 + j;
			b[0] = (i == rohr / 2) ? 'q' : 'a';
			write(erst[1], b, 512);
		}
		exit(0);
	}
	close(erst[1]);
	close(schnee[0]);
	lies(STUFEN, pid);
	soll = 0;
	for (i = 0; i < rohr; i++) {
		for (j = 0; j < 512; j++)
			b[j] = i * 3 + j;
		b[0] = (i == rohr / 2) ? 'q' : 'a';
		soll = summe(b, 512, soll);
	}
	close(schnee[1]);
	s = 0;
	k = 0;
	while ((n = read(in, b, 512)) > 0) {
		s = summe(b, n, s);
		k += n / 512;
	}
	gut = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
	printf("pipe blocks %d sum %s exits %d\n", k, s == soll ? "ok" : "BAD", gut);
}
"""


def _voll(wort, extra, kaputt=0):
    return {"dateien": {"voll.c": VOLL_C},
            "vor": ["cp /mnt/voll.c /tmp/voll.c", "cc -O -DWORT=%d -o voll voll.c >cc.log 2>&1" % wort],
            "last": ["./voll %d %d >res" % (extra, kaputt)], "nach": ["cat cc.log >>res"], "erwartet": None, "n": 0, "direkt": True}


def _hoch(geraet, block, teile, rohr, kaputt=0):
    return {"dateien": {"hoch.c": HOCH_C},
            "vor": ["cp /mnt/hoch.c /tmp/hoch.c", "cc -O -o hoch hoch.c >cc.log 2>&1"],
            "last": ["./hoch %s %d %d %d %d >res" % (geraet, block, kaputt, teile, rohr)], "nach": ["cat cc.log >>res"], "erwartet": None, "n": 0,
            "direkt": True}


# root and swap -> (configuration of messung.py, data words per child of voll, children beyond the full core)
# floppy: 244 blocks of swap space, the processes must be small; unit 3 is /mnt (608 blocks, a few used; raw test from block 200), the
# pipes lie on the nearly full root.  unit 5 of the hard disk is the empty /usr2.
# LAEUFE: root and swap -> arguments of _hoch (device, first block, 4 KB transfers per process, pipe blocks)
LAEUFE = {"floppy": ("/dev/rrk3", 200, 2, 40), "hd": ("/dev/rrk5", 12000, 8, 200)}
ORTE = {"floppy": ("C3", 512, 5), "hd": ("C3P", 24000, 8)}


def _messen(tmp_path, ort, profil, var="em1024"):
    konfig = ORTE[ort][0]
    k = os.path.join(_kern(tmp_path, var), "mutos_1216")
    return M.messen(str(tmp_path / "lauf"), konfig, "last", kernel=k, p=profil)


def _voll_urteil(s):
    """-> list of what is wrong with a run of `voll` (empty = right)"""
    res, f = s["res"], []
    m = re.search(r"full (\d+) children segments ([0-9A-F]+) kids ([0-9A-F]+) swout (\d+)", res)
    if not m:
        return ["no `full` line: %s %s %s" % (s["ende"], res, s.get("schirm"))]
    if int(m.group(2), 16) != 0x3FFE or int(m.group(1)) < 9:
        f.append("segments 1..13 not full: " + m.group(0))
    if int(m.group(4)) != 0:
        f.append("swapped before the segments were full")
    if not re.search(r"round0 bad 0 swout 0\n", res):
        f.append("round 0 (no swapping) wrong")
    g = re.search(r"good (\d+) of (\d+) bad (\d+)", res)
    if not g or g.group(1) != g.group(2) or g.group(3) != "0":
        f.append("children: %s" % (g.group(0) if g else "no `good` line"))
    e = re.search(r"seen ([0-9A-F]+) swout (\d+) swin (\d+) parent (\d)", res)
    if not e or e.group(4) != "1" or int(e.group(2)) == 0:
        f.append("end line: %s" % (e.group(0) if e else None))
    elif int(e.group(1), 16) & 0x3FF0 != 0x3FF0:
        f.append("children seen in %s only, not in all of 4..13" % e.group(1))
    for r in ("swap_l", "swap_s"):
        fehlt = HOCH - set(s["segmente"][r])
        if fehlt:
            f.append("no %s of the segments %s" % (r, sorted(fehlt)))
    return f + (["ende " + s["ende"]] if s["ende"] != "ok" else [])


def _hoch_urteil(s, rohr=200):
    res, f = s["res"], []
    stufen = re.findall(r"stage (\d+) seg (\d+) ok (\d)", res)
    if len(stufen) != 10 or any(x[2] != "1" for x in stufen):
        f.append("stages: %r" % stufen)
    eltern = re.search(r"parent seg (\d+) ok (\d)", res)
    if not eltern or eltern.group(2) != "1":
        f.append("parent: %s" % (eltern.group(0) if eltern else None))
    gesehen = {int(x[1]) for x in stufen} | ({int(eltern.group(1))} if eltern else set())
    if HOCH - gesehen:
        f.append("no stage in the segments %r" % sorted(HOCH - gesehen))
    if "pipe blocks %d sum ok exits 10" % rohr not in res:
        f.append("pipe: %s" % res[-300:])
    for r in ("raw_l", "raw_s"):
        fehlt = HOCH - set(s["segmente"][r])
        if fehlt:
            f.append("no %s of the segments %s" % (r, sorted(fehlt)))
    return f + (["ende " + s["ende"]] if s["ende"] != "ok" else [])


# ---------------------------------------------------------------------------------------------------------------- host

def test_fixpunkt_vergleich(tmp_path):
    """control of the comparisons of gastbau.py fixpunkt: one changed byte, an empty file, the message of the wrong kernel"""
    k = bytes(range(256)) * 4
    assert gastbau.gleich(k, bytes(k))
    assert not gastbau.gleich(k, k[:-1] + b"\x00") and not gastbau.gleich(k, k[:-1]) and not gastbau.gleich(b"", b"")
    log = tmp_path / "lauf.log"
    log.write_text("  |mem = 851968 MUTOS-PLUS 1.0 4 EM1024 |\n")
    assert gastbau.laeuft_als_em1024(str(log))
    log.write_text("  |mem = 196608 MUTOS-PLUS 1.0 4      |\n")
    assert not gastbau.laeuft_als_em1024(str(log))


def test_param_und_quellvarianten():
    t = gastbau.pfade.pfad("kernel", "h", "param.h").read_text()
    neu = gastbau.param_anwenden(t, {"NBUF": 56, "NINODE": 50})
    assert [gastbau.seg0karte.param(n, "em1024", param_h=neu) for n in ("NBUF", "NINODE", "NFILE")] == [56, 50, 100]
    assert [gastbau.seg0karte.param(n, "em256", param_h=neu) for n in ("NBUF", "NINODE")] == [20, 50]
    with pytest.raises(gastbau.Fehler):
        gastbau.param_anwenden(t, {"MAXUPRC": 9})
    for name, (datei, alt, _) in gastbau.QUELL_VARIANTEN.items():
        q = gastbau.pfade.pfad("kernel", "c", datei).read_text(encoding="latin-1")
        assert q.count(alt) == 1, name


# ---------------------------------------------------------------------------------------------------------------- guest

@gast
@pytest.mark.parametrize("ort", sorted(ORTE))
def test_gast_voll(tmp_path, ort):
    _need()
    _, wort, extra = ORTE[ort]
    s = _messen(tmp_path, ort, _voll(wort, extra))
    assert _voll_urteil(s) == [], s["res"]


@gast
def test_gast_voll_kaputt(tmp_path):
    _need()
    _, wort, extra = ORTE["hd"]
    s = _messen(tmp_path, "hd", _voll(wort, extra, 1))
    assert any(x.startswith("children") for x in _voll_urteil(s)), s["res"]


@gast
@pytest.mark.parametrize("var", ["slot4", "swapseg"])
def test_gast_voll_gegenprobe(tmp_path, var):
    _need()
    _, wort, extra = ORTE["hd"]
    s = _messen(tmp_path, "hd", _voll(wort, extra), var)
    assert _voll_urteil(s) != [], s["res"]


@gast
@pytest.mark.parametrize("ort", sorted(ORTE))
def test_gast_hoch(tmp_path, ort):
    _need()
    s = _messen(tmp_path, ort, _hoch(*LAEUFE[ort]))
    assert _hoch_urteil(s, LAEUFE[ort][3]) == [], s["res"]


@gast
def test_gast_hoch_kaputt(tmp_path):
    _need()
    s = _messen(tmp_path, "hd", _hoch(*LAEUFE["hd"], kaputt=1))
    f = _hoch_urteil(s)
    assert len(f) == 1 and f[0].startswith("pipe"), (f, s["res"])


@gast
def test_gast_physseg(tmp_path):
    _need()
    s = _messen(tmp_path, "hd", _hoch(*LAEUFE["hd"]), "physseg")
    assert _hoch_urteil(s) != [], s["res"]


# F9: 16 busy processes keep the swapper busy on 13 segments (no sleeper in core, so sched() takes the oldest); each child waits a
# different time before exec, so that some are the oldest while they read the 58 KB of the new program.  The driver runs at nice -4
# and forks everything: among 17 equal CPU bound processes one can starve for ever (V7: preempted processes go to the head of
# runq), so a pauser process makes the others sleep for 5 s every 45 s.
F9_DRUCK = """char f[8000];

main()
{
\tregister int i;

\tfor (;;) {
\t\tfor (i = 0; i < 8000; i++)
\t\t\tf[i] = 0125;
\t\tif (access("/tmp/stop", 0) == 0)
\t\t\texit(0);
\t\tif (access("/tmp/pause", 0) == 0)
\t\t\tsleep(3);
\t}
}
"""
F9_START = """#include <stdio.h>

long time();

main()
{
\tint i, st, pid, p;
\tlong t, ende;

\tnice(-4);
\tif (fork() == 0) {\t/* the pauser: stays at nice -4 and sleeps nearly all the time */
\t\tfor (;;) {
\t\t\tsleep(40);
\t\t\tif (access("/tmp/stop", 0) == 0)
\t\t\t\texit(0);
\t\t\tclose(creat("/tmp/pause", 0644));
\t\t\tsleep(5);
\t\t\tunlink("/tmp/pause");
\t\t}
\t}
\tfor (i = 0; i < 16; i++)
\t\tif (fork() == 0) {
\t\t\tnice(4);
\t\t\texecl("/tmp/druck", "druck", 0);
\t\t\texit(9);
\t\t}
\tfor (i = 0; i < 24; i++) {
\t\tif ((pid = fork()) == 0) {
\t\t\tnice(4);
\t\t\ttime(&t);
\t\t\tende = t + 4 + i % 12;
\t\t\twhile (t < ende)
\t\t\t\ttime(&t);
\t\t\texecl("/tmp/gross", "gross", 0);
\t\t\texit(9);
\t\t}
\t\twhile ((p = wait(&st)) != pid && p != -1)
\t\t\t;
\t\tif (st != 0) {
\t\t\tprintf("status %d\\n", st);
\t\t\tfflush(stdout);
\t\t}
\t}
\tclose(creat("/tmp/stop", 0644));
\twhile (wait(&st) != -1)
\t\t;
}
"""


def _f9():
    from test_plus_swapexec import GROSS
    q = {"gross.c": GROSS, "druck.c": F9_DRUCK, "start.c": F9_START}
    namen = [n[:-2] for n in sorted(q)]
    return {"dateien": q,
            "vor": ["cp /mnt/%s.c /tmp/%s.c" % (n, n) for n in namen] + ["cc -o %s %s.c >cc%s.log 2>&1" % (n, n, n) for n in namen],
            "last": ["./start >res"], "nach": [":"], "erwartet": r"(ok\n){24}$", "n": 0, "direkt": True}


@gast
@pytest.mark.parametrize("var", ["em1024", "f9"])
def test_gast_f9(tmp_path, var):
    _need()
    s = _messen(tmp_path, "hd", _f9(), var)
    assert s["anfragen"]["klassen"]["swap"]["schreiben"][0] > 0, "no swapping, the test shows nothing"
    if var == "f9":
        assert not s["ok"], "the fault did not show: %s" % s["res"]
    else:
        assert s["ok"], (s["ende"], s["res"], s["meldungen"], s.get("schirm"))


def _gastbau(*args):
    r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "plus" / "gastbau.py")] + list(args), capture_output=True,
                       text=True, timeout=5400)
    if r.returncode == 77:
        pytest.skip(r.stdout[-300:])
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]
    return r.stdout


@gast
def test_gast_fixpunkt(tmp_path):
    """the EM1024 kernel builds itself byte by byte and builds the EM256 kernel byte by byte"""
    _need()
    p7 = os.environ.get("K1520_PLUS_KERNEL_P7") or str(PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut" / "mutos_1216.plus-p7")
    if not os.path.isfile(p7):
        pytest.skip("plus-p7 missing")
    out = _gastbau("fixpunkt", "--ziel", "em1024", "--arbeit", str(tmp_path / "fix"))
    assert "FIXPUNKT: ja" in out, out[-3000:]
    k1 = str(tmp_path / "fix" / "lauf1" / "mutos_1216")
    _gastbau("bauen", "--arbeit", str(tmp_path / "em256"), "--baukernel", k1, "--em", "em1024+mapper")
    assert gastbau.laeuft_als_em1024(str(tmp_path / "em256" / "platte" / "lauf.log"))
    with open(tmp_path / "em256" / "mutos_1216", "rb") as a, open(p7, "rb") as b:
        assert hashlib.sha256(a.read()).hexdigest() == hashlib.sha256(b.read()).hexdigest()


def test_programm_cache_fertige_programme(tmp_path, monkeypatch):
    """hdrun.programm_cache() in a fresh tree: ps and pstat are checked in, programme() leaves no file for them (failed since T6)"""
    import hdrun
    monkeypatch.setattr(hdrun, "WURZEL", str(tmp_path / "wurzel"))
    def programme(ordner):                 # as bau_wurzel_platte.programme(): a file only for the programs built in the guest
        os.makedirs(ordner, exist_ok=True)
        for n in ("date", "ncheck", "mkfs"):
            with open(os.path.join(ordner, n + ".bin"), "wb") as f:
                f.write(n.encode("ascii"))
        return {n: n.encode("ascii") for n in hdrun.BAU.NEU}

    monkeypatch.setattr(hdrun.BAU, "programme", programme)
    cache = hdrun.programm_cache(str(tmp_path / "arbeit"))
    for n in hdrun.BAU.NEU:
        with open(os.path.join(cache, n + ".bin"), "rb") as f:
            assert f.read() == n.encode("ascii")
