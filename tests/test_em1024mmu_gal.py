"""EM1024/MMU: the GAL sources (em1024mmu/gal/*.pld) against the fuse maps and against the required behaviour.

The reference functions are written from k1520emu core/cards/em/em.cpp and the original circuit 062-9005
(doc/referenz/a5120_16.md section 7), not from the GAL equations.
"""
import itertools
import pathlib
import random
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools" / "em1024"))
import gal  # noqa: E402

NAMES = sorted(p.stem for p in gal.GAL.glob("*.pld"))
VARIANTS = [(v, n) for v, (names, _) in gal.VARIANTEN.items() for n in names]
PULL = dict(MEMC=False, WIN=False, MAPACT=False, INSTR=False, IDX8=False, SEL16=False)
U880_IDLE = dict(NIORQ=1, NM1=1, NRST=1, NIEI=0, PIOIEO=1, NRD=1, NWR=1, NRFSH=1, NMDI=1, NIODI=1,
                 PEN=0, WEA=0, NRAMEN=1)
U8001_IDLE = dict(ST0=0, ST1=0, ST2=0, ST3=0, NDS=1, RW=1, BW=0, NS=0, LA0=0, LA7=0, LA11=0, SN0=0, SN1=0, SN2=0, SN3=0,
                  SN6=0, NAS=1, MO=1, NBUSAK=1, NTRQ8=1, RESET16=0, M8=0, A33B3=0, A33B5=0, A33B6=0, A33B7=0,
                  PV=1, PW=1, PX=0, SEGTQ=0,
                  DGO=0, MAPEN=0, PROTEN=0, NM1=1, NRST=1)
ABUS = {f"AB{i}": 0 for i in range(8)}


class Levels(dict):
    """Snapshot of all nets; undriven nets read as their pull resistor."""

    def __init__(self, n):
        super().__init__(n.v)
        self.pull = dict(n.pull)

    def __missing__(self, net):
        return self.pull.get(net, True)


# ---------------------------------------------------------------- fuse maps

@pytest.mark.parametrize("variant,name", VARIANTS)
def test_fuse_map_equals_source(variant, name):
    """Every output, enable, clocked value and the reset: exhaustive over the inputs each one depends on."""
    g = gal.lade(name, variant)
    j = gal.Jedec(g.jedec())
    rnd = random.Random(name)
    every = [{} for _ in range(4000)]
    for v in every:
        v.update({p: rnd.random() < .5 for p in range(1, 25)})
    # all combinations inside the support of each equation (random levels elsewhere)
    for p, (_, _, terms) in g.out.items():
        sup = sorted({q for t in terms for q in t} | set(g.oe.get(p, {})))
        for bits in itertools.product((False, True), repeat=len(sup)):
            v = {q: rnd.random() < .5 for q in range(1, 25)}
            v.update(zip(sup, bits))
            every.append(v)
    for v in every:
        reg = {p: v[p] == o[1] for p, o in g.out.items() if o[0] == "R"}     # register state that gives these feedback levels
        assert g.feedback(reg) == {p: v[p] for p in reg}
        a, b = g.comb(v, reg), j.comb(v, reg)
        for p, (lv, en) in a.items():
            assert (en, lv if en else None) == (b[p][1], b[p][0] if b[p][1] else None), g.pins[p - 1]
        assert not any(en for p, (_, en) in b.items() if p not in a)
        assert g.clock(v, reg) == j.clock(v, reg)
        assert g.areset(v) == j.areset(v, reg)


def test_all_sources_are_used():
    assert NAMES == sorted(gal.VARIANTEN["voll"][0])


@pytest.mark.parametrize("variant,name", VARIANTS)
def test_variant_ignores_missing_signals(variant, name):
    """The levels of signals without source have no influence; otherwise the variant equals the full version."""
    full, g = gal.lade(name), gal.lade(name, variant)
    fixed = {g.pin[n]: lv for n, lv in gal.VARIANTEN[variant][1].get(name, {}).items()}
    j, rnd = gal.Jedec(g.jedec()), random.Random(name)
    for _ in range(3000):
        v = {p: rnd.random() < .5 for p in range(1, 25)}
        reg = {p: v[p] == o[1] for p, o in g.out.items() if o[0] == "R"}
        want = full.comb({**v, **fixed}, reg)
        if variant == "em256" and name == "segsel":     # wires instead of U504: SG0..3 leave the bus to the U880
            want = {p: (lv, en and (v[g.pin["MEMC"]] or g.pins[p - 1][:2] != "SG")) for p, (lv, en) in want.items()}
        if variant == "em256" and name == "iodec" and sum(v[g.pin[f"AB{i}"]] << i for i in range(8)) == 0xB0:
            # nothing selected; the enable of NRDY reads the level at the pin CARDIO, here a random one
            want = {p: x if g.pins[p - 1] == "NRDY" else (g.pins[p - 1] != "CARDIO", True) for p, x in want.items()}
        if variant == "voll4m" and name == "mapctl" and not v[g.pin["MAPACT"]] and not (v[g.pin["WIN"]] and v[g.pin["MEMC"]]):
            want[g.pin["NOEPRO"]] = (True, True)       # the only difference: table silent outside mapped cycles
        assert g.comb(v, reg) == want and full.clock({**v, **fixed}, reg) == g.clock(v, reg)
        got = j.comb(v, reg)
        assert {p: got[p][1] and got[p] for p in want} == {p: want[p][1] and want[p] for p in want}


