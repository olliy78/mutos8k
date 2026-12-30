"""Guard for plan 61 M0b: memory reserve in kernel segment 0 (doc/plus/speicher_seg0.md).

The fixed objects of abs.s (cfreelist, tty/lp/disk mailboxes, nofault cells, mapq, cfree) live at E540..EB7A, directly below the table of
M8KBOOT (EB80), so that text + data + BSS can grow up to E540.  Host tests (stage 0) keep the map, the tools and the sources consistent;
the guest test shows that the kernel works with the moved objects: the reserve stays untouched and the disk requests run through the
moved mailbox.  Guest test: set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py (about 4 minutes).
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import seg0karte  # noqa: E402

PLUS = pfade.pfad("kernel", "plus")
RESERVE_MIN = 4096          # plan 61 M0b acceptance: bytes for text + data + BSS growth
gast = pytest.mark.gast


def _abs_s():
    return (PLUS / "abs.s").read_text()


def _ureg():
    return (pfade.pfad("kernel", "c", "ureg.c")).read_text()


def test_karte_stimmig():
    """The checked layout: no overlap, nothing behind EB80, `_absend` is the end of the small objects, cfree after it."""
    k = seg0karte.karte(_abs_s(), _ureg())
    namen = [n for _, _, n in k]
    assert namen[0] == "_cfreeli" and namen[-1] == "_cfree"
    assert k[-1][1] <= seg0karte.TABELLE
    sym = seg0karte.abs_symbole(_abs_s())
    assert sym["_cfree"] >= sym["_absend"]


def test_karte_erkennt_fehler():
    """The checker is not a rubber stamp: overlap, an object behind EB80 and a wrong `_absend` are refused."""
    s = _abs_s()
    sym = seg0karte.abs_symbole(s)

    def setze(name, neu):
        return s.replace("$ABS %%%04X\nG\n%s\t" % (sym[name], name), "$ABS %%%04X\nG\n%s\t" % (neu, name))
    with pytest.raises(ValueError, match="overlaps"):
        seg0karte.karte(setze("_ttyobuf", sym["_ttyhw"] + 4), _ureg())
    with pytest.raises(ValueError, match="table of M8KBOOT"):
        seg0karte.karte(setze("_cfree", 0xEB00), _ureg())
    with pytest.raises(ValueError, match="_absend"):
        seg0karte.karte(setze("_absend", sym["_absend"] + 2), _ureg())


def test_grenzen_der_werkzeuge_gleich_der_karte():
    """BSS_GRENZE (basis.py) and the range of the fixed objects (gastbau.py) are the first object of abs.s / the table of M8KBOOT."""
    import basis
    import gastbau
    sym = seg0karte.abs_symbole(_abs_s())
    assert basis.BSS_GRENZE == sym["_cfreeli"] == min(v for n, v in sym.items() if n not in seg0karte.KEIN_OBJEKT)
    # FREI_VON is the lowest address a fixed object may have (the block start with all switches on, E536); the plus build starts higher (plan 65 L1)
    assert gastbau.FREI_VON <= sym["_cfreeli"] and gastbau.FREI_BIS == seg0karte.TABELLE
    assert sym["_cfreeli"] == seg0karte.block_start(seg0karte.schalter())
    assert seg0karte.postfach() == (sym["_rkmbox"], sym["_rkmbox"] + 13)


def test_lk_pruefen_grenze():
    """gastbau.lk_pruefen refuses a BSS that reaches over the first fixed object (E540) and accepts one just below it."""
    import struct
    import gastbau
    bss_s = (PLUS / "bss.s").read_text()
    import basis
    summe = sum(g for _, g in basis.bss_groessen(bss_s))

    def lk(text_data):
        return struct.pack(">4H", 0o407, text_data, 0, summe) + b"\0" * 8

    ok = basis.BSS_GRENZE - summe
    assert gastbau.lk_pruefen(lk(ok), bss_s, _abs_s(), _ureg())[4] == basis.BSS_GRENZE
    with pytest.raises(gastbau.Fehler, match="reaches over cfreelist"):
        gastbau.lk_pruefen(lk(ok + 2), bss_s, _abs_s(), _ureg())


# mapinit.s: %BC00 = the u area in the window page UWIN
MAPINIT_WERTE = ("#%BC00",)


def test_keine_festen_adressen_im_quelltext():
    """No source of the plus kernel carries a literal address of a fixed object (D200..EB7F) any more: low.s uses the symbols of abs.s,
    rk.c the symbol rkmbox (the literal D532 stays only in the branch without PLUSCFG, the original)."""
    muster = re.compile(r"(?:0x|%|\b0?)([DE][0-9A-F]{3})\b")
    funde = []
    quellen = [q for q in PLUS.glob("*.s") if q.name != "abs.s"] + [PLUS / "daten.c"] + list((pfade.pfad("kernel", "c")).glob("*.c"))
    for q in quellen:
        text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), q.read_text(), flags=re.S)
        for n, zeile in enumerate(text.splitlines(), 1):
            if zeile.lstrip().startswith(("!", "WV ")):      # comments; raw instruction words of dead code (low.s), not addresses
                continue
            if q.name == "mapinit.s":       # plan 68 M1: a mapper entry and the u window of uwin(), no fixed objects
                for wert in MAPINIT_WERTE:
                    zeile = zeile.replace(wert, "")
            for m in muster.finditer(zeile):
                if 0xD200 <= int(m.group(1), 16) < 0xEB80 and "u_ex[0]" not in zeile:      # E707/E807: a.out magic numbers
                    funde.append("%s:%d: %s" % (q.name, n, zeile.strip()))
    assert seg0karte.param("UWIN", "em1024") + 0xC00 == 0xBC00
    assert [f.split(": ", 1)[1] for f in funde] == ["#define MBX\t((struct rkmbx *)0xD532)"] and funde[0].startswith("rk.c:"), funde
    low = (PLUS / "low.s").read_text()
    sym = seg0karte.abs_symbole(_abs_s())
    for n in ("_absend", "_nofault", "_nofhdl", "_fpcell"):
        assert n in sym and n in low, n
    rk = (pfade.pfad("kernel", "c", "rk.c")).read_text()
    assert re.search(r"#ifdef PLUSCFG\nextern struct rkmbx rkmbox;.*\n#define MBX\t\(&rkmbox\)\n#else\n", rk)


def test_fdpad_entfernt():
    """The 140 byte filler of text + data is gone (M0b step 3); only the 4 byte LAGE filler stays (see the comment in daten.c)."""
    daten = (PLUS / "daten.c").read_text()
    assert "fdpad" not in re.sub(r"/\*.*?\*/", "", daten, flags=re.S)
    assert re.search(r"^#if \(4 \+ KREG_PAD\) > 0\nchar lagepad\[4 \+ KREG_PAD\] = \{ 1 \};\n#endif$", daten, re.M)


def test_doku_karte_gleich_abs_s():
    """The map of doc/plus/speicher_seg0.md names every object of abs.s with its address and the range limits."""
    doc = (pfade.pfad("doc", "plus", "speicher_seg0.md")).read_text()
    sym = seg0karte.abs_symbole(_abs_s())
    fehlt = [n for n, a in sym.items() if n not in seg0karte.KEIN_OBJEKT and "%04X" % a not in doc]
    assert not fehlt, fehlt
    assert "%04X" % seg0karte.TABELLE in doc


@gast
def test_reserve_unberuehrt_und_postfach_umgezogen(tmp_path):
    """Guest (em256): boot + work tests with a raw write watch on the reserve (above the BSS, below E540) and on the moved disk mailbox.
    No write of a value other than 0 in the reserve (so nothing, in particular nothing at the old D532..D53F, is used any more), the work tests pass, and the
    kernel's disk requests are seen in the mailbox at its new address (decoded by swap_last.anfragen)."""
    import cpa
    import swap_last
    import seg0_messung
    datei = os.environ.get("K1520_PLUS_KERNEL")
    if not datei:
        pytest.skip("set K1520_PLUS_KERNEL to a mutos_1216 built by tools/plus/gastbau.py")
    if cpa.fehlt(werkzeug=True):
        pytest.skip("emulator or tool chain missing")
    import basis
    kern = open(datei, "rb").read()
    bss_s = (PLUS / "bss.s").read_text()
    bss_ende_max = len(kern) + sum(g for _, g in basis.bss_groessen(bss_s))      # the file is padded to 512: an upper bound of the BSS end
    assert seg0karte.reserve(bss_ende_max) >= RESERVE_MIN, "reserve %d bytes" % seg0karte.reserve(bss_ende_max)
    von, bis = seg0karte.postfach()
    ok, log = seg0_messung.boot_wache(str(tmp_path), kern, [(bss_ende_max, basis.BSS_GRENZE - 1), (von, bis)])
    assert ok, "work tests failed"
    # `start` clears the memory up to `_absend` (zero writes into the reserve, harmless: new BSS variables start at 0); anything else is a use
    assert seg0_messung.treffer(log, bss_ende_max, basis.BSS_GRENZE - 1, nur_nichtnull=True) == []
    anf = swap_last.anfragen(log)
    assert len(anf) >= 10, "disk requests seen at the new mailbox: %d" % len(anf)


