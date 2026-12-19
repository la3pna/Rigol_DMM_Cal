# Rigol DM3068 — firmware architecture and subsystem analysis (V12)

**Analysis date:** 2026-12-18.  
**Scope:** static, offline analysis of four supplied Blackfin application images and three boot images. This is a continuation of V2–V11, expanding from calibration to normal instrument operation. No instrument has been accessed, no firmware executed or modified, and no measurement or update has been tested on hardware.

**Reading convention:** addresses are reconstructed Blackfin virtual memory addresses, hexadecimal; unless explicitly stated otherwise they refer to ordinary DM3068 version `01.01.00.01.11.00.00` (01.11). Names such as `measurement_shared` are researcher-assigned names, not recovered manufacturer symbols. “Observed” means decoded instructions/data support the statement; “inferred” means interpretation of those instructions (often strong but not dynamically validated). A candidate command path in a table is not a guarantee of a supported command or its safe use. Preserve original firmware files separately; no commands in this document are instructions to adjust or reflash a meter.

## 1. What was analyzed, and how much

A working GNU Binutils 2.44 Blackfin objdump was rebuilt locally from the supplied source. Its application listings from V11 were independently byte-checked against the reconstructed LDR images in this revision; the previously missing SDRAM boot code was exported and newly disassembled. V10/V11's code-section choices are candidates: a linear instruction stream may include embedded data, and executable code outside those sections may be omitted. This is not source-code recovery.

| Image | Verified listing bytes | Decoded records (bundles counted once) | LINK entry candidates | Direct calls | Register calls resolved locally | Indirect calls unresolved |
|---|---:|---:|---:|---:|---:|---:|
| DM3068 01.10 | 1,142,264 | 428,876 | 4,452 | 22,259 | 949 | 290 |
| DM3068 01.11 | 1,151,288 | 432,217 | 4,464 | 20,929 | 2,004 | 291 |
| DM3058 02.03.01 | 1,019,530 | 385,585 | 4,083 | 19,984 | 278 | 289 |
| DM3068U 04.24.29 | 1,080,898 | 404,381 | 4,289 | 19,575 | 1,746 | 244 |
| DM3068 boot (each of 3 builds) | 109,982 | 44,680 | not enumerated | 1,320 | 10 | 23 |

Across the four applications there are 82,747 directly decoded call sites and 4,977 immediate-register call sites resolved by identifying adjacent low/high pointer construction immediately before CALL. All resolved targets are decoded boundaries in the corresponding image. In 01.11 this resolves 2,004 of 2,295 register-call sites (87.3% by this metric). **This is not 87.3% semantic completeness.** 1,114 register calls across the four images remain unresolved by that deliberately strict heuristic. Register jumps, pointer tables, interrupt-driven paths and DMA are separate problems.

A conservative local control-flow traversal begins at every decoded LINK and ends at the next LINK (maximum 64 KiB); follows ordinary fall-through and immediate jumps, stops at register jumps and returns. The union sizes are 349,702 / 352,514 / 291,999 / 334,946 instruction records in the four application images respectively. Hardware loops and indirect transfers are not fully represented; the bounds may split or incorrectly join functions. LINKs may occur in data, and genuine functions may have no LINK. The numbers are tool outputs rather than true function counts or coverage estimates of behavior.

The machine-readable evidence records site, address, decoded boundary, immediate references, potential MMIO accesses, local call graph and SCPI associations; see §12. Previous calibration, service, update and FPGA observations are retained, with superseded statements explicitly noted.

## 2. Working architecture model

```mermaid
flowchart TD
    A[Boot L1 startup] --> B[Boot SDRAM updater / NOR loader]
    B --> C[LZMA decode and LDR loader]
    C --> D[Application startup]
    D --> E[SCPI / legacy command dispatch]
    D --> F[Measurement state and event handling]
    E --> G[Mode, range, trigger, NPLC configuration]
    G --> F
    F --> H[ADC / FPGA and analog front end: incomplete]
    H --> I[Binary64 measurement and correction]
    J[Calibration coefficients in RAM] --> I
    K[NOR calibration page] --> J
    I --> L[Result buffers and statistics]
    L --> M[Formatted channel output]
    L --> N[Display and secondary measurements]
    E --> M
    D --> O[LAN / GPIB / RS232 / USB-related services]
    M -. final transport mapping incomplete .-> O
```

This diagram integrates observed paths; arrows involving hardware, scheduler, or transport are not complete traced call graphs. Boot and application are separate address spaces/stages: both can use the same address for different purposes. Earlier evidence of RTOS-style resources, FPGA bitstream, USB and nonvolatile storage remains in V8–V11.

## 3. Command dispatch and transport-facing behavior

