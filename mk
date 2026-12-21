#!/bin/bash
# Entry point for the usual jobs of this repo.  Usage: ./mk <test|gast-test|disketten|kernel|mutos_io|help>
cd "$(dirname "$0")"
# interpreter with pytest: $PYTHON, else python3, else the emulator project's venv
PY=${PYTHON:-python3}
if ! $PY -c 'import pytest' 2>/dev/null; then
  alt=${K1520EMU:-../a5120emu}/venv/bin/python3
  [ -x "$alt" ] && PY=$alt
fi
cmd=${1:-help}; shift || true
case "$cmd" in
  # plan 66: one pytest process per system (MUTOS_SYSTEM, tools/pfade.py); both must pass
  test)       MUTOS_SYSTEM=mutos8000 $PY -m pytest -m "not gast" "$@"; r1=$?
              MUTOS_SYSTEM=plus $PY -m pytest -m "not gast" "$@"; r2=$?
              echo "mk test: mutos8000 exit $r1, plus exit $r2"; [ $r1 = 0 ] && [ $r2 = 0 ] ;;
  gast-test)  MUTOS_SYSTEM=${MUTOS_SYSTEM:-mutos8000} exec $PY -m pytest -m gast "$@" ;;
  disketten)  exec python3 -I tools/disks/bau_alle.py --ueberschreiben "$@" ;;
  kernel)     # guest-only build (W9c2e, doc/from_scratch/05_6_phase6_kernel.md): xcc, c2xk, kernel in two boots, byte compare, boot test.
              # (The older `gesamtbau.py --natuerlich` no longer fits: the commented sources (277 KB) exceed its 250-KB source disk.)
              exec env MUTOS_SYSTEM=mutos8000 python3 -I tools/userspace/w9c.py alles --nur kernel --boot --work out/kernel "$@" ;;
  mutos_io)   exec python3 -I mutos8000/mutos_io/build.py --check "$@" ;;
  help|*)     cat <<'EOT'
./mk test        fast guards (pytest -m "not gast") for mutos8000 and for plus; skips what needs the emulator/M80
./mk gast-test   guest tests of MUTOS_SYSTEM (default mutos8000; need the emulator project, minutes; run in the background)
./mk disketten   build all MUTOS 8000 disks into mutos8000/disks/gebaut (tools/disks/bau_alle.py)
./mk kernel      build the MUTOS 8000 kernel in the guest from mutos8000/kernel, compare with mutos_1216, boot it (w9c.py; ~1 h)
./mk mutos_io    round-trip check of the U880 driver (mutos8000/mutos_io/build.py --check)
Emulator project: env K1520EMU, default ../a5120emu.
EOT
  ;;
esac
