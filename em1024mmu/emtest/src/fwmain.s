! fwmain.s - U8001 side of EMTEST (EM1024/MMU diagnostic).  Assembler: z8kasm of
! a5120emu.  Segmented, system mode.
!
! The U880 copies the image to cell 0 of segment 0 (segment-switch test: of
! segments 0..3), writes the command into the mailbox, releases RESET16 and then
! requests the 8-bit mode (/TRQ8).  One reset = one command.  Every command ends
! in DONE: wait for the request, MSET, the U880 takes over.
!
! Segment 0:
!   0000  reset vector (FCW %C000, PC <<0>>%0100)
!   0100  code (the normal-mode routines must stay below %1000 = logical page 0)
!   1400  program status area
!   1800  mailbox
!   1F00  system stack (top %1FF0)
!   2000  free; test data
!
! Mailbox (offsets from %1800)
!   00 CMD  02 P1  04 P2  06 P3  08 P4
!   10 MAGIC (%A55A)  12 STATUS (0 running, 1 ok, 2 failed)  14 progress
!   16 unexpected trap (PSA offset, 0 = none)
!   20 results (32 words)
!   60 first failure: 60 segment/index, 62 offset, 64 expected, 66 found,
!      68 number of failures, 6A sub step (at the end: that of the first failure),
!      6C sub step of the first failure
!
! Mapper special I/O: SOUT = mapper register, SIN = fault word (any address).

  SEG
  ORG <<0>>%0000
  DW %0000,%C000,%0000,%0100

  ORG <<0>>%0100
START:
  LDL RR14,#<<0>>%1FF0
  CLR R0
  LDCTL PSAPSEG,R0
  LD R0,#%1400
  LDCTL PSAPOFF,R0
  LD R0,#%A55A
  LD <<0>>%1810,R0
  CLR R0
  LD <<0>>%1812,R0
  LD <<0>>%1816,R0
  LD <<0>>%1868,R0
  LD <<0>>%186A,R0
  LD R0,<<0>>%1800
  CP R0,#1
  JP EQ,CALIVE
  CP R0,#2
  JP EQ,CIOREG
  CP R0,#3
  JP EQ,CSEGM
  CP R0,#4
  JP EQ,CFETCH
  CP R0,#5
  JP EQ,CVI
  CP R0,#6
  JP EQ,CINT16
  CP R0,#7
  JP EQ,CNVI
  CP R0,#8
  JP EQ,CSTOP
  CP R0,#9
  JP EQ,CMARCH
  CP R0,#10
  JP EQ,CBYTES
  CP R0,#11
  JP EQ,CSCOPE
  CP R0,#12
  JP EQ,CRUN
  CP R0,#13
  JP EQ,CMMUON
  CP R0,#14
  JP EQ,CWIN
  CP R0,#15
  JP EQ,CMAP
  CP R0,#16
  JP EQ,CPROT
  CP R0,#17
  JP EQ,CMAPRST
  CP R0,#18
  JP EQ,CMEGA
  JP FAILED

! --- end of a command -----------------------------------------------------------
OK:
  LD R0,#1
  LD <<0>>%1812,R0
  JP DONE
FAILED:
  LD R0,#2
  LD <<0>>%1812,R0
DONE:
  MBIT                       ! S = 1: uI high = no request yet
  JR MI,DONE
  MSET                       ! TREN -> BUSRQ -> BUSAK -> 8-bit mode
DONE9:
  JR DONE9

! record a failure: RR6 = place, R4 = expected, R5 = found
NOTENE:                      ! only when the comparison before it failed
  RET EQ
NOTE:
  PUSH @RR14,R0
  LD R0,<<0>>%1868
  CP R0,#0
  JR NE,NOTE1
  LD <<0>>%1860,R6
  LD <<0>>%1862,R7
  LD <<0>>%1864,R4
  LD <<0>>%1866,R5
  LD R0,<<0>>%186A
  LD <<0>>%186C,R0
  CLR R0
NOTE1:
  INC R0,#1
  JR NE,NOTE2
  DEC R0,#1                  ! the counter saturates
NOTE2:
  LD <<0>>%1868,R0
  POP R0,@RR14
  RET

VERDICT:
  LD R0,<<0>>%1868
  CP R0,#0
  JP EQ,OK
  LD R0,<<0>>%186C           ! report the sub step of the first failure
  LD <<0>>%186A,R0
  JP FAILED

! --- 1: alive -------------------------------------------------------------------
CALIVE:
  LDCTL R0,FCW
  LD <<0>>%1820,R0           ! expected %C0xx
  CLR R1
  LD R2,#100
AL1:
  ADD R1,R2
  DJNZ R2,AL1
  LD <<0>>%1822,R1           ! %13BA
  LD R3,#1234
  MULT RR2,#567
  LDL <<0>>%1824,RR2         ! %000AAD1E
  ! every word register once with a walking pattern, sum must come out
  LD R0,#%0001
  LD R1,#%0002
  LD R2,#%0004
  LD R3,#%0008
  LD R4,#%0010
  LD R5,#%0020
  LD R6,#%0040
  LD R7,#%0080
  LD R8,#%0100
  LD R9,#%0200
  LD R10,#%0400
  LD R11,#%0800
  LD R12,#%1000
  LD R13,#%2000
  ADD R0,R1
  ADD R0,R2
  ADD R0,R3
  ADD R0,R4
  ADD R0,R5
  ADD R0,R6
  ADD R0,R7
  ADD R0,R8
  ADD R0,R9
  ADD R0,R10
  ADD R0,R11
  ADD R0,R12
  ADD R0,R13
  LD <<0>>%1828,R0           ! %3FFF
  JP OK

