"""Plan 61 T3, feasibility probe of the code/data split: the kernel plus-p6 with mapinit (gastbau.py --var mapprobe) fetches its
instructions from segment 15 while the old text in segment 0 is overwritten.

Host: the extra module is part of the variants mapprobe/mapbad only.
Guest (`gast`; emulator with the system instruction fetch mapped, K1520EMU; builds the probe kernels in the guest on
mutos_1216.plus-p6, or takes them from MUTOS_MAPPROBE_DIR/<variant>/{lk,mutos_1216}):
  (a) mapper filled with pseudo random words before the start: boot, work tests, no access to the old text, context 0 as intended;
  (b) control: one I entry points to the wrong page -> the run must fail.
"""
import argparse
import os
import re

import pytest

import pfade
from test_plus_cpa_lader import _need

import emu  # noqa: E402
import gastbau  # noqa: E402  (tools/plus)
import mapprobe  # noqa: E402

gast = pytest.mark.gast
SAAT = 4711


@pytest.mark.parametrize("var", ["none", "mapprobe", "mapbad"])
def test_module_only_in_probe_variants(var, monkeypatch):
    monkeypatch.setattr(gastbau, "VARIANTE", var)
    mk1, mk2, mf = gastbau.makefiles()
    drin = var != "none" and "mapinit.o" in mk2 and "mapinit.o" in mf and ("-DMAPPROBE" if var == "mapprobe" else "-DMAPBAD") in mk2
    assert drin == (var != "none")
    assert ("mapinit" in mk1 + mk2 + mf) == drin


def test_bad_variant_changes_the_source():
    with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "mutos-plus", gastbau.MAPDIR, "mapinit.s")) as f:
        quelle = f.read()
    for alt, neu in gastbau.MODULE_DAZU["mapbad"][2]:
        assert quelle.count(alt) == 1 and neu != alt


def _mapper_fehlt():
    """True when the emulator does not map the instruction fetch of system mode (GAL SEGSEL since 2026-12-23)"""
    if emu.fehlt():
        return True
    with open(os.path.join(emu.emulator(), "core", "cards", "em", "em.h"), errors="replace") as f:
        t = f.read()
    # GAL of plan 61 T1 (instruction fetch of segment 0), or GAL of plan 68 M0 (all of system mode except the table window)
    return not re.search(r"return !c\.system \|\| \(c\.isInstructionFetch\(\) && \(c\.seg & |if \(c\.seg & 0x40\) return false;", t)


def _kern(tmp_path, monkeypatch, var):
    fertig = os.environ.get("MUTOS_MAPPROBE_DIR")
    if fertig:
        return os.path.join(fertig, var, "mutos_1216"), os.path.join(fertig, var, "lk")
    monkeypatch.setattr(gastbau, "VARIANTE", var)
    arbeit = str(tmp_path / ("bau_" + var))
    erg = gastbau.bauen_platte(arbeit)
    assert gastbau.pruefen(erg) == []
    return os.path.join(arbeit, "mutos_1216"), os.path.join(arbeit, "lk")


def _lauf(tmp_path, monkeypatch, var):
    _need()
    if _mapper_fehlt():
        pytest.skip("emulator without the mapped system instruction fetch (K1520EMU)")
    kern, lk = _kern(tmp_path, monkeypatch, var)
    monkeypatch.setenv("MUTOS_CPA_HOOK", "")
    a = argparse.Namespace(kernel=kern, lk=lk, arbeit=str(tmp_path / var), fuellen=SAAT, ohne_wache=False, em=mapprobe.EM)
    return mapprobe.lauf(a), os.path.join(a.arbeit, "boot", "lauf.log"), lk


@gast
def test_kernel_runs_from_segment_15(tmp_path, monkeypatch):
    ok, log, lk = _lauf(tmp_path, monkeypatch, "mapprobe")
    assert ok
    with open(log, errors="replace") as f:
        t = f.read()
    seiten = (mapprobe.textlaenge(lk) + 0xFFF) >> 12
    k0 = t[t.index("(dbg) dev emmap 0 all"):]
    k0 = k0[:k0.index("(dbg)", 10)]
    eintraege = {(m.group(1), int(m.group(2)), int(m.group(3), 16) >> 12): (int(m.group(4), 16), m.group(5), m.group(6))
                 for m in re.finditer(r"(?m)^ *([ID]) seg +(\d+) off ([0-9A-F]{4}) -> Seite ([0-9A-F]{2}) .*V=(\d) W=(\d)", k0)}
    for p in range(16):                              # (I, segment 0): the text pages lie in segment 15, the rest is invalid
        e = eintraege.get(("I", 0, p))
        assert (e is not None and e == (0xF0 + p, "1", "0")) if p < seiten else (e is None or e[1] == "0"), "I seg 0 page %d: %r" % (p, e)
        assert eintraege.get(("I", 1, p)) == (0x10 + p, "1", "1") and eintraege.get(("D", 14, p)) == (0xE0 + p, "1", "1"), p


@gast
def test_wrong_entry_is_noticed(tmp_path, monkeypatch):
    ok, _, _ = _lauf(tmp_path, monkeypatch, "mapbad")
    assert not ok
