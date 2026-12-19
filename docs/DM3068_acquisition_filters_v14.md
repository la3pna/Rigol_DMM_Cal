# DM3068 acquisition pipeline and AC filter banks — V14

## Scope and confidence

Reference build: `01.01.00.01.11.00.00`; original firmware SHA-256 `5df8209689e27181ff256dc4ffcfab31596c3ebd8539925df610d1526893476a`. All 433,559 listing-byte records were matched to the reconstructed load image. Comparison builds are ordinary 01.10 and special 04.24.29 (DM3068U). The comparison establishes byte-identical coefficient arrays, not identical control flow in the special build. This is static analysis, not device testing or a complete CPU emulation. Addresses below refer to 01.11 unless stated. Do not execute undocumented calibration steps on a calibrated meter. Previous V13 hypotheses are refined here, not silently overwritten.

## 1. Acquisition producer and consumer

The internal routine at `0xFFA08C78` reads the current DMA address (`0xFFC00CE4` at `0xFFA08C9C–0xFFA08CBC`) and maintains a separate software cursor at `0xFF904CA4`; `0xFF904CA8` receives the observed hardware address. It tests a six-bit tag in bits 29:24 of an incoming 32-bit word at `0xFFA08CE8–0xFFA08CEE` (`0x3F000000` mask). Subsequent branches combine selected bits of input words into larger numeric records; see `0xFFA08E00–0xFFA08E62` and `0xFFA090DC–0xFFA09128`. The exact signed representation, tag meanings and physical ADC type remain unproven.

- At `0xFFA08D0E` and `0xFFA08D1A`, P5 is assigned `0xA97AE0` (ring write pointer). At `0xFFA08EA0/EA2` two 32-bit words are written to the pointed-to location, the pointer advances by eight and wraps to `0x800000` when it exceeds `0x9FFFFF`. Similar stores occur at `0xFFA0913A/3C`, `0xFFA095F2/F4` and `0xFFA0976A/6C`. The separate flag at `0xFF904CBC` influences pointer advancement in some branches.
- Reset at `0x108F4–0x10910` initializes both `0xA97AE0` (writer) and `0xA97AE4` (reader) to `0x800000`. Consumer `0x8052C` loads two words, advances and wraps at `0x80556–0x80582`, calls `0xF4F60` (integer conversion candidate), multiplies by a runtime quantity at `0x2E11FC`, divides by the converted unsigned 16-bit quantity at `0xAD4F34`, saves the result at `0xA97FC8`, and calls `0x12856`.
- The ring thus spans 2 MiB, with 262,144 theoretical eight-byte slots. This is **not** a verified waveform capture capacity or public SCPI buffer depth. Some paths write non-measurement/control records; no claim is made that all slots contain consecutive voltage samples or that overwrite detection has been reconstructed.

### DMA channel

The address block matches the Blackfin DMA3 register map (ADSP-BF533 hardware reference, chapter DMA; register naming consistent with other Blackfin members, not proof of exact CPU). Setup `0xFFA0E560–0xFFA0E618` copies descriptor information from `0xFF905504`:

| Register | Address | Observed behavior |
|---|---|---|
| NEXT_DESC_PTR | 0xFFC00CC0 | load descriptor word +0 |
| START_ADDR | 0xFFC00CC4 | load word +4 |
| CONFIG | 0xFFC00CC8 | load halfword +8 with enable bit cleared; set bit 0 after reset call |
| X_COUNT | 0xFFC00CD0 | load halfword +0xA |
| X_MODIFY | 0xFFC00CD4 | load halfword +0xC |
| CURR_DESC_PTR | 0xFFC00CE0 | write 0xFF905504 |
| CURR_ADDR | 0xFFC00CE4 | read by record producer |
| IRQ_STATUS | 0xFFC00CE8 | write 1 |

