"""Guard for tools/plus/cpa_suite.py: the parallel runner of the CP/A suite loses no module and no test."""
import collections
import sys

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import cpa_suite  # noqa: E402

ALLE = sorted(p.relative_to(PROJECT_ROOT).as_posix() for p in (PROJECT_ROOT / "tests").glob("test_plus_cpa_*.py"))


def _ids(env, pfad):
    import subprocess
    r = subprocess.run(cpa_suite.pytest_cmd("--collect-only", "-q", pfad), cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return [ln for ln in r.stdout.splitlines() if "::" in ln]


def test_voll_enthaelt_alles_genau_einmal():
    env = cpa_suite.environment()
    mods = cpa_suite.modules([], "voll")
    assert sorted(mods.values()) == ALLE
    split = {n: teile for n, (_, teile) in cpa_suite.MODULES.items()}
    assert set(split) <= set(mods), "MODULES names a module that does not exist"
    jobs = cpa_suite.make_jobs(mods, split, env)
    assert len({j[0] for j in jobs}) == len(jobs)
    wahl = collections.defaultdict(list)
    for _, modul, auswahl in jobs:
        wahl[modul] += auswahl
    assert set(wahl) == set(mods)
    for modul, pfad in mods.items():
        if wahl[modul] != [pfad]:       # split: every test of the module in exactly one job
            assert sorted(wahl[modul]) == sorted(_ids(env, pfad)), modul


def test_kurz_ist_voll_ohne_die_genannten():
    voll, kurz = cpa_suite.modules([], "voll"), cpa_suite.modules([], "kurz")
    assert set(cpa_suite.KURZ_OHNE) <= set(voll)
    assert kurz == {n: p for n, p in voll.items() if n not in cpa_suite.KURZ_OHNE}
    assert cpa_suite.KURZ_OHNE == ("k63", "k64")