def test_mode_versions_share_the_socket():
    a, b = gal.lade("mode"), gal.lade("mode_diag")
    for p in range(1, 25):
        assert a.pins[p - 1] == b.pins[p - 1] or a.pins[p - 1] in ("Q0", "Q1", "Q2", "ZAEHLT", "CNT")


def test_every_net_has_one_driver():
    drv = {"NRDY": "wired"}
    for n in gal.VARIANTEN["voll"][0]:
        if n == "mode_diag":
            continue
        g = gal.lade(n)
        for p in g.out:
            if g.pins[p - 1] == "NRDY":
                assert g.oe[p] and not g.out[p][1]          # open collector: only ever pulls low
                continue
            assert drv.setdefault(g.pins[p - 1], n) == n, g.pins[p - 1]


# ---------------------------------------------------------------- U8001 side

BLOCK_Z = {"status", "mode", "segsel", "ramctl", "mapctl"}


def z_net(mode="mode"):
    n = gal.Net(BLOCK_Z - {"mode"} | {mode}, PULL)
    n.set(**U8001_IDLE, NMREQ16=1, NMREQ8=1, AB0=0, NRD=1, NWR8=1)
    return n


def cycle(n, st, rw, ns, bw=0, la0=0, sn=0, mreq=None, **kw):
    """Address phase + data phase of one U8001 cycle; returns the levels while /DS is active, then ends the cycle."""
    n.set(ST0=st & 1, ST1=st >> 1 & 1, ST2=st >> 2 & 1, ST3=st >> 3 & 1, RW=rw, NS=ns, BW=bw, LA0=la0,
          SN0=sn & 1, SN1=sn >> 1 & 1, SN2=sn >> 2 & 1, SN3=sn >> 3 & 1, SN6=sn >> 6 & 1, NDS=1, NAS=0, **kw)
    n.set(NAS=1)
    # the U8001 holds SN only until 20 ns after the start of T2, before /DS falls: wrong levels must not matter any more
    n.set(SN0=~sn & 1, SN1=~sn >> 1 & 1, SN2=~sn >> 2 & 1, SN3=~sn >> 3 & 1, SN6=~sn >> 6 & 1)
    n.set(NMREQ16=not (8 <= st <= 13) if mreq is None else mreq)
    n.set(NDS=0)
    v = Levels(n)
    n.set(NDS=1)
    n.set(NMREQ16=1)
    return v


def set_mapper(n, value):
    """The mapper register is a 74HCT273: clock NSPW, reset NRES16."""
    assert n["NSPW"] and n["NRES16"]
    assert not cycle(n, 3, 0, 0)["NSPW"] and n["NSPW"]
    n.set(MAPEN=value >> 4 & 1, PROTEN=value >> 6 & 1)


def drivers(v):
    """Who drives the shared buses (steady state inside /DS)."""
    m8 = v["M8"]
    return {
        "MA12-19": [n for n, on in (("bypass", not v["NOEBYP"]), ("map SRAM", not v["NOEMAP"]),
                                    ("table 245", not v["NE245M"] and not v["RW"]), ("U880 244", m8)) if on],
        "BD8-15": [n for n, on in (("CPU", not m8 and v["DIRAD"]), ("RAM", not v["NCEH"] and not v["NOEM"]),
                                   ("A36", not v["NRDA36"]), ("fault", not v["NSPR"]),
                                   ("map", not v["NE245M"] and v["RW"]),
                                   ("U880 245", not v["NOEDH"] and v["NRD"])) if on],
        "BD0-7": [n for n, on in (("CPU", not m8 and v["DIRAD"]), ("RAM", not v["NCEL"] and not v["NOEM"]),
                                  ("A34", not v["NVIACK"]), ("fault", not v["NSPR"]),
                                  ("prot", not v["NE245P"] and v["RW"]),
                                  ("U880 245", not v["NOEDL"] and v["NRD"])) if on],
    }


