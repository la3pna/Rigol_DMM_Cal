# 02 — Measurement controller, FPGA link, DMA and autozero

V17, firmware 01.01.00.01.11.00.00. The new analysis checks all 433,559 listing-byte records against the reconstructed LDR memory, and extracts 4,965 selected instruction records, 163 call sites in 44 LINK-bounded groups, 35 candidate control-family literals, 17 dispatch-table entries and 28 autozero table rows. Evidence is in `evidence/firmware_v17/`; regenerate with `tools/analyze_measurement_control_v17.py`. These are static observations, not a verified physical protocol or command interface.

## 2.1 Bidirectional serial data path

The central discovery is a common transmit path using DMA channel 4, separate from receive DMA channel 3. Channel register blocks are 0xFFC00CC0 and 0xFFC00D00 (stride 0x40). At 0xFFA0E1B2, R0 is a source pointer and R1 a transfer count. It calls 0xFFA0E196, which writes R0 to `0xFFC00D04`, then 0xFFA0E176 writes the low 16 bits of the count to `0xFFC00D10`. After SSYNC it sets bit 0 of `0xFFC00D08`. At 0xFFA0DF3A, the completion helper polls bit 3 at `0xFFC00D28`, writes 3 to the receive/transmit status registers `0xFFC00CE8` and `0xFFC00D28`, clears enable bit 0 in `0xFFC00D08`, then polls bit 6 at `0xFFC00930`. A 1000-iteration test is present in the first loop, although the local stack counter initialization is not established. A later 100-iteration delay includes SSYNC. Do not interpret these as time in microseconds.

| Address | Role inferred from firmware operations |
|---|---|
| 0xFFC00D04 | TX DMA start address |
| 0xFFC00D08 | TX DMA config/enable |
| 0xFFC00D10 | TX DMA X count |
| 0xFFC00D28 | TX DMA status |
| 0xFFC00CE4 | RX DMA current address |
| 0xFFC00930 | SPORT1 status candidate |

SPORT setup at 0x10BA2 performs the following 16-bit writes. The Blackfin family register naming is a candidate, not a confirmed chip SKU. No external serial clock measurement is available; do not infer sampling rate from divider registers alone.

| Register candidate | Address | Value |
|---|---|---|
| TCR1 | 0xFFC00900 | 0x6602 |
| TCR2 | 0xFFC00904 | 0x0007 |
| TCLKDIV | 0xFFC00908 | 0x0040 |
| TFSDIV | 0xFFC0090C | 0x000A |
| RCR1 | 0xFFC00920 | 0x4600 |
| RCR2 | 0xFFC00924 | 0x010F |
| RCLKDIV | 0xFFC00928 | 0x0040 |
| RFSDIV | 0xFFC0092C | 0x000A |

0x10D98 initializes both channels via 0x10C82, selecting parameter objects at 0x2E7760 (DMA4) and 0x2E777C (DMA3). The initial DMA4 config word at object offset 8 is 0x00A0; X count is 1. The receive object contains config 0x008A and count 2 before subsequent runtime setup. The later RX descriptor builder (V15) establishes 240 descriptors × 5 words in the observed configuration. These initialization fields are not the final runtime settings.

```mermaid
flowchart LR
  A[Measurement configuration] --> B[32-bit command constructors]
  B --> C[DMA4 transmit]
  C --> D[SPORT1 / measurement circuitry]
  D --> E[DMA3 receive]
  E --> F[Tagged data decoder]
  F --> G[Autozero / scaling]
  F --> H[AC ring buffer]
  G --> I[Measurement correction]
  H --> J[Digital RMS processing]
  J --> I
```

The serial framing, bit order, physical pins, FPGA register names and ADC identity remain unknown. The 32-bit command word in RAM is not proof that 32 physical bits are transmitted as a single wire frame.

## 2.2 Transmitted control families

The functions at 0xFB5C and 0xFB92 OR the incoming 32-bit argument with `0xB0000000` and `0xB1000000`, respectively. Each puts the result on the stack, passes its address with count 1 to the DMA start routine and calls the completion helper. There is **no local mask** limiting the argument to 24 bits; callers construct the payload. These are internal control words, not SCPI commands or a tested API.

