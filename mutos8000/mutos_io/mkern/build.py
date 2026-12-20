#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""
build.py  -  build of the UDOS program MKERN (W9c2f)
===================================================

Source src/mkern.mac -> mkern.bin (the UDOS file MKERN as it lies on the disk: padded to a multiple of
128 bytes with FFH).  M80 + LINKMT through tools/cpm_bau.py (CPA_TOOLS=<path>), like mutos_io/udos.

  python3 -I mutos_io/mkern/build.py            # builds mkern.bin
  python3 -I mutos_io/mkern/build.py --check    # 0 equal, 1 different, 77 without tool chain
"""
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HIER))), 'tools'))  # plan 66: repo = ../../..
import emu  # noqa: E402  (tools/emu.py)
if emu.fehlt():
    print("UEBERSPRUNGEN: emulator project not found (set K1520EMU).")
    sys.exit(emu.SKIP)
cpm_bau = emu.cpm_bau()

PROGRAMME = [cpm_bau.Programm('mkern', HIER, endung='bin')]

if __name__ == '__main__':
    sys.exit(cpm_bau.hauptprogramm(PROGRAMME, __doc__))
