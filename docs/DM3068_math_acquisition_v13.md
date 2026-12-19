# Rigol DM3068 — math functions, AC acquisition and peripheral interfaces (V13)

18 December 2026. Continuation of V12. All addresses below are Blackfin application virtual addresses for ordinary firmware 01.01.00.01.11.00.00 unless specified. Names and pseudocode are analyst interpretations, not vendor source. Offline only; no instrument commands, modification or hardware tests. The V11 listing was byte-verified against the original LDR reconstructed memory again. Other-version stub results use previously verified V12 listings. See evidence/firmware_v13/summary.json for input hashes and counts.

## 1. Shared math engine

The measurement result-processing function 0x7F7B4 calls 0x78DE6 at 0x7F7BA, then checks byte 0xA97FD4 and, when enabled, calls 0x7817C at 0x7F7CC. It writes R0/R1 to 0xB30AA4 (at 0x7F7D8/DA). V12 identified that both dB and dBm queries read this value. This is the common math output, separate from the normal result buffers 0xB30E74 and 0xB30E84.

Math state base 0xA97FD4:

| Offset | Meaning | Evidence |
|---|---|---|
| 0x00 | enable | 0x7F7BE–CA |
| 0x04 | math selector (32-bit) | 0x7828A–AA |
| 0x08 | REL reference (binary64) | getter 0x77402, setter 0x773E0, subtraction 0x782BE |
| 0x10–0x37 | statistics, see V12 | existing read/write analysis |
| 0x3C | dB reference in logarithmic units (binary64) | setter 0x773A0, subtraction 0x77E2E |
| 0x44 | dBm reference impedance (32-bit integer) | setter 0x7736E (absolute 0xA98018), conversion 0x77D7C |
| 0x48 | lower limit (binary64) | 0xA9801C, comparison 0x77F6A |
| 0x50 | upper limit (binary64) | 0xA98024, comparison 0x77EB0 |
| 0x68 | limit result flag (byte) | 0xA9803C, 0x77E5A and 0x77EC0 |

The five-entry selector table at 0xA7E888 is decoded from actual bytes:

| Mode | Function | Entry/worker |
|---:|---|---|
| 0 | NULL/REL | 0x782AC; subtract reference via 0xF5068 |
| 1 | AVER | handled before table, 0x78246 -> 0x775C4 |
| 2 | dB | 0x782C8 -> 0x77E0E |
| 3 | dBm | 0x782D6 -> 0x77D4E |
| 4 | limit/PF | 0x782E4 -> 0x77E3C |

CALC:FUNC parser 0x908A6 contains matching tokens null, average/aver, db, dbm, limit/lim and sets corresponding selector codes. Mode 12 also invokes sensor conversion in some paths (0x78238 and 0x78300). A flag at 0xA97940 causes a separate path at 0x78250. These are selected normal branches, not complete behavior under all states.

## 2. dBm and dB mathematics

Worker 0x77D4E, input R0/R1 binary64:

- compares the input against zero at 0x77D68; equality-like path returns -300.0 from 0xA7E880. Special cases require testing.
- reads impedance integer at 0xA98018 and converts at 0x77D7C.
- squares the input at 0x77D9E; divides by converted impedance at 0x77DB2; multiplies by 1000.0 at 0x77DD2; calls 0xF5A04; multiplies by 10.0 at 0x77DF4.

Strong dataflow reconstruction: `dBm = 10 * log10(1000 * x*x / R)` for ordinary finite nonzero x and positive R. 0xF5A04 contains exponent/mantissa manipulation, polynomial/rational arithmetic, ln(2) split constants and final multiplication by 0.4342944819032518 = log10(e) at 0xF5CD4. This substantially strengthens the log10 identification. It also returns a negative maximum binary64 constant for certain invalid/zero inputs. Not an emulated floating-point library. Note that dBm here is a voltage-derived power calculation for a selected reference impedance, not evidence that the instrument terminates the input in R or measures RF power directly.

The dB worker 0x77E0E calls the dBm worker and subtracts the binary64 reference from 0xA98010 at 0x77E2E. Therefore the observed arithmetic is `dB = dBm - reference_dB`. The physical interpretation of a user-entered reference depends on the setter/dialect. When the reference is captured using the same impedance, this reduces to 20 log10(|V/Vref|). Do not assume CALC:DB:REF and CALC:DB:REFE have identical syntax; aliases use different parser paths.

For example 1 Vrms and 50 ohms imply +13.0103 dBm; 0.1 Vrms implies -6.9897 dBm, a difference of -20 dB. Examples are calculated from the inferred formula, not measured values.

### Reference impedance

At 0x2E0268 there are 21 consecutive uint32 values: 2, 4, 8, 16, 50, 75, 93, 110, 124, 125, 135, 150, 250, 300, 500, 600, 800, 900, 1000, 1200, 8000 ohms. This table is indexed in a dialect-dependent path at 0x8D268–284. Direct numeric parser path 0x8D796–D8 compares with table endpoints 2 and 8000 inclusive and passes the parsed integer to 0x7736E. This is evidence of acceptance of integer impedance in that particular path, not proof every dialect accepts arbitrary integers or exact user-facing syntax. Default selection and invalid input behavior need hardware checks.

