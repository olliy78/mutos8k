"""Plan 68 M1: the EM1024 kernel with the user always in segment 1 and the u page switched by the mapper (mutos-plus/doc/em1024.md).

  host    the parameters (text in block 1, window page), the code of the segment test (z8kdis)
  guest   test_gast_wechsel       many processes, deep recursion, pipes and disk I/O keep u area and kernel stack; controls
                                  --var ufest (the u page is not switched)
          test_gast_tabelle       at several moments the table of context 0 follows the running process: (D,0,F) its u page,
                                  segment 1 its segment, everything else of user mode invalid
          test_gast_fremdsegment  a program switches to segmented mode and reads other segments: SIGSEG; controls --var seg2offen
                                  and --var winoffen (copy windows left open)
          test_gast_efault        kernel --var invpage (page 7 of the user segment invalid): EFAULT from system calls, SIGSEG from the
                                  program, the system goes on
          test_gast_core_ptrace   core file (u area, data, stack), ptrace (peek, poke, u area), /dev/mem through the copy window
Guest tests need the emulator with the mapper and SEGSEL of plan 68 M0 (K1520EMU) and the CP/M tool chain.  The kernels are built in
the guest on the hard disk unless $K1520_PLUS_EM1024DIR holds <em1024|sigfcw|ufest|seg2offen|winoffen|invpage>/{mutos_1216,lk} already.
"""
import os
import re
import struct
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import cpa_disk  # noqa: E402
import cpa_lauf  # noqa: E402
import emu  # noqa: E402
import gastbau  # noqa: E402
import seg0karte  # noqa: E402
from test_plus_cpa_lader import _need  # noqa: E402
from test_plus_em1024 import EM, _kern, _lauf, mapper_soll, plus_c2  # noqa: E402,F401

gast = pytest.mark.gast
TEXTCL = seg0karte.param("TEXTCL", "em1024")


# ---------------------------------------------------------------------------------------------------------------- host

def test_parameter():
    # plan 68 M2: no fixed process segments any more; 71 C4: the text and the u page of process 0 in block 1
    assert (TEXTCL, seg0karte.param("PGCL", "em1024"), seg0karte.param("UWIN", "em1024")) == (0x0100, 16, 0xB000)
    seg0karte.fenster_pruefen(0xC000)          # plan 69: the data start behind the window page
    with pytest.raises(ValueError, match="window"):
        seg0karte.fenster_pruefen(0xBFFF)


def test_asm_varianten_passen():
    """every control of the MMU module finds its line exactly once"""
    text = gastbau.pfade.pfad("kernel", "plus", "mapinit.s").read_text()
    for name, ersetze in gastbau.ASM_VARIANTEN.items():
        for alt, _ in ersetze:
            assert text.count(alt) == 1, (name, alt)


# the code of the segment test (SEG_C): nonsegmented, sigret switches the FCW to segmented normal mode, then read @rr2
CODE = [0x2102, 0x0200, 0x2103, 0x0000, 0x210F, 0x0000, 0x7F00, 0x2121, 0x0B01, 0x5A5A, 0xEE03, 0x2100, 0x0000, 0x7F01, 0x2100,
        0x0001, 0x7F01]


def test_code_des_segmenttests(tmp_path):
    if emu.fehlt():
        pytest.skip("emulator missing")
    f = tmp_path / "code.bin"
    f.write_bytes(struct.pack(">%dH" % len(CODE), *CODE))
    r = emu.tool("z8kdis", "--entry", "0", "--entry", "1c", str(f), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-500:]
    z = [s[28:].strip() for s in r.stdout.splitlines() if re.match(r"00[0-9A-F]{2}  ", s)]
    assert z == ["LD R2,#%0200", "LD R3,#%0000", "LD R15,#%0000", "SC #%00", "LD R1,@R2", "CP R1,#%5A5A", "JR NZ,L001C",
                 "LD R0,#%0000", "SC #%01", "LD R0,#%0001", "SC #%01"], r.stdout


# ---------------------------------------------------------------------------------------------------------------- guest programs

