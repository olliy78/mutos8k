"""Plan 62 O0: size inventory of the plus kernel (tools/plus/kopt_zaehlen.py) on the kernel corpus tests/data/hostc2/kernel_plus.tar.gz.
Host only.  The counters are checked on small constructed assembler modules; the corpus run needs gcc -m32 (host c2), the check of the
length model against the guest-built kernel needs disks/gebaut/mutos_1216.plus-l1o (not committed)."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import hashlib
import os
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
import kopt_korpus  # noqa: E402
import kopt_zaehlen as K  # noqa: E402

BINAER = pfade.ort("disks", "gebaut", "mutos_1216.plus-l1o")
BINAER_SHA = "1a60997c6e6ee39846b7b863d8060382421273eb319d64bdbe9f1fec9a08c65f"


def _gcc32():
    try:
        r = subprocess.run(["gcc", "-m32", "-x", "c", "-c", "-", "-o", "/dev/null"], input=b"int x;", capture_output=True)
        return r.returncode == 0
    except OSError:
        return False


def modul(rumpf, name="m"):
    """one function _f with the given body, behind `call csv`"""
    return K.Modul(name, "x module\n$NONSEGMENTED\nconstant\n\tFP\t:= r14\nG\n_f\tPR\n~~f:\nE\ncall\tcsv\n" + rumpf + "\nend _f\nend x\n")


def zaehle(funktion, m, *extra):
    z = K.Zaehler()
    funktion(m, z, *extra)
    return z


# ------------------------------------------------------------------------------------------------------------------ length model
@pytest.mark.parametrize("befehl,ops,byte", [
    ("ld", ["r2", "r3"], 2), ("ld", ["r2", "#%100"], 4), ("ldk", ["r2", "#%1"], 2), ("ldb", ["rl2", "#%1"], 2),
    ("ld", ["r2", "@r3"], 2), ("ld", ["r2", "%4(FP)"], 4), ("ld", ["_x", "#%1"], 6), ("ld", ["@r2", "#%1"], 4),
    ("cp", ["r2", "#%100"], 4), ("cp", ["_x", "#%1"], 6), ("addl", ["rr2", "#%1"], 6), ("push", ["@SP", "r2"], 2),
    ("push", ["@SP", "#%1"], 4), ("push", ["@SP", "_x"], 4), ("test", ["@r2"], 2), ("bitb", ["%6+_x", "#%1"], 4),
    ("sla", ["r2", "#%1"], 4), ("jp", ["L1"], 4), ("jp", ["@r1"], 2), ("jr", ["L1"], 2), ("call", ["_f"], 4),
    ("inc", ["SP", "#%4"], 2), ("add", ["SP", "#%20"], 4)])
def test_befehlslaenge(befehl, ops, byte):
    assert K.befehlslaenge(befehl, ops) == byte


def test_unbekannter_befehl():
    with pytest.raises(ValueError):
        K.befehlslaenge("foo", ["r1"])


def test_abschnitte_und_ausrichtung():
    m = K.Modul("m", "x module\nconstant\nG\n_a\tL\n_a:\nBV %1\n$EVEN\nWV %2;WV %3\n$SECTION BSS_B\nI\n_b:\n$REL\t$+%A\n"
                     "$SDEFAULT\nG\t_f\tPR\nE\nret\n$DATA\n$SECTION c__d\nL1:\nBV %0\n$CODE\nret\nend _f\nend x\n")
    assert m.groesse == {"text": 4, "data": 8, "bss": 10}
    assert m.even == 2                    # the pad of $EVEN and one at the end of the data


# -------------------------------------------------------------------------------------------------------------------- counters
def test_totes_inc():
    m = modul("call _g\ninc SP,#%2\njr L1\nL1:\nld r2,#%1\njp cret\ncall _g\ninc SP,#%2\ntest r2\njr eq L2\npush @SP,r2\n"
              "L2:\njp cret\ncall _panic\ninc SP,#%2\ncall _g")
    z = zaehle(K.z_totes_inc, m)
    assert z.summe("inc_tot") == (1, 2)      # the second one has a push on one path
    assert z.summe("inc_panic") == (1, 2)


def test_jp_zu_jr_mit_fixpunkt():
    nah = "ld r2,%4(FP)\n" * 31                         # 124 bytes
    # first jump: 4 + 124 + 4 (second jp) + 124 = 256 bytes to L1, in range only after the inner jp has become jr (254)
    m = modul("jp L1\n" + nah + "jp L2\n" + nah + "L1:\nld r2,%4(FP)\nL2:\njp cret")
    assert zaehle(K.z_jp_jr, m).summe("jp_jr") == (2, 4)
    m = modul("jp L1\n" + nah * 3 + "L1:\njp cret")
    assert zaehle(K.z_jp_jr, m).summe("jp_jr") == (0, 0)


def test_gemeinsames_cret():
    fuell = "ld r2,%4(FP)\n" * 80                       # 320 bytes: out of jr range
    m = modul("jp cret\nld r2,r3\njp cret\nld r2,r3\njp cret\n" + fuell + "jp cret\njp cret")
    assert zaehle(K.z_cret, m).summe("cret") == (3, 6)  # 3 near ones -> 1 stays (2 saved), the far pair -> 1 saved


@pytest.mark.parametrize("folge,key,byte", [
    ("ldb rl2,@r3\nxorb rh2,rh2\nand r2,#%4\njr eq L1", "bit", 6),
    ("ldb rl2,_x\nxorb rh2,rh2\nand r2,#%4\njr ne L1", "bit", 6),
    ("ld r2,r12\nand r2,#%4\njr ne L1", "bit", 4),
    ("ldb rl2,@r3\nxorb rh2,rh2\ncp r2,#%61\njr eq L1", "zeichen", 4),
    ("ldb rl2,@r3\nxorb rh2,rh2\ntest r2\njr eq L1", "zeichen", 4),
    ("ldb rl2,@r3\nxorb rh2,rh2\ncp r2,#%61\njr lt L1", "zeichen_vz", 4)])
def test_bit_und_zeichen(folge, key, byte):
    m = modul(folge + "\nld r2,#%1\njp cret\nL1:\nld r2,#%2\njp cret")
    assert zaehle(K.z_bit_zeichen, m).summe(key) == (1, byte)


@pytest.mark.parametrize("ende", [
    "ld r4,r2\njp cret\nL1:\njp cret",                  # read on the fall-through path
    "jp cret\nL1:\njp cret",                            # r2 is the return value
])
def test_bit_register_lebt(ende):
    m = modul("ld r2,r12\nand r2,#%4\njr ne L1\n" + ende)
    z = zaehle(K.z_bit_zeichen, m)
    assert z.summe("bit") == (0, 0) and z.summe("bit_lebt") == (1, 0)


def test_tot_nach_call_und_teilregister():
    m = modul("ldb rl2,@r3\nxorb rh2,rh2\nand r2,#%1\njr eq L1\ncall _g\njp cret\nL1:\nld r2,#%0\njp cret")
    assert zaehle(K.z_bit_zeichen, m).summe("bit") == (1, 6)
    m = modul("ldb rl2,@r3\nxorb rh2,rh2\nand r2,#%1\njr eq L1\nldb rl2,#%1\nL1:\njp cret")     # only the low half is written
    assert zaehle(K.z_bit_zeichen, m).summe("bit") == (0, 0)


def test_blatt_ohne_rahmen():
    gut = "~a:=%4\n~p:=r13\nld r13,%4(FP)\nld r2,@r13\njp cret"
    z = zaehle(K.z_blatt, modul(gut))
    assert z.summe("blatt") == (1, 6) and z.summe("blatt4") == (1, 6)
    for schlecht in ("call _g\njp cret", "ld r2,-%2(FP)\njp cret", "ld r2,FP\njp cret", "push @SP,r2\njp cret",
                     "ld r13,#%1\nld r12,#%1\nld r11,#%1\njp cret"):
        assert zaehle(K.z_blatt, modul(schlecht)).summe("blatt") == (0, 0), schlecht
    drei = modul("ld r13,#%1\nld r12,#%1\nld r11,#%1\njp cret")
    assert zaehle(K.z_blatt, drei).summe("blatt4") == (1, 6)


def test_zusammenlegen_und_kette():
    m = modul("call _g\ninc SP,#%2\ncall _g\ninc SP,#%4\ntest r2\njr eq L1\nld r2,#%1\njr L2\nL1:\njp L3\nL2:\n"
              "ld r2,#%2\nL3:\njp cret")
    assert zaehle(K.z_merge, m, set()).summe("inc_zus") == (1, 2)
    assert zaehle(K.z_kette, m).summe("kette") == (1, 4)         # `jp L3` behind `jr L2` is reached by the jr eq only


def test_stummel_und_aufrufe():
    a = modul("jp cret", "a")
    b = K.Modul("b", "x module\nG\n_g\tPR\nE\ncall\tcsv\npush @SP,#%1\ncall _f\ninc SP,#%2\njp cret\nend _g\nend x\n")

    class Kern:
        c = module = [a, b]
    z = K.Zaehler()
    K.z_stummel(Kern, z)
    assert z.summe("stummel_leer") == (1, 8)
    assert z.summe("aufruf_leer") == (1, 4 + 4 + 2)
    tabelle = K.Modul("c", "x module\nG\n_t\tL\n_t:\nWV _f\nend x\n")     # address taken: the function has to stay
    Kern.module = [a, b, tabelle]
    z = K.Zaehler()
    K.z_stummel(Kern, z)
    assert z.summe("stummel_leer") == (0, 0)


def test_texte():
    m = K.Modul("m", "x module\nL6:\nBV %61;BV %0\n$EVEN\nL7:\nBV %61;BV %0\n$EVEN\n_a:\nBV %1;BV %0\nend x\n")
    assert [s for _, s in K.texte(m)] == [b"a\0", b"a\0"]


# -------------------------------------------------------------------------------------------------------------------- corpus
def test_korpus_passt_zum_makefile():
    s0, flags, origin = K.korpus_lesen()
    assert flags == kopt_korpus.module_flags()
    assert set(s0) == set(flags) and len(s0) == 30
    assert "commit" in origin
    assert "-O" in flags["dev0"].split()                        # plan 62 O2: every C module runs through c2


@pytest.fixture(scope="module")
def kern():
    if not _gcc32():
        pytest.skip("gcc -m32 missing")
    return K.kern_aus_korpus()


def test_korpus_summen(kern):
    z = K.zaehlen(K.kern_aus_korpus(alles_o=True), kern)
    zweit = K.zaehlen(K.kern_aus_korpus(alles_o=True), K.kern_aus_korpus())
    assert {k: z.summe(k) for k, _ in K.KANDIDATEN} == {k: zweit.summe(k) for k, _ in K.KANDIDATEN}
    assert kern.text + kern.data == 35786                       # measured (plan 70 P1: +6, waits for 8 MHz; before 35780, plan 65 L1; plan 62 O2: 37472)
    assert 16000 < sum(g for _, g in K.bss_liste()) < 17500      # the sum is read from kernel/plus/bss.s (it follows the plan 65 switches); measured 17076 (plan 71 C6: +166, maps and mount table)
    assert sum(m.groesse["text"] for m in kern.module) == kern.text
    for k in ("inc_tot", "cret", "bit", "calr", "blatt"):
        assert 0 < z.summe(k)[1] < 1500, k
    # measured on this corpus (doc/plus/kopt.md 1); a new corpus changes them
    assert z.summe("ohne_o") == (0, 0)       # plan 62 O2: dev0 is built with -O (it was 1 module, 330 B)
    assert z.summe("jp_jr")[1] < 20          # the shipped c2 has already shortened the jumps
    assert sum(m.even for m in kern.module) == 8                # one byte at the end of the data of eight modules
    zeilen = []
    K.bericht(kern, z, K.bss_liste(), out=zeilen.append)
    assert any("A1 jp -> jr" in x for x in zeilen)


def test_laengenmodell_gegen_gastkernel(kern):
    if not os.path.isfile(BINAER):
        pytest.skip("disks/gebaut/mutos_1216.plus-l1o missing")
    b = open(BINAER, "rb").read()
    if hashlib.sha256(b).hexdigest() != BINAER_SHA:
        pytest.skip("another kernel file")
    ok, alle = kern.pruefen(b)
    assert alle > 200 and ok == alle
    n = kern.text + kern.data
    assert not any(b[n:]) and (n + 511) // 512 * 512 == len(b)