Source: Analog Devices ADSP-BF533 Hardware Reference, rev. 3.6, https://www.analog.com/media/en/dsp-documentation/processor-manuals/adsp-bf533_hwr_rev3.6.pdf (consult original manual for full table). DMA channel-to-peripheral mapping can be configured; a specific SPORT or ADC link is not yet proven. The physical sample rate is not known.

## 2. Two-section AC equalizer

The path at `0x128FE–0x12A36` executes only when the mode-dependent byte selected by `0xA97D51 + 20 * *(uint32_t*)0x19BEB8` equals zero. Nonzero bypasses the pre-square filter at `0x128FC`. The binary64 multiply helper is `0xFFA0FC40`, add helper `0xFFA0F9CC` (previous mathematical identification). The first state lives at `0x187D18`, the second at `0x187D20`. The observed operations reconstruct the following two first-order recursive sections (names chosen for this report):

```
u[n] = x[n] + a*u[n-1]
v[n] = c*u[n] + b*u[n-1]
w[n] = v[n] + d*w[n-1]
y[n] = g*w[n] + f*w[n-1]
```

The transfer function is `(c+b*z^-1)*(g+f*z^-1)/((1-a*z^-1)*(1-d*z^-1))`. Intermediate writes are visible at `0x12932–36` and `0x129C2–C6`; final state updates at `0x12A1E–34`. Coefficient order and active RAM addresses:

| Name | Active RAM | Normal source base | 25-set source base |
|---|---|---|---|
| c | 0x187C48 | 0x187DCC | 0x187E5C |
| b | 0x187C50 | 0x187DE4 | 0x187F24 |
| a | 0x187C58 | 0x187DFC | 0x187FEC |
| g | 0x187C60 | 0x187E14 | 0x1880B4 |
| f | 0x187C68 | 0x187E2C | 0x18817C |
| d | 0x187C70 | 0x187E44 | 0x188244 |

Ordinary arrays contain three binary64 entries each. Candidate arrays contain 25 entries each. Setup `0x1198C` copies one index into active state; with mode zero, the index is read from byte `0xFF905384` (inside the calibration block, offset `0x6C0`), while other branches index the three-entry arrays. Thus the normal bank's computed response is not evidence that all three filters are applied in ordinary acquisition. The mode-dependent bypass explicitly matters.

| Normal index | c | b | a | g | f | d |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1.1438847 | -1.1028751 | 0.988283 | 0.9953575 | -0.9916435 | 0.9870009 |
| 1 | 1.1556924 | -1.0798076 | 0.9783186 | 0.9920255 | -0.9856459 | 0.9776715 |
| 2 | 1.1556924 | -1.0798076 | 0.9783186 | 0.9920255 | -0.9856459 | 0.9776715 |

All 28 extracted sets have poles strictly inside the unit circle. The three normal-bank responses have approximately unity DC gain and +1.06157 dB at Nyquist. This is an equalizer-like response, not simply a low-pass filter. It is a model of this stage only, not a measured instrument bandwidth or total AC frequency response. No conversion to Hz is defensible without the effective sample rate. The impulse sum and analytic DC gain agree to 1e-9 for each bank entry (16,384 simulated samples). Exact coefficients, response data and phase are in the accompanying CSV files.

## 3. Power-domain smoothing and subsequent processing

At `0x12A38–0x12A52` the filtered (or bypassed) binary64 value is squared. The next sequence `0x12A54–0x12D08` is five successive recursive sections, with current and previous input summed before multiplication by k, then alpha times the previous output added. For stage i the recurrence is `p_i[n] = k*(p_(i-1)[n] + p_(i-1)[n-1]) + alpha*p_i[n-1]`, with `p_0[n]=y[n]^2`. The previous input and output states are updated at `0x12CC4–0x12D08`. The last output is stored at `0x187CC0` and is later passed to the square-root routine. This is a nonlinear RMS processing chain; its complete response is not the product of a voltage filter and the power filter evaluated at the original input frequency.