### 3.1 Cross-version command dictionaries

| Firmware | Terminal records | Distinct case-insensitive path strings | Distinct handler pointers | Handler starts decoded as LINK |
|---|---:|---:|---:|---:|
| 01.10 | 763 | 662 | 674 | 763/763 records |
| 01.11 | 765 | 664 | 674 | 765/765 records |
| DM3058 | 667 | 578 | 588 | 667/667 records |
| DM3068U | 423 | 423 | 423 | 423/423 records |

These counts include alternative command trees/aliases and duplicates; distinct path strings are not necessarily distinct operations or wire-accessible commands. Query and setter suffixes are distinct. In 01.11, prominent root groups (terminal rows including duplicates): SENSE 203, SYSTEM 101, CALCULATE 50, CALIBRATION 48, MEASURE 37, TRIGGER 28, STATUS 27, UTILITY 21, RATE 15, FUNCTION2 13, ANYSENSOR 12, CONFIGURE 12, DATA 10, FETCH 8, SAMPLE 8, DISPLAY 7, FORMAT 5, BOARDTEST 4. In addition are IEEE-488.2 common commands and legacy short commands. Exact paths, handler addresses and local calls are in `scpi_handler_calls.csv`; `scpi_families.csv` provides counts across all four. This documents which families occur, not a validated replacement for the programming manual.

**New: DM3068U tree recovery.** V4 could not traverse the U tree strictly. V12 finds 561 structurally plausible consecutive 16-byte records from 0x2FD61C; the function-pointer vector immediately follows at 0x2FF92C. All 423 terminal indices (0 through 422 inclusive) refer to decoded LINK starts. Two original sibling pointers go beyond the table: node 560 (under ANYSensor) → 561, and node 548 (root) → 562. A tolerant offline traversal stops at these links and visits all 561 records. The input is unchanged; the cause of the links and whether/how the running parser treats them remain unknown. U has a different tree organization (e.g. SENSe:MEASure) and fewer aliases; do not translate commands or firmware identities solely on pointer similarities.

### 3.2 Wrapper and result channel

In 01.11 many command handlers call 0x7CB6, compare returned argument count, obtain an argument using 0x8348, call an implementation service and finally call 0xDF66. Other wrappers skip some of these when no argument is needed. The route is corroborated by decoded calls at all terminal handler entries.

At 0xDABA (shared formatted-output helper):
- channel number byte 0x1813FD is used with stride 0x528 (1320 bytes);
- pointer field at 0x1814F8 + 1320 × channel is used as destination;
- formatter candidate 0xF0058 is called at 0xDB1A;
- the destination pointer advances by a nonnegative character count.

At 0xDF66, the same channel stride is used before calling 0x73CE with an object fetched from 0xA965E4. A flag at 0x1813E4 can trigger a second object from 0xA965EC. This is a common channel completion/notification candidate, not proof that the bytes have been sent. The final mapping of individual channels to Ethernet, USB, serial and GPIB needs additional work.

| Group / path | Implementation evidence |
|---|---|
| *IDN? | Wrapper 0xB5AC8 → 0x9CD20. Constructed format at 0xA80704 is `%s,%s,%s,%s`; helpers including 0xE2F68 and 0xE2FAA supply metadata/version fields. |
| SYST:VERS? | 0xB8D26 → 0xE65C. Literal returned through %s is 1999.0 (SCPI version, not firmware revision). |
| SYST:ERR? | 0xB8D10 → 0xE9D4, gets an entry via 0xB00C and formats it using %s. Queue internals not completely traced. |
| *CLS | 0xB5A34 → 0xE082, clears status bytes/flags. |
| *RST | 0xB5B0A calls 0xEDBEC, 0xE373E, 0xC3374, 0x780FE, 0xEDC5E and completion; writes zero to 0x19BF48. Not established as calibration or factory reset. |
| *TST? | 0xB5BC8 → 0xBC5EC, conditional output from test path; V8 inventories 28 self-test codes. No tests run. |

## 4. Mode selection and ordinary measurements

Eleven named measurement operations converge on the same service in all four applications. IDs below were checked at the register assignment preceding the shared call; parent handlers also confirmed against vector/SCPI evidence. These are internal mode IDs, not numeric SCPI strings to send. U has separate temperature-related entries, but no corresponding mode 8 assignment has been established by this call analysis.

