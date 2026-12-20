#!/bin/sh
# usage: prog.sh TAG USRDISK CMDDISK   -- sh/ed/ls with --xcc --libc alt on a w9 disk
cd /home/olliy/projects/mutos8k/.claude/worktrees/w9a || exit 1
export K1520EMU=/home/olliy/projects/a5120emu MUTOS_USR_DISK=$2 MUTOS_CMD_DISK=$3
for p in sh ed ls; do
  v=""; i=neu_x; [ $p = sh ] && v="--variante v7fix" && i=v7fix
  s=$(date +%s)
  timeout -k 30 1200 python3 -I tools/userspace/pipeline.py bau $p --xcc --libc alt $v
  echo "== $1 $p bau rc=$? $(( $(date +%s)-s )) s"
  python3 -I tools/userspace/pipeline.py vergleich $p --ist $i
  echo "== $1 $p vergleich rc=$?"
done
