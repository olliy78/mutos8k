! MUTOS-plus (plan 69 J2): killpg(pgrp, sig), system call 53 of the EM1024 kernel !
killpg_ module
$NONSEGMENTED
constant
	FP	:= r14
	SP	:= r15
	X	:= external
	G	:= global
	PR	:= procedure
	E	:= entry
X	csv	PR;
X	cret	PR;
X	cerror	PR;
G	_killpg	PR
E
_killpg:
	call	csv
	ldm	r0,%0004(r14),#2
	sc	#%35
	jp	ult,cerror
	xor	r2,r2
	jp	cret
end _killpg
end killpg_
