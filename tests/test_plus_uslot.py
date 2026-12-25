"""Plan 61 T4: two kernels from one source tree (-DEM1024) and the slot base of the u area copies (param.h USLBAS, abs.s _uslot).

  host    every slot access goes through USLBAS / _uslot; abs.s of each target and variant carries the value of param.h; the em1024 target
          puts -DEM1024 on every cc line and links mapinit; the checks of the slot range (seg0karte.slots_pruefen)
  guest   test_gast_slot_verlegt   the kernel with the slots at D400 (--var uslbas) passes exec under swapping and four parallel compilations
          test_gast_kontrolle      --var uslbasx (swapin() keeps EC00) crashes in the swap job of the regression set
The kernels are built in the guest on the hard disk (hdrun.BAUKERNEL) unless $K1520_PLUS_SLOTDIR holds <variant>/mutos_1216 already.
"""
import os
import re
import shutil
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import messung as M  # noqa: E402
import pfade  # noqa: E402
import gastbau  # noqa: E402
import seg0karte  # noqa: E402
import test_plus_swapexec as SE  # noqa: E402

gast = pytest.mark.gast


def _cpp(modul, flags=()):
    if not shutil.which("cpp"):
        pytest.skip("cpp missing")
    r = subprocess.run(["cpp", "-P", "-undef", "-I%s" % pfade.pfad("kernel", "h"), "-I%s" % pfade.pfad("kernel", "c"), *flags,
                        str(pfade.pfad("kernel", "c") / (modul + ".c"))], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


def _low():
    return re.sub(r"![^!]*!", "", pfade.pfad("kernel", "plus", "low.s").read_text())


def test_alle_c_zugriffe_folgen_uslbas():
    """with a marker value instead of EC00 no EC00/ECFF is left in slp.c and text.c: five places (swapin, three of newproc, xswap)"""
    for flags in (["-DPLUSCFG"], ["-DPLUSCFG", "-DEM1024"], []):
        slp = _cpp("slp", flags + ["-DKREGV_UB"])
        text = _cpp("text", flags + ["-DKREGV_UB"])
        assert not re.search(r"0x(EC00|ECFF)", slp + text, re.I), flags
    slp, text = _cpp("slp", ["-DPLUSCFG", "-DKREGV_UB"]), _cpp("text", ["-DPLUSCFG", "-DKREGV_UB"])
    assert slp.count("0xD400") >= 2 and "t + 0xD400" in text


def test_kontrolle_genau_eine_stelle():
    slp = _cpp("slp", ["-DPLUSCFG", "-DKREGV_UB", "-DKREGV_UX"])
    assert slp.count("0xEC00") == 1 and "t += 0xEC00;" in slp and "0xECFF" not in slp


def test_low_s_nimmt_uslot():
    """_resume takes the symbol of abs.s; the only EC00 left in low.s is the clear of EC00..FFFF in start (live u; the slots of a moved
    base lie inside the BSS clear, and clearing from _uslot would hit the table of M8KBOOT)"""
    low = _low()
    resume = low[low.index("\n_resume:"):low.index("\n_mapaddr:")]
    assert resume.count("#_uslot") == 2 and "%EC00" not in resume
    assert low.count("%EC00") == 1 and "ld\tr2,#%EC00" in low[low.index("\nstart:"):low.index("\ncret:")]


def test_abs_s_je_ziel_und_variante():
    c = seg0karte.schalter()
    assert seg0karte.uslot("em256") == 0xEC00 and seg0karte.uslot("em1024") == 0xD000      # EM1024: only _uslot of low.s
    assert seg0karte.uslot("em256", ["KREGV_UB"]) == 0xD400
    abs_s = pfade.pfad("kernel", "plus", "abs.s").read_text()
    assert seg0karte.abs_symbole(abs_s)["_uslot"] == seg0karte.uslot()
    assert seg0karte.abs_symbole(seg0karte.abs_s_erzeugen(c, basis=0xD400))["_uslot"] == 0xD400


def test_slotpruefung():
    block = seg0karte.block_start(seg0karte.schalter())
    seg0karte.slots_pruefen(0xEC00, block, 0xD000)
    seg0karte.slots_pruefen(0xD400, block, 0xD000)
    for basis, bss, wort in ((0xD401, 0, "multiple"), (0xD400, 0xD500, "BSS"), (0xE400, 0, "fixed block"), (0xEF00, 0, "live u")):
        with pytest.raises(ValueError, match=wort):
            seg0karte.slots_pruefen(basis, block, bss)


def test_ziel_em1024_in_den_makefiles(monkeypatch):
    mapinit = "mapinit.o"
    alt = gastbau.makefiles()
    assert not any("EM1024" in "\n".join(z for z in t.splitlines() if z.startswith("\t")) or mapinit in t for t in alt)
    monkeypatch.setattr(gastbau, "ZIEL", "em1024")
    neu = gastbau.makefiles()
    for a, n in zip(alt, neu):
        cc = [z for z in n.splitlines() if re.match(r"\tx?cc ", z)]
        assert cc and all(" -DEM1024 -c " in z for z in cc)
        assert [z for z in cc if "mapinit" not in z] == [z.replace(" -c ", " -DEM1024 -c ") for z in a.splitlines() if re.match(r"\tx?cc ", z)]
    assert mapinit in neu[1] and mapinit in neu[2] and mapinit not in neu[0]
    assert re.search(r"^#ifdef EM1024\n\tmapinit\(\);", pfade.pfad("kernel", "c", "main.c").read_text(), re.M)


@pytest.mark.parametrize("var", gastbau.SLOT_VARIANTEN)
def test_slotvarianten_setzen_schalter(var, monkeypatch):
    monkeypatch.setattr(gastbau, "VARIANTE", var)
    mk1, mk2, mf = gastbau.makefiles()
    assert re.search(r"^\txcc .* -DKREGV_UB -c \$\(SRC\)/text\.c$", mk1, re.M)
    assert re.search(r"^\txcc .* -DKREGV_UB( -DKREGV_UX)? -c \$\(SRC\)/slp\.c$", mf, re.M)
    assert ("KREGV_UX" in mf) == (var == "uslbasx")
    assert gastbau.uslot_basis() == 0xD400


# ---------------------------------------------------------------------------------------------------------------- guest

def _slotkernel(tmp_path, var):
    ort = os.environ.get("K1520_PLUS_SLOTDIR")
    if ort and os.path.isfile(os.path.join(ort, var, "mutos_1216")):
        return os.path.join(ort, var, "mutos_1216")
    d = tmp_path / ("bau_" + var)
    r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "plus" / "gastbau.py"), "bauen", "--arbeit", str(d), "--var", var],
                       capture_output=True, text=True, timeout=3600)
    if r.returncode == 77:
        pytest.skip(r.stdout[-300:])
    assert r.returncode == 0, r.stdout[-2000:]
    shutil.rmtree(d / "platte", ignore_errors=True)
    return str(d / "mutos_1216")


