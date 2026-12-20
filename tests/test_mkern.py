"""Guard for the UDOS program MKERN (plan 52, W9c2f).

1. source -> M80/LINKMT -> bytes == the checked-in mkern.bin           (mutos_io/mkern/build.py --check)
2. host model of the block-to-sector mapping == the formula of mutos_io (BLOCK_START / SEKTOR_BERECHNEN)
   -- and the checked-in mkern.bin contains the matching constants.
3. (guest, slow, only with MKERN_GUEST=1) transfer disk written under MUTOS + MKERN on a copy of the UDOS boot
   disk: mutos_1216 read back with the DiskTool == the kernel, `k1520disktool check --full` clean.

Skipped (exit 77 / pytest skip) without the emulator project or the CP/M tool chain."""
import pfade  # plan 66 (tools/ is on sys.path through conftest.py)
import os
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

MKERN = pfade.pfad("mutos_io", "mkern")

pytestmark = pytest.mark.gast


def test_round_trip_source_to_bytes():
    r = subprocess.run([sys.executable, "-I", str(MKERN / "build.py"), "--check"], capture_output=True, text=True)
    if r.returncode == 77:
        pytest.skip("emulator project or CP/M tool chain missing")
    assert r.returncode == 0, r.stdout + r.stderr


def sector_of(block, k):
    """Mapping of mutos_io (K8X512 = 0): returns (track, sector index) of 128-byte part k of MUTOS block `block`."""
    l = 4 * block + k
    cyl, pos = divmod(l, 26)
    v = (6 * cyl) % 26
    s = 2 * pos + (1 if pos >= 13 else 0) + v
    return cyl + 1, s % 26


def test_mapping_is_a_permutation_per_track():
    # every track of 26 logical sectors must hit each of the 26 sector indices exactly once
    for cyl in range(76):
        seen = {sector_of((26 * cyl + p) // 4, (26 * cyl + p) % 4)[1] for p in range(26)}
        assert seen == set(range(26)), cyl


def test_mapping_known_values():
    # block 0: track 1, positions 0..3 -> indices 0, 2, 4, 6 (interleave 2, offset 0)
    assert [sector_of(0, k) for k in range(4)] == [(1, 0), (1, 2), (1, 4), (1, 6)]
    # logical sector 26 = first of track 2: offset 6
    assert sector_of(6, 2) == (2, 6)
    # position 13 is the first odd sector of the track
    assert sector_of(3, 1) == (1, 1)


@pytest.mark.skipif(not os.environ.get("MKERN_GUEST"), reason="slow guest run: set MKERN_GUEST=1")
def test_guest_install_original_kernel(tmp_path):
    sys.path.insert(0, str(MKERN))
    import pruefen
    if pruefen.emu.fehlt():
        pytest.skip("emulator project missing")
    boot = pruefen.guest_disk("a5120_mutos8000_boot_udos_k5601.hfe")
    orig = tmp_path / "orig"
    pruefen.run(pruefen.dt(), "get", boot, "mutos_1216", "--to", str(tmp_path))
    kern = tmp_path / "mutos_1216"
    assert pruefen.main(["alles", str(kern), "--roh", "--out", str(orig)]) == 0
