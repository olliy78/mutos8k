# CLAUDE.md -- mutos8k

Guidance for Claude Code (and humans) working in this repository.

## What this project is

Research, documentation and reconstruction of **MUTOS 8000**, the UNIX V7 derivative for the robotron
A5120.16 (A5120 with the EM064/EM256 extension board carrying a U8001 = Z8001).  Goals:

1. **Understand and document** the system: kernel, the U880-side driver `mutos_io`, the toolchain, the disks,
   and (step by step) the user space.
2. **Reconstruct sources** that the original MUTOS toolchain (`cc -O`, `as -u`, `ld -s`, our `make`) turns back
   into working binaries -- **self-hosting**: MUTOS builds its own kernel.  Byte-identity with the originals is the
   standard of proof wherever it is reachable.
3. **Adapt** where useful (e.g. more buffers, the EM1024 1-MB board), always as a documented, tested variant.
   Changes that give up byte-identity (fixed addresses, CP/A port of `mutos_io`, larger media, RTC, hard disk; plans 47-51) live on the branch **`mutos-plus`**,
   not on `main`; `main` stays the byte-identical reconstruction and is merged into `mutos-plus`, never the other way.
   Programs MUTOS 8000 did not ship (e.g. the V7 additions of plan 45: grep, sed, lex, V7 make ...) also live only on `mutos-plus`;
   `main` keeps only tools the reconstruction itself needs (V7 `yacc` for `cpy.c`/`as_y.c`, `userspace/ergaenzung/yacc`).
4. **Compare with UNIX V7** (`original/unix-v7/`, to be loaded later) and, where possible, move the decompiled code
   back towards the original V7 source text.

**The emulator is a separate project.**  `~/projects/a5120emu` (k1520emu) provides the machine (A5120.16 with
EM256/EM1024), the debugger `k1520dbg`, `boot_trace`, the DiskTool (`k1520disktool`, MUTOS file system) and the
Z8000/Z80 disassemblers (`z8kdis`, `z80_disasm2.py`).  **Never copy those tools here** -- call them through
`tools/emu.py`, which locates the emulator (env `K1520EMU`, default `../a5120emu`) and always goes through its
`k1520emu: tools/dev.sh tool <name>` (rebuilds stale binaries first).  Hardware changes (e.g. EM1024) belong to the emulator.

## Language rules (binding)

* **Source code: English.**  Comments, symbol names (functions, variables, macros, files of new code), log and
  error texts in code are English.  Existing German comments and identifiers are migrated **step by step** --
  when you touch a file, translate what you touch; do not mass-rename in one go without a byte-identity check
  (renaming a C symbol changes nothing in the binary only if the 8-character limit and the link order stay intact).
* **No non-ASCII characters in code** (no umlauts, no typographic quotes) -- the guest tools are 7-bit, and the
  guest `cpp`/`as`/`ld` see only the first **8 characters** of a name.
* **Documentation (`doc/`, README files): German** for now (the existing material is German); new technical
  documents may be English.  Keep facts marked as *measured* vs. *assumed*.
* Kernel C code is **K&R C as the MUTOS `cc` understands it**: no prototypes, no `void` where V7 has none,
  struct members share the name space with variables (prefix members: `p_stat`, `i_mode`, ...), macro names
  significant to 8 characters.

## Layout

```
doc/            documentation (system, kernel, mutos_io, toolchain, disks, user space, plans, references)
kernel/c        reconstructed kernel C sources (one file per original module, functions in kernel order,
                marker /* KERNEL xxxx */ = address in the original mutos_1216)
kernel/h        kernel headers with measured struct layouts (doc/kernel/header_belegstand.md)
kernel/conf     conf.c, sysent.c (configuration tables)
kernel/asm/ref  reference disassembly of the original kernel, one .s per module (assembles byte-identical)
kernel/karte    disassembler maps (karte.txt, linkkarte.txt, adressen.txt)
kernel/abdeckung  execution coverage of the original kernel (U8001 cover runs)
mutos_io/       U880 side: reconstructed source (src/mutosio.mac), map, build, loader-disk pipeline
userspace/      user-space programs (our make, toolchain probes; later the MUTOS commands)
original/       ORIGINAL third-party sources for comparison (unix-v7/, sys3/, hippe-v7/, wega/) -- read-only references
disks/original  images of the original MUTOS disks and the source archives the disk builds start from
disks/gebaut    built disks (NOT committed, see .gitignore)
tools/          Python helpers (tools/emu.py, tools/kernel/*, tools/disks/*)
versuche/       experiments and debugger scripts (k1520dbg -x)
tests/          pytest; guest tests are marked `gast` and skip (exit 77 / pytest skip) without the emulator
```

## Working in the guest (MUTOS inside the emulator)

* Guest runs take minutes to hours of wall clock: **run them in the background**, never poll with `sleep`, and
  leave no waiting loops behind.
