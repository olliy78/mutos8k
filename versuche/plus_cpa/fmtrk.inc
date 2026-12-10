; ==== FMTRK BEGIN ==== (plan 57 F1/F3; the same text lies in mutos_io/cpa/src/mutoscpa.mac, tests/test_plus_cpa_f1.py compares both)
; Formats ONE track of a floppy of the CP/A BIOS: ZVE1 positions the head through the BIOS (diskio), builds the sector table, then starts a
; program on ZVE2 that streams the whole track to the K5122 (port 14H) the way FORMAT.COM does it (doc/plus/formatieren.md F0).
; In:  FZ_DRV = BIOS logical drive (0 = A:), FZ_MODE = 0 MFM / 1 FM, FZ_NSEC, FZ_N (size code 0..3), FZ_G3 (gap 3 length),
;      FZ_C (cylinder), FZ_H (head 0/1), FZ_FILL (data byte), FZ_ILP = list of the sector IDs (FZ_NSEC bytes) or 0 = 1..NSEC.
;      Outside this block: FZ_FILLB (n+2 bytes of buffer, n = 128 << FZ_N).
; Out: A = 0 and Z when good, else an error letter ('W' write protected, 'D' BIOS could not position).
; Time budget: the byte period of the K5122 is 78 T (2.4576 MHz; MFM 5 1/4", FM 8"); ZVE2 never puts more than ~55 T of other
; instructions between two writes to port 14H (the stream is paced by the hardware).  FZ_FILLB must not lie in 0000H..00FFH.
FZ_MODE:	DEFB	0
FZ_NSEC:	DEFB	0
FZ_N:		DEFB	0
FZ_G3:		DEFB	0
FZ_C:		DEFB	0
FZ_H:		DEFB	0
FZ_DRV:		DEFB	0
FZ_FILL:	DEFB	0E5H
FZ_ILP:		DEFW	0
FZ_W0:		DEFB	0		; control word before the write
FZ_CTL:		DEFB	0,0		; mark off (E'), mark on (D') for ZVE2
FZ_COUNT:	DEFW	0		; bytes written behind the last sector until the second index pulse
FZ_VSAVE:	DEFW	0		; interrupt table slot E8 (2 bytes) saved
FZ_VNEW:	DEFW	FZ_ISR
FZ_CDB:		DEFB	0,0,0,0,0,0,0,0,0
FZ_IDTAB:	DEFS	78		; per sector: R, CRC high, CRC low
; data field transfer of ZVE2 per size code: B start value and the second bytes of the three OUTI/OTIR instructions
FZ_PTAB:	DEFB	80H,0A3H,0A3H,0A3H
		DEFB	00H,0A3H,0A3H,0A3H
		DEFB	00H,0A3H,0A3H,0B3H
		DEFB	00H,0B3H,0B3H,0B3H
; ---- CRC-CCITT (x^16 + x^12 + x^5 + 1), DE = crc, A = byte; destroys A, B
FZ_CRC:		XOR	D
		LD	D,A
		LD	B,8
FZ_CRC1:	SLA	E
		RL	D
		JR	NC,FZ_CRC2
		LD	A,D
		XOR	10H
		LD	D,A
		LD	A,E
		XOR	21H
		LD	E,A
FZ_CRC2:	DJNZ	FZ_CRC1
		RET
; DE := crc of the mark prefix (MFM: A1 A1 A1 + C; FM: C only), C = mark byte; destroys A, B
FZ_CRCP:	LD	DE,0FFFFH
		LD	A,(FZ_MODE)
		OR	A
		JR	NZ,FZ_CRCQ
		LD	A,0A1H
		CALL	FZ_CRC
		LD	A,0A1H
		CALL	FZ_CRC
		LD	A,0A1H
		CALL	FZ_CRC
FZ_CRCQ:	LD	A,C
		JP	FZ_CRC
; ---- call of the BIOS extension vector (004EH) + A, HL passed on
FZ_BIOSX:	PUSH	HL
		LD	HL,(004EH)
		ADD	A,L
		LD	L,A
		JR	NC,FZ_BX1
		INC	H
