#!/usr/bin/env python3
"""Start the emulator from a startable hard disk image alone (plan 51 P6): A5120 with EM256, lade ROM UL4, GIDE at D0H with
the image, four empty K5601 drives.

  python3 -I tools/plus/start_platte.py [BILD.img.gz] [--em em256|em1024+mapper] [--config FILE]

--em em1024+mapper (plan 61): the machine has the EM1024 with mapper; select MUTOS1M.SYS once with M8KCFG.  This machine has
its own default configuration file, <BILD>.em1024.yaml.

The image is built by tools/disks/bau_wurzel_platte.py --startfaehig.  The emulator WRITES INTO IT: it is the hard disk of the
machine (end a session with `sync`).  The settings are written to FILE (default <BILD>.yaml) and passed to the emulator with
--config, so the user's own emulator configuration is not touched; FILE is kept when it exists.  Exit 77 without emulator.
"""
import argparse
import json
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import emu  # noqa: E402  (tools/emu.py)

WURZEL = os.path.dirname(os.path.dirname(HIER))
BILD = os.path.join(WURZEL, "mutos-plus", "disks", "gebaut", "cpa", "wurzel_start.img.gz")


def konfiguration(bild, em="em256"):
    """The emulator configuration (JSON is YAML).  em: the memory board."""
    return {"version": 1,
            "general": {"model": "a5120", "laderom": "ul4", "erweiterungsmodul": em,
                        "gide": {"enabled": True, "basis": "D0", "image": os.path.abspath(bild), "rtc": True}},
            "drive_types": ["K5601"] * 4,
            "disks": []}


def konfig_datei(bild, em="em256"):
    """Default name of the configuration file: one per board, an existing file is never changed."""
    return bild + (".yaml" if em == "em256" else ".em1024.yaml")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("bild", nargs="?", default=BILD)
    ap.add_argument("--config", help="emulator configuration file (default: <image>.yaml, for the EM1024 <image>.em1024.yaml)")
    ap.add_argument("--em", choices=("em256", "em1024+mapper"), default="em256", help="memory board (default em256)")
    a = ap.parse_args(argv)
    start = os.path.join(emu.repo(), "run_a5120emu.sh")
    if not os.path.isfile(start):
        print("SKIP: emulator project not found (set K1520EMU)")
        return 77
    if not os.path.isfile(a.bild):
        print("%s does not exist (tools/disks/bau_wurzel_platte.py --startfaehig)" % a.bild)
        return 1
    datei = os.path.abspath(a.config or konfig_datei(a.bild, a.em))
    if not os.path.exists(datei):
        with open(datei, "w") as f:
            json.dump(konfiguration(a.bild, a.em), f, indent=1)
    os.execv(start, [start, "--config", datei])


if __name__ == "__main__":
    sys.exit(main())