| Operation | Mode | DM3068 01.11 wrapper → service | U service |
|---|---:|---|---|
| DC voltage | 0 | B6448 → 88410 | 81418 |
| AC voltage | 1 | B676C → 88578 | 813D4 |
| DC current | 2 | B68B0 → 885DA | 8125E |
| AC current | 3 | B6AE4 → 8865A | 8121A |
| 2-wire resistance | 4 | B6C28 → 886BA | 81390 |
| 4-wire resistance | 5 | B6D6C → 8871A | 81308 |
| Continuity | 6 | B7138 → 8883A | 811F8 |
| Diode | 7 | B7228 → 88A80 | 812A2 |
| Frequency | 9 | B6EB0 → 8877A | 812C4 |
| Period | 10 | B6FF4 → 887DA | 8134C |
| Capacitance | 11 | B727C → 88AB0 | 811B4 |

Shared measurement entry points: 01.10 = 0x9CABC; 01.11 = 0x9E0FC; DM3058 = 0x92422; U = 0x94886. The per-version evidence table maps wrapper, service, mode assignment and call site. 01.11 normal command paths set R1=0, R2=1; U passes additional range/argument pointers and is not a drop-in replacement.

The 01.11 service compares/updates mode state at 0x19BEB8 and 0xA97D40, calls 0x9C310/0x9CF9C if it changes, sets one-byte flags 0x19BE62/0x19BE63, uses a trigger helper 0xF3D4 and event-like helper 0xECB50 (9,0) on a conditional path, and formats shared binary64 result at 0xB30E84 using `%10.8E` through 0xDABA. It also copies 0xA97904 to 0xA9790C. The hardware conversion timing, when a new result becomes available, and whether every command returns a fresh measurement are not established.

A mode-indexed configuration area at 0xA97D40 uses a 20-byte stride. 0x9E202 queries the range byte at 0xA97D4D + 20 × mode; selector low nibble at 0x19BEE4 equal to 2 causes a one-based return adjustment. 0x9E2E6 handles numeric range selection and MIN/MAX/DEF strings; flag at 0xA97D4C + 20 × mode participates. Numeric enum-to-physical-range mapping and relay switch timing need more work.

Two result-processing candidates (0x11C58, 0x78DE6) update 0xB30E84 and alternate 0xB30E74. 0x78DE6 is called by 0x7F7B4; the first candidate's full reachability is not established. 0x8043E calls the correction dispatcher with current mode, per-mode range byte, and sample pointer 0xA97930; then uses the corrected value for threshold processing.

## 5. Measurement correction — normal-operation math independent of adjustment

This is the key extension of V11. V11 inferred how gain is generated; V12 independently recovers the code that **reads and applies** those coefficients.

Common dispatcher 0x63E0 takes R0=mode, R1=range, R2=pointer to binary64 sample. It checks byte 0xA97A7C (zero bypasses correction) and calibration-status byte 0x180114, then uses one of two jump tables. The normal path changes the sample in place. Coefficient base B=0xFF904CC4; range indices below refer to internal indices, not physical range labels. V6/V11 show 2112 bytes copied from NOR 0x201F0000 to B.

| Mode | Normal branch (table 0x2E5CC8) | Active-calibration branch (table 0x2E5C98) |
|---:|---|---|
| 0 DCV | 66F6 | 66CC |
| 1 ACV | 6C54 | 66C2 |
| 2 DCI | 6BBC | 66B8 |
| 3 ACI | 6B00 | 64D4 |
| 4 2WR | 6A76 | 64CA |
| 5 4WR | 69CC | 64C0 |
| 6 continuity | 693E | 65C2 |
| 7 diode | 68B0 | 65C2 |
| 8 unidentified here | 6D36 | 65C2 |
| 9 frequency | 688E | 644C |
| 10 period | 682A | 65C2 |
| 11 capacitance | 6788 | 6442 |

### 5.1 Common software floating point

| Entry | Interpretation and evidence |
|---|---|
| 0xF5068 | Subtraction: flips sign bit of second high-word operand and dispatches into 0xFFA0F9CE addition path. |
| 0xFFA0FC40 | Binary64 multiplication: exponent sum, bias 1023 correction, significand arithmetic and sign XOR. |
| 0xFFA0F838 | Binary64 division: exponent difference and bias. |
| 0xF5008 | Comparison with NaN/equality/signed-zero handling; interpreted as ordered less-than flag. |
| 0xF6CD8 | Square-root candidate, based on AC and statistics call contexts. Instruction-level numerical emulation still outstanding. |

The following equations are inferred dataflow, not recovered vendor source or lab-validated precision specifications.

### 5.2 DC voltage and DC current

DCV normal branch 0x66F6–0x6787 reads coefficients from B + 40r. Offset at +0x04, positive gain at +0x0C, negative gain at +0x14, each little-endian binary64. At 0x671A it subtracts offset; at 0x6738 it compares offset and input; at 0x6760/0x6780 it multiplies by selected gain and stores two words back through the sample pointer.

