c_ module
$NONSEGMENTED
constant
	FP	:= r14
	SP	:= r15
	X	:= external
	G	:= global
	I	:= internal
	A	:= array
	PR	:= procedure
	E	:= entry
	B	:= byte
	W	:= word
	BV	:= bval
	WV	:= wval
	LV	:= lval
	L	:= label
X	csv	PR
X	cret	PR;
X	_updlock	W
G	_alloc	PR
~~alloc:
E
call	csv
~dev:=%4
dec	SP,#%4
~bno:=%FFF0
~fp:=r13
~bp:=r12
push	@SP,%4(FP)
call	_getfs
inc	SP,#%2
ld	r13,r2
jr	L4
L9001:
push	@SP,#%A
ld	r2,r13
add	r2,#%19A
push	@SP,r2
call	_sleep
inc	SP,#%4
L4:
testb	%19A(r13)
jr	ne	L9001
L8:
test	%6(r13)
jr	mi	L9
jr	eq	L9
cp	%6(r13),#%32
jr	le	L10
push	@SP,%4(FP)
push	@SP,#L11
call	_prdev
inc	SP,#%4
L9:
clr	%6(r13)
xor	r0,r0
ld	r1,r0
ldl	%1A2(r13),rr0
push	@SP,%4(FP)
push	@SP,#L15
call	_prdev
inc	SP,#%4
ldb	%13+_u,#%1C
xor	r2,r2
L3:
jp	cret
L10:
dec	%6(r13),#%1
ld	r2,%6(r13)
sla	r2,#%2
add	r2,r13
inc	r2,#%8
ldl	rr4,@r2
ldl	-%10(FP),rr4
testl	rr4
jr	eq	L9
push	@SP,%4(FP)
pushl	@SP,-%10(FP)
push	@SP,r13
call	_badbloc
inc	SP,#%8
test	r2
jr	ne	L8
test	%6(r13)
jr	eq	L6000
jr	pl	L12
L6000:
incb	%19A(r13),#%1
pushl	@SP,-%10(FP)
push	@SP,%4(FP)
call	_bread
inc	SP,#%6
ld	r12,r2
ld	r2,@r12
and	r2,#%4
jr	ne	L13
ld	r2,%E(r12)
ld	r3,@r2
ld	%6(r13),r3
push	@SP,#%C8
ld	r2,r13
inc	r2,#%8
push	@SP,r2
ld	r2,%E(r12)
inc	r2,#%2
push	@SP,r2
call	_bcopy
inc	SP,#%6
L13:
push	@SP,r12
call	_brelse
inc	SP,#%2
clrb	%19A(r13)
ld	r2,r13
add	r2,#%19A
push	@SP,r2
call	_wakeup
inc	SP,#%2
test	%6(r13)
jr	mi	L9
jr	eq	L9
L12:
pushl	@SP,-%10(FP)
push	@SP,%4(FP)
call	_getblk
inc	SP,#%6
ld	r12,r2
push	@SP,r12
call	_clrbuf
inc	SP,#%2
testl	%1A2(r13)
jr	eq	L14
ldl	rr2,%1A2(r13)
subl	rr2,#%1
ldl	%1A2(r13),rr2
L14:
ldb	%19C(r13),#%1
ld	r2,r12
jr	L3
end _alloc
G	_free	PR
~~free:
E
call	csv
~dev:=%4
~bno:=%6
~fp:=r13
~bp:=r12
push	@SP,%4(FP)
call	_getfs
inc	SP,#%2
ld	r13,r2
ldb	%19C(r13),#%1
jr	L19
L9003:
push	@SP,#%A
ld	r2,r13
add	r2,#%19A
push	@SP,r2
call	_sleep
inc	SP,#%4
L19:
testb	%19A(r13)
jr	ne	L9003
push	@SP,%4(FP)
pushl	@SP,%6(FP)
push	@SP,r13
call	_badbloc
inc	SP,#%8
test	r2
jr	ne	L18
test	%6(r13)
jr	eq	L6001
jr	pl	L21
L6001:
ld	%6(r13),#%1
xor	r0,r0
ld	r1,r0
ldl	%8(r13),rr0
L21:
cp	%6(r13),#%32
jr	lt	L22
incb	%19A(r13),#%1
pushl	@SP,%6(FP)
push	@SP,%4(FP)
call	_getblk
inc	SP,#%6
ld	r12,r2
ld	r2,%E(r12)
ld	r3,%6(r13)
ld	@r2,r3
push	@SP,#%C8
ld	r2,%E(r12)
inc	r2,#%2
push	@SP,r2
ld	r2,r13
inc	r2,#%8
push	@SP,r2
call	_bcopy
inc	SP,#%6
clr	%6(r13)
push	@SP,r12
call	_bwrite
inc	SP,#%2
clrb	%19A(r13)
ld	r2,r13
add	r2,#%19A
push	@SP,r2
call	_wakeup
inc	SP,#%2
L22:
ld	r2,%6(r13)
inc	%6(r13),#%1
sla	r2,#%2
add	r2,r13
inc	r2,#%8
ldl	rr4,%6(FP)
ldl	@r2,rr4
ldl	rr2,%1A2(r13)
addl	rr2,#%1
ldl	%1A2(r13),rr2
ldb	%19C(r13),#%1
L18:
jp	cret
end _free
G	_badbloc	PR
~~badblock:
E
call	csv
ld	r13,%4(FP)
~fp:=r13
~bn:=%6
~dev:=%A
ldl	rr2,%6(FP)
ld	r5,@r13
xor	r4,r4
cpl	rr2,rr4
jr	lt	L6002
ldl	rr0,rr2
cpl	rr2,%2(r13)
jr	lt	L26
L6002:
push	@SP,%A(FP)
push	@SP,#L27
call	_prdev
inc	SP,#%4
ldk	r2,#%1
L25:
jp	cret
L26:
xor	r2,r2
jr	L25
end _badbloc
G	_ialloc	PR
~~ialloc:
E
call	csv
~dev:=%4
dec	SP,#%A
~fp:=r13
~bp:=r12
~ip:=r11
~i:=%FFF2
~dp:=%FFF0
~ino:=%FFEE
~adr:=%FFEA
push	@SP,%4(FP)
call	_getfs
inc	SP,#%2
ld	r13,r2
jr	L31
L9005:
push	@SP,#%A
ld	r2,r13
add	r2,#%19B
push	@SP,r2
call	_sleep
inc	SP,#%4
L31:
testb	%19B(r13)
jr	ne	L9005
jr	L33
L9011:
jr	eq	L34
dec	%D0(r13),#%1
ld	r2,%D0(r13)
sla	r2,#%1
add	r2,r13
add	r2,#%D2
ld	r3,@r2
ld	-%12(FP),r3
cp	-%12(FP),#%2
jr	c	L33
push	@SP,r3
push	@SP,%4(FP)
call	_iget
inc	SP,#%4
ld	r11,r2
test	r11
jr	ne	L35
L9019:
xor	r2,r2
jr	L30
L9009:
clr	-%E(FP)
jr	L37
L9007:
ld	r2,-%E(FP)
sla	r2,#%2
add	r2,r11
add	r2,#%12
xor	r0,r0
ld	r1,r0
ldl	@r2,rr0
inc	-%E(FP),#%1
L37:
cp	-%E(FP),#%D
jr	lt	L9007
test	%1A6(r13)
jr	eq	L40
dec	%1A6(r13),#%1
L40:
ldb	%19C(r13),#%1
ld	r2,r11
L30:
jp	cret
L35:
test	%6(r11)
jr	eq	L9009
push	@SP,r11
call	_iput
inc	SP,#%2
L33:
test	%D0(r13)
jr	pl	L9011
L34:
incb	%19B(r13),#%1
ld	-%12(FP),#%1
ldl	rr2,#%2
L9016:
ldl	-%16(FP),rr2
ld	r5,@r13
xor	r4,r4
cpl	rr2,rr4
jr	lt	L9018
L42:
clrb	%19B(r13)
ld	r2,r13
add	r2,#%19B
push	@SP,r2
call	_wakeup
inc	SP,#%2
test	%D0(r13)
jr	eq	L6004
jr	pl	L33
L6004:
push	@SP,%4(FP)
push	@SP,#L52
call	_prdev
inc	SP,#%4
ldb	%13+_u,#%1C
clr	%1A6(r13)
jr	L9019
L9018:
pushl	@SP,-%16(FP)
push	@SP,%4(FP)
call	_bread
inc	SP,#%6
ld	r12,r2
bit	@r12,#%2
jr	eq	L44
push	@SP,r12
call	_brelse
inc	SP,#%2
inc	-%12(FP),#%8
jr	L43
L44:
ld	r2,%E(r12)
ld	-%10(FP),r2
clr	-%E(FP)
jr	L45
L9015:
ld	r2,-%10(FP)
test	@r2
jr	ne	L48
ld	r11,#_inode
jr	L49
L9013:
ld	r0,%4(FP)
cp	r0,%2(r11)
jr	ne	L51
ld	r0,-%12(FP)
cp	r0,%4(r11)
jr	eq	L48
L51:
add	r11,#%4A
L49:
cp	r11,#%E74+_inode
jr	c	L9013
ld	r2,%D0(r13)
inc	%D0(r13),#%1
sla	r2,#%1
add	r2,r13
add	r2,#%D2
ld	r3,-%12(FP)
ld	@r2,r3
cp	%D0(r13),#%64
jr	ge	L46
L48:
inc	-%12(FP),#%1
ld	r2,-%10(FP)
add	r2,#%40
ld	-%10(FP),r2
inc	-%E(FP),#%1
L45:
cp	-%E(FP),#%8
jr	lt	L9015
L46:
push	@SP,r12
call	_brelse
inc	SP,#%2
cp	%D0(r13),#%64
jr	ge	L42
L43:
ldl	rr2,-%16(FP)
addl	rr2,#%1
jr	L9016
end _ialloc
G	_ifree	PR
~~ifree:
E
call	csv
~dev:=%4
~ino:=%6
~fp:=r13
push	@SP,%4(FP)
call	_getfs
inc	SP,#%2
ld	r13,r2
inc	%1A6(r13),#%1
testb	%19B(r13)
jr	ne	L55
cp	%D0(r13),#%64
jr	ge	L55
ld	r2,%D0(r13)
inc	%D0(r13),#%1
sla	r2,#%1
add	r2,r13
add	r2,#%D2
ld	r3,%6(FP)
ld	@r2,r3
ldb	%19C(r13),#%1
L55:
jp	cret
end _ifree
G	_getfs	PR
~~getfs:
E
call	csv
~dev:=%4
~mp:=r13
~fp:=r12
ld	r13,#_mount
jr	L59
L9021:
test	%2(r13)
jr	eq	L61
ld	r0,@r13
cp	r0,%4(FP)
jr	ne	L61
ld	r2,%2(r13)
inc	r2,#%E
ld	r12,@r2
cp	%6(r12),#%32
jr	gt	L6005
cp	%D0(r12),#%64
jr	le	L63
L6005:
push	@SP,%4(FP)
push	@SP,#L64
call	_prdev
inc	SP,#%4
clr	%6(r12)
clr	%D0(r12)
L63:
ld	r2,r12
L58:
jp	cret
L61:
inc	r13,#%6
L59:
cp	r13,#%1E+_mount
jr	c	L9021
push	@SP,#L65
call	_panic
inc	SP,#%2
xor	r2,r2
jr	L58
end _getfs
G	_update	PR
~~update:
E
call	csv
dec	SP,#%2
~ip:=r13
~mp:=r12
~bp:=r11
test	_updlock
jr	ne	L68
inc	_updlock,#%1
ld	r12,#_mount
jr	L69
L9023:
test	%2(r12)
jr	eq	L71
ld	r2,%2(r12)
inc	r2,#%E
ld	r3,@r2
ld	-%E(FP),r3
~fp:=%FFF2
ld	r2,-%E(FP)
add	r2,#%19C
testb	@r2
jr	eq	L71
ld	r2,-%E(FP)
add	r2,#%19B
testb	@r2
jr	ne	L71
ld	r2,-%E(FP)
add	r2,#%19A
testb	@r2
jr	ne	L71
ld	r2,-%E(FP)
add	r2,#%19D
testb	@r2
jr	ne	L71
ldk	r3,#%1
exts	rr2
pushl	@SP,rr2
push	@SP,@r12
call	_getblk
inc	SP,#%6
ld	r11,r2
bit	@r11,#%2
jr	ne	L71
ld	r2,-%E(FP)
add	r2,#%19C
clrb	@r2
ld	r2,-%E(FP)
add	r2,#%19E
ldl	rr4,_time
ldl	@r2,rr4
push	@SP,#%200
push	@SP,%E(r11)
push	@SP,-%E(FP)
call	_bcopy
inc	SP,#%4
ld	@SP,r11
call	_bwrite
inc	SP,#%2
L71:
inc	r12,#%6
L69:
cp	r12,#%1E+_mount
jr	c	L9023
ld	r13,#_inode
jr	L73
L9025:
ldb	rl2,@r13
xorb	rh2,rh2
and	r2,#%1
jr	ne	L75
testb	%1(r13)
jr	eq	L75
setb	@r13,#%0
incb	%1(r13),#%1
push	@SP,#_time
push	@SP,#_time
push	@SP,r13
call	_iupdat
inc	SP,#%4
ld	@SP,r13
call	_iput
inc	SP,#%2
L75:
add	r13,#%4A
L73:
cp	r13,#%E74+_inode
jr	c	L9025
clr	_updlock
push	@SP,#-%1
call	_bflush
inc	SP,#%2
L68:
jp	cret
end _update
I
L11:
BV %42;BV %61;BV %64;BV %20;BV %66;BV %72;BV %65;BV %65;BV %20;BV %63;BV %6F;BV %75;BV %6E;BV %74;BV %0
L15:
BV %6E;BV %6F;BV %20;BV %73;BV %70;BV %61;BV %63;BV %65;BV %0
L27:
BV %62;BV %61;BV %64;BV %20;BV %62;BV %6C;BV %6F;BV %63;BV %6B;BV %0
L52:
BV %4F;BV %75;BV %74;BV %20;BV %6F;BV %66;BV %20;BV %69;BV %6E;BV %6F;BV %64;BV %65;BV %73;BV %0
L64:
BV %62;BV %61;BV %64;BV %20;BV %63;BV %6F;BV %75;BV %6E;BV %74;BV %0
L65:
BV %6E;BV %6F;BV %20;BV %66;BV %73;BV %0
end c_