@pytest.mark.parametrize("rw", (0, 1))
@pytest.mark.parametrize("reg", (0x00, 0x15, 0x5A, 0x4F))
def test_u8001_cycles(reg, rw):
    """All statuses, N/S, R/W, size, segment modes, mapper and protection states against the emulator model."""
    n = z_net()
    count = 0
    set_mapper(n, reg)
    mapen, proten = bool(reg & 0x10), bool(reg & 0x40)
    for st, ns, (bw, la0), a33, sn, (pv, pw, px), segtq in itertools.product(
            range(14), (0, 1), ((0, 0), (1, 0), (1, 1)), (0, 1, 2, 3, 4, 5, 6, 7),
            (0x00, 0x05, 0x0A, 0x4E, 0x33), ((1, 1, 0), (1, 0, 0), (0, 1, 1), (1, 1, 1)), (0, 1)):
        if st == 3 and not rw:
            continue                                    # would change the register under test
        if (a33 + sn + st) % 3 and (pv, pw, px) != (1, 1, 0):
            continue                                    # thin out: protection does not depend on the segment mode
        la11 = (sn ^ st) & 1
        v = cycle(n, st, rw, ns, bw, la0, sn, A33B5=a33 & 1, A33B6=a33 >> 1 & 1, A33B7=a33 >> 2 & 1,
                  PV=pv, PW=pw, PX=px, SEGTQ=segtq, LA7=1, LA11=la11)
        count += 1
        mem, instr = 8 <= st <= 13, st in (12, 13)
        win = mem and not ns and bool(sn & 0x40)
        act = mem and mapen and not win                 # everything but the table window, system mode too
        # segment as em.cpp segment16()
        if a33 < 4:
            seg = a33 & 3
        elif a33 < 6:
            seg = int(instr) | (2 if ns else 0)
        else:
            seg = sn & 15
        if win:
            seg = sn & 15
        # WIN and SG open with /AS alone (8 MHz): outside memory cycles they may be anything, MAPCTL gates WIN with MEMC
        assert (v["WIN"] and mem) == win and v["MAPACT"] == act
        if mem:
            assert sum(v[f"SG{i}"] << i for i in range(4)) == seg
        if win or act:
            assert v["IDX8"] == (bool(la11) if win else instr)
        bad = not pv or (not rw and not pw)
        blocked = act and proten and bad
        assert v["VIOLM"] == (act and proten and (bad or (px and not segtq)))
        ram = mem and not win and not blocked
        assert v["SEL16"] == ram and v["NLEDRUN"] == (not ram)
        hi, lo = not bw or not la0, not bw or bool(la0)
        assert (not v["NCEH"], not v["NCEL"]) == (ram and hi, ram and lo)
        assert (not v["NOEM"], not v["NWEM"]) == (ram and bool(rw), ram and not rw)
        assert (not v["NWEMAP"], not v["NWEPRO"]) == (win and not rw and hi, win and not rw and lo)
        assert v["NWRA33"] == (not (st == 2 and not rw))
        assert v["NRDA36"] == (not (st == 2 and rw or st == 7))      # VI acknowledge reads vector AND status-8
        assert v["NVIACK"] == (st != 7) and v["NINTCL"] == (st != 7)
        assert v["NSPW"] and v["NRES16"]
        assert v["NSPR"] == (not (st == 3 and rw)) and v["NSEGCL"] == (st != 4)
        d = drivers(v)
        assert len(d["MA12-19"]) <= 1, d
        if ram:
            assert d["MA12-19"] == (["map SRAM"] if act else ["bypass"])
        if st == 7 and not rw:
            continue                                    # acknowledge cycles are always reads
        assert len(d["BD8-15"]) <= 1 and len(d["BD0-7"]) <= 1, (st, rw, d)
        if ram and rw:
            assert (d["BD8-15"], d["BD0-7"]) == (["RAM"] if hi else [], ["RAM"] if lo else [])
    assert count > 3000


@pytest.mark.parametrize("reg", (0x00, 0x10))
def test_mapped_cycles_in_every_segment(reg):
    """segsel_systemdaten.md section 3: with MAPEN every memory cycle is mapped except the table window (system mode, SN6),
    in every segment mode; SN4 and SN5 are not wired.  Without MAPEN nothing is mapped."""
    n = z_net()
    set_mapper(n, reg)
    mapen = bool(reg & 0x10)
    for st, ns, sn, a33 in itertools.product(range(8, 14), (0, 1), range(128), (0, 6)):
        v = cycle(n, st, 1, ns, sn=sn, A33B6=a33 >> 1 & 1, A33B7=a33 >> 2 & 1)
        win = not ns and bool(sn & 0x40)
        act = mapen and not win
        assert (v["MAPACT"], not v["NOEBYP"], v["WIN"]) == (act, not act and not win, win), (st, ns, sn, a33)
        if act:
            assert v["IDX8"] == (st >= 12)


def test_only_ad7_selects_a33():
    n = z_net()
    assert cycle(n, 2, 0, 0, LA7=0)["NWRA33"] and not cycle(n, 2, 0, 0, LA7=1)["NWRA33"]


def test_write_strobe_only_inside_ds():
    """Address and protection are stable before /WE: /WE needs /DS, in the address phase nothing writes."""
    n = z_net()
    for st in range(8, 14):
        n.set(ST0=st & 1, ST1=st >> 1 & 1, ST2=st >> 2 & 1, ST3=1, RW=0, NS=0, SN6=0, NMREQ16=0, NDS=1, NAS=0)
        assert n["NWEM"] and n["NWEMAP"] and n["NWEPRO"]
        for bw, la0 in ((0, 0), (1, 0), (1, 1)):            # the same in the table window
            n.set(SN6=1, BW=bw, LA0=la0)
            assert n["WIN"] and n["NWEM"] and n["NWEMAP"] and n["NWEPRO"] and n["NE245M"] and n["NE245P"]


