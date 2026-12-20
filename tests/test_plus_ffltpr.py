"""Plan 63: stub `ffltpr` in libc.a (doc/plus/fltused.md).
Host (fast): the stub source, the archive writer (stub right behind doprnt.o), a model of the one-pass archive resolution of the MUTOS ld on the shipped libc.a
(without the stub every printf user pulls fltpr/gcvt/ecvt/modf, with it none).
Guest (`gast`): the same program linked against the shipped libc.a and against the archive with the stub: output of the int formats identical, text 1364 B smaller
(1374 B of the real float output minus the 10-B stub), no _ecvt/_gcvt/_modf/sign/decpt in the symbol table; the argument of %f is consumed (the following %d is right) and '?' printed."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "userspace"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
import ffltpr as F   # noqa: E402
import objformat as O  # noqa: E402

SRC = pfade.pfad("userspace", "libc", "ffltpr.s")
FLTPR = pfade.pfad("userspace", "libc", "fltpr.s")
SPARUNG = 1374 - 10      # measured plan 63 (fltpr 320 + ecvt 602 + gcvt 418 + modf 34) minus the 10-B stub


def test_stub_quelle_definiert_pfloat_pscien_pgen_und_verbraucht_8_byte():
    t = SRC.read_text()
    for n in ("pfloat", "pscien", "pgen"):
        assert re.search(r"^G\t%s\tPR$" % n, t, re.M), n
    assert "fltused" not in t.split("ffltpr_ module")[1]
    body = t.split("\npscien:\n")[1]
    assert "inc\tr13,#8" in body and "ldb\t@r10,#%3F" in body and "inc\tr10,#1" in body     # 8 bytes of the double, '?'
    assert t.isascii()


def test_stub_gleiche_namen_wie_fltpr():
    f = FLTPR.read_text()
    for n in ("pfloat", "pscien", "pgen"):
        assert re.search(r"^G\t%s\t(L|PR)$" % n, f, re.M), n


def _mit(namen_syms):
    ms = []
    for n, (d, u) in namen_syms:
        o = O.Objekt()
        o.text = b"\0\0"
        o.rtext = [0]
        o.syms = [O.Symbol(x.encode(), O.N_EXT | O.N_TEXT, 0, 0) for x in d] + [O.Symbol(x.encode(), O.N_EXT | O.N_UNDF, 0, 0) for x in u]
        ms.append(O.Mitglied(n, 5, 1, 2, 0o644, o.schreiben(), b""))
    return O.Archiv(ms)


def test_einfuegen_fltpr_vor_und_stub_hinter_doprnt_sonst_nichts_geaendert():
    ar = _mit([(b"printf.o", (["_printf"], ["__doprnt"])), (b"doprnt.o", (["__doprnt"], ["pfloat"])), (b"fltpr.o", (["pfloat", "fltused"], [])), (b"gcvt.o", (["_gcvt"], []))])
    stub = _mit([(b"x", (["pfloat"], []))]).mitglieder[0].daten
    neu = O.Archiv.lesen(F.stub_einfuegen(ar.schreiben(), stub))
    assert [m.name for m in neu.mitglieder] == [b"printf.o", b"fltpr.o", b"doprnt.o", b"ffltpr.o", b"gcvt.o"]
    st = [m for m in neu.mitglieder if m.name == b"ffltpr.o"][0]
    assert st.daten == stub and (st.datum, st.uid, st.mode) == (5, 1, 0o644)
    assert sorted(m.daten for m in neu.mitglieder if m.name != b"ffltpr.o") == sorted(m.daten for m in ar.mitglieder)


def test_einfuegen_verweigert_doppelt_und_falsche_reihenfolge():
    stub = b"\0" * 4
    ar = _mit([(b"doprnt.o", (["__doprnt"], [])), (b"fltpr.o", (["pfloat"], [])), (b"ffltpr.o", (["pfloat"], []))])
    with pytest.raises(ValueError):
        F.stub_einfuegen(ar.schreiben(), stub)
    with pytest.raises(ValueError):                  # already V7 order: nothing to do
        F.stub_einfuegen(_mit([(b"fltpr.o", (["pfloat"], [])), (b"doprnt.o", (["__doprnt"], []))]).schreiben(), stub)
    with pytest.raises(ValueError):
        F.stub_einfuegen(_mit([(b"x.o", (["a"], []))]).schreiben(), stub)


def ld_modell(archiv, undef):
    """Model of the MUTOS ld for ONE archive without __.SYMDEF (userspace/ld/ld.c, load1arg case 1 / step / load1; measured doc/plus/fltused.md): the members are
    visited once in file order; a member is taken if it defines an external symbol that is undefined at that moment; its own undefined symbols then join the set.
    A taken member that defines an already defined symbol is an error (ld: "Multiply defined")."""
    undef, definiert, geladen = set(undef), set(), []
    for m in O.Archiv.lesen(archiv).mitglieder:
        o = m.objekt()
        d = {s.name for s in o.syms if s.ext and s.basistyp != O.N_UNDF}
        u = {s.name for s in o.syms if s.ext and s.basistyp == O.N_UNDF}
        if d & undef:
            if d & definiert:
                raise ValueError("Multiply defined: %s in %s" % (sorted(d & definiert), m.name))
            geladen.append(m.name.decode())
            definiert |= d
            undef = (undef | u) - definiert
    return geladen


def test_ld_modell_einstufiger_durchlauf():
    ar = _mit([(b"a.o", (["a"], [])), (b"b.o", (["b"], ["a"]))]).schreiben()
    assert ld_modell(ar, [b"b"]) == ["b.o"]          # `a` stays undefined: members before the referrer are not revisited


FLOAT = {"fltpr.o", "gcvt.o", "ecvt.o", "modf.o"}
PRINTF = [b"_printf", b"csv", b"cret"]


@pytest.fixture(scope="module")
def libc():
    import uspace as U
    try:
        U.pruefe()
    except U.Fehlt:
        pytest.skip("emulator or disks missing")
    import tempfile
    d = tempfile.mkdtemp(prefix="ffltpr_")
    return U.libc_archiv(d)


@pytest.fixture(scope="module")
def stub_obj():
    return _mit([(b"x", (["pfloat", "pgen", "pscien"], []))]).mitglieder[0].daten


def test_shipped_libc_hat_kein___SYMDEF_und_fltpr_hinter_doprnt(libc):
    namen = [m.name for m in O.Archiv.lesen(libc).mitglieder]
    assert b"__.SYMDEF" not in namen and b"ffltpr.o" not in namen
    assert namen.index(b"fltpr.o") == namen.index(b"doprnt.o") + 1


def test_ld_modell_printf_zieht_ohne_stub_die_ganze_float_ausgabe(libc):
    assert FLOAT <= set(ld_modell(libc, PRINTF))                   # the measured 1374 B


def test_ld_modell_mit_stub_printf_ohne_float_ausgabe(libc, stub_obj):
    neu = F.stub_einfuegen(libc, stub_obj)
    mit = ld_modell(neu, PRINTF)
    assert "ffltpr.o" in mit and not FLOAT & set(mit)


def test_ld_modell_fltused_laedt_fltpr_und_nicht_den_stub(libc, stub_obj):
    # fltpr.o must define fltused for this (userspace/libc/fltpr.s; the guest test links the real thing); here the archive member is patched in the model
    neu = O.Archiv.lesen(F.stub_einfuegen(libc, stub_obj))
    for m in neu.mitglieder:
        if m.name == b"fltpr.o":
            o = m.objekt()
            o.syms.append(O.Symbol(b"fltused", O.N_EXT | O.N_TEXT, 0, 0))
            m.daten = o.schreiben()
    mit = ld_modell(neu.schreiben(), PRINTF + [b"fltused"])
    assert FLOAT <= set(mit) and "ffltpr.o" not in mit


def test_ld_modell_direkter_ecvt_aufruf_bindet_ecvt_weiter(libc, stub_obj):
    mit = ld_modell(F.stub_einfuegen(libc, stub_obj), [b"_ecvt", b"csv", b"cret"])
    assert "ecvt.o" in mit and "fltpr.o" not in mit


def test_fltpr_quelle_definiert_fltused():
    t = FLTPR.read_text()
    assert re.search(r"^G\tfltused\tL$", t, re.M) and "\nfltused:\n" in t


# ---------------------------------------------------------------- guest (`gast`): real ld, as, cc
ARB = PROJECT_ROOT / "work" / "ffltpr"
C1_NEU = ARB / "c1" / "stage1.bin"            # `ffltpr.py c1` (13 min per stage); the c1 tests skip without it
INT_OUT = b"int 42 str c FF 10 123456|    7|9   |0\n5-x\n100 1000\n"      # same with and without the stub (the original formats; %x is upper case in this libc)


def _nm(erg, n):
    return F.binaer_symbole(erg[n])           # guest `nm` prints nothing here; the table of the unstripped binary is read on the host


def _text(erg, n):
    return F.kopf(erg[n])[0]


@pytest.fixture(scope="module")
def gast_alt():
    """shipped c1: libc.a variants s (shipped) and n (V7 order with stub) only."""
    import uspace as U
    try:
        U.pruefe()
    except U.Fehlt:
        pytest.skip("emulator or disks missing")
    return F.gast_lauf(str(ARB / "lauf_alt"))


@pytest.fixture(scope="module")
def gast_neu():
    import uspace as U
    try:
        U.pruefe()
    except U.Fehlt:
        pytest.skip("emulator or disks missing")
    if not C1_NEU.is_file():
        pytest.skip("%s missing (python3 -I tools/plus/ffltpr.py c1)" % C1_NEU)
    return F.gast_lauf(str(ARB / "lauf_neu"), c1=str(C1_NEU))


@pytest.mark.gast
def test_gast_printf_ohne_float_ist_um_1364_byte_kleiner(gast_alt):
    e = gast_alt
    assert _text(e, "p_int_s") - _text(e, "p_int_n") == SPARUNG
    assert {"_ecvt", "_gcvt", "_modf", "sign", "decpt"} <= _nm(e, "p_int_s")
    assert not {"_ecvt", "_gcvt", "_fcvt", "_modf", "sign", "decpt", "fltused"} & _nm(e, "p_int_n")
    assert "pfloat" in _nm(e, "p_int_n")             # the stub


@pytest.mark.gast
def test_gast_int_formate_unveraendert(gast_alt):
    assert gast_alt["p_int_s.out"] == INT_OUT == gast_alt["p_int_n.out"]


@pytest.mark.gast
def test_gast_stub_verbraucht_double_und_gibt_fragezeichen(gast_alt):
    # real fltpr: no output at all (it executes EPU instructions, the machine has none: the process dies); stub: '?' and the following %d is right
    assert gast_alt["p_stub_n.out"] == b"a1|?|2\n"
    assert gast_alt["p_stub_s.out"] != b"a1|?|2\n"


@pytest.mark.gast
def test_gast_altes_c1_bindet_fuer_gleitkommaausdruck_nur_den_stub(gast_alt):
    # red without the c1 change: the shipped c1 emits no fltused, p_flt gets the stub
    assert b"fltused" not in gast_alt["p_flt.s"]
    assert "_ecvt" not in _nm(gast_alt, "p_flt_n")


@pytest.mark.gast
def test_gast_neues_c1_fltused_nur_bei_gleitkomma(gast_neu):
    e = gast_neu
    assert re.search(rb"^X\s+fltused\s+PR", e["p_flt.s"], re.M)
    assert b"fltused" not in e["p_int.s"] and b"fltused" not in e["p_stub.s"]


@pytest.mark.gast
def test_gast_neues_c1_p_flt_bindet_fltpr_p_int_den_stub(gast_neu):
    e = gast_neu
    assert {"_ecvt", "_gcvt", "_modf", "fltused", "pfloat"} <= _nm(e, "p_flt_n")
    assert e["p_flt_n.out"] == b"1\n"
    assert not {"_ecvt", "_gcvt", "_modf", "fltused"} & _nm(e, "p_int_n")
    assert e["p_int_n.out"] == INT_OUT


@pytest.mark.gast
def test_gast_neues_c1_braucht_die_neue_libc(gast_neu):
    # measured: the shipped libc.a has no fltused, so a float module compiled by the new c1 does not link against it (deploy libc.a before c1)
    assert b"fltused" in gast_neu["p_flt_s.ld.err"]


def test_archiv_nur_fltpr_und_ffltpr_unterscheiden_sich_von_der_basis(libc):
    # B1: everything else (names, order apart from the two, bytes, headers) stays as in the base archive (here: the shipped libc.a; the guest run uses libc_sbrk.a)
    stub = _mit([(b"x", (["pfloat", "pgen", "pscien"], []))]).mitglieder[0].daten
    neu_fltpr = b"NEW-FLTPR!" * 2
    ba = O.Archiv.lesen(libc).mitglieder
    na = O.Archiv.lesen(F.stub_einfuegen(libc, stub, neu_fltpr)).mitglieder
    assert len(na) == len(ba) + 1
    namen = [m.name for m in na]
    i = namen.index(b"doprnt.o")
    assert namen[i - 1] == b"fltpr.o" and namen[i + 1] == b"ffltpr.o"
    rest_n = [m for m in na if m.name not in (b"fltpr.o", b"ffltpr.o")]
    rest_b = [m for m in ba if m.name != b"fltpr.o"]
    assert [(m.name, m.daten, m.datum, m.uid, m.gid, m.mode, m.pad) for m in rest_n] == [(m.name, m.daten, m.datum, m.uid, m.gid, m.mode, m.pad) for m in rest_b]
    assert [m for m in na if m.name == b"fltpr.o"][0].daten == neu_fltpr