WECHSEL_C = r"""/* n children: deep recursion, pipe sleeps and disk I/O, then they check their own locals, u area (pid, umask, cwd) */
#define TIEF 6
#define RUNDEN 6
char feld[1000];
int go[2], ready[2], an[16];		/* a token pipe per child: a fast child must not eat the others' tokens */
int ich;

fehler(n)		/* say which check failed: the parent hangs in read() when one child leaves early */
{
	char b[32];

	sprintf(b, "E%d child %d;", n, ich);
	write(2, b, strlen(b));
	sync();
	exit(n);
}

tief(t, wert)
{
	int lokal[24];
	register i;
	char c;

	for (i = 0; i < 24; i++)
		lokal[i] = wert * 31 + i + t * 257;
	if (t > 0)
		tief(t - 1, wert);
	else
		runden(wert);
	for (i = 0; i < 24; i++)
		if (lokal[i] != wert * 31 + i + t * 257)
			fehler(3);
}

runden(wert)
{
	char puf[512], name[32];
	register i, r;
	int fd;

	sprintf(name, "/tmp/w%d", wert);
	for (r = 0; r < RUNDEN; r++) {
		for (i = 0; i < 512; i++)
			puf[i] = wert + r + i;
		fd = creat(name, 0666);
		if (fd < 0 || write(fd, puf, 512) != 512)
			fehler(4);
		close(fd);
		for (i = 0; i < 512; i++)
			puf[i] = 0;
		fd = open(name, 0);
		if (fd < 0 || read(fd, puf, 512) != 512)
			fehler(5);
		close(fd);
		for (i = 0; i < 512; i++)
			if (puf[i] != (char)(wert + r + i))
				fehler(6);
		if (umask(wert) != wert || getpid() != ich)
			fehler(7);
		if (write(ready[1], "r", 1) != 1)	/* sleeps deep in the kernel stack until the token comes back */
			fehler(8);
		if (read(go[0], puf, 1) != 1)
			fehler(9);
	}
	unlink(name);
}

main(argc, argv)
char **argv;
{
	register i, r;
	int n, st, gut, p;
	char c;

	n = atoi(argv[1]);
	pipe(ready);
	for (i = 0; i < n; i++) {
		pipe(go);
		an[i] = go[1];
		if (fork() == 0) {
			ich = getpid();
			umask(i);
			for (r = 0; r < sizeof feld; r++)
				feld[r] = i + r;
			for (r = 0; r <= i; r++)
				close(an[r]);
			tief(TIEF, i);
			for (r = 0; r < sizeof feld; r++)
				if (feld[r] != (char)(i + r))
					exit(2);
			exit(0);
		}
		close(go[0]);
	}
	close(ready[1]);	/* read() must end when the children are gone */
	/* RUNDEN times: all children report (they then sleep in read), then n tokens */
	for (r = 0; r < RUNDEN; r++) {
		for (i = 0; i < n; i++)
			if (read(ready[0], &c, 1) != 1)
				goto ende;
		write(2, "R", 1);
		for (i = 0; i < n; i++)
			write(an[i], "t", 1);
	}
ende:
	gut = 0;
	while ((p = wait(&st)) != -1)
		if (st == 0)
			gut++;
		else
			printf("child status %x\n", st);
	printf("wechsel %d good %d\n", n, gut);
}
"""

SEG_C = r"""/* a child per segment: switch to segmented normal mode through sigret (FCW from the user stack), read word 0 (segment 1:
   its own variable) of that segment.  Own segment: exit 0; foreign: the mapper must refuse it, SIGSEG (status 11). */
int code[] = { CODEWORTE };
int frame[4];
int ziel = 0x5A5A;

probe(s)
{
	int (*f)();

	code[1] = s << 8;
	code[3] = s == 1 ? (int)&ziel : 0;
	code[5] = (int)frame;
	frame[0] = 0;
	frame[1] = 0x9000;		/* FCW: segmented, normal mode, vectored interrupts on */
	frame[2] = 0;
	frame[3] = (int)&code[7];
	f = (int (*)())code;
	(*f)();
}

main()
{
	static int s[] = { 1, 2, 3, 4, 5, 13, 14, 15, 0 };
	register i;
	int st, p, fd[2];

	for (i = 0; s[i]; i++) {
		if (fork() == 0) {
			probe(s[i]);
			exit(9);
		}
		while (wait(&st) == -1)
			;
		printf("seg %d sig %d exit %d\n", s[i], st & 0177, (st >> 8) & 0377);
		unlink("core");
	}
}
"""

