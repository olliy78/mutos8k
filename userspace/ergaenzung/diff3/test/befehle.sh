cat <<'M'
--- diff3 program (the V7 /usr/lib/diff3 part): d13 = diff f1 f3, d23 = diff f2 f3
M
diff /tmp/f1 /tmp/f3 >/tmp/d13
diff /tmp/f2 /tmp/f3 >/tmp/d23
diff3 /tmp/d13 /tmp/d23 /tmp/f1 /tmp/f2 /tmp/f3
cat <<'M'
--- -e: ed script
M
diff3 -e /tmp/d13 /tmp/d23 /tmp/f1 /tmp/f2 /tmp/f3
