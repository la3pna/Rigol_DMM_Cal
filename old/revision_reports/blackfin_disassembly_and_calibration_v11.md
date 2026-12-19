# DM3068 firmware research V11 — GNU Blackfin disassembly and DCV calibration worker

## Scope and reproducibility

The user supplied `binutils-2.44.tar.xz`, SHA-256 `ce2017e059d63e67ddb9240e9d4ec49c2893605035cd60e92ad53177f4377237`. GNU Binutils 2.44 was successfully configured and built for `bfin-elf` on Linux. The build command completed with exit status 0; GNU objdump recognizes `elf32-bfin`. The build was offline using the supplied source. This revision supersedes the previous toolchain blocker. The source archive is not bundled; retain it separately. No hardware was accessed. No firmware has been executed, updated or modified.

To reproduce, first use `tools/build_blackfin_objdump.sh` (requires GCC, make, tar/xz and ordinary build dependencies) with the local source archive. Recreate the seven analysis-only ELF files using V10's `inventory_firmware_v10.py --local-images`. Run:

```sh
python tools/analyze_disassembly_v11.py \
  --objdump /path/to/build/build/binutils/objdump \
  --elf-dir /path/to/v10-local-images \
  --listings /path/to/private-listings \
  --output evidence/firmware_v11 \
  --v10 evidence/firmware_v10
```

The full listings are kept separately from the research documentation. SHA-256 of listings depends on the embedded ELF pathname in the objdump header; ELF hashes are independently recorded. `objdump -d -z` sweeps only the sections V10 marked executable candidates, including parallel bundles. This is **not** a complete program decompilation, validated control-flow graph or proof that every byte is code. GNU's printed duplicate `0x0x` prefixes are handled by the parser. Parallel continuation byte rows are not counted as separate instructions. The reported numbers are records of decoded instructions/bundles; no estimate of the total number of true runtime functions is made. The source archive hash is computed locally, not a verified upstream signature.

## 1. Whole-image disassembly and validation

| Firmware | Stage | Decoded records | Direct calls | Register-indirect calls | V10 direct-call patterns rejected |
|---|---|---:|---:|---:|---:|
| DM3068 01.10 | application | 428876 | 22259 | 1239 | 102 |
| DM3068 01.11 | application | 432217 | 20929 | 2295 | 116 |
| DM3058 02.03.01 | application | 385585 | 19984 | 567 | 99 |
| DM3068U 04.24.29 | application | 404381 | 19575 | 1990 | 71 |
| Three DM3068 boot images | each | 1351 | 1 | 9 | 0 |

Total 1,655,112 instruction records, 82,750 direct calls and 6,118 indirect calls, counting all seven images separately (boot images duplicate each other). In every image, every GNU-decoded direct call is present at the same site and target in the previous pattern-based inventory; 388 older candidate call sites are not GNU-decoded direct calls at their linear instruction boundaries. None of the matching targets disagree. All decoded direct targets land on a decoded boundary in the corresponding candidate code regions. This supports the earlier call-target formula but shows that halfword scanning overcounted calls. It does not resolve indirect calls, establish function boundaries or validate reachability. The per-image summary reports LINK records, parallel bundles, illegal-instruction marker counts and file hashes; zero ILLEGAL markers is not proof of code/data separation.

## 2. Calibration requests and asynchronous completion

GNU disassembly confirms the previously extracted STEP wrapper/stub path. For 01.11 the function at 0x8E604 calls 0x9ED86 and returns zero. The three DCV command groups (100–104, 110–114, 120–124) set two one-byte flags and a one-byte operation selector, then jump to the common completion path. The same sequence occurs in 01.10 with relocated data addresses.

| State variable | FW 01.10 | FW 01.11 | Observed behavior |
|---|---|---|---|
| Calibration status | 0x00180114 | 0x00180114 | STEP sets 1; status helper reads byte; worker clears it to 0 |
| Additional flag | 0x00A9788B | 0x00A97A6B | STEP sets 1; other paths read it; exact role unresolved |
| Operation selector | 0x00A94DFC | 0x00A94FDC | 1 = offset, 2 = positive gain, 3 = negative gain in DCV branches |

| Operation | FW 01.10 dispatch | FW 01.11 dispatch |
|---|---|---|
| Offset | 0x9E18A | 0x9F812 |
| Positive gain | 0x9E1B0 | 0x9F838 |
| Negative gain | 0x9E1D6 | 0x9F85E |
| Status helper | 0x8D28C | 0x8E61A |
| DCV coefficient worker | 0x42E8 | 0x4430 |

In 01.11, status helper 0x8E626 reads the status byte, then passes it to output helper at 0xDABA. The DCV worker branches by operation at 0x444A–0x4476, computes/writes calibration data, and at 0x45A0–0x45AC clears the status byte. 01.10 worker entry and field stores match the same data layout. This supports a request/completion state-machine architecture rather than synchronous coefficient calculation in the SCPI wrapper. The scheduler, request parameters and all error/status semantics are not fully reconstructed; a status value is not proof of valid calibration.

## 3. DCV range structure (new independent write-side evidence)

The worker explicitly uses `40 * range_index` (0x28) and a base pointer of 0xFF904CC4. It writes each field using paired 32-bit stores. The following offsets are relative to the calibration buffer, plus `0x28 * range_index`.

