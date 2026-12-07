cat <<'M'
--- newgrp ends with exec of /bin/sh; the messages are printf()-buffered and get lost in the exec when stdout is no
--- terminal (V7 behaviour); "newgrp" is a built-in of the V7 sh (exec /bin/newgrp), so the test calls /v7/bin/newgrp; each call reads its shell commands from a file, the group is shown with ls -lg
M
cat >>/etc/group <<'G'
probe::7:otto,root
G
/v7/bin/newgrp probe </tmp/c1
ls -lg /tmp/g1 | sed 's/ [A-Z][a-z][a-z] .*//'
/v7/bin/newgrp sys </tmp/c2
ls -lg /tmp/g2 | sed 's/ [A-Z][a-z][a-z] .*//'
cat <<'M'
--- (probe: root is a member -> gid 7; sys: root is no member -> Sorry, gid stays 1 = other)
--- no such group: the gid stays as it was
M
/v7/bin/newgrp keine </tmp/c3
ls -lg /tmp/g3 | sed 's/ [A-Z][a-z][a-z] .*//'