EFAULT_C = r"""/* page 7 of the user segment is not mapped (kernel --var invpage) */
#include <stdio.h>
#include <sys/types.h>
#include <sys/stat.h>
#define LOCH ((char *)0x7000)
extern int errno;
char puf[16];

aus(name, r)
{
	printf("%s %d %d\n", name, r, r < 0 ? errno : 0);
}

main()
{
	register fd;
	int st, p, nul;
	char *sbrk();

	/* plan 68 M2: page 7 has to be data of the process, else it is the gap between data and stack */
	sbrk(0x8000 - (unsigned)sbrk(0));
	fd = open("/etc/passwd", 0);
	nul = creat("/tmp/efw", 0666);		/* a file: /dev/null does not look at the buffer */
	aus("read", read(fd, LOCH, 16));
	aus("write", write(nul, LOCH, 16));
	aus("stat", stat("/etc/passwd", (struct stat *)LOCH));
	aus("open", open(LOCH, 0));
	aus("gut", read(fd, puf, 16));
	fflush(stdout);
	if (fork() == 0) {
		*(int *)0x7000 = 1;
		exit(0);
	}
	while (wait(&st) == -1)
		;
	printf("zugriff sig %d\n", st & 0177);
	unlink("core");
	printf("ende\n");
}
"""

CORE_C = r"""/* core file of a child and ptrace of a child, then /dev/mem */
#include <stdio.h>
long lseek();
int marke[64];
int zelle = 1234;

kern()
{
	int lokal[32];
	register i, fd;
	int st, p;
	char u[1024];

	if (fork() == 0) {
		for (i = 0; i < 32; i++)
			lokal[i] = 0x4000 + i;
		for (i = 0; i < 64; i++)
			marke[i] = 0x7000 + i;
		umask(017);
		kill(getpid(), 3);
		exit(lokal[0] & 1);
	}
	while (wait(&st) == -1)
		;
	printf("kern sig %d core %d\n", st & 0177, st & 0200);
	fd = open("core", 0);
	if (fd < 0 || read(fd, u, 1024) != 1024) {
		printf("kern nocore\n");
		return;
	}
	printf("kern cmask %o dsize %x\n", *(int *)(u + 0x156), *(int *)(u + 0xAA));
	lseek(fd, (long)(1024 + (int)marke), 0);
	read(fd, u, 128);
	printf("kern data %x %x\n", ((int *)u)[0], ((int *)u)[63]);
	p = 0;
	lseek(fd, (long)-1024, 2);
	while (read(fd, u, 512) == 512)
		for (i = 0; i < 256 - 4; i++)
			if (((int *)u)[i] == 0x4000 && ((int *)u)[i + 1] == 0x4001 && ((int *)u)[i + 2] == 0x4002)
				p++;
	printf("kern stack %d\n", p > 0);
	close(fd);
	unlink("core");
}

spur()
{
	int st, pid;

	if ((pid = fork()) == 0) {
		ptrace(0, 0, 0, 0);
		kill(getpid(), 2);
		exit(zelle & 0377);
	}
	wait(&st);
	printf("spur stop %d\n", st & 0377);
	printf("spur peek %d\n", ptrace(2, pid, &zelle, 0));
	ptrace(5, pid, &zelle, 77);
	printf("spur peek %d\n", ptrace(2, pid, &zelle, 0));
	printf("spur usize %d\n", ptrace(3, pid, 0xAA, 0) > 0);
	ptrace(7, pid, 1, 0);
	wait(&st);
	printf("spur exit %d\n", (st >> 8) & 0377);
}

/* /dev/mem: the physical segment of this process is read from the process table (kmem) */
struct proc {
	char x[12];
	int pid, ppid, addr, size;
	char y[8];
	unsigned daddr, dsize, saddr, ssize;	/* plan 68 M2 */
};

mem()
{
	int fm, fk, i, v, seg;
	unsigned upage;
	unsigned w, ptab;
	struct proc pr;
	long adr;

	fk = open("/dev/kmem", 0);
	lseek(fk, (long)0x23C, 0);
	read(fk, (char *)&w, 2);
	lseek(fk, (long)(w + 2), 0);
	read(fk, (char *)&ptab, 2);
	seg = -1;
	for (i = 0; i < 50 && seg < 0; i++) {
		lseek(fk, (long)(ptab + i * sizeof pr), 0);
		read(fk, (char *)&pr, sizeof pr);
		if (pr.pid == getpid()) {
			seg = 0;
			upage = pr.addr;
			adr = (long)pr.daddr << 8;	/* the data piece */
		}
	}
	fm = open("/dev/mem", 2);
	lseek(fm, adr + (unsigned)&zelle, 0);
	read(fm, (char *)&v, 2);
	printf("mem seg %d read %d\n", seg == 0, v);
	v = 4321;
	lseek(fm, adr + (unsigned)&zelle, 0);
	write(fm, (char *)&v, 2);
	printf("mem write %d\n", zelle);
	/* u_procp (offset 1E) of the own u area: physical u page p_addr, and the kernel's view */
	lseek(fm, ((long)upage << 8) + 0xC1EL, 0);
	read(fm, (char *)&w, 2);
	lseek(fk, 0xFC1EL, 0);		/* a long constant: the int 0xFC1E is negative */
	read(fk, (char *)&ptab, 2);
	printf("mem upage %d\n", w == ptab);
	lseek(fm, 0x10000L, 0);		/* the kernel text, block 1 */
	printf("mem text %d\n", read(fm, (char *)&v, 2));
}

main()
{
	kern();
	fflush(stdout);		/* or the children of spur() write the lines again */
	spur();
	mem();
	fflush(stdout);
}
"""


