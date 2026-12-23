cd /tmp
mkdir q
cat /dev/null >q/TM.00001
cat /dev/null >q/C.zzn0001
uuclean -d/tmp/q -n0 -pTM 2>&1
ls q
uuclean -d/tmp/nix 2>&1
