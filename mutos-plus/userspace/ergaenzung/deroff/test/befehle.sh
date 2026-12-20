cat <<'M'
--- troff requests and escapes removed
M
deroff /tmp/t.ms
cat <<'M'
--- -w: one word per line
M
deroff -w /tmp/t.ms
