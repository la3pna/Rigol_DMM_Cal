# DM3068 output path, calibration defaults and SCPI inventory — V7

2026-12-18. Scope: ordinary DM3068 01.01.00.01.10.00.00 and 01.01.00.01.11.00.00; DM3058 01.01.00.02.03.01.00 for dictionary comparison only. This is an incremental static investigation, not a complete firmware decompilation. No instrument has been accessed, and no new command is approved for hardware use.

## 1. Diagnostic output and completion

V6 found the coefficient-reporting branches for STEP 950–957. The next stage examined the common output helper from entry through return. It spans 186 bytes in each build. With the two direct CALL encodings masked, the complete spans are byte-identical. This comparison is reproducible by `tools/analyze_output_and_defaults.py`; the hashes and address evidence are in `evidence/calibration_v7/`.

| Item | 01.10 | 01.11 |
|---|---|---|
| Output helper | 0xD5CE | 0xDABA |
| First called function | 0xCDC6 | 0xD2B2 |
| Second called function | 0xEE494 | 0xF0058 |
| Common completion tail | 0xA08F4 | 0xA2024 |
| Completion format pointer | 0xA819FC | 0xA81CD4 |

The helper repeatedly references 0x001813FD and 0x001814F8; it also loads the immediate 0x0528 (1320), consistent with indexed output buffers, and 0x0002000F on two alternate paths. The precise buffer layout, length checking, ownership of the selected output slot and return-code meaning have NOT been established. Do not treat 1320 as a proven maximum SCPI response size. The first and second callees remain only partially inspected. No conclusion can be drawn about the transport or truncation behavior. The ordinary calibration status output also uses this helper (V6 evidence).

The common completion tail loads `:CALIBRATION:STEP %d` as a format string and calls the same helper (01.11 instruction sites 0xA2026 and 0xA202E). This is evidence of a formatted step completion message, NOT proof that the response reaches the host, that it is newline terminated, or that it establishes successful adjustment. The final message alone must not be used to decide whether an operation succeeded. No `CALI:STEP?` query form is established for these diagnostics. Their branches may generate output in response to a command without query notation. Do not use a blind query loop to test them.

## 2. Calibration initialization is not a proven factory restore

The PC application labels STEP 1001 as a reset/restore operation. V5 and V6 located the corresponding initialization candidate at 0x3FDE / 0x411C. Both builds contain a `cal initial...` diagnostic and reference an identical 120-byte constant table:

| Item | 01.10 | 01.11 |
|---|---|---|
| Initializer entry | 0x3FDE | 0x411C |
| Constant table | 0x2E5A40 | 0x2E5BE0 |
| Verified local load/store sequence | 0x427C | 0x43C4 |

Interpreting the table as fifteen little-endian binary64 values yields `0, 1, -1, 0.95, 1.05, 10, 0.0006, 50, 0.06, 329, 0.00001, 60000, 600, 1e-11, 1e-9`. The sequence and raw words are recorded in `initializer_constants.csv`. These are observed numerical constants, not a complete default-calibration schema. Their roles are not all known.

### Verified local writes

A straight-line instruction sequence within the initializer loads two zero words from the constant table and writes ten 32-bit zero words into the active calibration buffer. The effective target addresses are computed from the LDSTii fields (scaled displacement, register and pointer). The byte union is exactly 40 bytes, offsets 0x5C0–0x5E7 inclusive, i.e. RAM 0xFF905284–0xFF9052AB inclusive. Cross-referencing V6 field labels identifies these as the five DCV_LINEAR Offset fields (indices 0 through 4, 8 bytes each).

This establishes an initializer that writes defaults into calibration RAM, rather than merely reading it. It does not establish that the initializer is reached unconditionally, that these values are final after all later processing, or that no separate factory copy exists. In particular, STEP 1001 is NOT a validated recovery route for instrument-specific coefficients. STEP 1002 still reaches the shared completion tail without a distinct restore call in the ordinary builds. Neither is a substitute for a backup.

The 40 bytes are already part of the 974-byte readback coverage in V6; this analysis adds semantics, not new unique byte coverage. The other 1138 bytes remain unmapped by diagnostic field loads.

## 3. Nonvolatile storage and backup status

Both ordinary firmware update containers contain an entirely erased final 64 KiB of the 2 MiB payload (all FF from file offset 0x1F0031). This includes the candidate 2112-byte calibration area. A vendor update file is therefore not an instrument-specific calibration backup. The candidate mapped flash address remains 0x201F0000. The physical sector layout, write-protection mechanism, extra factory copies and update behavior on actual hardware remain unverified; a 64 KiB erased span in the file is NOT proof of physical erase-sector size.