! --- 2: A33/A35 (standard I/O, AD7) and status-8 --------------------------------
CIOREG:
  LD R0,<<0>>%1802           ! P1: A35 (high) / A33 (low)
  OUT %0080,R0
  IN R1,%0080                ! status-8 in the upper half
  LD <<0>>%1820,R1
  JP OK

! --- 3: segment switch, three modes ---------------------------------------------
! P1 = number of segments of the board (4 or 16).  The image lies in segments 0..3.
CSEGM:
  LD R1,#%A001               ! mode 0: segment = A33 bits 5, 6
  LD R0,#%0020
  OUT %0080,R0
  LD <<0>>%1E00,R1
  LD R1,#%A002
  LD R0,#%0040
  OUT %0080,R0
  LD <<0>>%1E00,R1
  LD R1,#%A003
  LD R0,#%0060
  OUT %0080,R0
  LD <<0>>%1E00,R1
  LD R0,#%0080               ! mode 1: SG0 = INSTR, SG1 = N/S
  OUT %0080,R0
  LD R2,<<0>>%1E10           ! system data    -> segment 0
  LDR R3,<<0>>%1E10          ! system program -> segment 1
  LDL RR12,#BACK
  LD R0,#%8000               ! normal mode, segmented
  LDCTL FCW,R0
  LD R4,<<0>>%1E10           ! normal data    -> segment 2
  LDR R5,<<0>>%1E10          ! normal program -> segment 3
  LD R6,#%B222
  LD <<0>>%1E02,R6           ! -> segment 2
  SC #1
BACK:
  LD R0,#%00C0               ! mode 2: SG0..SG3 = SN0..SN3
  OUT %0080,R0
  LD <<0>>%1820,R2
  LD <<0>>%1822,R3
  LD <<0>>%1824,R4
  LD <<0>>%1826,R5
  LD R1,#%C001               ! word %C0ss into cell %1E04 of segment ss
  LD R2,#%0100
  LD R3,#%1E04
  LD R4,<<0>>%1802
  DEC R4,#1
SG2:
  LD @RR2,R1
  INC R1,#1
  ADD R2,#%0100
  DJNZ R4,SG2
  LD R0,<<0>>%1802
  CP R0,#4
  JR NE,SG3
  LD R1,#%C005               ! EM256: segment 5 is segment 1 (SN2 ignored)
  LD <<5>>%1E06,R1
SG3:
  CLR R0
  OUT %0080,R0
  JP OK

! --- 4: instruction fetch from every segment ------------------------------------
! P1 = number of segments.  A stub "LD R2,#%F0ss; RET" is written to <<ss>>%1E10.
CFETCH:
  LD R0,#%00C0
  OUT %0080,R0
  LD R4,#1
FE1:
  LD R2,R4
  SLL R2,#8
  LD R3,#%1E10
  LD R0,#%2102               ! LD R2,#imm
  LD @RR2,R0
  INC R3,#2
  LD R0,#%F000
  OR R0,R4
  LD @RR2,R0
  INC R3,#2
  LD R0,#%9E08               ! RET
  LD @RR2,R0
  INC R4,#1
  CP R4,<<0>>%1802
  JR ULT,FE1
  LD R4,#1
FE2:
  LD R6,R4
  SLL R6,#8
  LD R7,#%1E10
  CLR R2
  CALL @RR6
  LD R0,#%F000
  OR R0,R4
  CP R2,R0
  JR EQ,FE3
  LD R5,R2
  LD R2,R4
  LD R4,R0
  CALR NOTE
  LD R4,R2
FE3:
  INC R4,#1
  CP R4,<<0>>%1802
  JR ULT,FE2
  CLR R0
  OUT %0080,R0
  JP VERDICT

! --- 5: two vectored interrupts from the U880 -----------------------------------
CVI:
  CLR R9
  LD <<0>>%1820,R9
  EI VI
VW:
  LD R0,<<0>>%1820
  CP R0,#2
  JR ULT,VW
  DI VI
  JP OK

! --- 6: INT-16 to the U880 (A33 bit 4) ------------------------------------------
CINT16:
  LD R0,#%0010
  OUT %0080,R0
I16W:
  MBIT
  JR MI,I16W
  CLR R0
  OUT %0080,R0
  JP OK

! --- 7: single step counter A53 -> NVI ------------------------------------------
CNVI:
  CLR R0
  LD <<0>>%1820,R0           ! 20: stack accesses until NVI
  LD <<0>>%1822,R0           ! 22: number of NVI in part b
  LD <<0>>%1824,R0           ! 24: part in which the last NVI came
  LD <<0>>%1828,R0           ! 28: preamble
  LDL RR12,RR14
  CLR R7                     ! preamble: bring the counter into the loaded state
  CLR R4
  EI NVI
NV0:
  INC R4,#1
  PUSH @RR14,R4
  CP R4,#20
  JR ULT,NV0
NVA:
  LDL RR14,RR12
  EI NVI
  LD R7,#1                   ! a) without A33 bit 3: never
  CLR R4