FZ_BX1:		LD	(FZ_BX2+1),HL
		POP	HL
FZ_BX2:		JP	0
; ---- index interrupt (K5122 PIO A, vector E8): the first pulse turns the JR of the first ZVE2 loop into LD A,n, the second the JR of the
; second loop; HL = first, DE = second address (set by FMT_TRACK, untouched until the end)
FZ_ISR:		LD	(HL),3EH
		EX	DE,HL
		EI
		RETI
; ---- FMT_TRACK
FMT_TRACK:
; (2) sector table: R and the CRC of the ID field
		LD	A,(FZ_NSEC)
		LD	B,A
		LD	IX,FZ_IDTAB
		LD	HL,(FZ_ILP)
		LD	C,1
FZ_T1:		PUSH	BC
		LD	A,H
		OR	L
		JR	Z,FZ_T2
		LD	A,(HL)
		INC	HL
		JR	FZ_T3
FZ_T2:		LD	A,C
FZ_T3:		LD	(IX+0),A
		PUSH	HL
		LD	C,0FEH
		CALL	FZ_CRCP
		LD	A,(FZ_C)
		CALL	FZ_CRC
		LD	A,(FZ_H)
		CALL	FZ_CRC
		LD	A,(IX+0)
		CALL	FZ_CRC
		LD	A,(FZ_N)
		CALL	FZ_CRC
		LD	(IX+1),D
		LD	(IX+2),E
		POP	HL
		POP	BC
		INC	C
		INC	IX
		INC	IX
		INC	IX
		DJNZ	FZ_T1
; (3) data block: fill * n, then its CRC
		LD	A,(FZ_N)
		LD	B,A
		LD	HL,128
		INC	B
FZ_L1:		DEC	B
		JR	Z,FZ_L2
		ADD	HL,HL
		JR	FZ_L1
FZ_L2:		PUSH	HL		; n
		LD	C,0FBH
		CALL	FZ_CRCP
		POP	HL
		PUSH	HL
FZ_L3:		LD	A,(FZ_FILL)
		PUSH	HL
		CALL	FZ_CRC
		POP	HL
		DEC	HL
		LD	A,H
		OR	L
		JR	NZ,FZ_L3
		LD	(FZ_CRCV),DE
		POP	BC		; BC = n
		LD	HL,FZ_FILLB
		LD	A,(FZ_FILL)
		LD	(HL),A
		LD	D,H
		LD	E,L
		INC	DE
		DEC	BC
		LDIR			; n bytes of fill, DE = behind them
		EX	DE,HL
		LD	DE,(FZ_CRCV)
		LD	(HL),D
		INC	HL
		LD	(HL),E
; (4) patch the data field transfer of both ZVE2 programs for the size code
		LD	A,(FZ_N)
		ADD	A,A
		ADD	A,A
		LD	E,A
		LD	D,0
		LD	HL,FZ_PTAB
		ADD	HL,DE
		LD	A,(HL)
		LD	(FZ_DMB+2),A
		LD	(FZ_DFB+2),A
		INC	HL
		LD	A,(HL)
		LD	(FZ_DM1+1),A
		LD	(FZ_DF1+1),A
		INC	HL
		LD	A,(HL)
		LD	(FZ_DM2+1),A
		LD	(FZ_DF2+1),A
		INC	HL
		LD	A,(HL)
		LD	(FZ_DM3+1),A
		LD	(FZ_DF3+1),A
; (5) control words; bit 2 is the side select (1 = head 0), the launch words differ in it
		LD	DE,0B6B4H	; mark on, mark off MFM
		LD	A,(FZ_MODE)
		OR	A
		JR	Z,FZ_C1
		LD	DE,0B6A4H	; FM
FZ_C1:		LD	HL,0A5B4H	; H = launch word, L = write enable word
		LD	C,0BDH
		LD	A,(FZ_H)
		OR	A
		JR	Z,FZ_C2
		RES	2,D
		RES	2,E
		RES	2,H
		RES	2,L
		LD	C,0B9H
