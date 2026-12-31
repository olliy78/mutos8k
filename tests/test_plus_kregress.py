"""Plan 60 R1: pytest shell of the kernel regression runner tools/plus/kregress.py.

Stage 0 (host, always):      python3 -m pytest -q tests/test_plus_kregress.py -m "not gast"
Stage 1 (guest, ~3 min):     K1520_PLUS=1 [K1520_PLUS_KERNEL=original|FILE] python3 -m pytest -q tests/test_plus_kregress.py -k stufe1
Stage 2 (guest, ~45 min):    K1520_PLUS=1 [K1520_PLUS_KERNEL=original|FILE] python3 -m pytest -q tests/test_plus_kregress.py -k stufe2
K1520_PLUS_KERNEL: 'original' or a kernel file; without it the kernel is built freshly in the guest (gastbau.py bauen, ~25 min).
Stage 2 contains stage 1 (stage N = all tests up to N); it runs several guest sessions in parallel (up to 4 emulators).
Start guest runs in the background.
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT
from kernbau import kernbau

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
KREGRESS = PROJECT_ROOT / "tools" / "plus" / "kregress.py"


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


def test_stufe0_verdorbene_varianten_stimmig():
    """Plan 60 R7: every spoiled-kernel switch (gastbau.VARIANTEN) is distinct in its first 8 characters (guest cpp), sits in the
    source of its module under #ifdef/#ifndef, and the cc line of the module gets the switch; 'none' changes nothing.
    R6: the LAGE variants pad<N>/f8lage only set -DKREG_PAD=n in daten.c (`#ifndef KREG_PAD` there, default 0 = unchanged kernel)."""
    import re
    import gastbau
    lage = [n for n in gastbau.VARIANTEN if n.startswith("pad") or n == "f8lage"]
    slots = gastbau.SLOT_VARIANTEN                  # plan 61 T4: switches of param.h, checked by test_plus_uslot.py
    schalter = [sw for n, v in gastbau.VARIANTEN.items() if n not in lage and n not in slots for sw, _ in v.values()]
    assert len({x[:8] for x in schalter}) == len(schalter)
    for name, v in gastbau.VARIANTEN.items():
        for mod, (sw, weg) in v.items():
            if name == "f8lage" or name in slots or sw.startswith("KREG_PAD"):      # f8lage = f8 + padding, checked with f8
                continue
            src = (pfade.pfad("kernel", "c") / (mod + ".c")).read_text()
            assert re.search(r"^#if(n?)def %s$" % sw, src, re.M), (name, sw)
    daten = (pfade.pfad("kernel", "plus", "daten.c")).read_text()
    assert re.search(r"^#ifndef KREG_PAD$", daten, re.M) and re.search(r"^#define KREG_PAD 0$", daten, re.M)
    assert re.search(r"^char lagepad\[4 \+ KREG_PAD\]", daten, re.M)
    mk = (pfade.pfad("kernel", "plus", "mk1")).read_text() + (pfade.pfad("kernel", "plus", "mk2")).read_text() + (pfade.pfad("kernel", "plus", "Makefile")).read_text()
    assert gastbau.variante_anwenden(mk, "none") == mk
    for name, v in gastbau.VARIANTEN.items():
        neu = gastbau.variante_anwenden(mk, name)
        for mod, (sw, weg) in v.items():
            assert re.search(r"^\tx?cc .* -D%s -c \$\(SRC\)/%s\.c$" % (re.escape(sw), mod), neu, re.M), name
            if name in ("f8", "f8lage") and mod == "slp":       # plan 62 O2 put more of slp.c under PLUSCFG: f8 must keep it (else xlock/sureg are undefined)
                assert "-DPLUSCFG" in re.search(r"^\tx?cc .*/slp\.c$", neu, re.M).group(0)
    # the paddings of the LAGE group: 2, 16, 64, 256 bytes as the plan asks, and the control variant (original wakeup, no padding) lands the BSS where runout and the pipe channel of inode 46 share a hash chain
    import kregress_katalog as kat
    assert [gastbau.VARIANTEN[v]["daten"][0] for v in kat.LAGE_VARIANTEN] == ["KREG_PAD=%d" % n for n in (2, 16, 64, 256)]
    assert gastbau.VARIANTEN["f8lage"]["daten"][0] == "KREG_PAD=40"      # plan 51 P5: BSS 8D5E (8D36 + 40), runout and inode 46 in chain 43
    assert all(v in gastbau.VARIANTEN for v in kat.LAGE_VARIANTEN + kat.LAGE_KONTROLLE)


def test_stufe0_erkennt_fehler():
    import kregress
    import kregress_katalog as kat
    k = kat.katalog()
    assert kregress.stufe0(k + [dict(k[0])])                         # duplicate name
    schlecht = dict(k[0], name="nosoll")                             # expected output required but absent
    assert any("expected output missing" in x for x in kregress.stufe0([schlecht]))
    assert any("unknown group" in x for x in kregress.stufe0([dict(k[0], gruppe="XYZ")]))
    assert any("incomplete" in x for x in kregress.stufe0([dict(k[0], fertig=("nope",))]))


def test_normalisierung():
    import kregress
    t = {"normal": ("zeit", "adressen", "laufzeit")}
    s = "Fri Dec 11 12:00:01 CET 1987  \r\n\n9A3C 1 x  0:02\n-rw-r--r--  1 root  35 Jan  1 00:00 t.c\n"
    assert kregress.normalisieren(t, s) == "<DATE>\n<ADR> 1 x  <TIME>\n-rw-r--r--  1 root  35 <MTIME> t.c\n"
    assert kregress.normalisieren({"normal": ()}, "a  \n\n b\n") == "a\n b\n"


def test_bewerten_nur_regel():
    """A regel-only test (soll False) is judged by its rule alone."""
    import kregress
    import kregress_katalog as kat
    t = dict([x for x in kat.katalog() if x["name"] == "b3"][0], soll=False)
    ok = kregress.bewerten_test(t, "original", {"b3": b"\treturn a + 1;\n"})
    assert ok[0] == "gleich"
    assert kregress.bewerten_test(t, "original", {"b3": b"x\n"})[0] == "ABWEICHUNG"
    assert kregress.bewerten_test(t, "original", {})[0] == "ABWEICHUNG"


def test_bewerten_soll_und_regel(tmp_path, monkeypatch):
    """With an expected output the comparison AND the plausibility rule decide; `plus` falls back to the `original` file."""
    import kregress
    import kregress_katalog as kat
    t = dict([x for x in kat.katalog() if x["name"] == "b3"][0])
    (tmp_path / "original").mkdir()
    (tmp_path / "original" / "b3.txt").write_text("\treturn a + 1;\n")
    monkeypatch.setattr(kregress, "SOLL_DIR", str(tmp_path))
    assert kregress.bewerten_test(t, "original", {"b3": b"\treturn a + 1;\n"})[:2] == ("gleich", "soll")
    assert kregress.bewerten_test(t, "plus", {"b3": b"\treturn a + 1;\n"})[0] == "gleich"      # fallback to original
    s, _, m, d = kregress.bewerten_test(t, "original", {"b3": b"\treturn a + 2;\n"})
    assert s == "ABWEICHUNG" and d
    (tmp_path / "plus").mkdir()
    (tmp_path / "plus" / "b3.txt").write_text("\treturn a + 2;\n")
    assert kregress.bewerten_test(t, "plus", {"b3": b"\treturn a + 2;\n"})[0] == "ABWEICHUNG"   # soll equal, but the rule fails
    assert kregress.bewerten_test(t, "original", {"b3": b"\treturn a + 1;\n"})[0] == "gleich"


def test_normalisierung_ps_pstat():
    import kregress
    import kregress_katalog as kat
    k = {x["name"]: x for x in kat.katalog()}
    ps = ("tty owner     pid status      size cptime     command\n--- -----     --- ------      ---- ------ --- -------\n"
          "% -             0 SLP*runout    0k  15:24 97% system scheduler\n  ->           49 RUN*         64k   0:01  2% ps\n")
    ps2 = ps.replace("49", "57").replace("15:24", "15:30").replace("97%", "96%")
    assert kregress.normalisieren(k["b10"], ps) == kregress.normalisieren(k["b10"], ps2)
    assert "<P>" in kregress.normalisieren(k["b10"], ps) and "         0 SLP" in kregress.normalisieren(k["b10"], ps)
    assert kregress.normalisieren(k["b10"], ps) != kregress.normalisieren(k["b10"], ps.replace("SLP", "RUN"))
    pp = " LOC S  F PY  SIG UI TI CP NI PGR  PI PPI ADD SIZ  WCH LINK TEXT CLKT\nA11C 1  3  0    0  0 7F DD 14   0   0   0   0   0 8DD8    0    0     0\n" \
         "A170 3  1 32    0  0  C  0 14   2  57   2 200 100    0    0    0     0\n"
    pp2 = pp.replace("A11C", "A334").replace("8DD8", "8FF0").replace(" DD ", " DF ").replace(" 57 ", " 63 ")
    assert kregress.normalisieren(k["pp"], pp) == kregress.normalisieren(k["pp"], pp2)
    assert kregress.normalisieren(k["pp"], pp) != kregress.normalisieren(k["pp"], pp.replace("   0    0    0     0\n", "   0    5    0     0\n"))  # LINK
    assert kregress.normalisieren(k["pp"], pp) != kregress.normalisieren(k["pp"], pp.replace("1  3  0", "2  3  0"))      # state stays
    pf = "3 open files\n LOC FLG CNT INOD OFFS\n9EEE RW    5 91A2 3CD\n9EFE R     1 951A 9EEE\n"
    assert "3CD" in kregress.normalisieren(k["pf"], pf) and "9EEE" not in kregress.normalisieren(k["pf"], pf)
    pi = "8 active inodes\n LOC FLAGS  CNT DEVICE   INO   MODE NLK UID  SIZE/DEV\n907A   A      3  4,  2     2   41FF   8   0       144\n"
    assert "907A" not in kregress.normalisieren(k["pi"], pi) and "41FF" in kregress.normalisieren(k["pi"], pi)


def _kernel(arbeit):
    kern = os.environ.get("K1520_PLUS_KERNEL")
    if not kern:
        kern = os.path.join(kernbau(os.path.join(arbeit, "bau")), "mutos_1216")
    return kern


def _stufe(arbeit, stufe):
    kern = _kernel(arbeit)
    ref = "original" if kern == "original" else "plus"             # `plus` falls back to the original expected output per test
    r = subprocess.run([sys.executable, "-I", str(KREGRESS), "lauf", "--stufe", str(stufe), "--kernel", kern, "--referenz", ref,
                        "--arbeit", os.path.join(arbeit, "lauf%d" % stufe)],
                       cwd=str(PROJECT_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("latin-1")
    if r.returncode == 77:
        pytest.skip("emulator or tool chain missing")
    assert r.returncode == 0, out[-6000:]
    assert " 0 deviation(s)" in out, out[-6000:]
    assert "FAILURE" not in out, out[-6000:]


@pytest.mark.gast
@pytest.mark.skipif(os.environ.get("K1520_PLUS") != "1", reason="long guest run (K1520_PLUS=1)")
def test_stufe2_ueber_cpa(tmp_path):
    """Stage 2 (contains stage 1): GRENZ, MOUNT, DEV raw, KONS, TYPEN, SWAP; parallel guest sessions."""
    _stufe(os.environ.get("MPLUS_ARBEIT") or str(tmp_path), 2)


@pytest.mark.gast
@pytest.mark.skipif(os.environ.get("K1520_PLUS") != "1", reason="long guest run (K1520_PLUS=1)")
def test_stufe1_ueber_cpa(tmp_path):
    arbeit = os.environ.get("MPLUS_ARBEIT") or str(tmp_path)
    kern = os.environ.get("K1520_PLUS_KERNEL")
    if not kern:
        kern = os.path.join(kernbau(os.path.join(arbeit, "bau")), "mutos_1216")
    ref = "original" if kern == "original" else "plus"             # `plus` falls back to the original expected output per test
    r = subprocess.run([sys.executable, "-I", str(KREGRESS), "lauf", "--stufe", "1", "--kernel", kern, "--referenz", ref,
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
    benutzt = {pf for t in k.values() for pf in t["fertig"]} | {pf for p in kat.PLATTEN.values() for pf in p.get("fertig", ())}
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
            assert os.path.isfile(pfade.ort(rel)), rel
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


# ---- AP R5: stage 2 (jobs, floppy changes, host extractors) ------------------------------------------------------------------

def test_stufe0_r5_jobs_und_gruppen():
    import kregress
    import kregress_katalog as kat
    k = {t["name"]: t for t in kat.katalog()}
    assert {t["gruppe"] for t in k.values() if t["stufe"] == 2} == {"GRENZ", "MOUNT", "DEV", "SWAP", "KONS", "TYPEN", "MEM", "FP", "PROC", "SIG"}
    assert all(t["job"] in ("s1", "um", "fair", "bt") and t["boot"] == 1 and t["kern"] == ("plus" if t["job"] == "fair" else "alle") for t in k.values() if t["stufe"] == 1)     # stage 1: one boot each, side by side
    assert all(k[n]["kern"] == "plus" for n in k if k[n]["job"] in ("t3", "sw3"))          # the original kernel cannot boot a type 3 root
    assert all(k[n]["boot"] == 2 for n in ("kons2", "t2kons2", "t3kons2"))
    # stage N contains stage 1 ... N; plus-only tests drop out for the original kernel
    s1 = kregress.auswaehlen(1)
    s2 = kregress.auswaehlen(2)
    assert [t["name"] for t in s2[:len(s1)]] == [t["name"] for t in s1]
    assert not [t for t in kregress.auswaehlen(2, None, "original") if t["kern"] == "plus"]
    assert {t["job"] for t in kregress.auswaehlen(2, None, "original")} == {"s1", "um", "bt", "g2", "sw", "t2", "mem", "mm"}
    assert {t["job"] for t in kregress.auswaehlen(2)} == set(kat.JOBS) - {"la", "bau", "ergA", "ergB", "xcc", "fpa"}      # stage 3 adds these
    assert {t["job"] for t in kregress.auswaehlen(3)} == set(kat.JOBS)
    assert {t["job"] for t in kregress.auswaehlen(3, None, "original")} == {"s1", "um", "bt", "g2", "sw", "t2", "mem", "mm", "la"}      # BAU, LAST, type 3: plus only
    assert kregress.stufe0() == [] or all("expected output missing" in x for x in kregress.stufe0())


def test_befehle_uebersetzen_und_marken():
    import kregress_lauf as L
    b, namen, evict = L.befehle_uebersetzen(["a", ("wechsel", "voll"), "b", ("wechsel", "m1", "roh"), "c", ("wechsel", 0), ("wechsel", "voll")])
    assert namen == ["haupt", "voll", "m1"]
    assert b == ["a", ("wechsel", 1), "b", ("wechsel", 2), "c", ("wechsel", 0), ("wechsel", 1)]
    # marker numbers as in gastlauf.skript: one per command, two per change; the change is announced by the first of its two
    assert evict == [2, 8, 10]
    import gastlauf
    text, nmark = gastlauf.skript("/x", [{}] * 3, b, 1000)
    for n in evict:
        assert "/etc/umount\\s/dev/rk3;cat\\s/tmp/fertig%d\\r" % n in text
    assert nmark == 11


def test_skript_flicken():
    import kregress_lauf as L
    import gastlauf
    b, _, evict = L.befehle_uebersetzen([("wechsel", "voll"), "x", ("wechsel", "m1", "roh")])
    text, _ = gastlauf.skript("/x", [{}] * 3, b, 1000)
    t = L.skript_flicken(text, 1, evict)
    assert t.count("cat\\s/usr/lib/libc.a>/dev/null;cat\\s/tmp/fertig1\\r") == 1       # change 1: with eviction
    assert "cat\\s/usr/lib/libc.a>/dev/null;cat\\s/tmp/fertig4" not in t               # the "roh" change: without
    t2 = L.skript_flicken(text, 2, evict)
    assert "/bin/mount" in t2 and "/etc/mount" not in t2 and "/etc/umount" not in t2


def test_konfig_patchblock():
    import kregress_lauf as L
    com = L.konfig((1, 1, 3, 1))
    i = com.find(b"M8KCFG")
    blk = com[i:i + 128]
    assert list(blk[36:40]) == [1, 1, 3, 1] and sum(blk) % 256 == 0
    assert list(L.konfig((1, 1, 2, 1))[i + 36:i + 40]) == [1, 1, 2, 1]


def test_regeln_swapps_und_diskcheck():
    import kregress
    ps = "tty owner pid status size cptime command\n" + "".join("-  - %2d SLP  12k 0:01 1%% /tmp/swl 8\n" % i for i in range(4)) + "-  - 30 RUN* 20k 0:01 1% ps\n"
    pst = " LOC S  F\n" + "".join("A1%02X 3  1\n" % i for i in range(12))
    assert kregress.swapps_regel(ps + "==\n" + pst) == []
    assert kregress.swapps_regel(ps.replace("SLP", "SLP*") + "==\n" + pst)          # nobody swapped out
    assert kregress.swapps_regel(ps + "==\n" + pst.split("\n")[0] + "\nA100 3 1\n")   # too few processes
    assert kregress.diskcheck_regel("tmp: ok\nusr: ok\nroot: warnings=2\nd0: ok\nend: ok\n") == []
    assert kregress.diskcheck_regel("tmp: ok\nusr: FAIL exit 2 x\nroot: ok\nd0: ok\nend: ok\n")
    assert kregress.diskcheck_regel("tmp: ok\nend: ok\n")


def test_b6_sekundengrenze():
    """`date` may fall on the next second (plan 68 M7c), another ten seconds are a deviation"""
    import kregress
    import kregress_katalog as kat
    b6 = [t for t in kat.katalog() if t["name"] == "b6"][0]
    n = [kregress.normalisieren(b6, "Mon Oct 26 13:06:%s GMT 2026\n" % s) for s in ("22", "23", "32")]
    assert n[0] == n[1] != n[2]


def test_swap_last_gemeinsam():
    """test_plus_cpa_k65.py and kregress use the same swap logic (tools/plus/swap_last.py)."""
    import seg0karte
    import swap_last
    assert "int main" not in swap_last.SWL_C and "children %d good %d bad %d" in swap_last.SWL_C
    assert swap_last.SWAP[3] == (1026, 414)
    # plan 68 M7c: the larger processes only on the EM1024, 4 of them do not fit into the swap area of a type 1 floppy
    assert swap_last.swl_c() == swap_last.swl_c("em256") == swap_last.SWL_C
    assert swap_last.swl_c("em1024+mapper") == "#define FAT\n" + swap_last.SWL_C
    ohne = re.sub(r"(?s)#ifdef FAT\n.*?(?:#else\n(.*?))?#endif\n", lambda m: m.group(1) or "", swap_last.SWL_C)
    assert "bloat" not in ohne and "fat" not in ohne and "int f, t[3];" in ohne
    log = "".join("[wp16] x WR em:%04X)=%02X U8001\n" % (seg0karte.postfach()[0] + i, v) for i, v in [(0, 0), (1, 2), (4, 0), (5, 0), (6, 0xC0), (7, 0), (8, 2), (9, 0), (10, 0),
                                                                                  (11, 0), (12, 4), (13, 0), (2, 1)])
    anf = swap_last.anfragen(log)
    assert isinstance(anf, list)


def test_kons_regel():
    import kregress
    gut = "".join("/dev/rrk%d:\nfiles %6d (r=1,d=1,b=0,c=0)\nused %6d (i=1,ii=0,iii=0,d=4)\nfree %6d\nmissing    0\n/dev/rrk%d:\n" % (i, 5, 9, 99, i) for i in range(4))
    assert kregress.kons_regel(gut) == []
    assert kregress.kons_regel(gut.replace("missing    0", "missing    3", 1))              # a finding
    assert kregress.kons_regel(gut + "dup 5\n")
    orph = gut.replace("/dev/rrk2:\nfiles", "/dev/rrk2:\nfiles") + "     entries  link cnt\n26\t0\t1\n"
    assert kregress.kons_regel(orph) and kregress.EIGENE_REGELN["kons_t2"](orph) == []       # only the type 2 root may carry the orphan inode


# ---- plan 60 R6: deadline per command (hang), stage 3 ---------------------------------------------------------------------------

def test_haenger_ueberwachung_beendet_den_lauf(tmp_path):
    """cpa_lauf.lauf_ueberwacht: the first `screen NOT matched (cap)` of the debugger log ends the run (the process group is killed) long before the
    process would; the record names the failed marker.  A process that ends by itself gives None; a cap that ran out in the last seconds counts too."""
    import time
    import cpa_lauf
    log = tmp_path / "l.log"
    skript = ('echo \'(dbg) gscreen "END3" 1000\'; echo "   ran 1000 cyc, screen NOT matched (cap)"; '
              'echo \'(dbg) gscreen "END4" 1000\'; sleep 60')
    t0 = time.time()
    with open(log, "w") as lf:
        h = cpa_lauf.lauf_ueberwacht(["sh", "-c", skript], lf, str(log), takt=0.2)
    assert time.time() - t0 < 10
    assert h == {"muster": "END3", "cap": 1000, "grund": "cap"}
    with open(log, "w") as lf:
        h = cpa_lauf.lauf_ueberwacht(["sh", "-c", 'echo \'(dbg) gscreen "END1" 5\'; echo "   screen matched after 3 cyc"'], lf, str(log), takt=0.2)
    assert h is None
    with open(log, "w") as lf:
        h = cpa_lauf.lauf_ueberwacht(["sh", "-c", 'echo \'(dbg) gscreen "ENDES" 5\'; echo "   ran 5 cyc, screen NOT matched (cap)"'], lf, str(log), takt=0.2)
    assert h == {"muster": "ENDES", "cap": 5, "grund": "cap"}
    with open(log, "w") as lf:                                   # wall clock limit
        h = cpa_lauf.lauf_ueberwacht(["sh", "-c", 'echo \'(dbg) gscreen "END1" 5\'; sleep 60'], lf, str(log), wanduhr=1, takt=0.2)
    assert h == {"muster": "END1", "cap": 5, "grund": "wanduhr"}


def test_marken_frist_und_zyklen():
    import kregress_katalog as kat
    import kregress_lauf as L
    t = [kat.test("a", "ALT", 1, ["x", ("wechsel", 0), "y"], regel="b1"), kat.test("b", "ALT", 1, [], host="bootschirm", regel="bootmsg"),
         kat.test("c", "ALT", 1, ["z"], regel="b1")]
    z = L.marken_zuordnung(t)
    assert z == {1: "a", 2: "a", 3: "a", 4: "a", 5: "c"}                       # a floppy change takes two markers
    gem = {"a": 100_000_000, "c": 900_000_000}
    caps = L.marken_caps(z, gem)
    assert caps[1] == kat.FRIST_MIN and caps[5] == 2 * 900_000_000             # at least the minimum, else factor x measured
    assert kat.frist_fuer("neu", gem) == kat.FRIST_STANDARD
    log = ('(dbg) gscreen "END1" 5\n  ... 10 cyc (Maschine)\n   screen matched after 42 cyc\n  |x|\n(dbg) gscreen "END2" 5\n   screen matched after 7 cyc\n'
           '(dbg) gscreen "END5" 5\n   ran 5000 cyc, screen NOT matched (cap)\n')
    zy = L.marken_zyklen(log)
    assert zy == {1: (True, 42), 2: (True, 7), 5: (False, 5000)}
    assert L.test_zyklen(z, zy) == {"a": 42}                                    # the marker that did not match is not a measurement
    h = L.haenger_bericht({"muster": "END5", "cap": 5, "grund": "cap"}, z, 1)
    assert h["test"] == "c" and h["marker"] == 5
    assert L.haenger_bericht({"muster": "login:", "cap": 5, "grund": "cap"}, z, 1)["test"] is None


def test_haenger_urteil():
    import kregress
    import kregress_katalog as kat
    t = [kat.test(n, "ALT", 1, ["x"], regel="b1") for n in ("a", "b", "c")] + [kat.test("h", "ALT", 1, [], host="bootschirm", regel="bootmsg")]
    h = {"s1": {"test": "b", "marker": 2, "cap": 5, "grund": "cap", "boot": 1, "muster": "END2"}}
    u = [kregress.haenger_urteil(x, t, h) for x in t]
    assert u[0] is None and u[1].startswith("Haenger bei b") and u[2].startswith("not run") and u[3].startswith("not run")
    assert kregress.haenger_urteil(t[0], t, {}) is None


def test_plan_abhaengigkeiten_und_frist(tmp_path):
    """kregress_lauf.plan: dependencies, at most N at once, a process over its wall clock limit is killed (exit 124)."""
    import time
    import kregress_lauf as L
    def it(n, cmd, deps=(), limit=None):
        return {"name": n, "argv": ["sh", "-c", cmd], "deps": list(deps), "limit": limit, "log": str(tmp_path / (n + ".log"))}
    t0 = time.time()
    r = L.plan([it("a", "sleep 0.3; echo a"), it("b", "echo b", ["a"]), it("c", "sleep 60", limit=1),
                {"name": "d", "argv": lambda: None, "deps": [], "limit": None, "log": str(tmp_path / "d.log")}], max_gleichzeitig=2)
    assert time.time() - t0 < 30
    assert r["a"][0] == 0 and r["b"][0] == 0 and r["c"][0] == 124 and r["d"][0] == 4
    assert (tmp_path / "b.log").read_text() == "b\n"


def test_stufe3_katalog_und_regeln():
    import kregress
    import kregress_katalog as kat
    k = {t["name"]: t for t in kat.katalog()}
    s3 = [t for t in k.values() if t["stufe"] == 3]
    assert {t["gruppe"] for t in s3} == {"BAU", "LAGE", "LAST", "FP"}
    assert {t["job"] for t in s3} == {"la", "bau", "ergA", "ergB", "xcc", "fpa"}          # fpa: the 16 floating point groups of plan 64 U3
    la = [t["name"] for t in s3 if t["job"] == "la"]
    assert la[:14] == ["la_" + n for n, _ in __import__("gastbau").TESTS] and la[14:] == ["la_swap", "la_swapps", "la_swapreq"]      # ALT first, then the swap load
    assert "/tmp/la_b1 " in k["la_b1"]["befehle"][0] and "/tmp/la_b10 " in k["la_b10"]["befehle"][0] and "/tmp/b1\\b" not in k["la_b10"]["befehle"][0]
    # the selected erg programs exist and are split over the jobs without gaps or overlap
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
    import erg
    teil = kat.erg_teilung(erg.programme())
    assert sorted(sum(teil.values(), [])) == sorted(kat.ERG_AUSWAHL) and set(teil) == set(kat.ERG_JOBS)
    assert all(kat.JOBS[j].get("extern") for j in ("bau", "ergA", "ergB", "xcc"))
    # rules of BAU and LAST
    gut = "fixpunkt: ja\nk1_sha256: " + "a" * 64 + "\nkandidat_sha256: " + "a" * 64 + "\nexit: 0\n"
    assert kregress.bau_regel(gut) == []
    assert kregress.bau_regel(gut.replace("fixpunkt: ja", "fixpunkt: NEIN"))
    assert kregress.bau_regel(gut.replace("kandidat_sha256: a", "kandidat_sha256: b"))
    res = "RESULT erg x ok\nRESULT erg y ok (known)\nLAST erg: 2 ok, 0 FAIL\nexpected: 2\nexit: 0\n"
    assert kregress.last_regel(res) == []
    assert kregress.last_regel(res.replace("RESULT erg x ok", "RESULT erg x FAIL output differs"))
    assert kregress.last_regel(res.replace("LAST erg: 2 ok, 0 FAIL\n", ""))                 # killed at the limit: no LAST line
    assert kregress.last_regel(res.replace("expected: 2", "expected: 3"))
    # frist file: only names of the catalog
    assert all(n in k for n in kat.fristen_gemessen())


def test_pstat_p_lage_maskiert_adressabhaengige_spalten():
    """LAGE: TI and LINK of `pstat -p` follow kernel addresses; only with lage=True they are masked (Soll and Ist), all else still compared."""
    import kregress
    kopf = " LOC S  F PY  SIG UI TI CP NI PGR  PI PPI ADD SIZ  WCH LINK TEXT CLKT\n"
    t = {"normal": ("pstat_p",)}
    a = kopf + "<ADR> 3 1 32 0 0 C <CP> 14 2 <PID> 2 200 100 0 0 0 0\n"
    b = a.replace(" C ", " D ")
    assert kregress.normalisieren(t, a) == kregress.normalisieren(t, b)           # plan 62 O8: TI (p_time of a young process) is masked in every run
    assert kregress.normalisieren(t, a, True) == kregress.normalisieren(t, b, True)
    c = a.replace("100 0 0 0 0", "100 0 7 0 0")                      # a nonzero LINK
    assert kregress._pstat_p_lage(kregress.normalisieren(t, a)) == kregress.normalisieren(t, c, True)
    assert kregress.normalisieren(t, a.replace(" 14 2 ", " 15 2 "), True) != kregress.normalisieren(t, a, True)   # NI still compared


def test_referenz_plus_maskiert_adressabhaengige_spalten():
    """Plan 65 L4 moved the BSS by 156 bytes: in stage 2 `pp` showed init with a nonzero LINK (another sleeper in its slpque hash chain).
    Against reference plus the LAGE masks apply always; against the original reference the column is still compared."""
    import kregress
    import kregress_katalog as kat
    t = [x for x in kat.katalog() if x["name"] == "pp"][0]
    # raw `pstat -p` of the stage-2 run of the L4 kernel (sha256 6e38118d...)
    ist = ("4 processes\n LOC S  F PY  SIG UI TI CP NI PGR  PI PPI ADD SIZ  WCH LINK TEXT CLKT\n"
           "9C24 1  3  0    0  0 7F E3 14   0   0   0   0   0 88E0    0    0     0\n"
           "9C40 1  0 1E    0  0 7F  0 14   0   1   0  2B 100 9C40    0    0     0\n"
           "9C5C 1  1 1E    0  0 7F  0 14   2   2   1 100 100 9C5C 9C40    0     0\n"
           "9C78 3  1 32    0  0  C  2 14   2  57   2 200 100    0    0    0     0\n")
    assert kregress.bewerten_test(t, "plus", {"pp": ist.encode()})[0] == "gleich"
    assert kregress.bewerten_test(t, "original", {"pp": ist.encode()})[0] == "ABWEICHUNG"
    siz = ist.replace(" 100 100 9C5C", " 100  40 9C5C")                 # SIZ is not address-derived: still a deviation under plus
    assert kregress.bewerten_test(t, "plus", {"pp": siz.encode()})[0] == "ABWEICHUNG"


def test_bau_fehler_erkennt_unbrauchbare_programme():
    """kregress bauen must not store a binary when cc/as/ld reported errors (a kfp with undefined symbols was stored once, plan 64 U2)"""
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
    import kregress as K
    assert K.bau_fehler("Undefined:\n_fpsb\n_end\nkfp1.o: internal error: symbol not found") == "Undefined:"
    assert K.bau_fehler("ld:kfp.o: cannot open") == "cannot open"
    assert K.bau_fehler("/mnt/kfp.c: 15: Can't find include file setjmp.h") == "Can't find"
    assert K.bau_fehler("") is None and K.bau_fehler(None) is None
    assert K.bau_fehler("/mnt/x.c: 12: warning: something harmless") is None


def test_xcc_originalquellen_nur_an_markierten_zeilen_verschieden():
    """kregress_last.XCC_ORIGINAL: the copies of the unchanged date.c / dd.c / ed.c differ from the mutos-plus sources only by lines marked `mutos-plus`
    (so a change of those programs on the branch cannot silently drift away from the byte comparison with the shipped binaries)"""
    import difflib
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
    import kregress_last as KL
    assert set(KL.XCC_ORIGINAL) == {"date", "dd", "ed", "size"}
    for n, rel in KL.XCC_ORIGINAL.items():
        alt = pfade.pfad(rel).read_text(encoding="latin-1").splitlines()
        neu = pfade.pfad("userspace", n, n + ".c").read_text(encoding="latin-1").splitlines()
        diff = [z for z in difflib.unified_diff(alt, neu, lineterm="", n=0) if z[:1] in "+-" and z[:3] not in ("+++", "---")]
        assert diff, n
        added = [z for z in diff if z[0] == "+"]
        # every added line is part of a marked change: the marker is on the added lines of the block (see the comments in the sources)
        assert any("mutos-plus" in z for z in added), n
        assert len(diff) <= {"date": 40, "size": 40}.get(n, 8), (n, diff)        # date: plan 50 R4, four-digit years; size: plan 68 F1
    for n in ("date", "size"):
        assert pfade.pfad(KL.XCC_ORIGINAL[n]).read_bytes() == (PROJECT_ROOT / "mutos8000" / "userspace" / n / (n + ".c")).read_bytes()


def test_f8lage_kontrolle_kollidiert_im_aktuellen_layout():
    """plan 64 U5: the LAGE control f8lage can only show F8 when `runout` and the pipe channel of inode 46 share a sleep hash chain; the BSS layout
    (bss.s) and the measured start of the control kernel (original wakeup, text+data 9724H with the emulator) must keep that so"""
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
    import gastbau
    bss = (pfade.pfad("kernel", "plus", "bss.s")).read_text()
    # earlier layouts (measured red: 9724 -> chain 57 before plan 65 L1, 877A -> 60 after plan 62 O8) were computed with the BSS before plan 65 L4
    vor_l4 = "\n".join(z for z in bss.split("\n") if "_ttyrx" not in z and "_ttyibuf" not in z)
    assert gastbau.lage_kollision(0x9724, vor_l4) == (57, 57)
    assert gastbau.lage_kollision(0x877A, vor_l4) == (60, 60)
    assert gastbau.lage_kollision(0x9724 + 132, vor_l4) == (62, 61)          # the old control (pad 132) missed
    # plan 65 L4 (BSS +156, f8lage text+data 88CC without padding, work/l4v/s3/lage/bau_f8lage.log): pad 0 misses, pad 20 hits
    assert gastbau.lage_kollision(0x88CC, bss) == (7, 6)
    assert gastbau.lage_kollision(0x88CC + 20, bss) == (7, 7)
    assert gastbau.lage_kollision(0x8CA2 + 20, bss)[0] != gastbau.lage_kollision(0x8CA2 + 20, bss)[1]     # plan 50 R3: the old pad misses
    assert gastbau.lage_kollision(0x8CA2 + 28, bss) == (38, 38)
    assert gastbau.lage_kollision(0x8D36 + 28, bss) == (43, 42)     # plan 51 P5: the old pad misses (measured: control stayed green)
    assert gastbau.lage_kollision(0x8D36 + 40, bss) == (43, 43)
    assert gastbau.lage_kollision(0x8D52 + 40, bss) == (44, 44)     # plan 68 F1 (measured text+data of the f8lage kernel): pad 40 still hits
    import re
    assert re.search(r'"f8lage": \{"slp": \("KREGV_F8", \(\)\), "daten": \("KREG_PAD=40", \(\)\)\}', (PROJECT_ROOT / "tools" / "plus" / "gastbau.py").read_text())


def test_marker_je_diskette_gleich_dem_skript():
    """plan 64 U5: gastlauf.markierungen (marker files put on each source disk) must be exactly what the debugger script reads from the disk that is
    mounted at that moment (`cat fertigN` after a `mount D .../d<k>.hfe`; a wechsel step reads fertig<n> from the work disk A and fertig<n+1> from the new disk)"""
    import re
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
    import gastlauf
    for befehle, ndisk in ((["a", ("wechsel", 1), "b", "c"], 2),
                           (["a", ("wechsel", 1), "b", "c", ("wechsel", 2), "d", "e"] + ["t%d" % i for i in range(20)], 3),
                           (["a", ("wechsel", 1), "b", ("wechsel", 0), "c", ("wechsel", 2), "d"], 3),
                           (["a", "b"], 1)):
        skript, nmark = gastlauf.skript("/x", [None] * ndisk, befehle, 1000)
        mp = gastlauf.markierungen(befehle, ndisk)
        gelesen = [set() for _ in range(ndisk)]
        aktuell = 0
        for z in skript.splitlines():
            m = re.match(r"mount D /x/d(\d+)\.hfe", z)
            if m:
                aktuell = int(m.group(1))
            for n in re.findall(r"cat\\s(?:/tmp/)?fertig(\d+)", z.replace("\\s", "\\s")):
                if "/tmp/fertig" in z.replace("\\s", " ") or "cat\\s/tmp/fertig" in z:
                    continue                       # read from work disk A (qa)
                gelesen[aktuell].add(int(n))
        # drive D starts with d0.hfe: the first mount line of the script is the boot one
        assert [sorted(x) for x in gelesen] == [sorted(x) for x in mp], (befehle, gelesen, mp)
        assert sum(len(x) for x in mp) + sum(1 for b in befehle if isinstance(b, tuple)) == nmark


# ---- plan 62 O8: pstat -p, the TI column (p_time) is timing dependent; everything else stays compared --------------------------------------
PP_KOPF = "4 processes\n LOC S  F PY  SIG UI TI CP NI PGR  PI PPI ADD SIZ  WCH LINK TEXT CLKT\n"
PP_ZEILEN = ["9AD2 1  3  0    0  0 7F C9 14   0   0   0   0   0 878E    0    0     0",
             "9AEE 1  0 1E    0  0 7F  0 14   0   1   0  2B 100 9AEE    0    0     0",
             "9B0A 1  1 1E    0  0 7F  0 14   2   2   1 100 100 9B0A    0    0     0",
             "9B26 3  1 32    0  0  C  0 14   2  57   2 200 100    0    0    0     0"]


def _pp(zeilen):
    from kregress import normalisieren, _pstat_p_zeit
    return normalisieren({"normal": ["pstat_p"]}, PP_KOPF + "\n".join(zeilen) + "\n")


def test_pp_ti_der_jungen_prozesse_wird_maskiert_7f_bleibt():
    from kregress import _pstat_p_zeit
    a = _pp(PP_ZEILEN)
    b = _pp(PP_ZEILEN[:3] + [PP_ZEILEN[3].replace(" C  0", " D  0")])        # the pstat process: 0xC -> 0xD
    assert a == b and "<TI>" in a
    assert " 7F " in a                                                             # the saturated value stays visible
    # the reference file is masked the same way, without re-recording
    soll = open(os.path.join(os.path.dirname(__file__), "kregress", "soll", "original", "pp.txt")).read()
    assert "<TI>" in _pstat_p_zeit(soll.rstrip("\n")) and " C " in soll         # the file itself still holds the raw 0xC


def test_pp_alle_anderen_spalten_bleiben_im_vergleich():
    """every column except LOC, TI (young), CP, PI (not 0/1/2) and non-zero WCH/LINK/TEXT is still compared: a change there changes the text"""
    basis = _pp(PP_ZEILEN)
    maskiert = {0, 6, 7}
    for zeile in range(4):
        felder = PP_ZEILEN[zeile].split()
        for i in range(18):
            if i in maskiert or (i == 10 and felder[i] not in ("0", "1", "2")) or (i in (14, 15, 16) and felder[i] != "0"):
                continue
            neu = list(felder)
            neu[i] = "7E" if neu[i] == "7F" else (neu[i] + "1")
            if i == 6:
                continue
            zl = list(PP_ZEILEN)
            zl[zeile] = " ".join(neu)
            assert _pp(zl) != basis, (zeile, i)
    # the masked ones: LOC, CP, a young TI, a pid > 2, a non-zero WCH change nothing
    felder = PP_ZEILEN[3].split()
    for i, v in ((0, "1111"), (7, "FF"), (6, "5"), (10, "99")):
        neu = list(felder)
        neu[i] = v
        zl = PP_ZEILEN[:3] + [" ".join(neu)]
        assert _pp(zl) == basis, i
    zl = list(PP_ZEILEN)
    zl[0] = zl[0].replace("878E", "1234")                                           # a non-zero WCH stays an address
    assert _pp(zl) == basis
    zl[3] = zl[3].replace(" 100    0    0    0     0", " 100 1234    0    0     0")  # but 0 -> non-zero WCH is visible
    assert _pp(zl) != basis
    # a fixed process that stops showing the saturated 7F is NOT hidden: the mask treats every value but 7F as "young", so 7F -> 0 turns `7F` into `<TI>`
    zl = list(PP_ZEILEN)
    zl[0] = zl[0].replace(" 7F ", "  0 ")
    assert _pp(zl) != basis


# ---- plan 61 T8: stage 3 for the EM1024 kernel (--referenz em1024) ----------------------------------------------------------------------------

def test_em1024_bauziel_und_extern_befehle():
    import kregress_katalog as kat
    import kregress_lauf as L
    assert [kat.ziel_fuer(r) for r in kat.REFERENZEN] == ["em256", "em256", "em1024"]
    for job in ("bau", "xcc", "ergA"):
        alt, neu = L.extern_argv(job, "K", "/j"), L.extern_argv(job, "K", "/j", "em1024")
        assert alt == L.extern_argv(job, "K", "/j", "em256") and "--em" not in alt and "--ziel" not in alt
        if job == "bau":
            assert neu == alt + ["--ziel", "em1024"]
            assert alt[:3] == ["env", "-u", "MUTOS_USR_DISK"]       # the hard disk build refuses it (plan 68 M7c)
        else:
            i = neu.index("--em")
            assert neu[i + 1] == "em1024+mapper" and neu[:i] + neu[i + 2:] == alt


@pytest.mark.parametrize("referenz", ["plus", "em1024"])
def test_em1024_stufe3_plan(tmp_path, monkeypatch, referenz):
    """the items of stage 3: the variants are built for the target of the reference, BAU and LAST run for it; nothing changes for `plus`"""
    import argparse
    import kregress
    import kregress_lauf as L
    gesehen = []

    class Halt(Exception):
        pass

    def plan(items, *a):
        for it in items:
            gesehen.append((it["name"], it["argv"]() if callable(it["argv"]) else it["argv"]))
        raise Halt

    monkeypatch.setattr(L, "plan", plan)
    a = argparse.Namespace(arbeit=str(tmp_path), nur=None, jobs=None, kernel="K", referenz=referenz, lage_variante=None, lage_kontrolle=True,
                           lage_kernel=None, json=None)
    with pytest.raises(Halt):
        kregress.cmd_lauf3(a, kregress.auswaehlen(3), b"")
    items = dict(gesehen)
    gross = referenz == "em1024"
    for v in ("pad2", "pad16", "pad64", "pad256", "f8lage"):
        argv = items["bau_" + v]
        assert argv[argv.index("--var") + 1] == v and ("--ziel" in argv) == gross, argv
        assert not gross or argv[argv.index("--ziel") + 1] == "em1024"
    assert ("--ziel" in items["bau"]) == gross
    assert ("--em" in items["ergA"]) == gross and ("--em" in items["xcc"]) == gross


@pytest.mark.parametrize("referenz,em,soll", [("em1024", None, "em1024+mapper"), ("plus", None, None), ("em1024", "em1024", "em1024")])
def test_em1024_referenz_waehlt_die_karte(monkeypatch, referenz, em, soll):
    import kregress
    import cpa
    import gast_as
    gesehen = []
    monkeypatch.setenv("MUTOS_EM", "")
    monkeypatch.delenv("MUTOS_EM")
    monkeypatch.setattr(cpa, "fehlt", lambda **k: False)
    monkeypatch.setattr(gast_as, "pruefe_hilfsmittel", lambda: None)
    monkeypatch.setattr(kregress, "cmd_lauf", lambda a: gesehen.append(os.environ.get("MUTOS_EM")) or 0)
    kregress.main(["lauf", "--kernel", "K", "--referenz", referenz, "--arbeit", "x"] + (["--em", em] if em else []))
    assert gesehen == [soll]


def test_em1024_f8lage_eigene_lage(monkeypatch):
    """the EM1024 kernel: other padding of f8lage, inode table below the text (abs.s), pipe channel of inode entry 34"""
    import gastbau
    import seg0karte
    monkeypatch.setattr(gastbau, "ZIEL", "em256")
    assert gastbau.variante_schalter("f8lage")["daten"][0] == "KREG_PAD=40" and gastbau.F8_EINTRAG["em256"] == 46
    monkeypatch.setattr(gastbau, "ZIEL", "em1024")
    assert gastbau.variante_schalter("f8lage")["daten"][0] == "KREG_PAD=1820"
    assert gastbau.variante_schalter("pad256") == gastbau.VARIANTEN["pad256"]
    mk = pfade.pfad("kernel", "plus", "Makefile").read_text()
    assert "-DKREG_PAD=1820 " in gastbau.variante_anwenden(mk, "f8lage")
    bss = seg0karte.bss_s_fuer(seg0karte.schalter(), ziel="em1024")
    inode = dict((n, a) for n, a, _ in seg0karte.unten("em1024"))["_inode"]
    # plan 68 M7c (measured, build log of --var f8lage: text+data B706H with pad 768, so B406H without): pad 1584 -> BA36H, both in chain 18.
    # Plan 71 C4: +34 B text (B428H without padding), pad 1552 -> BA38H
    # Plan 71 C5/C6 (host build of --var f8lage): BDE6H without padding, pad 1104 -> C236H
    # Plan 69 J1: C76AH without padding, `_file` left bss.s, so f8lage moves `runout` in front of `_cf_a464`: pad 525 -> C977H
    # Plan 69 J4: D11AH without padding, pad 94 -> D178H
    # Merge of plan 69 and plan 71 C7b: text+data D16EH without padding (host build), pad 10 -> D178H.
    # Plan 71 C7b (floor gives way, kcfloor): D25CH without padding; next window (+800H), pad 1820 -> D978H (build of --var f8lage: D97CH).
    spaeter = gastbau.f8_runout_spaeter(bss.encode("ascii")).decode("ascii")
    assert gastbau.lage_kollision(0xD25C + 1820, spaeter, 34, inode) == (18, 18)
    a, b = gastbau.lage_kollision(0x8F38 + 800, bss, 34, inode)
    assert b == 18 and a != b                     # the pad of plan 61 (800) misses with this layout
    a, b = gastbau.lage_kollision(0x8F38, bss, 34, inode)
    assert b == 18 and a != b
    # the table is in bss.s for the EM256: the address argument is not used
    alt = pfade.pfad("kernel", "plus", "bss.s").read_text()
    assert gastbau.lage_kollision(0x8D36 + 40, alt, 46, 0x1234) == (43, 43)


def test_em1024_udos_skript_ueber_cpa():
    """LAST: the script of gast_as (UDOS boot) keeps every command, only the boot part is CP/A with the source disk on D"""
    import cpa_lauf
    import gast_as
    alt = gast_as.dbg_skript("/x", ["a", "b"], "%s", 100, False, "/v7")
    neu = cpa_lauf.aus_udos_skript(alt, "/x").splitlines()
    alt = alt.splitlines()
    i = alt.index(cpa_lauf.ANKER)
    assert neu[neu.index(cpa_lauf.ANKER):] == alt[i:]
    assert "keys M8KBOOT\\r" in neu and "mount D /x/quelle.hfe" in neu and not any("udos" in z or "BOOT\\sMUTOS" in z for z in neu)
    with pytest.raises(RuntimeError, match="anchor"):
        cpa_lauf.aus_udos_skript("g 1\n", "/x")


def test_em1024_last_karte(tmp_path, monkeypatch):
    import cpa_disk
    import cpa_lauf
    import gast_as
    import gesamtbau
    import kregress_last
    gesehen = []
    monkeypatch.setattr(cpa_disk, "bootdiskette", lambda d, kernel=None: "cpa.hfe")
    monkeypatch.setattr(cpa_lauf, "gast_as_umstellen", lambda hfe, em: gesehen.append((hfe, em)))
    monkeypatch.setattr(gesamtbau, "ladediskette", lambda d, k: "udos.hfe")
    monkeypatch.setattr(gast_as, "gast_befehle", gast_as.gast_befehle)          # restored after the test
    k = tmp_path / "k"
    k.write_bytes(b"x")
    assert kregress_last.kandidat_einsetzen(str(k), str(tmp_path), "em1024+mapper") == "cpa.hfe" and gesehen == [("cpa.hfe", "em1024+mapper")]
    for em in (None, "em256"):
        assert kregress_last.kandidat_einsetzen(str(k), str(tmp_path), em) == "udos.hfe"
    assert len(gesehen) == 1


@pytest.mark.parametrize("name, aus", [
    ("fsck", [("479 blocks 8 free", "481 blocks 6 free")]), ("quot", [("  469\troot", "  471\troot")]),
    ("find", [("total 337", "total 339"), ("-rwxr-x--x 1 root    18976 Mar 17  1987 c2", "-rwxr-xr-x 1 root    20374 Jan  1  1987 c2"), ("/usr/lib/c2\n", "")])])
def test_em1024_c2_bekannter_unterschied(name, aus):
    """the other c2 on the usr disk is accepted, anything else is not"""
    import kregress_last as KL
    import pfade
    soll = open(pfade.ort("userspace", "ergaenzung", name, "test", "erwartet.txt"), encoding="latin-1").read().replace("\r", "")
    ist = soll
    for a, b in aus:
        assert a in ist
        ist = ist.replace(a, b)
    assert KL.bekannt(name, ist, "em1024+mapper", soll)
    assert KL.bekannt(name, ist, None, soll) is None
    assert KL.bekannt(name, ist + "x\n", "em1024+mapper", soll) is None
    assert KL.bekannt(name, ist.replace("root", "wurz", 1), "em1024+mapper", soll) is None


def test_em1024_kstat_bekannter_unterschied():
    """Plan 61: the frame test of kstat expects a kernel without counters; only on the EM1024 board its counter output is accepted, and only in
    exactly that shape."""
    import kregress_last as KL
    gut = ("bread                 567\ncache hits            488  86%\ndelayed writes         41\nswap outs               0\n"
           "swap ins                0\nr=0\naus.err\naus.txt\ncmd r=0\n")
    assert KL.bekannt("kstat", gut, "em1024+mapper")
    for em in (None, "em256"):
        assert KL.bekannt("kstat", gut, em) is None
    for schlecht in (gut.replace("cmd r=0", "cmd r=1"), gut.replace("swap ins                0\n", ""), gut + "kstat: cannot read /dev/kmem\n",
                     "r=0\ncmd r=0\n"):
        assert KL.bekannt("kstat", schlecht, "em1024+mapper") is None
    assert KL.bekannt("uname", KL.BEKANNT_PLUS["uname"], None)


# ---- plan 71 T1: sessions on the GIDE hard disk ---------------------------------------------------------------------------

def test_medium_je_sitzung(monkeypatch):
    import kregress_katalog as kat
    import kregress_lauf as L
    monkeypatch.delenv("MUTOS_KREGRESS_MEDIUM", raising=False)
    assert set(kat.PLATTE_JOBS) <= set(kat.JOBS) and all(kat.JOBS[j]["wurzel"] == 1 for j in kat.PLATTE_JOBS)
    assert kat.medium("s1") == kat.medium("la") == "platte"
    for j in ("g2", "sw", "sw3", "t2", "t3", "bt"):                     # they test the floppy itself
        assert kat.medium(j) == "diskette"
    assert kat.medium("s1", plus=False) == "diskette"                   # the original kernel cannot start from the hard disk
    monkeypatch.setenv("MUTOS_KREGRESS_MEDIUM", "diskette")
    assert all(kat.medium(j) == "diskette" for j in kat.JOBS)
    assert L.ist_plus(b"\0" * 0x23E + b"MUTOS-PLUS 1.0 4") and not L.ist_plus(b"\0" * 0x300)


def test_platte_konfig_skript_und_knoten():
    import struct
    import gastlauf
    import kregress_lauf as L
    import kregress_platte as P
    com = P.konfig(L.konfig((1, 1, 1, 1)))
    i = com.find(b"M8KCFG")
    blk = com[i:i + 128]
    assert list(blk[52:56]) == [5, 6, 7, 0] and list(blk[56:61]) == [4, 4, 4, 0, 4] and sum(blk) % 256 == 0
    assert blk[35] == 0                                                 # the operator mask stays
    text, _ = gastlauf.skript("/x", [{}], ["true"], 1000)
    t = P.skript(text.replace(" udos_ss77", ""))
    assert "/dev/rk1" not in t and "/dev/rk0" not in t and "/dev/rk3\\s/mnt" in t
    assert t.index("/usr/hdt\\s/tmp") < t.index("/usr/hdu\\s/usr")      # both nodes lie in /usr
    with pytest.raises(RuntimeError):
        P.skript("keys nothing\\r\n")
    # a file system of 16 blocks: isize 4, directory /usr = inode 3 with "." and ".."
    d = bytearray(16 * 512)
    struct.pack_into(">HI", d, 512, 4, 16)

    def inode(n, mode, size, block):
        o = 1024 + (n - 1) * 64
        struct.pack_into(">HHHHI", d, o, mode, 2, 0, 0, size)
        d[o + 12:o + 15] = block.to_bytes(3, "big")
    for n in (1, 2, 3):
        inode(n, 0o040755 if n > 1 else 0o100000, {1: 0, 2: 48, 3: 32}[n], {1: 0, 2: 8, 3: 9}[n])
    for o, n, name in ((8 * 512, 2, b"."), (8 * 512 + 16, 2, b".."), (8 * 512 + 32, 3, b"usr"), (9 * 512, 3, b"."), (9 * 512 + 16, 2, b"..")):
        struct.pack_into(">H14s", d, o, n, name)
    struct.pack_into(">HHH", d, 512 + 208, 2, 4, 5)            # s_ninode, s_inode: 4 and 5 are in the cache
    struct.pack_into(">H", d, 512 + 422, 13)                    # s_tinode
    neu = P.knoten_anlegen(bytes(d), "/usr", {"hdu": 5, "hdt": 6})
    assert struct.unpack_from(">H", neu, 512 + 422)[0] == 11
    assert sorted(i for i, n, _, _ in P._Fs(neu).entries(3) if n.startswith("hd")) == [15, 16]
    fs = P._Fs(neu)
    w = fs.walk()
    assert fs.inode(w["/usr"])[2] == 64
    assert [fs.inode(w["/usr/" + n])[3][0] for n in ("hdu", "hdt")] == [4 << 8 | 5, 4 << 8 | 6]


def test_platte_blockzuordnung_des_26x128_abbilds():
    """logical sectors: interleave 2, 6 sectors shift per track, tracks from cylinder 1 (emulator Mutos8kDev)"""
    import kregress_platte as P
    assert [P._ort(l) // 128 - 26 for l in (0, 1, 12, 13, 25)] == [0, 2, 24, 1, 25]
    assert P._ort(26) // 128 == 2 * 26 + 6
    assert len({P._ort(l) for l in range(P.BLOCKS * 4)}) == P.BLOCKS * 4


def test_platte_angleichen_nur_das_mediumbedingte():
    import kregress
    import kregress_katalog as kat
    k = {t["name"]: t for t in kat.katalog()}
    soll = {n: open(kregress.soll_pfad("original", n)).read().encode("latin-1") for n in ("b5", "b6", "b9", "b10", "pi")}

    def urteil(name, text, medium="platte"):
        return kregress.bewerten_test(dict(k[name], medium=medium, regel=None), "original", {name: text})[0]
    frueher = soll["b5"].replace(b"13:05", b"13:02")
    assert urteil("b5", frueher) == "gleich" and urteil("b5", frueher, "diskette") != "gleich"
    assert urteil("b5", frueher.replace(b"164", b"166")) != "gleich"
    pi = soll["pi"].decode("latin-1")
    platte = pi.replace("4,  2", "4,  4").replace("4,  0", "4,  6").replace("97   41FF   2   0        32", "97   41FF   2   0        64")
    assert platte != pi and urteil("pi", platte.encode("latin-1")) == "gleich"
    assert urteil("pi", platte.encode("latin-1"), "diskette") != "gleich"
    assert urteil("pi", platte.replace("2192   1", "2192   2").encode("latin-1")) != "gleich"      # a link count stays visible
    assert urteil("pi", platte.replace("4,  3", "4,  5").encode("latin-1")) != "gleich"            # another device too
    la = dict(k["la_swap"], medium="platte")
    hd = b"swplo=13951 nswap=2048\nchildren 4 good 4 bad 0\n-rw-rw-r-- 1 root     3139 Oct 26 13:00 /tmp/pip\n"
    assert kregress.bewerten_test(la, "plus", {"la_swap": hd})[0] == "gleich"
    assert kregress.bewerten_test(la, "plus", {"la_swap": hd.replace(b"good 4", b"good 3")})[0] != "gleich"
    assert kregress.bewerten_test(la, "plus", {"la_swap": hd.replace(b"2048", b"1024")})[0] != "gleich"


def test_platte_swapanfragen_der_festplattenwurzel():
    import swap_last
    anf = [(4, d, 1, 0, 4096, 13952 + 8 * i) for d in (0, 1) for i in range(25)] + [(4, 0, 0, 0, 512, 7), (2, 1, 1, 0, 4096, 10)]
    assert swap_last.pruefe_zugriffe(anf, 4, 4) == (25, 14152)
    with pytest.raises(AssertionError):
        swap_last.pruefe_zugriffe(anf + [(4, 1, 1, 0, 4096, 500)], 4, 4)


def test_platte_fristen_getrennt(monkeypatch, tmp_path):
    import kregress_katalog as kat
    (tmp_path / "d.json").write_text('{"gemessen": {"b1": 900000000, "b2": 800000000}}')
    (tmp_path / "p.json").write_text('{"gemessen": {"b1": 300000000}}')
    monkeypatch.setattr(kat, "FRISTEN_DATEI", str(tmp_path / "d.json"))
    monkeypatch.setattr(kat, "FRISTEN_PLATTE_DATEI", str(tmp_path / "p.json"))
    assert kat.fristen_gemessen() == {"b1": 900000000, "b2": 800000000}
    assert kat.fristen_gemessen("platte") == {"b1": 300000000, "b2": 800000000}


def test_platte_s1_mnt_behaelt_seine_groesse():
    """boot and bootmsg left s1: their program and their two marker files are replaced, so /mnt (b1, pi) stays as recorded"""
    import kregress_katalog as kat
    bt = [t for t in kat.katalog() if t["job"] == "bt" and t["name"] in ("boot", "bootmsg")]
    dateien = {n for t in bt for n in t["fertig"]}
    assert len(kat.JOBS["s1"]["auffuellen"]) == len(dateien) + sum(len(t["befehle"]) for t in bt)
    assert dateien <= set(kat.JOBS["s1"]["auffuellen"])
