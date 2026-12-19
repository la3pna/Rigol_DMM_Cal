# DM3068 firmware research — revision 8

**Date:** 2026-12-18  
**Scope:** ordinary DM3068 01.01.00.01.10.00.00 and 01.01.00.01.11.00.00; DM3068U 01.01.00.04.24.29.00 for FPGA and resource comparison only.

This chapter extends V1–V7. It supersedes any suggestion that STEP 1001 safely restores original instrument-specific calibration. All evidence is offline; no physical hardware, no execution of vendor firmware, no SCPI traffic and no verified backup or restore. No full Blackfin decompilation is available. The new branch walk uses observed instruction widths and selected encodings, and is not a control-flow or side-effect proof. Adjacent dispatcher targets bound a physical code span, not necessarily the full reachable behavior of a step. All addresses are hexadecimal unless stated otherwise. Memory addresses and file offsets are distinct.

## 1. Inputs and reproducibility

The three supplied LDR images are decoded using `tools/extract_scpi_tree.py` and `tools/inspect_firmware.py`. Full input SHA-256 hashes are in `evidence/firmware_v8/manifest.json`. V8 checks the same two ordinary firmware profiles previously analyzed in V5–V7 and does not assume the special U version has an equivalent dispatcher. The vendor files are not included; preserve the original firmware and calibration archives privately.

Run from the repository root:

```sh
python tools/analyze_diagnostics_v8.py /path/to/0110.ldr /path/to/0111.ldr /path/to/3068U.ldr --output evidence/firmware_v8
python -m unittest discover -s tests -v
```

The LDR filenames can be arbitrary; the script reads the version from the file header. The program is version-specific and asserts the expected instruction patterns. Its evidence is CSV and JSON, not redistributable firmware or patched binaries. The test suite uses synthetic logs only. Standard library Python is sufficient for the V8 tools.

## 2. Diagnostic dispatcher inventory, 938–999

There are 62 numeric slots in this range per ordinary firmware, with 39 unique entry addresses per build. Twenty-four slots share the fallback branch. Some additional entries are simple jumps. Across the two versions the extractor records 78 branch spans, 1,196 immediate-address references, 774 candidate direct calls and 118 short jumps. The counts are evidence records, not 774 unique functions. For actual site addresses, see `diagnostic_branches.csv`, `diagnostic_literals.csv`, `diagnostic_calls.csv`, and `diagnostic_short_jumps.csv`.

Selected findings in 01.11:

| Step | Entry | Evidence and interpretation | Use status |
|---:|---|---|---|
| 938 | 0x9FD78 | long jump, no independent body in this span | unresolved |
| 939 | 0x9FD7C | argument processing and reference to 0xFF905384 | possible write, do not use |
| 940 | 0x9FE12 | eight typed address/value output formats; argument processing and error messages | candidate memory reader, unverified |
| 948 | 0x9FFC0 | call to 0xBC9A6 | unknown effect |
| 949 | 0x9FFC8 | prints 24 self-test result fields, codes 604–627 | report candidate |
| 950–957 | 0xA03EC onward | calibration coefficient report branches from V6 | report candidates |
| 960 | 0xA1982 | short jump | unresolved |
| 970 | 0xA1984 | argument validation, calls 0x9C436, 0x1242C | unknown effect |
| 974 | 0xA1A24 | calls known save candidate 0xE2CF4 at 0xA1A54 | potentially persistent write |
| 975 | 0xA1A6C | references BMP filename and rb+ mode | file operation candidate |
| 978 | 0xA1B7A | call and `stop!` message | state change candidate |
| 979 | 0xA1B8C | call and `start!` message | state change candidate |
| 983 | 0xA1BA2 | FPGA file references, length 0x124F8, calls FPGA-related routine | potentially reconfigures FPGA |
| 984 | 0xA1C14 | formatted 11 indexed hex values (0–a) | unknown diagnostic values |
| 985 | 0xA1CB6 | formatted measurement value and AZ code | measurement diagnostic candidate |
| 986 | 0xA1D5C | stores to candidate runtime variable and call | unknown effect |
| 988 | 0xA1D7A | formats one float-like value | unknown meaning |
| 989 | 0xA1DA8 | builds formatted self-test-like results | report candidate |
| 990 | 0xA1E54 | calls known save candidate 0xE2CF4 at 0xA1E84 | potentially persistent write |
| 995–999 | 0xA1E9C onward | multiple internal routines, including calibration-buffer reference at step 999 | potentially state-changing |

