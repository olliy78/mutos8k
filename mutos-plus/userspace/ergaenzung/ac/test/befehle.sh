cat <<'M'
--- console and tty1 at the same time
M
date 8701031500 >/dev/null
ac -p -w w1
cat <<'M'
--- one person
M
date 8701031500 >/dev/null
ac -p -w w1 bob
cat <<'M'
--- total only
M
date 8701031500 >/dev/null
ac -w w1
cat <<'M'
--- reboot closes the session; a clock change is taken out
M
date 8701031500 >/dev/null
ac -p -w w2
cat <<'M'
--- no file
M
ac -w nofile
echo rc=$?