```text
d = input - offset[r]
corrected = d * (positive_gain[r] if input > offset[r] else negative_gain[r])
```

Equality produces zero for ordinary finite coefficients. This result matches V11's independent calibration-worker writes and confirms separate gains rather than one shared slope. DCI branch 0x6BBC–0x6C53 has the same arithmetic and stride 40, with offset at B+0x2FC+40r, gains at B+0x304+40r and B+0x30C+40r. Coefficient fields are the exact RAM byte offsets; not instructions for editing them.

### 5.3 AC voltage and AC current

ACV branch 0x6C54–0x6D35 reads offset `o` at B+0x3F4+20r and gain `g` at B+0x3EC+20r. It first compares offset/input (helper 0xFFA0FE48; exact comparator semantics not fully analyzed). Then two multiplications form input² and offset²; 0x6CE8 subtracts; a sign/zero check precedes 0x6D1A sqrt candidate; 0x6D30 multiplies by gain. Zero constant (binary64 0.0 at 0x2E5BE0) on rejected path.

ACI branch 0x6B00–0x6BBB similarly squares offset at B+0x458+20r and input, subtracts at 0x6B58, checks the difference, then calls sqrt candidate at 0x6B98 and scales by B+0x450+20r.

```text
if accepted_by_checks:
    y = g * sqrt(x*x - o*o)
else:
    y = 0
```

Thus there is strong evidence for quadrature removal of a calibrated zero/noise component in the AC correction path, rather than a simple linear offset. **The underlying RMS conversion (analog or DSP/FPGA), frequency-response correction elsewhere, settling and input clipping are not established.** Do not equate this postprocessing expression with a complete true-RMS acquisition algorithm.

### 5.4 Resistance, continuity, diode, frequency and capacitance

| Mode | Observed operations / location | Interpretation |
|---|---|---|
| 2WR | 0x6A76; 40-byte stride; offset B+0xCC+40r, gain B+0xD4+40r | Offset removal using absolute signed difference, scaled by gain; range==6 maps to 5; other out-of-range indices bypass correction. |
| 4WR | 0x69CC; offset B+0x1E4+40r, gain B+0x1EC+40r; analogous range logic | Same magnitude-of-difference correction using separate coefficient group. |
| Continuity | 0x693E; offset at 0xFF904DB8, gain at 0xFF904DC0 | Difference is made nonnegative then multiplied by gain; buzzer threshold/timing not established here. |
| Diode | 0x68B0; chooses coefficients based on byte 0xA97DD9, references DCV-related records | Offset subtraction and sign-selected gain; precise diode excitation path and coefficient mapping need more verification. |
| Frequency | 0x688E; B+0x558 (0xFF90521C) | Multiply binary64 frequency-like sample by a scale coefficient. |
| Period | 0x682A; same scale coefficient, then 1.0/scaled sample | Reciprocates nonzero scaled value, zero result for zero path; confirms shared frequency/period correction relationship. |
| Capacitance | 0x6788; 16-byte coefficient stride; +0x4D0 gain, +0x4C8 offset; float-derived multiplier based on 0x19BFA4 | Multiplies raw input by selected multiplier and gain, then subtracts offset. Exact external timing/charge/discharge and units remain unresolved. |

The calibration branch/gain creation and normal correction are separate paths. Analog overload, safety relays, hardware linearity and possible additional correction before the dispatcher must still be studied. These results must not be used as a service calibration recipe.

## 6. Integration timing, aperture and autozero

NPLC wrapper 0xAFB5C → 0x9517A → 0xA4808 accepts minimum/min, maximum/max, default/def and numeric path. A single-precision constant 1000.0 (0x447A0000) is used to scale the numeric input, with comparison against integer cases 6, 20, 60, 200, 1000, 2000, 10000, 100000. Strong candidate nominal NPLC list: 0.006, 0.02, 0.06, 0.2, 1, 2, 10, 100. Default branch stores 10000, min 6, max 100000. Values are stored in per-mode fields around 0xA97D54 + 20m, and timing state near 0x19C0A4 + 4m; another state byte is 0xA97D4E + 20m. Exact numerical parser acceptance and physical acquisition times are unverified.

Aperture wrapper 0xAF794 → 0x94FB6 → 0xA4348 reads binary64 constants 0.0001 (0xA809F8), 1.0 (0xA807E8), 0.1 (0xA80500). These are the MIN/MAX/DEF path values. Storage around 0x19C114 uses mode-dependent indexing. This is an input/configuration bound, not proof of instrument timing at those values. Actual aperture versus power-line frequency and autoranging/autozero overhead remains open.

