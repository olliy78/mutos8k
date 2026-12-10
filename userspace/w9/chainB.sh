#!/bin/sh
cd /home/olliy/projects/mutos8k/.claude/worktrees/w9a
P=$PWD/userspace/w9
export K1520EMU=/home/olliy/projects/a5120emu
( export MUTOS_USR_DISK=$P/workB/usr_B.hfe MUTOS_CMD_DISK=$P/workB/cmd_A.hfe
  date +%s; timeout -k 30 3000 python3 -I tools/kernel/gesamtbau.py --arbeit $P/k_B --uebersetzen --xcc --stufe 1 --boot; date +%s ) > $P/k_B.log 2>&1
sh $P/prog.sh B $P/workB/usr_B.hfe $P/workB/cmd_A.hfe > $P/prog_B.log 2>&1
echo finished >> $P/prog_B.log
