cat <<'M'
--- without argument (no /etc/checklist)
M
fsck
cat <<RC
rc=$?
RC
cat <<'M'
--- new file system from the prototype; a plain file needs -y ("not a block or character device")
M
mkfs /tmp/fs /tmp/proto >/dev/null
fsck -y /tmp/fs
cat <<'M'
--- clri inode 4 (directory dir): file a becomes unreferenced, repair (-y); times masked
M
clri /tmp/fs 4
fsck -y /tmp/fs | sed 's/MTIME=.*[0-9][0-9][0-9][0-9]/MTIME=(time)/'
cat <<'M'
--- second check after the repair
M
fsck -y /tmp/fs
cat <<'M'
--- clri inode 6 (file b): directory entry and blocks, repair (-y)
M
clri /tmp/fs 6
fsck -y /tmp/fs | sed 's/MTIME=.*[0-9][0-9][0-9][0-9]/MTIME=(time)/'
fsck -y /tmp/fs
cat <<'M'
--- usr disk, raw device, read only (-n)
M
fsck -n /dev/rrk1
cat <<'M'
--- usr disk, block device, read only (-n)
M
fsck -n /dev/rk1
