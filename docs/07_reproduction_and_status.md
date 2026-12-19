# 07 — Reproduction, evidence and open questions

## Scope and evidence rules

Static, offline reverse engineering of supplied firmware. Distinguish exact bytes/instructions, observed local control flow, inferred semantics, mathematical simulation, and physically verified behavior. No instrument hardware test has been performed. All reports are English; old revisions are retained verbatim for provenance and may contain superseded assumptions. Historical hyperlinks can refer to former locations; use the current README for navigation.

`tools/` contains reproducibility scripts, `tests/` contains offline tests, `evidence/` contains generated CSV, JSON and figures. Large evidence files may be stored in compressed archives to avoid oversized transfers. Run `python tools/unpack_evidence.py` before using tools that expect the original CSV paths. This restores the exact content of packed files, checking hashes. Original Rigol firmware, original workbook material, vendor binaries and full IL/disassembly listings are excluded from new public distribution; obtain the supplied original inputs separately. The public research manifest documents included files and SHA-256/Git blob identities.

## Reproduce V17

1. Build GNU objdump via `tools/build_blackfin_objdump.sh` from the supplied Binutils 2.44 source archive.
2. Export ELF analysis images with `tools/inventory_firmware_v10.py`; generate listing with `tools/analyze_disassembly_v11.py` (see their `--help`).
3. Run `python tools/analyze_measurement_control_v17.py --firmware <01.11 LDR> --listing <application_disassembly.txt> --output evidence/firmware_v17`.
4. Inspect `summary.json`, `focused_instructions.csv`, `control_call_sites.csv`, `control_family_literals.csv`, `mode_dispatch.csv`, `autozero_parameter_tables.csv`.

Verified 01.11 input SHA-256: `5df8209689e27181ff256dc4ffcfab31596c3ebd8539925df610d1526893476a`. Listing SHA-256: `f849b6caf5b70188fed76ae6f2dfbb60249a395e44d8b00867d9eac041b0ac21`.

## Open questions

| Area | Required next evidence |
|---|---|
| Exact Blackfin and ADC chips | Board markings, schematic or chip ID read through known safe method |
| SPORT framing and physical sample rate | Non-invasive captured RX/TX and clock with known mode |
| FPGA command semantics | Cross-reference caller context, compare firmware and capture hardware |
| DC integration and autozero | Full receive decoder and scheduler, known input codes |
| AC filter bank | Runtime filter selection and measured response |
| Storage | Validated instrument-specific backup, erase geometry, safe restore |
| SCPI output | LAN/GPIB/USB traces and exact framing |
| Firmware update | Checksum/signature validation and safe recovery |

Current results are not a guarantee of correctness, nor a service procedure. Do not use unverified service commands to adjust a functioning meter.

## Reproduce V18

```bash
python tools/analyze_control_protocol_v18.py --firmware <01.10 LDR> <01.11 LDR> <DM3068U LDR> --listings <V11 listing directory> --output evidence/firmware_v18
```

The listing directory contains one version-named subdirectory per firmware, each with `application_disassembly.txt`. The script checks every listed byte against the decoded firmware, extracts request/reply signatures across the three builds, and outputs selected local instructions, configuration-field call sites and the nominal count model. Tests cover the offline count and split-field arithmetic, not device communication. The physical interpretation of the command fields, ADC model, measured sample rate and full wire framing are still open.
