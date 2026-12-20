format 2>/dev/null
cat <<X
usage r=$?
X
format /dev/rrk9 2>/dev/null
cat <<X
nodev r=$?
X
format -y 2>/dev/null
cat <<X
noarg r=$?
X