| Index | k (0x187D9C + 8*i) | alpha (0x187DB4 + 8*i) | post k (0x187D6C + 8*i) | post alpha (0x187D84 + 8*i) |
|---:|---:|---:|---:|---:|
| 0 | 0.0018814 | 0.9962372 | 0.0062 | 0.9876 |
| 1 | 0.0124104 | 0.9751792 | 0.0245 | 0.951 |
| 2 | 0.0861302 | 0.8277396 | 0.08615 | 0.8277 |

Each first-order smoothing stage has transfer `k*(1+z^-1)/(1-alpha*z^-1)`, unity DC gain (`2*k=1-alpha` to stored precision). The later `0x12D0C–0x12EB0` code implements a further three similar sections driven by a separate intermediate quantity; its relation to the final result and mode selection needs additional analysis. Do not interpret the three indices as documented filter menu labels yet. The numeric coefficients are identical across both standard builds and the U image, although the U image uses different RAM addresses.

## 4. 10,000-point AC low-frequency calibration

V13 found a private capture buffer. V14 identifies its dispatcher as step 530: `0x9FC4C` calls setup `0x1198C`, then calls `0x11758` with 6000 (units not yet established), sets capture flag `0x187D4A=1`, calibration status `0x180114=1`, and operation code `0xA94FDC=18`. The original decoded 5520/5560 worksheet evidence (`evidence/dm3068_steps.csv`) labels this step AC voltage low-frequency gain calibration, with preceding source context 2 V, 10 Hz, and 120,000 ms host delay. Those are host procedure fields, not evidence of the sample rate. They do not imply an adjustment is safe without correct standards and full backup.

Capture in `0x12856` saves 10,000 binary64 values to `0x18830C + 8*i` and then clears flag and index, calls `0x124C4` followed by `0x1198C`, and clears status. The search worker `0x124C4` iterates 25 candidate coefficient combinations:

1. Calls `0x1198C` and replaces six active equalizer coefficients from candidate arrays at `0x124F8–0x12592`.
2. Replays the first 8,000 captured points through `0x12856` (`0x125AA–0x125D0`); these are consistent with a settling interval. No RMS values are summed in that first loop.
3. Replays the remaining 2,000 samples, takes square roots of state `0x187CC0`, and accumulates them (`0x125D2–0x1261C`).
4. Divides by the literal 2000.0 (`0x2E8830`), writes to two indexed result arrays `0x19BB8C` and `0x19BC54`. Further helper calls and selection logic follow, including subtraction of 2.0001 (`0x2E8840`) and a function consistent with absolute value. The full winner-selection and persistence path remain to be traced.

This is strong evidence for an offline filter tuning/search using actual measured samples and the expected reference voltage. It is not ordinary SCPI waveform capture. The calibration-buffer field `0xFF905384` supplies a table index to setup; its exact writer and persistent selection semantics are next priorities. The nominal 2 V reference and 2.0001 comparison constant should not be conflated.

## 5. Reproducibility and limitations

Run from the research package using intact private original firmware and the V11 disassembly archive:

```sh
python tools/analyze_acquisition_v14.py --firmware /path/to/01.11/DM3068_System.ldr --compare /path/to/01.10/DM3068_System.ldr /path/to/U/DM3068_System.ldr --listing /path/to/01.01.00.01.11.00.00/application_disassembly.txt --output evidence/firmware_v14
```

The extractor verifies every listing-byte record against the original load image before processing. It exports 28 six-coefficient rows, 12 smoothing coefficient rows, 11,256 frequency-response rows, 48 table comparisons and 2,877 focused instruction records. All 16 coefficient tables are present exactly once, byte-identical, in each of the three tested images. It checks recurrence stability and impulse sum, but is not an independent execution of Blackfin machine code. No full firmware, credentials, or instrument commands are required for the offline analysis. ADC identity, physical sample rate, exact DMA peripheral assignment, complete filter-selection logic, runtime gain correction, and verified calibration restore remain open.
