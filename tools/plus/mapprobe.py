#!/usr/bin/env python3
"""Plan 61 T3: feasibility probe of the code/data split.  The probe kernel (gastbau.py bauen --var mapprobe) calls mapinit
(mutos-plus/kernel/probe/mapinit.s) first in main(): text copied to segment 15, mapper context 0 filled, MAPEN/PROTEN set,
old text 0400h..etext in segment 0 overwritten.  (The EM1024 kernel itself has its text in block 1 since plan 71 C4; the probes,
built from the EM256 sources whose processes use the segments 1..3, keep segment 15.)  This tool writes the debugger lines that go with such a kernel:

  * fill: before the first instruction of the kernel, a small U8001 program writes pseudo random words into all 8192 entries
    of the mapper (through the table window), as a real card holds after power-on (em1024_schaltung.md 7.1);
  * watch: when mapinit is done, a read/write watch on the DRAM cells of the old text 00400h..etext-1 of segment 0.

The lines replace `keys r` of the CP/A prelude (env MUTOS_CPA_HOOK, tools/plus/cpa_lauf.py).

  mapprobe.py haken --kernel F --lk LK --out HOOK [--fuellen SEED] [--ohne-wache]
  mapprobe.py lauf  --kernel F --lk LK --arbeit DIR [--fuellen SEED] [--em E]        boot + work tests + watch
  mapprobe.py warm  --kernel F --lk LK --arbeit DIR [--fuellen SEED] [--em E]        boot, machine reset, boot again
  mapprobe.py treffer LOG [LOG ...]                                                  watch hits in debugger logs

The board needs the mapper (--em em1024+mapper, emulator with the instruction fetch of system mode mapped, K1520EMU).
Exit 77 without the emulator or the CP/M tool chain.
"""
import os  # noqa: E401
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))  # plan 66: pfade
os.environ["MUTOS_SYSTEM"] = "plus"
import argparse
import re
import struct
import subprocess
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(0, os.path.dirname(HIER))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "kernel"))
import emu  # noqa: E402

FILLER_ADR = 0xD000          # free in segment 0 at the start of the kernel: above the BSS, below the fixed objects
WACHE_VON = 0x0400
EM = "em1024+mapper"

# Position independent, segmented system mode (the state after reset).  All 16 contexts x 16 segments x 16 pages x I/D get a
# xorshift word (page, protection): half of the entries look valid and point somewhere.
FILLER = """
    SEG
    LD R1,#%{saat:04X}
    CLR R6
ctxl:
    SOUT %0000,R6
    LD R2,#%4000
segl:
    CLR R3
offl:
    LD R7,R1
    SLL R7,#7
    XOR R1,R7
    LD R7,R1
    SRL R7,#9
    XOR R1,R7
    LD R7,R1
    SLL R7,#8
    XOR R1,R7
    LD @RR2,R1
    ADD R3,#%0800
    JR NZ,offl
    ADD R2,#%0100
    CP R2,#%5000
    JR NE,segl
    INC R6,#1
    CP R6,#16
    JR NE,ctxl
    CLR R6
    SOUT %0000,R6
done:
    JR done
"""


class Fehler(Exception):
    pass


def textlaenge(lk):
    """text size from the header of the lk file of the build"""
    with open(lk, "rb") as f:
        magic, text = struct.unpack(">2H", f.read(4))
    return text


def start_adresse(kern):
    """PC of the reset entry: word at 0006 of the kernel file"""
    return (kern[6] << 8) | kern[7]


def mapinit_adressen(kern, text):
    """-> address of the `ret` of mapinit, found by `ld @r4,#fill; ld r5,#%0402` (start of the fill of the old text; the fill word
    is 0 in the EM1024 kernel and "sc #%EE" in the probe variants)"""
    stellen = [i for i in range(0, text - 8, 2) if kern[i:i + 2] == b"\x0d\x45" and kern[i + 4:i + 8] == b"\x21\x05\x04\x02"]
    if len(stellen) != 1:
        raise Fehler("mapinit not found in the kernel (%d places): is it an EM1024 or mapprobe build?" % len(stellen))
    for i in range(stellen[0], text, 2):
        if kern[i:i + 2] == b"\x9e\x08":
            return i
    raise Fehler("ret of mapinit not found")