NV1:
  INC R4,#1
  PUSH @RR14,R4
  CP R4,#20
  JR ULT,NV1
  LDL RR14,RR12
  LD R7,#2                   ! b) with A33 bit 3
  LD R0,#%0008
  OUT %0080,R0
  CLR R4
NV2:
  INC R4,#1
  PUSH @RR14,R4
  CP R4,#40
  JR ULT,NV2
  DI NVI
  CLR R0
  OUT %0080,R0
  LDL RR14,RR12
  LD R0,#%FFFF
  LD <<0>>%1820,R0
  JP OK

NVIH:
  CP R7,#0
  JR NE,NVH1
  SET R4,#15
  LD <<0>>%1828,R4
  JP NVA
NVH1:
  CLR R0
  OUT %0080,R0
  LD <<0>>%1820,R4
  LD R0,<<0>>%1822
  INC R0,#1
  LD <<0>>%1822,R0
  LD <<0>>%1824,R7
  LDL RR14,RR12
  DI NVI
  JP OK

VIH:                         ! identifier: status-8 (high) | vector (low)
  LD R10,@RR14
  LD R11,<<0>>%1820
  ADD R11,R11
  LD <<0>>%1822(R11),R10
  LD R11,<<0>>%1820
  INC R11,#1
  LD <<0>>%1820,R11
  IRET

! --- 8: counter in A35 (STOP test) ----------------------------------------------
CSTOP:
  CLR R5
ST1:
  INC R5,#1
  LDB RH6,RL5
  CLRB RL6
  OUT %0080,R6
  MBIT
  JR MI,ST1
  JP OK

! --- 9: March C- over whole segments, word wide ---------------------------------
! P1 = first segment, P2 = last segment, P3 = first offset in segment %00,
! P4 = background pattern.  A35 shows element (high nibble) and segment.
CMARCH:
  LD R0,#%00C0
  OUT %0080,R0
  CLR R13                    ! element 0..5
MEL:
  LD R1,<<0>>%1808           ! background
  LD R2,R1                   ! R2 = expected, R3 = new
  LD R3,R1
  CP R13,#1
  JR EQ,MINV3
  CP R13,#3
  JR EQ,MINV3
  CP R13,#2
  JR EQ,MINV2
  CP R13,#4
  JR EQ,MINV2
  JR MGO
MINV3:
  COM R3
  JR MGO
MINV2:
  COM R2
MGO:
  LD R8,<<0>>%1802           ! segment
  CP R13,#3
  JR EQ,MDST
  CP R13,#4
  JR NE,MSEG
MDST:
  LD R8,<<0>>%1804
MSEG:
  LD R0,R13
  SLL R0,#4
  OR R0,R8
  SLL R0,#8
  OR R0,#%00C0
  OUT %0080,R0
  LD R6,R8
  SLL R6,#8
  CLR R9                     ! R9 = lowest offset of this segment
  CP R8,#0
  JR NE,MSEL
  LD R9,<<0>>%1806
MSEL:
  CP R13,#0
  JR EQ,MW0
  CP R13,#3
  JR EQ,MDN
  CP R13,#4
  JR EQ,MDN
  CP R13,#5
  JR EQ,MR5
  LD R7,R9                   ! elements 1, 2: up (r expected, w new)
MUP:
  LD R5,@RR6
  CP R5,R2
  JR NE,MUPE
MUP1:
  LD @RR6,R3
  INC R7,#2
  JR NZ,MUP
  JP MNEXT
MUPE:
  LD R4,R2
  CALR NOTE
  JR MUP1
MW0:
  LD R7,R9                   ! element 0: up (w)
MW1:
  LD @RR6,R3
  INC R7,#2
  JR NZ,MW1
  JP MNEXT
MR5:
  LD R7,R9                   ! element 5: up (r)
MR6:
  LD R5,@RR6
  CP R5,R2
  JR NE,MR6E
MR7:
  INC R7,#2
  JR NZ,MR6
  JP MNEXT
MR6E:
  LD R4,R2
  CALR NOTE
  JR MR7
MDN:
  LD R7,#%FFFE               ! elements 3, 4: down (r expected, w new)
MDN1:
  LD R5,@RR6
  CP R5,R2
  JR NE,MDNE
MDN2:
  LD @RR6,R3
  CP R7,R9
  JR EQ,MNEXT
  DEC R7,#2
  JR MDN1
MDNE:
  LD R4,R2
  CALR NOTE
  JR MDN2
MNEXT:
  CP R13,#3
  JR EQ,MNDN
  CP R13,#4
  JR EQ,MNDN
  INC R8,#1
  CP R8,<<0>>%1804
  JP ULE,MSEG
  JR MENDE
MNDN:
  CP R8,<<0>>%1802
  JR EQ,MENDE
  DEC R8,#1
  JP MSEG
MENDE:
  INC R13,#1
  LD <<0>>%1814,R13
  CP R13,#6
  JP ULT,MEL
  CLR R0
  OUT %0080,R0
  JP VERDICT

! --- 10: byte and word accesses -------------------------------------------------
! P1 = number of segments.  Uses cells %4000..%4003 of every segment.
CBYTES:
  LD R0,#%00C0
  OUT %0080,R0
  CLR R8