Autozero wrapper 0xB03FC → 0x983CE → 0xA56B2 accepts on/1, off/0 and once. Conditional implementation entry paths around 0x82B3C, 0x82BD0, 0x82B88 reference separate objects at 0xA7F0B8/0xA7F0E8/0xA7F0D0. Event-like call 0xEB2EC and state at 0x19C174 occur in these branches. Service identifies three behaviors; actual ADC zero conversion schedule and hardware sequencing are unresolved.

## 7. Triggering and buffered readings

| Path | Wrapper → service | Implementation evidence |
|---|---|---|
| TRIG:COUN | 0xB396E → 0x9618E | MIN/MAX/DEF/INF tokens, count at 0xAD4F1C+4. |
| TRIG:SOUR | 0xB3DFA → 0x970DC | immediate/imm, bus, external/ext, internal/int strings; trigger state 0x19BF24 and 16-bit source 0x19BF28; measuring-state error 263. |
| INIT:IMM | 0xA9410 → 0x97772 | Acquisition setup, flags, resets measurement buffer pointer to 0x600000. |
| READ? | 0xA957C → 0x97A0C | Acquisition setup and trigger/event logic (event-like 0x10). |
| FETC? | 0xA8EE0 → 0x92112 | Uses count product and existing buffer position, passes selected data to typed output 0xDB74. |
| ABOR | 0xB4026 → 0x98880 | Abort service identified; all state transitions not analyzed. |

The acquisition paths set count and control fields including 0x19BF38; count candidates are product of fields 0xAD4F1C+4 and +0xC, or latter alone depending on mode/branch. Pointer 0xA97900 tracks the current measurement buffer; FETCH selects N × 8 bytes immediately preceding the pointer (binary64 entries), then calls typed output helper 0xDB74 at 0x92152 / 0x921EC with datatype code candidate 7. This is consistent with retrieval of recorded results, distinct from initiating an acquisition. Wire format (ASCII vs binary, framing, ordering), buffer capacity, wraparound, behavior for large counts and synchronization not proven. Do not confuse this application-stage address 0x600000 with the boot-stage decompression buffer.

## 8. Statistics, math, display

### 8.1 Accumulator and standard deviation

A shared statistics structure at 0xA97FD4 is directly read by query services.

| Byte offset | Interpretation | Read helper |
|---|---|---|
| +0x00 | enable/status byte | multiple |
| +0x04 | mode selector | multiple |
| +0x10 | minimum (binary64) | 0x77484 |
| +0x18 | maximum | 0x7746A |
| +0x20 | mean | 0x77450 |
| +0x28 | 64-bit count | 0x7741C |
| +0x30 | std deviation | 0x77436 |

0x7749E initializes count to zero, min to +9.9e37, max to −9.9e37, stddev zero. Update function 0x775C4 called from 0x7817C at 0x78246 (result from 0xB30E84/0xB30E74 selected by flags). Code at 0x77B52–0x77D0C supports an online Welford-style update:

```text
new_mean = old_mean + (x - old_mean) / (n + 1)
new_M2   = old_M2 + (x - old_mean) * (x - new_mean)
stddev   = sqrt(new_M2 / n)   # when prior count n > 0, candidate sample SD
```

Temporary accumulator pairs: 0x19BFAC, 0x19BFB4, 0x19BFBC, 0x19BFC4. Division at 0x77CFA uses prior count candidate before increment at 0x77D36/38, consistent with sample standard deviation for n+1. A byte at 0x2E11CE conditions count advance. First sample, overload, reset and other flag-specific variants need numerical validation; this formula describes the identified normal branch, not every case.

Average count/max/min/mean query services in area 0x90556–0x905C2 expose the stored fields via format routines. 0x905C2 calculates max−min using 0xF5068 and 0xF55D8 processing. 0x9060C emits std only when enable byte=1 and mode=1, otherwise text 0. CALC:AVER:CLE reaches 0x9056A → 0x8C5B0 with “off”; latter calls 0x774E0 and 0x9C4F6. It is not merely a directly observed zeroing of accumulator fields; the state effects deserve testing separately.

### 8.2 Other math features

CALC:DB? service 0x8CD46 and dBm service 0x8D3B6 expose shared result 0xB30AA4 when mode/state checks permit. Their complete logarithmic conversion and reference-impedance selection have not been traced. REL, HOLD, comparator/limit testing, peak, secondary function and AnySensor command families exist with wrapper/call mapping in CSV. Do not infer actual interpolation or conversion algorithms from the names alone.

### 8.3 Display bitmap reconstruction

New direct data evidence: DISP:DATA? 0xBBDCE → 0x8EE8E. At 0x2E33E8 there is a complete 62-byte BMP file header + monochrome palette, which is copied to output buffer beginning 0xAD4F5C. Header decoded from bytes:

