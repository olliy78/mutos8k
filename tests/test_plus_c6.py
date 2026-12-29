"""Plan 71 C6: table sizes and limits of the MUTOS-plus kernel (both targets): MAXUPRC = NPROC, NMOUNT 10, the core and swap
maps by their bound and no panic for a full one (kernel/c/malloc.c mapfull()).

  host    sizes of the tables in param.h / bss.s / the tables below the text
          test_mfree       malloc.c itself, compiled by the guest cc and run under m8krun, random malloc/mfree/mallocat against a
                           model: nothing handed out twice, the dropped units are exactly those counted in maplost (both targets)
  guest   over CP/A on em256 and em1024+mapper
          test_gast_prozesse   a user without uid 0 fills the process table up to the last entry, then EAGAIN; root starts one
                               more (kill)
          test_gast_mount      10 mounts (8 devices, the rest entered through /dev/kmem), the next one EBUSY, fsck
          test_gast_karte      the core map and the swap map filled up: a warning, no panic, no memory handed out twice
The kernels are built on the host (tools/plus/hostbau.py, the same bytes as the guest build).  $K1520_PLUS_C6DIR/<em256|em1024>
may hold such a work folder (obj/lk, obj/mutos_1216, root/mnt/{bss.s,abs.s,param.h}) of another kernel, e.g. the one before
plan 71 C6, with which the guest tests must fail.  Guest programs are compiled on the host by the guest cc.
"""
import os
import re
import shutil
import struct
import sys

import pytest

import pfade
from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "m8krun"))
import basis  # noqa: E402
import cpa_disk  # noqa: E402
import cpa_lauf  # noqa: E402
import emu  # noqa: E402
import gastbau  # noqa: E402
import hostbau  # noqa: E402
import m8krun  # noqa: E402
import seg0karte  # noqa: E402
from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_gide import hd_com  # noqa: E402

gast = pytest.mark.gast
EM = {"em256": "em256", "em1024": "em1024+mapper"}
ZIELE = ["em256", "em1024"]
NPROC = {"em256": 30, "em1024": 50}


# ---------------------------------------------------------------------------------------------------------------- host

def test_groessen():
    for ziel in ZIELE:
        assert seg0karte.param("NMOUNT", ziel) == 10
        assert seg0karte.param("NPROC", ziel) == NPROC[ziel]
    assert re.search(r"#define\tMAXUPRC\tNPROC\t", pfade.pfad("kernel", "h", "param.h", system="plus").read_text(encoding="latin-1"))
    bss = dict(basis.bss_groessen(pfade.pfad("kernel", "plus", "bss.s", system="plus").read_text()))
    assert bss["_mount"] == 6 * 10
    assert bss["_coremap"] == bss["_swapmap"] == 4 * (seg0karte.param("MAPSIZ", "em256") + 1) == 4 * 33
    # the bounds: a map has at most one hole more than pieces
    assert seg0karte.param("MAPSIZ", "em256") >= NPROC["em256"] + 2
    n, t = seg0karte.param("NPROC", "em1024"), seg0karte.param("NTEXT", "em1024")
    assert seg0karte.param("CMAPSIZ", "em1024") >= 3 * n + t + 2
    assert seg0karte.param("SMAPSIZ", "em1024") >= 2 * n + t + 1


def test_alle_module_mit_den_neuen_groessen_haben_pluscfg():
    """NMOUNT and MAPSIZ differ with PLUSCFG: every module that uses them must be built with it (EM1024 gets no other flag)"""
    texte = {f: pfade.pfad("kernel", "plus", f, system="plus").read_text() for f in ("mk1", "mk2", "Makefile")}
    for c in sorted(pfade.pfad("kernel", "c", "malloc.c", system="plus").parent.glob("*.c")):
        if not re.search(r"\b(NMOUNT|MAPSIZ|MAXUPRC|MAPLIM)\b", c.read_text(encoding="latin-1")):
            continue
        for f, t in texte.items():
            for z in re.findall(r"(?m)^\t(x?cc .*/%s)$" % re.escape(c.name), t):
                assert "-DPLUSCFG" in z, (f, z)