def _seg_c():
    return SEG_C.replace("CODEWORTE", ", ".join("0x%04X" % w for w in CODE))


def _ausgabe(erg, name="out"):
    return (erg.get(name) or b"").decode("latin-1")


def _prog(tmp_path, var, quelle, name, aufruf, rueck=("out",)):
    erg, aus, log = _lauf(tmp_path, os.path.join(_kern(tmp_path, var), "mutos_1216"),
                          ["cc -O -o /tmp/%s %s.c >/tmp/cc.log 2>&1" % (name, name), aufruf], ["cc.log", *rueck], quellen={name + ".c": quelle})
    return erg, aus, log


@gast
def test_gast_wechsel(tmp_path):
    """9 children and their parent, all in core (init, update and sh hold 3 of the 13 process segments); swapping is the load of
    test_plus_em1024_last.py test_gast_voll and of the kregress swap tests"""
    _need()
    erg, aus, log = _prog(tmp_path, "em1024", WECHSEL_C, "w", "/tmp/w 9 >/tmp/out 2>&1")
    t = _ausgabe(erg)
    assert not aus["haenger"], (aus["haenger"], t, log[-3000:])
    assert "wechsel 9 good 9" in t, t


@gast
def test_gast_wechsel_gegenprobe(tmp_path):
    _need()
    erg, aus, _ = _prog(tmp_path, "ufest", WECHSEL_C, "w", "/tmp/w 4 >/tmp/out 2>&1")
    assert "wechsel 4 good 4" not in _ausgabe(erg)


@gast
def test_gast_fremdsegment(tmp_path):
    """kernel --var sigfcw (sigret of before plan 68 M4a): the only way a user program can name another segment; that the
    normal kernel refuses the FCW is tests/test_plus_m4.py"""
    _need()
    erg, aus, log = _prog(tmp_path, "sigfcw", _seg_c(), "s", "/tmp/s >/tmp/out 2>&1")
    t = _ausgabe(erg)
    assert not aus["haenger"], (aus["haenger"], t, log[-3000:])
    assert t.splitlines() == ["seg 1 sig 0 exit 0"] + ["seg %d sig 11 exit 0" % s for s in (2, 3, 4, 5, 13, 14, 15)], t


