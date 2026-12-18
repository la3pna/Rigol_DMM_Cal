# DM3068 calibration storage and diagnostic readback — V6

2026-12-18. Scope: ordinary DM3068 firmware 01.01.00.01.10.00.00 and 01.01.00.01.11.00.00. Static analysis only. This revision supersedes V5's unresolved block-size interpretation for the observed **read** routine and its lack of a candidate coefficient-output path. It does not establish a working hardware backup or restore procedure. No physical instrument has been accessed.

## 1. Summary

- Both builds contain a byte-identical routine copying exactly 0x840 (2112) bytes from 0x201F0000 to 0xFF904CC4. The candidate nonvolatile block in V5 now has a corresponding explicit read path.
- STEP 950–957 branches consist of diagnostic headings, coefficient loads, calls to the same formatting/output helper and a final jump to the common completion tail. This provides strong evidence for a textual coefficient reporting facility. Its transport, permission requirements, actual returned bytes and side effects outside the local branches remain unverified.
- 201 formatted numeric field occurrences per build map to 132 distinct (offset, width) pairs: 112 candidate 64-bit floating-point values, 19 32-bit values and one 16-bit load. They cover 974 distinct bytes (46.1%) of the 2112-byte buffer. The same field names, offsets and widths occur in both firmware versions.
- Some nominally different fields read exactly the same memory, so the labels are not an authoritative schema. Text precision is limited and reporting is incomplete; a textual export is not an exact backup.
- The candidate block in the update container is all FF; the reconstructed initial RAM buffer is all zero. Neither is a dump of an instrument's calibration.

## 2. Flash-to-RAM copy

| Item | FW 01.10 | FW 01.11 |
|---|---|---|
| Copy routine | 0x000E0982 | 0x000E24F2 |
| Candidate direct caller site (halfword scan) | 0x000E1F00 | 0x000E3A7C |
| Source | 0x201F0000 | 0x201F0000 |
| Destination | 0xFF904CC4 | 0xFF904CC4 |
| Count | 0x840 bytes | 0x840 bytes |

The routine is identical byte for byte in both builds. Selected decoded instructions in 01.11 (01.10 same relative offsets):

| Address | Observation |
|---|---|
| 0xE24F6 | 32-bit source address loaded into R3 |
| 0xE24FE | 32-bit destination address loaded into R2 |
| 0xE2508 | Index initialized to zero |
| 0xE250E | Compare bound 0x840 loaded |
| 0xE2518–0xE251C | Source address plus byte index, zero-extending byte load |
| 0xE251E–0xE2522 | Destination address plus byte index, byte store |
| 0xE2524–0xE252A | Increment index and jump back |

Reconstructed behavior of this local routine, not original source:

```c
for (unsigned i = 0; i < 0x840; ++i)
    calibration_ram[i] = mapped_flash[i];
```

RAM range: 0xFF904CC4 through 0xFF905503 inclusive. Flash range: 0x201F0000 through 0x201F083F inclusive. These are CPU addresses; the candidate container offset for flash is 0x1F0031 through 0x1F0870 inclusive, if the 49-byte header precedes a direct flash image. Both original ordinary update files have 2112 FF bytes at this offset. Reconstructed RAM has 2112 zero bytes before runtime initialization. Neither data source is a backup. Actual sector erase geometry, checksum, additional copies and whether other data reside in the same sector remain unknown.

V5 located the save path with the same buffer address and length argument. This strongly supports a 2112-byte calibration block, but the full write helper, status handling, and the exact physical mapping are not fully decompiled. In particular, do not erase or program the sector to test the hypothesis.

## 3. Diagnostic coefficient reporting

The following are **static diagnostic candidates**, not tested SCPI instructions. The known SCPI wrapper maps CALI:STEP to the step dispatcher. The table below describes the branches reached by the corresponding argument, not a recommendation to issue them on a meter.

