cat <<'M'
--- wall writes to every terminal in /etc/utmp (none logged in in the test guest); exit status only
M
wall <<'W'
Test
W
cat <<RC
rc=$?
RC