BY1:
  LD R6,R8
  SLL R6,#8
  LD R7,#%4000
  LD R4,#%1122
  LD @RR6,R4
  LDB RL0,#%A5
  LDB @RR6,RL0               ! even byte = high half
  LD R5,@RR6
  LD R4,#%A522
  CP R5,R4
  CALR NOTENE
  INC R7,#1
  LDB RL0,#%3C
  LDB @RR6,RL0               ! odd byte = low half
  DEC R7,#1
  LD R5,@RR6
  LD R4,#%A53C
  CP R5,R4
  CALR NOTENE
  CLR R5
  LDB RL5,@RR6               ! read even byte
  LD R4,#%00A5
  CP R5,R4
  CALR NOTENE
  INC R7,#1
  CLR R5
  LDB RL5,@RR6               ! read odd byte
  LD R4,#%003C
  CP R5,R4
  CALR NOTENE
  INC R8,#1
  CP R8,<<0>>%1802
  JR ULT,BY1
  CLR R0
  OUT %0080,R0
  JP VERDICT

! --- 11: oscilloscope loop M-D --------------------------------------------------
CSCOPE:
  LD R1,#%0000
  LD <<0>>%2000,R1
  LD R1,#%FFFF
  LD <<0>>%2002,R1
SC1:
  LD R1,<<0>>%2000
  LD R2,<<0>>%2002
  IN R3,%0080
  MBIT
  JR MI,SC1
  JP OK

! --- 12: run loop (LED RUN) -----------------------------------------------------
CRUN:
  LD R1,<<0>>%2000
  MBIT
  JR MI,CRUN
  JP OK

! --- 13: switch MAPEN on and leave it (LED MMU) ---------------------------------
! With MAPEN the system mode goes through the map too (SEGSEL, MAPACT): the pages of
! this program, code and data (mailbox, stack), need their entries first.
CMMUON:
  CALR CODEMAP
  LD R0,#%0010
  SOUT %0000,R0
  JP OK

! --- table window helpers -------------------------------------------------------
! R1 = index 0..8191 (context 4, I/D 1, segment 4, page 4) -> RR2 = window address;
! loads the context into the mapper register (MAPEN = PROTEN = 0).
ENTADR:
  LD R2,R1
  SRL R2,#9
  SOUT %0000,R2
  LD R2,R1
  SRL R2,#4
  AND R2,#15
  ADD R2,#64
  SLL R2,#8
  LD R3,R1
  AND R3,#15
  SLL R3,#12
  BIT R1,#8
  JR Z,ENT1
  SET R3,#11
ENT1:
  RET

! R1 = index -> R4 = address dependent pattern (unique for every index)
PATT:
  LD R4,R1
  LD R5,R1
  SLL R5,#8
  XOR R4,R5
  XOR R4,#%5A3C
  RET

! --- 14: table window as memory -------------------------------------------------
CWIN:
  LD R0,#1
  LD <<0>>%186A,R0           ! sub step 1: data lines, walking one and zero
  CLR R1
  CALR ENTADR
  LD R4,#1
WD1:
  LD @RR2,R4
  LD R5,@RR2
  CP R5,R4
  JP NE,WBAD1
  COM R4
  LD @RR2,R4
  LD R5,@RR2
  CP R5,R4
  JP NE,WBAD1
  COM R4
  SLL R4,#1
  JR NZ,WD1
  LD R0,#2
  LD <<0>>%186A,R0           ! sub step 2: byte accesses (even = page, odd = prot)
  LD R4,#%1234
  LD @RR2,R4
  LDB RL0,#%AB
  LDB @RR2,RL0
  LD R4,#%AB34
  LD R5,@RR2
  CP R5,R4
  JP NE,WBAD1
  INC R3,#1
  LDB RL0,#%CD
  LDB @RR2,RL0
  DEC R3,#1
  LD R4,#%ABCD
  LD R5,@RR2
  CP R5,R4
  JP NE,WBAD1
  CLR R5
  LDB RL5,@RR2
  LD R4,#%00AB
  CP R5,R4
  JP NE,WBAD1
  INC R3,#1
  CLR R5
  LDB RL5,@RR2
  LD R4,#%00CD
  CP R5,R4
  JP NE,WBAD1
  LD R0,#3
  LD <<0>>%186A,R0           ! sub step 3: the 13 index lines
  CLR R1
  CALR ENTADR
  LD R4,#%A5C3
  LD @RR2,R4
  LD R8,#1
WA1:
  LD R1,R8
  CALR ENTADR
  CALR PATT
  LD @RR2,R4
  SLL R8,#1
  CP R8,#%2000
  JR ULT,WA1
  CLR R1
  CALR ENTADR
  LD R5,@RR2
  LD R4,#%A5C3
  CP R5,R4
  JP NE,WBAD1
  LD R8,#1
WA2:
  LD R1,R8
  CALR ENTADR
  CALR PATT
  LD R5,@RR2
  CP R5,R4
  JP NE,WBAD1
  SLL R8,#1
  CP R8,#%2000
  JR ULT,WA2
  LD R0,#4
  LD <<0>>%186A,R0           ! sub step 4: all 8192 entries, pattern and inverse
  CLR R9
WP0:
  CLR R1
WP1:
  CALR ENTADR
  CALR PATT
  XOR R4,R9
  LD @RR2,R4
  INC R1,#1
  CP R1,#8192
  JR ULT,WP1
  CLR R1
WP2:
  CALR ENTADR
  CALR PATT
  XOR R4,R9
  LD R5,@RR2
  CP R5,R4
  JR EQ,WP3
  LD R6,R1
  CLR R7
  CALR NOTE
WP3:
  INC R1,#1
  CP R1,#8192
  JR ULT,WP2
  CP R9,#0
  JR NE,WP4
  LD R9,#%FFFF
  JR WP0
