cat /dev/null >/etc/ddate
mkfs /tmp/fs /tmp/proto >/dev/null
dump 0f t0 /tmp/fs >/dev/null
cat <<'M'
--- listing
M
dumpdir f t0 | sed 's/^Dump   date: .*/Dump   date: X/;s/^Dumped from: .*/Dumped from: X/'
cat <<'M'
--- not a dump
M
dumpdir f a.txt
echo rc=$?
cat <<'M'
--- no file
M
dumpdir f nofile
echo rc=$?