def test_table_buffers_follow_the_byte_lane():
    """Table window: even byte = mapping SRAM, odd byte = protection SRAM, word = both; the other buffer stays closed."""
    n = z_net()
    for st, rw, (bw, la0) in itertools.product((8, 9), (0, 1), ((0, 0), (1, 0), (1, 1))):
        high, low = not (bw and la0), not (bw and not la0)
        v = cycle(n, st, rw, 0, bw, la0, sn=0x40)
        assert v["WIN"] and (not v["NE245M"], not v["NE245P"]) == (high, low)
        assert (not v["NWEMAP"], not v["NWEPRO"]) == (high and not rw, low and not rw)


def test_8bit_mode_silences_the_u8001_side():
    n = z_net()
    set_mapper(n, 0x51)
    n.set(M8=1)
    rnd = random.Random(1)
    free = ["ST0", "ST1", "ST2", "ST3", "RW", "NS", "BW", "LA0", "LA7", "LA11", "SN0", "SN1", "SN6", "PV", "PW", "PX"]
    for _ in range(3000):
        n.set(**{k: rnd.random() < .5 for k in free})
        for ds in (0, 1):
            n.set(NDS=ds)
            assert n["NCEH"] and n["NCEL"] and n["NOEBYP"] and n["NOEMAP"] and n["NE245M"] and n["NE245P"]
            assert n["NWRA33"] and n["NRDA36"] and n["NVIACK"] and n["NSPW"] and n["NSPR"]
    n.set(RESET16=1)
    assert not n["NRES16"] and not n["NSEGCL"] and not n["NINTCL"]


@pytest.mark.parametrize("mode", ("mode", "mode_diag"))
def test_mode_control(mode):
    n = z_net(mode)
    for mo, trq, bak, r16 in itertools.product((0, 1), repeat=4):
        n.set(MO=mo, NTRQ8=trq, NBUSAK=bak, RESET16=r16)
        tren, trq8, busak = not mo, not trq, not bak
        assert n["TREN"] == tren
        assert n["NBUSRQ"] == (not (tren and trq8))
        assert n["NA29R"] == (not (not (tren and busak and trq8) and not r16))
        assert n["NRES16"] == (not r16) and n["NNVI"]


def test_single_step_counter():
    """Reference: em.cpp stapelZyklus / NVI acknowledge; load value 11 gives NVI after 4 stack accesses, after power on
    too (original, em16abl).  Pin Q2 is the inverse of counter bit 2."""
    n = z_net()
    assert n["NNVI"], "no NVI after power on"
    rnd = random.Random(5)
    ref, on, bit3 = None, None, 0

    def value():
        return n["Q0"] + 2 * n["Q1"] + 4 * (not n["Q2"]) + 8 * n["NNVI"]

    assert value() == 11
    cycle(n, 6, 1, 0)
    ref, on = 11, False
    for step in range(4000):
        st = rnd.choice((6, 8, 9, 9, 9, 9, 12, 13, 2)) if step > 40 else (9 if step > 3 else 13)
        want = rnd.random() < .5 if step > 40 else step >= 2
        if want != bit3:                                    # A33 is written by the U8001: the bit changes between cycles
            bit3 = want
            n.set(A33B3=bit3)
        on = on or bool(bit3)
        cycle(n, st, 1, 0)
        if st == 6:
            ref, on = 11, bool(bit3)
        elif st == 9 and on:
            ref = (ref - 1) & 15
        assert value() == ref, step
        if step == 7:
            assert not n["NNVI"]                            # 4th stack access since the release
        elif 3 < step < 7:
            assert n["NNVI"]


def test_counter_holds_in_8bit_mode():
    """Floating status lines and stray /DS edges must not move the counter or its release flip-flop."""
    n = z_net()
    names = ("Q0", "Q1", "Q2", "NNVI", "ZAEHLT")
    for release in (0, 1):
        n.set(M8=0, A33B3=release)
        cycle(n, 6, 1, 0)
        for _ in range(16):
            n.set(M8=0)
            cycle(n, 9, 1, 0)
            before = [n[k] for k in names]
            n.set(M8=1)
            for st in range(16):
                cycle(n, st, 1, 0)
                assert [n[k] for k in names] == before, st


# ---------------------------------------------------------------- K1520 side

BLOCK_K = {"iodec", "kctl", "ramctl", "gide"}


def k_net(variant="gide", basen=None):
    n = gal.Net(gal.VARIANTEN[variant][0], PULL, variant, basen)
    ext = dict(U880_IDLE)
    n.set(**ext, **ABUS, NMREQ=1, M8=1, NDS=1, RW=1, BW=0, LA0=0)
    return n


def io(n, port, write, m1=1):
    n.set(**{f"AB{i}": port >> i & 1 for i in range(8)}, NM1=m1)
    n.set(NIORQ=0, NRD=write, NWR=not write)
    v = Levels(n)
    n.set(NIORQ=1, NRD=1, NWR=1)
    return v


SELECT = {(0xAC, 1): "NWR36", (0xAD, 1): "NWR34", (0xAE, 0): "NRD35", (0xAF, 1): "NWR22", (0xAF, 0): "NRD22",
          (0xB0, 1): "NWRB0", (0xB0, 0): "NRDB0", (0xD5, 0): "NRTCCS", (0xD5, 1): "NRTCCS"}