MFREE_C = r"""/* test_plus_c6.py: kernel/c/malloc.c under m8krun against a model */
#include "param.h"
#include "map.h"

#define UNITS	2000
#define NPIECE	900
#define GUARD	0x5A5A

struct map coremap[CMAPN + 2];
struct map swapmap[CMAPN + 2];
int runin;
extern unsigned maplost[];
char use[UNITS + 1];		/* 0 free by the model, 1 handed out */
struct { unsigned pc_a; int pc_n; } piece[NPIECE];
int np, npanic, lim;
unsigned rnd;

wakeup() {}
#ifdef EM1024
kcroom() { return (0); }	/* plan 71 C7: the disk cache of rk.c has no memory here */
kcat() {}
#endif

panic(s)
char *s;
{
	printf("PANIC %s", s);
	exit(3);
}

rand16()
{
	rnd = rnd * 25173 + 13849;
	return ((rnd >> 3) & 0x7FFF);
}

/* the remainder by way of a variable: the shipped compiler gets `function() % n` wrong */
zufall(m)
{
	int x;

	x = rand16();
	return (x % m);
}

fail(s, a)
char *s;
{
	printf("FAIL %s %d\n", s, a);
	exit(1);
}

/* the map: sorted, holes apart, inside the units and not handed out, guard behind the list -> units in it */
check(mp)
struct map *mp;
{
	register struct map *p;
	register unsigned u;
	unsigned frei, last;
	int n;

	frei = 0;
	last = 0;
	for (p = mp, n = 0; p->m_size; p++, n++) {
		if (n >= lim)
			fail("too many holes", n);
		if (p->m_addr < 1 || p->m_addr <= last || p->m_addr + p->m_size > UNITS + 1)
			fail("order", p->m_addr);
		last = p->m_addr + p->m_size;
		for (u = p->m_addr; u < last; u++)
			if (use[u])
				fail("hole over a piece", u);
		frei += p->m_size;
	}
	if (mp[lim + 1].m_size != GUARD || mp[lim + 1].m_addr != GUARD)
		fail("guard", n);
	return (frei);
}

run(mp, steps, seed)
struct map *mp;
{
	register int i, k;
	register unsigned a;
	int n, op, s, over, most;
	unsigned frei, out;

	rnd = seed;
	for (i = 0; i <= lim; i++)
		mp[i].m_size = mp[i].m_addr = 0;
	mp[lim + 1].m_size = mp[lim + 1].m_addr = GUARD;
	for (i = 0; i <= UNITS; i++)
		use[i] = 0;
	maplost[0] = maplost[1] = 0;
	np = 0;
	over = 0;
	out = 0;
	most = 0;
	mfree(mp, UNITS, 1);
	for (s = 0; s < steps; s++) {
		op = zufall(10);
		/* phases: fill with small pieces, then free about every other one */
		if ((s / 1500) & 1 ? op < 2 : op < 7) {
			n = zufall(3) + 1;
			if (zufall(30) == 0)
				n = zufall(40) + 4;
			if (np < NPIECE && (a = malloc(mp, n)) != 0) {
				for (k = 0; k < n; k++)
					if (use[a + k]++)
						fail("handed out twice", a + k);
				piece[np].pc_a = a;
				piece[np++].pc_n = n;
				out += n;
			}
		}
#ifdef EM1024
		else if (op == 7 && np) {
			i = zufall(np);
			a = piece[i].pc_a + piece[i].pc_n;
			if (mallocat(mp, 2, a)) {
				if (use[a]++ || use[a + 1]++)
					fail("mallocat twice", a);
				piece[i].pc_n += 2;
				out += 2;
			}
		}
#endif
		else if (np) {
			i = zufall(np);
			for (k = 0; k < piece[i].pc_n; k++)
				use[piece[i].pc_a + k] = 0;
			out -= piece[i].pc_n;
			mfree(mp, piece[i].pc_n, piece[i].pc_a);
			piece[i] = piece[--np];
		}
		if (s % 7 == 0 || op > 6) {
			frei = check(mp);
			if (frei + out + maplost[mp != coremap] != UNITS)
				fail("balance", s);
		}
		for (i = 0; mp[i].m_size; i++)
			;
		if (i > most)
			most = i;
		if (i == lim)
			over++;
	}
	frei = check(mp);
	if (frei + out + maplost[mp != coremap] != UNITS)
		fail("balance at end", 0);
	printf("map %d seed %d lim %d most %d full %d lost %u\n", mp != coremap, seed, lim, most, over, maplost[mp != coremap]);
}

main()
{
	register int seed;

	for (seed = 1; seed <= 3; seed++) {
		lim = CLIM;
		run(coremap, 9000, seed);
		lim = SLIM;
		run(swapmap, 9000, seed + 100);
	}
	printf("end\n");
	exit(0);
}
"""


