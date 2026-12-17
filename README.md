# Rigol DMM calibration research

Research archive, 2026-12-17. Independent investigation of Rigol SnipeCalVER, focused on DM3068/DM3068U, with related DM3058, DM858 and DM858E case files.

**No instrument has been adjusted or tested. This is an offline research project, not a ready-to-use calibration application.**

## Objective

Develop an independent Python calibration and verification tool, supporting manually entered measured reference values or a better reference DMM, manual and programmable sources, LAN, USBTMC and GPIB (including Prologix). Record as-found/as-left results, uncertainty and instrument identity. Investigate nonvolatile calibration-data backup before any adjustment.

## Files

- [Research report](docs/analysis.md): findings, commands, evidence and open questions.
- `tools/extract_calibration.py`: reproduce decrypted workbooks and optional CSV exports.
- `tools/biff8_inspect.py`: limited experimental OLE/BIFF8 inspection helper; does not preserve formulas, styles or every record type.
- `tools/inspect_dotnet.py`: experimental PE/CLR metadata and selected IL/string inspection helper; not a full IL disassembler.
- `evidence/`: locally generated file hashes and derived command/reference tables.
- `local_archive/`: private original and decoded archives, original file inventory, metadata output and derived worksheet exports; excluded from Git because redistribution rights have not been verified.

## Reproduce locally

Obtain the official calibration package from Rigol and extract it. Then run:

```sh
python -m pip install -r requirements.txt
python tools/extract_calibration.py /path/to/unpacked/package --output decoded --csv
```

The tool does not contact any instrument. Keep original and decoded manufacturer files locally. The report distinguishes static findings from unverified hardware behavior.

## Sources

- [Rigol DM Calibration Guide, April 2026](https://www.rigol.com/dam/global/downloads/brochures/en/user-manual/multimeters/DM_CalibrationGuide_EN.pdf)
- [Official calibration package](https://beyondmeasure.rigoltech.com/acton/attachment/1579/f-7a28de16-5df8-4fa6-a451-26f6f6fea0b7/0/-/-/-/-/DM_Calibration_SnipeCalVER.zip)
- User-supplied reduced archive `Rigol_analysis.zip`, README dated 2026-04-02.
- [Related DM3058E research](https://github.com/bveina/DM3058E-Calibration) (not validated for DM3068).

## Next steps

1. Resolve worksheet selection and firmware differences.
2. Trace reference-vector construction and protocol, including error handling and response parsing.
3. Verify read-only commands and establish backup/restore before writing.
4. Capture official USB communication and compare LAN/GPIB behavior.
5. Build dry-run engine, manual/automated source adapters and logs; only then implement gated adjustment.

Never send undocumented write commands or flash firmware based solely on these notes. High-voltage/current calibration requires appropriate equipment and qualified procedures.
