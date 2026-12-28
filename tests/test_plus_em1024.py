"""Plan 61 T5: the EM1024 kernel (gastbau.py --ziel em1024): memory map, export table, segments, wrong pairing, warm start.

  host    abs.s/bss.s of the target (tables below the end of the text, u window), the checks of the map, the EM256 files unchanged
  guest   test_gast_prozesse     10 children in core at once (more than the 4 segments of the EM256): export table, counters, mem line
          test_gast_em256        plus-p6 has no export table and runs the same program on em1024+mapper
          test_gast_paarung      the EM1024 kernel halts with a message on em256 and on em1024 without mapper
          test_gast_warmstart    start, machine reset, second start (tools/plus/mapprobe.py warm)
Guest tests need the emulator with the mapper (K1520EMU) and the CP/M tool chain.  The kernels are built in the guest on the
hard disk unless $K1520_PLUS_EM1024DIR holds <em1024>/{mutos_1216,lk} already.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import basisbau  # noqa: E402
import cpa_disk  # noqa: E402
import cpa_lauf  # noqa: E402
import emu  # noqa: E402
import gastbau  # noqa: E402
import mapprobe  # noqa: E402
import pfade  # noqa: E402
import seg0karte  # noqa: E402
from test_plus_cpa_lader import _need  # noqa: E402

gast = pytest.mark.gast
EM = "em1024+mapper"
XSEP = 0o40        # text.h: separate instruction space
MELDUNG = "no EM1024 with mapper, halt"


# ---------------------------------------------------------------------------------------------------------------- host

def test_tabellen_unter_dem_textende():
    assert seg0karte.unten("em256") == []
    u = seg0karte.unten("em1024")
    assert u == [("_buffers", 0x400, 48 * 512), ("_buf", 0x6400, 48 * 24), ("_inode", 0x6880, 100 * 74),
                 ("_proc", 0x8568, 50 * 36), ("_coremap", 0x8C70, 181 * 4), ("_swapmap", 0x8F44, 181 * 4), ("_mount", 0x9218, 10 * 6)]     # plan 71 C4, C6
    abs_s = seg0karte.abs_s_erzeugen(seg0karte.schalter(), ziel="em1024")
    sym = seg0karte.abs_symbole(abs_s)
    assert [sym[n] for n, _, _ in u] == [a for _, a, _ in u] and sym["_uslot"] == seg0karte.param("UWIN", "em1024")
    seg0karte.unten_pruefen(abs_s, 0x9038, "em1024")
    with pytest.raises(ValueError, match="behind the end of the text"):
        seg0karte.unten_pruefen(abs_s, 0x8000, "em1024")
    with pytest.raises(ValueError, match="not at"):
        seg0karte.unten_pruefen(abs_s.replace("%6880", "%6882"), 0x9038, "em1024")


def test_bss_je_ziel():
    c = seg0karte.schalter()
    alt = pfade.pfad("kernel", "plus", "bss.s").read_text()
    assert seg0karte.bss_s_fuer(c) == alt
    neu = seg0karte.bss_s_fuer(c, ziel="em1024")
    groesse = {m.group(1): int(m.group(2), 16) for m in re.finditer(r"(?m)^G\t(\w+)\tA\[%([0-9A-F]+) B\]", neu)}
    # plan 71 C4: proc, coremap and swapmap are in abs.s, behind the inodes
    assert not set(groesse) & {"_buf", "_buffers", "_inode", "LB1E0", "LB7FE", "LA120", "_proc", "_coremap", "_swapmap", "_mount"}
    assert groesse["_file"] == 800


def test_parameter_je_ziel():
    werte = lambda z: [seg0karte.param(n, z) for n in ("NBUF", "NINODE", "NFILE", "NPROC", "NSLOT", "USLBAS")]
    assert werte("em256") == [20, 50, 50, 30, 4, 0xEC00]
    assert werte("em1024") == [48, 100, 100, 50, 14, 0xD000]
    assert seg0karte.param("UWIN", "em1024") + 0x1000 <= seg0karte.block_start(seg0karte.schalter())


def test_u_seite_0_und_kerntext_nie_an_prozesse():
    """plan 68 M2, 71 C4: the kernel text and behind it the u page of process 0 lie at the start of block 1; startup() gives
    everything behind them to coremap; the build stops when both do not fit into the 64 KB"""
    t = pfade.pfad("kernel", "c", "machdep.c").read_text()
    assert "first = UCLICK0 + PGCL;" in t and "for (c = first; c < top; c += PGCL) {" in t
    assert (seg0karte.uclick0(0x9001), seg0karte.uclick0(0xF000)) == (0x1A0, 0x1F0)
    assert seg0karte.param("CMAPSIZ", "em1024") >= 100
    seg0karte.block1_pruefen(0xF000)
    with pytest.raises(ValueError, match="do not fit into block 1"):
        seg0karte.block1_pruefen(0xF002)


# ---------------------------------------------------------------------------------------------------------------- guest

OBEN_C = r"""/* plan 71 C4: children of 48 KB each, all in core, until one of them has a piece below click argv[1] in block 15 (where the
 * kernel text was before); its data piece is read through /dev/mem; every child checks its memory */
