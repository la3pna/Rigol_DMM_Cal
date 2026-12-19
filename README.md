# Rigol DM3068 technical reference and firmware research

Revision 18 — 2026-12-19. Consolidated technical documentation, offline analysis tools, generated evidence and previous research reports. Main target: DM3068. Related variants: DM3068U, DM3058 and DM858 family.

## Technical reference

1. [Architecture, firmware and boot](docs/01_architecture_and_firmware.md)
2. [Measurement control, FPGA link, DMA and autozero](docs/02_measurement_control_and_fpga.md)
3. [Measurement algorithms, AC equalizer and RMS](docs/03_measurement_algorithms.md)
4. [Calibration, coefficients and storage](docs/04_calibration_and_storage.md)
5. [Math, user functions and diagnostics](docs/05_user_functions_and_diagnostics.md)
6. [Communications and SCPI](docs/06_communications_and_scpi.md)
7. [Reproduction, evidence and open questions](docs/07_reproduction_and_status.md)

V18 traces NPLC/aperture counts to the 89 control-word constructor, identifies a configuration-object layout and four request/reply patterns shared by three DM3068 firmware versions. V17 establishes a DMA4 command transmit path separate from DMA3 receive, identifies SPORT1 initialization, control-word constructors and mode/range-dependent autozero tables. The exact ADC type, physical sample clock and most command-field semantics remain unresolved. Earlier V16 observations on tagged data and NPLC are integrated in chapter 02.

`old/revision_reports/` preserves previous reports, including superseded assumptions. `tools/` and `tests/` remain in their usual locations. `evidence/` contains machine-readable outputs and packed large files; use `tools/unpack_evidence.py` as needed. Original vendor firmware, vendor calibration workbooks and full manufacturer-derived listings are not newly published. Historical public files may remain in Git history. No physical instrument, calibration, firmware modification or restore has been validated.