| BMP field | Value |
|---|---:|
| Signature | BM |
| File size | 2110 bytes (0x83E) |
| Pixel offset | 62 |
| DIB header | 40 bytes |
| Width | 256 pixels |
| Height | 64 pixels (positive, bottom-up BMP) |
| Planes, depth | 1, 1 bit/pixel |
| Compression | 0 (BI_RGB) |
| Bitmap data | 2048 bytes |
| Palette | black and white |

0x8EED6–0x8EF1C copies 63 further 32-byte rows from the pixel region ending at 0xAD6100 into 0xAD4F9A onward, using reversed row addressing and 0xFA46C copy helper. The header copy uses a 31-iteration halfword store loop (62 bytes), with a pipelined extra source load. The observed row loop covers 2016 of the 2048 bitmap bytes; preparation of the remaining 32-byte row and edge behavior are not yet proven. At 0x8EF30 calls 0xDB74 with 2110 bytes, format selector 2. The complete wire framing, display-data freshness, and whether final row is separately prepared elsewhere are unknown. The header is definite evidence of monochrome BMP construction, not a captured screenshot.

## 9. Communications and hardware interfaces

### 9.1 LAN controller identification

01.11 routine 0x47D90 scans a small range of candidate index/data port pairs in the 0x20300300–0x20300370 region, stride 0x10. It sets each index to 0x28–0x2B using helper 0x46D96 / reads byte using 0x46D24 at base+4, assembles the four little-endian ID bytes, compares to 0x90000A46 at 0x47E22, stores selected port addresses to a device structure.

| Application | Site constructing ID 0x90000A46 | Site referencing bus region 0x20300000 |
|---|---|---|
| 01.10 | 0x4741A | 0x47398 |
| 01.11 | 0x47E22 | 0x47DA0 |
| DM3058 | 0x45522 | 0x454A0 |
| U | 0x447FE | 0x4477C |