FZ_C2:		LD	(FZ_CTL),DE
		LD	A,C
		LD	(FZ_W0),A
		LD	A,H
		LD	(FZ_LW1+1),A
		LD	A,L
		LD	(FZ_LW2+1),A
; (6) start: FC_BUSY (outside of this block) tells the 50 Hz interrupt of mutoscpa not to poll the keyboard through the BIOS; the BIOS 1 s timer is switched off first (it counts the motor time out down and then stops the motor and the index
; interrupt in the middle of the track), then the head is positioned
		LD	A,1
		LD	(FC_BUSY),A
		LD	A,0CH		; BIOS: tim1of
		CALL	FZ_BIOSX
; (6a) position the head: BIOS diskio, physical track and side, no transfer (count 0)
		LD	HL,FZ_CDB
		LD	A,(FZ_H)
		OR	A
		LD	A,50H		; diofps + dioftr
		JR	Z,FZ_P1
		OR	80H		; diofs1: side 1
FZ_P1:		LD	(HL),A
		INC	HL
		LD	A,(FZ_DRV)
		LD	(HL),A
		INC	HL
		LD	A,(FZ_C)
		LD	(HL),A
		INC	HL
		LD	A,(FZ_H)
		LD	(HL),A
		INC	HL
		LD	(HL),1
		INC	HL
		LD	A,(FZ_N)
		LD	(HL),A
		INC	HL
		LD	(HL),0
		LD	HL,FZ_CDB
		LD	A,21H
		CALL	FZ_BIOSX
		JR	Z,FZ_P2
		CALL	FZ_T1ON
		LD	A,'D'
		RET
FZ_P2:
		IN	A,(12H)
		BIT	5,A		; /WP = 0: write protected
		JR	NZ,FZ_S1
		CALL	FZ_T1ON
		LD	A,'W'
		RET
FZ_S1:		DI			; (FORMAT.COM delays the special keys here with BIOS call 18H; mutoscpa polls the keyboard in its 50 Hz interrupt, and with
				; the special keys delayed the BIOS CONIN waits there forever)
		LD	A,03H
		OUT	(11H),A		; index interrupt off
		LD	A,I
		LD	H,A
		LD	L,0E8H
		LD	DE,FZ_VSAVE
		LD	BC,2
		LDIR			; save slot E8
		LD	L,0E8H
		EX	DE,HL
		LD	HL,FZ_VNEW
		LD	C,2
		LDIR			; install the interrupt routine
		EI
		LD	HL,FZ_ZVM
		LD	DE,FZ_PM1
		LD	A,(FZ_MODE)
		OR	A
		JR	Z,FZ_S2
		LD	HL,FZ_ZVF
		LD	DE,FZ_PF1
FZ_S2:		LD	BC,(0001H)
		LD	(0001H),HL	; the warm start vector is ZVE2's start address
		EX	DE,HL		; HL = first patch address
		LD	A,0FEH
		LD	(FZ_SPIN+1),A
		LD	DE,FZ_PM2
		LD	A,(FZ_MODE)
		OR	A
		JR	Z,FZ_S3
		LD	DE,FZ_PF2
FZ_S3:		LD	(HL),18H
		EX	DE,HL
		LD	(HL),18H	; both loop opcodes back to JR
		EX	DE,HL		; HL = first, DE = second patch address (kept for the interrupt routine)
		XOR	A
		OUT	(14H),A
		OUT	(04H),A		; reset ZVE2
		DEC	A
		OUT	(17H),A
		OUT	(17H),A		; data PIO port B: mode 3, all inputs
		LD	A,0B9H
		OUT	(10H),A		; strobe off, fault reset
FZ_LW1:		LD	A,0A5H
		OUT	(10H),A		; side, mark reset
		LD	A,7FH
		OUT	(17H),A		; mode 1
		IN	A,(16H)		; start of ZVE2 (via BUSRQ)
		LD	(0001H),BC
