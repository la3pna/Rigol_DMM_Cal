# 03 — Measurement conversion, correction, digital filtering and timing

V17 consolidated reference. The equations are reconstructed from firmware 01.11; no numerical comparison to a physical meter has been done. The [measurement control chapter](02_measurement_control_and_fpga.md) covers acquisition and autozero.

## Normal measurement correction

| Mode | Reconstructed correction |
|---|---|
| DCV / DCI | Subtract stored offset, then multiply by polarity-specific gain |
| ACV / ACI | Quadratic offset correction followed by gain: candidate `G*sqrt(x*x-o*o)`; clipping/invalid handling is separate |
| 2WR / 4WR | Distinct range coefficient groups, offset/gain |
| Continuity / diode | Offset/gain or polarity-specific path |
| Frequency / period | Scale frequency, period is reciprocal of corrected frequency |
| Capacitance | Scale and offset; exact measurement physics unresolved |

See [V12 sections 4–6](../old/revision_reports/DM3068_firmware_subsystems_v12.md) for routine addresses and operand flow. The DC calibration structure is 40 bytes per range, starting at offset 4 of the 2112-byte buffer; [calibration chapter](04_calibration_and_storage.md) separates coefficient creation from application.

## AC equalizer and RMS

V14 identified two cascaded first-order recursive sections before squaring. With internal states `u[n]=x[n]+a*u[n-1]`, `w[n]=v[n]+d*w[n-1]`, the transfer function is `(c+b*z^-1)*(g+f*z^-1)/((1-a*z^-1)*(1-d*z^-1))`. The 28 extracted coefficient sets include three normal sets and 25 calibration candidates; all 16 coefficient arrays match across ordinary 01.10, 01.11 and U. The normalized response is in V14 evidence. Do not label the frequency axis in Hz until actual sample rate is known.

Five recursive power-domain smoothing sections follow squaring. Each has `H(z)=k*(1+z^-1)/(1-alpha*z^-1)`. Coefficients:

| Set | k | alpha | Normalized -3 dB | 99% settling (samples) |
|---:|---:|---:|---:|---:|
| 0 | 0.0018814 | 0.9962372 | 0.00023137 | 3079 |
| 1 | 0.0124104 | 0.9751792 | 0.00154244 | 463 |
| 2 | 0.0861302 | 0.8277396 | 0.01156334 | 63 |

These values describe the model, not instrument latency or the full analog frequency response. Three additional sections exist; their exact application is not settled. See [V14](../old/revision_reports/DM3068_acquisition_filters_v14.md), [V15 selection](../old/revision_reports/DM3068_filter_selection_v15.md), and [V15 timing](../old/revision_reports/DM3068_timing_protocol_v15.md) for equations, plots, addresses and caveats.

## AC low-frequency calibration

STEP 530 captures 10,000 values (reference 2 V / 10 Hz in host procedure), replays the data through 25 coefficient sets, discards 8,000 points for settling, and accumulates the following 2,000 square-rooted power values. The target literal is 2.0001. The selected index is written at calibration offset 0x6C0 (`0xFF905384`), one byte; V6's earlier inferred two-byte print access is not the operational field width. V15 found a possible redundant alternative-minimum comparison and a possible 1–25 vs 0–24 bounds mismatch. These are unverified defects, not tested behavior. Flash storage is separate.

## NPLC and raw codes

NPLC representation is integer thousandths. Nominal integration times derive from NPLC / line frequency; the 30 kHz candidate timing base is not a verified sample rate. The [control chapter](02_measurement_control_and_fpga.md) contains detailed register and message evidence.

Evidence: `evidence/firmware_v12`, `firmware_v13`, `firmware_v14`, `firmware_v15`, `firmware_v17`.

## V18 timing and normalization

The ordinary NPLC count and separate aperture-derived count now have a traced destination: 0xAD4F34, offset 0x18 of the configuration object, sent through control family 89. The aperture path multiplies by 30000.0; the same field is read as a divisor in the AC processing path (0x805A2–0x805C6). Mode-specific count overrides and a resistance-mode clamp are documented in [chapter 02](02_measurement_control_and_fpga.md#28-v18--integration-count-reaches-the-serial-control-word). These findings support a nominal 30 kHz timing-unit rate but do not prove the sample frequency used by the AC filters. Normalized filter-response plots must not be relabelled in Hz without additional evidence.
