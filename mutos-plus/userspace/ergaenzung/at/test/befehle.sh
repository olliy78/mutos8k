mkdir /usr/spool
mkdir /usr/spool/at
date 8703061200 >/dev/null
cat <<'M'
--- later today
M
rm -f /usr/spool/at/8*
at 1400 cmds
echo rc=$?
ls /usr/spool/at | sed -n 's/\.[0-9][0-9]$/.NN/p'
cat <<'M'
--- time passed: tomorrow
M
rm -f /usr/spool/at/8*
at 8 cmds
echo rc=$?
ls /usr/spool/at | sed -n 's/\.[0-9][0-9]$/.NN/p'
cat <<'M'
--- month and day
M
rm -f /usr/spool/at/8*
at 0900 mar 10 cmds
echo rc=$?
ls /usr/spool/at | sed -n 's/\.[0-9][0-9]$/.NN/p'
cat <<'M'
--- weekday
M
rm -f /usr/spool/at/8*
at 0900 mon cmds
echo rc=$?
ls /usr/spool/at | sed -n 's/\.[0-9][0-9]$/.NN/p'
cat <<'M'
--- today's weekday means next week
M
rm -f /usr/spool/at/8*
at 3PM fri cmds
echo rc=$?
ls /usr/spool/at | sed -n 's/\.[0-9][0-9]$/.NN/p'
cat <<'M'
--- week
M
rm -f /usr/spool/at/8*
at 1:30 sunday week cmds
echo rc=$?
ls /usr/spool/at | sed -n 's/\.[0-9][0-9]$/.NN/p'
cat <<'M'
--- noon, a month earlier in the year
M
rm -f /usr/spool/at/8*
at n jan 1 cmds
echo rc=$?
ls /usr/spool/at | sed -n 's/\.[0-9][0-9]$/.NN/p'
cat <<'M'
--- midnight, weekday
M
rm -f /usr/spool/at/8*
at m sat cmds
echo rc=$?
ls /usr/spool/at | sed -n 's/\.[0-9][0-9]$/.NN/p'
cat <<'M'
--- the file holds cd, the environment and the commands
M
sed -n 1p /usr/spool/at/8*
sed -n '/^echo/p' /usr/spool/at/8*
sed -n '/^PATH=/p' /usr/spool/at/8*
cat <<'M'
--- commands from the standard input
M
rm -f /usr/spool/at/8*
at 1300 <cmds
sed -n '/^echo/p' /usr/spool/at/8*
rm -f /usr/spool/at/8*
cat <<'M'
--- error: time out of range
M
at 2500 cmds
echo rc=$?
cat <<'M'
--- error: minute out of range
M
at 1299 cmds
echo rc=$?
cat <<'M'
--- error: bad format
M
at 12x cmds
echo rc=$?
cat <<'M'
--- error: ambiguous month
M
at 9 ma 1
echo rc=$?
cat <<'M'
--- error: no input file
M
at 9 smarch
echo rc=$?
cat <<'M'
--- error: no argument
M
at 
echo rc=$?
cat <<'M'
--- nothing was queued
M
ls /usr/spool/at | sed -n '/^[0-9]/p'
