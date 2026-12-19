# DM3068 timing, DMA framing and AC filter selection — V15

Scope: static offline analysis of ordinary firmware 01.01.00.01.11.00.00. The full GNU objdump listing was compared with the reconstructed loader image: 433,559 byte records matched. The evidence directory contains 1,568 selected instructions, extracted constants, and explicitly derived timing and DMA models. No hardware commands were executed.

## 1. DMA receive path

The descriptor builder at 0xFFA0DFF0 divides 1200 by the requested number of words per descriptor. Call sites at 0x106F2, 0x1074E, 0x107AE and 0x10844 supply five words to the setup path through 0xFFA0E4DC. For that configuration the reconstructed ring consists of 240 descriptors at 0xFF905504, with a 16-byte stride, and 1200 32-bit destination words at 0xFF804110 (4800 bytes). The last descriptor links to the first. Each descriptor includes a next pointer, destination pointer, configuration 0x758B, X_COUNT=5 and X_MODIFY=4. These are observed writes, not a claim that every field is fetched by the DMA engine. The descriptor storage ends at 0xFF906404 (exclusive), and the data storage ends at 0xFF8053D0 (exclusive). Other setup modes may use different descriptor lengths.

SPORT1 configuration references include 0xFFC00920 and 0xFFC00924, with values 0x4600 and 0x010F; the latter's low five bits are consistent with a 16-bit serial word. The DMA channel 3 registers and SPORT1 setup are consistent with the Blackfin SPORT receive path. The physical ADC identity, serial clock and relation of DMA words to conversions have not been established. DMA word width is not the ADC resolution.

## 2. Tagged signed 48-bit payload

The receive routine at 0xFFA08C78 masks the tag field with 0x3F000000. The branch for tag 5 contains a particularly clear two-word decode at 0xFFA090DC–0xFFA0912A, with 24-bit payload masks, a 24-bit shift and sign extension. Represent the low and high payload words by `lo` and `hi`, not necessarily consecutive wire words:

```python
u = ((hi & 0xffffff) << 24) | (lo & 0xffffff)
s = u - (1 << 48) if u & (1 << 47) else u
```

The sign mask and extension mask stored at 0x2E5B98 and 0x2E5BA0 are respectively 0x0000800000000000 and 0xFFFF000000000000. Stores at 0xFFA0913A/3C write the two 32-bit halves to the ring buffer. A 16-byte record advance is visible in this branch; the branch around 0xFFA09E70 also contains analogous payload assembly for tag 0x27, with different surrounding grouping. The semantic meanings of tags, physical wire ordering, ADC bit depth and sample interval remain unknown. The Python model is tested at signed 48-bit endpoints, not against real acquisition captures.

## 3. Line-frequency timing and NPLC

The line-frequency parser at 0x98726 recognizes 50 and 60 and writes float values to 0x19BFA4 and integer values 600 or 500 to 0x19BFA8. A similar automatic selection path is present near 0xFFA0A026. Both combinations imply a nominal 30,000 timing units per second. This is a candidate timing base, not evidence of a 30 kS/s ADC or an independently verified integration gate.

The NPLC parser at 0xA49B2 scales its numeric input by 1000 and branches on the accepted integer values. Configuration code at 0x7EC24 and the branch at 0x7ECF0–0x7ED04 multiply the line-frequency count by the scaled NPLC and call a division helper with 1000. The parser sets an additional mode-indexed parameter at 0x19C0A4+4*m; its units are unknown.

| NPLC | Parser parameter | Nominal aperture 50 Hz (ms) | Nominal aperture 60 Hz (ms) | Derived timing count 50/60 Hz (integer truncation model) |
|---:|---:|---:|---:|---:|
| 0.006 | 600 | 0.12 | 0.10 | 3 / 3 |
| 0.02 | 300 | 0.4 | 0.333333 | 12 / 10 |
| 0.06 | 150 | 1.2 | 1.0 | 36 / 30 |
| 0.2 | 70 | 4 | 3.333333 | 120 / 100 |
| 1 | 30 | 20 | 16.666667 | 600 / 500 |
| 2 | 20 | 40 | 33.333333 | 1200 / 1000 |
| 10 | 10 | 200 | 166.666667 | 6000 / 5000 |
| 100 | 3 | 2000 | 1666.666667 | 60000 / 50000 |

Apertures are mathematical NPLC/f values, not measured latency. Rounding, minimum count and mode-specific gate generation still require tracing. The derived count is not a measured sample count.

## 4. Final selection of the AC compensation filter

The calibration replay described in V14 stores 25 candidate means at 0x19BB8C+8*i. The worker loop at 0x126AA–0x127CA compares the absolute difference from the double constant 2.0001 at 0x2E8840. The ordinary minimum is at 0x187D54 and its byte index at 0x187D5C; the loader initializes them to 2.0 and 0xFF. The second minimum/index are at 0x187D60/0x187D68, initially 2.0/0xFF. These are image initializers, not a guarantee of reset before each run.

The first comparison calls 0xFFA0FE48 at 0x12706 and updates the ordinary minimum at 0x12718/1A and index at 0x12720. A second comparison at 0x12772 rereads the **same** ordinary minimum, not the alternate minimum. Under the reconstructed strict-less-than semantics for finite operands, the second comparison cannot succeed in a sequential loop: an improved value has just replaced the minimum, and a non-improved value is not smaller. It then contains a comparison of candidate mean against the target at 0x127A4. This is an apparent redundant or defective branch, not a validated firmware bug; floating-point exceptional cases, helper semantics and concurrent state changes remain limitations. The model does not silently repair the observed algorithm.

At 0x127CC–0x12826 the alternate index is considered if it is not 0xFF and its mean is above the target. Otherwise the ordinary index is considered at 0x12828–0x12844. The selected byte is written to 0xFF905384 (calibration buffer offset 0x6C0). The consumer around 0x119F6 uses a byte index to choose the candidate table. This corrects the earlier assumption that AcLowFilterSite is necessarily a 16-bit field: the operational index is one byte, and the adjacent byte is not yet classified. No flash erase/program call is identified in this local selection block. Permanent storage remains a separate operation; do not run undocumented adjustment steps on an instrument without a validated backup and suitable standards.

## 5. Reproduction and limitations

Run from the research root:

```
python tools/analyze_timing_v15.py --firmware <01.11 LDR> --listing <application_disassembly.txt> --output evidence/firmware_v15
```

The program checks every listing byte record against the decoded input and records SHA-256 hashes. Its timing, descriptor and selection models are not CPU emulation. Actual integration gating, ADC sampling frequency, tag semantics, full analog switching, filter-bank selection on repeated runs and physical backup/restore remain unresolved. The V14 normalized filter response must not yet be assigned a frequency axis in Hz using the inferred 30 kHz timing base.
