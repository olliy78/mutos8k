"""Plan 72 H1: m8krun (tools/m8krun) runs MUTOS 8000 programs on the host.

  host    probe programs (tests/data/m8krun/p_*.c, compiled by the guest compiler under m8krun) print what the real guest
          printed (soll/*.out, written by test_gast); real programs and a shell script; the file system stays inside the
          mounted directories; exit status, Ctrl-C, options; the floating point emulation against mutos-plus/kernel/asm/fpemu.s
          in the Z8000 core; the kernel built with the guest makefile (tools/plus/hostbau.py)
  guest   one run on the hard disk with the EM1024 kernel: the same binaries and the same script, the output is equal to
          the one of m8krun and to soll/.  M8KRUN_SOLL=schreiben writes soll/ from the GUEST output.
Kernels: $K1520_E831_KERNEL (guest run), $M8KRUN_SOLL_EM256 / $M8KRUN_SOLL_EM1024 (kernel build, byte compare; without them
the two builds of each target are compared with each other only).  $M8KRUN_ARBEIT keeps the built files."""
import os
import shutil
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

import pfade
from conftest import PROJECT_ROOT

for _p in ("tools/m8krun", "tools/plus", "tools/userspace"):
    sys.path.insert(0, str(PROJECT_ROOT / _p))

import hostbau   # noqa: E402
import m8krun    # noqa: E402

gast = pytest.mark.gast
pytestmark = pytest.mark.skipif(pfade.system() != "plus", reason="m8krun runs the programs of MUTOS-plus")
DATEN = PROJECT_ROOT / "tests" / "data" / "m8krun"
SOLL = DATEN / "soll"
OVERLAY = PROJECT_ROOT / "tests" / "data" / "overlay"

PROBEN = ("file", "proc", "sig", "mem", "dir", "fp", "ovsw", "misc")
ERGAENZUNG = ("sort", "grep", "sed", "tr", "diff", "comm", "expr", "tail", "ranlib")
LAEUFE = PROBEN + ("memi", "t831", "t811", "real")
T = ("ovt0.o", "ovta.o", "ovtb.o", "ovtc.o")


def m8(root, args, cwd, ok=True, em256=False, opt=(), **kw):
    """run guest program args under m8krun; the guest /tmp is root/tmp"""
    cmd = [m8krun.programm(), "-r", str(root), "--host-tmp"] + (["--em256"] if em256 else []) + list(opt) + args
    kw.setdefault("stdin", subprocess.DEVNULL)
    r = subprocess.run(cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=kw.pop("timeout", 300), **kw)
    if ok:
        assert r.returncode == 0, (args, r.returncode, r.stdout.decode("latin-1")[-3000:])
    return r


