# Rigol DM3068 firmware investigation — revision 3

**Revision 4 update:** see [SCPI dictionary and dispatch](scpi_dispatch.md) for the reconstructed command hierarchy, function vector addresses, call candidates and correction of the DATA? interpretation. The unresolved statements in sections 5 and 8 below are historical.

Date: 2026-12-17. Companion to `DM3068_technical_reference.md`. This chapter supersedes the firmware limitations in revision 2; the host-side SWALLOW mapping remains in force. All results are from offline analysis. No physical instrument has been connected, updated or adjusted. No claim of verified calibration-data readback is made.

## 1. Sources and reproducibility

New inputs (user-provided archives): `DM3068(DSP)update.zip` (nested DM3068Update.zip, two PDF documents), `DM3058 firmware.zip` (LDR and release documentation), and `DM800 Firmware.zip` (GEL and text documentation). Previous inputs: `Rigol_analysis.zip`, containing ordinary DM3068 01.01.00.01.11.00.00 and DM3068U 01.01.00.04.24.29.00. Original firmware is not redistributed in this documentation archive. Retain these source archives privately.

The extraction tool `tools/inspect_firmware.py` uses Python's standard library. Run with the paths to the four extracted LDR files and the GEL file, e.g. `python tools/inspect_firmware.py --output evidence/firmware_v3 <paths-to-LDR-and-GEL-files>`. Add `--extract` to save the decoded application LDR streams locally. The input archives must first be extracted, including the nested DM3068Update.zip. The tool does not execute the firmware or communicate with hardware. It checks the header, bounded decompression output, allowed observed flag values and final block. The code is an analysis tool for the observed formats, not a general Blackfin loader or firmware packer.

Evidence: `evidence/firmware_v3/firmware_manifest.json` contains hashes, byte counts, decoded hashes and offsets. Per-image CSVs contain block tables, mapped token addresses, and candidate pointer references; DM800 files contain tar/APK inventories and selected ELF symbols. `input_archive_hashes.json` identifies the input ZIP files. All numeric offsets in the CSV block tables are decimal; token addresses are hexadecimal. For compressed images, application CSV offsets are in the decoded stream, not in the original file. The direct DM3058 offsets are original file offsets.

## 2. Firmware versions and release documentation

| Model | Version | Source | Notes |
|---|---|---|---|
| DM3068 | 01.01.00.01.10.00.00 | New DM3068 update package | Release notes 2016-03-09; modifies READ? formatting, overrange, USB and temperature measurement; adds beeper and *IDN? response configuration |
| DM3068 | 01.01.00.01.11.00.00 | Original calibration bundle | No separate release notes in supplied package |
| DM3068U | 01.01.00.04.24.29.00 | Original calibration bundle | Special calibration firmware according to bundle README; not interchangeable without vendor procedure |
| DM3058(E) | 01.01.00.02.03.01.00 | New DM3058 update package | Above SNIPE OLD/NEW boundary. Vendor explicitly requires capacitance recalibration if capacitance is used after updating |
| DM858(E) | 00.01.00.00.22 | New DM800 package | Release notes 2025-01-13; decimal separator, ACV display, network behavior on reset |

DM3058 release notes TXT dates the revision 2016-03-25, while the update procedure PDF gives 09/12/2016 (as printed, date convention not assumed). These are source dates, not a reconciled release timeline. DM3068 notes also identify earlier 2015-06-03 NPLC 0.006 and LAN fixes, 2013-09-18 trigger/LAN configuration fixes and 2012-10-30 sensor/capacitance changes. DM800 upgrade instructions explicitly disallow downgrading. Do not flash solely for research; preserve the installed version and existing calibration.

## 3. DM3 container and Blackfin boot records

All four LDRs have a 49-byte wrapper and a 2 MiB payload (total 2,097,201 bytes). The ASCII magic occupies 28 bytes; the dotted version follows and ends at byte 47, then NUL at byte 48. At file offset 0x31 the first 10-byte record decodes as little-endian address 0xff800060, count 4, flags 0x0010. Its four stored bytes are c0 00 00 00. The next record has address 0xffa08000, count 0xaa and flags zero. The observed structure matches Analog Devices Blackfin BF53x boot format. Exact processor SKU remains unverified: address and reset-vector evidence alone do not uniquely identify a physical part.

External reference: Analog Devices EE-240 rev. 4, pages 3–4, https://www.analog.com/media/en/technical-documentation/application-notes/ee-240_rev4.pdf . The format has address (uint32 LE), count (uint32 LE) and flags (uint16 LE). Observed flag values: 0 ordinary stored block; 1 zero-fill (no stored bytes); 8 initialization; 0x10 ignored payload; 0x8000 final. The parser does not mistake zero-filled address ranges for stored data. The INIT records may overlap later application code, so a reconstructed final image is not a record of all code executed during boot. A proper disassembly project should import regions at their load addresses and retain a separate copy of initialization code.

### DM3068 file layout

