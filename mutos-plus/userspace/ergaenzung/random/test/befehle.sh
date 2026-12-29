cat <<'M'
--- fraction 1: every line passes
M
random 1 <three
cat <<'M'
--- fraction 0: every line passes (0 < 1)
M
random 0 <three
cat <<'M'
--- -r (unbuffered) with fraction 1
M
random -r 1 <three
cat <<'M'
--- default fraction 2: about half of 200 lines
M
n=`random <big | sed -n '$='`
case $n in
[6-9]?|1[0-3]?) echo ok;;
*) echo count $n;;
esac
cat <<'M'
--- -e: exit status, fraction 1 -> 0
M
random -e 1
echo $?
cat <<'M'
--- -e 3: status 0, 1 or 2
M
random -e 3
case $? in
[012]) echo ok;;
*) echo bad;;
esac
