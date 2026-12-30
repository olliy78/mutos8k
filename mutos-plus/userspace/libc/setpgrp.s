! MUTOS-plus (plan 69 J2): setpgrp(pid, pgrp), system call 39 of the EM1024 kernel !
setpgrp_ module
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
G	_setpgrp	PR
E
_setpgrp:
	call	csv
	ldm	r0,%0004(r14),#2
	sc	#%27
	jp	ult,cerror
	xor	r2,r2
	jp	cret
end _setpgrp
end setpgrp_
