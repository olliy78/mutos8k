"""Plan 72 H2: the one place where guest tests build a kernel.  `gastbau.py bauen --host` (m8krun, about 30 s, finished
kernels are kept in work/kernelablage); MUTOS_GASTBAU=1 builds in the guest as before.  A process of its own per build."""
import os
import shutil
import subprocess
import sys

import pytest

from conftest import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "tools" / "plus"))
import gastbau  # noqa: E402


def bau_umgebung():
    """environment of a gastbau.py run: without the usr disk of plus_c2 (the hard disk build takes its compiler from the
    checked-in builds and refuses MUTOS_USR_DISK)"""
    env = dict(os.environ)
    if env.get("MUTOS_USR_C2"):
        del env["MUTOS_USR_C2"], env["MUTOS_USR_DISK"]
    return env


def kernbau(d, ziel="em256", var=None):
    """Build the kernel `ziel`, variant `var`, in the folder `d` -> str(d) with mutos_1216 and lk.  Skips without emulator."""
    befehl = [sys.executable, "-I", str(PROJECT_ROOT / "tools" / "plus" / "gastbau.py"), "bauen", "--arbeit", str(d),
              "--ziel", ziel] + (["--var", var] if var else []) + gastbau.weg_argumente()
    r = subprocess.run(befehl, capture_output=True, text=True, timeout=3600, env=bau_umgebung(), cwd=str(PROJECT_ROOT))
    if r.returncode == 77:
        pytest.skip(r.stdout[-300:])
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]
    shutil.rmtree(os.path.join(str(d), "platte"), ignore_errors=True)
    return str(d)


def uebersetzen(arbeit, dateien, befehle, rueck, frist=None):
    """Build test programs with the tools of the guest, where the test does not test the compiler in the guest: under m8krun,
    with MUTOS_GASTBAU=1 on the hard disk in the emulator (hdrun.lauf, same arguments) -> {name: bytes|None}."""
    if not gastbau.weg_argumente():
        import hdrun
        erg = hdrun.lauf(str(arbeit), dateien, befehle, rueck, **({"frist": frist} if frist else {}))
        os.remove(os.path.join(str(arbeit), "platte.img.gz"))
        return erg
    import hostbau
    return hostbau.programme(str(arbeit), dateien, befehle, rueck)
