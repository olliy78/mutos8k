"""Plan 68 M4: overlay programs E831 -- the link editor (`ld -i -Z .. -Y`) and the runtime ovl.o.  No kernel support needed.

  guest   one build run on the build kernel: ld of mutos-plus (`ldn`), the runtime, the test programs of tests/data/overlay
          (also with > 64 KB text), the same links without -Z with the shipped ld, `ldn` and the ld of before M4, the
          error cases, and spoiled runtimes for the counter-checks
  host    the files of that run: layout, addresses, thunks, references and function pointers; byte compare without -Z;
          error messages
  run     tests/data/overlay/ovrun.cpp (the Z8000 core of k1520emu with the kernel part of the overlays modelled): the
          overlay programs print what the same objects linked without -Z print; signals at every instruction boundary;
          the spoiled runtimes fail there
$OVL_ARBEIT keeps the work files (a finished build run there is used again).
"""
import os
import shutil
import struct
import subprocess
import sys

import pytest

import emu
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
from conftest import PROJECT_ROOT

gast = pytest.mark.gast
DATEN = PROJECT_ROOT / "tests" / "data" / "overlay"
E807, E810, E811, E831 = 0xE807, 0xE810, 0xE811, 0xE831
PAGE = 4096
LD_VORHER = "374cb6d:mutos-plus/userspace/ld/ld.c"      # plus ld before plan 68 M4

LINK = "-X /usr/lib/crt0.o"
T = ("ovt0.o", "ovta.o", "ovtb.o", "ovtc.o")
I = ("ovi0.o", "ovia.o", "ovib.o", "ovic.o")
T831 = "ovt0.o -Z ovta.o -Z ovtb.o -Z ovtc.o -Y ovl.o -lc"
I831 = "ovi0.o -Z ovia.o -Z ovib.o -Z ovic.o -Y %s -lc"
P = "pad.o "                             # 4 KB of text without a global symbol, may be linked many times
BIG = "ovt0.o -Z %sovta.o -Z %sovtb.o -Z %sovtc.o -Y ovl.o -lc" % (P * 6, P * 6, P * 6)
# links without -Z: the same bytes as the shipped ld (-n: as the ld of before)
GLEICH = (("plain", ""), ("s", "-s"), ("i", "-i"), ("is", "-i -s"), ("x", "-x"), ("S", "-S"), ("r", "-r"), ("rd", "-r -d"))
NEUER = (("n", "-n"), ("ns", "-n -s"), ("in", "-i -n"))
# name -> (ld arguments behind LINK, message)
FEHLER = {
    "z16": ("-i ovt0.o " + "-Z " * 16 + "ovta.o ovtb.o ovtc.o -Y ovl.o -lc", "too many overlays"),
    "noi": (T831, "-Z needs -i"),
    "jp": ("-i ovt0.o -Z ovta.o -Z ovtb.o jpx.o -Z ovtc.o -Y ovl.o -lc", "jump into another overlay"),
    "big": ("-i ovt0.o -Z %sovta.o -Z ovtb.o -Z ovtc.o -Y ovl.o -lc" % (P * 17), "text overflow"),
    "sum": ("-i ovt0.o %s-Z %sovta.o -Z ovtb.o -Z ovtc.o -Y ovl.o -lc" % (P * 9, P * 7), "text overflow: root and overlay"),
    "csv": ("-i ovt0.o -Y ovl.o -Z ovta.o ovtb.o ovtc.o -lc", "must be in the root"),
    "noovl": ("-i ovt0.o -Z ovta.o -Z ovtb.o -Z ovtc.o -Y -lc", "ovcom"),
    "und": ("-i ovt0.o -Z ovta.o -Z ovtb.o -Y ovl.o -lc", "undefined"),
    "r": ("-i -r " + T831, "undefined symbols or -r"),
    "mul": ("-i ovt0.o -Z ovta.o -Z ovtb.o -Z ovtc.o -Z dup.o -Y ovl.o -lc", "Multiply defined"),
    "entry": ("-i -e _a_add " + T831, "entry point in an overlay"),
}


