"""Waechter fuer den Selbstbau des Branches `mutos-plus` (Plan 47 P3.3, `doc/plus/gastbau.md`).

Schnell (immer): `kernel/plus` und die beiden Makefiles passen zusammen, keine `dn*.s` mehr, die festen Adressen aus P2.3 sind Verweise,
alles ASCII, die V-Funde in `doc/plus/feste_adressen.md` sind als erledigt markiert, `bewerten` erkennt gute und schlechte Ausgaben.
Lang (nur mit K1520_PLUS=1; Gast im Emulator, je Weg ~1 Stunde, im Hintergrund starten): Fixpunkt des Selbstbaus, `gastbau.py fixpunkt`,
auf der Festplatte (Vorgabe, Plan 67) und mit --diskette:
    K1520_PLUS=1 python3 -m pytest -q tests/test_plus_selbstbau.py -k lang
"""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import re
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

PLUS = pfade.pfad("kernel", "plus")
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "kernel"))
sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import gesamtbau as G   # noqa: E402


def _makefiles():
    return {n: (PLUS / n).read_text() for n in ("mk1", "mk2", "Makefile")}


def test_makefile_nennt_nur_vorhandene_quellen():
    suche = [PLUS, pfade.pfad("kernel", "c"), pfade.pfad("kernel", "conf"), pfade.pfad("kernel", "h")]
    for n, t in _makefiles().items():
        for m in set(re.findall(r"\$\(SRC\)/([\w.]+)", t)):
            assert any((d / m).exists() for d in suche), "%s: $(SRC)/%s fehlt" % (n, m)


def test_jede_c_datei_des_baus_steht_im_makefile():
    mk = _makefiles()
    # mk1 (objs1) und mk2 (objs2) bauen die ersten Teile, das Makefile die uebrigen und bindet alle (Plan 51 P5: drei Quelldisketten)
    vor = [re.search(r"^objs%d: (.*)$" % i, mk["mk%d" % i], re.M).group(1).split() for i in (1, 2)]
    objs = re.search(r"^OBJS = (.*)$", mk["Makefile"], re.M).group(1).split()
    for c in G.NAT_CDATEIEN:
        assert c + ".o" in objs, c + ".o wird nicht gelinkt"
        regeln = sum(bool(c + ".o" in o and re.search(r"^%s\.o:" % re.escape(c), mk["mk%d" % i], re.M)) for i, o in enumerate(vor, 1))
        regeln += bool(re.search(r"^%s\.o:" % re.escape(c), mk["Makefile"], re.M))
        assert regeln == 1, "%s.o: %d Regeln in mk1, mk2 und Makefile zusammen" % (c, regeln)
    # jedes Objekt der Linkliste hat genau eine Quelle
    for o in objs:
        assert o[:-2] in G.NAT_CDATEIEN or (PLUS / (o[:-2] + ".s")).exists() or (PLUS / (o[:-2] + ".c")).exists(), o


def test_kernel_plus_hat_alle_dateien_des_makefiles_und_keine_dn_mehr():
    for n in ("low.s", "shim.s", "abs.s", "bss.s", "daten.c", "mk1", "mk2", "Makefile"):
        assert (PLUS / n).exists(), n
    assert not list(PLUS.glob("dn*.s"))
    assert not (PLUS / "abs.o").exists()
    for n in os.listdir(PLUS):
        assert not re.match(r"dn\d\.s$", n), n


def test_feste_adressen_sind_verweise():
    assert not re.search(r"WV\s+%888A", (PLUS / "low.s").read_text())
    assert "WV _cf_x88a" in (PLUS / "low.s").read_text()
    conf = (pfade.pfad("kernel", "conf", "conf.c")).read_text()
    code = re.sub(r"/\*.*?\*/", "", conf, flags=re.S)       # the comment may name the old value
    assert "0x8A8C" not in code and "(struct proc *)&max_proc" in code