@pytest.fixture(scope="module")
def bau(tmp_path_factory):
    """-> guest root with everything built: /p/<probe>, /p/bin, /p/src, /p/run.sh"""
    try:
        m8krun.programm()
        wurzel = os.environ.get("M8KRUN_ARBEIT") or str(tmp_path_factory.mktemp("m8"))
        root = hostbau.wurzel(os.path.join(wurzel, "root"))
    except (m8krun.Fehlt, FileNotFoundError) as e:
        pytest.skip("emulator or disks missing: %s" % e)
    p = os.path.join(root, "p")
    b = os.path.join(root, "tmp", "bau")
    for d in (p + "/bin", p + "/src", b):
        os.makedirs(d, exist_ok=True)
    for f in list(DATEN.glob("p_*.c")) + [DATEN / "ovsw.s"] + list(OVERLAY.glob("ov*.[ch]")):
        shutil.copyfile(f, os.path.join(b, f.name))
    for n in ("ld.c",):
        shutil.copyfile(pfade.pfad("userspace", "ld", n, system="plus"), os.path.join(b, n))
    shutil.copyfile(pfade.pfad("userspace", "ovl", "ovl.s", system="plus"), os.path.join(b, "ovl.s"))

    def g(*args):
        m8(root, list(args), b, em256=True)

    for n in ("file", "proc", "sig", "mem", "dir", "fp", "misc"):
        g("cc", "-O", "-s", "p_%s.c" % n, "-o", "/p/" + n)
    g("as", "-u", "-o", "ovsw.o", "ovsw.s")
    g("cc", "-O", "-s", "p_ovsw.c", "ovsw.o", "-o", "/p/ovsw")
    g("cc", "-O", "-s", "-o", "ldn", "ld.c")
    g("cc", "-O", "-c", "p_mem.c")
    ld = ["./ldn", "-X", "/usr/lib/crt0.o"]
    g(*ld, "-s", "-i", "-o", "/p/memi", "p_mem.o", "-lc")
    g(*ld, "-s", "-n", "-o", "/p/memn", "p_mem.o", "-lc")
    g("as", "-u", "-o", "ovl.o", "ovl.s")
    g("cc", "-O", "-c", "ovt0.c", "ovta.c", "ovtb.c", "ovtc.c")
    g(*ld[:1], "-u", "_etext", *ld[1:], "-i", "-o", "/p/t811", *T, "-lc")
    g(*ld[:1], "-u", "_etext", *ld[1:], "-i", "-o", "/p/t831", "ovt0.o", "-Z", "ovta.o", "-Z", "ovtb.o", "-Z", "ovtc.o",
      "-Y", "ovl.o", "-lc")
    for n in ERGAENZUNG:
        shutil.copyfile(pfade.pfad("userspace", "ergaenzung", n, "fertig", n + ".bin", system="plus"), p + "/bin/" + n)
    shutil.copyfile(pfade.pfad("userspace", "make", "make.bin", system="plus"), p + "/bin/make")
    for n in os.listdir(p + "/bin"):
        os.chmod(p + "/bin/" + n, 0o755)
    for f in (DATEN / "src").iterdir():
        shutil.copyfile(f, os.path.join(p, "src", f.name))
    shutil.copyfile(DATEN / "real.sh", p + "/run.sh")
    return root


def befehle(name):
    """-> (files to copy into the directory of the run, shell command run there)"""
    if name == "proc":
        return {"self": "proc"}, "/p/proc"
    if name in ("mem", "memi"):
        return {"selfn": "memn"}, "/p/" + name
    if name == "real":
        return {}, "sh /p/run.sh"
    return {}, "/p/" + name