long lseek();
struct pr {
	char stat, flag, r[14];
	unsigned addr;
	int size, wchan, textp, link, clktim;
	unsigned daddr, dsize, saddr, ssize;
};
int fm, fk;
struct map { unsigned s, a; } cm[200];

/*
 * The disk cache (plan 71 C5) has the top pages of the memory, on a 1 MB board all of block 15: switch it off for good and
 * put its pages into coremap (they end where the free memory of the kernel ends).
 */
kcfrei()
{
	register i;
	unsigned w, tab, cmap, kc, k[4];

	lseek(fk, 0x23CL, 0);
	read(fk, (char *)&w, 2);
	lseek(fk, (long)(w + 2 + 22 * 2), 0);
	read(fk, (char *)&tab, 2);
	lseek(fk, (long)(tab + 10 * 2), 0);
	read(fk, (char *)&cmap, 2);
	lseek(fk, (long)(tab + 14 * 2), 0);
	read(fk, (char *)&kc, 2);
	lseek(fk, (long)kc, 0);
	read(fk, (char *)k, 8);		/* on, pages, sets, data */
	if (k[1] == 0)
		return;
	w = k[3];
	tab = k[1] * 16;
	k[1] = k[2] = 0;
	lseek(fk, (long)(kc + 2), 0);
	write(fk, (char *)&k[1], 4);
	for (i = 0; i < 198; i++) {
		lseek(fk, (long)(cmap + i * 4), 0);
		read(fk, (char *)&cm[i], 4);
		if (cm[i].s == 0)
			break;
	}
	if (i && cm[i - 1].a + cm[i - 1].s == w)
		cm[--i].s += tab;
	else {
		cm[i].a = w;
		cm[i].s = tab;
	}
	cm[++i].s = 0;
	cm[i].a = 0;
	lseek(fk, (long)cmap, 0);
	write(fk, (char *)cm, (i + 1) * 4);
}

