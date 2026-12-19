# DM3068 AC filter selection, linearity and timing — V15

## Scope

Reference image 01.01.00.01.11.00.00, SHA-256 `5df8209689e27181ff256dc4ffcfab31596c3ebd8539925df610d1526893476a`. The supplied GNU Blackfin listing was checked against 433,559 byte records from the decoded load image. V15 extends V14, particularly the selection logic following STEP 530. The model is for ordinary finite positive measurements; it is not a CPU emulator, an instrument measurement or an instruction to run undocumented service operations. Addresses below are for 01.11 only.

## 1. Correction applied before candidate selection

V14 identified the average of 2,000 square-rooted power estimates following 8,000 settling samples. The average is stored in two arrays (`0x19BB8C` and `0x19BC54`) at `0x1264C–0x12678`. The first array is then modified in place by two calls at `0x12688` and `0x1269E`; the second retains the original average.

* `0x3A04–0x3AE6`: polynomial correction `p(x) = a0 + a1*x + a2*x*x`, in the order expressed by the multiply/add sequence. Three binary64 fields are fetched at calibration offsets `0x610`, `0x618`, `0x620` (`0xFF9052D4` onwards). V6 reports these as `ACV_LINEAR`. Initializer analysis in V8 identified nominal `(0,1,0)`.
* `0x5044–0x5156`: the caller supplies range index 1. It reads the range offset-like value `OnePer` at calibration offset `0x408` and `Full` gain at `0x400`. For ordinary positive finite values where the input exceeds the offset, the sequence is `Full * sqrt(p(x)^2 - OnePer^2)`; the alternate branch writes zero. This agrees with earlier AC correction analysis. Do not generalize these particular range offsets to other ranges; the stride is 20 bytes.

Thus the search compares the **corrected** RMS estimates, not the untouched capture means or the equalizer transfer functions alone. Neither calibration coefficient values for a real meter nor physical reference accuracy can be inferred from the update image.

## 2. Candidate selection and persistent field

Search loop `0x126AE–0x127CA` examines indices 0 through 24. For ordinary finite operands the helper `0xFFA0FE48` returns a strict less-than condition via CC: positive high/low word comparisons distinguish `<`, `==`, `>`; sign handling and special IEEE cases exist. `0xF55D8` removes the sign of ordinary negative values. Reference `0x2E8840` is binary64 **2.0001**, not 2.0.

| Location | Meaning | Initial load-image value |
|---|---|---|
| 0x187D54 | best absolute error | 2.0 |
| 0x187D5C | index of best error | 255 (unset) |
| 0x187D60 | recorded error of above-target candidate | 2.0 |
| 0x187D68 | recorded above-target index | 255 (unset) |
| 0xFF905384 | selected filter index, calibration offset 0x6C0 | set to 13 by initializer code |

The first comparison (`0x126DE–0x12724`) updates the global best error and index when the absolute error decreases. The second (`0x1274A–0x127C4`) repeats that calculation and compares to the same global error; the exact update ordering matters. **Important qualification:** since the first branch can store a smaller error before the second comparison, a strict comparison of an identical recomputed error would not pass. The second comparison must be resolved at instruction/ABI level before asserting the above-target branch executes for a new minimum. The presence of the branch, above-target check and final preference is proven, not its reachability for ordinary finite operands. The Python model and synthetic examples represent the apparent intended policy (above-target candidate on a new record), not an instruction-exact trace. A literal sequential strict comparison model would leave the above-target index unchanged after the first update. Both possibilities are documented; do not use the model for adjustment.

Final branch `0x127CC–0x12848` first checks the above-target index against 255, checks that its corrected value is strictly above 2.0001, and writes it at `0x12824` if accepted. Otherwise it writes the best index at `0x12844` if that index is not 255. If no index is available, the existing calibration byte is left unchanged. The caller invokes `0x1198C` to load the selected coefficients and clears calibration status. No flash programming occurs in this local tail. Permanent persistence requires a separate verified save flow. The above state variables are initialized in the load image; V15 has not proven their reset before repeated calibrations, so repeated-run behavior is uncertain.