def filler(arbeit, saat):
    """assemble FILLER -> (binary path, address of `done`)"""
    os.makedirs(arbeit, exist_ok=True)
    q = os.path.join(arbeit, "filler.s")
    b = os.path.join(arbeit, "filler.bin")
    with open(q, "w") as f:
        f.write(FILLER.replace("{saat:04X}", "%04X" % ((saat & 0xFFFF) or 1)))
    subprocess.run([emu.binary("z8kasm"), q, "-o", b], check=True, capture_output=True)
    with open(b, "rb") as f:
        code = f.read()
    if code[-2:] != b"\xe8\xff":
        raise Fehler("filler does not end with `jr .`")
    return b, FILLER_ADR + len(code) - 2


def haken(kern, text, arbeit, saat=None, wache=True):
    """-> debugger lines that replace `keys r`"""
    start = start_adresse(kern)
    ret = mapinit_adressen(kern, text)
    z = ["cpu u8000", "b <<0>>%%%04X" % start, "keys r", "g 200000000", "r"]
    if saat is not None:
        datei, fertig = filler(arbeit, saat)
        z += ["load %s <<0>>%%%04X" % (datei, FILLER_ADR), "set PC %%%04X" % FILLER_ADR, "b <<0>>%%%04X" % fertig,
              "g 400000000", "r", "bd <<0>>%%%04X" % fertig, "dev emmap 3", "set PC %%%04X" % start]
    z += ["bd <<0>>%%%04X" % start, "b <<0>>%%%04X" % ret, "g 200000000", "r", "bd <<0>>%%%04X" % ret, "dev em", "dev emmap 0 all"]
    if wache:
        z += ["wpa em:%05X..%05X" % (WACHE_VON, text - 1), "wl"]
    z += ["cpu zve1"]
    return z


TREFFER_RX = re.compile(r"^\[(?:wp|wr)(?:16)?\].*$", re.M)


def treffer(log):
    """-> list of watch hit lines of a debugger log"""
    with open(log, errors="replace") as f:
        return TREFFER_RX.findall(f.read())


def kopier_pc(kern):
    """address of the `ldir` of copyseg (ldctl fcw,r3; ldir @r6,@r4,r2)"""
    muster = bytes.fromhex("7D3ABB410260")
    stellen = [i + 2 for i in range(0, len(kern) - 6, 2) if kern[i:i + 6] == muster]
    if len(stellen) != 1:
        raise Fehler("copyseg not found in the kernel (%d places)" % len(stellen))
    return stellen[0]


def teilen(zeilen, pc, starts=1):
    """-> (expected, unexpected) hit lines.  Expected: newproc() of process 0 copies the whole kernel segment (proc[0].p_addr = 0,
    256 clicks) with copyseg into the image of process 1: each byte of the old text is READ once per start of the kernel (`starts`) as
    data.  Everything else (a write, another instruction, the U880, one more read of a byte) is unexpected."""
    gut, rest, gesehen = [], [], {}
    for z in zeilen:
        m = re.search(r" RD \S+ \(em:([0-9A-F]+)\)=.*U8001 PC=<<0>>%([0-9A-F]{4})", z)
        if m and int(m.group(2), 16) == pc and gesehen.get(m.group(1), 0) < starts:
            gesehen[m.group(1)] = gesehen.get(m.group(1), 0) + 1
            gut.append(z)
        else:
            rest.append(z)
    return gut, rest


