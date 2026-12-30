"""Guard for plan 54 K5: the configuration table of M8KBOOT in EM segment 0 at EB80H (layout plan 54a 2.1).

Guest (`gast`): (a) the loader writes exactly one 128-byte record (table + zeros) and the kernel, nothing else in EM segment 0
(the segment is filled with a pattern first); (b) boot + work tests over CP/A leave EB80H..EBFFH untouched, a raw watchpoint
sees no write after the loader's own 128 writes and the 4 of the memory probe of mutoscpa (plan 61 M2), one read of
the record (fork of process 0 copies segment 0); a kernel with the identification string (K6.1, since K9.3) additionally reads the 24 bytes of the table.  (b) with the natural mutos-plus kernel needs K1520_PLUS_KERNEL=<file>.
"""
import os
import re
import sys

import pytest

from test_plus_cpa_lader import (KENN_ADR, _com, _kernel, _lauf, _mit_block, _need, _neu_summe, _release_adr, cpa, markiert)

import cpa_lauf  # noqa: E402  (tools/plus, on sys.path through test_plus_cpa_lader)

gast = pytest.mark.gast
TAB = 0xEB80
SATZ = 128


def _soll(formate=(1, 1, 1, 1), laufwerke=(0xFF,) * 4):
    """The whole record as plan 54a 2.1 demands it (big endian), the rest of the 128 bytes zero."""
    t = b"M8KC" + bytes([1, 8, 0, 0])       # plan 51: 8 units
    for f, d in zip(formate, laufwerke):
        t += bytes([f, d]) + {1: 608, 2: 608, 3: 1440}[f].to_bytes(2, "big")
    t += bytes([0, 0xFF, 0, 0]) * 4        # units 4..7: no hard disk in the default patch block
    assert len(t) == 40
    return t.ljust(SATZ, b"\0")


def _konfig(formate, laufwerke):
    def a(b):
        b[31:35] = bytes(laufwerke)
        b[36:40] = bytes(formate)
        _neu_summe(b)
    return _mit_block(_com(), a)


def _alt31():
    """Block of plan 54 K1 (used length 31): bytes 31.. are zero there and must not be taken as drive 0."""
    def a(b):
        b[7] = 31
        b[31:127] = bytes(96)
        _neu_summe(b)
    return _mit_block(_com(), a)


MUSTER = bytes((i * 7 + (i >> 8) + 3) % 256 for i in range(65536))

FAELLE = {
    "standard": (_com, _soll()),
    "typ3": (lambda: _konfig((1, 1, 1, 3), (0xFF, 2, 0, 3)), _soll((1, 1, 1, 3), (0xFF, 2, 0, 3))),
    "typ2": (lambda: _konfig((1, 2, 1, 1), (0xFF, 2, 0, 3)), _soll((1, 2, 1, 1), (0xFF, 2, 0, 3))),
    "alt31": (_alt31, _soll()),
}


@gast
@pytest.mark.parametrize("modus", ["K", "voll"])
@pytest.mark.parametrize("fall", sorted(FAELLE))
def test_tabelle_im_em(tmp_path, fall, modus):
    _need()
    arbeit = str(tmp_path)
    kern = _kernel(arbeit)
    if fall == "typ3":     # since K6.6 the loader wants the marker for it; the U8001 is not started here
        kern = markiert(kern, 1)
    com, soll = FAELLE[fall][0](), FAELLE[fall][1]
    muster = os.path.join(arbeit, "muster.bin")
    open(muster, "wb").write(MUSTER)
    halt = "0x%04X" % _release_adr() if modus == "K" else "0x9000"     # table must be there before anything starts the U8001
    dat = {"M8KBOOT.COM": com, "MUTOS.SYS": kern}
    log = _lauf(arbeit, dat, ["load %s em:0" % muster,
                              "keys M8KBOOT\\sK\\r" if modus == "K" else "keys M8KBOOT\\r",
                              "b " + halt, "g 80000000",
                              "save %s/em.bin em:0 65536" % arbeit, "screen"])
    assert re.search(r"bp.*PC=%s" % halt[2:], log, re.I), "stop before the start of the U8001 not reached"
    em = open(os.path.join(arbeit, "em.bin"), "rb").read()
    assert em[TAB:TAB + SATZ] == soll, em[TAB:TAB + SATZ].hex(" ")
    erwartet = bytearray(MUSTER)
    erwartet[:len(kern)] = kern
    erwartet[TAB:TAB + SATZ] = soll
    anders = [i for i in range(65536) if em[i] != erwartet[i]]
    assert not anders, "other bytes of EM segment 0 changed: %d, first %04X" % (len(anders), anders[0])


@gast
@pytest.mark.parametrize("typen", [(1, 4, 1, 1), (1, 1, 1, 0), (1, 1, 255, 1)])
def test_unbekannter_typ(tmp_path, typen):
    """Plan 54c K9.2: only the disk types 1..3 exist (0 and 4 ff. are refused before the first file access)."""
    _need()
    arbeit = str(tmp_path)
    log = _lauf(arbeit, {"M8KBOOT.COM": _konfig(typen, (0xFF,) * 4), "MUTOS.SYS": _kernel(arbeit)},
                ["keys M8KBOOT\\r", 'gscreen "M8KBOOT: " 400000000', "g 60000000", "screen"])
    t = cpa.schirm(log)
    assert "UNKNOWN DISK TYPE" in t, t
    assert re.search(r"A>\.?$", t.rstrip()), ("warm boot back to the prompt", t)


