"""Plan 61 T6: one ps and one pstat for both kernels, kstat for the counters of the EM1024 kernel.

  host    the checked-in builds of ps, pstat (tools/userspace/pipeline.py FERTIG) and kstat belong to the sources
  guest   test_gast_ps[em1024]   the new programs on the EM1024 kernel: 11 processes in core at once, more than 50 inodes in use,
                                 compared with what the load program started and with a dump of segment 0; the old ps and pstat
                                 of the cmd disk are wrong there (control); kstat against the dump and in front of a command
          pstat -t and pstat -u (own u area and slots) against the dump on all kernels; an export table of another version
                                 (written into the running EM1024 kernel) makes ps, pstat and kstat stop with a message
          test_gast_ps[em256, original]  the same programs on plus-p6 and on the original kernel (no export table, processes
                                 swapped out), kstat says so and ends with status 1
Guest tests need the emulator (K1520EMU) and the CP/M tool chain; $K1520_PLUS_EM1024DIR/em1024/{mutos_1216,lk} saves the
kernel build.
"""
import os
import re
import struct
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import cpa_disk  # noqa: E402
import cpa_lauf  # noqa: E402
import erg  # noqa: E402
import gastbau  # noqa: E402
import pipeline  # noqa: E402
from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_em1024 import _kern, plus_c2  # noqa: E402,F401

gast = pytest.mark.gast

KVS_C = r"""/* kvs n f: n children exec "kvs c <i> <f>", hold f files open each and pause; kvs prints them and ends */
#include <stdio.h>
struct st { int dev, ino; char x[40]; } sb;
char name[32], a[8], b[8];

num(p, v)
char *p;
{
	if (v >= 10)
		*p++ = '0' + v / 10;
	*p++ = '0' + v % 10;
	*p = 0;
}

main(argc, argv)
char **argv;
{
	int ready[2], i, j, n, f, fd, pid;
	char c;

	if (argv[1][0] == 'c') {
		n = atoi(argv[2]);
		f = atoi(argv[3]);
		for (j = 0; j < f; j++) {
			sprintf(name, "/tmp/f%d.%d", n, j);
			fd = creat(name, 0644);
			fstat(fd, &sb);
			printf("file %d %d\n", n, sb.ino);
		}
		fflush(stdout);
		write(9, "r", 1);
		close(9);
		for (;;)
			pause();
	}
	n = atoi(argv[1]);
	pipe(ready);
	dup2(ready[1], 9);
	close(ready[1]);
	for (i = 0; i < n; i++) {
		num(a, i);
		num(b, atoi(argv[2]));
		if ((pid = fork()) == 0) {
			close(ready[0]);
			execl("/tmp/kvs", "kvs", "c", a, b, 0);
			exit(1);
		}
		printf("child %d %d\n", i, pid);
		fflush(stdout);
	}
	close(9);
	for (i = 0; i < n; i++)
		if (read(ready[0], &c, 1) != 1)
			exit(1);
	printf("ready\n");
}
"""

# writes the version of the export table of the running kernel (only the EM1024 kernel has one)
KVER_C = r"""main(argc, argv)
char **argv;
{
	int fd, v;
	unsigned w, p;
	long lseek();

	v = atoi(argv[1]);
	fd = open("/dev/kmem", 2);
	lseek(fd, (long)0x23C, 0);
	read(fd, (char *)&w, 2);
	lseek(fd, (long)(unsigned)(w + 2 + 22 * 2), 0);
	read(fd, (char *)&p, 2);
	if (p == 0)
		exit(1);
	lseek(fd, (long)p, 0);
	if (write(fd, (char *)&v, 2) != 2)
		exit(1);
}
"""

