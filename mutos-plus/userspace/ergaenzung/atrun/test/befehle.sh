mkdir /usr/spool
mkdir /usr/spool/at
mkdir /usr/spool/at/past
chmod 777 /usr/spool/at/past
cp /v7/bin/mv /bin/mv
cat /etc/passwd >pw
echo 'bob::5:1::/tmp:' >>pw
cat pw >/etc/passwd
date 8703061200 >/dev/null
echo 'echo due >>/tmp/r1' >/usr/spool/at/87.063.0900.11
echo 'echo lastyear >>/tmp/r3' >/usr/spool/at/86.364.2300.12
echo 'echo notyet >>/tmp/r4' >/usr/spool/at/87.064.2300.13
echo 'echo nextyear >>/tmp/r5' >/usr/spool/at/88.000.0000.14
echo 'echo owner >/tmp/r2' >/usr/spool/at/87.001.0000.15
echo 'echo other >>/tmp/r6' >/usr/spool/at/notajob
chown bob /usr/spool/at/87.001.0000.15
cat <<'M'
--- run
M
/v7/bin/atrun
sleep 60
sed -n '/due/p' /tmp/r1
sed -n '/lastyear/p' /tmp/r3
cat /tmp/r4 /tmp/r5 /tmp/r6 2>/dev/null
cat <<'M'
--- remaining files, past is empty again
M
ls /usr/spool/at | sed -n '/^8/p;/^notajob/p'
ls /usr/spool/at/past
cat <<'M'
--- the job runs as the owner of its file
M
ls -l /tmp/r2 | sed 's/^[^ ]* *[0-9]* *\([^ ]*\) .*/\1/'
cat <<'M'
--- time of the run
M
sed 's/^120.$/12NN/' /usr/spool/at/lasttimedone