main(argc, argv)
char **argv;
{
	int ready[2], go[2], i, j, n, st, gut, pid;
	unsigned w, ptab, grenze, a, l;
	long da;
	struct pr pr;
	char *p, c, feld[2];

	grenze = atoi(argv[1]);
	pipe(ready);
	pipe(go);
	fk = open("/dev/kmem", 2);
	fm = open("/dev/mem", 0);
	kcfrei();
	lseek(fk, 0x23CL, 0);
	read(fk, (char *)&w, 2);
	lseek(fk, (long)(w + 2), 0);
	read(fk, (char *)&ptab, 2);
	da = 0;
	for (n = 0; n < 20 && da == 0; n++) {
		if ((pid = fork()) == 0) {
			close(go[1]);
			p = sbrk(24576);
			sbrk(24576);
			for (j = 0; j < 24576; j++)
				p[j] = p[j + 24576] = getpid() + (j >> 8);
			write(ready[1], "r", 1);
			read(go[0], &c, 1);
			for (j = 0; j < 24576; j++)
				if (p[j] != (char)(getpid() + (j >> 8)) || p[j + 24576] != p[j])
					exit(1);
			exit(0);
		}
		read(ready[0], &c, 1);
		for (i = 0; i < 50; i++) {
			lseek(fk, (long)(ptab + i * sizeof pr), 0);
			read(fk, (char *)&pr, sizeof pr);
			if (pr.stat == 0 || (pr.flag & 1) == 0)
				continue;
			a = pr.daddr;
			l = pr.dsize;
			if (a < grenze && a + l > 0x0F00) {
				da = (long)(a > 0x0F00 ? a : 0x0F00) << 8;
				break;
			}
		}
	}
	printf("block15 %d children %d\n", da != 0, n);
	if (da) {
		i = read(fm, feld, 0);
		lseek(fm, da, 0);
		printf("devmem %d\n", read(fm, feld, 2) == 2);
	}
	lseek(fm, 0x10000L, 0);
	printf("text refused %d\n", read(fm, feld, 2));
	lseek(fm, 0xFFFFEL, 0);
	printf("top %d\n", read(fm, feld, 2));
	close(go[1]);
	gut = 0;
	while (wait(&st) != -1)
		if (st == 0)
			gut++;
	printf("good %d\n", gut == n);
}
"""


@gast
def test_gast_textblock(tmp_path, monkeypatch):
    """plan 71 C4: the instructions come from block 1.  Red with the kernel before (mutos_1216.plus-m8-em1024: block 15)."""
    _need()
    d = _kern(tmp_path, "em1024")
    seiten = (mapprobe.textlaenge(os.path.join(d, "lk")) + 0xFFF) >> 12
    haken = tmp_path / "haken.dbg"
    haken.write_text('keys r\ngscreen "login:" 600000000\ng 3000000\ndev emmap 0 all\nq\n')
    monkeypatch.setenv("MUTOS_CPA_HOOK", str(haken))
    _, _, log = _lauf(tmp_path / "idle", os.path.join(d, "mutos_1216"), ["sync"], [])
    holen = {int(m[1], 16): int(m[2], 16) for m in re.finditer(r"(?m)^ *I seg +0 off ([0-9A-F])000 -> Seite ([0-9A-F]{2}) .*V=1", log)}
    assert holen == {p: 0x10 + p for p in range(seiten)}, holen


@gast
def test_gast_block15(tmp_path):
    """plan 71 C4: block 15 is memory of processes from its first page on, /dev/mem reads it and refuses the text in block 1.
    Red with the kernel before."""
    _need()
    d = _kern(tmp_path, "em1024")
    grenze = 0x0F00 + ((mapprobe.textlaenge(os.path.join(d, "lk")) + 0xFFF) >> 12) * 16
    erg, aus, log = _lauf(tmp_path, os.path.join(d, "mutos_1216"),
                          ["cc -O -o /tmp/ob ob.c >/tmp/cc.log 2>&1", "/tmp/ob %d >/tmp/out 2>&1" % grenze], ["cc.log", "out"],
                          quellen={"ob.c": OBEN_C})
    t = _ausgabe(erg)
    assert not aus["haenger"], (aus["haenger"], t, log[-3000:])
    for zeile in ("block15 1", "devmem 1", "text refused -1", "top 2", "good 1"):
        assert zeile in t, (zeile, t, log[-2000:])

KVP_C = r"""/* argv[1] children in core at once, each with a pattern; the parent reads the export table, proc[] and the counters */
long lseek();
int n;		/* number of children */
int fd;
char feld[8192];

kread(a, b, n)
unsigned a;
char *b;
{
	lseek(fd, (long)a, 0);
	read(fd, b, n);
}