def _mfree(tmp_path, ziel, quelle=None, flags=("-DPLUSCFG",)):
    """-> output of MFREE_C linked with malloc.c (`quelle`) under m8krun"""
    if emu.fehlt():
        pytest.skip("emulator project")
    try:
        root = hostbau.wurzel(str(tmp_path / "root"))
    except m8krun.Fehlt as x:
        pytest.skip(str(x))
    d = tmp_path / "mf"
    d.mkdir(exist_ok=True)
    for n in ("param.h", "types.h", "map.h"):
        shutil.copy(pfade.ort("kernel", "h", n), d / n)
    (d / "systm.h").write_text("extern int runin;\n")
    (d / "malloc.c").write_text(quelle if quelle is not None else pfade.pfad("kernel", "c", "malloc.c", system="plus").read_text())
    if ziel == "em1024":
        flags = tuple(flags) + ("-DEM1024",)
        c, s = seg0karte.param("CMAPSIZ", "em1024"), seg0karte.param("SMAPSIZ", "em1024")
        n = max(c, s)
    else:
        c = s = n = seg0karte.param("MAPSIZ", "em256")
    (d / "mf.c").write_text(MFREE_C.replace("CMAPN", str(n)).replace("CLIM", str(c)).replace("SLIM", str(s)))
    hostbau.lauf(root, ["/usr/bin/cc"] + list(flags) + ["-Dmalloc=kmalloc", "-Dmfree=kmfree", "-Dmallocat=kmalat", "-o", "mf", "mf.c", "malloc.c"], str(d))
    return hostbau.lauf(root, ["./mf"], str(d))


@pytest.mark.parametrize("ziel", ZIELE)
def test_mfree(tmp_path, ziel):
    aus = _mfree(tmp_path, ziel)
    print(aus)
    laeufe = re.findall(r"map \d seed \d+ lim (\d+) most (\d+) full (\d+) lost (\d+)", aus)
    assert len(laeufe) == 6 and aus.rstrip().endswith("end"), aus
    for lim, most, voll, verloren in laeufe:
        assert int(most) <= int(lim), aus
    # the small maps of the EM256 really run full (else the test shows nothing)
    if ziel == "em256":
        assert all(int(v) > 0 and int(x) > 0 and most == lim for lim, most, v, x in laeufe), aus
    assert "map full" in aus or ziel == "em1024", aus


def test_mfree_gegenprobe(tmp_path):
    """the kernel before plan 71 C6 (no PLUSCFG branch in malloc.c: panic) fails the same program"""
    text = pfade.pfad("kernel", "c", "malloc.c", system="plus").read_text()
    alt = text.replace("#ifdef PLUSCFG\n\t\t\tif ((bp = mapfull", "#ifdef NIE\n\t\t\tif ((bp = mapfull").replace(
        "#ifndef PLUSCFG\n\t\t\t\tif((bp-mp)", "#ifndef NIE\n\t\t\t\tif((bp-mp)")
    assert alt != text
    with pytest.raises(hostbau.Fehler, match="PANIC map overflow|FAIL too many holes"):
        _mfree(tmp_path, "em256", alt)


# ---------------------------------------------------------------------------------------------------------------- guest

_KERNE = {}


@pytest.fixture(scope="session")
def bauten(tmp_path_factory):
    return tmp_path_factory.mktemp("c6bau")


def _kern(bauten, ziel):
    """-> dict: kernel file, addresses and sizes of the tables of the kernel for `ziel`"""
    ort = os.environ.get("K1520_PLUS_C6DIR")
    d = os.path.join(ort, ziel) if ort else str(bauten / ziel)
    if d not in _KERNE:
        if not os.path.isfile(os.path.join(d, "obj", "mutos_1216")):
            try:
                hostbau.bauen(d, ziel, parallel=4)
            except m8krun.Fehlt as x:
                pytest.skip(str(x))

        def lies(*n):
            with open(os.path.join(d, *n), "rb") as f:
                return f.read()

        magic, text, data, _ = struct.unpack(">4H", lies("obj", "lk")[:8])
        adr, gr, a = {}, {}, text + data
        for n, g in basis.bss_groessen(lies("root", "mnt", "bss.s")):
            adr[n], gr[n] = a, g
            a += g
        adr.update(seg0karte.abs_symbole(lies("root", "mnt", "abs.s").decode("latin-1")))
        param_h = lies("root", "mnt", "param.h").decode("latin-1")
        if ziel == "em1024":
            lim = tuple(seg0karte.param(n, ziel, param_h=param_h) for n in ("CMAPSIZ", "SMAPSIZ"))
        else:
            lim = (gr["_coremap"] // 4 - 1, gr["_swapmap"] // 4 - 1)
        _KERNE[d] = {"datei": os.path.join(d, "obj", "mutos_1216"), "adr": adr, "clim": lim[0], "slim": lim[1]}
    return _KERNE[d]


def _uebersetzen(tmp_path, programme):
    """{name: C source} -> {name: executable}, compiled by the guest cc under m8krun"""
    root = hostbau.wurzel(str(tmp_path / "cc_root"))
    d = tmp_path / "cc"
    d.mkdir(exist_ok=True)
    aus = {}
    for n, t in programme.items():
        (d / (n + ".c")).write_text(t)
        hostbau.lauf(root, ["/usr/bin/cc", "-o", n, n + ".c"], str(d))
        aus[n] = (d / n).read_bytes()
    return aus


def _lauf(tmp_path, ziel, kern, dateien, befehle, rueck, com=None, frist=6_000_000_000):
    """Boot the kernel over CP/A, put `dateien` on the disk in D: (/mnt, the current directory is /tmp) and run the commands.
    -> ({name: text}, debugger log)."""
    arbeit = str(tmp_path / "lauf")
    os.makedirs(arbeit, exist_ok=True)
    with open(kern["datei"], "rb") as f:
        platte = cpa_disk.bootdiskette(arbeit, kernel=f.read(), com=com)
    aus = {}
    erg = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [dateien], befehle, rueck, boot_hfe=platte, ausgabe=aus, schirm=True,
                        em=EM[ziel], haenger=True, frist=frist, ausfuehrbar=[os.path.basename(n) for n in dateien if "." not in n], wanduhr=3600)
    texte = {n: (erg[n] or b"").decode("latin-1") for n in rueck}
    for n in rueck:
        print("%s: %s" % (n, texte[n].strip()[:3000]))
    with open(aus["log"], errors="replace") as f:
        log = f.read()
    print("wall clock %.0f s, log %s" % (aus["dauer"], aus["log"]))
    assert not aus["haenger"], (aus["haenger"], texte, re.findall(r"panic.*", log)[:3], log[-3000:])
    return texte, log