## 3. Possible off-by-one defect in service index setter

Initializer stores at `0x3EE8` and `0x4326` select index 13. STEP 939 dispatch (`0x9FD7C`) parses a value and at `0x9FDF2–0x9FE0A` accepts unsigned indices **1 through 25 inclusive** and writes the input byte directly, with no subtraction. The filter loader at `0x119F6–0x11A5A` reads that byte and multiplies by 8. The 25-entry arrays are contiguous; valid zero-based indices are 0–24. Index 25 reads the first value of the next coefficient array, and the last such read lands at the beginning of the 10,000-value capture buffer. The `index_25_aliases.csv` file demonstrates the initial image bytes at those addresses. It also excludes legitimate index zero from this setter. This is a credible bounds mismatch in the observed path, not a hardware-confirmed defect; other call paths or validation have not been ruled out. Do not test by writing invalid calibration data.

## 4. Power-domain filter transient metrics

Using the V14 five-stage model with zero states and a unit step at the input of the **power filter**, V15 calculates normalized -3 dB frequency and sample counts. These are not front-panel AC bandwidth or whole-meter settling times; square root, later filtering, autorange, ADC and timing remain separate.

| Bank | -3 dB f/fs | Samples to 90% power | Samples to 99% power | Samples to 99.9% power |
|---|---:|---:|---:|---:|
| 0 | 0.0002313674 | 2121 | 3079 | 3925 |
| 1 | 0.0015424429 | 319 | 463 | 590 |
| 2 | 0.0115633385 | 43 | 63 | 79 |

All have unity DC gain. Divide sample count by the effective filter sample rate for time, and multiply normalized cutoff by that rate for Hz. The physical sample rate is not established; these values deliberately remain normalized. The setup `0x1198C` reads a per-mode byte at `0xA97D51+20*m` and directly selects the three power filter coefficient entries. It also bypasses the pre-square equalizer for nonzero entries. The separate routine `0x9E548` uses per-mode timing values and thresholds 20/200 (for modes other than 1, 3 and 12), then outputs `FAST`, `MEDIUM`, or `SLOW` at `0x9E5F6`, `0x9E604`, `0x9E612`. This is a separate mapping; the speed labels must not be blindly mapped to the filter bank indices.

## 5. Timing and DMA framing observations

`0x116E4` reads CYCLES and CYCLES2, combines the two into a 64-bit counter via shift by 32 and OR. `0x11784` waits against a counter threshold proportional to `(argument-2)*400` for arguments >=2. `0x1180A` calls it with 1000. This suggests a nominal 400-cycle timing unit (consistent with 400 MHz if interpreted as microseconds), not proof of core clock or ADC rate. STEP 530 uses a different delay helper: `0x11758` calls `0x1172A(700)` for an inclusive count, with the latter performing a counted NOP loop, not ADC sample collection. Neither host wait time nor this software delay gives the sampling rate.

The DMA reader masks payload with `0x00FFFFFF` (R7 initialized to -256 then logically shifted right 8 at `0xFFA08C86–8E`), separately masks tag `0x3F000000`, and has distinct paths for tags 2, 4 and 5. Tag 4 path constructs packed values from multiple words (`0xFFA08DDC–0xFFA08E46`); tag 5 path aligns the current DMA address down to a 16-byte boundary at `0xFFA09016–0xFFA09026`. These are structural framing observations, not identification of the ADC, sign conventions or full record protocol. Further tag paths and DMA peripheral mapping are open.

## 6. Reproduction

```
python tools/analyze_filter_selection_v15.py --firmware /private/01.11/DM3068_System.ldr --listing /private/01.11/application_disassembly.txt --output evidence/firmware_v15
```

The tool exports focused instruction records, initial constants, candidate references, potential index-25 aliases, synthetic selection examples, and calculated normalized power-filter metrics. The synthetic examples report both the intended-policy hypothesis and the literal sequential strict model; the former is not a verified implementation. No instrument access, raw firmware publication, verified restore, or physical measurement is performed.