The branch identities and relevant format strings recur in 01.10. Do not probe this numeric range sequentially. In particular 974, 990, 1000 and 1001 are not diagnostic read commands; 983 may alter FPGA state. Unknown commands may affect relays, excitation sources, measurements, memory or instrument configuration.

## 3. Candidate typed memory read — step 940

This is the most relevant lead for lossless calibration backup. Both builds contain the same eight format strings and corresponding comparison/load instruction patterns in step 940. The branch entries are 0x9E78A (01.10) and 0x9FE12 (01.11). The code includes errors `cal cmd invalid!`, `u32DataType Error!` and `ADDR Error!`.

| Candidate selector (decimal) | Format label | Format string | 01.11 selector instruction site | 01.11 format-load site |
|---:|---|---|---|---|
| 1 | U8 | `Addr:0x%08X,U8:%d` | 0x9FEA2 | 0x9FEAC |
| 2 | U16 | `Addr:0x%08X,U16:%d` | 0x9FEBC | 0x9FEC6 |
| 41 | U32 | `Addr:0x%08X,U32:%d` | 0x9FED4 | 0x9FEE2 |
| 42 | S32 | `Addr:0x%08X,S32:%d` | 0x9FEF0 | 0x9FEFE |
| 43 | f32 | `Addr:0x%08X,f32:%f` | 0x9FF0C | 0x9FF2E |
| 81 | U64 | `Addr:0x%08X,U64:%ld` | 0x9FF3C | 0x9FF50 |
| 82 | S64 | `Addr:0x%08X,S64:%ld` | 0x9FF5E | 0x9FF72 |
| 83 | f64 | `Addr:0x%08X,f64:%lf` | 0x9FF80 | 0x9FF94 |

All include a newline. These are **internal selector candidates**, not a verified SCPI argument list. The immediate comparisons for 1 and 2 are 0x0C09 and 0x0C13. The 41–43 values are signed-7-bit immediate register loads (0x614B, 0x6153, 0x615B) before register equality checks. The 81–83 values are halfword immediates following 0xE123. The following sequences contain indirect data loads; U8, for example, uses 0x990A. See `memory_read_selectors.csv` for both versions. The integer formatting is not reliably unsigned for U32/U64: `%d` and `%ld` can produce signed or truncated output depending on ABI; floating formats cannot guarantee lossless reproduction of the bit pattern.

The exact ordering and numerical base of input arguments, the complete address validation, calibration-mode requirements, response destination, buffer size and effects of shared routines remain unknown. The branch resembles a typed memory inspection facility, but we have not established that arbitrary addresses, or even the calibration range, can be read over USB/LAN/GPIB. A device access violation is possible if used incorrectly. We do **not** supply a live command sequence based on guessed syntax.

### 3.1 Backup design, after verification

V6 established a 2112-byte copy from mapped flash 0x201F0000–0x201F083F to RAM 0xFF904CC4–0xFF905503. If the typed reader is verified, U8 output is preferred for lossless collection. Read the entire block twice without adjustment; require identical SHA-256 hashes. Keep raw logs, instrument model/serial/firmware, dates, transport and source provenance. Compare flash and RAM copies; they may legitimately differ if adjustments are unsaved. Keep independent images of both. Do not consider textual reports of 950–957 equivalent to a complete backup. No restore procedure is validated; a backup of this block may also omit other device-specific information.

`tools/assemble_u8_readback.py` is deliberately offline: it accepts only an independently obtained full set of U8 records, rejects malformed, out-of-range, missing and inconsistent bytes, tolerates repeated identical values, and creates a new 2112-byte output without overwriting files. It prints the source and data SHA-256. It sends no SCPI and cannot acquire a dump.

```sh
python tools/assemble_u8_readback.py captured_flash.txt --region flash --output cal_flash.bin
python tools/assemble_u8_readback.py captured_ram.txt --region ram --output cal_ram.bin
```

Five synthetic tests cover complete (reversed order, CRLF), incomplete, conflicting, out-of-range and invalid-byte logs. The presumed record syntax is based on firmware format strings, not on captured output. It may need adaptation when the actual transport framing is known.

## 4. Measurement and self-test diagnostics