| Step argument | Output headings / function | FW 01.10 entry | FW 01.11 entry | Numeric field occurrences |
|---:|---|---|---|---:|
| 950 | DCV | 0x9ECCE | 0xA03EC | 25 |
| 951 | 2WR | 0x9EF72 | 0xA0690 | 31 |
| 952 | 4WR | 0x9F2BE | 0xA09DC | 31 |
| 953 | DCI | 0x9F60A | 0xA0D28 | 30 |
| 954 | ACV | 0x9F930 | 0xA104E | 16 |
| 955 | ACI | 0x9FAEE | 0xA120C | 18 |
| 956 | CAP | 0x9FCE8 | 0xA1406 | 18 |
| 957 | FREQ, PGA, DCV_LINEAR, ACV_LINEAR, Ohm_LINEAR | 0x9FF12 | 0xA1630 | 32 |

Every instruction in the eight local branch spans is accounted for by the limited extractor: immediate address pairs, one or two coefficient loads, direct calls to one formatting helper, and a final direct jump. No local coefficient stores are present. Formatting helper addresses: 0xD5CE and 0xDABA respectively. Both builds jump to their common completion tail (0xA08F4 / 0xA2024). The helper and common completion code have not been comprehensively analyzed; there may be status or other changes. Do not infer that the routine is side-effect-free at the instrument level. The helper is also called by the numeric calibration status path, supporting (but not proving) a common SCPI output route. It is not yet known whether every interface returns the text, whether it is truncated, or how to read the complete response. No access to a physical instrument was available to resolve this.

## 4. Extracted RAM field layout

`evidence/calibration_v6/readback_fields.csv` records every output label, original format specifier, buffer offset, effective memory address, instruction address, format address and output call address. Effective offsets include the displacement in each load instruction, not merely the preceding pointer literal. The extractor validates matching offsets and field order between both builds. An integer field loaded with a full 32-bit word is not automatically proven to be signed, even if printed with %d. Two adjacent words passed to floating-point formats %lf / %e are consistent with little-endian IEEE 754 binary64, pending runtime validation.

Examples, common to both builds (offset relative to 0xFF904CC4):

| Field / group | Offset | Width |
|---|---:|---:|
| DCV range 0 Offset | 0x004 | 8 |
| DCV range 0 Slope | 0x00C | 8 |
| DCV range 1 Offset | 0x02C | 8 |
| DCV range 2 Offset | 0x054 | 8 |
| DCV range 3 Offset | 0x07C | 8 |
| DCV range 4 Offset | 0x0A4 | 8 |
| 2WR range 0 Offset | 0x0CC | 8 |
| 4WR range 0 Offset | 0x1E4 | 8 |
| DCI range 0 Offset | 0x2FC | 8 |
| ACV range 0 Full | 0x3EC | 8 |
| ACV range 0 OnePer | 0x3F4 | 8 |
| ACV range 0 PWM | 0x3FC | 4 |
| ACI range 0 Full | 0x450 | 8 |
| CAP range 0 Zero | 0x4C8 | 8 |
| CAP range 0 Para | 0x4D0 | 8 |
| FREQ Para | 0x558 | 8 |
| FREQ RefCnt | 0x560 | 4 |
| FREQ SUTCnt | 0x564 | 4 |
| 2WR range 6 Meas | 0x568 | 8 |
| 4WR range 6 Meas | 0x570 | 8 |
| PGA register-related fields | 0x578–0x58F | 6 × 4 |
| DCV_LINEAR Point/Offset/Gain groups | 0x590–0x60F (gaps) | 15 × 8 |
| ACV_LINEAR | 0x610–0x627 | 3 × 8 |
| Ohm_LINEAR | 0x628–0x64F | 5 × 8 |
| AcLowFilterSite | 0x6C0 | 2 |

Offsets are inferred field locations, not full struct boundaries. Consult CSV for exact values. Range numbering is the firmware's printed index; do not blindly equate all range indices with host calibration step indices.