# EM1024 (plan 68 M2): the u page of a process is any page of coremap, so its address is only known at run time: `kpu k` looks up
# the process of child k of kvs in the export table and runs `pstat -u <address of its u area> /dev/mem`
KPU_C = r"""#include <stdio.h>
long lseek();
char zeile[40], adr[12];

main(argc, argv)
char **argv;
{
	FILE *f;
	int i, k, nr, pid, fd;
	unsigned w, tab, proct, t[11], pr[18];

	k = atoi(argv[1]);
	pid = 0;
	f = fopen("/tmp/kvs.log", "r");
	while (fgets(zeile, sizeof zeile, f) != NULL)
		if (strncmp(zeile, "child ", 6) == 0 && atoi(zeile + 6) == k) {
			for (i = 6; zeile[i] != ' '; i++)
				;
			pid = atoi(zeile + i + 1);
		}
	fd = open("/dev/kmem", 0);
	lseek(fd, (long)0x23C, 0);
	read(fd, (char *)&w, 2);
	lseek(fd, (long)(unsigned)(w + 2), 0);
	read(fd, (char *)&proct, 2);
	lseek(fd, (long)(unsigned)(w + 2 + 22 * 2), 0);
	read(fd, (char *)&tab, 2);
	lseek(fd, (long)tab, 0);
	read(fd, (char *)t, 22);
	for (i = 0; i < t[3]; i++) {
		lseek(fd, (long)(unsigned)(proct + i * t[9]), 0);
		read(fd, (char *)pr, sizeof pr);
		if (pid && pr[6] == pid) {
			sprintf(adr, "%lx", ((long)pr[8] + t[1]) << 8);
			execl("./pstat", "pstat", "-u", adr, "/dev/mem", 0);
		}
	}
	printf("kpu: no process of child %d (pid %d)\n", k, pid);
}
"""
KINDER_PU = (0, 5)          # the children whose u areas are read this way
# u areas read with `pstat -u` through /dev/kmem on the other kernels: slots (base + segment * 400H)
SLOTS = {"em256": {1: 0xF000, 2: 0xF400}, "original": {1: 0xF000, 2: 0xF400}}
# name of the case -> (board, children, files per child)
FAELLE = {"em1024": ("em1024+mapper", 10, 6), "em256": ("em256", 6, 3), "original": ("em256", 6, 3)}
TMPDEV = 4 * 256 + 0          # i_dev of /tmp: /dev/rk0
RUECK = ["cc.log", "kvs.log", "ps", "pp", "pi", "pf", "ks", "ksc", "ops", "opi", "pt", "pu", "pu1", "pu2", "vps", "vpp", "vks", "vnach"]


def test_eingecheckte_baufassungen():
    for n in pipeline.FERTIG:
        assert pipeline.fertig_lesen(n)[:2] == b"\xe8\x07", n        # a.out magic 0xE807
    assert erg.fertig_stand("kstat") == "aktuell"


def _programme(tmp_path):
    q = dict(gastbau.ps_programme())
    with open(erg.pfad("kstat", erg.FERTIG, "kstat.bin"), "rb") as f:
        q["kstat"] = f.read()
    alt = gastbau._cmd_programme(str(tmp_path), ("ps", "pstat"))
    q["oldps"], q["oldpstat"], q["kvs.c"] = alt["ps"], alt["pstat"], KVS_C
    return q