ALL_SEL = sorted(set(SELECT.values()))


def kd_drivers(v, m1=1):
    rd = not v["NRD"]
    return [x for x, on in (("A11", v["DIR11"]), ("PIO", not v["NCSPIO"] and not v["NIORQ"] and rd and m1),
                            ("A35", not v["NRD35"]), ("A22", not v["NRD22"]), ("B0", not v["NRDB0"]),
                            ("646-1", not v["NG1"] and not v["NIORD"]), ("646-2", not v["NG2"] and rd), ("RTC", not v["NRTCCS"] and rd)) if on]


@pytest.mark.parametrize("em,latch,ide", ((0xA8, 0xB0, 0xD0), (0x40, 0x48, 0x80), (0xF8, 0x08, 0xE0), (0xB0, 0xA8, 0x10)))
def test_all_ports(em, latch, ide):
    """Default bases and three others; the expected port map moves with the bases."""
    n = k_net(basen=dict(em=em, latch=latch, gide=ide))
    select = {({0xA8: em, 0xB0: latch, 0xD0: ide}[p & 0xF8] + (p & 7), w): sig for (p, w), sig in SELECT.items()}
    for port, wr in itertools.product(range(256), (0, 1)):
        v = io(n, port, wr)
        assert [s for s in ALL_SEL if not v[s]] == ([select[port, wr]] if (port, wr) in select else []), hex(port)
        assert v["NCSPIO"] == (port not in range(em, em + 4))
        card = port in range(em, em + 8) or port == latch
        gide_ = port in range(ide + 5, ide + 16)
        assert v["NRDY"] == (not card)                      # pulled up when not driven
        assert v["DIR11"] == (not ((card or gide_) and not wr)), hex(port)
        d = kd_drivers(v)
        assert len(d) <= 1, (hex(port), d)
        if wr:
            assert d == ["A11"]
        # IDE strobes: +6, +7 (CS1) and +8..+F (CS0); +8 depends on LH, see test_gide_data_register
        cs0, cs1 = port in range(ide + 8, ide + 16), port in (ide + 6, ide + 7)
        assert (not v["NCS0"], not v["NCS1"]) == (cs0, cs1)
        if port != ide + 8:
            assert (not v["NIORD"], not v["NIOWR"]) == ((cs0 or cs1) and not wr, (cs0 or cs1) and bool(wr)), hex(port)
            assert (not v["NG1"], not v["NG2"], v["SAB1"]) == (cs0 or cs1, False, False), hex(port)
        before = n["LH"]
        io(n, port, wr)
        assert n["LH"] == (not before if port == ide + 8 else False if cs0 else before), hex(port)
    n.set(NIODI=0)
    for port in (*range(em, em + 8), latch):
        for wr in (0, 1):
            v = io(n, port, wr)
            assert v["NCSPIO"] and v["NRDY"] and v["DIR11"] and not [s for s in ALL_SEL if not v[s] and s != "NRTCCS"]


@pytest.mark.parametrize("lh", (0, 1))
def test_memory_cycles_never_select_a_port(lh):
    """/RD or /WR without /IORQ (memory cycle) with every low address: no I/O strobe, no driver, LH stays."""
    n = k_net()
    io(n, 0xD9, 0)
    if lh:
        io(n, 0xD8, 0)
    quiet = ALL_SEL + ["NIOSTB", "NIORD", "NIOWR", "NG1", "NG2", "NGIDERD"]
    for port, wr in itertools.product(range(256), (0, 1)):
        n.set(**{f"AB{i}": port >> i & 1 for i in range(8)})
        n.set(NMREQ=0)
        n.set(NRD=wr, NWR=not wr)
        assert all(n[k] for k in quiet) and n["DIR11"] and n["NRDY"], (hex(port), wr)
        n.set(NRD=1, NWR=1)
        n.set(NMREQ=1)
        assert n["LH"] == bool(lh)


def test_wrong_bases_are_refused():
    for bad in (dict(em=0xA9), dict(gide=0xD8), dict(latch=0xA8), dict(gide=0xA0), dict(em=0x100)):
        with pytest.raises(gal.Error):
            gal.lade("iodec", basen=bad)


def test_interrupt_chain():
    n = k_net()
    for port, iei, ieo in itertools.product((0xA8, 0xAF, 0xB0, 0xD8, 0xD5), (0, 1), (0, 1)):
        n.set(**{f"AB{i}": port >> i & 1 for i in range(8)}, NIEI=not iei, PIOIEO=ieo, NM1=0)
        assert not n["NPIOM1"] and n["A29CLK"]
        n.set(NIORQ=0)
        assert n["DIR11"] == (not (iei and not ieo)), "only our own vector goes to the bus"
        assert n["NIOSTB"] and n["NRTCCS"] and n["NG1"] and n["NG2"] and n["NRD22"] and n["NRDY"]
        n.set(NIORQ=1)
        n.set(NM1=1)
        assert n["LH"] is False                             # the acknowledge does not toggle the GIDE byte flip-flop
    n.set(NM1=0, NMREQ=0, NRD=0)
    assert n["DIR11"], "the PIO sees opcode fetches (RETI)"
    n.set(NM1=1, NMREQ=1, NRD=1, NRST=0)
    assert not n["NPIOM1"] and n["A29CLK"]


