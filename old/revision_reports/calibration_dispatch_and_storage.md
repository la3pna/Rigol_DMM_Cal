> V6 update: see [Calibration storage and diagnostic readback](calibration_storage_and_readback.md). The observed flash-to-RAM read length is now resolved as 2112 bytes and diagnostic output candidates are identified; full backup/restore remains unverified.

# DM3068 calibration dispatcher and candidate nonvolatile storage — V5

Date: 2026-12-18. Scope: ordinary DM3068 firmware 01.01.00.01.10.00.00 and 01.01.00.01.11.00.00. This extends V2–V4 and supersedes any unconditional claims about successful restoration by STEP 1002. Static offline analysis only; nothing was executed on an instrument. This is not a procedure for adjusting or modifying an instrument.

## 1. Reproducibility and limits

Input identity is recorded in `evidence/calibration_v5/manifest.json` (SHA-256). The original vendor LDR binaries remain in the private original archives. In this environment GNU objdump 2.44 supports only x86-related architectures; no Blackfin cross objdump or Ghidra is installed. Attempts to fetch GNU source and GitHub raw source failed because DNS/network access from the container is unavailable. A full disassembler has therefore **not** been built or run. Selected Blackfin instruction formats were checked against the GNU disassembler source (see references); local byte analysis and cross-version agreement are used for the results below. No general instruction decoder, emulator, runtime call trace or complete decompilation is claimed.

Run from the root of this package:

```sh
python tools/map_calibration_dispatch.py --host-index evidence/dm3068_steps.csv --output evidence/calibration_v5 /path/to/01.10/DM3068_System.ldr /path/to/01.11/DM3068_System.ldr
python tools/inspect_storage_candidates.py --output evidence/calibration_v5/storage_candidates.csv /path/to/01.10/DM3068_System.ldr /path/to/01.11/DM3068_System.ldr
```

Both tools were run successfully on the supplied originals. They are offline and use the standard library. The mapping tool intentionally uses version-specific entry addresses and manually recovered bounds; it checks the relevant instruction signatures and the internal target ranges. It does not automatically infer arbitrary firmware switches, or prove all branches reachable for arbitrary argument lists. It rejects unknown version strings. Cross-version CSV assumes input order 01.10 followed by 01.11. Do not apply these addresses to DM3068U, DM3058 or other builds.

## 2. From SCPI to the actual step dispatcher

| Function | 01.10 | 01.11 |
|---|---|---|
| CALI:STEP wrapper | 0x000b959c | 0x000baf0a |
| Intermediate stub | 0x0008d276 | 0x0008e604 |
| Dispatcher entry | 0x0009d746 | 0x0009ed86 |
| End of dispatcher (exclusive, observed epilogue) | 0x000a0910 | 0x000a2040 |
| Linear span | 12746 bytes | 12986 bytes |
| Common fallback entry | 0x000a08e6 | 0x000a2016 |

The 01.11 intermediate stub at 0x8e604 is only 22 bytes. Its call at 0x8e60a targets 0x9ed86; the older build has the identical wrapper pattern. The dispatcher has a LINK prologue, local stack frame, several range/equality comparisons and seven indirect indexed jumps. Its observed closing sequence matches the common compiler epilogue used in both images. This provides much stronger evidence than the V4 halfword call scan. The 12–13 kB linear span is not a proof of the exact compiler function boundaries for every other routine.

The adjacent CALI:DATA:STEP and CALI:DATA:LINE:STEP wrappers have a similar intermediate stub, leading in 01.11 to 0xa54c8 and 0xa5544 respectively. The latter references double-valued arrays starting at 0x180c38 and 0x180cc8. Their role, input semantics and coefficient format are not yet established. `CALI:STAT?` stub at 0x8e61a references RAM 0x180114 and a `%d` format string at 0xa7f474, then calls 0xdaba. This is evidence for a numeric status response, not yet proof of the exact status variable or all its values.

## 3. Seven indexed branch tables

Each dispatch sequence loads a pointer-register base, uses scaled addition of the step index (factor four), reads a 32-bit target and jumps through a pointer register. The table addresses below are **indexed bases**; for ranges starting above zero the first actual slot is base + 4 * first_step. They are not independent full 1003-element arrays. Entries are little-endian absolute code addresses. Table nodes, SCPI wrapper indices and calibration step IDs are unrelated numbering schemes.

