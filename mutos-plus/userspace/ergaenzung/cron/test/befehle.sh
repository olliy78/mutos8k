chmod 777 /tmp
cat crontab >/usr/lib/crontab
date 8703061200 >/dev/null
cron
sleep 130
cat <<'M'
--- every minute
M
n=`sed -n '$=' /tmp/c1`
case $n in
[23]) echo ok;;
*) echo count $n;;
esac
cat <<'M'
--- range 0-30
M
n=`sed -n '$=' /tmp/c2`
case $n in
[23]) echo ok;;
*) echo count $n;;
esac
cat <<'M'
--- list 0,1,2 in March on Fridays
M
n=`sed -n '$=' /tmp/c3`
case $n in
[23]) echo ok;;
*) echo count $n;;
esac
cat <<'M'
--- month, time, weekday that do not match
M
cat /tmp/c4 /tmp/c5 /tmp/c6 2>/dev/null
cat <<'M'
--- percent starts a new line: two commands, once
M
cat /tmp/c7