KU_C = r"""/* test_plus_c6.py: a user fills the process table.  Without stdio: on the EM256 every process is a copy of the program in
 * core or on the 244 blocks of swap, so 29 of them have to be small */
extern int errno;
char c, num[8];
int gate[2], hold[2], rep[2];

wort(s)
char *s;
{
	register char *p;

	for (p = s; *p; p++)
		;
	write(1, s, p - s);
}

zahl(n, z)
char *z;
{
	register i;

	i = 6;
	z[i] = 0;
	do
		z[--i] = '0' + n % 10;
	while (n /= 10);
	return (i);
}

say(s, n)
char *s;
{
	char z[8];
	int i;

	wort(s);
	wort(" ");
	if (n < 0) {
		wort("-");
		n = -n;
	}
	i = zahl(n, z);
	wort(z + i);
	wort("\n");
}

/* uid 1000: fork until it fails, report, wait for the gate, collect the children */
user()
{
	int n, a, first, st, i, r[3];

	setuid(1000);
	close(gate[1]);
	close(hold[0]);
	close(hold[1]);
	close(rep[0]);
	first = 0;
	for (n = 0; (a = fork()) > 0; n++)
		if (n == 0)
			first = a;
	if (a == 0) {
		close(rep[1]);
		read(gate[0], &c, 1);
		_exit(0);
	}
	r[0] = n;
	r[1] = errno;
	r[2] = first;
	write(rep[1], (char *)r, sizeof r);
	read(gate[0], &c, 1);		/* end of file when root lets go */
	for (i = 0; i < n; i++)
		if (wait(&st) < 0)
			break;
	_exit(i == n ? 0 : 1);
}

zehn()
{
	int i, st;

	for (i = 0; i < 10; i++) {
		if (fork() == 0)
			_exit(0);
		if (wait(&st) < 0 || st)
			break;
	}
	return (i);
}

/* with an argument root's last process execs /mnt/kill, else it calls kill itself (EM256: see test_gast_prozesse) */
main(argc, argv)
char **argv;
{
	int u, a, b, k, st, r[3];
	char z[8];

	pipe(gate);
	pipe(hold);
	pipe(rep);
	if ((u = fork()) == 0)
		user();
	close(rep[1]);
	if (read(rep[0], (char *)r, sizeof r) != sizeof r)
		_exit(1);
	say("user children", r[0]);
	say("user errno", r[1]);
	if ((a = fork()) == 0) {	/* the last entry */
		close(gate[1]);
		close(hold[1]);
		read(hold[0], &c, 1);
		_exit(0);
	}
	say("root last", a > 0);
	b = fork();
	if (b == 0)
		_exit(0);
	say("root more", b > 0);
	say("root errno", b < 0 ? errno : 0);
	close(hold[1]);
	if (a > 0)
		wait(&st);
	k = zahl(r[2], z);
	if ((b = fork()) == 0) {
		close(gate[1]);
		if (argc < 2)
			_exit(kill(r[2], 9) < 0);
		execl("/mnt/kill", "kill", "-9", z + k, 0);
		_exit(7);
	}
	st = -1;
	if (b > 0)
		wait(&st);
	say("kill started", b > 0);
	say("kill status", st);
	close(gate[1]);
	st = -1;
	wait(&st);
	say("user done", st);
	say("again", zehn());
	_exit(0);
}
"""