def pad_s(n=4096):
    """assembler module with n bytes of text and no global symbol"""
    return ("pad_ module\n$NONSEGMENTED\nconstant\n\tI\t:= internal\n\tPR\t:= procedure\n\tE\t:= entry\n"
            "I\t_pad\tPR\nE\n_pad:\n" + "nop\n" * (n // 2) + "end _pad\nend pad_\n")


JPX_S = ("jpx_ module\n$NONSEGMENTED\nconstant\n\tG\t:= global\n\tX\t:= external\n\tPR\t:= procedure\n\tE\t:= entry\n"
         "X\t_a_add\tPR;\nG\t_jpx\tPR\nE\n_jpx:\njp _a_add\nend _jpx\nend jpx_\n")
DUP_C = "c_add(x, y)\n{\n\treturn(x - y);\n}\n"


def spoiled():
    """runtimes with one step wrong; each must fail in the signal sweep"""
    s = pfade.pfad("userspace", "ovl", "ovl.s", system="plus").read_text()

    def ersetzt(alt, neu):
        assert s.count(alt) >= 1, alt
        return s.replace(alt, neu, 1)
    # g1: the entry path does not mark ovcur unknown while it switches
    g1 = ersetzt("\tld\tovcur,#%FFFF\n\tld\tr0,r3\n\tsc\t#%80\n", "\tld\tr0,r3\n\tsc\t#%80\n")
    # g2: ovret switches back without marking
    g2 = ersetzt("\tld\tovcur,#%FFFF\n\tcp\tr0,#%FFFF\n", "\tcp\tr0,#%FFFF\n")
    # g3: longjmp maps nothing
    g3 = ersetzt("\tsc\t#%80\n\tld\tovcur,r3\n$5:", "$5:")
    # g4: the signal trampoline does not put ovcur back (needs a second signal to show)
    g4 = ersetzt("\tpop\tr3,@r15\n", "\tpop\tr3,@r15\n\tjr\t$3\n")
    return {"g1": g1, "g2": g2, "g3": g3, "g4": g4}


# ---------------------------------------------------------------------------------------------------------------- host

def test_quellen():
    ld = pfade.pfad("userspace", "ld", "ld.c", system="plus").read_text()
    assert "#define\tOVMAGIC\t0xE831" in ld and "case 'Z':" in ld and "case 'Y':" in ld
    for p in (pfade.pfad("userspace", "ovl", "ovl.s", system="plus"), DATEN / "ovrun.cpp", DATEN / "ovt0.c"):
        p.read_text().encode("ascii")


# ---------------------------------------------------------------------------------------------------------------- guest

def _namen():
    aus = ["ovl.o", "ldn", "t831", "t831s", "t811", "big831", "lib831", "i831", "i811"] + ["i_" + g for g in spoiled()]
    aus += [x + n for n, _ in GLEICH for x in ("a_", "n_")] + [x + n for n, _ in NEUER for x in ("v_", "n_")]
    return aus + [n + e for n in FEHLER for e in (".log", ".r")]


def _bauen(arbeit):
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
    import cpa
    import hdrun
    if cpa.fehlt(True) or not os.path.isfile(hdrun.BAUKERNEL):
        pytest.skip("emulator, CP/M tool chain or build kernel missing")
    vorher = subprocess.run(["git", "-C", str(PROJECT_ROOT), "show", LD_VORHER], capture_output=True)
    if vorher.returncode:
        pytest.skip("git object %s missing" % LD_VORHER)
    dateien = {"b/ld.c": pfade.pfad("userspace", "ld", "ld.c", system="plus").read_bytes(), "b/ldo.c": vorher.stdout,
               "b/ovl.s": pfade.pfad("userspace", "ovl", "ovl.s", system="plus").read_bytes(),
               "b/jpx.s": JPX_S, "b/dup.c": DUP_C}
    for p in sorted(DATEN.iterdir()):
        if p.suffix in (".c", ".h"):
            dateien["b/" + p.name] = p.read_bytes()
    dateien["b/pad.s"] = pad_s()
    for n, text in spoiled().items():
        dateien["b/%s.s" % n] = text
    quellen = sorted(n[2:] for n in dateien if n.endswith(".c") and (n[2:5] in ("ovt", "ovi") or n == "b/dup.c"))
    b = ["cd /b && cc -O -s -o /tmp/ldn ld.c >/tmp/ld.log 2>&1", "cc -O -s -o /tmp/ldo ldo.c >/tmp/ldo.log 2>&1",
         "cc -O -c %s >/tmp/cc.log 2>&1" % " ".join(quellen)]
    for n in ["ovl", "jpx", "pad"] + list(spoiled()):
        b.append("as -u -o %s.o %s.s >/tmp/%s.asl 2>&1" % (n, n, n))
    b.append("cp ovl.o /tmp/ovl.o")
    ld = "/tmp/ldn -u _etext " + LINK
    b += ["%s -i -o /tmp/t831 %s" % (ld, T831), "%s -i -s -o /tmp/t831s %s" % (ld, T831),
          "%s -i -o /tmp/t811 %s -lc" % (ld, " ".join(T)), "%s -i -o /tmp/big831 %s" % (ld, BIG),
          "ar r /usr/lib/libovc.a ovtc.o",
          "%s -i -o /tmp/lib831 ovt0.o -Z ovta.o -Z ovtb.o -Z -lovc -Y ovl.o -lc" % ld,
          "%s -i -o /tmp/i831 %s" % (ld, I831 % "ovl.o"), "%s -i -o /tmp/i811 %s -lc" % (ld, " ".join(I))]
    for g in spoiled():
        b.append("%s -i -o /tmp/i_%s %s" % (ld, g, I831 % (g + ".o")))
    for name, opt in GLEICH:
        for x, prog in (("a_", "/usr/bin/ld"), ("n_", "/tmp/ldn")):
            b.append("%s %s %s -o /tmp/%s%s %s -lovc -lc >/tmp/%s%s.log 2>&1"
                     % (prog, opt, LINK, x, name, " ".join(T[:3]), x, name))
    for name, opt in NEUER:
        for x, prog in (("v_", "/tmp/ldo"), ("n_", "/tmp/ldn")):
            b.append("%s %s %s -o /tmp/%s%s %s -lc" % (prog, opt, LINK, x, name, " ".join(T)))
    for name, (args, _) in FEHLER.items():
        b.append("/tmp/ldn %s -o /tmp/e_%s %s >/tmp/%s.log 2>&1; echo $? >/tmp/%s.r" % (LINK, name, args, name, name))
    erg = hdrun.lauf(str(arbeit), dateien, b, _namen(), frist=20_000_000_000)
    os.remove(os.path.join(str(arbeit), "platte.img.gz"))
    fehlt = [n for n, v in erg.items() if v is None]
    assert not fehlt, fehlt
    return erg


@pytest.fixture(scope="module")
def bau(tmp_path_factory):
    """-> (folder with the results, {name: bytes})"""
    wurzel = os.environ.get("OVL_ARBEIT") or str(tmp_path_factory.mktemp("ovl"))
    fertig = os.path.join(wurzel, "fertig")
    if all(os.path.isfile(os.path.join(fertig, n)) for n in _namen()):
        erg = {}
        for n in _namen():
            with open(os.path.join(fertig, n), "rb") as f:
                erg[n] = f.read()
        return fertig, erg
    erg = _bauen(os.path.join(wurzel, "bau"))
    os.makedirs(fertig, exist_ok=True)
    for n, v in erg.items():
        with open(os.path.join(fertig, n), "wb") as f:
            f.write(v)
    return fertig, erg


class Aus:
    """an a.out file"""

    def __init__(self, b):
        self.b = b
        self.magic, self.tsize, self.dsize, self.bsize, self.ssize, self.entry, _, self.flag = struct.unpack(">8H", b[:16])
        p = 16
        self.ovh = None
        if self.magic == E831:
            self.ovh = struct.unpack(">16H", b[16:48])
            p = 48
        self.text = b[p:p + self.tsize]
        p += self.tsize
        self.ov = {}
        for k in range(1, 16):
            n = self.ovh[k] if self.ovh else 0
            if n:
                self.ov[k] = b[p:p + n]
                p += n
        self.data = b[p:p + self.dsize]
        p += self.dsize
        self.ende = p + self.ssize
        self.syms = []
        for i in range(p, p + self.ssize, 12):
            name, typ, ovl, wert = struct.unpack(">8sBBH", b[i:i + 12])
            self.syms.append((name.rstrip(b"\0").decode("latin-1"), typ, ovl, wert))

    def sym(self, name):
        treffer = [(o, w) for n, t, o, w in self.syms if n == name and t & 31 in (2, 3, 4)]
        assert len(treffer) == 1, (name, treffer)
        return treffer[0]

    def w(self, teil, a):
        return struct.unpack(">H", teil[a:a + 2])[0]

    def bloecke(self):
        """thunk blocks of the root: {k: (head address, {thunk address: function address})}"""
        ovcom = self.sym("ovcom")[1]
        kopf = {}
        for a in range(0, self.tsize - 6, 2):
            if self.w(self.text, a) == 0x0DF9 and self.w(self.text, a + 4) == 0x5E08 and self.w(self.text, a + 6) == ovcom:
                kopf[self.w(self.text, a + 2)] = a
        aus = {}
        for k, h in kopf.items():
            d, a = {}, h + 8
            while a + 6 <= self.tsize and self.w(self.text, a) == 0x0DF9:
                calr = self.w(self.text, a + 4)
                if calr & 0xF000 != 0xD000 or a + 6 - 2 * (calr & 0xFFF) != h:
                    break
                d[a] = self.w(self.text, a + 2)
                a += 6
            aus[k] = (h, d)
        return aus


NR = {"_a_add": 1, "_a_rec": 1, "_a_mut": 1, "_a_catch": 1, "_b_cross": 2, "_b_mut": 2, "_b_apply": 2, "_c_add": 3,
      "_c_deep": 3, "_c_down": 3, "_sq": 1, "_dbl": 1, "_a_down": 3, "_main": 0, "_out": 0, "_regtest": 0, "csv": 0,
      "cret": 0, "ovcom": 0, "_longjmp": 0, "_setjmp": 0, "_signal": 0}


def _aufbau(p):
    assert p.magic == E831 and p.tsize % PAGE == 0
    laengen = p.ovh[1:]
    assert p.ovh[0] == max(laengen) and all(x % PAGE == 0 for x in laengen)
    assert [bool(x) for x in laengen] == [True] * 3 + [False] * 12
    assert p.tsize + p.ovh[0] <= 0x10000
    assert len(p.b) == p.ende and len(p.b) == 48 + p.tsize + sum(laengen) + p.dsize + p.ssize
    for name, k in NR.items():
        o, w = p.sym(name)
        assert o == k, (name, o)
        assert (w < p.tsize) if k == 0 else (p.tsize <= w < p.tsize + laengen[k - 1]), (name, hex(w))


def _bezuege(p):
    bl = p.bloecke()
    assert sorted(bl) == [1, 2, 3]
    thunk = {}                                  # thunk address -> (overlay, function address)
    for k, (h, d) in bl.items():
        assert len(set(d.values())) == len(d), "one thunk per function"
        for a, f in d.items():
            assert p.tsize <= f < p.tsize + p.ovh[k]
            thunk[a] = (k, f)
    funktion = {(o, w): n for n, t, o, w in p.syms if t & 31 == 2 and o and (n[0] == "_" or n[:2] == "~~")}
    hat = {funktion[x] for x in thunk.values()}
    for n in ("_a_add", "_a_rec", "_a_mut", "_b_cross", "_c_add", "_sq", "_dbl", "_a_inc", "_c_neg", "_a_hand", "_c_hand",
              "_x_out", "_b_viar", "_a_hjump", "_b_hjump"):
        assert n in hat, n
    assert "_a_down" not in hat                 # only called inside its overlay
    # every `call`: from the root to the root (also a thunk); from an overlay to the root or to a function of its own
    for k, teil in [(0, p.text)] + list(p.ov.items()):
        ab = 0 if k == 0 else p.tsize
        for a in range(0, len(teil) - 2, 2):
            if p.w(teil, a) == 0x5F00:
                z = p.w(teil, a + 2)
                if z >= p.tsize:
                    assert k and (k, z) in funktion, "call %x in overlay %d -> %x" % (ab + a, k, z)
    # inside an overlay a call of a function of the same overlay is direct
    a_down = p.sym("_a_down")[1]
    ruft = [a for a in range(0, len(p.ov[3]) - 2, 2) if p.w(p.ov[3], a) == 0x5F00 and p.w(p.ov[3], a + 2) == a_down]
    assert ruft
    # function pointers in data go through the thunks
    ftab = p.sym("_ftab")[1]
    ziele = [thunk[p.w(p.data, ftab + 2 * i)] for i in range(4)]
    assert [funktion[z] for z in ziele] == ["_sq", "_dbl", "_a_inc", "_c_neg"]
    worte = {p.w(p.data, i) for i in range(0, p.dsize, 2)}
    assert not worte & {w for (o, w) in funktion if w >= p.tsize + 0x40}   # no real address of a function in data
    assert len([1 for i in range(0, p.dsize, 2) if p.tsize < p.w(p.data, i) < p.tsize + p.ovh[1]]) >= 8    # switch table
    # function addresses taken in code are thunks too: a_ptr() returns the thunk of the static sq
    o, w = p.sym("_a_ptr")
    code = p.ov[1][w - p.tsize:w - p.tsize + 24]
    assert any(p.w(code, i) in thunk and funktion[thunk[p.w(code, i)]] == "_sq" for i in range(0, len(code) - 1, 2))


@gast
def test_dateien(bau):
    _, erg = bau
    p = Aus(erg["t831"])
    _aufbau(p)
    _bezuege(p)
    s = Aus(erg["t831s"])
    assert s.ssize == 0 and s.b[16:] == p.b[16:p.ende - p.ssize]
    lib = Aus(erg["lib831"])                    # -Z -lovc: the library member is in overlay 3
    _aufbau(lib)
    _bezuege(lib)
    big = Aus(erg["big831"])
    _aufbau(big)
    _bezuege(big)
    assert big.tsize + sum(big.ovh[1:]) > 0x10000 and all(big.ovh[k] > 22 * 1024 for k in (1, 2, 3))


@gast
def test_ohne_z_bytegleich(bau):
    _, erg = bau
    for name, opt in GLEICH:
        assert erg["a_" + name] == erg["n_" + name], opt
    for name, opt in NEUER:
        assert erg["v_" + name] == erg["n_" + name], opt


@gast
@pytest.mark.parametrize("name", list(FEHLER))
def test_fehler(bau, name):
    _, erg = bau
    log = erg[name + ".log"].decode("latin-1")
    assert FEHLER[name][1] in log, log
    assert erg[name + ".r"].strip() != b"0", log


# ----------------------------------------------------------------------------------------------------------------- run

@pytest.fixture(scope="module")
def ovrun(tmp_path_factory):
    kern = emu.emulator()
    z8000 = os.path.join(str(kern), "core", "primitives", "z8000.cpp")
    if not kern or not os.path.isfile(z8000) or not shutil.which("g++"):
        pytest.skip("g++ or the Z8000 core of k1520emu missing")
    aus = str(tmp_path_factory.mktemp("ovrun") / "ovrun")
    subprocess.run(["g++", "-O2", "-std=c++20", "-w", "-I", str(kern), str(DATEN / "ovrun.cpp"), z8000, "-o", aus], check=True)
    return aus


AUSGABE = """call 7
many 12345
cross 21
rec 210
mutual 61
root-rec 45
ftab 37
fptr 157
same 1
long 305419899
long2 305719896
"""


def _lauf(ovrun, datei, *args):
    r = subprocess.run([ovrun] + list(args) + [datei], capture_output=True, text=True, timeout=600)
    return r.returncode, r.stdout, r.stderr


def _optionen(p):
    """run-time checks of ovrun for an E831 file"""
    ovtab, ovcur = p.sym_lokal("ovtab"), p.sym_lokal("ovcur")
    ovcom = p.sym("ovcom")[1]
    publish = next(a for a in range(ovcom, ovcom + 100, 2) if p.w(p.text, a) == 0x1D12)     # ldl @r1,rr2
    return ["--zero", "%d,1024" % ovtab, "--ovcur", str(ovcur), "--cache", str(publish)]


def _sym_lokal(self, name):
    return next(w for n, t, o, w in self.syms if n == name and t & 31 in (3, 4))


Aus.sym_lokal = _sym_lokal


@gast
@pytest.mark.parametrize("name", ["t831", "lib831", "big831"])
def test_lauf(bau, ovrun, name):
    ordner, erg = bau
    st, soll, err = _lauf(ovrun, os.path.join(ordner, "t811"))       # the same objects without overlays
    assert st == 0 and soll.startswith(AUSGABE), (st, soll, err)
    assert soll.endswith("bad 0\n") and "noreach" not in soll, soll
    st, ist, err = _lauf(ovrun, os.path.join(ordner, name), *_optionen(Aus(erg[name])))
    assert st == 0, (st, ist, err)
    assert ist == soll


def _sweep(ovrun, ordner, erg, name, modus, *args):
    return subprocess.run([ovrun, "--range", "0-65536", "--sweep", "2"] + _optionen(Aus(erg[name])) + list(args)
                          + [os.path.join(ordner, name), modus], capture_output=True, text=True, timeout=3000)


@gast
@pytest.mark.parametrize("modus", ["c", "r", "j"])
def test_signal_an_jeder_stelle(bau, ovrun, modus):
    ordner, erg = bau
    st, soll, err = _lauf(ovrun, os.path.join(ordner, "i811"))
    assert st != 100, err
    r = _sweep(ovrun, ordner, erg, "i831", modus)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr
    letzte = r.stdout.strip().split("\n")[-1].split()
    assert int(letzte[2]) > 1000 and int(letzte[6]) > 1000 and letzte[-1] == "0", r.stdout
    assert "bad 0\n" in r.stdout


@gast
@pytest.mark.parametrize("modus", ["c", "r"])
def test_zwei_signale(bau, ovrun, modus):
    """a second signal while the handler of the first one runs through the runtime"""
    ordner, erg = bau
    r = _sweep(ovrun, ordner, erg, "i831", modus, "--double", "7,31,89,181,307,601,907")
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr


@gast
@pytest.mark.parametrize("name", ["g1", "g2", "g3", "g4"])
def test_gegenprobe(bau, ovrun, name):
    ordner, erg = bau
    mehr = ["--double", "43,61,127"] if name == "g4" else []
    rot = [m for m in ("c", "r", "j") if _sweep(ovrun, ordner, erg, "i_" + name, m, *mehr).returncode]
    assert rot, "the spoiled runtime %s passes the sweep" % name


@gast
def test_gegenprobe_kernel(bau, ovrun):
    """the kernel has to keep the overlay number over a signal (sendsig/sigret)"""
    ordner, erg = bau
    assert _sweep(ovrun, ordner, erg, "i831", "c", "--no-restore").returncode