def treffer_bericht(logs, pc=None, starts=1):
    """print the hits (pc: ldir of copyseg, see teilen); -> number of unexpected hits"""
    n = 0
    for log in logs:
        t = treffer(log)
        gut = []
        if pc is not None:
            gut, t = teilen(t, pc, starts)
        n += len(t)
        print("%s: %d expected hits (copy of segment 0 for process 1), %d other watch hits" % (log, len(gut), len(t)))
        orte = {}
        for z in t:
            m = re.search(r"PC=(\S+(?: <[^>]*>)?)", z)
            k = m.group(1) if m else z
            orte[k] = orte.get(k, 0) + 1
        for k, v in sorted(orte.items())[:40]:
            print("  %6d x PC=%s" % (v, k))
        for z in t[:10]:
            print("  " + z.strip())
    return n


def _lies(a):
    with open(a.kernel, "rb") as f:
        return f.read(), textlaenge(a.lk)


def _haken_datei(arbeit, zeilen):
    os.makedirs(arbeit, exist_ok=True)
    p = os.path.join(arbeit, "haken.dbg")
    with open(p, "w") as f:
        f.write("\n".join(zeilen) + "\n")
    return p


def lauf(a):
    """boot + work tests with the hook (the run ends at the first marker that does not come).  -> True when the tests show no
    failure and the watch has no hit"""
    import cpa_disk
    import cpa_lauf
    import gastbau
    kern, text = _lies(a)
    arbeit = os.path.abspath(a.arbeit)
    os.environ["MUTOS_CPA_HOOK"] = _haken_datei(arbeit, haken(kern, text, arbeit, a.fuellen, not a.ohne_wache))
    platte = cpa_disk.bootdiskette(arbeit, kernel=kern)
    aus = {}
    erg = cpa_lauf.lauf(os.path.join(arbeit, "boot"), [gastbau.testdateien(arbeit)], [b for _, b in gastbau.TESTS], [n for n, _ in gastbau.TESTS],
                        boot_hfe=platte, ausfuehrbar=["ps", "pstat"], ausgabe=aus, schirm=True, em=a.em, haenger=True,
                        frist=3_000_000_000)
    print("run time %.0f s, log %s, hang: %s" % (aus["dauer"], aus["log"], aus["haenger"]))
    ok = gastbau.auswerten(erg) and not aus["haenger"]
    n = treffer_bericht([aus["log"]], kopier_pc(kern))
    print("MAPPROBE:", "ja" if ok and not n else "NEIN", "(work tests %s, %d unexpected watch hits)" % ("ok" if ok else "failed", n))
    return ok and not n


# guest commands of the warm restart test, before and after the machine reset
WARM1 = ["date >/tmp/w1", "sync", "sync", "sync"]      # as many commands as WARM2: the disks hold one marker file per command
WARM2 = ["cc -O t2.c >/tmp/w2 2>&1", "a.out >/tmp/w3 2>&1", "ps >/tmp/w4 2>&1", "sync"]


