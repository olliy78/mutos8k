cat <<'M'
--- su to otto (no password, uid 5): the new shell creates a file
M
cat >>/etc/passwd <<'P'
otto::5:3::/tmp:
P
su otto <<'S'
cat /dev/null >/tmp/vonotto
S
ls -l /tmp/vonotto | sed 's/ [A-Z][a-z][a-z] .*//'
cat <<'M'
--- unknown user
M
su niemand
cat <<RC
rc=$?
RC
