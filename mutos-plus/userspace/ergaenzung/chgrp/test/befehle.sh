cat <<'M'
--- chgrp by name and number, ls -lg shows the group
M
cat /dev/null >/tmp/f
chgrp bin /tmp/f
ls -lg /tmp/f | sed 's/ [A-Z][a-z][a-z] .*//'
chgrp 2 /tmp/f
ls -lg /tmp/f | sed 's/ [A-Z][a-z][a-z] .*//'
cat <<'M'
--- usage, unknown group
M
chgrp
chgrp keine /tmp/f