FZ_LW2:		LD	A,0B4H
		OUT	(10H),A		; write enable
		LD	A,83H
		OUT	(11H),A		; index interrupt armed
FZ_SPIN:	JR	FZ_SPIN		; until ZVE2 has written the second index count and cleared the displacement
		LD	A,03H
		OUT	(11H),A
		DI
		LD	A,I
		LD	H,A
		LD	L,0E8H
		LD	DE,FZ_VSAVE
		LD	BC,2
		EX	DE,HL
		LDIR			; restore slot E8
		EI
FZ_OK:		CALL	FZ_T1ON
		XOR	A		; FZ_COUNT (bytes written behind the last sector) is for diagnosis only: the emulator's time model does not tell whether
		RET			; the stream ended before the second index pulse (the verify read of `format` finds a damaged track)
FZ_CRCV:	DEFW	0
FZ_T1ON:	XOR	A
		LD	(FC_BUSY),A
		LD	A,09H		; BIOS: tim1on
		JP	FZ_BIOSX
; ---- ZVE2 program, MFM (System 34): gap 80, 12 x 00, C2 C2 C2 FC, gap 50; per sector 12 x 00, A1 A1 A1 FE C H R N CRC, gap 22, 12 x 00,
; A1 A1 A1 FB data CRC, gap 3; then 4E up to the next index pulse.  Bank 1: B/C loop counter and port 14H, D sector count, E gap byte;
; bank 2: C = port 10H, D'/E' control words (mark on/off), HL' fill pointer; IX = sector table.
FZ_ZVM:		EXX
		LD	DE,(FZ_CTL)
		EXX
		LD	IX,FZ_IDTAB
		LD	BC,5014H
		LD	A,(FZ_NSEC)
		LD	D,A
		LD	E,4EH
		LD	A,(FZ_W0)
		OUT	(10H),A
FZ_M2:		OUT	(C),E
FZ_PM1:		JR	FZ_M2		; first index pulse: becomes LD A,n
FZ_M3:		OUT	(C),E
		DJNZ	FZ_M3
		XOR	A
		LD	B,0BH
FZ_M4:		OUT	(14H),A
		DJNZ	FZ_M4
		EXX
		LD	C,10H
		OUT	(14H),A
		OUT	(C),D
		LD	A,0C2H
		OUT	(14H),A
		OUT	(14H),A
		OUT	(14H),A
		OUT	(C),E
		LD	A,0FCH
		OUT	(14H),A
		EXX
		LD	B,32H
FZ_M5:		OUT	(C),E
		DJNZ	FZ_M5
FZ_M6:		XOR	A
		LD	B,0BH
FZ_M7:		OUT	(14H),A
		DJNZ	FZ_M7
		EXX
		LD	C,10H
		OUT	(14H),A
		OUT	(C),D
		LD	A,0A1H
		OUT	(14H),A
		OUT	(14H),A
		OUT	(14H),A
		OUT	(C),E
		LD	A,0FEH
		OUT	(14H),A
		LD	A,(FZ_C)
		OUT	(14H),A
		LD	A,(FZ_H)
		OUT	(14H),A
		LD	A,(IX+0)
		OUT	(14H),A
		LD	A,(FZ_N)
		OUT	(14H),A
		LD	A,(IX+1)
		OUT	(14H),A
		LD	A,(IX+2)
		OUT	(14H),A
		INC	IX
		INC	IX
		INC	IX
		EXX
		LD	B,16H
FZ_M8:		OUT	(C),E
		DJNZ	FZ_M8
		XOR	A
		LD	B,0BH
FZ_M9:		OUT	(14H),A
		DJNZ	FZ_M9
		EXX
		LD	C,10H
		OUT	(14H),A
		OUT	(C),D
		LD	A,0A1H
		OUT	(14H),A
		OUT	(14H),A
		OUT	(14H),A
		OUT	(C),E
		LD	HL,FZ_FILLB
		LD	A,0FBH
		OUT	(14H),A
