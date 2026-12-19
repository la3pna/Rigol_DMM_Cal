# 04 — Calibration protocol, coefficients and nonvolatile storage

V17 consolidated index and current conclusions. Original calibration workbook and vendor firmware inputs are private/local; extracted research indexes and scripts are included. No adjustment, backup or restore is validated on hardware.

## Host calibration and model mapping

DM3068 / DM3068U / DM3068A = SWALLOW (type 5). DM3058 variants = SNIPE (type 3); separate old/new version threshold. DM858 family = DAMSELFISH; MC3065 = IBIS. Do not assume steps are interchangeable. The SWALLOW host worksheets use 99 distinct steps; tables in two ordinary firmware builds have the same 224 indexed/direct case numbers and alias groups. A case target alone does not establish valid behavior. Some verification worksheet paths also adjust/save. The initial V2 reference is preserved in [technical reference](../old/revision_reports/DM3068_technical_reference.md).

## Persistent block

A flash-to-RAM copy moves exactly 0x840 = 2112 bytes from `0x201F0000` to `0xFF904CC4` (exclusive end 0xFF905504). STEP 1000 has an erase/program-like call path, including 16-bit word programming (1056 halfwords). Physical erase geometry and backup/restore behavior remain untested. STEP 1001 initializes nominal constants, not a demonstrated factory restore; STEP 1002 skips to common completion in the ordinary builds. Metadata at flash 0x201E0000 is separate. Do not run undocumented steps or write flash without validated backups and metrological standards.

| Offset | Field group (candidate unless stated) |
|---|---|
| 0x004 | DCV, 5 ranges × 40 B |
| 0x0CC | 2-wire resistance |
| 0x1E4 | 4-wire resistance |
| 0x2FC | DCI |
| 0x3EC | ACV |
| 0x450 | ACI |
| 0x4C8 | Capacitance |
| 0x558 | Frequency |
| 0x578 | PGA fields |
| 0x590 | DCV linearity |
| 0x610 | ACV linearity |
| 0x628 | Ohm linearity |
| 0x6C0 | AC low filter index, operational 1-byte write |

DCV range structure: offset, positive slope, negative slope, positive measurement, negative measurement, each binary64. Adjustment worker at 0x4430 uses status 0x180114 and operation 0xA94FDC. Candidate gain formula `reference/(measured-offset)`; normal measurement correction uses polarity-selected gain. Diagnostic STEP 950–957 output covers 974 of 2112 bytes by the original V6 print-field analysis; aliases and wrong diagnostic labels exist. V9 found additional buffer references but coverage is not semantic completeness.

## Backup and readback

STEP 940 has a typed memory-read candidate, address then datatype argument; conversion resembles unsigned base-10 strtoul. Local validation checks zero; complete valid-region/alignment validation and actual SCPI framing/transport are not established. The U8 offline assembler is available, tested on synthetic logs. Do not issue arbitrary reads of memory-mapped I/O or unverified writes. Binary backup and restore are not demonstrated. Use independent As Found and As Left verification for real calibration.

## Detailed historical evidence

- [V2 original technical reference](../old/revision_reports/DM3068_technical_reference.md)
- [V5 dispatch and save](../old/revision_reports/calibration_dispatch_and_storage.md)
- [V6 storage and print field inventory](../old/revision_reports/calibration_storage_and_readback.md)
- [V7 defaults and output](../old/revision_reports/output_defaults_and_scpi_inventory.md)
- [V9 typed readback](../old/revision_reports/step940_memory_readback.md)
- [V11 DCV worker and flash programming](../old/revision_reports/blackfin_disassembly_and_calibration_v11.md)
- [V14–V15 AC filter calibration](03_measurement_algorithms.md)

Evidence: `evidence/calibration_v5`, `calibration_v6`, `calibration_v7`, `firmware_v8`, `firmware_v9`, `firmware_v11`, `firmware_v14`, `firmware_v15` and host CSV indexes at `evidence/`.
