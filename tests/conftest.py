"""Shared pytest helpers: repo root, emulator lookup, finished-disk directory."""
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "tools"))
import emu  # noqa: E402
import pfade  # noqa: E402

EMU_ROOT = Path(emu.emulator()) if emu.emulator() else None


def finished_disks_dir():
    """disks/gebaut when it holds disks, else the emulator's disks/a5120_16_MUTOS (reference set)."""
    own = pfade.pfad("disks", "gebaut")
    if own.is_dir() and any(own.glob("*.hfe")):
        return own
    if EMU_ROOT and (EMU_ROOT / "disks" / "a5120_16_MUTOS").is_dir():
        return EMU_ROOT / "disks" / "a5120_16_MUTOS"
    return own


def emu_tool_path(name):
    """Binary of an emulator tool (not built here; dev.sh does that when a script calls it)."""
    return (EMU_ROOT / "build" / name) if EMU_ROOT else Path("/nonexistent") / name


# Plan 66: one pytest process tests ONE system (env MUTOS_SYSTEM, tools/pfade.py; `./mk test` runs both).  Tests that came
# from the mutos-plus branch test plus components (test_plus_*, and the three below); tests that came only from main test
# originals plus does not have.  All other tests run in both systems, as they ran in both worktrees before plan 66.
NUR_PLUS = {"test_as_f3.py", "test_c2_fixes.py", "test_release.py"}
NUR_MUTOS8000 = {"test_mkern.py", "test_userspace_wk_w8b.py", "test_w9d.py"}


def _system_von(name):
    if name.startswith("test_plus_") or name in NUR_PLUS:
        return "plus"
    if name in NUR_MUTOS8000:
        return "mutos8000"
    return None


def pytest_ignore_collect(collection_path, config):
    s = _system_von(collection_path.name)
    return s is not None and s != pfade.system() or None


def pytest_report_header(config):
    return "MUTOS_SYSTEM=%s (tools/pfade.py; ./mk test runs mutos8000 and plus)" % pfade.system()


def pytest_configure(config):
    config.addinivalue_line("markers", "gast: needs the emulator project")


def pytest_collection_modifyitems(config, items):
    """Guest tests are skipped (not failed) without the emulator project."""
    import pytest
    if emu.fehlt():
        skip = pytest.mark.skip(reason="emulator project not found (K1520EMU)")
        for it in items:
            if "gast" in it.keywords:
                it.add_marker(skip)
