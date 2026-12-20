! RECONSTRUCTED (W8b): instruction text from the disassembly of the shipped libc.a member (z8kdis), labels and declaration order from its symbol table (the first mention of a name fixes its place in the table); the EPA (float) instructions stand as data words (WV), the as has no mnemonic for EXT4F/EXT0F !
ldexp_ module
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
G	NU	L
G	_ldexp	PR
E
_ldexp:
	call	csv
	ld	r0,%000C(r14)
	add	r0,#%03FF
	cp	r0,#%07FF
	jr	gt,huge
	sll	r0,#4
$1:
	ld	NU,r0
	WV	%4F04
	WV	%8003
	WV	NU
	WV	%4FE4
	WV	%40B3
	WV	%4
	jp	cret
huge:
	ld	r0,#%7FF0
	jr	$1
end _ldexp
I
NU:
I
WV	%0
WV	%0
WV	%0
WV	%0
end ldexp_