@gast
def test_kernel_bis_an_die_tabelle(tmp_path):
    """A kernel file that would reach EB80H is refused (472 records)."""
    _need()
    log = _lauf(str(tmp_path), {"M8KBOOT.COM": _com(), "MUTOS.SYS": b"\x55" * (TAB + SATZ)},
                ["keys M8KBOOT\\r", 'gscreen "M8KBOOT: " 400000000', "g 60000000", "screen"])
    assert "OVER 58 KB" in cpa.schirm(log)


def _mit_wache(arbeit, original):
    """cpa_lauf.skript plus: raw watchpoint on the record from `A>` on, dumps at the mask and at the end."""
    def skript(a, disketten, befehle, frist, schirm=False):
        text, nr = original(a, disketten, befehle, frist, schirm)
        z = text.splitlines()
        i = z.index('gscreen "A>" 300000000') + 1
        z[i:i] = ["wpa em:EB80..EBFF"]
        i = z.index('gscreen "ready (r)" 300000000') + 1
        z[i:i] = ["save %s/vor.bin em:EB80 128" % arbeit]
        assert z[-1] == "q"
        z[-1:] = ["save %s/nach.bin em:EB80 128" % arbeit, "wl", "q"]
        return "\n".join(z) + "\n", nr
    return skript


@gast
@pytest.mark.parametrize("welcher", ["original", "plus"])
def test_bereich_bleibt_unberuehrt(tmp_path, monkeypatch, welcher):
    _need()
    arbeit = str(tmp_path)
    if welcher == "original":
        kern = _kernel(arbeit)
    else:
        datei = os.environ.get("K1520_PLUS_KERNEL")
        if not datei:
            pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
        kern = open(datei, "rb").read()
    monkeypatch.setattr(cpa_lauf, "skript", _mit_wache(arbeit, cpa_lauf.skript))
    assert cpa_lauf.boot(arbeit, kern), "work tests failed"
    soll = _soll()
    assert open(os.path.join(arbeit, "vor.bin"), "rb").read() == soll
    # plan 61 M2: before the kernel start mutoscpa probes the memory size in mc_nseg (+28H) and leaves it there (em256: 4, mc_nmb +2AH: 0)
    nach = bytearray(soll)
    nach[0x28:0x2A] = (4).to_bytes(2, "big")
    assert open(os.path.join(arbeit, "nach.bin"), "rb").read() == bytes(nach)
    log = open(os.path.join(arbeit, "boot", "lauf.log"), errors="replace").read()
    assert "(roh: U8001 und U880)" in log, "watchpoint not accepted"
    # watch lines: "[wp16] <time> WR em:0D600=4D  <who>" / "[wr16] ... RD ..."
    treffer = [ln for ln in log.splitlines() if re.match(r"\[w[pr]16\]", ln)]
    schreiben = [ln for ln in treffer if " WR " in ln]
    lesen = [ln for ln in treffer if " RD " in ln]
    pcs = sorted({m.group(1) for ln in lesen for m in [re.search(r"U8001 PC=(\S+)", ln)] if m})
    print("watch hits: %d writes, %d reads, read PCs %s" % (len(schreiben), len(lesen), pcs))
    # M8KBOOT writes the record; the probe of mutoscpa writes AAH, 55H (through segment 4, the mirror on EM256) and the result (two words, plan 71 C3)
    assert len(schreiben) == SATZ + 6 and all("U880 " in ln for ln in schreiben), \
        "expected only the 128 writes of M8KBOOT and 6 of the memory probe: %r" % schreiben[SATZ:]
    # one read of the whole record: newproc() of process 0 copies the kernel segment (proc[0].p_addr = 0, 256 clicks) with copyseg.
    # A mutos-plus kernel (identification string, plan 54a K6.1) also reads the 24 bytes of the table in rkblks, once per disk request.
    probe = [ln for ln in lesen if "U880 " in ln]          # the one read back of the memory probe
    assert len(probe) == 1, probe
    lesen = [ln for ln in lesen if ln not in probe]
    assert all("U8001" in ln for ln in lesen), "a read by another: %r" % [ln for ln in lesen if "U8001" not in ln][:5]
    stellen = [(int(re.search(r"em:0?([0-9A-F]{4})\)?=", ln).group(1), 16), re.search(r"U8001 PC=(\S+)", ln).group(1)) for ln in lesen]
    kopie = {pc for a, pc in stellen if a >= TAB + 24}
    assert len(kopie) == 1, kopie
    ganz = [a for a, pc in stellen if pc in kopie]
    rest = [a for a, pc in stellen if pc not in kopie]
    assert sorted(ganz) == list(range(TAB, TAB + SATZ)), len(ganz)
    if kern[KENN_ADR:KENN_ADR + 11] == b"MUTOS-PLUS ":
        assert rest and all(TAB <= a < TAB + 24 for a in rest), (len(rest), sorted(set(rest))[:30])
    else:
        assert not rest, (len(rest), pcs)
