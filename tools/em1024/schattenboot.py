#!/usr/bin/env python3
"""Boot MUTOS 8000 with the net model of the board as a shadow of the card EM (emulator, doc/design/53, stage N4).

  schattenboot.py [--em em1024+mapper|em256] [--ohne] [--mhz 4|7|8] [--zeit SPEC] [--bis ready|login|shell] [--log FILE]

Boots copies of the built disks to the shell, logs in as root and runs `ls -l /`; the script waits for the texts on the
screen.  Exit 0 if the shadow saw the whole run without a deviation.  Up to an hour on a busy machine, `--ohne` (no
shadow) half a minute.  --zeit SPEC is passed on as --em-schatten=SPEC (net model with delays, e.g.
lang,fenster=2000/200000 or zufall,fenster=2000/200000,neu=500; needs an emulator with stage N6); then every reported violation is a failure too.
With --em em256 the net model is assembled as em256 too (wires in U502/U504, no mapper), so every cycle is compared;
--bestueckung voll keeps the full board beside the card EM256.
--mhz sets the clock of the U8001 (the delays of 7 are those of 7.3728 MHz), and with --zeit the faster parts of that clock too.
--bis stops earlier (a short section).  Exit 77 without the emulator."""
import argparse
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HIER = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HIER.parent)]
import emu  # noqa: E402

PLATTEN = {"boot": "a5120_mutos8000_boot_udos_k5601.hfe", "usr": "a5120_mutos8000_usr_mfm.hfe", "root": "a5120_mutos8000_root_mfm.hfe"}
SKRIPT = r"""gscreen "BOOT MUTOS.PIO" 60000000
g 3000000
keys BOOT\sMUTOS\r
gscreen "change / ready (r)..:" 90000000
g 3000000
eject A
mount B @usr udos_ss77
mount C @root udos_ss77
keys r
gscreen "login:" 120000000
g 5000000
keys root\r
gscreen "# " 120000000
g 5000000
keys ls\s-l\s/\r
gscreen "1986 usr" 120000000
screen
q
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--em", default="em1024+mapper", choices=("em1024+mapper", "em256"))
    ap.add_argument("--ohne", action="store_true", help="without the shadow")
    ap.add_argument("--mhz", choices=("4", "7", "8"), default="4", help="clock of the U8001")
    ap.add_argument("--zeit", help="options of --em-schatten=")
    ap.add_argument("--bestueckung", choices=("voll", "voll4m", "em256"), help="of the net model; default em256 with --em em256")
    ap.add_argument("--bis", choices=("ready", "login", "shell"), default="shell")
    ap.add_argument("--log", type=pathlib.Path)
    a = ap.parse_args()
    if emu.fehlt():
        print("schattenboot.py: emulator missing", file=sys.stderr)
        return emu.SKIP
    with tempfile.TemporaryDirectory(prefix="schattenboot-") as tmp:
        skript = SKRIPT
        if a.bis != "shell":
            marke = 'keys r\n' if a.bis == "ready" else 'keys root\\r\n'
            skript = skript[:skript.index(marke)] + "screen\nq\n"
        for name, bild in PLATTEN.items():
            shutil.copyfile(emu.mutos_disk(bild), os.path.join(tmp, name + ".hfe"))
            skript = skript.replace("@" + name, os.path.join(tmp, name + ".hfe"))
        datei = os.path.join(tmp, "boot.dbg")
        pathlib.Path(datei).write_text(skript)
        befehl = [*emu.tool_cmd("k1520dbg"), "--rw", "--em", a.em, "--laufwerke", "K5601,K5601,K5601,K5601"]
        if a.mhz != "4":
            befehl += ["--em-mhz", a.mhz]
        if not a.ohne:
            art = a.bestueckung or ("em256" if a.em == "em256" else "voll")
            angaben = [x for x in (f"bestueckung={art}" if art != "voll" else None, a.zeit, f"mhz={a.mhz}" if a.zeit and a.mhz != "4" else None) if x]
            befehl.append("--em-schatten=" + ",".join(angaben) if angaben else "--em-schatten")
        r = subprocess.run([*befehl, os.path.join(tmp, "boot.hfe"), "-x", datei], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, errors="replace")
    if a.log:
        a.log.write_text(r.stdout)
    schirm = r.stdout.rsplit("(dbg) screen", 1)[-1]
    lief = {"ready": "ready (r)", "login": "login:", "shell": "1986 usr"}[a.bis] in schirm
    print(f"MUTOS {a.bis}: {'ok' if lief else 'NOT reached'}")
    bericht = re.search(r"Netzschatten: .*(?:\n  .*)*", r.stdout)
    if a.ohne:
        return not lief
    print(bericht[0] if bericht else "no report of the shadow")
    gut = bericht and re.search(r"abweichungen=0 konflikte=0 schwingt=0", bericht[0]) and "abgebrochen" not in bericht[0]
    if a.zeit and bericht:
        gut = gut and " 0 Orte mit Verletzung" in bericht[0]
    return not (lief and gut)


if __name__ == "__main__":
    sys.exit(main())