WP4:
  CALR CLRTAB
  JP VERDICT
WBAD1:
  LD R6,R1
  CLR R7
  CALR NOTE
  JP FAILED

! all 8192 entries invalid (page 0, no access bits), register 0
CLRTAB:
  CLR R1
CT1:
  CALR ENTADR
  CLR R4
  LD @RR2,R4
  INC R1,#1
  CP R1,#8192
  JR ULT,CT1
  CLR R0
  SOUT %0000,R0
  RET

! identity entries for the pages of this program (segment 0, pages 0 and 1) in every
! context, program space (V) and data space (V + W: mailbox, variables, stack)
CODEMAP:
  LD R8,#0
CM1:
  LD R1,R8
  SLL R1,#9
  SET R1,#8                  ! I space
  CALR ENTADR
  LD R4,#%0001               ! physical page 0, V
  LD @RR2,R4
  LD R1,R8
  SLL R1,#9
  OR R1,#%0101
  CALR ENTADR
  LD R4,#%0101               ! physical page 1, V
  LD @RR2,R4
  LD R1,R8
  SLL R1,#9                  ! D space
  CALR ENTADR
  LD R4,#%0003
  LD @RR2,R4
  LD R1,R8
  SLL R1,#9
  OR R1,#1
  CALR ENTADR
  LD R4,#%0103
  LD @RR2,R4
  INC R8,#1
  CP R8,#16
  JR ULT,CM1
  RET

! logical page R10 (segment * 16 + page), context R11 -> R1 = index of the D entry
DIDX:
  LD R1,R11
  SLL R1,#9
  OR R1,R10
  RET

! R10 = logical page -> RR6 = logical address %x234 in it
LADR:
  LD R6,R10
  SRL R6,#4
  SLL R6,#8
  LD R7,R10
  AND R7,#15
  SLL R7,#12
  OR R7,#%0234
  RET

! R12 = physical page -> RR6 = physical address %x234 (system mode, mode 2)
PADR:
  LD R6,R12
  SRL R6,#4
  SLL R6,#8
  LD R7,R12
  AND R7,#15
  SLL R7,#12
  OR R7,#%0234
  RET

! --- 15: mapping of all 256 logical pages in all 16 contexts --------------------
CMAP:
  CALR CLRTAB
  CALR CODEMAP
  LD R0,#%00C0
  OUT %0080,R0
  LD R0,#1
  LD <<0>>%186A,R0           ! sub step 1: D space, every page, every context
  CLR R11
MP1:
  LD R0,R11
  SLL R0,#8
  OR R0,#%00C0
  OUT %0080,R0               ! progress: context
  CLR R10
MP2:
  LD R12,R10                 ! physical page = (L*7 + ctx*16 + %13) mod 256
  SLL R12,#3
  SUB R12,R10
  LD R0,R11
  SLL R0,#4
  ADD R12,R0
  ADD R12,#%13
  AND R12,#%00FF
  CP R12,#2                  ! physical pages 0, 1 hold code, mailbox, stack
  JR UGE,MP3
  SET R12,#7
MP3:
  CALR PADR
  CLR R4
  LD @RR6,R4                 ! target cell of physical page := 0 (unmapped)
  CALR DIDX
  CALR ENTADR
  LD R4,R12
  SLL R4,#8
  OR R4,#%0003               ! V + W
  LD @RR2,R4
  LD R9,R10                  ! marker
  SLL R9,#8
  LD R0,R11
  SLL R0,#4
  OR R9,R0
  OR R9,#5
  CALR LADR
  LD R0,#%0010
  OR R0,R11
  SOUT %0000,R0              ! MAPEN, context
  LDL RR12,#MP4
  ! RR12 is now the way back; the physical page is computed again below
  LD R0,#%8000
  LDCTL FCW,R0               ! --- normal mode: mapped
  LD @RR6,R9
  LD R8,@RR6
  SC #2
MP4:
  SOUT %0000,R11             ! MAPEN off
  LD R12,R10
  SLL R12,#3
  SUB R12,R10
  LD R0,R11
  SLL R0,#4
  ADD R12,R0
  ADD R12,#%13
  AND R12,#%00FF
  CP R12,#2
  JR UGE,MP5
  SET R12,#7
MP5:
  CP R8,R9                   ! read back through the map
  JR EQ,MP6
  LD R6,R11
  LD R7,R10
  LD R4,R9
  LD R5,R8
  CALR NOTE
MP6:
  CALR PADR                  ! the word must lie in the physical page
  LD R5,@RR6
  CP R5,R9
  JR EQ,MP7
  LD R4,R9
  LD R6,R11
  LD R7,R10
  CALR NOTE
MP7:
  CALR DIDX
  CALR ENTADR
  CLR R4
  CP R10,#2                  ! pages 0 and 1 of segment 0: identity again, see CODEMAP
  JR UGE,MP7A
  LD R4,R10
  SLL R4,#8
  OR R4,#%0003