@gast
@pytest.mark.parametrize("ziel", ZIELE)
def test_gast_prozesse(tmp_path, bauten, ziel):
    """EM256 with a floppy root: only 3 processes are in core and the swap area (256 blocks) is nearly full with 29 processes,
    exece then panics "Out of swap" (V7, the same before plan 71 C6 with two users) -> root's process calls kill(2) there."""
    _need()
    k = _kern(bauten, ziel)
    dateien = _uebersetzen(tmp_path, {"ku": KU_C})
    dateien["kill"] = gastbau._cmd_programme(str(tmp_path), ("kill",))["kill"]     # not on the root disk
    t, log = _lauf(tmp_path, ziel, k, dateien, ["/mnt/ku %s>/tmp/ku 2>&1" % ("x " if ziel == "em1024" else "")], ["ku"])
    a = t["ku"]
    m = re.search(r"user children (\d+)\nuser errno (\d+)", a)
    # EAGAIN (11): the table, not core or swap; far more than the old limit of 15 per user.  All but the entries of the system
    # (swapper, init, sh, the program), the user itself and the last one belong to the user
    assert m and m.group(2) == "11" and NPROC[ziel] - 12 <= int(m.group(1)) < NPROC[ziel] - 1, a
    assert "root last 1" in a and "root more 0\nroot errno 11" in a, a      # exactly the last entry was free
    assert "kill started 1\nkill status 0" in a and "user done 0" in a and "again 10" in a, a


KM_C = r"""/* test_plus_c6.py: mount table.  argv[1] = address of mount[], argv[2] = root unit */
#include <stdio.h>
extern int errno;
struct mt { int dev, bufp, inodp; } m[10], root;
int fk;
unsigned tab;
char name[8][12], dir[8][12];

lies()
{
	lseek(fk, (long)tab, 0);
	read(fk, (char *)m, sizeof m);
}

/* a false entry of a device that does not exist into slot i (the super block buffer of the root: never dirty here) */
falsch(i, an)
{
	struct mt e;

	e.dev = an ? 0x0440 + i : 0;
	e.bufp = an ? root.bufp : 0;
	e.inodp = 0;
	lseek(fk, (long)(tab + i * sizeof e), 0);
	write(fk, (char *)&e, sizeof e);
}

belegt()
{
	int i, n;

	lies();
	for (i = n = 0; i < 10; i++)
		if (m[i].bufp)
			n++;
	return (n);
}

frei()
{
	int i;

	lies();
	for (i = 0; i < 10; i++)
		if (m[i].bufp == 0)
			return (i);
	return (-1);
}

mnt(u)
{
	if (mount(name[u], dir[u], u > 5) < 0)		/* units 6, 7 = the drives of 4, 5: read only */
		return (errno);
	return (0);
}

um(u)
{
	if (umount(name[u]) < 0)
		return (errno);
	return (0);
}

main(argc, argv)
char **argv;
{
	int u, i, n, e, f[3], nf, fd;
	static int reihe[4] = { 5, 7, 4, 6 };
	char file[20];

	tab = atoi(argv[1]);
	fk = open("/dev/kmem", 2);
	for (u = 4; u < 8; u++) {
		sprintf(name[u], "/dev/rk%d", u);
		sprintf(dir[u], "/tmp/m%d", u);
	}
	lies();
	root = m[0];
	printf("root %d used %d\n", root.dev, belegt());
	for (u = 4; u < 8; u++) {
		e = mnt(u);
		printf("mount %d errno %d used %d\n", u, e, belegt());
	}
	for (u = 4; u < 6; u++) {
		sprintf(file, "%s/f", dir[u]);
		fd = creat(file, 0644);
		write(fd, dir[u], 8);
		close(fd);
	}
	for (i = 0; i < 4; i++)
		printf("umount %d errno %d\n", reihe[i], um(reihe[i]));
	printf("used %d\n", belegt());
	for (u = 4; u < 8; u++) {
		e = mnt(u);
		sprintf(file, "%s/f", dir[u]);
		printf("again %d errno %d file %d\n", u, e, access(file, 0) == 0);
	}
	/* 8 devices are mounted: fill the table to 10 entries */
	for (nf = 0; belegt() < 10 && nf < 2; nf++)
		falsch(f[nf] = frei(), 1);
	printf("full %d\n", belegt());
	/* one device less, one false entry more: 10 entries, the next mount has no slot */
	um(7);
	falsch(f[nf++] = frei(), 1);
	printf("full %d\n", belegt());
	printf("eleventh errno %d\n", mnt(7));
	falsch(f[--nf], 0);
	printf("eleventh after errno %d\n", mnt(7));
	while (nf)
		falsch(f[--nf], 0);
	sync();
	for (i = 3; i >= 0; i--)
		printf("end umount %d errno %d\n", reihe[i], um(reihe[i]));
	printf("used %d\nende\n", belegt());
	sync();
	exit(0);
}
"""