def _lauf(tmp_path, monkeypatch, fall):
    """-> ({result file: text}, segment 0 after the last command, debugger log)"""
    em, n, f = FAELLE[fall]
    arbeit = str(tmp_path / "lauf")
    os.makedirs(arbeit, exist_ok=True)
    kern = None
    if fall == "em1024":
        kern = os.path.join(_kern(tmp_path, "em1024"), "mutos_1216")
    elif fall == "em256":
        kern = os.environ.get("K1520_PLUS_KERNEL") or str(PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut" / "mutos_1216.plus-p6")
        if not os.path.isfile(kern):
            pytest.skip("plus-p6 missing")
    daten = None
    if kern:
        with open(kern, "rb") as fh:
            daten = fh.read()
    platte = cpa_disk.bootdiskette(arbeit, kernel=daten)
    if fall == "em1024":
        fremd = "cc -O -o /tmp/kpu kpu.c >>/tmp/cc.log 2>&1; " + "; ".join(
            "/tmp/kpu %d >/tmp/pu%d 2>&1" % (k, i + 1) for i, k in enumerate(KINDER_PU))
    else:
        slot = sorted(SLOTS[fall].values())
        fremd = "pstat -u %X >/tmp/pu1 2>&1; pstat -u %X >/tmp/pu2 2>&1" % tuple(slot)
    befehle = ["cc -O -o /tmp/kvs kvs.c >/tmp/cc.log 2>&1", "/tmp/kvs %d %d >/tmp/kvs.log 2>&1" % (n, f),
               "ps >/tmp/ps", "pstat -p >/tmp/pp", "pstat -i >/tmp/pi", "pstat -f >/tmp/pf",
               "pstat -t >/tmp/pt 2>&1", "pstat -u FC00 >/tmp/pu 2>&1",
               fremd,
               "oldps >/tmp/ops; oldpstat -i >/tmp/opi", "kstat cat /etc/passwd >/dev/null 2>/tmp/ksc",
               "kstat >/tmp/ks 2>&1"]
    if fall == "em1024":                  # another version of the export table; restored before the dump
        befehle[-2:-2] = ["cc -O -o /tmp/kver kver.c >>/tmp/cc.log 2>&1", "/tmp/kver 9",             # 1 to 4 are known (plan 68 M1..M3)
                          "ps >/tmp/vps 2>&1 || ls /etc/init >>/tmp/vps; pstat -p >/tmp/vpp 2>&1 || ls /etc/init >>/tmp/vpp",
                          "kstat >/tmp/vks 2>&1 || ls /etc/init >>/tmp/vks", "/tmp/kver 4", "pstat -p >/tmp/vnach 2>&1"]
    orig = cpa_lauf.skript

    def mit_abzug(a, d, b, frist, schirm=False):
        text, nr = orig(a, d, b, frist, schirm)
        z = text.split("\n")
        i = next(i for i, s in enumerate(z) if s.startswith("keys cd\\s/;sync;"))
        z.insert(i, "save %s/seg0.bin em:00000 65536" % a)
        return "\n".join(z), nr

    monkeypatch.setattr(cpa_lauf, "skript", mit_abzug)
    q = _programme(tmp_path)
    q["kver.c"] = KVER_C
    q["kpu.c"] = KPU_C
    aus = {}
    erg_ = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [q], befehle, RUECK, boot_hfe=platte, ausfuehrbar=[k for k in q if not k.endswith(".c")],
                         ausgabe=aus, schirm=True, em=em, haenger=True, frist=3_000_000_000)
    with open(aus["log"], errors="replace") as fh:
        log = fh.read()
    t = {k: (v or b"").decode("latin-1") for k, v in erg_.items()}
    assert not aus["haenger"], (aus["haenger"], t, log[-3000:])
    with open(os.path.join(arbeit, "boot", "seg0.bin"), "rb") as fh:
        return t, fh.read(), log


class Abzug:
    """the kernel tables in a dump of segment 0"""

    def __init__(self, d):
        self.d = d
        w = self.wort(0x23C)
        self.nl = [self.wort(w + 2 + 2 * i) for i in range(29)]
        p = self.nl[22]
        self.export = struct.unpack(">hHhhhhhhH", d[p:p + 18]) if p else None
        _, _, _, self.nproc, self.ninode, self.nfile = self.export[:6] if p else (0, 0, 0, 30, 50, 50)
        # size of struct proc: export version 3 (plan 68 M2) carries it behind the address of the counters
        assert p == 0 or self.export[0] in (1, 2, 3, 4), self.export
        self.psize = self.wort(p + 18) if p and self.export[0] in (3, 4) else 28

    def wort(self, a):
        return struct.unpack(">H", self.d[a:a + 2])[0]

    def proc(self):
        """{pid: (address of the entry, p_flag, p_addr)}"""
        r = {}
        for i in range(self.nproc):
            a = self.nl[0] + self.psize * i
            if self.d[a]:
                r[self.wort(a + 12)] = (a, self.d[a + 1], self.wort(a + 16))
        return r

    def inode(self):
        """{address: (count, i_number, i_dev)} of the entries in use"""
        return {a: (self.d[a + 1], self.wort(a + 4), self.wort(a + 2)) for a in (self.nl[18] + 74 * i for i in range(self.ninode)) if self.d[a + 1]}

    def datei(self):
        """{address: (count, address of the inode)}"""
        return {a: (self.d[a + 1], self.wort(a + 2)) for a in (self.nl[1] + 8 * i for i in range(self.nfile)) if self.d[a + 1]}

    def zaehler(self):
        return struct.unpack(">5l", self.d[self.export[8]:self.export[8] + 20])


