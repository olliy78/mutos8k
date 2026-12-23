cd /tmp
mkdir /usr/spool
mkdir /usr/spool/uucp
cat log >/usr/spool/uucp/LOG.00007.0
uulog -szweit 2>&1
ls /usr/spool/uucp
