"""Plan 71 E3a: faults of c1, c2 and libc of MUTOS-plus, fixed in the sources (the delivered programs are linked again in E3b).

  c1   stale zf1/zf2 (after `int = floatfunc()' a later call moved its result to the wrong register), -DC1_NO_ZFFIX = old
  c1   no section letter between `int x;' and the string labels (as: syntax error), -DC1_NO_XSECTFIX = old
  c2   backjmp() merged across `$CODE' behind a switch table (label into the data segment), -DC2_UNFIXED_F7 = old
  libc sbrk(n) with n >= 8000H returned ENOMEM at a small break
  libc mcount.o and mcrt0.o both defined countbas: `cc -p' did not link

Host: built with tools/userspace/hostcc.py and run with m8krun.  Guest (`gast`): one program set on the EM256 and the EM1024 kernel."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import pathlib
import shutil
import signal
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
for d in ("tools/plus", "tools/kernel", "tools/userspace"):
    sys.path.insert(0, str(ROOT / d))
import hostcc as H  # noqa: E402

pytestmark = pytest.mark.skipif(pfade.system() != "plus", reason="c1, c2, libc of MUTOS-plus")

# every variable of the wrong-register cases; the call result is stored through another register when zf1/zf2 is stale
ZF = r"""
float gf();
char *gs();

struct x { char *fp; } x;

int m;
float u, last;

float gf(a) { return(2.0); }
hf(a) double a; { last = a; }
char *gs(t) { return("abcde"); }

f1() { m = gf(1); }

f2(t)
{
	if (t == 1)
		u = (float) strlen(gs(t));
	else
		u = 2.0;
	hf(u);
}

f3()
{
	register char *p;

	p = "hello";
	p += strlen(p) - 2;
	printf("p %s\n", p);
}

f4()
{
	x.fp = gs(1);
	printf("x %s\n", x.fp);
}

main()
{
	int k;

	f1();
	f2(1);
	k = last;
	printf("m %d u %d\n", m, k);
	f3();
	f4();
	exit(0);
}
"""
ZF_SOLL = "m 2 u 5\np lo\nx abcde\n"

STRX = r"""
extern int x;
extern char *p;

main()
{
	printf("%s %d\n", p, x);
	exit(0);
}

char *p = "In";
int x;
"""

SWITCH = r"""
int r;

f(i, j)
{
	if (j == 1)
		switch (i) {
		case 1: r = 11; break;
		case 2: r = 22; break;
		case 3: r = 33; break;
		case 4: r = 44; break;
		}
	else if (j == 0)
		switch (i) {
		case 1: r = 55; break;
		case 2: r = 66; break;
		case 3: r = 77; break;
		case 4: r = 88; break;
		}
	else
		r = 99;
	return(r);
}

main()
{
	int i, j;

	for (j = 0; j < 2; j++)
		for (i = 0; i < 6; i++) {
			r = -1;
			printf("%d ", f(i, j));
		}
	printf("\n");
	exit(0);
}
"""
SWITCH_SOLL = "-1 55 66 77 88 -1 -1 11 22 33 44 -1 \n"

SBRK = r"""
extern int errno;
char *sbrk(), *malloc();

main()
{
	char *a, *q, *m;
	unsigned n;

	a = sbrk(0);
	n = 40000;
	q = sbrk(n);
	m = sbrk(0);
	printf("big %d %u\n", q == a, q == a ? (unsigned)(m - a) : 0);
	if (q == a) {
		q[39999] = 1;
		sbrk(-20000);
		sbrk(-20000);
	}
	printf("back %d\n", sbrk(0) == a);
	n = 36000;
	m = malloc(n);
	printf("malloc %d\n", m != 0);
	if (m)
		m[35999] = 1;
	sbrk(0x7800);
	q = sbrk(0x7800);
	printf("wrap %d %d\n", q == (char *)-1, errno);
	exit(0);
}
"""
SBRK_SOLL = "big 1 40000\nback 1\nmalloc 1\nwrap 1 12\n"
SBRK_ALT = "big 0 0\nback 1\nmalloc 0\nwrap 1 12\n"

PROF = r"""
int n;

f(i) { n += i; }
g() { f(1); f(2); }

