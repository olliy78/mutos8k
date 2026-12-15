cp /v7/in/long.txt f
cat >s1 <<\!
1,3p
$p
.=
=
1,$n
2
/a/
??
//
1,3s/a/A/g
1,3p
1s/\(.\)\(.\)/\2\1/
1p
2s/^/<&>/p
3s/$/ END/p
$a
appended 1
appended 2
.
$-1,$p
1i
first
.
1,2p
2c
changed
.
1,3p
1d
1,2p
3m$
$p
1,2t5
4,7p
1ka
3
'ap
2,3j
.p
g/a/p
v/a/d
,p
1,$g/e/s//E/gp
u
,l
f
f other
w
w g
q
!
cat s1 | $P f
echo r=$?
cat g
ls -l g
cat >s2 <<\!
a
one
two
.
,p
r /v7/in/b.txt
,p
/nomatch/
9999p
zzz
s/(/x/
1,0p
x
q
q
!
cat s2 | $P
echo r=$?
cat >s3 <<\!
,p
e /v7/in/a.txt
1p
E
!echo shell
w /nodir/x
Q
!
cat s3 | $P nofile
echo r=$?
cat >s4 <<\!
1p
q
!
cat s4 | $P - f