def lauf_host(root, name):
    """-> (output bytes, status) of one run under m8krun, in the guest directory /tmp/<name>"""
    d = os.path.join(root, "tmp", name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    os.chmod(d, 0o755)
    dateien, befehl = befehle(name)
    for ziel, q in dateien.items():
        shutil.copy(os.path.join(root, "p", q), os.path.join(d, ziel))
    args = ["/bin/sh", "/p/run.sh"] if name == "real" else [befehl]
    r = m8(root, args, d, ok=False, env={"PATH": "/usr/bin:/bin", "HOME": "/"},
           opt=["--clean-env", "-e", "HOME=/", "-e", "PATH=/bin:/usr/bin:."])
    return r.stdout, r.returncode


def soll(name):
    return (SOLL / (name + ".out")).read_bytes(), int((SOLL / (name + ".rc")).read_text())


@pytest.mark.parametrize("name", LAEUFE)
def test_wie_im_gast(bau, name):
    if not (SOLL / (name + ".out")).is_file():
        pytest.fail("soll/%s.out missing: run test_gast with M8KRUN_SOLL=schreiben" % name)
    aus, st = lauf_host(bau, name)
    erwartet, est = soll(name)
    assert aus.decode("latin-1") == erwartet.decode("latin-1")
    assert st == est


def test_overlay_ausgabe(bau):
    """the E831 program prints what the same objects print without overlays; a missing overlay is SIGSEG"""
    a, st = lauf_host(bau, "t811")
    b, st2 = lauf_host(bau, "t831")
    assert st == st2 == 0 and a == b and b.startswith(b"call 7\nmany 12345\n"), (st, st2, a, b)
    assert lauf_host(bau, "ovsw")[0] == b"st 213\n"


def test_text_schreibschutz(bau):
    """E810 (ld -n) on the EM1024: the text is read only"""
    r = m8(bau, ["/p/memn", "w"], os.path.join(bau, "tmp"), ok=False)
    assert r.returncode == 128 + signal.SIGSEGV and b"written" not in r.stdout, (r.returncode, r.stdout)


@gast
def test_gast(bau, tmp_path):
    import emu
    import cpa
    import hdrun
    kern = os.environ.get("K1520_E831_KERNEL")
    if emu.fehlt() or cpa.fehlt(True) or not kern or not os.path.isfile(kern):
        pytest.skip("emulator, CP/M tool chain or $K1520_E831_KERNEL missing")
    dateien, ausfuehrbar = {}, []
    p = os.path.join(bau, "p")
    for ordner, _, namen in os.walk(p):
        for n in namen:
            f = os.path.join(ordner, n)
            g = os.path.relpath(f, bau)
            with open(f, "rb") as h:
                dateien[g] = h.read()
            if os.access(f, os.X_OK):
                ausfuehrbar.append(g)
    cmds = []
    for name in LAEUFE:
        kopien, befehl = befehle(name)
        cmds += ["mkdir %s" % name, "chmod 755 %s" % name, "cd %s" % name]
        cmds += ["cp /p/%s %s" % (q, z) for z, q in kopien.items()]
        cmds += ["%s >../%s.out 2>&1; echo $? >../%s.rc" % (befehl, name, name), "cd /tmp"]      # one line: hdrun stops at status != 0
    erg = hdrun.lauf(str(tmp_path), dateien, cmds, [n + e for n in LAEUFE for e in (".out", ".rc")], kernel=kern,
                     ausfuehrbar=ausfuehrbar, programme=False, em="em1024+mapper", frist=20_000_000_000)
    os.remove(os.path.join(str(tmp_path), "platte.img.gz"))
    fehlt = [n for n, v in erg.items() if v is None]
    assert not fehlt, fehlt
    if os.environ.get("M8KRUN_SOLL") == "schreiben":
        SOLL.mkdir(exist_ok=True)
        for n, v in erg.items():
            (SOLL / n).write_bytes(v)
    falsch = {}
    for name in LAEUFE:
        aus, st = lauf_host(bau, name)
        g, gst = erg[name + ".out"], int(erg[name + ".rc"])
        if (aus, st) != (g, gst):
            falsch[name] = (st, gst, aus.decode("latin-1"), g.decode("latin-1"))
        assert soll(name) == (g, gst), name
    assert not falsch, falsch


# ------------------------------------------------------------------------------------------- the host side of m8krun

def test_dateisystem_bleibt_drinnen(bau, tmp_path):
    geheim = tmp_path / "secret"
    geheim.write_text("SECRET\n")
    d = os.path.join(bau, "tmp", "esc")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    os.symlink(str(geheim), d + "/abs")
    os.symlink(os.path.relpath(str(geheim), d), d + "/rel")
    os.symlink(str(tmp_path), d + "/dirl")
    (tmp_path / "work").mkdir()
    for weg in ("abs", "rel", "dirl/secret", str(geheim), "../" * 20 + str(geheim)[1:], "/" + "../" * 20 + str(geheim)[1:]):
        r = m8(bau, ["cat", weg], d, ok=False)
        assert b"SECRET" not in r.stdout and b"can't open" in r.stdout, (weg, r.stdout)      # cat exits 0
    for weg in ("abs", "rel", "dirl/neu", "../" * 20 + str(tmp_path)[1:] + "/neu"):
        m8(bau, ["cp", "/bin/echo", weg], d, ok=False)
    assert geheim.read_text() == "SECRET\n" and not (tmp_path / "neu").exists()
    # an own mount makes it visible, and only it
    r = m8(bau, ["cat", "/extra/secret"], d, opt=["-m", "/extra=%s" % tmp_path])
    assert r.stdout == b"SECRET\n"
    # the working directory outside all mounts is /work; ".." from there ends at the guest root
    (tmp_path / "work" / "f").write_text("in work\n")
    r = m8(bau, ["/bin/sh", "-c", "pwd; cat f; cat ../secret"], tmp_path / "work", ok=False)
    assert r.stdout.startswith(b"/work\nin work\n") and b"SECRET" not in r.stdout, r.stdout


def test_lange_namen_und_punktpunkt(bau, tmp_path):
    """-r /: a relative path with ".." from a directory whose name is longer than 14 characters (was: cwd became /work)"""
    d = tmp_path / "a-directory-name-of-more-than-14" / "old"
    lib = tmp_path / "a-directory-name-of-more-than-14" / "lib"
    d.mkdir(parents=True)
    lib.mkdir()
    (lib / "x").write_text("found\n")
    r = m8(bau, ["%s/bin/cat" % bau, "../lib/x"], d, opt=["-r", "/"])
    assert r.stdout == b"found\n"


def test_cc_gleichzeitig(bau, tmp_path):
    """concurrent cc runs do not share /tmp/ctm<pid>: without --host-tmp every run has its own /tmp"""
    for i in range(8):
        (tmp_path / ("m%d.c" % i)).write_text("int x%d = %d;\nf%d(a) { return(a * %d + x%d); }\n" % ((i,) * 5))

    def cc(i, wie):
        cmd = [m8krun.programm(), "-r", bau, "--em256", "cc", "-O", "-c", "m%d.c" % i]
        r = subprocess.run(cmd, cwd=str(tmp_path), capture_output=True, timeout=300)
        assert r.returncode == 0, (wie, i, r.stdout, r.stderr)
        return (tmp_path / ("m%d.o" % i)).read_bytes()

    einzeln = [cc(i, "serial") for i in range(8)]
    for _ in range(3):
        with ThreadPoolExecutor(8) as ex:
            assert list(ex.map(lambda i: cc(i, "parallel"), range(8))) == einzeln


def test_exitstatus_und_optionen(bau, tmp_path):
    def st(*args, **kw):
        return m8(bau, list(args), tmp_path, ok=False, **kw)

    assert st("/bin/sh", "-c", "exit 5").returncode == 5
    assert st("/bin/sh", "-c", "kill -9 $$").returncode == 128 + 9
    assert st("/bin/echo", "a", "b").stdout == b"a b\n"
    r = st("/bin/cat", stdin=None, input=b"pipe in\n")
    assert r.stdout == b"pipe in\n" and r.returncode == 0
    r = st("nosuchprogram")
    assert r.returncode == 125 and b"m8krun" in r.stdout
    r = st("/bin/sh", "-c", "while :; do :; done", opt=["--max-steps", "3000000"])
    assert r.returncode == 125 and b"step limit" in r.stdout, r.stdout
    r = st("/bin/date", opt=["--time", "536500000"])
    assert b"1987" in r.stdout, r.stdout
    st("/bin/echo", opt=["--trace=%s" % (tmp_path / "spur")])
    assert "write(" in (tmp_path / "spur").read_text()
    h = subprocess.run([m8krun.programm(), "--help"], capture_output=True)
    assert h.returncode == 0 and b"--em256" in h.stdout
    assert subprocess.run([m8krun.programm(), "--nix"], capture_output=True).returncode == 125


@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGTERM])
@pytest.mark.parametrize("wie", ["cat", "tree"])
def test_abbruch(bau, tmp_path, sig, wie):
    """Ctrl-C (SIGINT to the process group) and SIGTERM end the whole tree; a program without handler gives 128+n"""
    args = ["/bin/cat"] if wie == "cat" else ["/bin/sh", "-c", "/bin/sh -c 'while :; do :; done' & while :; do :; done"]
    p = subprocess.Popen([m8krun.programm(), "-r", bau] + args, cwd=str(tmp_path), stdin=subprocess.PIPE,
                         start_new_session=True)
    try:
        time.sleep(1)
        assert p.poll() is None
        if sig == signal.SIGINT:
            os.killpg(p.pid, sig)
        else:
            p.send_signal(sig)
        st = p.wait(timeout=20)
        assert st == 128 + sig if wie == "cat" else st != 0, st          # the V7 shell catches the signal
        for _ in range(100):
            try:
                os.killpg(p.pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.1)
        else:
            pytest.fail("processes of the tree are left")
    finally:
        p.stdin.close()
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


