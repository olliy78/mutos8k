! getppid(): the MUTOS libc has only getpid, which drops the second result; the kernel returns the parent pid as the second result of system call 20 (sys4.c getpid: r_val2 = p_ppid), in r5 (r4 = pid) as wait() shows (ld @r1,r5); same layout as userspace/libc/getpid.s !
kgetppid_ module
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
G	_getppid	PR
E
_getppid:
	push	@r15,r14
	ld	r14,r15
	sc	#%14
	ld	r2,r5
	pop	r14,@r15
	ret
end _getppid
end kgetppid_