main()
{
	int i;

	for (i = 0; i < 100; i++)
		g();
	f(3);
	printf("n %d\n", n);
	exit(0);
}
"""


def _liste(t):
    return str(pfade.pfad("userspace", t))


def _c1(w, tmp, name, schalter, lib):
    q = tmp / ("src_" + name)
    shutil.copytree(_liste("c1"), str(q), ignore=shutil.ignore_patterns("fertig"))
    with open(str(q / "c1.h"), "a") as f:
        f.write("".join("#define %s 1\n" % s for s in schalter))
    return H.c1_bauen(w, str(tmp / name), libc=lib, quellen=str(q))


def _libc(w, tmp):
    """(old, new) libc.a: the delivered one with sbrk.o and mcount.o assembled from the old and the new source"""
    import basisbau as B
    import libcbau
    with open(libcbau.fertig("libc"), "rb") as f:
        basis = f.read()
    neu = {n: open(pfade.ort("userspace", "libc", n + ".s"), "rb").read() for n in ("sbrk", "mcount")}
    alt = {"sbrk": neu["sbrk"].replace(b"$2:\n\tadd\tr0,r1\n", b"$2:\n\tadd\tr0,r1\n\tjp\tuge,$3\n"),
           "mcount": open(str(ROOT / "mutos8000" / "userspace" / "libc" / "mcount.s"), "rb").read()}
    assert alt["sbrk"] != neu["sbrk"]
    aus = []
    for name, quellen in (("libc_old.a", alt), ("libc_new.a", neu)):
        d = str(tmp / name[:-2])
        os.makedirs(d, exist_ok=True)
        ar = basis
        for n, s in quellen.items():
            H.assemblieren(w, s, n + ".o", d)
            with open(os.path.join(d, n + ".o"), "rb") as f:
                ar = B.libc_ersetzen(ar, (n + ".o").encode(), f.read())
        ziel = str(tmp / name)
        with open(ziel, "wb") as f:
            f.write(ar)
        aus.append(ziel)
    return aus


@pytest.fixture(scope="module")
def kette(tmp_path_factory):
    try:
        w = H.Werkzeug()
    except (H.Fehlt, RuntimeError) as e:
        pytest.skip("emulator or disks missing: %s" % e)
    t = tmp_path_factory.mktemp("e3a")
    lib_alt, lib_neu = _libc(w, t)
    stub = H.libc_stub(w, str(t / "stub"))
    k = {"w": w, "tmp": t, "libc_old": lib_alt, "libc_new": lib_neu}
    k["c1_old"] = _c1(w, t, "c1_old", ["C1_NO_ZFFIX", "C1_NO_XSECTFIX"], stub)
    stufen, vor = [], None
    for n in (1, 2, 3):
        vor = H.c1_bauen(w, str(t / ("s%d" % n)), c1=vor, libc=stub)
        stufen.append(open(vor, "rb").read())
    k["c1_new"], k["stufen"] = vor, stufen
    c2q = [os.path.join(_liste("c2"), f) for f in ("c20.c", "c21.c")]
    k["c2_new"] = H.programm_bauen(w, "c2", str(t / "c2new"), c2q, c1=vor, libc=lib_neu)
    q = t / "src_c2old"
    shutil.copytree(_liste("c2"), str(q), ignore=shutil.ignore_patterns("fertig", "work", "c2x*", "*.tsv"))
    with open(str(q / "c2.h")) as f:
        h = f.read()
    with open(str(q / "c2.h"), "w") as f:
        f.write("#define C2_UNFIXED_F7 1\n#define C2_UNFIXED_F8 1\n" + h)
    k["c2_old"] = H.programm_bauen(w, "c2", str(t / "c2old"), [str(q / "c20.c"), str(q / "c21.c")], c1=vor, libc=lib_neu)
    return k


def _bauen(k, name, src, c1="c1_new", c2=None, libc="libc_new"):
    """src -> binary (status of as is checked); c2 = our own optimizer binary or None"""
    w, d = k["w"], str(k["tmp"] / name)
    os.makedirs(d, exist_ok=True)
    q = k["tmp"] / (name + ".c")
    q.write_text(src)
    s = H.uebersetzen(w, str(q), d, c1=k[c1])
    if c2:
        rc, aus = w.lauf(k[c2], ["q.s", "o.s"], d)
        assert rc == 0, aus
        with open(os.path.join(d, "o.s"), "rb") as f:
            s = f.read()
    H.assemblieren(w, s, "t.o", d)
    H.binden(w, ["t.o"], "t", d, libc=k[libc])
    return d


def _lauf(k, d):
    rc, aus = k["w"].lauf(d + "/t", [], d)
    assert rc == 0, (rc, aus)
    return aus


def test_c1_fixpunkt(kette):
    s1, s2, s3 = kette["stufen"]
    assert s2 == s3


def test_c1_result_register(kette):
    assert _lauf(kette, _bauen(kette, "zfneu", ZF)) == ZF_SOLL


def test_c1_result_register_old_red(kette):
    assert _lauf(kette, _bauen(kette, "zfalt", ZF, c1="c1_old")) != ZF_SOLL


def test_c1_string_after_bss(kette):
    assert _lauf(kette, _bauen(kette, "strneu", STRX)) == "In 0\n"


def test_c1_string_after_bss_old_red(kette):
    with pytest.raises(H.Fehler, match="syntax error"):
        _bauen(kette, "stralt", STRX, c1="c1_old")


# plan 71 E3a, F8: a word `ld @SP,r2' followed by `pushl @SP,x' (result of a call with a long argument as argument before a long)
PUSHL = r"""
long n = 100000;
pl(x) long x; { return (int)(x - 99993); }
f() { printf("%ld %d\n", n, pl(n)); }
main() { f(); return 0; }
"""


def test_c2_push_after_merged_stack(kette):
    assert _lauf(kette, _bauen(kette, "plneu", PUSHL, c2="c2_new")) == "100000 7\n"


def test_c2_push_after_merged_stack_old_loops(kette):
    w, d = kette["w"], _bauen(kette, "plalt", PUSHL)
    cmd = [w.lauf_prog, "--em256", "-r", "/", "--host-tmp", kette["c2_old"], "q.s", "o.s"]
    # own process group: killing the m8krun supervisor alone would leave the looping guest behind
    p = subprocess.Popen(cmd, cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        with pytest.raises(subprocess.TimeoutExpired):
            p.wait(timeout=20)
    finally:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()


def test_c2_switch_tables(kette):
    assert _lauf(kette, _bauen(kette, "swneu", SWITCH, c2="c2_new")) == SWITCH_SOLL


def test_c2_switch_tables_old_red(kette):
    try:
        aus = _lauf(kette, _bauen(kette, "swalt", SWITCH, c2="c2_old"))
    except (H.Fehler, AssertionError):
        return
    assert aus != SWITCH_SOLL


@pytest.mark.parametrize("n,status", [(772, 0), (773, 1)])
def test_c2_data_too_big_is_reported(kette, n, status):
    """773 entries behind a function do not fit into c2: with the libc sbrk that sees the wrap c2 says so instead of running for ever.
    (Data before the first function goes out at once since F10 and has no limit.)"""
    w, d = kette["w"], str(kette["tmp"] / ("gross%d" % n))
    os.makedirs(d, exist_ok=True)
    q = kette["tmp"] / ("gross%d.c" % n)
    q.write_text("f(){return(1);}\nstruct s {char a,b;} t[] = {\n" + "0,0," * n + "\n};\n")
    H.uebersetzen(w, str(q), d, c1=kette["c1_new"])
    r = subprocess.run([w.lauf_prog, "--em256", "-r", "/", "--host-tmp", kette["c2_new"], "q.s", "o.s"], cwd=d, capture_output=True, timeout=60)
    assert r.returncode == status, r.stderr
    assert (b"out of space" in r.stderr) == bool(status)


def test_libc_sbrk_big(kette):
    assert _lauf(kette, _bauen(kette, "sbneu", SBRK)) == SBRK_SOLL


def test_libc_sbrk_big_old_red(kette):
    assert _lauf(kette, _bauen(kette, "sbalt", SBRK, libc="libc_old")) == SBRK_ALT


def _profil(k, libc):
    """the link of `cc -p`: c0 -P, mcrt0.o"""
    w, d = k["w"], str(k["tmp"] / ("prof_" + libc))
    os.makedirs(d, exist_ok=True)
    q = k["tmp"] / "prof.c"
    q.write_text(PROF)
    H.uebersetzen(w, str(q), d, c1=k["c1_new"])
    for f in ("t1", "t2"):
        os.unlink(os.path.join(d, f))
    for prog, args in (("lib/c0", ["q.i", "t1", "t2", "-P"]), ("lib/c1", ["t1", "t2", "p.s"])):
        rc, aus = w.lauf(w.pfad(prog) if prog == "lib/c0" else k["c1_new"], args, d)
        assert rc == 0, aus
    with open(os.path.join(d, "p.s"), "rb") as f:
        H.assemblieren(w, f.read(), "p.o", d)
    rc, aus = w.lauf(w.pfad("bin/ld"), ["-X", "-o", "a.out", os.path.relpath(w.pfad("lib/mcrt0.o"), d), "p.o", k[libc]], d)
    return d, rc, aus


def test_cc_p(kette):
    d, rc, aus = _profil(kette, "libc_new")
    assert rc == 0 and not aus, aus
    rc, aus = kette["w"].lauf(d + "/a.out", [], d)
    assert (rc, aus) == (0, "n 303\n")
    prof = d + "/prof"
    shutil.copyfile(str(pfade.ort("userspace", "ergaenzung", "prof", "fertig", "prof.bin")), prof)
    rc, aus = kette["w"].lauf(prof, [], d)
    calls = {z.split()[0]: z.split()[3] for z in aus.split("\n") if len(z.split()) == 5}
    assert calls.get("_f") == "201" and calls.get("_g") == "100", aus


def test_cc_p_old_red(kette):
    _d, rc, aus = _profil(kette, "libc_old")
    assert rc and "Multiply defined" in aus, aus


@pytest.mark.gast
@pytest.mark.parametrize("karte", ["em256", "em1024"])
def test_im_gast(kette, tmp_path, karte, monkeypatch):
    """the programs above, built with the new c1 and c2 and linked with the new libc.a, run under the kernel; prof shows the counts"""
    from test_plus_e810 import _kernel, _lauf as gast_lauf, _werkzeug
    hdrun = _werkzeug()
    # the programs under test are built here; the hard disk image only carries the system.  Between E3a (sources) and E3b
    # (libc.a, c1 and the programs built again) its checked-in files are older than the sources: take them as they are
    import libcbau
    import neubind
    monkeypatch.setattr(libcbau, "fertig_pfad", libcbau.fertig)
    monkeypatch.setattr(neubind, "lesen", lambda n: pathlib.Path(neubind.datei(n)).read_bytes())
    em1024 = karte == "em1024"
    kernel = _kernel("K1520_E831_KERNEL", "mutos_1216.plus-m12-em1024") if em1024 else _kernel("K1520_PLUS_KERNEL", "mutos_1216.plus-p10")
    quellen = {"zf": ZF, "st": STRX, "sw": SWITCH, "sb": SBRK, "pl": PUSHL}
    bins = {n: open(_bauen(kette, "g" + n, s, c2="c2_new") + "/t", "rb").read() for n, s in quellen.items()}
    d, rc, aus = _profil(kette, "libc_new")
    assert rc == 0, aus
    bins["pr"] = open(d + "/a.out", "rb").read()
    with open(str(pfade.ort("userspace", "ergaenzung", "prof", "fertig", "prof.bin")), "rb") as f:
        bins["prof"] = f.read()
    dateien = {"b/" + n: b for n, b in bins.items()}
    befehle = ["/b/%s >%s.out 2>&1" % (n, n) for n in list(quellen) + ["pr"]] + ["cp /b/pr a.out", "/b/prof >prof.out 2>&1"]
    rueck = [n + ".out" for n in list(quellen) + ["pr", "prof"]]
    erg = gast_lauf(hdrun, tmp_path / "lauf", dateien, befehle, rueck, kernel=kernel, ausfuehrbar=tuple(dateien), programme=False,
                    em="em1024+mapper" if em1024 else None, frist=20_000_000_000)
    ist = {n: erg[n].decode("latin-1") for n in rueck}
    assert ist["zf.out"] == ZF_SOLL
    assert ist["st.out"] == "In 0\n"
    assert ist["sw.out"] == SWITCH_SOLL
    assert ist["pl.out"] == "100000 7\n"
    # the kernel may refuse the 40000 bytes on a card only if memory is short; here it must give them
    assert ist["sb.out"] == SBRK_SOLL
    assert ist["pr.out"] == "n 303\n"
    calls = {z.split()[0]: z.split()[3] for z in ist["prof.out"].split("\n") if len(z.split()) == 5}
    assert calls.get("_f") == "201" and calls.get("_g") == "100", ist["prof.out"]