The following table collects constructors reached by resolved direct or adjacent-pointer calls. Some families have repeated sends. Raw literal candidates (including other routines) are in `control_family_literals.csv`.

| Constructor | Family / payload evidence |
|---|---|
| 0xEEA8 | B5: bit 0 and bit 1 conditional |
| 0xEEFC | 81: three byte fields, packed into bits 0–23 |
| 0xEF78 | 83: 8-bit argument |
| 0xEFBE | B8: 8-bit argument |
| 0xF004 | B7: 8-bit argument |
| 0xF04A | 89: 16-bit argument, conditional clamp to 30 |
| 0xF0CC | 8A and AA: separate masked 24-bit payloads |
| 0xF14C | 8B: first argument & 3, bit 2 if second argument == 1 |
| 0xF1AA | 8E: first argument & 7, flags at 3/4/5, three-bit field at 6–8, flags 11/12 |
| 0xF25C | 8F / 90 |
| 0xF2D2 | 91 |
| 0xF318 | 92 / 93 |
| 0xF38E | 94 |
| 0xF3D4 | 95: sends base then optionally bit 0 set, interrupts disabled around send |
| 0xF490 / F4D4 / F516 | 96 / 97 / 98 |
| 0xF55A / F59C / F5E0 / F622 / F68C | 9C / 99 / 9A / 9B / 9D |
| 0xF6CE / F970 / F9B6 | A0 / A3 / A4 |
| 0xFA18 / FABA | A9, repeated bit toggles |
| 0xFB5C / FB92 | B0 / B1, autozero configuration path |
| 0x101AE / 101F6 | B4: 0 or 2; another path sends 3 then 2 |

Exact meanings of most fields are not identified. Do not map them to relay or ADC register names without independent corroboration. `control_call_sites.csv` preserves caller, site, target and resolution method. Association by nearest preceding LINK is a candidate function boundary, not a call-graph proof. Prefixes with nonzero low bits can escape the literal search, so this is not an exhaustive protocol inventory.

## 2.3 Autozero configuration and state

SCPI parser 0xA56B2 dispatches ON/1 to 0x82B3C, OFF/0 to 0x82BD0, ONCE to 0x82B88. For accepted mode branches the first byte table starts at 0x19C174, the second at 0x19C183 (both indexed by mode). ON writes (1,2), ONCE writes (1,1). OFF normally writes (1,0), but a separate branch is taken when the first state is 2. Therefore the first byte is not simply an ON/OFF Boolean. The query helper distinguishes a state value of 2; do not equate that to the first table without tracing 0x7EA74. The code calls event-like 0xEB2EC after the writes.

