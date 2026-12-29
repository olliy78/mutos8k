cat <<'M'
--- instructions
M
wump <in1 | sed '/^You are in room/q' | sed 's/^You are in room [0-9]*$/ROOM/'
cat <<'M'
--- a wall, on one line and on two
M
wump <in2 >o2
echo rc=$?
sed -n '/hit the wall/p' o2
cat <<'M'
--- three different tunnels from a room of 1..20
M
sed -n '/^There are tunnels to [0-9]* [0-9]* [0-9]*$/p' o2 | sed -n '1s/.*/ok/p'
