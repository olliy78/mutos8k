cat <<'M'
--- crypt forks /usr/lib/makekey or /lib/makekey: install it as /lib/makekey (usr disk is full)
M
mkdir /lib 2>/dev/null
cat /v7/bin/makekey >/lib/makekey
chmod 755 /lib/makekey
cat <<'M'
--- encrypt, the cipher text differs, decrypt gives the input back
M
crypt geheim </tmp/text >/tmp/c
cmp -s /tmp/text /tmp/c
cat <<RC
rc=$?
RC
crypt geheim </tmp/c >/tmp/d
cmp /tmp/text /tmp/d
cat <<RC
rc=$?
RC
cat <<'M'
--- first bytes of the cipher text
M
od -b /tmp/c | sed -n 1,2p