def test_low_s_keine_codeadressen_als_zahlen():
    """Plan 54c K9.3: the identification string (24 B at 023EH) moves everything behind it in low.s.  Code addresses must therefore be
    labels, not numbers: a number in an immediate or in the data area of low.s between 0240H and 8FFFH (except the FCW constants
    4000H / 8800H) would point to the wrong place (measured: fault recovery of fubyte/subyte/copyin, ldps return, NMI vector)."""
    low = re.sub(r"![^!]*!", "", (PLUS / "low.s").read_text())
    kopf, _, rest = low.partition("\nLid:\n")
    code = rest.split("L023E:", 1)[1]
    daten = code.split("L875A:", 1)[1]
    # instructions: every number; the WV lines in the code part are undecoded opcodes (not addresses), only the data area counts
    pruef = [z for z in code.split("L875A:", 1)[0].splitlines() if not z.strip().startswith("WV")] + daten.splitlines()
    for n, zeile in enumerate(pruef, 1):
        for m in re.finditer(r"%([0-9A-F]{4})\b", zeile):
            v = int(m.group(1), 16)
            if 0x0240 <= v < 0x9000 and v not in (0x4000, 0x8800) and not zeile.strip().startswith("WV %0000;WV %1000"):
                raise AssertionError("low.s (after the string): number %04XH looks like a code address: %s" % (v, zeile.strip()))
    assert "ld\tr1,#L0462" in code and "ld\tr0,#L03F2" in code and "WV %C000;WV L03F6" in code


def test_kernel_plus_ist_ascii():
    for p in sorted(PLUS.iterdir()):
        if p.is_file() and p.name != "README.md":       # README.md is documentation (German, with section signs)
            p.read_bytes().decode("ascii")


def test_v_funde_sind_erledigt():
    t = (pfade.pfad("doc", "plus", "feste_adressen.md")).read_text()
    abschnitt = re.search(r"## 1\. V-Funde(.*?)(?=\n## )", t, re.S).group(1)
    zeilen = [z for z in abschnitt.splitlines() if re.match(r"\|[^|]*\|[^|]*\| V \|", z)]
    assert zeilen, "keine V-Zeilen gefunden"
    zahl = {"zwei": 2, "drei": 3, "vier": 4, "fuenf": 5}
    m = re.search(r"Alle (\w+) erledigt", abschnitt)
    assert m and zahl.get(m.group(1)) == len(zeilen), "V-Zeilen nicht als erledigt markiert"


def test_k61_bauweg_und_cfree():
    """Plan 54a K6.1: rk.o is built with -DPLUSCFG and depends on m8kc.h; cfree lives in the free range behind the mailbox."""
    import gastbau
    regel = re.search(r"^rk\.o: (.*)\n\t(.*)$", _makefiles()["mk2"], re.M)
    assert "$(SRC)/m8kc.h" in regel.group(1) and "-DPLUSCFG" in regel.group(2)
    assert "_cfree\t" not in (PLUS / "bss.s").read_text()
    ureg = (pfade.pfad("kernel", "c", "ureg.c")).read_text()
    von, bis = gastbau.cfree_lage((PLUS / "abs.s").read_text(), ureg)
    assert von % 16 == 0 and gastbau.FREI_VON <= von < bis <= gastbau.FREI_BIS
    with pytest.raises(gastbau.Fehler):
        gastbau.cfree_lage("$ABS %EB00\nG\n_cfree\tL\n", ureg)


def test_k62c_bauweg_binval():
    """Plan 54a K6.2c: bio.o (binval) and sys3.o (smount calls it) are both built with -DPLUSCFG."""
    mk = _makefiles()
    for n, o in (("mk1", "bio"), ("mk1", "sys3")):
        assert "-DPLUSCFG" in re.search(r"^%s\.o: .*\n\t(.*)$" % o, mk[n], re.M).group(1), o


def test_54d_wakeup_neu_von_vorn():
    """Plan 54d: slp.o is built with -DPLUSCFG, and wakeup() scans the chain again from the head after setrun() (which may
    call wakeup(&runout) on the same chain and unlink q); without the switch the original 'p = sp' stays."""
    assert "-DPLUSCFG" in re.search(r"^slp\.o: .*\n\t(.*)$", _makefiles()["Makefile"], re.M).group(1)
    slp = (pfade.pfad("kernel", "c", "slp.c")).read_text()
    teil = slp[slp.index("\nwakeup(chan)"):slp.index("\nsetrq(p)")]
    assert re.search(r"setrun\(p\);\n#ifdef PLUSCFG\n(?:.*\n)*?\t\t\tp = slpque\[i\];\n\t\t\tq = NULL;\n#else\n\t\t\tp = sp;\n#endif\n",
                     teil), teil


