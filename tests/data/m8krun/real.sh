cp /p/src/* .
echo == shell
echo b >a; echo a >>a; echo c >>a
/p/bin/sort a | wc
for i in one two three; do echo $i; done >b
/p/bin/grep t b
/p/bin/sed -e 's/two/2/' -e '/one/d' <b
/p/bin/tr a-y b-z <b | /p/bin/sort -r
x=`wc <b`; echo count $x
cat a b >c; /p/bin/diff a c; echo diff $?
/p/bin/sort b | /p/bin/comm -12 - b
/p/bin/expr 17 \* 31
/p/bin/tail -2 b
echo == ed
ed - b <<!
1,\$s/e/E/
w
q
!
cat b
echo == files
ls
od -x a
cmp a b
ln a a2; mv a2 a3; rm a; cat a3
mkdir d; cp b d/b; ls d; ls -s d; rm -r d; ls d 2>/dev/null
echo == tools
cc -c m1.c; echo $?
cc -c m2.c; echo $?
ar rv lib.a m1.o m2.o
ar t lib.a
/p/bin/ranlib lib.a; echo $?
nm m1.o
size m1.o m2.o
cc -s main.c lib.a -o prog; echo $?
./prog x y
strip m1.o; size m1.o
cc -s -i main.c m1.c m2.c -o progi; ./progi
echo == make
/p/bin/make -f mk; echo $?
./made
/p/bin/make -f mk
echo == end
