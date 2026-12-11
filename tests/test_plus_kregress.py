"""Plan 60 R1: pytest shell of the kernel regression runner tools/plus/kregress.py.

Stage 0 (host, always):      python3 -m pytest -q tests/test_plus_kregress.py -m "not gast"
Stage 1 (guest, ~5 min):     K1520_PLUS=1 [K1520_PLUS_KERNEL=original|FILE] python3 -m pytest -q tests/test_plus_kregress.py
K1520_PLUS_KERNEL: 'original' or a kernel file; without it the kernel is built freshly in the guest (gastbau.py bauen, ~25 min).
Start guest runs in the background.
"""
import os
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
KREGRESS = PROJECT_ROOT / "tools" / "plus" / "kregress.py"
GASTBAU = PROJECT_ROOT / "tools" / "plus" / "gastbau.py"


def test_stufe0_katalog_stimmig():
    import kregress
    assert kregress.stufe0() == []


def test_stufe0_namen_eindeutig_und_alt_vollstaendig():
    import gastbau
    import kregress_katalog as kat
    k = kat.katalog()
    namen = [t["name"] for t in k]
    assert len(namen) == len(set(namen))
    alt = [t["name"] for t in k if t["gruppe"] == "ALT"]
    assert alt == [n for n, _ in gastbau.TESTS]
    assert all(t["stufe"] == 1 for t in k if t["gruppe"] == "ALT")


def test_stufe0_erkennt_fehler():
    import kregress
    import kregress_katalog as kat
    k = kat.katalog()
    assert kregress.stufe0(k + [dict(k[0])])                         # duplicate name
    schlecht = dict(k[0], soll=True)                                 # expected output required but absent
    assert any("expected output missing" in x for x in kregress.stufe0([schlecht]))
    assert any("unknown group" in x for x in kregress.stufe0([dict(k[0], gruppe="XYZ")]))
    assert any("incomplete" in x for x in kregress.stufe0([dict(k[0], fertig=("nope",))]))


def test_normalisierung():
    import kregress
    t = {"normal": ("zeit", "adressen", "laufzeit")}
    s = "Fri Dec 11 12:00:01 CET 1987  \r\n\n9A3C 1 x  0:02\n-rw-r--r--  1 root  35 Jan  1 00:00 t.c\n"
    assert kregress.normalisieren(t, s) == "<DATE>\n<ADR> 1 x  <TIME>\n-rw-r--r--  1 root  35 <MTIME> t.c\n"
    assert kregress.normalisieren({"normal": ()}, "a  \n\n b\n") == "a\n b\n"


def test_bewerten_als_uebergangsregel():
    import kregress
    import kregress_katalog as kat
    t = [x for x in kat.katalog() if x["name"] == "b3"][0]
    ok = kregress.bewerten_test(t, "original", {"b3": b"\treturn a + 1;\n"})
    assert ok[0] == "gleich"
    assert kregress.bewerten_test(t, "original", {"b3": b"x\n"})[0] == "ABWEICHUNG"
    assert kregress.bewerten_test(t, "original", {})[0] == "ABWEICHUNG"


