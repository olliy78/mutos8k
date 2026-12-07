#!/usr/bin/env python3
"""W10ap: put the adapted tool chain (xcc + c2x variant) on a COPY of the usr disk, for tools/kernel/gast_lauf.sh with XCC_BIN/C2X_BIN
(same step as the userspace build: uspace.xcc_usr).  Usage: xcc_installieren.py USR.hfe XCC_BIN C2X_BIN"""
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HIER), "userspace"))
import uspace as U  # noqa: E402

if len(sys.argv) != 4:
    sys.exit(__doc__)
U.xcc_usr(sys.argv[1], {"xcc": sys.argv[2], "c2x": sys.argv[3]})
