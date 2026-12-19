# DM3068 firmware research V9 — STEP 940 argument flow and calibration-buffer references

## Scope and evidence level

This revision extends V8 using the two original ordinary DM3068 firmware images. It is static analysis only, not a service procedure. No commands were sent to hardware. DM3068U, DM3058 and DM858 are not covered by the new parser analysis. Earlier revisions are retained; this document supersedes their tentative STEP 940 argument descriptions.

## 1. Reproduction

Run with standard-library Python from the project root:

```sh
python tools/analyze_step940_v9.py /path/to/0110/DM3068_System.ldr /path/to/0111/DM3068_System.ldr --output evidence/firmware_v9
```

The script decodes the original containers, reconstructs memory, follows the previously mapped dispatch and checks version-relative opcode signatures. It emits an annotated local instruction trace and a separate conservative scan for adjacent literal-pointer/word-access patterns. Unclassified instructions are retained with raw bytes rather than invented semantics. SHA-256 fingerprints are in `evidence/firmware_v9/summary.json`. No proprietary firmware is redistributed in this archive.

Instruction encodings were checked against GNU Blackfin disassembler source, in particular the LDSTiiFP, LDSTii, CCflag, BRCC, REGMV, COMPI2opD and CALLa layouts: https://gnu.googlesource.com/binutils-gdb/+/refs/tags/gdb-7.8-branchpoint/opcodes/bfin-dis.c . The local script is an independently written limited decoder, not GNU objdump. Network download of the full toolchain failed (DNS); the installed objdump supports x86, not Blackfin. Parallel instructions and indirect control flow are not generally decoded.

## 2. Entry points and parser evidence

| Item | 01.10 | 01.11 |
|---|---|---|
| STEP 940 entry | 0x9E78A | 0x9FE12 |
| Next distinct entry (STEP 948) | 0x9E932 | 0x9FFC0 |
| Local span | 424 bytes | 430 bytes |
| First argument conversion call | 0x9E7EE | 0x9FE76 |
| Second argument conversion call | 0x9E800 | 0x9FE88 |
| Integer conversion wrapper | 0x9AE34 | 0x9C450 |
| Conversion callee | 0xF2378 | 0xF3FE0 |
| Address error message branch | 0x9E922 | 0x9FFB0 |

In both builds the loop index starts at 1 (R6=1, stored at FP-36), and the comparison is index < 3. A converted value at index 1 is saved at FP-48; a converted value at index 2 is saved at FP-16. The loop increments the index by one. The first slot is subsequently transferred to a pointer register before the memory loads; the second slot is compared to the datatype selectors. The same wrapper is called twice. That wrapper sets R2=10 and R1=0 before a call, strongly consistent with a decimal C integer conversion with a null end-pointer argument. The actual library identity, signedness, overflow handling and full tokenization grammar are not yet confirmed. A later callee contains a digit alphabet, but this alone does not establish strtol versus strtoul.

The inferred conceptual argument sequence is STEP 940, address, datatype. Comma-separated arguments are plausible given the host's other CALI:STEP sequences, but the complete wire syntax has not been validated. Do not treat this as an executable example. In particular the RAM address exceeds signed 32-bit positive range; do not guess a negative representation or hexadecimal syntax. The flash base fits signed 32-bit. These observations concern conversion only, not access safety.

### Local instruction landmarks (relative to entry, identical in both builds unless noted)

| Offset | Meaning |
|---|---|
| +0x00 | Initialize loop index to 1 |
| +0x10 | Compare index < 3 |
| +0x64 | Convert token 1 |
| +0x6A | Store token 1 at FP-48 |
| +0x76 | Convert token 2 |
| +0x7C | Store token 2 at FP-16 |
| +0x82 | Increment index |
| +0x88 | Load address slot |
| +0x8A | Compare address with zero |
| +0x8C | Conditional branch to ADDR Error! |
| +0x8E | Load selector slot |
| +0x96 | Byte load for selector 1 |
| +0xB0 | Halfword load for selector 2 |
| +0xCC | Word load for selector 41 |
| +0xE8 | Word load for selector 42 |

The post-conversion dispatch has an explicit zero-address rejection. No comprehensive range whitelist, alignment guard or bus-error recovery was identified in this local branch. Upstream checks and external routines are not fully analyzed. Invalid accesses could hang the device; reads from peripheral registers may have side effects. The eight type cases load memory and format values; this does not establish a side-effect-free end-to-end command.

## 3. Output and precision

The eight V8 selectors are confirmed in the same local code. U8, U16, U32, S32, f32, U64, S64 and f64 select 1, 2, 4, 4, 4, 8, 8 and 8-byte data widths respectively. The U64/S64/f64 cases load two words. U32 and S32 share `%d`; U64 and S64 share `%ld`. The formatter's actual long-integer handling is not validated. Decimal float formats are not guaranteed lossless. Consequently U8 is the preferred candidate for a future byte-exact capture, not float or signed integer export. No output routing or command response framing has been tested on LAN, USBTMC or GPIB. Do not blindly loop over addresses or interpret silence as success.

## 4. Calibration-buffer cross references

An additional halfword-aligned scan identifies paired immediate loads of pointers within 0xFF904CC4..0xFF905503 followed immediately by one or more word loads/stores through the same pointer. This deliberately narrow pattern misses indirect pointers, register arithmetic, nonadjacent loads, alternate widths and other instructions. It can also match data or misaligned instructions; reachability is not proved.

Both builds produce 421 candidate access records each, covering 1020 unique bytes for reads and 16 unique bytes for writes (all write bytes also appear in the read set). Comparing with the V6 diagnostic output coverage of 974 bytes yields 48 additional candidate bytes and a combined coverage of 1022 bytes (48.4%). The newly referenced 4-byte word offsets are 0x064, 0x068, 0x658, 0x660, 0x668, 0x670, 0x678, 0x690, 0x698, 0x6A0, 0x6A8, 0x6B0. Their semantics are unknown; this is access evidence, not a decoded field map. The write count is not an estimate of all calibration writes. The separate V8 initializer evidence remains valid. Coverage cannot substitute for a complete binary dump.

## 5. Future physical validation and open issues

Before any service operation: record model, serial, firmware and documented identity queries; obtain as-found verification; resolve the full parser and output path; establish that a read-only candidate cannot program flash; use a known-safe memory region and validate one response under controlled conditions before any block acquisition. A complete independently acquired U8 log may be assembled by the existing offline `assemble_u8_readback.py`. Require two independent identical captures, hashes, exact coverage, and physical provenance. The RAM and nonvolatile flash copies should be archived separately. Neither a successful capture nor the current evidence establishes a safe restore mechanism. Never use STEP 1001/1002 as a fallback backup. No firmware flashing, writes or destructive self-tests are needed at this stage.

Remaining analysis: conversion signedness and tokenizer, output transport, checks on memory access, calibration algorithms, full field layout and checksum, safe binary backup/restore, FPGA register interface, exact processor part, and complete disassembly. This revision establishes a much stronger parser hypothesis but does not solve these items.

## 6. Evidence index

- `step940_trace.csv`: 155/156 annotated trace records; 18/19 unclassified records respectively.
- `argument_conversion_trace.csv`: both wrapper traces and conversion call targets.
- `read_formats.csv`: observed format strings and selector widths.
- `adjacent_buffer_accesses.csv`: 842 candidate word accesses across both builds.
- `summary.json`: SHA-256, addresses, branch lengths and coverage.

The extraction was executed on both originals. The script contains opcode assertions and refuses unexpected patterns. This is not a full instruction emulator or hardware test.