@pytest.mark.gast
@pytest.mark.skipif(os.environ.get("K1520_PLUS") != "1", reason="long guest run (K1520_PLUS=1)")
def test_stufe1_ueber_cpa(tmp_path):
    arbeit = os.environ.get("MPLUS_ARBEIT") or str(tmp_path)
    kern = os.environ.get("K1520_PLUS_KERNEL")
    if not kern:
        r = subprocess.run([sys.executable, "-I", str(GASTBAU), "bauen", "--arbeit", os.path.join(arbeit, "bau")],
                           cwd=str(PROJECT_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if r.returncode == 77:
            pytest.skip("emulator or tool chain missing")
        assert r.returncode == 0, r.stdout.decode("latin-1")[-4000:]
        kern = os.path.join(arbeit, "bau", "mutos_1216")
    r = subprocess.run([sys.executable, "-I", str(KREGRESS), "lauf", "--stufe", "1", "--kernel", kern,
                        "--arbeit", os.path.join(arbeit, "lauf")],
                       cwd=str(PROJECT_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("latin-1")
    if r.returncode == 77:
        pytest.skip("emulator or tool chain missing")
    assert r.returncode == 0, out[-4000:]
    assert " 0 deviation(s)" in out, out[-4000:]
    assert "FAILURE" not in out, out[-4000:]


# ---- AP R2: test programs PROC / SIG / PIPE / MEM -------------------------------------------------------------------

def test_stufe0_r2_gruppen_und_programme():
    import kregress
    import kregress_katalog as kat
    k = {t["name"]: t for t in kat.katalog()}
    assert [(n, k[n]["gruppe"]) for n in ("proc", "fork", "sig", "pipe", "mem")] == \
        [("proc", "PROC"), ("fork", "PROC"), ("sig", "SIG"), ("pipe", "PIPE"), ("mem", "MEM")]
    for n in ("proc", "fork", "sig", "pipe", "mem"):
        assert k[n]["stufe"] == 1 and k[n]["regel"] == "zeilen"
        for pf in k[n]["fertig"]:       # source and prebuilt binary belong together (hash of .c plus extra files)
            assert kregress.fertig_stand(pf) == "aktuell", pf
    # every source of the folder is used by a catalog test
    benutzt = {pf for t in k.values() for pf in t["fertig"]}
    assert set(kregress.programme()) == benutzt


def test_stufe0_r2_quellhash_erkennt_aenderung(tmp_path, monkeypatch):
    import shutil
    import kregress
    shutil.copytree(kregress.SRC_DIR, tmp_path / "src")
    monkeypatch.setattr(kregress, "SRC_DIR", str(tmp_path / "src"))
    h = kregress.quellhash("kproc")
    assert h == kregress.quellhash("kproc")
    (tmp_path / "src" / "kgetppid.s").write_text("changed\n")      # extra file of kproc counts
    assert kregress.quellhash("kproc") != h
    h2 = kregress.quellhash("kmem")
    (tmp_path / "src" / "kmem.c").write_text("changed\n")
    assert kregress.quellhash("kmem") != h2


def test_zeilen_regel():
    import kregress
    assert kregress.zeilen_regel("a_b: ok\nend: ok\n") == []
    assert kregress.zeilen_regel("a: ok\n")                           # no final line: program did not finish
    assert kregress.zeilen_regel("a: FAIL got=1 want=2\nend: ok\n")
    assert kregress.zeilen_regel("a: rc=-1 errno=4\nend: ok\n")
    assert kregress.zeilen_regel("")


def test_programme_ascii_und_acht_zeichen():
    """K&R C for the MUTOS cc: ASCII only; global names significant to 8 characters must not collide."""
    import re
    import kregress
    for n in kregress.programme():
        for f in [n + ".c"] + kregress.EXTRA.get(n, []):
            b = open(os.path.join(kregress.SRC_DIR, f), "rb").read()
            assert all(c < 128 for c in b), f
        src = open(os.path.join(kregress.SRC_DIR, n + ".c")).read()
        glob = re.findall(r"^([a-z][a-z0-9_]*)\(", src, re.M)           # function definitions at column 0
        kurz = [g[:8] for g in glob]
        assert len(kurz) == len(set(kurz)), (n, glob)


def test_stufe0_r3_gruppen_extern_host():
    import kregress
    import kregress_katalog as kat
    k = {t["name"]: t for t in kat.katalog()}
    assert [(n, k[n]["gruppe"]) for n in ("fs", "fsb", "fsa", "dev", "boot", "bootmsg", "uname")] == \
        [("fs", "FS"), ("fsb", "FS"), ("fsa", "FS"), ("dev", "DEV"), ("boot", "BOOT"), ("bootmsg", "BOOT"), ("uname", "BOOT")]
    for n in ("fs", "fsb", "fsa", "dev", "boot"):
        assert k[n]["stufe"] == 1 and k[n]["regel"] == "zeilen" and k[n]["fertig"]
    assert k["bootmsg"]["host"] in kregress.HOST and k["bootmsg"]["normal"] == ("uhr",)
    assert k["uname"]["extern"] == {"uname": "userspace/ergaenzung/uname/fertig/uname.bin"}
    for t in k.values():
        for rel in t["extern"].values():
            assert os.path.isfile(os.path.join(kregress.WURZEL, rel)), rel
    assert kregress.stufe0() == []


def test_boot_regeln_und_uhr():
    import kregress
    schirm = ("                                                                        14:26:12\n"
              "remove mutos8000 boot - disk\ninsert mutos8000 root - disk on rk2\n"
              "floppy - drive......:   0   1   2   3\nmutos  - rk.........:   0   1   2   3\n"
              "mem = 196608\nsingle user login: .\nlogin_in_time: ok\n")
    assert kregress.bootmsg_regel(schirm) == []
    assert kregress.bootmsg_regel(schirm.replace("mem = 196608\n", ""))
    assert kregress.bootmsg_regel(schirm.replace("login_in_time: ok", "login_in_time: FAIL"))
    assert kregress.bootmsg_regel(schirm.replace("0   1   2   3", "0   1   3   2"))
    assert kregress.uname_regel("uname: not a mutos-plus kernel\n") == []
    assert kregress.uname_regel("MUTOS-PLUS 1.0 2\n") == []
    assert kregress.uname_regel("MUTOS 8000\n")
    t = {"normal": ("uhr",)}
    a = kregress.normalisieren(t, schirm)
    b = kregress.normalisieren(t, schirm.replace("14:26:12", "09:01:55"))
    assert a == b and "<CLOCK>" in a
    assert "mem = 196608" in a                                  # nothing else is masked