| File offset | Interpretation |
|---|---|
| 0x000000–0x000030 | Rigol wrapper |
| 0x000031–0x01c1b2 | 65-record Blackfin bootstrap; identical SHA-256 for all three variants |
| 0x01c1b3–0x050030 | FF padding |
| 0x050031 | compressed application, custom LZMA header |
| 0x103156 / 0x102cfe / 0x0d1e86 | exclusive end of compressed region (01.10 / 01.11 / U respectively) |
| 0x198031 | menu/resource region; not entirely identical across variants |
| 0x1a0031 and 0x1b0031 | additional text/help regions |
| 0x1cb035 | candidate FPGA configuration stream, sync AA 99 55 66 |
| 0x1e00ed–0x200030 | FF padding |

The candidate bitstream starts with a Xilinx-like synchronization word in all three DM3068 images. The candidate region through 0x1e00ed has different hashes between versions. This is a signature-based identification, not validation of FPGA model, configuration packets or complete bitstream. The non-compressed bootstrap hash is `558c3c013dcb329f95c5de8dfbcb1b3bc3e2dbe1927dcf0cc5ea2f1135980d23`. The bootstrap has 65 records in all three images and ends at 0x1c1b3. The first 2 MiB wrapper is an update image, not a proven complete dump of physical nonvolatile memory; do not assume calibration is included.

## 4. DM3068 compressed application format

At 0x50031: five LZMA properties bytes `5d 00 00 80 00`; decoded size uint32 LE at +5; stored compressed size uint32 LE at +9; raw LZMA1 payload at +13. This is not a standard LZMA-alone header: its size fields are two 32-bit integers rather than an eight-byte decoded size. Properties decode to lc=3, lp=0, pb=2, dictionary size 8 MiB. Use Python FORMAT_RAW and cap output at the declared decoded size. No end-of-stream marker was observed by this bounded decoder; the declared length and complete final Blackfin block provide independent consistency checks. Without the cap, 01.11 yields an extra trailing zero beyond its declared length; it is excluded.

| Version | Compressed bytes | Decoded bytes | Parsed records | Exclusive decoded end |
|---|---:|---:|---:|---|
| 01.01.00.01.10.00.00 | 733464 | 1837254 | 2681 | 0x1c08c6 |
| 01.01.00.01.11.00.00 | 732352 | 1846644 | 2679 | 0x1c2d74 |
| 01.01.00.04.24.29.00 | 532040 | 1460862 | 2596 | 0x164a7e |

All three decoded streams start with Blackfin boot records and end exactly at a valid FINAL record. This proves the application is compressed, not encrypted by a mechanism that prevents analysis. It does not prove authenticity, firmware update checksum rules or flashability of a modified image. See the manifest for full SHA-256 values. The older firmware scan did not find CALI because the main application was compressed; that limitation is now resolved.

## 5. SCPI command dictionary and pointer candidates

The decoded DM3068 01.11 image includes two separate groups of NUL-terminated SCPI-like tokens. Their address mapping is derived from the containing LDR block's destination address plus the offset within its stored payload. They are not executable code addresses. Some tokens are shared by several branches. Identical names in different trees must not be interpreted as identical handlers.

| Token | Decoded offset | Load address |
|---|---|---|
| CALIbration (group A) | 0x1aab2a | 0x00a829fc |
| STEP (A) | 0x1aab3e | 0x00a82a10 |
| STATus? (A) | 0x1aab46 | 0x00a82a18 |
| CALIbration (group B) | 0x1aea54 | 0x00a88a78 |
| STEP (B) | 0x1aea68 | 0x00a88a8c |
| STATus? (B) | 0x1aea70 | 0x00a88a94 |
| ZERO (B) | 0x1aea78 | 0x00a88a9c |
| GAIN (B) | 0x1aea80 | 0x00a88aa4 |
| DATA (B) | 0x1aea88 | 0x00a88aac |
| LINEar (B) | 0x1aea90 | 0x00a88ab4 |
| DATA? (near group B) | 0x1aeac8 | 0x00a88aec |
| BOARdtest | 0x1aead0 | 0x00a88af4 |
| MEMory | 0x1aeae4 | 0x00a88b08 |
| FLASh? | 0x1aeaf0 | 0x00a88b14 |
| SDRAM? | 0x1aeb00 | 0x00a88b24 |
| FRAM? | 0x1aeb08 | 0x00a88b2c |

The first group is also present in DM3068U and both groups in ordinary 01.10. Group B is not found in DM3068U by the same exact-token search. The host application independently establishes `:CALibration:STEP` and `:CALibration:STATus?` for SWALLOW. The new evidence supports those names in firmware. It does not determine argument parsing, step dispatch, write protection or response data. In particular, `DATA?` must NOT be presumed to mean `CALI:DATA?` or a coefficient dump; its hierarchy and handler are unresolved. `FRAM?` and other memory-test tokens are not proof of where calibration is stored, or safe to send. A question mark alone does not guarantee a read-only side effect.

