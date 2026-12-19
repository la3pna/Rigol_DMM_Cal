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
