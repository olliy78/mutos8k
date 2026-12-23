cd /tmp
mkdir /usr/spool
mkdir /usr/spool/uucp
cat C.work >/usr/spool/uucp/C.zzn0001
uucico -r1 2>&1
ls /usr/spool/uucp
