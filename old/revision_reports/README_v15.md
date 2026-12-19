# Rigol DMM firmware research — revision 15

- [V15 timing, DMA framing and AC filter selection](docs/DM3068_timing_protocol_v15.md). Signed 48-bit payload reconstruction, DMA descriptors, NPLC timing, and AC filter winner selection.
- Reproduction: `tools/analyze_timing_v15.py`; evidence: `evidence/firmware_v15/`.
- Actual ADC sample rate and instrument backup/restore are not validated.

---

# Rigol DMM firmware research — revision 15

- [V15 AC filter selection, linearity and timing](docs/DM3068_filter_selection_v15.md): polynomial and RMS correction before selection, final selection and RAM persistence, possible index-25 bounds mismatch, normalized power-filter cutoff and settling, DMA framing and timer observations.
- Reproduce with `tools/analyze_filter_selection_v15.py`; evidence in `evidence/firmware_v15/`. The above-target selection branch has unresolved reachability; two distinct policy models are explicitly distinguished. No hardware testing or safe restore.
- The publication package excludes the full manufacturer-derived IL listing; keep that separately in the private research archive.

---

# Rigol DMM firmware research — revision 14

- [V14 acquisition pipeline and AC filters](docs/DM3068_acquisition_filters_v14.md): identifies DMA3-linked ring producer, two-section AC equalizer, power-domain smoothing, 28 filter settings and 25-candidate calibration replay for step 530.
- [V13 math and acquisition](docs/DM3068_math_acquisition_v13.md): dB/dBm, REL, HOLD, sensor services and GPIB candidates.
- Reproduce V14 with `tools/analyze_acquisition_v14.py`; evidence in `evidence/firmware_v14/`. Frequency response is normalized to sample rate; no instrument verification. Earlier sections are historical and may be superseded.

---

# Rigol DMM firmware research — revision 12

- [V12 firmware architecture and subsystem analysis](docs/DM3068_firmware_subsystems_v12.md): four applications and expanded bootloader; eleven common measurement modes, normal measurement correction (DC, AC, resistance, frequency/period, diode, capacitance), NPLC/aperture/autozero, acquisition and trigger services, streaming statistics, BMP display data, Ethernet controller, LAN services, and recovery of the DM3068U command table.
- New offline reproducibility tools: `tools/analyze_subsystems_v12.py`, `tools/recover_u_scpi_v12.py`, `tools/export_boot_v12.py`, `tools/focused_subsystems_v12.py`; evidence at `evidence/firmware_v12/`.
- **V12 supersedes the V10 disassembler blocker, V11's incomplete boot scope, and V4's inability to traverse the U command table** (two original invalid sibling links remain documented). Older sections below are historical snapshots, including superseded assumptions. No physical testing, validated calibration backup/restore, or full semantic decompilation exists.
- Original firmware files and full vendor-derived listings are kept privately, not duplicated in this cumulative research ZIP. A separate V12 boot listing ZIP supplements the V11 listing archive.

---

# Rigol DMM calibration research — revision 11

- [V11 GNU Blackfin disassembly and DCV calibration worker](docs/blackfin_disassembly_and_calibration_v11.md). GNU Binutils 2.44 built successfully; seven image listings generated, direct calls audited, calibration state variables and independent DCV coefficient writes identified.
- Reproduce with `tools/build_blackfin_objdump.sh` and `tools/analyze_disassembly_v11.py`. Evidence in `evidence/firmware_v11/`. Full private listings are archived separately. No hardware validation or safe backup/restore established.

# Rigol DMM calibration research — revision 10

- [V10 whole-firmware inventory and analysis export](docs/whole_firmware_inventory.md) — whole-program candidate inventory, validated analysis-only ELF export, hardware literal comparison, RTOS/network evidence and update-image metadata.
- Reproduce with `tools/inventory_firmware_v10.py` and `tools/map_flash_and_libraries_v10.py`. Evidence in `evidence/firmware_v10/`.
- A real Blackfin disassembler remains unavailable locally; the new exporter supports external objdump. No validated instrument backup, firmware update or adjustment.

# Rigol DMM calibration research — revision 9

- [V9 STEP 940 argument flow and buffer references](docs/step940_memory_readback.md) — address-first/datatype-second evidence, decimal conversion candidate, zero-address rejection and additional buffer access candidates.
- Reproduce with `tools/analyze_step940_v9.py`; evidence in `evidence/firmware_v9/`. No validated wire syntax or safe backup/restore.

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

## V13

See [math, acquisition and peripheral analysis](docs/DM3068_math_acquisition_v13.md). V13 adds focused verified instruction evidence, math-mode and dBm reconstruction, secondary-function stub identification, and AC processing analysis. Prior V1–V12 documentation retained. No hardware testing or firmware writes.