| Inclusive step range | 01.10 indexed base | 01.11 indexed base | 01.11 indirect jump |
|---|---|---|---|
| 0–32 | 0xa80d78 | 0xa81050 | 0x9f012 |
| 100–124 | 0xa80c6c | 0xa80f44 | 0x9f040 |
| 199–225 | 0xa80980 | 0xa80c58 | 0x9efb2 |
| 299–326 | 0xa8085c | 0xa80b34 | 0x9efe4 |
| 500–530 | 0xa80450 | 0xa80728 | 0x9ef86 |
| 600–610 | 0xa80190 | 0xa80468 | 0x9ef06 |
| 938–1002 | 0xa7fc74 | 0xa7ff4c | 0x9ef4a |

Four direct cases are outside these tables: 399, 400, 401 and 700. The CSV maps 220 table slots plus four direct cases (224 per build). In both builds, 49 entries point directly to the common fallback and 175 point elsewhere, including entries that branch back into the comparison tree and may eventually reach fallback. These counts are **not** counts of usable calibration functions. 80 distinct initial target addresses exist per build. All 224 alias groupings agree between the two builds: two step IDs sharing an initial branch target in one build also share one in the other. All 99 distinct steps in the ordinary host worksheet index map to non-common-fallback initial targets. The high group contains 38 IDs below 1000 with non-common-fallback initial targets; many are not present in the worksheet. Their semantics are unknown and they must not be tried on an instrument on that basis.

Example of initial branch aliasing in 01.11:

| Host-known function | IDs | Initial target |
|---|---|---|
| DCV zero | 100–104 | 0x9f812 |
| DCV positive gain | 110–114 | 0x9f838 |
| DCV negative gain | 120–124 | 0x9f85e |
| DCI zero | 200–205 | 0x9fa04 |
| DCI positive gain | 210–215 | 0x9fa2a |
| DCI negative gain | 220–225 | 0x9fa50 |
| Resistance zero groups | 300–306, 310–316 | 0x9fb68 |
| FRES gain | 320–326 | 0x9fb8e |
| ACV gain | 500–504 | 0x9fbb4 |
| ACV low fraction gain | 510–514 | 0x9fbda |
| ACV frequency response | 520–524 | 0x9fc00 |

Names come from the host sequence, not a complete decompilation of the internal mathematical operations. Extra range IDs in these groups must not be assumed supported. Steps 0, 20, 199, 299 and 399 are separately mapped and must be distinguished from host reference-vector preloading. The original worksheet uses a subset of the dispatch IDs. STEP 490 from DM3058 SNIPE research is outside the accepted explicit SWALLOW cases; following the ordinary dispatch comparison tree leads to fallback. This is not a proof of any safe readback path. Do not reuse the DM3058 procedure on the DM3068.

## 4. Save and restoration: significant correction

| Step | 01.10 initial branch | 01.11 initial branch | Observed behavior |
|---|---|---|---|
| 1000 | 0xa08bc | 0xa1fec | Five consecutive direct calls, followed by additional code |
| 1001 | 0xa08de | 0xa200e | Dedicated call, then jump to common tail |
| 1002 | 0xa08e4 | 0xa2014 | Short jump directly to common tail |

For 01.11, STEP 1000 calls 0xedbec, 0xe2cf4, 0x3888, 0xe24d6 and 0xedc5e in that order. For 01.10 the corresponding addresses are 0xec040, 0xe117a, 0x37d0, 0xe0966 and 0xec0b2. The second call is analyzed below. Two middle targets have very short prologue/epilogue patterns with little or no body; the first and last calls need further analysis. STEP 1001 calls 0x411c in 01.11, 0x3fde in 01.10; this is a distinct restoration candidate but does not prove which copy it restores. STEP 1002 does not enter that routine: its immediate short jump goes to 0xa2024 (01.11), or 0xa08f4 (01.10). Both then execute the common completion tail. Do not claim a user-calibration restore operation from the host labels alone. It may be unimplemented in this build, or effects could occur in common code; that remains unresolved. The earlier PC application labels for 1001/1002 are not equivalent to firmware behavior. No rollback procedure is verified.

## 5. Candidate nonvolatile storage: NOR flash path

The second call in the save path is a short routine (01.11 0xe2cf4, 01.10 0xe117a) with byte-identical instructions except for relative call displacements. Observed arguments and locations:

