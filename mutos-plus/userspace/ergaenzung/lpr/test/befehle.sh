cat <<'M'
--- lpr -# (debug): the control card goes to stdout instead of the spool directory; pid-dependent names masked
M
lpr -# /tmp/text 2>&1 | sed "s/[0-9][0-9][0-9][0-9][0-9]$/(pid)/"
cat <<'M'
--- lpr -# -c without /usr/spool/lpd: the copy cannot be made
M
lpr -# -c /tmp/text 2>&1 | sed "s/[0-9][0-9][0-9][0-9][0-9]$/(pid)/"
cat <<'M'
--- with /usr/spool/lpd: the copy goes there, the card names it
M
mkdir /usr/spool /usr/spool/lpd
lpr -# -c /tmp/text 2>&1 | sed "s/[0-9][0-9][0-9][0-9][0-9]$/(pid)/"
ls -a /usr/spool/lpd
cat <<'M'
--- missing file
M
lpr -# /tmp/fehlt 2>&1 | sed "s/[0-9][0-9][0-9][0-9][0-9]$/(pid)/"
