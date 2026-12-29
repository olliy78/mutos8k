! mutos-plus: _sbrk refuses a break that wraps past 0FFFFH or below 0 (ENOMEM, plan 53 B2a; doc/plus/speichermangel.md) !
! plus (plan 71 E3a): the increment is an int, so n >= 8000H looks negative.  A `shrink' below 0 is never valid: without the !
! carry of a real shrink it is a growth of n bytes (the kernel refuses what does not fit). !
! MUTOS-plus (plan 71 A1): the frame is made by csv/cret, not by push r14, so that longjmp() finds r8..r13, see setjmp.s. !
! RECONSTRUCTED (W8): instruction text from the program image variant in userspace/libc_alt, labels and declaration order from the shipped libc.a member, not V7 text (the V7 sources are PDP-11 assembler) !
sbrk_ module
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
X	csv	PR;
X	cret	PR;
X	cerror	PR;
X	_end	PR;
G	_sbrk	PR
E
_sbrk:
	call	csv
	ld	r0,%0004(r14)
	ld	r1,nd
	or	r0,r0
	jp	eq,$1
	jp	mi,$2
	add	r0,r1
	jp	ult,$3
	jp	$4
$2:
	add	r0,r1
$4:
	sc	#%11
	jp	ult,cerror
	ld	nd,r0
$1:
	ld	r2,r1
	jp	cret
$3:
	ld	r4,#%000C
	jp	cerror
end _sbrk
G	_brk	PR
E
_brk:
	call	csv
	ld	r0,%0004(r14)
	sc	#%11
	jp	ult,cerror
	ld	nd,r0
	xor	r2,r2
	jp	cret
end _brk
I
nd:
WV _end
end sbrk_