@gast
@pytest.mark.parametrize("var,offen", [("seg2offen", (2,)), ("winoffen", (3, 4))])
def test_gast_fremdsegment_gegenprobe(tmp_path, var, offen):
    _need()
    erg, aus, log = _prog(tmp_path, var, _seg_c(), "s", "/tmp/s >/tmp/out 2>&1")
    t = _ausgabe(erg)
    for s in offen:
        assert "seg %d sig 11" % s not in t and "seg %d sig 0" % s in t, (t, log[-2000:])


@gast
def test_gast_efault(tmp_path):
    """compiled on the normal kernel (the guest compiler may use page 7), run on both"""
    _need()
    erg, aus, log = _lauf(tmp_path / "a", os.path.join(_kern(tmp_path, "em1024"), "mutos_1216"),
                          ["cc -O -o /tmp/ef ef.c >/tmp/cc.log 2>&1", "/tmp/ef >/tmp/out 2>&1"], ["cc.log", "out", "ef"], quellen={"ef.c": EFAULT_C})
    gut = _ausgabe(erg)
    assert not aus["haenger"] and erg.get("ef"), (gut, _ausgabe(erg, "cc.log"))
    # control: with the page mapped every call succeeds and the access works
    z = gut.splitlines()
    assert z[0] == "read 16 0" and z[4] == "gut 16 0" and z[5:] == ["zugriff sig 0", "ende"], gut
    erg, aus, log = _lauf(tmp_path / "b", os.path.join(_kern(tmp_path, "invpage"), "mutos_1216"), ["./ef >/tmp/out 2>&1"], ["out"],
                          quellen={"ef": erg["ef"]}, ausfuehrbar=("ef",))
    t = _ausgabe(erg)
    assert not aus["haenger"], (aus["haenger"], t, log[-3000:])
    z = t.splitlines()
    assert z[:4] == ["read -1 14", "write -1 14", "stat -1 14", "open -1 14"], t
    assert z[4] == "gut 16 0" and z[-2:] == ["zugriff sig 11", "ende"], t
    assert "panic" not in log


@gast
def test_gast_core_ptrace(tmp_path):
    _need()
    erg, aus, log = _prog(tmp_path, "em1024", CORE_C, "c", "/tmp/c >/tmp/out 2>&1")
    t = _ausgabe(erg)
    assert not aus["haenger"], (aus["haenger"], t, log[-3000:])
    z = t.splitlines()
    assert "kern sig 3 core 128" in z and re.search(r"(?m)^kern cmask 17 dsize [0-9A-F]+$", t), t
    assert "kern data 7000 703F" in z and "kern stack 1" in z, t
    assert z[z.index("spur stop 127") + 1:][:5] == ["spur peek 1234", "spur peek 77", "spur usize 1", "spur exit 77", "mem seg 1 read 1234"], t
    assert "mem write 4321" in z and "mem upage 1" in z and "mem text -1" in z, t


# ---------------------------------------------------------------------------------------------------------------- mapper table

def _tabellen(log):
    """-> list of {(I/D, segment, page): (page, V, W, X)}, one per `dev emmap 0 all`"""
    res = []
    for m in re.finditer(r"(?m)^ *([ID]) seg +(\d+) off ([0-9A-F])000 -> Seite ([0-9A-F]{2}) .*V=(\d) W=(\d) X=(\d)", log):
        k = (m[1], int(m[2]), int(m[3], 16))
        if not res or k in res[-1]:
            res.append({})
        res[-1][k] = (int(m[4], 16), int(m[5]), int(m[6]), int(m[7]))
    return res