| Offset | Observed writes, 01.11 | Interpretation |
|---|---|---|
| 0x04 | 0x46F2 and 0x46EC | Offset; copies incoming measurement pair |
| 0x0C | 0x4602 and 0x460A parallel bundles | Positive gain/slope result |
| 0x14 | 0x44D0 and 0x44D8 parallel bundles | Negative gain/slope result |
| 0x1C | 0x4630 and 0x4632 | Incoming positive calibration measurement |
| 0x24 | 0x44FE and 0x4500 | Incoming negative calibration measurement |

This is stronger evidence than V6's diagnostic print labels, which alias several of these fields. It confirms that the five 8-byte positions exist as separate stored values even when the diagnostic printer reuses addresses. Exact unit, scale, index-to-range mapping and semantics of the two stored measurement pairs remain to be validated. The earlier output-based map must not be treated as authoritative.

### Arithmetic candidate

In the positive branch, 0x45B0–0x45D4 loads the offset and the incoming pair, then calls 0xF5068. That short helper toggles bit 31 of the high word of operand 2 and jumps to a shared binary64 addition candidate at 0xFFA0F9CE. This is compelling evidence of double subtraction. The result is passed as the second operand to 0xFFA0F838, with a pair from the runtime reference table at 0x00180D78 + 0x28*range + 0x18 as operand 1. The helper extracts 11-bit exponents, subtracts them, adds exponent bias 1023, handles significands, and computes the sign from XOR. This supports binary64 division. The negative branch uses the reference pair at +0x10 instead. The result is stored in the distinct slope field. The corresponding 01.10 worker uses direct arithmetic helper calls instead of the internal-code indirect calls.

Provisional dataflow (not an exact recovered source function):

```
offset = input_at_zero
positive_slope = positive_reference / (input_at_positive_reference - offset)
negative_slope = negative_reference / (input_at_negative_reference - offset)
```

This interpretation is strong but conditional on fully confirming arithmetic helper behavior and units. No numerical emulation or physical measurement has validated the formula, and no claim is made about the subsequent measurement correction or piecewise ADC linearity. The worker also calls limit/comparison candidates; their thresholds and error effects remain unresolved. Similar DCI code in 01.11 at 0x473A onward uses 40-byte range strides and offsets around 0x2FC; resistance workers also write coefficient pairs. These are priority targets for the next revision.

## 4. Calibration flash storage — write length independently resolved

The full disassembly corroborates the V6 read copy of exactly 2112 bytes from 0x201F0000 to 0xFF904CC4 (FW 01.11 0xE24F2–0xE252C). The save wrapper (0xE2CF4 / 0xE117A) passes 0x201F0000 to the erase candidate, then passes offset 0x1F0000, length 0x840, stride selector 1, and the RAM source pointer to a programming helper (01.11 0x15AB0; 01.10 0x153D0). For this call, the helper divides the length by 4, reads one 32-bit word from the input per iteration, and sends two 16-bit halves to the lower-level routine. It advances the target address by 2 per halfword. 0x840 is divisible by 4, yielding 528 words and 1056 halfword operations, totaling exactly 2112 bytes. The low-level routine at 01.11 0x15936 issues NOR-style AA/55/A0 command sequences and writes a halfword, with synchronization and polling. This is static evidence of a 16-bit NOR programming path; actual erase-sector size, return/error handling, protection and device part are still unknown. The save wrapper calls erase before programming. No checksum calculation is visible in this small wrapper; other paths may compute or validate checksums. Do not perform a restore or flash erase based on this evidence.

## 5. STEP 940 and numeric conversion

GNU disassembly confirms a NUL-terminated-token traversal (including hardware LSETUP loops), conversion of the first and second argument slots, and local typed memory loads. The previous handwritten decoder missed those loop and register semantics. The helper 0x9C450 explicitly passes base 10 and a null end pointer to 0xF3FE0. The latter scans digits, performs unsigned comparisons for overflow, invokes an unsigned division candidate (0xF6E70), sets a candidate errno value 34 and saturates to all ones on its overflow path, and handles a leading sign. These features strongly favor an unsigned-long conversion routine over a signed-long routine, although its library identity and exact full-parser behavior are not proven. The wrapper discards the end pointer. Other SCPI grammar, limits, transport and state changes remain unresolved. No live command has been sent. No end-to-end safe backup path is established. Full binary backup and restore remain separate problems.

## 6. Files and next steps

`evidence/firmware_v11/linear_summary.csv` and `summary.json`: counts and hashes. `direct_calls.csv`: site/target audit with boundary and LINK candidates. `state_references.csv`: adjacent decoded references to the three request-state variables in both versions. `focused_instructions.csv`: selected instructions for the worker, dispatch, status, parser and storage; GNU assembly syntax retained. Build configuration and version information are also preserved. The full assembly listings (vendor-derived) are separate and intended for private analysis. Original firmware and source tarball are not duplicated in this archive.

Next: reconstruct function boundaries from SCPI/table/branch seeds and direct/indirect calls, identify floating-point library helpers with confidence, trace DCV worker callers and measurement-side coefficient reads, resolve ADC and FPGA bus interface, inspect the actual scheduler and output transport, and build a versioned consolidated technical reference. A full disassembly is available now, not full semantic reverse engineering. No new GitHub write was attempted.
