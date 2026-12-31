! MUTOS-plus (plan 69 J2): getpgrp(pid), system call 57 of the EM1024 kernel !
getpgrp_ module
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
G	_getpgrp	PR
E
_getpgrp:
	call	csv
	ld	r0,%0004(r14)
	sc	#%39
	jp	ult,cerror
	ld	r2,r4
	jp	cret
end _getpgrp
end getpgrp_