def warm(a):
    """boot, run a command, sync, machine reset (the RAM of the card and the mapper keep their contents), boot again, work.
    The second boot starts with the entries of the first kernel in the mapper (no new fill)."""
    import cpa_disk
    import cpa_lauf
    import gastbau
    kern, text = _lies(a)
    arbeit = os.path.abspath(a.arbeit)
    os.makedirs(arbeit, exist_ok=True)
    erster = haken(kern, text, arbeit, a.fuellen, not a.ohne_wache)
    os.environ["MUTOS_CPA_HOOK"] = _haken_datei(arbeit, erster)
    d = os.path.join(arbeit, "warm")
    orig = cpa_lauf.skript

    def skript(dirw, disketten, befehle, frist, schirm=False):
        t, nr = orig(dirw, disketten, befehle, frist, schirm)
        zeilen = t.splitlines()
        nach = zeilen[zeilen.index(cpa_lauf.ANKER):]
        # second boot: the watch of the first boot is removed, the mapper is shown as the reset left it
        zweiter = haken(kern, text, arbeit, None, not a.ohne_wache)
        os.environ["MUTOS_CPA_HOOK"] = _haken_datei(dirw, zweiter)
        vor = cpa_lauf.vorspann(dirw)
        os.environ["MUTOS_CPA_HOOK"] = os.path.join(arbeit, "haken.dbg")
        reset = ["g 200000000", "cpu u8000", "wd all", "cpu zve1"] + ["eject %s" % x for x in "ABCD"] + \
                ["mount A %s/boot4.hfe" % dirw, "reset", "cpu u8000", "dev emmap 0", "cpu zve1"]
        # the script of the first boot up to its end, then reset and the second boot with the commands of WARM2
        ende = len(zeilen) - 1 if zeilen[-1] == "q" else len(zeilen)
        t2, _ = orig(dirw, disketten, WARM2, frist, schirm)
        z2 = t2.splitlines()
        rest = z2[z2.index(cpa_lauf.ANKER):]
        return "\n".join(zeilen[:ende] + reset + vor + rest) + "\n", nr

    cpa_lauf.skript = skript
    platte = cpa_disk.bootdiskette(arbeit, kernel=kern)
    aus = {}
    erg = cpa_lauf.lauf(d, [gastbau.testdateien(arbeit)], WARM1, ["w1", "w2", "w3", "w4"], boot_hfe=platte, ausfuehrbar=["ps", "pstat"],
                        ausgabe=aus, schirm=True, em=a.em, haenger=True, frist=3_000_000_000)
    cpa_lauf.skript = orig
    print("run time %.0f s, log %s, hang: %s" % (aus["dauer"], aus["log"], aus.get("haenger")))
    for n in ("w1", "w2", "w3", "w4"):
        print("---", n, "(missing)" if erg[n] is None else "")
        print((erg[n] or b"").decode("latin-1").rstrip())
    n = treffer_bericht([aus["log"]], kopier_pc(kern), starts=2)
    ok = not aus.get("haenger") and b"GMT" in (erg["w1"] or b"") and b"summe = 5050" in (erg["w3"] or b"") and not n
    print("WARMSTART:", "ja" if ok else "NEIN")
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    for n in ("haken", "lauf", "warm"):
        p = sp.add_parser(n)
        p.add_argument("--kernel", required=True)
        p.add_argument("--lk", required=True, help="lk file of the same build (text length)")
        p.add_argument("--fuellen", type=int, help="fill the mapper with pseudo random words (seed) before the kernel starts")
        p.add_argument("--ohne-wache", action="store_true")
        if n == "haken":
            p.add_argument("--out", required=True)
        else:
            p.add_argument("--arbeit", required=True)
            p.add_argument("--em", default=EM)
            p.add_argument("--zufall", type=int, help="seed of --em-zufall: the whole card (mapper and DRAM) starts with random contents")
    t = sp.add_parser("treffer")
    t.add_argument("log", nargs="+")
    t.add_argument("--kernel", help="the kernel that ran: separates the expected hits of the copy for process 1")
    a = ap.parse_args(argv)
    if a.cmd == "treffer":
        pc = None
        if a.kernel:
            with open(a.kernel, "rb") as f:
                pc = kopier_pc(f.read())
        return 0 if not treffer_bericht(a.log, pc) else 1
    if getattr(a, "zufall", None):
        os.environ["MUTOS_EMZUFALL"] = str(a.zufall)
    if emu.fehlt():
        print("skip: emulator missing")
        return 77
    import cpa
    if cpa.fehlt(werkzeug=True):
        print("skip: CP/M tool chain missing")
        return 77
    try:
        if a.cmd == "haken":
            kern, text = _lies(a)
            aus = os.path.abspath(a.out)
            ordner = os.path.dirname(aus)
            os.makedirs(ordner, exist_ok=True)
            with open(aus, "w") as f:
                f.write("\n".join(haken(kern, text, ordner, a.fuellen, not a.ohne_wache)) + "\n")
            return 0
        return 0 if (lauf(a) if a.cmd == "lauf" else warm(a)) else 1
    except Fehler as e:
        print("FAILURE:", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
