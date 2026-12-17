# Rigol DMM calibration research — revision 3

- [DM3068 technical reference (host protocol, corrected SWALLOW mapping)](docs/DM3068_technical_reference.md)
- [Firmware analysis (new Blackfin/LZMA and ARM/Android findings)](docs/firmware_analysis.md)
- `evidence/firmware_v3/`: hashes, block maps, token locations, pointer candidates, DM800 tar/APK inventory and calibration symbols.
- `tools/inspect_firmware.py`: reproducible offline analysis with standard-library Python.

Revision 2 evidence and tools are preserved. The input firmware binaries and decoded manufacturer workbooks are not redistributed in this package. Keep the original archives privately. No physical instrument has been tested or adjusted, and no firmware has been executed. No verified coefficient backup or restore procedure exists yet.
