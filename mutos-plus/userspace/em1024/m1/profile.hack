# MUTOS-plus, EM1024 supplement hack: . $M1/etc/profile
M1=${M1-/m1}
HACKDIR=${HACKDIR-/mnt}
PATH=$M1/bin:/bin:/usr/bin:/etc:/mnt/bin:.
TERM=console
TERMCAP=$M1/etc/termcap
export M1 HACKDIR PATH TERM TERMCAP