STEP 985 formats a measurement value from words referenced at 0x00A97FC0 and 0x00A97FC4 (01.11) and a pair of words at 0xFF904CAC and 0xFF904CB0. The labels include `Measure Value:` and `Measure AZ value CODE:`. The addresses and actual loads indicate two distinct sources. The AZ address is outside and immediately before the calibration buffer, separated by 24 bytes from the buffer start. This is evidence of an autozero diagnostic path, **not** proof of access to unprocessed ADC samples. STEP 984 reports eleven hex values at indexed positions 0–a, using an immediate reference to 0x002E1222; the role of these values remains unknown. STEP 978 and 979 produce stop/start messages; their impact on acquisition is not established.

STEP 949 references 24 labeled result strings from `SELF_TEST Result @STEP0 Error->604` to `@STEP23 Error->627`. The error dictionary independently contains 28 self-test descriptions in both builds. This establishes a static mapping from report index to error identifier, not an electrical test specification or proof that STEP 949 performs the tests. Codes 601–603 and 628 are not part of this report span.

| Error | Meaning (paraphrased) |
|---|---|
| 601–603 | ADC noise at offset/fullscale and gain test |
| 604–606 | Common-drive tests for resistance, DCV, DCI |
| 607–609 | 200 V and 1000 V zero tests, input leakage |
| 610–613 | 0.2 µA source / DC x1, DCV and DCI autozero, precharge offset |
| 614–618 | DC 20 V gain, AC 200 mV zero, DC 200 V gain, DC x10 gain, DC 1000 V gain |
| 619–620 | Low and high current shunts |
| 621–624 | 1 µA, 10 µA, 100 µA and 1 mA resistance current-source tests |
| 625–628 | AC gain, frequency counter, capacitance and FPGA configuration |

The actual error strings and addresses are in `selftest_codes.csv`. These names suggest a measurement chain with an ADC, x1/x10 gain paths, switched current shunts, several resistance excitation currents, autozero and precharge, and frequency/counting hardware. They do not establish specific analog ICs, circuit topology, exact ADC architecture, sample rate, or test limits. Additional evidence includes a firmware error string for an AC flatness DAC convergence failure. A future hardware diagram must retain these caveats.

## 5. Further calibration initialization analysis

The V7 initializer analysis covered only ten zero stores. V8 interprets a longer straight-line tail of the same routine, beginning 0x426C / 0x43B4, ending exclusively 0x42E6 / 0x442E (01.10 / 01.11). The decoder tracks pointer-register immediate pairs, aligned 32-bit LDSTii reads/writes, an observed pointer copy, and FP-relative stack spills. It stops on unexpected instructions. It does not infer the preceding loops or all initializer effects.

The result is 32 32-bit stores to 128 distinct bytes per version. Pairing adjacent words at known eight-byte-aligned offsets gives 16 binary64 values, identical across both builds. Ten of the stores were already reported in V7. By matching the V6 report field names where possible, the initializer sets at least:

| Buffer offset(s) | Initializer writes | Interpretation |
|---|---|---|
| 0x5C0–0x5E7 | five binary64 zeros | DCV linearity offsets |
| 0x5E8, 0x5F0, 0x5F8 | three binary64 ones | within DCV linearity gain area |
| 0x610, 0x618, 0x620 | 0, 1, 0 | ACV linearity area |
| 0x628, 0x630, 0x638, 0x640, 0x648 | 0, 1, 0, 0, 0 | resistance linearity area |

The table of exact raw bytes and write sites is in `initializer_tail_stores.csv` and `initializer_tail_doubles.csv`. The observed 0 and 1 coefficient patterns are consistent with identity/nominal correction parameters. They strengthen the conclusion that the initializer overwrites at least some actual linearity calibration values with defaults. The complete initializer and the measurement-side correction formula (e.g. piecewise linear interpolation) remain unresolved. The values are not a replacement for an individual meter's calibration constants. No command to reset the calibration is recommended.

## 6. FPGA identified by configuration IDCODE

All three images contain a unique Xilinx synchronization signature 0xAA995566 at **file offset** 0x1CB035, preceded by padding. A big-endian Type-1 write packet 0x3001C001 at 0x1CB051 carries IDCODE 0x01C10093 (next word). Xilinx UG332 Table 12-4 identifies this as **Spartan-3E XC3S100E**, revision code zero in the image. The bitstream target is confirmed from the vendor table; physical package, speed grade and board population remain unverified. The source table is accessible as text; the attempted PDF screenshot was unavailable in the web environment.

