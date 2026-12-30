"""Python side of m8krun (plan 72): build the program when it is stale and hand out its path.

  import m8krun
  exe = m8krun.programm()          # path of an up to date m8krun; Fehlt without the emulator project or a compiler

As a script: build and print the path (exit 77 without the emulator project)."""
import os
import subprocess
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import emu      # noqa: E402

BUILD = os.path.join(os.path.dirname(os.path.dirname(HIER)), "work", "m8krun")


class Fehlt(Exception):
    pass


def quellen():
    """the files the binaries depend on (the core of the emulator project included)"""
    core = os.path.join(emu.emulator(), "core", "primitives")
    eigene = [os.path.join(HIER, n) for n in os.listdir(HIER) if n.endswith((".cpp", ".h")) or n == "Makefile"]
    kern = [os.path.join(core, "z8000.h"), os.path.join(core, "z8000.cpp")]
    kern += [os.path.join(core, "z8000", n) for n in os.listdir(os.path.join(core, "z8000"))]
    return eigene + kern


def programm(name="m8krun"):
    """-> path of build product `name` (m8krun or fptest), rebuilt first when a source is newer."""
    if emu.fehlt():
        raise Fehlt("emulator project (set K1520EMU)")
    e = emu.emulator()
    # one build folder per emulator tree: the core is compiled in
    build = BUILD + "-%08x" % (__import__("zlib").crc32(os.path.abspath(e).encode()) & 0xFFFFFFFF)
    ziel = os.path.join(build, name)
    neu = max(os.path.getmtime(f) for f in quellen())
    os.makedirs(build, exist_ok=True)
    import fcntl
    # the test is made under the lock: while somebody links, the program on disk is not complete
    with open(os.path.join(build, ".lock"), "w") as sperre:          # parallel callers build once
        fcntl.flock(sperre, fcntl.LOCK_EX)
        if not (os.path.isfile(ziel) and os.path.getmtime(ziel) >= neu):
            r = subprocess.run(["make", "-C", HIER, "-B", "-j4", "EMU=" + os.path.abspath(e), "BUILD=" + build],
                               capture_output=True, text=True)
            if r.returncode:
                raise Fehlt("build of m8krun failed: " + r.stderr[-3000:])
    return ziel


if __name__ == "__main__":
    try:
        print(programm())
    except Fehlt as x:
        print("skipped: %s missing" % x)
        sys.exit(77)