No verified binary export mechanism was found. The command dictionaries contain board memory tests, not an established raw-memory read. Do not invoke them for backup. A hardware acquisition path, if needed, should be based on verified device identification, electrical compatibility and a read-only procedure; never erase, program or inject test values to establish the layout. Preserve the original full dump and its SHA-256, and verify repeated reads before extracting the candidate block. The current offline decoder cannot acquire data or restore a device. A 2112-byte dump and the textual report are distinct evidence types, neither a validated restore image on its own.

## 4. SCPI inventory and version comparison

`tools/classify_scpi.py` creates a deduplicated inventory from V4's validated tree traversal. Each row retains the firmware build, long/short paths, tree bases, candidate handler addresses and conservative triage classification. The same path may be present in multiple compatibility trees. These are executable dictionary paths by the observed flags, not necessarily documented commands, working features, or 765 distinct commands. The exact mode mapping and argument grammar are not inferred.

| Firmware | Tree nodes | Executable entries including repetitions | Unique long paths |
|---|---:|---:|---:|
| DM3068 01.10 | 972 | 763 | 662 |
| DM3068 01.11 | 975 | 765 | 664 |
| DM3058 02.03.01 | 847 | 667 | 578 |

The only two additional unique long terminal paths in 01.11 versus 01.10 are `:SENSe:RESistance:LOWer:VOLTage` and `:SENSe:RESistance:LOWer:VOLTage?` (short paths `:SENS:RES:LOW:VOLT` and `:SENS:RES:LOW:VOLT?`). Candidate handler addresses in 01.11: 0xAEC48 and 0xAED10. The name suggests an option related to resistance measurement voltage, but neither its function, range, nor its argument/response syntax is verified. No unique terminal path was removed. This comparison does not establish that the behavior of unchanged paths is identical.

### Conservative triage for 01.11

| Category | Count |
|---|---:|
| Calibration restricted | 26 |
| Board/self-test, possible side effects | 5 |
| Service/configuration restricted | 13 |
| State or persistence | 7 |
| Identity query candidates | 3 |
| Other query, unverified | 308 |
| Other action, unverified | 302 |

The categories are generated by path patterns, not an exhaustive side-effect analysis. A question mark does not prove a harmless read. All argument and response fields are explicitly marked not established in the generated inventory (consult V2 separately for host-observed calibration sequences); no row is hardware verified. The inventory is not an automatic SCPI fuzzer, execution list or complete user manual. DM3068U is excluded because the strict tree traversal was not validated.

## 5. Reproduction

From the root of V7, using the two supplied original ordinary firmware files:

```sh
python tools/analyze_output_and_defaults.py /path/to/01.10/DM3068_System.ldr /path/to/01.11/DM3068_System.ldr --output evidence/calibration_v7
python tools/classify_scpi.py evidence/dispatch_v4 --output evidence/calibration_v7
```

Both commands were executed successfully on the supplied inputs. The first checks exact local instruction patterns, two normalized output helper hashes, the constant table, ten zero stores per build and the erased last 64 KiB. The second reproduces the dictionary counts and difference. Neither tool opens any instrument connection. Source firmware is intentionally not redistributed. Earlier documentation remains preserved; where an earlier text calls STEP 1001 a factory restore, the qualification here takes precedence.

## 6. Remaining priorities

1. Obtain a validated full Blackfin disassembler and reconstruct the two output callees, including append logic, status flags, actual transport selection, length and end-of-message handling. A complete output helper analysis is not yet done.
2. Map the rest of the initialization stores and distinguish defaults, factory coefficients and active user values; identify checksum and nonvolatile write semantics. Investigate numeric correction algorithms, starting with the five DCV linearity segments.
3. Establish a verifiably read-only acquisition method for the full calibration block; do not equate text readback or board self-test with backup.
4. Expand the SCPI inventory into a syntax/response reference by comparing the official manual, host sequence and individually validated handlers. Keep unverified commands disabled in any future software.
5. When hardware is available, perform documented identity and as-found tests before considering diagnostic output. Do not adjust or save until original calibration data have been safely preserved and a recovery procedure established.

Instruction semantics reference: GNU binutils Blackfin decoder (`decode_LDSTii_0`, relative CALL), https://gnu.googlesource.com/binutils-gdb/+/refs/tags/gdb-7.8-branchpoint/opcodes/bfin-dis.c . Only selected instruction patterns were decoded here, not the full firmware. No new hardware results, complete correction formula, checksum or restore method are claimed.
