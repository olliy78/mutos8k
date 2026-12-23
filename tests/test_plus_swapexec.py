"""exec while the process is swapped out (kernel/c/sys1.c getxfile, mutos-plus).

getxfile() reads the new image with readi(), which sleeps; the process can be swapped out then.  xswap()/swap() save
u_dsize clicks of the data segment, so u_dsize must be the NEW size before the read, otherwise the part of the new image
above the old size is lost (the original and plus up to plus-p5: programs with wrong data, signals, endless loops; with
four `cc` in parallel on the hard disk root "Fatal error in /usr/lib/c0" or a hang).

  host      sys1.c enters u_dsize before readi() under PLUSCFG
  guest     test_gast_exec_unter_swap: a small process execs a program with 58 KB of data ten times while four
            processes keep the swapper busy; the program checks its data.  Red with plus-p5 ("bad 12292").
            test_gast_l3_n4: load profile L3 of tools/plus/messung.py, four compilations in parallel.
Kernel: $K1520_PLUS_KERNEL or mutos-plus/disks/gebaut/mutos_1216.plus-p6; root and swap on the GIDE hard disk.
"""
import os
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import messung as M  # noqa: E402

gast = pytest.mark.gast
KERNEL = str(PROJECT_ROOT / "mutos-plus" / "disks" / "gebaut" / "mutos_1216.plus-p6")

# initialized data: it is in the file, so exec() reads it (BSS alone would give no time window)
GROSS = """int d[27000] = { 1 };
char b[4000];

main()
{
\tregister int i, n;

\tn = 0;
\tfor (i = 1; i < 27000; i++)
\t\tif (d[i] != 0)
\t\t\tn++;
\tfor (i = 0; i < 4000; i++)
\t\tif (b[i] != 0)
\t\t\tn++;
\tif (n == 0 && d[0] == 1)
\t\tprintf("ok\\n");
\telse
\t\tprintf("bad %d\\n", n);
}
"""
# keeps a segment busy and leaves non-zero bytes behind in it
DRUCK = """char f[30000];

main()
{
\tregister int i;

\tfor (;;) {
\t\tfor (i = 0; i < 30000; i++)
\t\t\tf[i] = 0125;
\t\tif (access("/tmp/stop", 0) == 0)
\t\t\texit(0);
\t}
}
"""
# small on purpose: the data size of the exec'ing process is what the old kernel saved
STARTER = """main()
{
\tint i, st;

\tfor (i = 0; i < 10; i++) {
\t\tif (fork() == 0) {
\t\t\texecl("/tmp/gross", "gross", 0);
\t\t\texit(9);
\t\t}
\t\twait(&st);
\t\tif (st != 0)
\t\t\tprintf("status %d\\n", st);
\t}
}
"""


def profil():
    q = {"gross.c": GROSS, "druck.c": DRUCK, "start.c": STARTER}
    namen = [n[:-2] for n in sorted(q)]
    return {"dateien": q,
            "vor": ["cp /mnt/%s.c /tmp/%s.c" % (n, n) for n in namen] + ["cc -o %s %s.c >cc%s.log 2>&1" % (n, n, n) for n in namen],
            "last": ["for i in 1 2 3 4; do ./druck & done", "./start >res", ">stop", "wait"],
            "nach": [":"], "erwartet": r"(ok\n){10}$", "n": 0, "direkt": True}


def _kernel():
    import cpa
    import emu
    if emu.fehlt() or cpa.fehlt(werkzeug=True):
        pytest.skip("emulator or CP/M tool chain missing")
    k = os.environ.get("K1520_PLUS_KERNEL") or KERNEL
    if not os.path.isfile(k):
        pytest.skip("no plus kernel file %s" % k)
    return k


def test_dsize_vor_dem_lesen():
    """host: the assignment is inside getxfile, under PLUSCFG, between estabur() and readi()"""
    q = (PROJECT_ROOT / "mutos-plus" / "kernel" / "c" / "sys1.c").read_text()
    block = q[q.index("estabur(0, ds, 0, 0, 2);"):]
    block = block[:block.index("readi(ip);")]
    assert "#ifdef PLUSCFG" in block and "u.u_dsize = ds;" in block


@gast
def test_gast_exec_unter_swap(tmp_path):
    s = M.messen(str(tmp_path / "lauf"), "C1P", "swapexec", kernel=_kernel(), p=profil())
    assert s["anfragen"]["klassen"]["swap"]["schreiben"][0] > 0, "no swapping, the test shows nothing"
    assert s["ok"], (s["ende"], s["res"], s["meldungen"], s.get("schirm"))


@gast
def test_gast_l3_n4(tmp_path):
    s = M.messen(str(tmp_path / "lauf"), "C1P", "L3", 4, kernel=_kernel())
    assert s["ok"], (s["ende"], s["res"], s["meldungen"], s.get("schirm"))
