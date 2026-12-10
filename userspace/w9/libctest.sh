#!/bin/sh
# plain build (no xcc, libc.a from the disk), original disk vs disk B: same bytes?
cd /home/olliy/projects/mutos8k/.claude/worktrees/w9a
export K1520EMU=/home/olliy/projects/a5120emu
P=$PWD/userspace/w9; mkdir -p $P/lt
for p in ls ed od; do
  ( unset MUTOS_USR_DISK MUTOS_CMD_DISK; timeout -k 30 1200 python3 -I tools/userspace/pipeline.py bau $p ) > $P/lt/$p.orig.log 2>&1
  cp userspace/$p/work/bau/neu.bin $P/lt/$p.orig.bin
  ( export MUTOS_USR_DISK=$P/workB/usr_B.hfe; timeout -k 30 1200 python3 -I tools/userspace/pipeline.py bau $p ) > $P/lt/$p.B.log 2>&1
  cp userspace/$p/work/bau/neu.bin $P/lt/$p.B.bin
  cmp $P/lt/$p.orig.bin $P/lt/$p.B.bin && echo "$p: orig-libc == B-libc ($(stat -c %s $P/lt/$p.B.bin) B)" || echo "$p: DIFFER"
done > $P/lt/result.txt 2>&1
echo finished >> $P/lt/result.txt
