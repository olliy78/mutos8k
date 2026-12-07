cat <<'M'
--- install: lpd as /etc/lpd (lpr tries /usr/lib/lpd, then /etc/lpd), spool directory /usr/spool/lpd
M
mkdir /usr/spool /usr/spool/lpd
cat /v7/bin/lpd >/etc/lpd
chmod 755 /etc/lpd
cat <<'M'
--- lpr queues /tmp/text and starts the daemon, which prints to /dev/lp and empties the queue
M
lpr /tmp/text
sleep 30
ls -a /usr/spool/lpd
cat <<'M'
--- end
M