main(argc, argv)
char **argv;
{
	int ready[2], go[2], i, j, p, st, gut, rein, hoch, nproc, psize, t[11];
	unsigned w, tab, proc, a[2];
	long z[5];
	struct { char stat, flag, r[14]; unsigned addr; char s[10]; } pr;
	char c;

	n = atoi(argv[1]);
	pipe(ready);
	pipe(go);
	for (i = 0; i < n; i++)
		if (fork() == 0) {
			close(go[1]);
			for (j = 0; j < sizeof feld; j++)
				feld[j] = i * 7 + j + (j >> 8);
			write(ready[1], "r", 1);
			read(go[0], &c, 1);
			for (j = 0; j < sizeof feld; j++)
				if (feld[j] != (char)(i * 7 + j + (j >> 8)))
					exit(1);
			exit(0);
		}
	for (i = 0; i < n; i++)
		read(ready[0], &c, 1);
	sleep(2);
	fd = open("/dev/kmem", 0);
	kread(0x23C, (char *)&w, 2);
	kread(w + 2, (char *)&proc, 2);
	kread(w + 2 + 22 * 2, (char *)&tab, 2);
	nproc = 30;
	psize = sizeof pr;
	if (tab == 0)
		printf("table none\n");
	else {
		kread(tab, (char *)t, 22);
		if (t[0] >= 3)
			psize = t[9];
		printf("table %d uslb %x npage %d nproc %d ninode %d nfile %d nbuf %d ncnt %d\n",
		    t[0], t[1], t[2], t[3], t[4], t[5], t[6], t[7]);
		nproc = t[3];
		kread(t[8], (char *)z, sizeof z);
		printf("counters bread %ld bhit %ld dwrite %ld swout %ld swin %ld\n", z[0], z[1], z[2], z[3], z[4]);
	}
	rein = hoch = 0;
	for (i = 0; i < nproc; i++) {
		kread(proc + i * psize, (char *)&pr, sizeof pr);
		if (pr.stat && (pr.flag & 1)) {
			rein++;
			if ((pr.addr >> 8) > hoch)
				hoch = pr.addr >> 8;
		}
	}
	printf("incore %d maxseg %d\n", rein, hoch);
	close(go[1]);
	gut = 0;
	while ((p = wait(&st)) != -1)
		if (st == 0)
			gut++;
	printf("children %d good %d\n", n, gut);
}
"""
def befehle(n):
    return ["cc -O -o /tmp/kvp kvp.c >/tmp/cc.log 2>&1", "/tmp/kvp %d >/tmp/out 2>&1" % n]


_USR = []


@pytest.fixture(autouse=True)
def plus_c2(request, monkeypatch):
    """guest tests compile with the c2 of mutos-plus (basisbau.usr_em1024): the shipped c2 reads through a null pointer and dies
    in the gap below the stack of this kernel (plan 68 M2).  A MUTOS_USR_DISK set by the caller wins."""
    if not request.node.get_closest_marker("gast") or emu.fehlt():
        return
    if not _USR:
        with pytest.MonkeyPatch.context() as mp:          # usr_em1024() sets the environment: undo it after the call
            for n in ("MUTOS_USR_DISK", "MUTOS_USR_C2"):
                mp.setenv(n, os.environ.get(n, ""))
            _USR.append((basisbau.usr_em1024(tempfile.mkdtemp(prefix="em1024c2_")), os.environ.get("MUTOS_USR_C2", "")))
    monkeypatch.setenv("MUTOS_USR_DISK", _USR[0][0])
    monkeypatch.setenv("MUTOS_USR_C2", _USR[0][1])


def bau_umgebung():
    """environment of a gastbau.py run: without the usr disk of plus_c2 (the hard disk build takes its compiler from the
    checked-in builds and refuses MUTOS_USR_DISK)"""
    env = dict(os.environ)
    if env.get("MUTOS_USR_C2"):
        del env["MUTOS_USR_C2"], env["MUTOS_USR_DISK"]
    return env


def _kern(tmp_path, var):
    """-> folder with mutos_1216 and lk of the EM1024 kernel `var` (em1024)"""
    ort = os.environ.get("K1520_PLUS_EM1024DIR")
    if ort and os.path.isfile(os.path.join(ort, var, "mutos_1216")):
        return os.path.join(ort, var)
    d = tmp_path / ("bau_" + var)
    r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "plus" / "gastbau.py"), "bauen", "--arbeit", str(d), "--ziel", "em1024"]
                       + (["--var", var] if var != "em1024" else []), capture_output=True, text=True, timeout=3600, env=bau_umgebung())
    if r.returncode == 77:
        pytest.skip(r.stdout[-300:])
    assert r.returncode == 0, r.stdout[-2000:]
    shutil.rmtree(d / "platte", ignore_errors=True)
    return str(d)


def _lauf(tmp_path, kern, befehle, rueck, em=EM, quellen=None, ausfuehrbar=(), frist=3_000_000_000):
    arbeit = str(tmp_path / "lauf")
    os.makedirs(arbeit, exist_ok=True)
    with open(kern, "rb") as f:
        platte = cpa_disk.bootdiskette(arbeit, kernel=f.read())
    aus = {}
    erg = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [quellen or {"kvp.c": KVP_C}], befehle, rueck, boot_hfe=platte,
                        ausgabe=aus, schirm=True, em=em, haenger=True, frist=frist, ausfuehrbar=ausfuehrbar)
    with open(aus["log"], errors="replace") as f:
        return erg, aus, f.read()


def _ausgabe(erg):
    return (erg.get("out") or b"").decode("latin-1")


@gast
def test_gast_prozesse(tmp_path):
    _need()
    erg, aus, log = _lauf(tmp_path, os.path.join(_kern(tmp_path, "em1024"), "mutos_1216"), befehle(10), ["cc.log", "out"])
    t = _ausgabe(erg)
    assert not aus["haenger"], (aus["haenger"], t, log[-3000:])
    m = re.search(r"(?m)^\s*\|mem = (\d+) MUTOS-PLUS \S+ \d EM1024", log)
    assert m and 800000 < int(m.group(1)) < 983040, log[-3000:]       # 15 segments less u page 0, kernel text and disk cache
    assert "table 4 uslb C npage %d nproc 50 ninode 100 nfile 100 nbuf 48 ncnt 8" % (int(m.group(1)) // 4096) in t, t
    m = re.search(r"incore (\d+) maxseg (\d+)", t)
    assert m and int(m.group(1)) >= 12 and 1 <= int(m.group(2)) <= 15, t             # sh + parent + 10 children
    z = re.search(r"counters bread (\d+) bhit (\d+) dwrite (\d+) swout (\d+) swin (\d+)", t)
    assert z and 0 < int(z.group(2)) <= int(z.group(1)) and int(z.group(3)) > 0 and z.group(4) == z.group(5) == "0", t
    assert "children 10 good 10" in t, t


def mapper_soll(seiten, upage=None, teile=None, text=None):
    """all 512 entries of context 0 (plan 68 M2) while the process with the u page `upage` runs (None = process 0: the page behind the kernel text in block 1); teile =
    (daddr, dsize, saddr, ssize) of its pieces in clicks, text = (x_caddr, x_size, x_flag) of its shared text (plan 68 M3:
    read only; E810 below the data in both tables, E811 = XSEP alone in the instruction table), seiten = pages of the kernel
    text -> (I/D, segment, page) -> (physical page, V, W, X)"""
    soll = {}
    if upage is None:
        upage = 0x10 + seiten
    d, pd, s, ps = teile or (0, 0, 0, 0)
    pd, ps = pd >> 4, ps >> 4
    xc, pt, xflag = text or (0, 0, 0)
    pt >>= 4
    sep = bool(xflag & XSEP)
    db = 0 if sep else pt
    for i in "ID":
        for g in range(16):
            for p in range(16):
                e = (0, 0, 0, 0)
                if g == 0 and i == "D":
                    e = (upage, 1, 1, 0) if p == 15 else (p, 1, 1, 0)       # plan 68 K0: system data 1:1, page F the u page
                elif g == 0:
                    e = (0x10 + p, 1, 0, 0) if p < seiten else e           # kernel text
                elif g == 1 and i == "I" and sep:
                    e = ((xc >> 4) + p, 1, 0, 0) if p < pt else e          # separate instruction space: the text
                elif g == 1 and p < db:
                    e = ((xc >> 4) + p, 1, 0, 0)                           # shared text in the one address space
                elif g == 1 and p < db + pd:
                    e = ((d >> 4) + p - db, 1, 1, 0)                       # data of the running process
                elif g == 1 and p >= 16 - ps:
                    x = 1 if i == "D" and p == 16 - ps and db + pd + ps < 15 else 0   # warning page of the stack
                    e = ((s >> 4) + p - (16 - ps), 1, 1, x)
                soll[i, g, p] = e
    return soll


@gast
def test_gast_mappertabelle(tmp_path, monkeypatch):
    """plan 68 K0/M1: the table of context 0 of the idle kernel at the login prompt (process 0 is current), all 512 entries"""
    _need()
    d = _kern(tmp_path, "em1024")
    haken = tmp_path / "haken.dbg"
    haken.write_text('keys r\ngscreen "login:" 600000000\ng 3000000\ndev emmap 0 all\nq\n')
    monkeypatch.setenv("MUTOS_CPA_HOOK", str(haken))
    _, _, log = _lauf(tmp_path, os.path.join(d, "mutos_1216"), ["sync"], [])
    ist = {(m[1], int(m[2]), int(m[3], 16)): (int(m[4], 16), int(m[5]), int(m[6]), int(m[7]))
           for m in re.finditer(r"(?m)^ *([ID]) seg +(\d+) off ([0-9A-F])000 -> Seite ([0-9A-F]{2}) .*V=(\d) W=(\d) X=(\d)", log)}
    assert len(ist) == 512, log[-3000:]
    soll = mapper_soll((mapprobe.textlaenge(os.path.join(d, "lk")) + 0xFFF) >> 12)
    # page D of segment 0 is the window of uwin(): after the boot it shows the u page last looked at, any page of coremap
    fenster = ("D", 0, 13)
    assert ist[fenster][1:] == (1, 1, 0) and (ist[fenster][0] == 13 or 0x10 <= ist[fenster][0] < 0x100), ist[fenster]
    soll[fenster] = ist[fenster]
    falsch = {k: (ist[k], soll[k]) for k in soll if ist[k] != soll[k]}
    assert not falsch, "%d entries differ (is, should): %r" % (len(falsch), sorted(falsch.items())[:20])


@gast
def test_gast_em256(tmp_path):
    """the EM256 kernel on the big board: no export table, 4 segments"""
    _need()
    k = os.environ.get("K1520_PLUS_KERNEL") or str(PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut" / "mutos_1216.plus-p6")
    if not os.path.isfile(k):
        pytest.skip("plus-p6 missing")
    erg, aus, log = _lauf(tmp_path, k, befehle(4), ["out"])
    t = _ausgabe(erg)
    assert "mem = 196608" in log and "table none" in t and "children 4 good 4" in t and not aus["haenger"], (t, log[-3000:])


@gast
@pytest.mark.parametrize("em", ["em256", "em1024"])
def test_gast_paarung(tmp_path, monkeypatch, em):
    _need()
    k = os.path.join(_kern(tmp_path, "em1024"), "mutos_1216")
    haken = tmp_path / "haken.dbg"
    haken.write_text('keys r\ngscreen "%s" 600000000\ng 100000000\nscreen\nq\n' % MELDUNG)
    monkeypatch.setenv("MUTOS_CPA_HOOK", str(haken))
    _, _, log = _lauf(tmp_path, k, ["sync"], [], em=em)
    assert "screen matched" in log[log.rindex('gscreen "%s"' % MELDUNG):], log[-3000:]
    assert "login:" not in log[log.rindex("screen matched"):], log[-3000:]


@gast
def test_gast_warmstart(tmp_path, monkeypatch):
    _need()
    d = _kern(tmp_path, "em1024")
    monkeypatch.setenv("MUTOS_CPA_HOOK", "")
    a = argparse.Namespace(kernel=os.path.join(d, "mutos_1216"), lk=os.path.join(d, "lk"), arbeit=str(tmp_path / "warm"),
                           fuellen=4711, ohne_wache=True, em=mapprobe.EM)
    assert mapprobe.warm(a)
