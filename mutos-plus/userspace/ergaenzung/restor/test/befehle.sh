cat /dev/null >/etc/ddate
mkfs /tmp/fs /tmp/proto >/dev/null
dump 0f t0 /tmp/fs >/dev/null
cat <<'M'
--- t: the header
M
restor tf t0 | sed 's/^Dump   date: .*/Dump   date: X/;s/^Dumped from: .*/Dumped from: X/'
cat <<'M'
--- x: files by name, written under their inode number
M
cat one | restor xf t0 dir/a b nothing
echo
cmp 5 a.txt
echo $?
cmp 6 b.txt
echo $?
cat <<'M'
--- r: into an empty file system
M
mkfs /tmp/fs2 /tmp/empty >/dev/null
restor rf t0 /tmp/fs2 <nl
echo
cat <<'M'
--- the restored system passes fsck: same files and blocks as the source
M
fsck -y /tmp/fs | sed -n '/files/p' >f1
fsck -y /tmp/fs2 >f2a
sed -n '/files/p' f2a >f2
cmp f1 f2
echo $?
fsck -y /tmp/fs2 | sed -n '/MODIFIED/p;/files/p' | sed 's/^[0-9]* files .*/N files/'
cat <<'M'
--- dumped again: same listing, same contents
M
dump 0f t4 /tmp/fs2 >/dev/null
dumpdir f t4 | sed 's/^Dump   date: .*/Dump   date: X/;s/^Dumped from: .*/Dumped from: X/'
rm -f 5 6
cat one | restor xf t4 dir/a b >/dev/null
cmp 5 a.txt
echo $?
cmp 6 b.txt
echo $?
cat <<'M'
--- error: no key, no dump
M
restor
echo rc=$?
restor tf a.txt
echo rc=$?