def _ps_kinder(text):
    """{child number: (pid, in core, tty)} of the lines of `ps` that name a child with its command line and a readable time.
    ps prints the tty in the first column only where it changes; `*` behind the three letters of the status = in core."""
    r, tty = {}, None
    for z in text.splitlines():
        if z[:1] != " ":
            tty = z[:1]
        m = re.search(r"\s(\d+) ([A-Za-z]{3})([* ]).*\s\d+k\s+\d+:\d\d .*?kvs c (\d+) \d+\s*$", z)
        if m:
            r[int(m.group(4))] = (int(m.group(1)), m.group(3) == "*", tty)
    return r


def _tabelle(text, kopf):
    z = text.splitlines()
    i = next(i for i, s in enumerate(z) if s.startswith(kopf))
    return [s for s in z[i + 1:] if s.strip()]


@gast
@pytest.mark.parametrize("fall", ["em1024", "em256", "original"])
def test_gast_ps(tmp_path, monkeypatch, fall):
    _need()
    _, n, f = FAELLE[fall]
    t, dump, log = _lauf(tmp_path, monkeypatch, fall)
    a = Abzug(dump)
    pids = {int(i): int(p) for i, p in re.findall(r"(?m)^child (\d+) (\d+)", t["kvs.log"])}
    inos = {int(i) for _, i in re.findall(r"(?m)^file (\d+) (\d+)", t["kvs.log"])}
    assert len(pids) == n and len(inos) == n * f and "ready" in t["kvs.log"], t["kvs.log"]

    # ps: every child with its command line and pid; `*` = in core, as the process table says
    kinder, proc = _ps_kinder(t["ps"]), a.proc()
    assert {i: k[0] for i, k in kinder.items()} == pids, t["ps"]
    assert {k[2] for k in kinder.values()} == {"C"}, t["ps"]                # u_ttyp, u_ttyd from the u slot
    drin = [i for i, k in kinder.items() if k[1]]
    assert drin == [i for i in kinder if proc[pids[i]][1] & 5], (t["ps"], proc)

    # pstat -p: the entries of the children as in the dump
    pp = {int(s.split()[0], 16): s for s in _tabelle(t["pp"], " LOC")}
    for p in pids.values():
        adr = proc[p][0]
        assert re.match(r"%4X.{%d}%4d" % (adr, 2 + 3 + 3 + 5 + 3 + 3 + 3 + 3 + 4, p), pp[adr]), (pp[adr], p)

    # pstat -i: all inodes of the held files, at the places the dump shows
    inode = a.inode()
    pi = {int(s[:4], 16): (int(s[11:15]), int(s[22:28]), int(s[15:18]) * 256 + int(s[19:22])) for s in _tabelle(t["pi"], " LOC")}
    soll = {adr: v for adr, v in inode.items() if v[1] in inos and v[2] == TMPDEV}      # the files in /tmp
    assert len(soll) == n * f and {adr: v for adr, v in pi.items() if adr in soll} == soll, (t["pi"], soll)
    assert int(t["pi"].split()[0]) == len(pi)

    # pstat -f: the file table entries of these inodes
    pf = {int(s.split()[0], 16): int(s.split()[-2], 16) for s in _tabelle(t["pf"], " LOC")}
    inof = set(soll)
    soll = {adr: v[1] for adr, v in a.datei().items() if v[1] in inof}
    assert len(soll) == n * f and {k: v for k, v in pf.items() if k in soll} == soll, t["pf"]

    # pstat -t: the number of lines of the kernel, the console is open and belongs to the process group of the dump
    nkl = a.wort(a.nl[3])
    zeilen = _tabelle(t["pt"], " # RAW")
    assert t["pt"].split()[:2] == [str(nkl), "terminals"] and len(zeilen) == nkl > 0, t["pt"]
    assert "O" in zeilen[0][30:-4] and int(zeilen[0].split()[-1]) == 2, zeilen

    # pstat -u: the own u area, and those of other processes: procp is the entry of the process that owns it in the dump
    assert re.search(r"(?m)^comm pstat\s*$", t["pu"]) and "user structure at FC00" in t["pu"], t["pu"]
    if fall == "em1024":
        for datei, k in zip(("pu1", "pu2"), KINDER_PU):
            eintrag, _, upage = proc[pids[k]]
            assert "user structure at %X" % ((upage + a.export[1]) << 8) in t[datei], (t[datei], upage)
            assert "procp %X\n" % eintrag in t[datei] and re.search(r"(?m)^comm kvs\s*$", t[datei]), (t[datei], eintrag)
    else:
        for datei, (seg, adr) in zip(("pu1", "pu2"), sorted(SLOTS[fall].items())):
            assert "user structure at %X" % adr in t[datei], t[datei]
            eigner = [v[0] for p, v in proc.items() if v[2] == seg << 8 and v[1] & 1 and p in pids.values()]
            if eigner:                        # a child holds this segment from the start to the dump (paused)
                assert "procp %X\n" % eigner[0] in t[datei] and re.search(r"(?m)^comm kvs\s*$", t[datei]), (t[datei], eigner)
    if fall == "em1024":                  # no echo on the MUTOS root: `/etc/init` behind the message = the program failed
        assert t["vps"].splitlines() == ["ps: unknown export table of the kernel", "/etc/init"], t["vps"]
        assert t["vpp"].splitlines() == ["pstat: unknown export table of the kernel", "/etc/init"], t["vpp"]
        assert t["vks"].splitlines() == ["kstat: unknown export table of the kernel", "/etc/init"], t["vks"]
        assert "processes" in t["vnach"], t["vnach"]

    if fall == "em1024":
        mem = int(re.search(r"mem = (\d+) ", log).group(1))
        assert a.export[:3] == (4, 0x0C, mem // 4096) and len(drin) == n and len(pi) > 50, (a.export, len(drin), len(pi))
        assert max(proc[p][2] >> 8 for p in pids.values()) >= 4       # beyond the 4 segments of the EM256
        # control: the programs of the cmd disk know four u slots and 50 inodes
        old = _ps_kinder(t["ops"])
        assert {i: (k[0], k[2]) for i, k in old.items()} != {i: (p, "C") for i, p in pids.items()}, t["ops"]
        assert int(t["opi"].split()[0]) <= 50 < len(pi), t["opi"]
        # kstat: the totals just before the dump; the difference around a command
        z = [int(x) for x in re.findall(r"(?m)^[a-z ]+?\s+(\d+)", t["ks"])]
        d = a.zaehler()
        # plan 71 C5: behind the five counters of the buffer cache the three of the disk cache and its size in pages
        assert len(z) == 9 and all(x <= y <= x + 200 for x, y in zip(z[:5], d)) and 0 < z[1] <= z[0], (z, d)
        assert 0 < z[6] <= z[5] and z[8] > 0 and re.search(r"(?m)^disk cache +\d+ pages on$", t["ks"]), t["ks"]
        assert re.search(r"cache hits\s+\d+\s+\d+%", t["ks"]), t["ks"]
        k = [int(x) for x in re.findall(r"(?m)^[a-z ]+?\s+(\d+)", t["ksc"])]
        assert len(k) == 9 and 0 < k[0] < z[0] // 2, t["ksc"]
    else:
        assert a.export is None and len(drin) < n, (a.export, drin)          # some children are swapped out
        assert t["ks"].strip() == "kstat: this kernel exports no counters", t["ks"]
        assert t["ksc"].strip() == "kstat: this kernel exports no counters", t["ksc"]