# ---- plan 62 O8: the default watch range of seg0_messung.py follows the layout ----------------------------------------------------------------
def test_messung_standardbereich_folgt_dem_layout():
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
    import seg0_messung as M
    import seg0karte
    import kopt_zaehlen
    bss = sum(g for _, g in kopt_zaehlen.bss_liste())
    # a kernel file as built: text+data N bytes, last data object lagepad {1,0,0,0}, padded with zeros to 512
    for textdaten in (34678, 35780, 38688):
        kern = bytes([0x55]) * (textdaten - 4) + bytes([1, 0, 0, 0]) + bytes(512 - textdaten % 512)
        von, bis = M.standardbereich(kern)
        assert von == textdaten + bss and bis == seg0karte.block_start(seg0karte.schalter()) - 1
        assert von < bis                                   # the range exists and lies below the fixed block
    # the old fixed default (D8A0..EB7F) is gone: with the plus build of plan 65 L1 it lies inside the fixed block (E672 and up)
    assert seg0karte.block_start(seg0karte.schalter()) < 0xEB7F
    # against the real kernels when present: the BSS end of the guest build logs (doc/plus/speicher_seg0.md 10a)
    # kernels built before plan 65 L4 lack the L4 BSS objects (_ttyrx, _ttyibuf: 156 bytes), so they are measured with the BSS of their build
    # likewise the objects of plan 50 R3 (real time clock, 30 bytes)
    vor_rtc = sum(g for n, g in kopt_zaehlen.bss_liste() if not n.startswith("_rtc"))
    assert bss - vor_rtc == 0x0E + 0x0E + 2
    vor_l4 = sum(g for n, g in kopt_zaehlen.bss_liste() if n not in ("_ttyrx", "_ttyibuf") and not n.startswith("_rtc"))
    assert vor_rtc - vor_l4 == 0x1C + 0x80
    # plan 51: rkmnt grew from 4 to 8 bytes; the kernels below have the 4 byte one
    vor_l4, vor_rtc = vor_l4 - 4, vor_rtc - 4
    # plan 71 C6: coremap and swapmap 16 -> 33 entries, NMOUNT 5 -> 10 (+68 +68 +30 bytes of BSS): the kernels below have the old sizes
    vor_l4, vor_rtc = vor_l4 - 166, vor_rtc - 166
    for name, ende, summe in (("l1o", 0xCD14, vor_l4), ("l1kopt", 0xC8C6, vor_l4), ("l4kopt", 0xCAB4, vor_rtc)):
        p = pfade.pfad("disks", "gebaut") / ("mutos_1216.plus-" + name)
        if p.is_file():
            assert M.bss_ende(p.read_bytes(), summe) == ende, name