## 3. Relative, limits and hold

REL is a subtraction after the normal measurement stage, independent of calibration offset. The setter and getter use the binary64 field 0xA97FDC; math dispatcher 0x782BE calls binary64 subtraction. Do not confuse user relative zero with persistent calibration constants.

Limit worker 0x77E3C initializes byte 0xA9803C to zero, compares the sample against both binary64 limits at 0xA98024 / 0xA9801C (0x77E72/90). Conditional paths set flag 1 (0x77EC0), modify bit 12 of words at 0xA96982/84 and may set bit 3 of interface-state byte 0x18192E + channel*1320. These are status/event-like actions; exact IEEE-488.2 status register meaning and equality behavior not fully resolved. Other threshold branches are in the focused listing. The numerical return normally remains a measurement-like value rather than a new physical calibration value. PF? output encoding, beeper and trigger effects not fully traced.

HOLD-related service 0x8B2DC recognizes ext, single and auto, storing values 2, 1 and 0 at 0xA97F30 respectively. On all three branches it clears 0xA97F38 and 0xA97987 and copies existing sample 0xB30E74 to 0xA97968. Also alters acquisition settings at 0xAD4F1C; this is not a passive display-only function. Auto branch sets counts to 0xFFFFF (observed internal value; may denote effectively continuous acquisition). HOLD sensitivity query 0x8B642 checks stored binary64 at 0xA97F3C against 0.0001, 0.001, 0.01 and 0.1 (constants 0xA7F640..658), equivalent to 0.01%, 0.1%, 1%, 10% if interpreted as relative fractions. Query label mapping depends on dialect low nibble at 0x19BEE4; setter 0x8B792 contains min/max/def and integer selector paths. Actual stability criterion, count of stable samples and reference denominator remain unresolved.

## 4. Secondary display commands — eight no-op service bodies

A table entry is not proof of implemented behavior. Eight FUNC2 setters in both normal DM3068 firmwares point to 16-byte leaf bodies comprising LINK, R0=0, jump to next instruction, restore return address, UNLINK, JUMP return. No device-state write is present in these leaf bodies. The wrapper can still have effects or report an error; no claim is made that all dual-display functions are unavailable.

| Command | 01.10 leaf | 01.11 leaf |
|---|---|---|
| FUNC2:VOLT:DC | 0x86996 | 0x87CE2 |
| FUNC2:VOLT:AC | 0x86986 | 0x87CD2 |
| FUNC2:CURR:DC | 0x86976 | 0x87CC2 |
| FUNC2:CURR:AC | 0x86966 | 0x87CB2 |
| FUNC2:PER | 0x86956 | 0x87CA2 |
| FUNC2:RES | 0x86946 | 0x87C92 |
| FUNC2:FRES | 0x86936 | 0x87C82 |
| FUNC2:CAP | 0x86916 | 0x87C62 |

By contrast FUNC2:FREQ at 0x8E5BE checks primary mode 1 or 3 (ACV/ACI) and invokes 0x9CF9C with mode 9 (frequency), otherwise error path. `FUNC2:VALU1?` at 0x8E4D8 calls event helper 0xECB50(9,0), then formats binary64 at 0x19BEE8. `FUNC2:VALU2?` at 0x8E536 tests byte 0x19BEB2==1, uses the same event call, and formats 0x19BEF0; otherwise error path. Both set flags at 0x19BE62/63. No evidence here that two independent ADC channels exist or that the samples are simultaneous. Legacy dialect and menu paths may enable other combinations. Automated strict pattern scan finds 16 command records across the two ordinary versions, not a count of all unimplemented features.

## 5. AnySensor

ANYS:TYPE parser 0x9B080 recognizes DCV, DCI, 2WR, 4WR and FREQ, mapped to internal modes 0,2,4,5,9. Stores at +0x18 in object pointed to by 0xB3AB4C, and calls helper 0x84B2C on a path that compares current mode with a different sensor object. ANYS:POIN 0x9A5A8, delete 0x9AA3A, edit 0x9AC84, query 0x9AE76. ANYS:APPL at 0x9B496 references two separate object pointers 0xB3AB48 and 0xB3AB4C, calls 0xBEFBC and 0x85AAE, sets mode-dependent state and posts event-like 0xEB2EC. This supports editable and active sensor configuration distinction, though copying direction and persistence not fully verified.

Conversion function 0x84282 receives binary64 sample and object pointer. It checks +0xFDC, selects cases 0/1/2 using byte +0x1004, dispatches to 0x869B0, 0x87404, 0x8761A, then tests result and unit strings at +0xFF4. Another branch reads a count-like field at +0x34, and uses 20-byte strides in lookup structures. This is direct evidence of multiple conversion paths, not a reconstruction of every interpolation or sensor type formula. Full decoding of this routine and its callees is a priority.

