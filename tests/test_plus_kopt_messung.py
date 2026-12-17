"""Plan 62 O4: host part of the measuring tools tools/plus/kopt_a4_messung.py (cycle model from the emulator's instruction table) and
tools/plus/kopt_asprobe.py (calr probe).  The guest parts (cover run, as probe) are in doc/plus/kopt.md section 4."""
import os
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "plus"))
M = pytest.importorskip("kopt_a4_messung")
TABELLE = M.TABELLE


class It:
    def __init__(self, mn, ops):
        self.mn, self.ops = mn, ops


pytestmark = pytest.mark.skipif(not os.path.isfile(TABELLE), reason="emulator project (instruction table) missing")


@pytest.mark.parametrize("mn,ops,takte", [
    ("jr", ["L1"], 6), ("jr", ["ne", "L1"], 6), ("jp", ["cret"], 7), ("jp", ["@r1"], 10), ("ret", [], 10), ("call", ["csv"], 12), ("calr", ["_f"], 10),
    ("ld", ["r2", "r3"], 3), ("ld", ["r2", "@r3"], 7), ("inc", ["SP", "#%2"], 4), ("bit", ["@r12", "#%3"], 8), ("cpb", ["@r12", "#%3"], 11),
    ("testb", ["%3(r13)"], 12), ("ldm", ["@r15", "r8", "#7"], 32)])
def test_zyklen_wie_in_der_tabelle(mn, ops, takte):
    assert M.zyklen(It(mn, ops), M.tabelle()) == takte


def test_csv_cret_136_takte():
    """the claim of the studie: `call csv` + csv + `jp cret` + cret = 136 cycles by the table (the studie said 135: csv 60, cret 57 here)"""
    t = M.tabelle()
    csv = [("ld", ["r1", "@r15"]), ("dec", ["r15", "#%C"]), ("ldm", ["@r15", "r8", "#7"]), ("ld", ["r14", "r15"]), ("inc", ["r14", "#%C"]), ("jp", ["@r1"])]
    cret = [("ld", ["r5", "r14"]), ("ldm", ["r8", "%FFF4(r5)", "#6"]), ("ld", ["r15", "r5"]), ("pop", ["r14", "@r15"]), ("ret", [])]
    assert sum(M.zyklen(It(*i), t) for i in csv) == 60
    assert sum(M.zyklen(It(*i), t) for i in cret) == 57
    assert M.zyklen(It("call", ["csv"]), t) + 60 + M.zyklen(It("jp", ["cret"]), t) + 57 == 136