def test_bewerten_trennt_gut_und_schlecht():
    import gastbau
    gut = {"b1": ".profile\nbin\n", "b2": "getty\ninit\n", "b3": "int f(a)\n\treturn a + 1;\n", "b4": "",
           "b5": "-rw-rw-r-- 1 root 164 Oct 26 13:05 t.o\n", "b6": "Mon Oct 26 13:06:14 GMT 2026\n",
           "b7": "return a + 1;\n-rw-rw-r-- 1 root 35 Oct 26 13:06 /tmp/e1\n", "b8": "summe = 5050\nsumme = 5050\n",
           "b9": "-rw-rw-r-- 1 root 1600 Oct 26 13:12 prf.o\n", "b10": "x\n  -> 2 slp -sh\n  -> 49 RUN ps\n",
           "b11": "crw-rw-r-- 1 root 5, 0 Jan 9 1986 /dev/lp\n"}
    for n, t in gut.items():
        assert gastbau.bewerten(n, t) == [], n
    assert gastbau.bewerten("b8", "summe = 5050\n")
    assert gastbau.bewerten("b9", "prf.o 1599\n")
    assert gastbau.bewerten("b10", "tty owner\n")
    assert gastbau.bewerten("b1", "ls: not found\n")
    assert gastbau.bewerten("b6", "")
    assert gastbau.bewerten("pp", None)