## 6. AC measurement processing upstream of calibration

V12 established the AC quadrature offset correction. V13 finds an upstream software calculation path, entered at 0x8052C and called from internal code 0xFFA0D328. Pointer at 0xA97AE4 is read and advanced by two 32-bit words, with wrap check against 0x009FFFFF and reset to 0x00800000. The observed wrap window is 2 MiB, corresponding to 262144 eight-byte slots if fully used at that stride. The initial write pointer, producer, data occupancy and record meaning have not been recovered. This region is distinct from SCPI result storage at 0x600000 (V12).

At 0x80584–C6 the two words are processed by 0xF4F60, multiplied by a binary64 value at 0x2E11FC and divided by a converted 16-bit field at 0xAD4F34. The constant is zero in the reconstructed loader image, so its runtime value and units remain unknown. Result stored at 0xA97FC8 and passed to worker 0x12856. Normal worker branch contains a sequence of multiplies and sums using previous samples/state (0x128FE–0x12A36), followed by squaring at 0x12A4A. This is consistent with recursive filtering then power accumulation; exact coefficients and filter topology still open.

0x80664 applies sqrt candidate 0xF6CD8 to value at 0x187CB8, stores result at 0x19BFD8, then applies normal correction dispatcher mode 1 (ACV) at 0x8068E. This is substantially stronger evidence of digital RMS-like processing upstream of calibrated AC output. It is not proof of ADC topology, sampling rate, AC coupling implementation, frequency-response model or all ACV/ACI paths.

### Dedicated sample collection

0x12856 checks byte 0x187D4A. When set, it stores each received binary64 pair to 0x18830C+8*i, with index at 0x187D4C. On reaching 0x2710 = 10000 it clears enable and index, calls 0x124C4 and 0x1198C and clears calibration status 0x180114. Nominal footprint for 10000 values is 80000 bytes. This is a distinct calibration-related capture path, not the SCPI reading buffer or proven public waveform acquisition. Enabling it has not been investigated; do not activate it experimentally on a calibrated instrument.

## 7. Peripheral bus evidence

0x1AA9C and 0x1AAC8 implement byte read/write with SSYNC and effective address `0x20380000 + 2 * (index & 255)`. 0x1ACB4 initializes a set of register indices 1,2,4,5,6,7, repeatedly writes auxiliary index 5. 0x1B194 reads index 0 into a staging buffer and combines reads of indices 1 and 2 into status bytes. The pattern is strongly consistent with a 7210-compatible IEEE-488 controller register layout (DIR/CDOR, ISR1/IMR1, ISR2/IMR2, AUXMR). It does not identify exact silicon or prove the controller is discrete rather than compatible logic. See NEC uPD7210 data sheet https://ardent-tool.com/datasheets/NEC_uPD7210.pdf and NI GPIB-1014D manual, register map table 2-2: https://electronicsandbooks.com/edt/manual/Software/National%20Instruments/Manuals%20by%20number/320140%20%5B240%5D.pdf . The comparison is an architectural inference, not a live probe.

0xFD82C initializes a second structure at 0xB431B8 with external bus pointers 0x20340000, +2, +4, +6. Hardware identity not yet established; do not label this FPGA or USB solely from address. Prior DM9000 Ethernet identification remains V12. FPGA configuration device identity remains V8. A complete ADC-to-FPGA register map, interrupt vectors and exact Blackfin part identification were not achieved in V13.

## 8. Evidence and reproducibility

Run from cumulative project root with Python 3:

```
python tools/analyze_math_acquisition_v13.py --firmware /private/01.01.00.01.11.00.00.ldr --listings /private/listings --output evidence/firmware_v13
```

Files: `focused_instructions.csv` (actual instruction text and first decoded machine bytes at address; parallel-bundle continuation may not be shown in the bytes column), `constants.csv` (exact binary64/uint32 bytes), `strings.csv`, `math_command_paths.csv` (subset of V12 recovered paths; includes duplicates/dialects), `zero_return_services.csv` (strict leaf pattern), `summary.json`. The extractor validates every byte record in the primary listing against the reconstructed original image; separate-version pattern results rely on V12 validation. It does not execute code, recover original source, or automatically prove the manually described arithmetic. References to source docs and prior V1–V12 revisions remain in cumulative archive. Original firmware and full disassembly remain separate private inputs.

## 9. Remaining work

Prioritize producer of the 0x800000 ring, calls to 0xFFA0D0F0, ADC/FPGA interfaces and exact sample timing; then derive filter coefficients and runtime initialization for 0x2E11FC; resolve AnySensor interpolation and sensor-specific conversions; analyze peak and hold sample algorithms; map remaining transport peripherals and task/event scheduling; verify backup/restore and calibration on real hardware. No validated binary backup or restore, nor complete semantic firmware decompilation, is claimed.
