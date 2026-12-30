! ovl.o -- runtime of the overlay programs E831 (plan 68 M4, mutos-plus), described below !
ovl_ module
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
X	cret	PR
X	cerror	PR;
! ovl.o -- runtime of the overlay programs E831 (plan 68 M4, mutos-plus). MUTOS own text; the scheme (thunk in the root, !
! common handler, switch by a system call) follows 2.11BSD: usr/src/lib/libc/pdp/csu/csv.s (ovhndlr1) and !
! usr/src/lib/libc/pdp/gen (setjmp), signal() = userspace/libc/signal.s (RECONSTRUCTED libc text), github.com/RetroBSD/2.11BSD.  Differs: the overlay number is kept by the kernel !
! Plan 69: signal() takes the signals up to 22 (job control of the EM1024 kernel), 23 entries as userspace/libc/signal.s. !
! (sc #%80: r0 = new number 0..15, returns the old one in r0, all other registers unchanged; sendsig/sigret save it), !
! and return address and number go to a side table instead of into the stack frame, so arguments, csv and cret stay. !
!  !
! Thunks made by ld -Z (one block per overlay k): !
! 	head:	push @r15,#k !
! 		jp ovcom !
! 	thunk:	push @r15,#function !
! 		calr head		(its return address is not used) !
! The function address is an immediate: with separate I and D the text cannot be read as data. !
! Stack at ovcom: k, calr return (unused), function, return address of the caller (at S), arguments. !
!  !
! Side table ovtab, 128 entries of 8 bytes: key (= S, 0 = free), k (overlay called), return address, c (ovcur at entry). !
! ovcur is the number mapped in the kernel, or FFFF = unknown (a switch is running).  Rules that make every instruction !
! boundary safe for a signal whose handler calls into other overlays: !
! 1. ovcur is set to FFFF before sc and to the new number after it, so it is never wrong. !
! 2. c is read before the entry is published; key and k are published by one ldl; an entry is found by its key, so !
! a handler may use and release the same slot at any time. !
! 3. ovret releases the entry before it switches back. !
! 4. c = FFFF happens only in a handler that interrupted a switch; then nothing is switched back (sigret does it). !
! 5. signal() is the one of libc with a trampoline that keeps ovcur around the handler and maps it again, so a !
! handler that switched or did longjmp inside itself leaves no wrong cache behind sigret. !
! longjmp frees all entries deeper than the frame of the setjmp caller (key < its r14) and maps the k of the !
! innermost entry left, 0 if none. !
! longjmp takes SP from the jmp_buf in every case, as libc setjmp.s does since plan 71 A1 (the original let cret take !
! down the frame found under the setjmp caller). The frame is one of csv: signal() here uses csv/cret like all libc stubs. !
! From the frame only r8..r13 are taken, while SP is still deep, so a signal cannot overwrite them before. !
G	ovcom	PR
E
ovcom:
	sub	r15,#%0008
	ldm	@r15,r0,#4
	ld	r1,ovtop
$1:
	test	@r1
	jr	eq,$2
	inc	r1,#8
	cp	r1,#%0400+ovtab
	jr	ult,$1
	jp	ovfail
$2:
	ld	r0,ovcur
	ld	r2,r15
	add	r2,#%000E
	ld	r3,%0008(r15)
	ldl	@r1,rr2
	ld	%0006(r1),r0
	ld	r2,r1
	inc	r2,#8
	ld	ovtop,r2
	ld	r2,%000E(r15)
	ld	%0004(r1),r2
	ld	r2,#ovret
	ld	%000E(r15),r2
	cp	r0,r3
	jr	eq,$3
	ld	ovcur,#%FFFF
	ld	r0,r3
	sc	#%80
	ld	ovcur,r3
$3:
	ldm	r0,@r15,#4
	inc	r15,#12
	ret
end ovcom
G	ovret	PR
E
ovret:
	sub	r15,#%000A
	ldm	@r15,r0,#4
	ld	r2,r15
	inc	r2,#8
	ld	r1,ovtop
$1:
	dec	r1,#8
	cp	r1,#ovtab
	jp	ult,ovfail
	cp	r2,@r1
	jr	ne,$1
	ld	r3,%0004(r1)
	ld	%0008(r15),r3
	ld	r3,%0002(r1)
	ld	r0,%0006(r1)
	clr	@r1
	ld	ovtop,r1
	cp	r0,r3
	jr	eq,$2
	ld	ovcur,#%FFFF
	cp	r0,#%FFFF
	jr	eq,$2
	ld	r3,r0
	sc	#%80
	ld	ovcur,r3
$2:
	ldm	r0,@r15,#4
	inc	r15,#8
	ret
end ovret
G	ovfail	PR
E
ovfail:
	ldk	r0,#2
	ld	r1,#ovmsg
	ld	r2,#%0017
	sc	#%04
	sc	#%14
	ld	r0,r4
	ldk	r1,#6
	sc	#%25
	ldk	r0,#1
	sc	#%01
end ovfail
G	_signal	PR
E
_signal:
	call	csv
	ldm	r0,%0004(r14),#2
	ld	r4,#%0016
	cp	r0,#%0017
	jp	ge,cerror
	ld	r3,r0
	sla	r3,#1
	ld	r2,dvect(r3)
	ld	dvect(r3),r1
	rr	r1,#1
	rl	r1,#1
	jr	ule,$1
	lda	r1,tvect(r3)
$1:
	sc	#%30
	jp	ult,cerror
	bit	r4,#0
	jr	eq,$2
	ld	r2,r4
$2:
	jp	cret
tvect:
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
	calr	asyncex
asyncex:
	sub	r15,#%001E
	ldm	@r15,r0,#15
	ld	r7,%001E(r15)
	sub	r7,#tvect+%2
	ld	r2,dvect(r7)
	srl	r7,#1
	push	@r15,ovcur
	push	@r15,r7
	call	@r2
	inc	r15,#2
	pop	r3,@r15
	cp	r3,ovcur
	jr	eq,$3
	cp	r3,#%FFFF
	jr	eq,$4
	ld	ovcur,#%FFFF
	ld	r0,r3
	sc	#%80
$4:
	ld	ovcur,r3
$3:
	ldm	r0,@r15,#15
	add	r15,#%0020
	sc	#%00
end _signal
G	_setjmp	PR
E
_setjmp:
	ld	r1,%0002(r15)
	inc	r1,#6
	push	@r1,@r15
	push	@r1,r15
	push	@r1,r14
	xor	r2,r2
	ret
end _setjmp
G	_longjmp	PR
E
_longjmp:
	ld	r1,%0002(r15)
	ld	r2,@r1
	ld	r1,#ovtab
	xor	r3,r3
	ld	r4,#%FFFF
	ld	r5,#ovtab
$1:
	ld	r0,@r1
	test	r0
	jr	eq,$4
	cp	r0,r2
	jr	uge,$2
	clr	@r1
	jr	$4
$2:
	cp	r0,r4
	jr	uge,$3
	ld	r4,r0
	ld	r3,%0002(r1)
$3:
	ld	r5,r1
	inc	r5,#8
$4:
	inc	r1,#8
	cp	r1,#%0400+ovtab
	jr	ult,$1
	ld	ovtop,r5
	cp	r3,ovcur
	jr	eq,$5
	ld	ovcur,#%FFFF
	ld	r0,r3
	sc	#%80
	ld	ovcur,r3
$5:
	call	csv
	ldm	r1,%0004(r14),#2
	test	r2
	jr	ne,$6
	ldk	r2,#1
$6:
	ld	r0,@r14
	cp	r0,@r1
	jr	eq,$7
	ld	r14,r0
	test	r0
	jr	ne,$6
	pop	r14,@r1
	pop	r15,@r1
	pop	@r15,@r1
	ret
$7:
	ldm	r8,%FFF4(r14),#6
	ld	r3,%0004(r1)
	ld	r4,%0002(r1)
	ld	r14,@r1
	ld	r15,r4
	inc	r15,#2
	jp	@r3
end _longjmp
$SECTION BSS_B
I
ovtab	L
ovtab:
I
$REL	$+%400
I
dvect	L
dvect:
I
$REL	$+%2E
$SDEFAULT
$SECTION ovl_d
I
ovcur	L
ovcur:
I
WV	%0
I
ovtop	L
ovtop:
I
WV	ovtab
I
ovmsg	L
ovmsg:
I
BV %6F;BV %76;BV %65;BV %72;BV %6C;BV %61;BV %79;BV %20;BV %73;BV %74;BV %61;BV %63;BV %6B;BV %20;BV %6F;BV %76;BV %65;BV %72;BV %66;BV %6C;BV %6F;BV %77;BV %0A
end ovl_