FZ_DMB:		LD	BC,8014H
FZ_DM1:		OUTI
FZ_DM2:		OUTI
FZ_DM3:		OUTI
		OTIR
		OUTI
		OUTI
		EXX
		LD	A,(FZ_G3)
		OUT	(C),E
		LD	B,A
		DEC	B
		DEC	B
FZ_MA:		OUT	(C),E
		DJNZ	FZ_MA
		DEC	D
		OUT	(C),E
		JP	NZ,FZ_M6
		LD	HL,0
FZ_MC:		OUT	(C),E
		INC	HL
FZ_PM2:		JR	FZ_MC		; second index pulse: becomes LD A,n
		OUT	(C),E
		LD	A,0B1H
		OUT	(10H),A		; write off
		LD	(FZ_COUNT),HL
		XOR	A
		LD	(FZ_SPIN+1),A	; releases ZVE1
		HALT
; ---- ZVE2 program, FM (IBM 3740): gap 40, 6 x 00, FC, gap 26; per sector 6 x 00, FE C H R N CRC, gap 11, 6 x 00, FB data CRC, gap 3
FZ_ZVF:		EXX
		LD	DE,(FZ_CTL)
		EXX
		LD	IX,FZ_IDTAB
		LD	BC,2814H
		LD	A,(FZ_NSEC)
		LD	D,A
		LD	E,0FFH
		LD	A,(FZ_W0)
		OUT	(10H),A
FZ_F2:		OUT	(C),E
FZ_PF1:		JR	FZ_F2
FZ_F3:		OUT	(C),E
		DJNZ	FZ_F3
		XOR	A
		LD	B,05H
FZ_F4:		OUT	(14H),A
		DJNZ	FZ_F4
		EXX
		LD	C,10H
		OUT	(14H),A
		OUT	(C),D
		LD	A,0FCH
		OUT	(14H),A
		OUT	(C),E
		EXX
		LD	B,1AH
FZ_F5:		OUT	(C),E
		DJNZ	FZ_F5
FZ_F6:		XOR	A
		LD	B,05H
FZ_F7:		OUT	(14H),A
		DJNZ	FZ_F7
		EXX
		LD	C,10H
		OUT	(14H),A
		OUT	(C),D
		LD	A,0FEH
		OUT	(14H),A
		OUT	(C),E
		LD	A,(FZ_C)
		OUT	(14H),A
		LD	A,(FZ_H)
		OUT	(14H),A
		LD	A,(IX+0)
		OUT	(14H),A
		LD	A,(FZ_N)
		OUT	(14H),A
		LD	A,(IX+1)
		OUT	(14H),A
		LD	A,(IX+2)
		OUT	(14H),A
		INC	IX
		INC	IX
		INC	IX
		EXX
		LD	B,0BH
FZ_F8:		OUT	(C),E
		DJNZ	FZ_F8
		XOR	A
		LD	B,05H
FZ_F9:		OUT	(14H),A
		DJNZ	FZ_F9
		EXX
		LD	C,10H
		OUT	(14H),A
		OUT	(C),D
		LD	A,0FBH
		OUT	(14H),A
		OUT	(C),E
		LD	HL,FZ_FILLB
FZ_DFB:		LD	BC,8014H
FZ_DF1:		OUTI
FZ_DF2:		OUTI
FZ_DF3:		OUTI
		OTIR
		OUTI
		OUTI
		EXX
		LD	A,(FZ_G3)
		OUT	(C),E
		LD	B,A
		DEC	B
		DEC	B
FZ_FA:		OUT	(C),E
		DJNZ	FZ_FA
		DEC	D
		OUT	(C),E
		JP	NZ,FZ_F6
		LD	HL,0
FZ_FC:		OUT	(C),E
		INC	HL
FZ_PF2:		JR	FZ_FC
		OUT	(C),E
		LD	A,0B1H
		OUT	(10H),A
		LD	(FZ_COUNT),HL
		XOR	A
		LD	(FZ_SPIN+1),A
		HALT
; ==== FMTRK END ====