A Type-1 FDRI header at 0x1CB079 has zero words and is followed by a Type-2 write at 0x1CB07D. The Type-2 count is 0x46A1 = 18,081 words, 72,324 bytes, with payload 0x1CB081–0x1DCB04 inclusive. The trailing words and exact complete bitstream framing are not yet decoded. The FPGA configuration's CRC algorithm, complete image size, register map and logic implementation are not established.

| Image | FDRI payload SHA-256 (prefix) |
|---|---|
| DM3068 01.10 | dd078072f9ca03f9 |
| DM3068 01.11 | dd078072f9ca03f9 |
| DM3068U | d789dd59f1cba7ed |

The two ordinary builds have identical FDRI payload hashes. The special U build differs, despite targeting the same FPGA array. A larger 75,000-byte window differs across all three images; it must not be confused with the FDRI data. See `fpga_identity.csv` for full hashes. The 01.11 diagnostic branch 983 also references a path naming a swallow FPGA project and a length argument of 0x124F8 (75,000). This does not prove that the full physical bitstream has that length or that the debug path is usable. Do not flash or cross-load the U and ordinary variants.

## 7. Networking, storage and local service UI

`architecture_strings.csv` identifies source paths from lwIP (DHCP, AutoIP, IPv4, ARP, TCP, UDP, sockets, memory, netif and timers), filesystem-related text, FPGA update names and hardware self-test strings. This supports the presence of an embedded lwIP stack in the Blackfin application. It does not establish the exact lwIP version or active network services. The firmware contains a separate FPGA update header signature, `RIGOL:DM3:FPGA UPDATE FILE`, and mentions `DM3068_Fpga.bin`. The update validator and flash erase/write policy remain unverified.

The original firmware container's resource range contains help/menu strings for password-restricted calibration, enabling/disabling calibration, offset/zero, gain, half-scale, saving a range's calibration, resetting range/all calibration to defaults, and self-test results. `service_resource_strings.csv` indexes the matching strings and **file offsets** across all three supplied images. Presence of these resources is not proof that an ordinary production firmware exposes the menu or that a particular password or button sequence works. No service password was inferred. Of particular relevance, the help text distinguishes defaults from saving the current range; this is consistent with the V7/V8 initializer evidence, not proof of a stored factory copy.

## 8. Remaining tasks and confidence

| Item | Current result |
|---|---|
| Host calibration protocol and SWALLOW mapping | statically established, V2 |
| Firmware layout, decompression, SCPI tables and dispatch | statically mapped, V3–V5 |
| Calibration block size and flash-to-RAM copy | statically established, V6 |
| Formatted coefficient report | static field map, transport unverified |
| Typed memory reader | strong candidate, exact call syntax and effects unverified |
| FPGA | XC3S100E bitstream target identified, FDRI payload comparison reproduced |
| Self-test | error dictionary and report-format mapping |
| Local service menu | resource evidence, access not established |
| Raw ADC | no confirmed raw sample output |
| Calibration math | partial initializer, no complete measurement-side formula |
| Binary backup and restore | no actual dump or safe restore verified |
| Flash integrity / update checksum | unknown |

The highest-value next task is resolving STEP 940's argument parser, address guard and output transport, then checking whether the calibration block can be read without altering hardware. Follow the numeric conversion helper (01.11 0x9C450 -> 0xF3FE0) and the SCPI wrapper rather than guessing an argument string. A full Blackfin decoder remains unavailable here: GNU binutils download was attempted and failed at DNS resolution. For external analysis, use reconstructed regions and an appropriate Blackfin disassembler. The source definition for Blackfin opcodes is available at https://gnu.googlesource.com/binutils-gdb/+/refs/tags/gdb-7.8-branchpoint/opcodes/bfin-dis.c . The FPGA identification source is Xilinx UG332, table 12-4: https://docs.amd.com/v/u/en-US/ug332 ; table text was checked at https://sy-dep-epc-lpc.web.cern.ch/components/datasheets/epc-lpc%20%28converters%29/XC3SxxxAN%20-%20UG332%20-%20XILINX.pdf .

V8 does not redistribute manufacturer binary files or workbooks. No GitHub upload was attempted in this revision; prior write access failed. All new tools are offline and no hardware has been tested.
