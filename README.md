# Rigol DMM calibration research — revision 8

- [V8 diagnostics, memory read candidate and hardware](docs/diagnostics_memory_and_hardware.md) — STEP 940 typed address/value formats, diagnostic inventory, 128 bytes of initializer writes, 28 self-test codes, Spartan-3E XC3S100E identification and FDRI comparison.
- `tools/analyze_diagnostics_v8.py` reproduces evidence for the two ordinary DM3068 builds and FPGA/resource comparison for the U variant. `tools/assemble_u8_readback.py` is offline only; five synthetic tests pass.
- **No verified memory read command syntax, binary backup or restore exists.** Do not probe undocumented steps or cross-flash firmware.

## Revision 7

- [V7 output, defaults and SCPI inventory](docs/output_defaults_and_scpi_inventory.md): normalized output helper comparison, local initialization writes to five DCV linearity offsets, erased final 64 KiB in update images, deduplicated SCPI paths and version comparison.
- `tools/analyze_output_and_defaults.py` and `tools/classify_scpi.py` reproduce the new evidence in `evidence/calibration_v7/`.
- **STEP 1001 is not a validated factory restore.** No verified full backup or physical test exists. Do not send undocumented commands or erase/program flash to investigate.

## Revision 6

- [V6 calibration storage and diagnostic readback](docs/calibration_storage_and_readback.md) — explicit 2112-byte flash-to-RAM copy and eight coefficient-reporting candidates (steps 950–957).
- `tools/map_calibration_readback.py` reproduces 201 output fields per build from actual instruction sequences; `tools/inspect_calibration_dump.py` is a provisional offline viewer of independently obtained data.
- `evidence/calibration_v6/` contains derived field locations, copy evidence, branch summaries, candidate references, hashes and coverage statistics.
- **No verified instrument backup exists.** Reported text covers only 974 bytes; aliases and limited print precision preclude lossless restoration. No physical instrument has been tested. Do not send undocumented calibration or memory-test commands without verifying the whole path.

## Revision 5 and earlier

- [V5 calibration dispatcher and candidate NOR storage](docs/calibration_dispatch_and_storage.md) — 224 mapped IDs per ordinary firmware build, correction to STEP 1002, and storage call candidates.
- `tools/map_calibration_dispatch.py` and `tools/inspect_storage_candidates.py` reproduce the new offline analysis.
- `evidence/calibration_v5/` contains the new CSVs and SHA-256 manifest.

V5 is partial instruction-level analysis, not a full Blackfin disassembly. Do not assume verified backup or restore.

## Revision 4 and prior research

- [DM3068 technical reference (host protocol, corrected SWALLOW mapping)](docs/DM3068_technical_reference.md)
- [SCPI dictionary and dispatch analysis (new V4)](docs/scpi_dispatch.md)
- `tools/extract_scpi_tree.py` and `tools/trace_calibration_calls.py`: offline dictionary, memory reconstruction and candidate call extraction.
- `evidence/dispatch_v4/`: version-specific command trees, maps, vector associations and candidate direct calls.
- [Firmware analysis (new Blackfin/LZMA and ARM/Android findings)](docs/firmware_analysis.md)
- `evidence/firmware_v3/`: hashes, block maps, token locations, pointer candidates, DM800 tar/APK inventory and calibration symbols.
- `tools/inspect_firmware.py`: reproducible offline analysis with standard-library Python.

Revision 2 evidence and tools are preserved. The input firmware binaries and decoded manufacturer workbooks are not redistributed in this package. Keep the original archives privately. No physical instrument has been tested or adjusted, and no firmware has been executed. No verified coefficient backup or restore procedure exists yet.

Revision 4 resolves the ordinary DM3068 SCPI hierarchy and candidate function pointers. `DATA?` belongs to DISPLAY, not calibration. The DM3068U tree is rejected by the strict traversal. No full firmware disassembly or coefficient readback has been completed.