MP7A:
  LD @RR2,R4
  INC R10,#1
  CP R10,#256
  JP ULT,MP2
  INC R11,#1
  CP R11,#16
  JP ULT,MP1
  ! sub step 2: program and data space of one logical page are separate
  LD R0,#2
  LD <<0>>%186A,R0
  CLR R0
  SOUT %0000,R0
  LD R0,#%00C0
  OUT %0080,R0
  LD R4,#%1111
  LD <<4>>%2100,R4           ! physical page %42
  LD R4,#%2222
  LD <<5>>%3100,R4           ! physical page %53
  CLR R4
  LD <<0>>%2100,R4
  LD R1,#%0102               ! context 0, I, segment 0, page 2
  CALR ENTADR
  LD R4,#%4201               ! page %42 -> cell <<4>>%2100
  LD @RR2,R4
  LD R1,#%0002               ! context 0, D, segment 0, page 2
  CALR ENTADR
  LD R4,#%5303               ! page %53 -> cell <<5>>%3100
  LD @RR2,R4
  LD R0,#%0010
  SOUT %0000,R0
  LDL RR12,#MP8
  LD R0,#%8000
  LDCTL FCW,R0
  LD R8,<<0>>%2100           ! data space    -> page %53
  LDR R9,<<0>>%2100          ! program space -> page %42
  SC #3
MP8:
  ! sub steps 3, 4: MAPEN in system mode: data and program space of segment 0 are mapped
  LD R10,<<0>>%2100          ! data space    -> page %53 (0: the logical cell, not mapped)
  LDR R11,<<0>>%2100         ! program space -> page %42
  CLR R0
  SOUT %0000,R0
  LD R6,#0
  LD R7,#%2100
  LD R4,#%2222
  LD R5,R8
  CP R5,R4
  CALR NOTENE
  LD R4,#%1111
  LD R5,R9
  CP R5,R4
  CALR NOTENE
  LD R0,#3
  LD <<0>>%186A,R0
  LD R4,#%2222
  LD R5,R10
  CP R5,R4
  CALR NOTENE
  LD R0,#4
  LD <<0>>%186A,R0
  LD R4,#%1111
  LD R5,R11
  CP R5,R4
  CALR NOTENE
  ! sub steps 5, 6: program and data space of the segments 1..15 in system mode.  The
  ! entries (I and D, segment, page 1) point to page %01, where the routine returns
  ! %0ACE; without the map the routine of the segment itself returns %F000 + segment.
  LD R0,#5
  LD <<0>>%186A,R0
  LD R10,#0
  LD R9,#%0ACE
  CALR STUB
  LD R10,#1
MF1:
  LD R9,#%F000
  OR R9,R10
  CALR STUB
  LD R1,R10
  SLL R1,#4
  OR R1,#%0101               ! context 0, I, segment R10, page 1
  CALR ENTADR
  LD R4,#%0101
  LD @RR2,R4
  LD R1,R10
  SLL R1,#4
  OR R1,#1                   ! context 0, D, segment R10, page 1
  CALR ENTADR
  LD R4,#%0103
  LD @RR2,R4
  LD R0,#%0010
  SOUT %0000,R0
  LD R6,R10
  SLL R6,#8
  LD R7,#%1E10
  CLR R2
  CALL @RR6
  INC R7,#2
  LD R11,@RR6                ! the constant of the routine, read as data
  CLR R0
  SOUT %0000,R0
  LD R0,#5
  LD <<0>>%186A,R0
  LD R5,R2
  LD R4,#%0ACE
  LD R6,R10
  LD R7,#%1E10
  CP R5,R4
  CALR NOTENE
  LD R0,#6
  LD <<0>>%186A,R0
  LD R5,R11
  LD R4,#%0ACE
  LD R6,R10
  LD R7,#%1E12
  CP R5,R4
  CALR NOTENE
  INC R10,#1
  CP R10,#16
  JR ULT,MF1
  CALR CLRTAB
  CLR R0
  OUT %0080,R0
  JP VERDICT

! routine "LD R2,#R9 / RET" at %1E10 of segment R10 (written unmapped)
STUB:
  LD R6,R10
  SLL R6,#8
  LD R7,#%1E10
  LD R0,#%2102               ! LD R2,#imm
  LD @RR6,R0
  INC R7,#2
  LD @RR6,R9
  INC R7,#2
  LD R0,#%9E08               ! RET
  LD @RR6,R0
  RET

! --- 17: RESET16 must have cleared the mapper register --------------------------
! The U880 runs command 13 (MAPEN on), resets and starts this one.  A normal mode
! write to page %02 must go to the logical cell, not through the (prepared) map.
CMAPRST:
  LD R0,#%00C0
  OUT %0080,R0
  ! prepare the map without writing the mapper register (context 0 = after reset).  If
  ! MAPEN survived, this program itself runs through the map: identity entries first.
  LD R2,#%4000
  LD R3,#%0800               ! context 0, I, segment 0, page 0
  LD R4,#%0001
  LD @RR2,R4
  LD R3,#%1800               ! context 0, I, segment 0, page 1
  LD R4,#%0101
  LD @RR2,R4
  LD R3,#%1000               ! context 0, D, segment 0, page 1: variables, stack
  LD R4,#%0103
  LD @RR2,R4
  LD R3,#%2000               ! context 0, D, segment 0, page 2
  LD R4,#%0203
  LD @RR2,R4
  LD R2,#%4500
  LD R3,#%3000               ! context 0, D, segment 5, page 3
  LD R4,#%5303
  LD @RR2,R4
  CLR R9
  LD <<0>>%2234,R9
  LD <<5>>%3234,R9
  LD R2,#%4000
  LD R3,#%2000               ! now (D, segment 0, page 2) leads to segment 5
  LD @RR2,R4
  LDL RR12,#MR1
  LD R0,#%8000
  LDCTL FCW,R0
  LD R9,#%7E57
  LD <<0>>%2234,R9
  SC #4
