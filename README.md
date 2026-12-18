# Rigol DMM calibration research — revision 5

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
