cd /tmp
mkdir /usr/spool
mkdir /usr/spool/uucp
mkdir /usr/spool/uucp/.XQTDIR
cat X.cmd >/usr/spool/uucp/X.mutosX0001
uuxqt 2>&1
ls /usr/spool/uucp
