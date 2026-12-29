cat <<'M'
--- a wrong answer, then the right one
M
quiz -i idx alpha beta <i2
echo rc=$?
cat <<'M'
--- alternative answer and optional part of a name
M
quiz -i idx alpha be <i3
echo rc=$?
cat <<'M'
--- empty line shows the answer
M
quiz -i idx alpha beta <i4
echo rc=$?
cat <<'M'
--- the other way round
M
quiz -i idx beta alpha <i5
echo rc=$?
cat <<'M'
--- subjects without arguments
M
quiz -i idx
cat <<'M'
--- unknown subject
M
quiz -i idx alpha gamma
cat <<'M'
--- no index
M
quiz -i nofile a b