@gast
@pytest.mark.parametrize("ziel", ZIELE)
def test_gast_mount(tmp_path, bauten, ziel):
    """8 units (floppies 0..3 and hard disk 4..7); the kernel before plan 71 C6 refuses the sixth mount"""
    _need()
    k = _kern(bauten, ziel)
    from test_plus_gide_platte import LW_F, LW_G, _programme
    dateien = dict(_programme())          # mknod, mkfs, mkdir of the command disk, on D: = the current directory
    dateien.update(_uebersetzen(tmp_path, {"km": KM_C}))
    fsck = pfade.pfad("userspace", "ergaenzung", "fsck", "fertig", "fsck.bin")
    dateien["fsck"] = fsck.read_bytes()
    befehle = ["./mknod /dev/rk%d b 4 %d;./mknod /dev/rrk%d c 13 %d" % (u, u, u, u) for u in range(4, 8)]
    befehle += ["./mkfs /dev/rrk%d 300 >/tmp/mk%d 2>&1" % (u, u) for u in range(4, 6)]
    befehle += ["./mkdir /tmp/m4 /tmp/m5 /tmp/m6 /tmp/m7"]
    befehle += ["./km %d >/tmp/km 2>&1" % k["adr"]["_mount"]]
    befehle += ["./fsck -n /dev/rrk%d >/tmp/fs%d 2>&1" % (u, u) for u in range(4, 6)]
    befehle += ["sync;./fsck -n /dev/rrk2 >/tmp/fs2 2>&1"]
    lw = (LW_F, LW_G, LW_F, LW_G)       # two hard disk drives; units 6, 7 are the same ones again (read only)
    namen = ["km"] + ["fs%d" % u for u in (4, 5, 2)]
    t, log = _lauf(tmp_path, ziel, k, dateien, befehle, namen, com=hd_com(lw), frist=40_000_000_000)
    a = t["km"]
    assert re.search(r"used 4\b", a.split("\n")[0]), a
    assert re.findall(r"(?m)^mount \d errno (\d+) used (\d+)$", a) == [("0", "5"), ("0", "6"), ("0", "7"), ("0", "8")], a
    assert re.findall(r"(?m)^again \d errno 0 file 1$", a).__len__() == 4, a
    assert "full 10" in a and a.count("full 10") == 2, a
    assert "eleventh errno 16" in a and "eleventh after errno 0" in a, a
    assert len(re.findall(r"(?m)^end umount \d errno 0$", a)) == 4 and "used 4\nende" in a, a
    for u in (4, 5):
        _sauber(t["fs%d" % u])
    _sauber(t["fs2"], wurzel=True)


def _sauber(t, wurzel=False):
    assert "Phase 5" in t and re.search(r"\d+ files \d+ blocks \d+ free", t), t
    boese = [z for z in t.splitlines() if re.search(r"(?i)bad|dup|unref|missing|wrong|corrupt|unalloc|salvage|possible|error", z)
             and not re.search(r"FREE (INODE|BLK) COUNT WRONG", z)]
    if wurzel:                  # the root is mounted while it is checked
        boese = [z for z in boese if not re.search(r"BAD/DUP|FREE LIST|BAD FREE", z)]
    assert not boese, t