def test_memory_window():
    n = k_net()
    for m8, pen, wea, nram, rfsh, mdi, ab0, wr in itertools.product((0, 1), repeat=8):
        n.set(M8=m8, PEN=pen, WEA=wea, NRAMEN=nram, NRFSH=not rfsh, NMDI=not mdi, AB0=ab0)
        men = bool(m8 and pen and not nram)
        assert n["NMEMDI"] == (not (men and not mdi))
        assert n["NMDO"] == (not (men or mdi)), "an incoming /MDI is passed on"
        assert n["NCEH"] and n["NCEL"]
        n.set(NMREQ=0)
        n.set(NRD=wr or rfsh, NWR=not wr or rfsh)
        hit = men and not rfsh and not mdi
        assert (not n["NCEH"], not n["NCEL"]) == (hit and not ab0, hit and bool(ab0))
        assert (not n["NOEDH"], not n["NOEDL"]) == (hit and not ab0, hit and bool(ab0))
        assert (not n["NOEM"], not n["NWEM"]) == (hit and not wr, hit and bool(wr and wea))
        assert n["NRDY"] == (not hit)
        n.set(NRD=1, NWR=1)
        n.set(NMREQ=1)


@pytest.mark.parametrize("variant", ("ram", "gide"))
def test_ram_disk_without_u8001(variant):
    """The open pins of the missing blocks take random levels and must not disturb the U880."""
    n = k_net(variant)
    rnd = random.Random(3)
    open_pins = [k for g, f in gal.VARIANTEN[variant][1].items() for k in f] + ["BW", "LA0"]
    n.set(PEN=1, WEA=1, NRAMEN=0)
    for _ in range(300):
        n.set(**{k: rnd.random() < .5 for k in open_pins})
        ab0, wr = rnd.random() < .5, rnd.random() < .5
        n.set(AB0=ab0)
        assert n["NCEH"] and n["NCEL"] and n["NOEM"] and n["NWEM"] and n["DIR11"] and n["DIRAD"]
        n.set(NMREQ=0)
        n.set(NRD=wr, NWR=not wr)
        assert (n["NCEH"], n["NCEL"], n["NOEM"], n["NWEM"]) == (ab0, not ab0, wr, not wr) and not n["NRDY"]
        n.set(NRD=1, NWR=1)
        n.set(NMREQ=1)


def test_gide_data_register():
    """Byte sequence after Reh (k1520emu doc/design/50_gun_gide.md 3.2): one disk access per word, task file resets."""
    n = k_net()
    io(n, 0xD9, 0)
    n.set(**{f"AB{i}": 0xD8 >> i & 1 for i in range(8)})
    assert n["NIORD"] and n["NIOWR"] and n["NG1"] and n["NG2"], "address alone does nothing"
    for _ in range(3):
        a, b = io(n, 0xD8, 0), io(n, 0xD8, 0)
        assert not a["NIORD"] and not a["NG1"] and a["NG2"] and not a["NCS0"]
        assert b["NIORD"] and b["NG1"] and not b["NG2"]
        a, b = io(n, 0xD8, 1), io(n, 0xD8, 1)
        assert a["NIOWR"] and a["NG1"] and a["NG2"] and not a["LH"]
        assert not b["NIOWR"] and not b["NG1"] and not b["NG2"] and b["SAB1"] and b["LH"]
    io(n, 0xD8, 0)
    assert n["LH"]
    for other in (0xD5, 0xD6, 0xAF, 0x18):
        io(n, other, 0)
        assert n["LH"], hex(other)
    v = io(n, 0xD6, 0)
    assert not v["NCS1"] and v["NCS0"] and not v["NIORD"]
    v = io(n, 0xDF, 1)
    assert not v["NCS0"] and not v["NIOWR"] and v["NIORD"]
    assert not n["LH"]


@pytest.mark.parametrize("lh", (0, 1))
def test_gide_flip_flop_over_all_ports(lh):
    n = k_net()
    for port, wr in itertools.product(range(256), (0, 1)):
        io(n, 0xD9, 0)
        if lh:
            io(n, 0xD8, 0)
        assert n["LH"] == bool(lh)
        io(n, port, wr)
        assert n["LH"] == (not lh if port == 0xD8 else False if port in range(0xD9, 0xE0) else bool(lh)), hex(port)