Little-endian 32-bit occurrences of token addresses form plausible 16-byte dictionary records. Example for 01.11: group B STEP has candidate pointer locations 0x00a89bd0 and 0x00a89bd4; STATus? has 0x00a89be0. Group A STEP has 0x00a849dc and 0x00a849e0. The first two words appear to be long/short name pointers, followed by eight bytes of indices/flags, but the exact fields and dispatch function have not yet been decoded. The repeated pointers are not handler addresses. The CSV lists all candidate matches, not proven cross-references or a complete command table.

Next firmware task: load Blackfin code and mapped memory at the actual addresses, identify code referencing the dictionary, derive the record layout and follow dispatch to the STEP routine. Use 01.11 as primary, 01.10 as an independent comparison. Start with the documented STEP and STATus? behavior and then look for coefficient serialization and storage calls; do not start with undocumented board-test commands. No Blackfin instruction-level disassembly was completed in this revision.

## 6. DM3058 SNIPE comparison

DM3058 01.01.00.02.03.01.00 is a direct Blackfin stream starting at 0x31, with 2481 records and final exclusive end 0x1a0123. Its application is not wrapped in the same compressed region as the DM3068 files. It includes literal `:CALIBRATION:STEP %d` at file offset 0x18bb49 / load address 0x00a77cd8, along with CALIbration and other tokens. The word SNIPE occurs in the image, including embedded Java GUI class names; this is corroborative of the PC program's naming, not a hardware specification. The common format is not evidence for interchangeable firmware or calibration steps. The firmware is on the NEW side of the host's OLD/NEW selection threshold; obtain an earlier DM3058 image below or equal to 01.01.00.02.01.02 if available. The vendor specifically warns that the upgrade changes capacitance calibration. This is a concrete example of firmware/calibration coupling.

## 7. DM800 / DAMSELFISH architecture

The uploaded `DM800(ARM)Update.GEL` is gzip-compressed tar, 58,507,679 bytes, with 13 regular files (no need to run any package code). The tar contains an Android APK `app/BlueDamsel.apk` (74,387,055 bytes), native server `tools/blueDamsel` (40,539,224 bytes), update/start scripts and several utility programs. `blueDamsel` is ELF32 little-endian ARM EABI5, PIE, Android API 24, built with NDK r23b, has debug information and is not stripped. Its ELF symbols retain calibration-related methods and source file names. The script `shell/start_rigol_app.sh` explicitly labels `/rigol/data/` as the calibration-data directory in a comment and includes the driver setup. This does not identify individual calibration file names or their format. `shell/do_update.sh` confirms gzip/tar extraction. The APK contains three DEX files and native libraries for several ABIs; these libraries do not by themselves identify the installed CPU. A public teardown reports an Allwinner A40i-H Cortex-A7 module (https://www.voltlog.com/category/teardown/); actual board revision is not verified for the supplied firmware.

Important ELF symbols (addresses include the Thumb bit where present; clear bit 0 to obtain aligned instruction addresses for Thumb disassembly):

| Symbol | ELF symbol value | Size bytes |
|---|---|---:|
| CDataManage::cbCaliDataGet | 0x000ec2fd | 240 |
| CDataManage::cbCaliDataSet | 0x000ec235 | 200 |
| CDataManage::cbCaliDataSave | 0x000ec415 | 436 |
| CDataManage::cbCaliStateGet | 0x000ec3ed | 40 |
| CDataManage::DM_LoadCaliData | 0x000eba41 | 672 |
| CDataManage::cbCaliDataDelete | 0x000ec5c9 | 608 |
| CDataManage::cbCaliAccSet | 0x000ec829 | 276 |
| CDataManage::cbCaliAccSave | 0x000ec93d | 400 |

The C++ signatures contain protobuf Map parameters. `DM_LoadCaliData` uses a vector of `structCaliPoint`. `CCalibration.cpp` appears in source/debug metadata. These findings establish an attractive route to further analysis of the native calibration-data API, not a demonstrated method of external access. The APK/server protocol, file storage schema and interface permissions still need investigation. No system access, filesystem modification or hardware network test has been attempted. Keep this separate from the Blackfin DM3068 research.

## 8. Open items and additional source requests

- DM3068: identify exact processor, ADC, reference, FPGA and FRAM/flash markings using service documentation or board photos; find command parser/handler and coefficient storage, backup and restore. Verify reference-vector units in firmware, including the double FRES conversion identified in V2.
- Find ordinary DM3068 versions earlier than 01.10 or newer than 01.11, if available. Existing pair suffices for a first static comparison. Seek normal DM3068U firmware distinct from the special calibration variant.
- DM3058: seek pre-threshold firmware. Do not flash existing instruments just to obtain a comparison.
- DM858: native server has debug symbols, so later analysis can focus on `cbCaliDataGet` and the storage routines. A full Android system image or service documentation would help but is not necessary for the current DM3068 priority.
- No coefficient export command is verified. No procedure in this archive should be executed on live hardware without independent validation. The next milestone is the firmware-level STEP/status dispatch and calibration-data readback, followed by hardware verification and only then adjustment.