MR1:
  CLR R0
  SOUT %0000,R0              ! MAPEN off: read the cells themselves
  LD R9,<<5>>%3234           ! here it lands when MAPEN survived the reset
  LD R8,<<0>>%2234
  LD R6,#0
  LD R7,#%2234
  LD R4,#%7E57
  LD R5,R8
  CP R5,R4
  CALR NOTENE
  CLR R4
  LD R3,#%2000
  LD @RR2,R4
  CLR R0
  OUT %0080,R0
  JP VERDICT

! --- 18: every physical page through the mapper ----------------------------------
! P1 = pages (256 or 1024), P2 = step through a page.  Normal entries at logical
! <<0>>%8000 (context 0, D, page 8).  Pages 0 and 1 of every megabyte are left out:
! with a dead MA20/MA21 they would be the program itself.  Results 20..26: what
! page 2 of megabyte 0..3 holds (the marks the U880 wrote through B0H).  Then all
! pages are written, then all are read: the value names page and offset.
CMEGA:
  CALR CLRTAB
  CALR CODEMAP
  LD R8,#2
  LD R11,#%1820
ME1A:
  CALR MAPP
  LD R5,<<0>>%8000
  CLR R2
  LD R3,R11
  LD @RR2,R5
  INC R11,#2
  ADD R8,#%0100
  CP R8,#%0402
  JR ULT,ME1A
  CLR R10                    ! pass: 0 write, 1 read
MGP:
  CLR R8                     ! physical page
MG1:
  LD R0,R8
  AND R0,#%00FF
  CP R0,#2
  JR ULT,MG5
  CALR MAPP
  LD R9,R8                   ! seed, different for every page
  SLL R9,#8
  XOR R9,R8
  XOR R9,#%5A3C
  CLR R6
  LD R7,#%8000
MG2:
  LD R4,R7
  XOR R4,R9
  CP R10,#0
  JR NE,MG3
  LD @RR6,R4
  JR MG4
MG3:
  LD R5,@RR6
  CP R5,R4
  JR EQ,MG4
  LD R6,R8                   ! place: page, address in the window
  CALR NOTE
  CLR R6
MG4:
  ADD R7,<<0>>%1804
  CP R7,#%9000
  JR ULT,MG2
MG5:
  INC R8,#1
  CP R8,<<0>>%1802
  JR ULT,MG1
  INC R10,#1
  CP R10,#2
  JR ULT,MGP
  CALR CLRTAB                ! also MAPEN off
  JP VERDICT

! R8 = physical page (10 bit) -> entry of logical page 8, MAPEN on.  Bits 8 and 9
! of the page number are bits 3 and 4 of the protection byte.
MAPP:
  LD R1,#8
  CALR ENTADR
  LD R4,R8
  SLL R4,#8
  LD R5,R8
  SRL R5,#5
  AND R5,#%0018
  OR R4,R5
  OR R4,#%0003
  LD @RR2,R4
  LD R0,#%0010
  SOUT %0000,R0
  RET

! --- 16: protection -------------------------------------------------------------
! Results: 20 number of traps, 22 fault word of the last trap.
! A case table drives one access each: logical page, protection, operation,
! mode, expected trap, expected fault word.  Physical page of every case: %53.
CPROT:
  CALR CLRTAB
  CALR CODEMAP
  LD R0,#%00C0
  OUT %0080,R0
  CLR R11                    ! context 0
  LDL RR2,#CASES
  LDL <<0>>%1840,RR2
PR1:
  LDL RR2,<<0>>%1840
  LD R10,@RR2                ! logical page
  CP R10,#%FFFF
  JP EQ,PREND
  INC R3,#2
  LD R9,@RR2                 ! protection bits
  INC R3,#2
  LD R8,@RR2                 ! operation: low byte 0 read, 1 write, 2 program read
  LD <<0>>%1848,R8           ! 0100H = stay in system mode, 0200H = PROTEN off
  AND R8,#%00FF
  INC R3,#2
  LD R4,@RR2
  LD <<0>>%1844,R4           ! expected number of traps
  INC R3,#2
  LD R4,@RR2
  LD <<0>>%1846,R4           ! expected fault word
  INC R3,#2
  LDL <<0>>%1840,RR2
  LD R4,<<0>>%186A
  INC R4,#1
  LD <<0>>%186A,R4           ! sub step = number of the case
  CLR R4
  LD <<0>>%1820,R4
  LD <<0>>%1822,R4
  ! the physical cell
  LD R4,#%C0DE
  LD <<5>>%3234,R4
  ! the entry under test (program space for operation 2)
  CALR DIDX
  CP R8,#2
  JR NE,PR2
  SET R1,#8
PR2:
  CALR ENTADR
  LD R4,#%5300
  OR R4,R9
  LD @RR2,R4
  CALR LADR                  ! RR6 = logical address
  LD R0,#%0050               ! MAPEN + PROTEN
  LD R2,<<0>>%1848
  BIT R2,#9
  JR Z,PR3
  LD R0,#%0010               ! MAPEN only
PR3:
  SOUT %0000,R0
  LD R9,#%BEEF               ! value written
  CLR R5
  LDL RR12,#PR7
  BIT R2,#8
  JR NZ,PRSYS
  LD R0,#%8000
  LDCTL FCW,R0               ! --- normal mode
