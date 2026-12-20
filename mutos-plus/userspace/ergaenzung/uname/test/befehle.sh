uname 2>/dev/null
cat <<X
r=$?
X
uname -a 2>/dev/null
cat <<X
a r=$?
X
uname -x 2>/dev/null
cat <<X
falsch r=$?
X