@pytest.mark.parametrize("args", [["/bin/sh", "-c", "/bin/sh -c 'while :; do :; done' & while :; do :; done"],
                                  ["/bin/sh", "-c", "/bin/cat | /bin/cat | /bin/cat"]], ids=["loop", "read"])
def test_aufseher_getoetet(bau, tmp_path, args):
    """SIGKILL of m8krun alone (timeout of subprocess.run) ends the guest processes, grandchildren and waiting ones too"""
    p = subprocess.Popen([m8krun.programm(), "-r", bau] + args, cwd=str(tmp_path), stdin=subprocess.PIPE, start_new_session=True)
    try:
        time.sleep(1)
        assert p.poll() is None
        p.kill()
        p.wait(timeout=10)
        for _ in range(50):
            try:
                os.killpg(p.pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.1)
        pytest.fail("guest processes ran on without their supervisor")
    finally:
        p.stdin.close()
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def test_kind_ueberlebt_elternprozess(bau, tmp_path):
    """a guest child goes on when its guest parent ends"""
    r = subprocess.run([m8krun.programm(), "-r", bau, "/bin/sh", "-c", "(for i in 1 2 3 4 5 6 7 8 9; do /bin/date >/dev/null; done; echo spaet) & exit 0"], cwd=str(tmp_path),
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    assert r.stdout == b"spaet\n", r


def test_signal_beim_start(bau, tmp_path):
    """SIGTERM while m8krun is still starting is not lost (was: delivered when unblocked, before the supervisor waited)"""
    for n in range(400):
        p = subprocess.Popen([m8krun.programm(), "-r", bau, "/bin/sh", "-c", "while :; do :; done"], cwd=str(tmp_path),
                             stdin=subprocess.DEVNULL, start_new_session=True)
        time.sleep(n % 40 * 0.00025)
        p.send_signal(signal.SIGTERM)
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pytest.fail("run %d: m8krun ignored SIGTERM" % n)
        finally:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait()


def _fpbild(bau, d, fpemu):
    os.makedirs(d, exist_ok=True)
    shutil.copyfile(DATEN / "fpstub.s", d / "fpstub.s")
    (d / "fpemu.s").write_bytes(fpemu)
    for n in ("fpstub", "fpemu"):
        m8(bau, ["as", "-u", "-o", n + ".o", n + ".s"], d, em256=True)
    m8(bau, ["ld", "-o", "fp.img", "fpstub.o", "fpemu.o"], d, em256=True)
    return str(d / "fp.img")


def test_gleitkomma_gegen_fpemu(bau, tmp_path):
    """fp.cpp == fpemu.s bit by bit on random instructions; a changed fpemu.s is found"""
    s = pfade.pfad("kernel", "plus", "fpemu.s", system="plus").read_bytes()
    pruefer = m8krun.programm("fptest")
    bild = _fpbild(bau, tmp_path / "echt", s)
    for seed in (1, 2):
        r = subprocess.run([pruefer, bild, "300000", str(seed)], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0 and " 0 differences" in r.stdout, r.stdout + r.stderr
    kaputt = s.replace(b"sfpt:\n\tld\tr2,#8", b"sfpt:\n\tld\tr2,#10")
    assert kaputt != s
    r = subprocess.run([pruefer, _fpbild(bau, tmp_path / "kaputt", kaputt), "20000"], capture_output=True, text=True, timeout=600)
    assert r.returncode == 1, r.stdout


@pytest.mark.parametrize("ziel", ["em256", "em1024"])
def test_kernelbau(bau, tmp_path, ziel):
    """the guest makefile under m8krun: one vmake and one vmake per object give the same kernel; byte compare with the guest
    kernel when $M8KRUN_SOLL_EM256 / _EM1024 names it"""
    eins = hostbau.bauen(str(tmp_path / "eins"), ziel, 1, root=bau)
    viele = hostbau.bauen(str(tmp_path / "viele"), ziel, os.cpu_count() or 4, root=bau)
    print("%s: %.1f s serial, %.1f s parallel" % (ziel, eins["dauer"], viele["dauer"]))
    assert eins["mutos_1216"] == viele["mutos_1216"] and len(eins["mutos_1216"]) > 30000
    soll_datei = os.environ.get("M8KRUN_SOLL_" + ziel.upper())
    if soll_datei:
        with open(soll_datei, "rb") as f:
            assert f.read() == eins["mutos_1216"]
