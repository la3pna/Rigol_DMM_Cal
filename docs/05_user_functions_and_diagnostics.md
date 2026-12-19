# 05 — User functions, math, display and diagnostics

Firmware 01.11 addresses; static analysis. See [V12](../old/revision_reports/DM3068_firmware_subsystems_v12.md) and [V13](../old/revision_reports/DM3068_math_acquisition_v13.md) for full detailed reports.

## Acquisition and math

`INIT:IMM`, `READ?`, `FETC?` have distinct service paths. The ordinary measurement result buffer at 0x600000 is not the 2 MiB AC ring at 0x800000. FETCH uses a pointer near 0xA97900 and preceding binary64 entries. Trigger source/count, acquisition state and output framing are not fully validated.

Math dispatch at 0x7817C supports REL, AVER, dB, dBm, LIMIT, using math configuration structure 0xA97FD4 and output 0xB30AA4. dBm computes `10*log10(1000*V^2/R)` with -300 zero branch; impedance is a mathematical reference, not physical input termination. 21 standard reference impedances (2–8000 ohms) are in table 0x2E0268. dB subtracts a reference dBm value. Statistics includes count, min/max, mean and a Welford-like incremental variance computation candidate. HOLD, limit flags and AnySensor (table entries 20 bytes, conversion routine 0x84282) remain partially reconstructed.

Eight FUNC2 service handlers in ordinary builds only return zero, but `FUNC2:FREQ` has real logic for ACV/ACI. This does not prove every front-panel secondary function is unavailable. `DISP:DATA?` constructs 256×64 one-bit BMP (2110 bytes).

## Service and self-test

28 self-test codes 601–628 identify analog and FPGA functions, including ADC offset/full-scale noise and gain, leakage, autozero, precharge, shunts, 0.2/1/10/100/1000 uA current sources, AC, frequency, capacitance and FPGA configuration. STEP 949 contains formats for tests 604–627; STEP 985 formats measured value and AZ code (not demonstrated raw ADC output). STEP 950–957 print coefficient groups. Other service steps can alter state or persist data. See [V8 diagnostic report](../old/revision_reports/diagnostics_memory_and_hardware.md) and [calibration](04_calibration_and_storage.md).

Evidence: `evidence/firmware_v8`, `firmware_v12`, `firmware_v13`.