* **Waiting costs tokens only when you wake up** -- every wake-up re-reads the whole context.  So:
  * start a long build in the background **with a built-in limit** of about twice its expected duration
    (`timeout 1800 python3 -I tools/userspace/pipeline.py alles ...`) and wait for the completion notification;
  * if you must wait in the foreground, wait in **one long piece** (`timeout 590 tail --pid=<PID of your own process> -f /dev/null`),
    never in short slices (2-minute polling of a 2-hour hang happened once);
  * never wait with `pgrep -f '<pattern>'` loops: the waiting shell's own command line matches the pattern, so the loop never ends;
    the PID for `tail --pid` must be the **build process** itself, taken with `$!` right after starting it
    (`python3 ... & echo $! > /tmp/.../pid`), never a PID found by searching (that may be the waiting shell itself);
  * when the limit expires the run is **hung, not slow**: kill your own processes and find the cause (single-module `cc -c`, guest logs).
  Typical durations: small program 2-3 min, `ed`/`c0` 6-8 min, `c1` about 13 min.
* `k1520dbg` mounts copy-on-write by default; with `--rw` **only ever on copies**, never on files in `disks/`.
* The root disk is too small for `cc`'s temporary files: mount an empty disk as `/tmp` (drive A, `rk0`).
* Host files carry 2026 time stamps; set sources to 1987 (`k1520disktool attr --mtime`) and the guest date to 1987,
  otherwise `make` always rebuilds.  End every guest session with `sync`.
* Keystrokes: wait for the prompt after every `keys` (use unique markers + `gscreen`), otherwise characters get lost.
* Fixed addresses the U880 side knows: the word at 0006 (the kernel hands it the address of every message, so the disk mailbox may lie anywhere), the table of `M8KBOOT` at EB80, `u` at FC00.
  Fixed objects of the plus kernel (`kernel/plus/abs.s`, map `doc/plus/speicher_seg0.md`): E672..EB6F in the plus build (block start follows the switches FDDRV/NLP/NTTY of plan 65 L1, `kernel/h/param.h`; E536 with all switches on), disk mailbox E838 (E802 with all on; until plan 61 M0b D266..D8A0, mailbox D532); the original kernel keeps D532.  Reserve for text+data+BSS: up to the block start (`basis.BSS_GRENZE`).

## Proof standards

* Every reconstruction has a **round-trip guard** (`--check`, exit 77 when the toolchain/emulator is missing):
  source -> original tools -> bytes == original.  Commit only states that pass.
* Every claim in the documentation is either measured (with the command/run that shows it) or marked as assumption.
* Byte-identical where possible; where the old kernel `c2` cannot be reproduced, "functionally equal" plus a boot +
  work test (`tools/kernel/gesamtbau.py`) is the fallback, and the deviation is listed in `doc/kernel/c_rueckbau.md`.

## Branch `mutos-plus` (this branch)

**Fundamental rule: code changes are allowed on `mutos-plus`, but every change must be backed by tests.**  This is what separates the branch from
`main`, where the reconstruction must stay byte-identical to the original MUTOS 8000.  Here only the function counts, and the regression set
(plan 60, stages 0-3) and the guest tests prove it: no change without a test that shows it (a fix: a test that is red without it) and without a green run of the stages below.
Test depth (owner, 2026-12-12): unchanged, presumably correct code that is merely rebuilt needs only a smoke test that the build is a working
program (a few typical calls, compared with the original binary); **high coverage is required for new or heavily changed programs**, to show the code is right.

Goal here is a **working, changeable system**, not byte-identity: the kernel is built entirely in the guest from checked-in sources,
without host steps and without the c2 model, and must match the original *functionally* (boot, work tests, `ps`/`pstat`/`lp`, fixpoint
of the self-build).  Plan: `doc/plan/47_mutos_plus.md`.
* Merge `main` into this branch regularly; never merge this branch into `main`.  Work that concerns the original belongs on `main`.
* Every deviation from the original is listed in `doc/plus/abweichungen.md`.
* Additional programs (not on the MUTOS disks) belong here only: the V7 additions (plan 45, `userspace/ergaenzung/`, `erg_e*.md`,
  disks `v7erg1`/`v7erg2`) were removed from `main` on 2026-12-07 (only `yacc` stays there as a tool).  When merging `main`, keep them.
* `kernel/asm/ref/` stays the untouched reference; editable assembler/data sources for the guest build go elsewhere (plan 47 P1).
* **Kernel regression set (plan 60, `doc/plus/kregress.md`):** after every kernel change run stage 1
  (`timeout 900 python3 -I tools/plus/kregress.py lauf --stufe 1 --kernel FILE --referenz plus --arbeit DIR`, ~3 min); before committing a kernel state stage 2
  (`--stufe 2`, timeout 3000, ~8 min); before a merge or delivery stage 3 (`timeout 14400 python3 -I tools/plus/kregress.py lauf --stufe 3 --kernel FILE --referenz plus --lage-kontrolle --arbeit DIR`, ~1 h; builds the LAGE variants in the guest, `--lage-kernel DIR` reuses built ones; a hang ends the job at the first missing marker).  Stage 0 (host: `pytest -m "not gast"`, `build.py --check`, round trip
  without `-DPLUSCFG`) always.  A kernel change brings at least one new test (plan 60 section 6).  Effectiveness shown with spoiled kernels (`gastbau.py bauen --var`, kregress.md section 10).
* Round-trip guards stay for unchanged parts; for changed parts functional guest tests replace byte-identity (plan 47 §2).

## Licence

BSD 3-Clause (see LICENSE) for the original work of this project.  MUTOS 8000 is a UNIX V7 derivative; LICENSE lists the third-party sources
(V7 under the Caldera licence, System III and the Hippe collection checked in for research on the owner's decision).  Original disk images and
reconstructed sources are kept here for research.