class Ide:
    """Data path of block I: two 74HCT646 (wiring: gide.pld) and a disk with one 16 bit word per register."""

    def __init__(self):
        self.n, self.w, self.r, self.disk, self.strobes = k_net(), None, None, {}, []
        self.fetch = random.Random(30)

    def access(self, port, wr, value=None):
        n = self.n
        n.set(**{f"AB{i}": port >> i & 1 for i in range(8)})
        n.set(NIORQ=0, NRD=wr, NWR=not wr)
        assert not n["LH"] or port != 0xD8 or n["NIORD"]
        on = {k: not n[k] for k in ("NG1", "NG2", "NIORD", "NIOWR")}
        reg = (port & 7) + (8 if not n["NCS1"] else 0)
        to_ide1, to_ide2 = on["NG1"] and n["NIORD"], on["NG2"] and n["NRD"]
        assert not (on["NIORD"] and (to_ide1 or to_ide2)), "one driver on the IDE bus"
        word = self.disk.get(reg, 0xFFFF) if on["NIORD"] else None
        kd = value if wr else word & 0xFF if on["NG1"] and on["NIORD"] else self.r if on["NG2"] else None
        if on["NIOWR"]:
            assert to_ide1, "write data on the IDE bus"
            self.disk[reg] = (value if to_ide2 else 0xFF) << 8 | (self.w if n["SAB1"] else value)
        self.strobes.append((on["NIORD"], on["NIOWR"]))
        before = n["LH"]
        n.set(NIORQ=1, NRD=1, NWR=1)
        assert n["NIORD"] and n["NIOWR"], "strobes end with the access"
        assert all(n[k] for k in ("NG1", "NG2")) or wr and to_ide1, "only write data are held"
        if n["LH"] and not before:                          # rising edge clocks both 646
            self.w, self.r = kd, None if word is None else word >> 8
        if self.fetch.random() < .1:                        # next access without a fetch in between: must work too
            return kd
        if rnd_fetch := self.fetch.random() < .3:           # opcode fetch from the same low address, else the address changes
            n.set(NMREQ=0, NRD=0)
        n.set(**{f"AB{i}": (port if rnd_fetch else 0x09) >> i & 1 for i in range(8)})
        assert all(n[k] for k in on), "everything released before the next access"
        n.set(NMREQ=1, NRD=1)
        assert all(n[k] for k in on), "and nothing starts by itself"
        return kd


def test_gide_words_and_task_file():
    ide, rnd = Ide(), random.Random(646)
    for _ in range(200):
        word = rnd.randrange(0x10000)
        ide.strobes.clear()
        ide.access(0xD8, 1, word & 0xFF)
        ide.access(0xD8, 1, word >> 8)
        assert ide.disk[0] == word and ide.strobes == [(False, False), (False, True)]
        ide.disk[0] = word = rnd.randrange(0x10000)
        ide.strobes.clear()
        assert (ide.access(0xD8, 0), ide.access(0xD8, 0)) == (word & 0xFF, word >> 8)
        assert ide.strobes == [(True, False), (False, False)]
        if rnd.random() < .3:
            ide.access(0xD8, 0)                             # odd count: the task file access has to work and to resynchronise
        port, value = rnd.choice([0xD6, 0xD7, *range(0xD9, 0xE0)]), rnd.randrange(256)
        ide.access(port, 1, value)
        assert ide.access(port, 0) == value
        ide.access(0xD9, 0)


def test_gide_read_strobe_outlasts_the_capture_edge():
    """After the strobe NIORD stays low until LH has risen and SAB1 has followed; after that it ends."""
    g = gal.lade("gide")
    pin = g.pin
    v = {p: False for p in range(1, 25)}
    v.update({pin[f"AB{i}"]: bool(0xD8 >> i & 1) for i in range(8)})
    v.update({pin["NIOSTB"]: True, pin["NRD"]: True, pin["NWR"]: True, pin["LH"]: False, pin["NIORD"]: False, pin["NG1"]: True, pin["SAB1"]: False})
    assert not g.comb(v, g.regs())[pin["NIORD"]][0]
    v[pin["LH"]] = True
    r = g.comb(v, g.regs())
    assert not r[pin["NIORD"]][0] and r[pin["SAB1"]][0]
    v[pin["SAB1"]] = True
    assert g.comb(v, g.regs())[pin["NIORD"]][0]
    v.update({pin["LH"]: False, pin["SAB1"]: False, pin["NIORD"]: True})
    assert g.comb(v, g.regs())[pin["NIORD"]][0], "does not start without a strobe"


@pytest.mark.parametrize("port", (0xD6, 0xD7, 0xD8, 0xD9, 0xDC, 0xDF))
def test_gide_read_never_turns_the_646_against_the_disk(port):
    """NIORD is DIR of #1 (H = towards the disk): it must stay low while NG1 is low, also when /RD ends before NIOSTB."""
    g = gal.lade("gide")
    pin = g.pin
    v = {p: False for p in range(1, 25)}
    v.update({pin[f"AB{i}"]: bool(port >> i & 1) for i in range(8)})
    v.update({pin["NIOSTB"]: False, pin["NRD"]: True, pin["NWR"]: True, pin["LH"]: False, pin["SAB1"]: False, pin["NIOWR"]: True,
              pin["NIORD"]: False, pin["NG1"]: False})
    r = g.comb(v, g.regs())
    assert r[pin["NG1"]][0] and not r[pin["NIORD"]][0], "NG1 ends with /RD, NIORD still waits for it"
    v.update({pin["NG1"]: True, pin["SAB1"]: port == 0xD8})
    assert g.comb(v, g.regs())[pin["NIORD"]][0]


