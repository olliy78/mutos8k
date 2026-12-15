cat >t.c <<\!
int count;
f(n)
{
	count =+ n;
	abort();
}
main()
{
	f(5);
}
!
cc -o t t.c
echo cc=$?
./t
echo t=$?
$P /v7/in/echo - <<\!
$m
0,6?i
0x40?x
0x80,4?o
main=x
0x100+2*3=d
'ab'=x
$v
$s
nosym?i
$q
!
echo r=$?
$P t core <<\!
$r
$c
$m
count/d
f,4?i
$e
<pc=x
$q
!
echo r=$?
$P t - <<\!
f:b
:r
$c
<pc=x
count/d
:s
$b
:c
$q
!
echo r=$?
$P nofile - <<\!
$m
!
echo r=$?
$P t - <<\!
:r
$q
!
