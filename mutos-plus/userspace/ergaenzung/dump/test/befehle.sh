cat /dev/null >/etc/ddate
mkfs /tmp/fs /tmp/proto >/dev/null
cat <<'M'
--- level 0 into a file
M
dump 0f t0 /tmp/fs | sed 's/^     date = .*/     date = X/;s/^estimated .*/estimated N/;s/^[0-9]* tape blocks on/N tape blocks on/;s/^level \(.\) dump on .*/level \1 dump on X/'
cat <<'M'
--- the dump holds both files
M
dumpdir f t0 | sed 's/^Dump   date: .*/Dump   date: X/;s/^Dumped from: .*/Dumped from: X/'
cat <<'M'
--- u records the date in /etc/ddate
M
sleep 2
dump 0uf t1 /tmp/fs | sed -n '/^level/p' | sed 's/^     date = .*/     date = X/;s/^estimated .*/estimated N/;s/^[0-9]* tape blocks on/N tape blocks on/;s/^level \(.\) dump on .*/level \1 dump on X/'
cat <<'M'
--- level 1 afterwards dumps no file
M
sleep 2
dump 1f t2 /tmp/fs | sed -n '/^dump date = the epoch/p'
dumpdir f t2 | sed 's/^Dump   date: .*/Dump   date: X/;s/^Dumped from: .*/Dumped from: X/'
cat <<'M'
--- error: bad key
M
dump z
echo rc=$?
cat <<'M'
--- error: no disk
M
dump 0f t3 nodisk | sed -n '/cannot/p'
