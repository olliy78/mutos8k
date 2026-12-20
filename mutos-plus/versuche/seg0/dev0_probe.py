#!/usr/bin/env python3
"""Plan 62 seg0 study, part A: what happens on every path into dev0 (fdopen/fdstrategy/fdstart/fdintr, bdevsw[0] and cdevsw[10]).

  dev0_probe.py cpa|udos --kernel FILE --arbeit DIR

Boots the kernel over CP/A (mutoscpa) or the UDOS start (mutos_io), makes the nodes fd0 (b 0 0) and rfd0 (c 10 0) in /tmp (none exists on any shipped disk) and
runs dd (read and write, raw and block), icheck and mkfs on them.  Result files /tmp/* are fetched; the console text (kernel messages such as `tm0: ...`) stays
in the debugger log.  Measurement only, no kernel or tool change.  Exit 77 without emulator."""
import argparse
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(os.path.dirname(HIER)))   # plan 66: mutos-plus/versuche/seg0 -> repo
for p in ("tools/plus", "tools/kernel", "tools"):
    sys.path.insert(0, os.path.join(WURZEL, p))
import gastbau  # noqa: E402

BEFEHLE = [
    "ls -l /dev >/tmp/devls 2>&1",
    "./mknod /tmp/fd0 b 0 0 >/tmp/m1 2>&1",
    "./mknod /tmp/rfd0 c 10 0 >/tmp/m2 2>&1",
    "ls -l /tmp >/tmp/tmpls 2>&1",
    "date >/tmp/t0",
    "(./dd if=/tmp/rfd0 of=/dev/null bs=512 count=1; echo rc=$?) >/tmp/d1 2>&1",
    "date >/tmp/t1",
    "(./dd if=/tmp/fd0 of=/dev/null bs=512 count=1; echo rc=$?) >/tmp/d2 2>&1",
    "date >/tmp/t2",
    "(./dd if=/mnt/t.c of=/tmp/rfd0 bs=512 count=1; echo rc=$?) >/tmp/d3 2>&1",
    "date >/tmp/t3",
    "(./icheck /tmp/rfd0; echo rc=$?) >/tmp/ic 2>&1",
    "date >/tmp/t4",
    "(./mkfs /tmp/fd0 8; echo rc=$?) >/tmp/mk 2>&1",
    "date >/tmp/t5",
    "(./dd if=/dev/rrk0 of=/dev/null bs=512 count=1; echo rc=$?) >/tmp/d4 2>&1",
    "ps >/tmp/ps 2>&1",
    "echo alive >/tmp/alive",
]
RUECK = ["devls", "m1", "m2", "tmpls", "t0", "d1", "t1", "d2", "t2", "d3", "t3", "ic", "t4", "mk", "t5", "d4", "ps", "alive"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("boot", choices=("cpa", "udos"))
    ap.add_argument("--kernel", required=True)
    ap.add_argument("--arbeit", required=True)
    a = ap.parse_args(argv)
    import cpa
    if cpa.fehlt(werkzeug=True):
        print("emulator or tool chain missing")
        return 77
    arbeit = os.path.abspath(a.arbeit)
    os.makedirs(arbeit, exist_ok=True)
    kern = open(a.kernel, "rb").read()
    quellen = {"t.c": "int f(a)\nint a;\n{\n\treturn a + 1;\n}\n"}
    for n in ("dd", "icheck", "mkfs", "mknod", "ps"):
        d = os.path.join(arbeit, "cmdbin")
        os.makedirs(d, exist_ok=True)
        import subprocess
        import gast_as
        sub = "etc/" if n in ("icheck", "mkfs", "mknod") else "bin/"
        subprocess.run([gast_as.disktool(), "get", gast_as.disk(gastbau.CMD_HFE), sub + n, "--to", d], check=True, stdout=subprocess.DEVNULL)
        quellen[n] = open(os.path.join(d, sub + n), "rb").read()
    aus = {}
    ausf = ["dd", "icheck", "mkfs", "mknod", "ps"]
    if a.boot == "cpa":
        import cpa_disk
        import cpa_lauf
        platte = cpa_disk.bootdiskette(arbeit, kernel=kern)
        erg = cpa_lauf.gast_befehle(os.path.join(arbeit, "lauf"), quellen, BEFEHLE, RUECK, boot_hfe=platte, schirm=True, ausfuehrbar=ausf,
                                    frist=6_000_000_000, ausgabe=aus, wanduhr=1500)
    else:
        import gast_as
        import gesamtbau as G
        lade = G.ladediskette(arbeit, kern)
        erg = gast_as.gast_befehle(os.path.join(arbeit, "lauf"), quellen, BEFEHLE, RUECK, boot_hfe=lade, schirm=True, ausfuehrbar=ausf,
                                   frist=6_000_000_000, ausgabe=aus)
    print("wall clock %.0f s, log %s" % (aus.get("dauer", 0), aus.get("log")))
    for n in RUECK:
        v = erg.get(n)
        print("=== %s" % n)
        print("(missing)" if v is None else v.decode("latin-1").rstrip())
    return 0 if erg.get("alive") else 1


if __name__ == "__main__":
    sys.exit(main())