This matches the DaviCOM DM9000 Ethernet controller family vendor ID 0x0A46, product ID 0x9000 and index registers 0x28–0x2B in [DM9000 data sheet, product identification register section](https://www.davicom.com.tw/pddocs/DM9000-DS-F03-042309.pdf). So there is strong firmware evidence for this family in all four builds, stronger than just a string match. Exact silicon suffix, PCB population, PHY implementation and whether every device uses this path are not proven. Do not infer the Ethernet controller from the meter's name alone.

SCPI LAN DHCP setter 0xB246C → 0x95E8C → 0x8A190: the last is also called directly by UTILITY:INTERFACE:LAN:DHCP. DNS query/set and gateway similarly share lower-level utilities (e.g. 0x8AA24/0x8AAA8, 0x8A89C/0x8A920). LAN domain getter 0x95ECC stores argument at 0xB3CB7C+4, calls 0xBDBD2 and prints from 0xA97F94; setter 0x95EF8 calls 0xBDA58 then conditionally copies to 0xA97F94 depending on byte 0xA97F68. Configuration query/set inventory includes DHCP, automatic/manual IP, address, mask, gateway, DNS, MAC, hostname, domain, keepalive and Telnet prompt/message. UTILITY LAN APPLY service 0x8AB88 exists. Actual live reconfiguration, persistence and authentication behavior not traced. GPIB address (0x8AC66/0x8AC8C) and RS232 baud/parity (0x8ADBA/0x8AEA4, 0x8B0FA/0x8B152) are mapped but not fully reconstructed.

### 9.2 External bus and FPGA

Explicit 8-bit read/write helper pair 0x1AA9C / 0x1AAC8 uses base 0x20380000 + 2 × unsigned index. The peripheral is not identified: this is not sufficient to attribute it to GPIB, ADC or FPGA. Corresponding constants occur across versions. The original V8 analysis identified FPGA bitstream strings for Xilinx Spartan-3E XC3S100E, and compared FDRI contents; see earlier docs. It did not recover FPGA logic. The detailed register/bit meanings, ADC sample source, DMA paths, interrupts, excitation lines and isolated analog interface are major unresolved areas.

The adjacent MMIO evidence table includes code constructing Blackfin system register addresses 0xFFC00000–0xFFC0FFFF, followed immediately by a read or write through that same pointer. This is stricter than a bare literal scan. External-bus candidates 0x20000000–0x2FFFFFFF may include masks/nonaddress numbers. The table is an underapproximation: pointer arithmetic, inherited registers and non-adjacent accesses are missed. See vendor [ADSP-BF533 hardware reference](https://www.analog.com/media/en/dsp-documentation/processor-manuals/bf533_hwr_Rev3.4.pdf) for related family register concepts; exact DSP part/board mapping requires corroboration. No physical board-level access has been attempted.

## 10. Bootloader and upgrade structure (newly disassembled)

**Correction to V11:** V11 boot disassembly included only a 3928-byte candidate L1 instruction region, omitting the larger SDRAM boot code. V12 includes 0xD00000 code candidate and L1; all 109982 listing bytes checked, 44680 decoded records. V10 sparse boot reconstruction already contained the other regions. The four boot memory regions are byte-identical across 01.10, 01.11 and U (full hashes in `boot_region_hashes.csv`):

| Reconstructed address | Bytes | SHA-256 prefix |
|---|---:|---|
| 0x00D00000 | 106054 | 3aa398e32e806d9b |
| 0x00D40000 | 13956 | 2274f19225e2f499 |
| 0xFF804100 | 88 | 02f67bbc0ee1debf |
| 0xFFA08000 | 3928 | 3d09d1f89df6f60e |

Identical reconstructed memory does not make application payloads or hardware interchangeable. File-path headers in listings alter listing hashes without altering decoded bytes.

### 10.1 Startup and loading the application

1. L1 startup at 0xFFA08000 initializes stack pointer 0xC02000, core state/vector setup, calls SDRAM entry 0xD04BBA at 0xFFA08158; register initialization candidate 0xD04B0C.
2. SDRAM entry has conditional file path “DM3068_System.ldr”, depending on state at 0xD423C8+0xC. Then calls LZMA wrapper 0xFFA08164 at 0xD04C66: input from memory-mapped 0x20050000, decompressed output 0x600000; scratch region 0xA00000 and size 0x400000 passed. Wrapper reads 5 LZMA properties and little-endian sizes at +5/+9, compressed bytes +13. Computes property subdivisions with /45 and /9, calls decoder at 0xFFA08278.
3. Loader at 0xD00E9C checks first byte 0x60 and enters LDR record logic at 0xD00DD2: 10-byte headers, zero-fill (bit 0), skip (bit 0x10), copy flag (0x8), final marker (0x8000). Pre-transfer helper 0xD009D0 and jump to 0xFFA08000 at 0xD00F0C; now the application image supplies the startup code.

This corroborates the actual LZMA properties and record format used in previous offline unpackers, rather than solely relying on a magic byte pattern.

### 10.2 Upgrade path observations

SDRAM updater entry 0xD04DB8 reads/compares system magic (helper 0xD04D38), reads 21-byte version field and seeks the compressed region at file offset 0x50031. Uses staging buffer 0xE00000. NOR erase helper 0xD020E8 and programming helper 0xD023F6 use halfword transfers; code loops over logical addresses as follows. These are **observed implementation ranges, not a flash procedure**:

| Logical address range | Boot code observed |
|---|---|
| 0x20050000–0x200FFFFF | 11 × 64 KiB logical erase/write units |
| 0x20100000–0x201EFFFF | 15 × 64 KiB logical erase units; programming grouped into larger chunks |
| 0x201E0000 | metadata routine 0xD01620 explicitly erases base and programs 0x98 (152) bytes |
| 0x201F0000 | calibration page candidate independently identified in V6/V11; no explicit erase/program to this final logical page in the investigated updater loops |

The metadata routine updates version bytes (21) at structure +0x20 and “NONE”/“Installed” related fields at +0x35 and +0x45 conditioned on version character at +5. This supports deliberate separation of calibration storage from observed ordinary updater loops. **It does not prove upgrade preserves calibration:** actual sector geometry, hardware variant, error/rollback paths, erase/abort effects, other update mechanisms, flash protection and observed physical readback remain unverified. Do not cross-flash or execute a firmware update based on these findings.

## 11. Rest of the firmware: current confidence and remaining investigation

| Subsystem | Current level | Remaining gap |
|---|---|---|
| Container/LDR/LZMA process | Strong structural and instruction-level evidence | Dynamic boot errors and complete alternate upgrade paths |
| Command inventory, ordinary/DM3058 | Table and vector recovered | Grammar, dialect selection, every service's semantics |
| U command table | Recovered with two recorded invalid sibling links | Explain links and runtime traversal |
| Mode dispatch / range / acquisition configuration | Strong | Physical range enum and state transitions |
| Normal DC/AC/R/cap/freq/period correction | Strong arithmetic dataflow for many branches | Exact hardware conversion, numerical emulation, full correction chain |
| Calibration | V2–V11 dispatcher, state, RAM/flash, V12 read-side use | Individual full coefficient map; physical reference levels; validated read-only backup and restoration still not available |
| Trigger / buffer | Strong service-level evidence | Capacity, ordering, concurrent acquisition, framing |
| Statistics | Structure and normal algorithm candidate | Exceptional/flag-specific branches, comparison to captured data |
| Display | Definite embedded BMP data and construction | Final pixel row, wire header, LCD driver and UI menus |
| LAN | Strong DM9000 ID, several config services | Full network stack, connection and transport |
| USB/GPIB/RS232 | Command and resource mapping; some interface services | End-to-end hardware-specific driver mapping |
| RTOS/scheduler | Several resource strings and event-like calls | Tasks, priorities, queues, boot lifecycle |
| FPGA | Device-family bitstream identified | Configuration port, register semantics, logic/netlist |
| ADC/analog | Correction and result interfaces | Conversion path, relays, analog signal flow, safety |
| Math/dual/AnySensor | Inventory, several helper paths | dB/dBm formula and reference, REL/HOLD/limits, dual-channel relationship and sensor interpolation |
| DM800 | V3 archive/APK inventory | Separate ARM/Android analysis not extended in V12 |

A complete semantic analysis of the binary is not established. The best remaining work is a dataflow-driven reconstruction of the acquisition routines, events/interrupts and hardware bus mapping; then a complete per-mode correction/adjustment field table, and individual math/UI/communications services. No additional firmware is needed between these offline steps. For later physical validation, hardware model and PCB revision plus known-good measurements/read-only verified backups would improve confidence, but these are not assumed to be available.

## 12. Evidence and reproduction

Input identities and SHA-256 hashes are in `evidence/firmware_v12/summary.json`; preserve original firmware archives privately. Prior `docs/` and `evidence/` remain part of the cumulative archive. New evidence:

| File | Contents |
|---|---|
| summary.json | Application counts and input/listing hashes |
| call_edges.csv | All decoded CALL sites, direct/adjacent-resolved/unresolved, targets and context |
| function_cfg_candidates.csv | LINK starts, next bounds, local instruction counts, stop reasons |
| address_pair_xrefs.csv | Adjacent immediate construction, contextual value and candidate access |
| adjacent_mmio_accesses.csv | Immediate-pointer adjacent register/bus loads and stores |
| referenced_strings.csv | Candidate referenced printable strings (not all runtime strings) |
| scpi_handler_calls.csv | Terminal paths, handler pointers, selected local calls and literals |
| scpi_families.csv | Root groups and record/path/handler counts per image |
| measurement_modes.csv | 44 mode/service call-site mappings, 11 per image |
| focused_subsystems.csv | Selected decoded instructions covering the report, including both app/boot |
| focused_data.json | Exact data bytes for correction tables, BMP header and constants |
| u_scpi_tree.csv / u_scpi_summary.json | Recovered U tree with invalid pointers preserved |
| boot_summary.json / boot_region_hashes.csv | Evidence for expanded boot disassembly and identical mapped regions |
| boot_call_edges.csv / boot_literal_refs.csv | Expanded boot call and literal indices |

Run with Python 3 (standard library only) from the cumulative package, using original LDRs and private full V11 application listings. Replace these shell path placeholders with actual local paths. The scripts analyze files only, not instruments.

```sh
python tools/recover_u_scpi_v12.py /private/01.01.00.04.24.29.00.ldr \
  /private/listings/01.01.00.04.24.29.00/application_disassembly.txt \
  --output evidence/firmware_v12

python tools/analyze_subsystems_v12.py --firmware /private/original/*.ldr \
  --listings /private/listings --repo . --output evidence/firmware_v12

python tools/export_boot_v12.py --firmware /private/original/*.ldr \
  --objdump /private/build/binutils/objdump --private-output /private/boot_expanded \
  --evidence evidence/firmware_v12

python tools/focused_subsystems_v12.py --firmware /private/original/*.ldr \
  --listings /private/listings --boot-listings /private/boot_expanded \
  --output evidence/firmware_v12
```

V11 documents preparation of private listings and building objdump. Recreated analysis-only ELF files and raw listings are not included in the cumulative documentation ZIP. They are not runnable replacement firmware. The optional separately supplied private boot listing is for local comparison only. File paths printed by objdump make hashes dependent on the generation directory; the independently verified listing bytes and original firmware hashes are the reproducible content checks.

### Method limitations

Linear decoding may identify data as code. Register resolution only recognizes adjacent low/high immediates in a strict sequence; direct target decoding and LINK candidates do not establish dynamic reachability. Local CFG traversal does not fully handle interrupts, hardware loops, computed jump tables or interprocedural flow. Focused evidence regions are selected address intervals and may include adjacent functions or data. Manual semantic names/equations are interpretations and are not emitted by the automated scanner. Some small printable values are incidental data. All numerical equations remain untested in an emulator or instrument. Future revisions should refine these interpretations rather than presenting static inference as recovered proprietary source.

**No validated command sequence for lossless calibration backup/restore or a safe physical firmware update is supplied.**
