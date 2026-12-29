"""Host tests of tools/disks/release.py (disk sets as zip; no upload)."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import sys
import zipfile

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "disks"))
import bau_alle  # noqa: E402
import release  # noqa: E402


def test_saetze_nennen_nur_gebaute_oder_originale_disketten():
    """Every disk of a set is built by bau_alle.py (default list or --v7erg) or is an original in disks/original."""
    bekannt = {n for _, n in bau_alle.LADEDISKETTEN + bau_alle.WURZELN} | set(bau_alle.datendisketten()) | set(bau_alle.DISK_SATZ)
    bekannt |= {"a5120_mutos8000_v7erg%s_%s.hfe" % (n, s) for n in "1234567" for s in ("fm", "mfm")}
    for satz, (_, _, teile) in release.SAETZE.items():
        for f, _ in teile:
            if f.startswith("original:"):
                assert (pfade.pfad("disks", "original") / f[9:]).is_file(), (satz, f)
            else:
                assert f in bekannt, (satz, f)


def test_jede_gebaute_diskette_steckt_in_einem_satz():
    gebaut = {n for _, n in bau_alle.LADEDISKETTEN + bau_alle.WURZELN} | set(bau_alle.datendisketten()) | set(bau_alle.DISK_SATZ)
    in_saetzen = {f for _, _, t in release.SAETZE.values() for f, _ in t}
    assert gebaut - in_saetzen == set()


def test_packen_und_hochladen_verweigert_ungeprueften_satz(tmp_path, capsys):
    quelle = tmp_path / "gebaut"
    quelle.mkdir()
    for f, _ in release.SAETZE["mf3200"][2]:
        (quelle / f).write_bytes(b"\0" * 1000 + f.encode())
    ziel = tmp_path / "rel"
    (zp,) = release.packen(["mf3200"], str(quelle), str(ziel), "Gepackt zum Test.")
    with zipfile.ZipFile(zp) as z:
        namen = set(z.namelist())
        summen = z.read("SHA256SUMS").decode()
    assert {"LIESMICH.txt", "SHA256SUMS"} <= namen and len(namen) == 2 + len(release.SAETZE["mf3200"][2]) + len(release.gpl_quellen(release.SAETZE["mf3200"][2]))
    assert summen.count("\n") == len(release.SAETZE["mf3200"][2])
    try:
        release.hochladen("t", str(ziel), wirklich=False)
        raise AssertionError("must refuse a set without build commit")
    except SystemExit as e:
        assert "refusing" in str(e)


def test_gpl_quellen_gehen_mit_v7erg4():
    """GPL 2 section 3: a set with bin/gkermit carries its complete source and licence; a set without v7erg4 does not."""
    for satz, (_, _, teile) in release.SAETZE.items():
        namen = {n for n, _ in release.gpl_quellen(teile)}
        if any("v7erg4" in f for f, _ in teile):
            assert {"quellen/gkermit/" + n for n in ("COPYING", "HERKUNFT", "erg.json", "gkermit.c", "gkermit.h", "gcmdline.c", "gunixio.c",
                                                     "gproto.c", "gproto.w", "gwart.c")} <= namen, satz
            assert not any("/fertig/" in n for n in namen)
        else:
            assert not namen, satz