| Quantity | Observed value | Interpretation |
|---|---|---|
| R0 before first call | 0x201f0000 | Candidate memory-mapped flash address |
| First call target, 01.11 | 0x15794 | Contains characteristic NOR erase-like constants and bus access patterns |
| R0 before second call | 0x001f0000 | Candidate flash device-relative offset |
| R1 before second call | 0x0840 (2112) | Length/count candidate; unit not established |
| R2 before second call | 1 | Mode/width candidate; meaning unknown |
| Other literal | 0xff904cc4 | Candidate source-buffer pointer; calling convention and exact data flow not yet proven |
| Second call target, 01.11 | 0x15ab0 | Iterative routine calling 0x15936, containing NOR program-like patterns |

The 01.10 counterpart calls 0x150b4 and 0x153d0. `evidence/calibration_v5/storage_candidates.csv` reproduces the immediate values and direct targets for both builds. The 01.11 helper at 0x15794 contains the pair of command-address constants 0xaaa and 0x554 and data constants 0xaa, 0x55, 0x80, and 0xf0, and references the Blackfin MMR region at 0xffc00014. The helper at 0x15936 contains 0xaa, 0x55, 0xa0, and 0xf0 with similar address patterns. These resemble the command sets of AMD-compatible parallel NOR flash (word offsets 0x555 and 0x2aa expressed as CPU byte offsets). This is strong evidence that STEP 1000 uses a NOR erase/program path, rather than evidence that calibration is stored exclusively in FRAM. Exact part number, address mapping, sector size, erase boundaries, checksum, copies, coefficient encoding and count units are unverified. No physical contents were read. The update file is not a dump of an individual instrument's calibration.

A priority for V6 is to trace callers and writers of the candidate buffer, and determine whether an independently readable calibration block exists around the candidate flash offset. Since 0x840 may represent bytes, words, or another unit, do not assume a 2112-byte dump is complete. Do not use erase/program operations or board memory tests to acquire a backup. The 1001 path calls 0xeffa8 in 01.11 with a RAM literal 0x2e5d20; its source, length and relationship to the candidate flash sector remain open.

## 6. Further analysis on a local Blackfin toolchain

The previous extractor can export reconstructed regions using `--memory`; retain their individual base addresses from `memory_map.csv`. A possible local GNU build (not executed here) is to obtain a release source archive supporting Blackfin, extract it, create a separate build directory, then configure with `--target=bfin-elf --disable-nls --disable-werror --disable-gdb --disable-sim` and build `all-binutils`. Check `objdump -i` for Blackfin/bfin, then run the built `objdump` against the region containing the dispatcher, as raw binary, using `-D -b binary -m bfin --adjust-vma=0x4 --start-address=0x9ed86 --stop-address=0xa2040`. Confirm actual machine spelling in `objdump -i`; this is a suggested command, not a tested build recipe. Ghidra's third-party Blackfin extension is another option; import the decompressed LDR stream or individual memory regions at their actual addresses, not a compressed original file at address zero. See V4 for memory reconstruction limitations. The toolchain would allow instruction-boundary validation, function graphs and systematic analysis of the source buffer.

## 7. Status and next investigation

- Reproduced: step dispatcher entry, 7 jump tables, 4 direct cases, cross-version alias groups, save and restore branch differences, candidate NOR storage call arguments.
- Not established: per-step math, status lifecycle, complete authorization and command syntax, exact storage structure, sector layout, actual backup/restore, transport equivalence, hardware calibration results.
- Next: trace writes into candidate 0xff904cc4 and the source data of the 1001 routine; identify checksums, factory/user copies and code paths for reading, not writing, nonvolatile data; validate all instructions with a full disassembler. Keep a conservative separation between verification and adjustment. No new firmware files are required for the current offline work.

## References

- Supplied ordinary DM3068 firmware and the V2 host worksheet index; SHA-256 and source paths in the evidence manifests.
- GNU Blackfin disassembler, instruction formats (CALLa, linkage, branch, COMP3op and LDIMMhalf): https://gnu.googlesource.com/binutils-gdb/+/refs/tags/gdb-7.8-branchpoint/opcodes/bfin-dis.c
- AMD-compatible NOR command patterns (examples, not component identification): https://dtsheet.com/doc/267918/amd-am50dl128ch and https://dtsheet.com/doc/271237/amd-am41lv3204m
- Third-party Ghidra extension: https://github.com/sualk/ghidra-blackfin