The configuration worker 0x1024C invokes 0xFBC8 at 0x105E6. That helper reads the mode at 0x19BEB8, selects from a 13-entry jump table at 0x2E7698, and obtains an area index via 0x7F1A4 (20-byte per-mode structure at 0xA97D40; mode 12 can use AnySensor's underlying mode). It packs three table bytes into a 24-bit payload. For the four direct mode branches, the following loader-initialized tables each contain seven three-byte rows. The row count follows adjacent table spacing; valid range counts and units still require verification.

| Mode | Table | First three-byte row (low byte first) |
|---|---|---|
| DCV 0 | 0x19C6A4 | 10 05 18 |
| DCI 2 | 0x19C6B9 | 10 05 10 |
| 2WR 4 | 0x19C6CE | 1E 0A 28 |
| 4WR 5 | 0x19C6E3 | 1E 0A 28 |

Mode 12 branches through a secondary four-entry dispatch at 0x2E76CC. The routine constructs mode-dependent B0 payload base (e.g. 0x1200 or 0x1300) and B1 payload from the packed bytes. The local logic at 0x10068 is especially informative:

- supported mode path sets 0xFF904CBC to 1;
- when state bytes are (2,2), sets 0xFF904CBE to 1 and sends B0 payload 0x103 followed by B1 payload 0xF0F0F0;
- (1,2) sets B0 bit 1 and sends the computed B1 payload;
- (1,1) or (1,0) sets B0 bit 0 and sends computed B1, then clears the second state byte;
- unsupported mode path sends zero payloads for B0/B1 and clears both flags.

These are observed local branches, not a complete runtime state-transition graph. The autozero capture/subtraction path in receive tag 5 uses 0xFF904CAC/CB4 (64-bit values), 0xFF904CBC/CBE (byte flags) and other references 0x1800D4/D8/E0. Integer subtraction precedes ordinary measurement correction on the identified path; dynamic autozero differs from persistent calibration offset.

## 2.4 Receive framing and timing (V15–V16 findings)

DMA3 receiver at 0xFFA08C78 tests `word & 0x3F000000`. Explicit tag values 2, 4, 5, 0x25 and 0x27 occur (branches near 0xFFA08FA8, 0xFFA08D98, 0xFFA08FF8, 0xFFA0A18C, 0xFFA09E46). Different lengths and semantics are present. Tag 5 at 0xFFA090DC–0xFFA0912A combines two 24-bit payloads into a signed 48-bit integer, with sign mask `0x0000800000000000` and extension `0xFFFF000000000000`. That does not establish ADC resolution. The RX ring producer/consumer pointers 0xA97AE0/0xA97AE4 refer to 0x800000–0x9FFFFF. In the tag-5 branch a 16-byte record advance is observed, so older 8-byte estimates should not be generalized to all records. Tag 4 contains a branch assigning 9.9e37 (constant at 0x2E5BC0), a likely invalid/overrange sentinel. Actual tag ordering requires capture.

NPLC parser at 0xA49B2 scales inputs by 1000 (6, 20, 60, 200, 1000, 2000, 10000, 100000). Configuration at 0x7EC24 calculates a count using 600 or 500 at 50/60 Hz, consistent with nominal 30,000 timing units/s. It is not yet a confirmed ADC sample rate. Additional observed configuration writes at 0x19F700 group low NPLC values (125/250/500) and AC settings (3333/250/125); units unknown. Automatic line-frequency selection near 0xFFA09FE6–0xFFA0A098 also updates 50/60 and 600/500. Nominal aperture is NPLC divided by line frequency, not necessarily total measurement latency.

## 2.5 Reproduction and next tests

```
python tools/analyze_measurement_control_v17.py --firmware <01.11 LDR> --listing <application_disassembly.txt> --output evidence/firmware_v17
```

Read [V15 DMA and timing](../old/revision_reports/DM3068_timing_protocol_v15.md), [V14 AC acquisition](../old/revision_reports/DM3068_acquisition_filters_v14.md), and [V12 subsystem analysis](../old/revision_reports/DM3068_firmware_subsystems_v12.md). Independent validation should use non-invasive observation (logic analyzer on identified serial lines, meter schematic/board inspection, captured receive words under known input). Do not transmit undocumented internal words or use them as service commands. A confirmed clock, ADC model, complete message grammar, analog switch mapping and scheduler are still outstanding.

## 2.6 V18 — Separate request/reply transactions

The streaming receiver is not the only receive path. Four local helpers construct a 32-bit request on the stack, initialize a reply to zero, pass pointers to request and reply and a transfer count of 1 to 0xFFA0E2E8, then call 0xFFA0DEA0. If the returned word is zero, they retry once. They mask the returned word with `0x3F000000` and compare against the expected tag. A nonmatching tag returns zero, making zero an ambiguous result (valid zero payload or failed tag check). The exact 01.11 local sequence was inspected; the same request literal, response tag mask and repeated pair of calls occur uniquely for each of the four requests in all three examined DM3068 versions.

| 01.11 helper | Request word in RAM | Expected RX tag | Returned payload | Observed caller context |
|---|---|---|---|---|
| 0xF710 | 0x42000000 | 0x02 | low 24 bits | seven direct callers, one truncates result to a byte (0x10E0) |
| 0xF7A4 | 0x5E000000 | 0x1E | low 8 bits | configuration worker, tests return == 1 at 0x105C4 |
| 0xF83E | 0x5F000000 | 0x1F | low 8 bits | two UI-related calls; 0xE394E formats result as `%2d` with leading zero substitution |
| 0xF8D8 | 0x62000000 | 0x22 | low 24 bits | startup path at 0x11260; stores result at 0x187B58 and sets status +1 or −1 |

The low-six-bit relationship `reply_tag = request_high_byte & 0x3F` holds for these four requests. It does not establish a universal grammar. None of these are SCPI commands. Physical identities of the queried values are not established; in particular, the two-digit display value is not proven to be an FPGA revision. Do not use a zero reply as proof of successful communication.

Cross-version literal locations (not necessarily function entries):

| Request | 01.10 | 01.11 | DM3068U |
|---|---|---|---|
| 42 | 0xF1B0 | 0xF718 | 0xE8F2 |
| 5E | 0xF244 | 0xF7AC | 0xE98C |
| 5F | 0xF2DE | 0xF846 | 0xEA24 |
| 62 | 0xF378 | 0xF8E0 | 0xEABE |
| Transaction helper | 0xFFA0E150 | 0xFFA0E2E8 | 0xFFA100B8 |
| Completion helper | 0xFFA0DD08 | 0xFFA0DEA0 | 0xFFA0FC70 |

The 01.11 transaction helper disables DMA3 and DMA4, sets DMA3 CONFIG to 0x100A, assigns the RX/TX pointers and counts, reenables both channels and calls a further helper (0x1172A). Its completion routine polls DMA3 status bit 0; an 8000-iteration threshold and a subsequent 500-iteration SSYNC loop are present. These counts are **not** elapsed-time values. At 0xFFA0E4DC a separate RX setup path reads and restores the normal DMA descriptor fields from 0xFF905504 (next descriptor, start address, configuration, X count and modify), enables DMA3 and restores peripheral handling. This explains how short command/reply transactions coexist with the normal streaming receive configuration. The precise ordering at runtime and all interrupt interactions still need validation.

## 2.7 V18 — Measurement configuration object

The central worker at 0x1024C accepts a pointer in R0; e.g. caller 0x7FA9C explicitly constructs 0xAD4F1C, and 0x88088 passes that same address after writing fields. The loader initializes this RAM area to zero. The worker directly reads the fields below, so the offsets are more secure than guesses based on isolated control-word constants. Other fields may exist; the complete structure size is unknown.

| Offset | Width | Destination / encoding |
|---|---:|---|
| 0x08 | 4 | 92/93: low 24 bits then upper 3 bits |
| 0x10 / 0x14 | 4 each | 8A / AA: low 24 bits each |
| 0x18 (absolute 0xAD4F34) | 2 | 89: timing count, low 16 bits |
| 0x1A | 1 | 8E bits 0–2 |
| 0x1B / 0x1C / 0x1D | 1 each | 8E bits 3,4,5 set only if corresponding byte equals 1 |
| 0x1E | 1 | 8E bits 6–8, also selects RX configuration path |
| 0x1F / 0x20 | 1 each | 8E bits 11/12 set only for byte == 1 |
| 0x22 | 1 | 8B bits 0–1; bit 2 derives from separate argument |
| 0x23 / 0x24 / 0x25 | 1 each | 83 / B8 / B7, only selector 4 branch observed |

The normal-mode branch at 0x1050E additionally sends 8F/90 using the 32-bit field at offset zero plus the RAM value at 0x19C040. 8F and 92 carry bits 0–23; 90 and 93 carry bits 24–26. 91 and 94 each mask to 20 bits. The special branch for modes 1, 3, 9, 10 (and sensor mode 12 with underlying mode 9) instead supplies 0 to 8F/90, 0xFFFFF to 91 and 94 and invokes B4. The ordinary branch also calls B4 with a different argument. The source of the 91/94 ordinary arguments is not fully traced. These associations identify protocol arithmetic, not the physical meaning of each field.

After sending 92/93 and 8A/AA, the worker reads status using 5E. If the returned byte is not 1, it sends A0 with bit 0 set, reads 5E twice, then clears the bit. It proceeds with autozero setup (0x105E6) irrespective of the last reply value in this local path. This is evidence of a configuration handshake/recovery sequence, not a proven reset command.

The selector byte at offset 0x1E is checked for 1–6, then dispatched through the table at 0x2E770C. Index zero exists in the table but is outside the bounds check. Selector 1 uses a count from 0x19C02A and advances RX pointers by 16 bytes; selector 2 reconfigures 8B/89, updates the selector to 6 and advances the pointers by 20 bytes; selector 3 reaches the common tail; selector 4 sends 89/83/B8/B7 and advances 20 bytes; selector 5 invokes an alternate RX helper; selector 6 sends 8B/89 and advances 20 bytes. The common tail sends the packed 8E word followed by A3 with argument 1, and conditionally A4. No selector has yet been conclusively mapped to a physical ADC conversion type.

## 2.8 V18 — Integration count reaches the serial control word

This closes an important gap in V15–V17. The normal NPLC calculation at 0x7ECF0 loads the 16-bit period count from 0x19BFA8 (600 at 50 Hz or 500 at 60 Hz), multiplies by the milli-NPLC setting and calls unsigned integer division (0xF6E70, divisor 1000). The resulting count is stored as a 16-bit value at 0xAD4F34. This is precisely the offset 0x18 of the configuration object described above. The worker loads that field and passes it to the 89 constructor at 0xF04A. In resistance modes 4/5 with a separate flag at 0x19C047 clear, that constructor also clamps the count to 30 if it exceeds 30. Therefore the normal calculation is **not** the transmitted count for every configuration.

An independent aperture path at 0x7EAE0 takes a binary32 argument in R1, multiplies it by the exact binary32 constant 30000.0 (0x46EA6000 at 0x7EB62–0x7EB66) using the floating multiply helper 0xFFA0FEF0, then converts to unsigned integer at 0xF5594 and stores the low 16 bits at the same 0xAD4F34. This is stronger evidence for 30,000 count units per second than the previous period arithmetic alone. It is not a confirmed ADC sampling rate, SPORT clock or output reading rate.

In one special configuration branch (selector 2, flag at 0x19BFAA set), a mode-indexed byte at 0xA97D51 selects a u32 value from 0x187B3C; the first three loader values are 30000, 3000 and 30. That value is written to the same timing field, followed by selector 6 and 89 transmission. The alternative branch uses count 30. Do not generalize the table to undocumented indices. At 0x805A2–0x805C6 the AC processing path reads the same unsigned timing field, converts it to binary64 and uses it as a divisor before calling the digital filter at 0x12856. This connects a timing configuration quantity to numerical normalization; the exact physical relation to each sample remains unresolved.

Nominal ordinary model: `count = floor((30000 / line_frequency) * NPLC)`. The supported milli-NPLC values yield the following examples (before overrides):

| NPLC | 50 Hz count | 60 Hz count |
|---:|---:|---:|
| 0.006 | 3 | 3 |
| 0.02 | 12 | 10 |
| 0.06 | 36 | 30 |
| 0.2 | 120 | 100 |
| 1 | 600 | 500 |
| 2 | 1200 | 1000 |
| 10 | 6000 | 5000 |
| 100 | 60000 | 50000 |

For the ordinary 50 Hz, 1 NPLC case, the corresponding constructed RAM word is 0x89000258. At 60 Hz it is 0x890001F4. These are offline reconstructions, not instructions to send to an instrument. Rounding, special modes, clamping and the actual physical timing require hardware capture.

## 2.9 V18 evidence

`evidence/firmware_v18/` includes all 12 cross-version query matches, 15 field entries, 7 dispatch slots, 16 timing-model rows, 96 call contexts, 368 selected instruction records and SHA-256 identities. All listing bytes were verified against the three reconstructed LDRs (1,269,532 listing records). See chapter 07 for the reproducible invocation. No instrument commands have been executed.