@pytest.mark.gast
@pytest.mark.skipif(os.environ.get("K1520_PLUS") != "1", reason="langer Gastlauf (K1520_PLUS=1)")
@pytest.mark.parametrize("weg", [[], ["--diskette"]], ids=["platte", "diskette"])
def test_lang_fixpunkt_des_selbstbaus(tmp_path, weg):
    r = subprocess.run([sys.executable, "-I", str(PROJECT_ROOT / "tools" / "plus" / "gastbau.py"), "fixpunkt", "--arbeit", str(tmp_path)] + weg,
                       cwd=str(PROJECT_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("latin-1")
    if r.returncode == 77:
        pytest.skip("Emulator fehlt")
    assert r.returncode == 0, out[-4000:]
    assert "FIXPUNKT: ja" in out, out[-4000:]
    assert "bewerten: no failure" in out


def test_quelldisketten_haben_platzreserve(tmp_path, monkeypatch):
    """plan 62 O8: each guest source disk (gastbau.quellen) must keep a reserve.  Measured on the 26x128 MFM disk (k1520disktool put):
    disk 2 with 45 files and 460 data blocks of 512 bytes was still written, with 461 (slp.c +183 B for KREGV_F8) "no space left"
    (work/f8fix/none.log).  Limit 450 blocks = 10 blocks (5 KB) of growth; for every spoiled-kernel variant too (they change only make lines)."""
    import gastbau
    blocks = lambda d: sum((len(v if isinstance(v, bytes) else v.encode("latin-1")) + 511) // 512 for v in d.values())
    try:
        gastbau.gast_as.disktool()
        programme = gastbau.make_programm()             # the same for every variant: built/checked once
    except (gastbau.Fehler, OSError, RuntimeError) as e:  # no emulator / disktool
        pytest.skip("gastbau.make_programm: %s" % e)
    monkeypatch.setattr(gastbau, "make_programm", lambda: programme)
    alt = gastbau.VARIANTE
    try:
        for var in sorted(gastbau.VARIANTEN):           # contains "none"; any error of quellen() is a failure, not a skip
            gastbau.VARIANTE = var
            disks, _ = gastbau.quellen(str(tmp_path / var))
            for i, d in enumerate(disks, 1):
                assert blocks(d) <= 450, "variant %s: disk %d needs %d blocks (limit 450, measured overflow at 461)" % (var, i, blocks(d))
    finally:
        gastbau.VARIANTE = alt


HEISS = {"clock", "trap", "bio", "slp", "tty", "tty2"}       # plan 62 O8 rule: interrupt or per-character path, without A4 (shared jp cret, +6 cycles per return)


def _profilfehler(mk_texte, heiss=HEISS):
    """plan 62 O8 rule (owner 2026-12-18): every C module of the kernel build is compiled with `xcc -XQRCLNU -O`, the modules of the interrupt
    or per-character path with `xcc -XQRLNU -O`.  -> list of offences (empty = rule kept)."""
    fehler = []
    for t in mk_texte:
        for zeile in t.splitlines():
            m = re.match(r"^\t(\S+)(?: (-X\w+))? .*\$\(SRC\)/(\w+)\.c$", zeile)
            if not m:
                continue
            cc, x, mod = m.groups()
            soll = "-XQRLNU" if mod in heiss else "-XQRCLNU"
            if cc != "xcc" or x != soll:
                fehler.append("%s: %s %s (expected xcc %s)" % (mod, cc, x, soll))
    return fehler


def test_kernelmodule_folgen_der_profilregel():
    mk = _makefiles()
    assert _profilfehler(mk.values()) == []
    alle = set(re.findall(r"\$\(SRC\)/(\w+)\.c$", mk["mk1"] + "\n" + mk["mk2"] + "\n" + mk["Makefile"], re.M))
    assert HEISS <= alle and len(alle) >= 30          # the hot modules exist; the rule covers the whole kernel
    # the guard turns red for a new module built with plain cc, for a hot module with A4 and for a normal module without it
    assert _profilfehler(["\tcc -O -I$(SRC) -c $(SRC)/neu.c"]) and _profilfehler(["\txcc -XQRCLNU -O -c $(SRC)/clock.c"]) \
        and _profilfehler(["\txcc -XQRLNU -O -c $(SRC)/iget.c"])


def test_diskettenweg_em1024_macht_platz(monkeypatch):
    """plan 68 M3b: drive A holds objects, lk and the kernel file of the EM1024 only without the objects; the EM256 way is unchanged"""
    import gastbau
    monkeypatch.setattr(gastbau, "ZIEL", "em256")
    alt = gastbau.bau_befehle()
    monkeypatch.setattr(gastbau, "ZIEL", "em1024")
    neu = gastbau.bau_befehle()
    assert len(neu) == len(alt) and [i for i in range(len(alt)) if alt[i] != neu[i]] == [len(alt) - 2]
    s = gastbau.binde_skript((PLUS / "Makefile").read_text())       # since plan 71 the steps are in a script on the third disk
    assert "sh /mnt/binde" in neu[-2]
    assert s.index("\nld -s -o lk ") < s.index("do cat /dev/null >$i; done") < s.index("/mnt/dd if=lk") and "of=mutos_1216" in s


def test_diskettenbau_bindeskript(monkeypatch):
    """plan 71: floppy build of the EM1024 kernel: all objects in the order of the Makefile, the big ones from the root disk"""
    import gastbau
    monkeypatch.setattr(gastbau, "ZIEL", "em1024")
    mk = pfade.pfad("kernel", "plus", "Makefile").read_text()
    objs = re.search(r"(?m)^OBJS = (.*)$", mk).group(1).split()
    s = gastbau.binde_skript(mk)
    ld = re.search(r"(?m)^ld -s -o lk (.*) \|\| exit 1$", s).group(1).split()
    assert [x.lstrip("/") for x in ld] == objs and [x[1:] for x in ld if x[0] == "/"] == list(gastbau.BINDE_AUF_ROOT)
    assert "of=mutos_1216" in s.split("\n")[-2] and s.isascii()
    assert "(sh /mnt/binde) >/tmp/make3.log 2>&1" in gastbau.bau_befehle()
    monkeypatch.setattr(gastbau, "ZIEL", "em256")
    assert not any("binde" in b for b in gastbau.bau_befehle())


def test_abgeschnittenes_lk_wird_erkannt(monkeypatch):
    """a full disk while linking gave a cut lk and kernel file, and the build said ok (2026-12-30)"""
    import gastbau
    lk = b"\xe8\x07" + bytes(14) + bytes(1000)
    monkeypatch.setattr(gastbau, "lk_pruefen", lambda *a: (900, 200, 0, (0xE860, 0xEB70), 0x500))
    erg = {"lk": lk, "mutos_1216": bytes(1024), "_bss_s": b"", "_abs_s": pfade.pfad("kernel", "plus", "abs.s").read_text(), "_ureg_c": ""}
    assert gastbau.pruefen(erg)[0].startswith("lk is cut: 1016 bytes, the header says 1116")