PRSYS:
  CP R8,#1
  JR EQ,PRW
  CP R8,#2
  JR EQ,PRI
  LD R5,@RR6
  JR PRE
PRW:
  LD @RR6,R9
  JR PRE
PRI:
  LDR R5,<<0>>%3234          ! only used with logical page %03
PRE:
  NOP
  BIT R2,#8
  JR NZ,PR7
  SC #5
PR7:
  CLR R0
  SOUT %0000,R0
  ! count and fault word
  LD R4,<<0>>%1844
  LD R5,<<0>>%1820
  LD R6,<<0>>%186A
  CLR R7
  CP R5,R4
  CALR NOTENE
  LD R4,<<0>>%1844
  CP R4,#0
  JR EQ,PR8
  LD R4,<<0>>%1846
  LD R5,<<0>>%1822
  LD R7,#1
  CP R5,R4
  CALR NOTENE
PR8:
  ! memory effect of a write: a blocked one leaves %C0DE in the
  ! cell; an allowed one and a pure warning (V and W set) write %BEEF
  LD R2,<<0>>%1848
  CP R2,#1
  JR EQ,PR8A
  CP R2,#%0101
  JR EQ,PR8A
  CP R2,#%0201
  JR NE,PR9
PR8A:
  LD R4,#%BEEF
  LD R2,<<0>>%1844
  CP R2,#0
  JR EQ,PR10
  LD R2,<<0>>%1846
  AND R2,#%1800              ! PV, PW
  CP R2,#%1800
  JR EQ,PR10
  LD R4,#%C0DE
PR10:
  LD R5,<<5>>%3234
  LD R6,<<0>>%186A
  LD R7,#2
  CP R5,R4
  CALR NOTENE
PR9:
  ! invalidate the entries again (data and program space)
  CALR DIDX
  CALR ENTADR
  CLR R4
  LD @RR2,R4
  SET R1,#8
  CALR ENTADR
  LD @RR2,R4
  CLR R0
  SOUT %0000,R0
  JP PR1
PREND:
  CALR CLRTAB
  CLR R0
  OUT %0080,R0
  JP VERDICT

! segment trap: count, keep the fault word, return behind the instruction
SEGTH:
  PUSH @RR14,R4
  SIN R4,%0000
  LD <<0>>%1822,R4
  LD R4,<<0>>%1820
  INC R4,#1
  LD <<0>>%1820,R4
  POP R4,@RR14
  CP R4,#0
  IRET

! case table: logical page, prot (V=1 W=2 X=4), operation, traps, fault word
! fault word: %0100 always, %0200 read, %0400 program space,
!             %0800 V, %1000 W, %2000 X; low byte = logical page
CASES:
  DW %0011,%0003,%0001,0,0
  DW %0011,%0003,%0000,0,0
  DW %0022,%0001,%0000,0,0
  DW %0022,%0001,%0001,1,%0922
  DW %0044,%0000,%0000,1,%0344
  DW %0044,%0000,%0001,1,%0144
  DW %0088,%0007,%0001,1,%3988
  DW %0088,%0007,%0000,1,%3B88
  DW %005A,%0002,%0001,1,%115A
  DW %00A5,%0005,%0001,1,%29A5
  DW %00F0,%0000,%0001,1,%01F0
  DW %000F,%0000,%0000,1,%030F
  DW %0003,%0000,%0002,1,%0703
  DW %0003,%0001,%0002,0,0
  DW %0033,%0000,%0201,0,0
  DW %0033,%0000,%0100,1,%0333 ! system mode, data space: the same rules
  DW %0033,%0001,%0100,0,0
  DW %0011,%0003,%0101,0,0
  DW %0022,%0001,%0101,1,%0922
  DW %0088,%0007,%0101,1,%3988
  DW %0003,%0000,%0102,1,%0703 ! system mode, program space of segment 0
  DW %0003,%0001,%0102,0,0
  DW %FFFF

! --- traps that must not happen -------------------------------------------------
TEPU:
  LD R0,#%0008
  JR TRAPX
TPRIV:
  LD R0,#%0010
  JR TRAPX
TNMI:
  LD R0,#%0028
  JR TRAPX
TSEG:
  LD R0,#%0020
TRAPX:
  LD <<0>>%1816,R0
  CLR R0
  SOUT %0000,R0
  OUT %0080,R0
  LDL RR14,#<<0>>%1FF0
  JP FAILED

SCH:                         ! system call: drop the frame, continue at RR12
  ADD R15,#8
  JP @RR12

  ORG <<0>>%1400+%08
  DW %0000,%C000,%0000,TEPU&%FFFF
  ORG <<0>>%1400+%10
  DW %0000,%C000,%0000,TPRIV&%FFFF
  ORG <<0>>%1400+%18
  DW %0000,%C000,%0000,SCH&%FFFF
  ORG <<0>>%1400+%20
  DW %0000,%C000,%0000,SEGTH&%FFFF
  ORG <<0>>%1400+%28
  DW %0000,%C000,%0000,TNMI&%FFFF
  ORG <<0>>%1400+%30
  DW %0000,%C000,%0000,NVIH&%FFFF
  ORG <<0>>%1400+%38
  DW %0000,%C000
  ORG <<0>>%1400+%3C+2*4
  DW %0000,VIH&%FFFF
  ORG <<0>>%1400+%3C+2*6
  DW %0000,VIH&%FFFF

  END