KK_C = r"""/* test_plus_c6.py: full core and swap map.
 * argv: core|swap, address of the map, its limit, address of swapmap, of coremap */
#include <stdio.h>
extern int errno;
#ifdef EM1024
#define	NHOLE	182
#define	NPR	50
#define	NKID	6
#define	KB	4
#else
#define	NHOLE	34		/* the program must be small: 4 children of it fit beside the system in core and swap */
#define	NPR	30
#define	NKID	4
#define	KB	1
#endif
struct map { unsigned m_sz, m_ad; };
struct map m[NHOLE];
struct pr {
	char stat, flag, r[14];
	unsigned addr;
	int size, wchan, textp, link, clktim;
#ifdef EM1024
	unsigned daddr, dsize, saddr, ssize;
#endif
};
struct pr p[NPR];
int fk, lim, nproc, kids[8], pp[8][2], rp[2], np;
unsigned map, ptab, cmap, smap;
char c;

kr(a, b, n)
unsigned a;
char *b;
{
	lseek(fk, (long)a, 0);
	read(fk, b, n);
}

kw(a, b, n)
unsigned a;
char *b;
{
	lseek(fk, (long)a, 0);
	write(fk, b, n);
}

lies(a, mm)
unsigned a;
struct map *mm;
{
	int i;

	kr(a, (char *)mm, (lim + 1) * sizeof *mm);
	for (i = 0; i <= lim && mm[i].m_sz; i++)
		;
	return (i);
}

/* append false holes of one unit at addresses no memory and no swap has, until the map holds lim of them; they are never
 * handed out (every request is larger) */
voll(a)
unsigned a;
{
	int n, i;

	n = lies(a, m);
	for (i = n; i < lim; i++) {
		m[i].m_sz = 1;
		m[i].m_ad = 0x6000 + 2 * i;
	}
	m[lim].m_sz = 0;
	m[lim].m_ad = 0;
	kw(a, (char *)m, (lim + 1) * sizeof m[0]);
	return (n);
}

/* the map: at most lim holes, sorted, apart -> holes */
pruefe(a)
unsigned a;
{
	int n, i;
	unsigned last;

	n = lies(a, m);
	if (n > lim || m[n].m_sz)
		printf("FAIL holes %d\n", n);
	for (i = 0, last = 0; i < n; i++) {
		if (m[i].m_ad < last || (i && m[i].m_ad == last))
			printf("FAIL order %d %u %u\n", i, m[i].m_ad, m[i].m_sz);
		last = m[i].m_ad + m[i].m_sz;
	}
	return (n);
}

/* no piece [a, a+n) of a living process lies in a hole of m (n holes) or in another piece */
struct { unsigned sa, sn; } st[NHOLE];
int ns;

stueck(a, n, holes)
unsigned a, n;
{
	int i;

	if (n == 0)
		return;
	for (i = 0; i < holes; i++)
		if (a < m[i].m_ad + m[i].m_sz && m[i].m_ad < a + n)
			printf("FAIL piece %u %u in hole %u %u\n", a, n, m[i].m_ad, m[i].m_sz);
	for (i = 0; i < ns; i++)
		if (a < st[i].sa + st[i].sn && st[i].sa < a + n)
			printf("FAIL piece %u %u over %u %u\n", a, n, st[i].sa, st[i].sn);
	st[ns].sa = a;
	st[ns++].sn = n;
}

bilanz()
{
	int i, holes;

	holes = pruefe(cmap);
	kr(ptab, (char *)p, nproc * sizeof p[0]);
	ns = 0;
	for (i = 1; i < nproc; i++) {
		if (p[i].stat == 0 || p[i].stat == 5 || (p[i].flag & 1) == 0)
			continue;
#ifdef EM1024
		stueck(p[i].addr, 16, holes);
		stueck(p[i].daddr, p[i].dsize, holes);
		stueck(p[i].saddr, p[i].ssize, holes);
#else
		stueck(p[i].addr, p[i].size, holes);
#endif
	}
	printf("balance holes %d pieces %d\n", holes, ns);
}

/* a child with `kb` KB of its own data that checks them when its pipe closes */
kind(i, kb)
{
	char *q;
	int j, n;

	pipe(pp[i]);
	if ((kids[i] = fork()) == 0) {
		for (j = 0; j <= i; j++)
			close(pp[j][1]);
		n = kb * 1024;
		q = sbrk(n);
		if ((int)q == -1) {
			printf("child %d sbrk errno %d\n", i, errno);
			write(rp[1], "x", 1);
			_exit(2);
		}
		for (j = 0; j < n; j++)
			q[j] = i + (j >> 8);
		write(rp[1], "r", 1);
		read(pp[i][0], &c, 1);
		for (j = 0; j < n; j++)
			if (q[j] != (char)(i + (j >> 8)))
				_exit(1);
		_exit(0);
	}
	read(rp[0], &c, 1);
	printf("child %d pid %d\n", i, kids[i]);
	fflush(stdout);
}

ende(i)
{
	int st, w;

	close(pp[i][1]);
	close(pp[i][0]);
	w = wait(&st);
	printf("child %d status %d\n", i, w == kids[i] ? st : -1);
	fflush(stdout);
}

#ifdef EM1024
/* switch the disk cache off (w: the kernel's table of addresses as ps reads it); the next disk request gives the pages back */
kcaus(w)
unsigned w;
{
	unsigned tab, kc, null;
	char buf[512];

	kr(w + 2 + 22 * 2, (char *)&tab, 2);
	kr(tab + 14 * 2, (char *)&kc, 2);
	null = 0;
	kw(kc, (char *)&null, 2);
	read(open("/dev/rrk0", 0), buf, 512);
}
#endif

main(argc, argv)
char **argv;
{
	unsigned w, leer[2], alt[2];
	int i, n, k, swap, st;
	long t;

	swap = strcmp(argv[1], "swap") == 0;
	map = atoi(argv[2]);
	lim = atoi(argv[3]);
	cmap = atoi(argv[4]);
	smap = atoi(argv[5]);
	fk = open("/dev/kmem", 2);
	kr(0x23C, (char *)&w, 2);
	kr(w + 2, (char *)&ptab, 2);
#ifdef EM1024
	nproc = 50;
#else
	nproc = 30;
#endif
	pipe(rp);
	printf("start lim %d\n", lim);
	fflush(stdout);
	if (!swap) {
		for (i = 0; i < NKID; i++)
			kind(i, KB);
		n = voll(map);
		printf("real holes %d full %d\n", n, pruefe(cmap));
		fflush(stdout);
		/* every other child ends: its pieces are new holes of their own */
		ende(1);
		ende(3);
		printf("holes now %d\n", pruefe(cmap));
		bilanz();
		kind(1, KB);
		kind(3, KB * 2);
		bilanz();
		for (i = 0; i < NKID; i++)
			ende(i);
	} else {
		/* children that have no room are swapped out: empty the core map for the forks */
#ifdef EM1024
		kcaus(w);	/* plan 71 C7: else the disk cache gives its pages back for the forks and nothing is swapped */
#endif
		kr(cmap, (char *)alt, 4);
		leer[0] = leer[1] = 0;
		for (i = 0; i < 3; i++) {
			pipe(pp[i]);
			kw(cmap, (char *)leer, 4);
			if ((kids[i] = fork()) == 0) {
				for (k = 0; k <= i; k++)
					close(pp[k][1]);
				read(pp[i][0], &c, 1);
				_exit(0);
			}
			if (i < 2) {
				kr(cmap, (char *)leer, 4);
				kw(cmap, (char *)alt, 4);
				leer[0] = leer[1] = 0;
			}
		}
		n = 0;
		kr(ptab, (char *)p, nproc * sizeof p[0]);
		for (i = 0; i < nproc; i++)
			if (p[i].stat && p[i].stat != 5 && (p[i].flag & 1) == 0)
				n++;
		printf("swapped %d\n", n);
		n = voll(map);
		printf("real holes %d full %d\n", n, pruefe(smap));
		fflush(stdout);
		kw(cmap, (char *)alt, 4);	/* the scheduler brings them in again */
		/* each child is brought in when it is woken: the image it had is freed, a hole of its own */
		for (i = 0; i < 3; i++)
			ende(i);
		printf("holes after %d\n", pruefe(smap));
	}
	/* the system goes on */
	for (i = 0; i < 10; i++) {
		if (fork() == 0)
			_exit(0);
		if (wait(&st) < 0 || st)
			break;
	}
	printf("again %d\nende\n", i);
	exit(0);
}
"""