### Aliased fields and output limitations

DCV range 0 `Offset` and `NegSlope` read the same pair of words (offset 0x004). `Slope`, `Full` and `NegFull` all read offset 0x00C. This repeated pattern appears in other ranges, including resistance and current. It may be an error in the diagnostic code or intentional aliasing; the static result alone does not prove the underlying calibration algorithm. There are also unexpected DCI range aliases. Report the observed address, not an inferred independent coefficient. The union of all field loads covers only 974 bytes (1138 bytes are not covered). Plain %lf/%e formatting is also not generally sufficient for lossless double-precision round trips. A dump of the printed text must not be presented as a recoverable binary backup.

## 5. Initialization and remaining high steps

STEP 1001 enters the separate initialization candidate (0x3FDE / 0x411C). The literal 0x2E5B80 / 0x2E5D20 passed to the initial helper resolves to an ASCII calibration-initialization message, rather than a source buffer of factory coefficients. The following instructions reference calibration RAM. This strengthens the need to inspect initialization writes before labelling it factory restore. STEP 1002 still goes straight to the common tail (V5).

STEP 999, in contrast to the local reporting branches, includes a 32-bit store through an address derived from 0xFF9050C0 (01.11 0xA1F9C–0xA1FA4). The exact semantics, index bounds and inputs have not been reconstructed. It should not be treated as a readback command. Other high step IDs remain unknown. No probing of unknown step IDs or board memory test commands is recommended.

## 6. Reproduction and offline use

Run from the root of the package with the two ordinary original LDR files:

```sh
python tools/map_calibration_readback.py --host-index evidence/dm3068_steps.csv --output evidence/calibration_v6 /path/to/01.10/DM3068_System.ldr /path/to/01.11/DM3068_System.ldr
```

Files:
- `flash_copy.csv`: verified local instruction signature, range, initial byte statistics, firmware SHA-256.
- `readback_branches.csv`: all eight branch entry/end addresses and completion targets, call counts, headings.
- `readback_fields.csv`: effective byte offsets, data widths, labels, formats and evidence addresses.
- `buffer_references.csv`: candidate immediate references and candidate direct caller sites; halfword scan, may include false positives or miss nonadjacent/address-arithmetic references.
- `summary.json`: field counts, duplicate locations and coverage.

`tools/inspect_calibration_dump.py` is an optional offline viewer for an independently obtained 2112-byte candidate block, not a means of acquiring the block. It does not communicate with instruments, reconstruct missing bytes, calculate checksums or generate writable calibration images. It preserves aliases and raw bytes in its output and warns if the input appears erased or all zero. The interpretation is provisional.

## 7. Next priorities

1. Analyze output helper and transport buffering; determine how long diagnostic output is collected and whether any authorization or state changes occur before/after the local reporting branches.
2. Trace initialization writes and additional coefficient addresses; resolve the unexplained 1138 bytes, checksums, possible separate factory data and exact erase/write handling.
3. Find a genuinely non-destructive way to acquire the full raw block (e.g. a supported memory read or offline hardware inspection). No such path is verified; do not use memory-test commands as readback.
4. When physical hardware is available, record identity/firmware and as-found measurements, confirm a safe readback procedure, and validate coefficients and raw backup before performing any adjustment. Keep original instrument data unchanged until that verification succeeds.

## Sources

- Original supplied ordinary firmware files; SHA-256 in `flash_copy.csv` and V5 manifest. Original manufacturer images are not redistributed here.
- GNU Blackfin instruction format reference (LDST, LDSTii, COMP3op, LDIMMhalf, CALLa and relative branch): https://gnu.googlesource.com/binutils-gdb/+/refs/tags/gdb-7.8-branchpoint/opcodes/bfin-dis.c . Instruction semantics applied to the observed local patterns; no full GNU or Ghidra disassembler was run.
- V2 host protocol, V3 container, V4 dispatch, V5 step and save analysis in this package.