def test_timing_terms_are_documented():
    """Terms that exist only for the timing carry [Zn] in the source; each needs a section in gal_zeitterme.md, and the reverse."""
    src = {k for p in gal.GAL.glob("*.pld") for k in re.findall(r"\[(Z\d+)\]", p.read_text(encoding="ascii"))}
    doc = (gal.GAL.parent / "doc" / "gal_zeitterme.md").read_text(encoding="utf-8")
    assert src and src == set(re.findall(r"^## (Z\d+):", doc, re.M)) == set(re.findall(r"^\| (Z\d+) \|", doc, re.M))


@pytest.mark.parametrize("sig, sn", [("SG0", "SN0"), ("SG1", "SN1")])
def test_a_pulse_from_writing_a33_is_not_held(sig, sn):
    """[Z11] mode 2, latch closed: SG0 and SG1 hold in a memory cycle, but outside of it (A33 is written by an I/O cycle) they must let go."""
    g = gal.lade("segsel")
    pin = g.pin
    v = {p: False for p in range(1, 25)}
    v.update({pin["A33B7"]: True, pin["A33B6"]: True, pin["NAS"]: True, pin[sig]: True, pin["MEMC"]: True})
    assert g.comb(v, g.regs())[pin[sig]][0]
    for level in (False, True):
        v.update({pin["MEMC"]: False, pin[sn]: level})
        assert not g.comb(v, g.regs())[pin[sig]][0]


def test_gide_stored_byte_stays_selected_until_the_driver_is_off():
    """LH falls at the end of the word's write strobe: SAB1 must hold while NG1 is still low, but never start by itself."""
    g = gal.lade("gide")
    pin = g.pin
    v = {p: False for p in range(1, 25)}
    v.update({pin[f"AB{i}"]: bool(0xD8 >> i & 1) for i in range(8)})
    v.update({pin["NIOSTB"]: True, pin["NRD"]: True, pin["NWR"]: True, pin["LH"]: False, pin["NG1"]: False, pin["SAB1"]: True})
    assert g.comb(v, g.regs())[pin["SAB1"]][0], "holds while the 646 drives the disk"
    for change in ({pin["NG1"]: True}, {pin["AB2"]: True}, {pin["AB1"]: True}, {pin["AB0"]: True}):
        assert not g.comb({**v, **change}, g.regs())[pin["SAB1"]][0], "ends with the driver or the address"
    v.update({pin["NG1"]: False, pin["SAB1"]: False})
    assert not g.comb(v, g.regs())[pin["SAB1"]][0], "task file writes pass directly"


@pytest.mark.parametrize("port,enable", ((0xD8, "NG1"), (0xD8, "NG2"), (0xDE, "NG1"), (0xD6, "NG1")))
def test_gide_write_data_outlasts_the_strobe(port, enable):
    g = gal.lade("gide")
    pin = g.pin
    v = {p: False for p in range(1, 25)}
    v.update({pin[f"AB{i}"]: bool(port >> i & 1) for i in range(8)})
    v.update({pin["NIOSTB"]: True, pin["NRD"]: True, pin["NWR"]: True, pin["NIOWR"]: False, pin["NIORD"]: True, pin["NG1"]: False})
    for level in (False, True):                              # ATA t4: also after the strobe, as long as the address stands
        v[pin["NIOWR"]] = level
        r = g.comb(v, g.regs())
        assert r[pin["NIOWR"]][0] and not r[pin[enable]][0]
    for change in ({pin["AB4"]: False}, {pin["NRD"]: False}, {pin["NIORD"]: False}, {pin["NG1"]: True}):
        assert g.comb({**v, **change}, g.regs())[pin[enable]][0], "ends with the address or a read; never starts by itself"


# ---------------------------------------------------------------- diagnosis

class Cpu:
    """Z8001 bus unit: memory cycles, WAIT sampled at every falling edge in T2/TW; WAIT comes through a flip-flop (CLK rising)."""

    def __init__(self, n):
        self.n, self.state, self.done, self.wait = n, "T1", 0, True

    def run(self, clocks):
        for _ in range(clocks):
            self.wait = self.n["NWAITD"]                    # rising edge
            if self.state == "T1":
                self.state = "T2"
            elif self.state == "T2":
                self.n.set(NDS=0)
                if self.wait:
                    self.state = "T3"
            else:
                self.n.set(NDS=1)
                self.done += 1
                self.state = "T1"
        return self.done


def test_step_mode():
    n = z_net("mode_diag")
    cpu = Cpu(n)
    assert cpu.run(50) == 0 and cpu.state == "T2", "stands in the first bus cycle"
    go = 0
    for i in range(1, 12):
        go = not go
        n.set(DGO=go)
        assert cpu.run(4 + i) == i, "exactly one cycle per change of DGO"
        assert not cpu.wait and not n["NDS"], "stands with /DS active: address, status and data on the bus"


def test_working_version_never_waits():
    n = z_net("mode")
    cpu = Cpu(n)
    for go in (0, 1, 1, 0):
        n.set(DGO=go)
        cpu.run(30)
    assert cpu.done == 40


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