def test_postfach_folgt_dem_kernelabbild():
    """plan 65 L1 moved the disk mailbox (E802 with all switches on -> E838).  seg0karte.postfach(kern) must take it from the image
    (the `ld rN,#_rkmbox` of rkstart): an older plus kernel (plus-u3, E802) watched at E838 gave an empty request list (test_plus_fpanw swap)."""
    import sys
    sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
    import seg0karte as s
    neu = [x for n, x, _ in s.layout(s.schalter()) if n == "_rkmbox"][0]
    alt = [x for n, x, _ in s.layout(s.AN) if n == "_rkmbox"][0]
    assert (alt, neu) == (0xE802, 0xE838)
    def bild(adr):
        b = bytearray(0x1000)
        b[0x300:0x300 + len(s.NEU_KENNUNG)] = s.NEU_KENNUNG
        b[0x800:0x804] = b"\x21\x03" + adr.to_bytes(2, "big")
        b[0x900:0x902] = (0xE802 if adr != 0xE802 else 0xE838).to_bytes(2, "big")    # a plain data word must not count
        return bytes(b)
    assert s.postfach(bild(0xE802)) == (0xE802, 0xE802 + 13)
    assert s.postfach(bild(0xE838)) == (0xE838, 0xE838 + 13)
    assert s.postfach(bytes(0x1000)) == (s.ALT_POSTFACH, s.ALT_POSTFACH + 13)       # original layout
    gebaut = pfade.pfad("disks", "gebaut")
    for name, adr in (("mutos_1216.plus-u3", 0xE802), ("mutos_1216.plus-l1kopt", 0xE838)):
        if (gebaut / name).exists():
            assert s.postfach((gebaut / name).read_bytes())[0] == adr, name