@gast
def test_gast_slot_verlegt(tmp_path):
    SE._kernel()                                     # skips without emulator / CP/M tool chain
    k = _slotkernel(tmp_path, "uslbas")
    s = M.messen(str(tmp_path / "swapexec"), "C1P", "swapexec", kernel=k, p=SE.profil())
    assert s["anfragen"]["klassen"]["swap"]["schreiben"][0] > 0, "no swapping, the test shows nothing"
    assert s["ok"], (s["ende"], s["res"], s["meldungen"], s.get("schirm"))
    s = M.messen(str(tmp_path / "l3"), "C1P", "L3", 4, kernel=k)
    assert s["ok"], (s["ende"], s["res"], s["meldungen"], s.get("schirm"))


@gast
def test_gast_kontrolle(tmp_path):
    """the swap job of the regression set (tools/plus/kregress.py job sw) on the control: the kernel crashes on the first swapin.  The job
    ends at the hang; the crash message on the console makes the verdict independent of the time cap."""
    SE._kernel()
    k = _slotkernel(tmp_path, "uslbasx")
    r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "plus" / "kregress.py"), "lauf", "--stufe", "2", "--jobs", "sw",
                        "--kernel", k, "--referenz", "plus", "--arbeit", str(tmp_path / "kr")], capture_output=True, text=True, timeout=3600)
    assert r.returncode == 1, "a kernel whose swapin() ignores USLBAS passes: the variant proves nothing\n" + r.stdout[-2000:]
    log = (tmp_path / "kr" / "sw" / "boot" / "lauf.log").read_text(errors="replace")
    assert re.search(r"(?m)^  \|(parity during|panic)", log), r.stdout[-2000:]
