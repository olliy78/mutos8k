cat <<'M'
--- 10 bytes in (key 8, salt 2), 13 bytes out (DES crypt)
M
cat /tmp/k1 | makekey
cat <<'M'

M
cat /tmp/k2 | makekey
cat <<'M'

M