@gast
def test_gast_tabelle(tmp_path, monkeypatch):
    """snapshots during the boot (init, sh, getty run) and at the login prompt: table and u area of the running process agree"""
    _need()
    d = _kern(tmp_path, "em1024")
    seiten = (gastbau_textlaenge(os.path.join(d, "lk")) + 0xFFF) >> 12
    haken = tmp_path / "haken.dbg"
    zeilen = ["keys r", 'gscreen "login:" 600000000']
    n = 12
    for i in range(n):
        zeilen += ["g 400000", "cpu u8000", "r", "cpu zve1", "dev emmap 0 all", "save %s/s%d.bin em:00000 %d" % (tmp_path, i, 16 * 65536)]
    haken.write_text("\n".join(zeilen + ["q"]) + "\n")
    monkeypatch.setenv("MUTOS_CPA_HOOK", str(haken))
    # the hook starts a command line of its own: log in and start a busy loop before the snapshots
    text = haken.read_text().replace('gscreen "login:" 600000000', 'gscreen "login:" 600000000\nkeys root\\r\ngscreen "#" 200000000\n'
                                     'keys while\\s:;do\\sdate>/tmp/x;done&\\r')
    haken.write_text(text)
    _, _, log = _lauf(tmp_path, os.path.join(d, "mutos_1216"), ["sync"], [])
    tabs = _tabellen(log)
    assert len(tabs) == n, (len(tabs), log[-3000:])
    # mresume() and mload() write the 32 words one by one (interrupts off): a snapshot between them shows half a switch
    pcs = [int(x, 16) for x in re.findall(r"U8001 PC=(?:<<\d+>>)?%([0-9A-F]{4})", log)][-n:]
    with open(os.path.join(d, "mutos_1216"), "rb") as f:
        lader = [m.start() for m in re.finditer(re.escape(bytes.fromhex("2105f00021024100")), f.read())]
    assert len(pcs) == n and len(lader) == 2, (pcs, lader)
    halb = [i for i in range(n) if any(a - 4 <= pcs[i] < a + 0x30 for a in lader)]
    assert len(halb) <= 2, (halb, pcs)
    laufend = []
    for i, tab in enumerate(tabs):
        if i in halb:
            continue
        upage = tab["D", 0, 15][0]
        with open(tmp_path / ("s%d.bin" % i), "rb") as f:
            em = f.read()
        procp = struct.unpack_from(">H", em, upage * 0x1000 + 0xC1E)[0]
        pid, ppid, p_addr = struct.unpack_from(">3H", em, procp + 0xC)
        if p_addr >> 4 != upage:        # newproc(): u.u_procp is the child while the u area is copied to it
            eltern = [struct.unpack_from(">H", em, q + 0x10)[0] >> 4 for q in range(procp % 36, len(em) // 16, 36)
                      if struct.unpack_from(">H", em, q + 0xC)[0] == ppid and em[q] and abs(q - procp) < 50 * 36]
            assert upage in eltern, (i, upage, pid, ppid, p_addr, eltern)
            procp = [q for q in range(procp % 36, len(em) // 16, 36)
                     if struct.unpack_from(">H", em, q + 0x10)[0] >> 4 == upage and abs(q - procp) < 50 * 36 and em[q]][0]
        teile = struct.unpack_from(">4H", em, procp + 0x1C)
        textp = struct.unpack_from(">H", em, procp + 0x16)[0]
        text = None
        if textp:
            text = struct.unpack_from(">2H", em, textp + 2) + (em[textp + 10],)
        soll = mapper_soll(seiten, upage, teile, text)
        # page B of segment 0 is the window of uwin(): 1:1 until the first swap, then some u page
        # the copy windows (page 0 of the data segments 3 and 4) are open while fork() copies: then they show some click
        falsch = {k: (tab[k], soll[k]) for k in soll if tab[k] != soll[k] and k != ("D", 0, 11)
                  and not (k in (("D", 3, 0), ("D", 4, 0)) and tab[k][1:] == (1, 1, 0) and 16 <= tab[k][0] < 256)}
        assert not falsch, (i, upage, sorted(falsch.items())[:10])
        laufend.append(upage)
    assert any(u != (TEXTCL >> 4) + seiten for u in laufend), laufend     # at least one snapshot with a user process running


def gastbau_textlaenge(lk):
    with open(lk, "rb") as f:
        return struct.unpack(">4H", f.read(8))[1]