@gast
@pytest.mark.parametrize("ziel", ZIELE)
def test_gast_karte(tmp_path, bauten, ziel):
    _need()
    k = _kern(bauten, ziel)
    text = KK_C if ziel == "em256" else "#define EM1024 1\n" + KK_C
    dateien = _uebersetzen(tmp_path, {"kk": text})
    cm, sm = k["adr"]["_coremap"], k["adr"]["_swapmap"]
    befehle = ["/mnt/kk core %d %d %d %d >/tmp/core 2>&1" % (cm, k["clim"], cm, sm),
               "/mnt/kk swap %d %d %d %d >/tmp/swap 2>&1" % (sm, k["slim"], cm, sm), "ps ax >/tmp/ps 2>&1"]
    t, log = _lauf(tmp_path, ziel, k, dateien, befehle, ["core", "swap", "ps"])
    for n in ("core", "swap"):
        a = t[n]
        assert "FAIL" not in a and a.rstrip().endswith("ende") and "again 10" in a, a
        assert not re.search(r"status [^0]", a), a
    lim = {"core": k["clim"], "swap": k["slim"]}
    for n in ("core", "swap"):
        assert re.search(r"real holes \d+ full %d\b" % lim[n], t[n]), t[n]
    assert re.search(r"swapped [1-9]", t["swap"]) and re.search(r"holes after \d+", t["swap"]), t["swap"]
    assert "panic" not in log, re.findall(r"panic.*", log)
    assert "core map full: memory lost" in log and "swap map full: swap space lost" in log, log[-3000:]
    # one message per map
    for m in ("core map full", "swap map full"):
        assert len(set(z for z in re.findall(r"(?m)^.*%s.*$" % m, log))) <= 2, m
