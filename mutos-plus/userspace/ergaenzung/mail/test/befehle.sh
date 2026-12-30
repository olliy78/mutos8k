cat /etc/passwd >pw
echo 'bob::5:1::/tmp:' >>pw
cat pw >/etc/passwd
mkdir /usr/spool
mkdir /usr/spool/mail
cat <<'M'
--- empty mailbox
M
mail
echo rc=$?
cat <<'M'
--- two letters, newest first with -p
M
mail root <m1
mail root <m2
mail -p | sed 's/From \([^ ]*\) [A-Z].*/From \1 DATE/'
cat <<'M'
--- -r: oldest first
M
mail -r -p | sed 's/From \([^ ]*\) [A-Z].*/From \1 DATE/'
cat <<'M'
--- interactive: delete the newest, quit
M
mail <del >o
echo >>o
sed 's/From \([^ ]*\) [A-Z].*/From \1 DATE/' o
mail -p | sed 's/From \([^ ]*\) [A-Z].*/From \1 DATE/'
cat <<'M'
--- x leaves the box unchanged
M
mail root <m2
mail <xx >/dev/null
mail -p | sed 's/From \([^ ]*\) [A-Z].*/From \1 DATE/'
cat <<'M'
--- s saves the newest with header
M
mail <save >/dev/null
sed 's/From \([^ ]*\) [A-Z].*/From \1 DATE/' s.out
cat <<'M'
--- s took it out of the box
M
mail -p | sed 's/From \([^ ]*\) [A-Z].*/From \1 DATE/'
cat <<'M'
--- -f reads another file
M
mail -p -f s.out | sed 's/From \([^ ]*\) [A-Z].*/From \1 DATE/'
cat <<'M'
--- w drops the header and the empty line
M
rm /usr/spool/mail/root
mail root <m2
mail <wsave >/dev/null
cat w.out
cat <<'M'
--- a line with a single dot ends the input
M
mail root <dot
mail -p | sed 's/From \([^ ]*\) [A-Z].*/From \1 DATE/'
mail <del >/dev/null
mail
cat <<'M'
--- letter to bob: his file, his owner
M
mail bob <m2
ls -l /usr/spool/mail/bob | sed 's/^\(..........\) *[0-9]* *\([^ ]*\) .*/\1 \2/'
cat <<'M'
--- m forwards
M
mail root <m2
mail <fwd >/dev/null
sed -n 's/^>From root .* forwarded$/>From root DATE forwarded/p;/^second/p' /usr/spool/mail/bob
mail
cat <<'M'
--- unknown user: message, dead.letter, status 1
M
mail nobody <m2
echo rc=$?
cat dead.letter
