# DM3068 whole-firmware inventory and analysis export (V10)

2026-12-18. Static offline analysis. No instrument was connected or adjusted. V10 continues the corrected SWALLOW mapping in V2 and the later storage/readback work. It is **not** a full disassembly or a verified service manual.

## Scope and reproduction

Inputs: two normal DM3068 firmware images (01.01.00.01.10.00.00 and 01.01.00.01.11.00.00), special DM3068U 01.01.00.04.24.29.00 and DM3058 01.01.00.02.03.01.00. The earlier DM800/DM858 ARM research is retained but is not part of the new Blackfin scan. Hashes are recorded in `evidence/firmware_v10/summary.json`.

Run the Python standard-library tools from the repository root. Replace the input names with your extracted files (these are not included in this package):

```powershell
python tools/inventory_firmware_v10.py "C:/firmware/DM3068_0111.ldr" --output evidence/my_scan --local-images C:/rigol_local
python tools/map_flash_and_libraries_v10.py "C:/firmware/DM3068_0111.ldr" --output evidence/my_scan
```

Multiple `.ldr` paths can be passed. The optional `--local-images` creates local analysis-only ELF files that contain vendor code; keep them privately. Without the flag, only derived CSV/JSON evidence is produced. Boot and application are exported separately for compressed DM3068 firmware. DM3058 uses its direct LDR stream. V9's `analyze_step940_v9.py` was rerun on the two ordinary builds and all generated evidence files matched the prior files exactly.

## ELF and full disassembly handoff

The new exporter writes little-endian ELF32, e_machine 106 (EM_BLACKFIN), with one section per reconstructed contiguous memory region. Its section bytes and virtual addresses are verified by reading the output back and comparing them to the reconstructed image. GNU readelf 2.44 recognizes the machine as Analog Devices Blackfin. All seven stage images were generated and round-trip verified. The entry point is deliberately zero/unknown, and there are no program headers. This is a section-based analysis container, not a bootable image or an executable to flash. Code flags are heuristic: low-memory and L1 instruction regions are candidates for disassembly, other regions are data candidates. LDR initialization may execute and change memory, and the export does not emulate it; it represents reconstructed blocks, not a running device.

To perform linear disassembly on Windows, install the Blackfin toolchain from https://www.gnutoolchains.com/bfin-elf/ (verify the actual objdump executable name and version). Example:

```powershell
& 'C:\bfin-elf\bin\bfin-elf-objdump.exe' -i
python tools/inventory_firmware_v10.py "C:/firmware/DM3068_0111.ldr" --output evidence/my_scan --local-images C:/rigol_local --objdump "C:/bfin-elf/bin/bfin-elf-objdump.exe"
```

The last option invokes `objdump -d -z` for each ELF; it will write `application_disassembly.txt` and, where available, `boot_disassembly.txt` in the version-specific output directory. Do not confuse linear disassembly with validated control flow; embedded literal pools may look like instructions. If the particular toolchain does not accept the ELF, use raw binary regions from the existing `extract_scpi_tree.py --memory` tool with `objdump -D -b binary -m bfin --adjust-vma=0xADDRESS`. Use `objdump -i` to verify available target names first. Ghidra Blackfin support: https://github.com/sualk/ghidra-blackfin. Import section addresses, then use candidate SCPI entry addresses from CSV as analysis seeds. Exact plugin compatibility is untested.

Local GNU objdump supports x86 only. Attempts to retrieve GNU Binutils from GNU, GitHub and Debian hosts failed due to name resolution/network access, and a direct download attempt also failed. No external Blackfin objdump or Ghidra was run, and their output is not included. The user can provide disassembly files or a GNU Binutils source archive to enable the next phase.

## Whole-program candidate inventory

| Build | Mapped bytes | Candidate code-region bytes | LINK patterns | Candidate addresses | Direct call patterns | Calls to LINK patterns | SCPI seeds |
|---|---:|---:|---:|---:|---:|---:|---:|
| DM3068 01.10 | 4060018 | 1142264 | 4454 | 4696 | 22361 | 16469 | 674 |
| DM3068 01.11 | 4120726 | 1151288 | 4464 | 4710 | 21045 | 16529 | 674 |
| DM3068U | 3765804 | 1080898 | 4290 | 4528 | 19646 | 15162 | 0 (not validated) |
| DM3058 | 3949550 | 1019530 | 4084 | 4302 | 20083 | 14935 | 588 |

A halfword-aligned scan recognizes the existing 0xe800 LINK signature, direct relative CALL patterns and paired immediate loads. Candidate addresses are the union of LINK sites, mapped direct-call targets and validated-by-structure SCPI vector seeds. A mapped target or matching prologue is not a proof of reachability. The nearest preceding LINK recorded in the call CSV is only a possible owner, not a function boundary. Indirect calls, tail jumps, non-LINK prologues, interrupt entry points, multi-issue instructions and embedded data must be resolved with a real disassembler. The boot image is also exported, but the scan of its heuristic instruction region only finds two LINK sites and one direct call pattern, not a full boot analysis. The special U SCPI tree remains unresolved. Do not quote these counts as actual functions or instructions executed.

## Hardware address inventory

Both ordinary DM3068 applications have **exactly the same histogram** of paired-immediate values in the candidate system MMR and external bus ranges: 132 distinct MMR values (1139 occurrences), 43 distinct external bus values (171 occurrences). In the U build the totals are 1142 and 173 occurrences, in DM3058 759 and 176. This supports common low-level hardware interfaces but not necessarily identical drivers or physical boards.

Examples from ordinary builds: 0xFFC00500 (47 matches, SPI control per BF533 register map); 0xFFC00800 (5, SPORT0 transmit control); 0xFFC00A00, 0xFFC00A04, 0xFFC00A08 (one each, EBIU asynchronous memory configuration per BF537 reference); 0xFFC00014 (345, CHIPID address in BF534 reference). The scan matches literal construction, **not** a proven read or write, and chip ID value is not present as a physical readout. No paired literal falls in the BF536/BF537 internal EMAC region 0xFFC03000–0xFFC031FF; this is only negative evidence from this particular pattern, not a definitive identification of the exact processor or Ethernet controller. Indirect register bases may be missed. Exact processor still unconfirmed.

References: https://docs.rtems.org/doxygen/4.11/bf533_8h.html ; https://nest-open-source.googlesource.com/manifest_repos/u-boot/+/5e15fb1fe70ac2857e056ad5d238ad8e3373fdb5/arch/blackfin/include/asm/mach-bf537/BF534_def.h ; https://git.zx2c4.com/linux-dev/tree/arch/blackfin/mach-bf537/include/mach/defBF537.h ; https://www.manualslib.com/manual/1627019/Analog-Devices-Blackfin-Adsp-Bf537.html?page=277 .

## OS and networking

All four applications contain lwIP source-path strings and names consistent with ADI's VisualDSP++ VDK networking integration. In normal 01.11, paired immediate references point to kADI_TOOLS_IOEThreadType at 0x0004EB64, MDNS_RECV_THREAD at 0x0005A62C, MDNS_MSMAIN_THREAD at 0x0005A66C, MDNS_UDP_THREAD at 0x0005A6A0 and Idle Thread at 0x000EF0A2. The same pattern is seen in ordinary 01.10; the U variant has different evidence. VDK is a strong inference, not a confirmed exact kernel release or scheduler map. The mDNS names support service discovery code, but not a verified live port or advertised service. See ADI's discussion of its lwIP VDK I/O thread: https://ez.analog.com/dsp/software-and-development-tools/visualdsp/f/q-a/70403/vdk-state-history-and-adi_tools_ioe .

## Update image and device metadata

All four 2 MiB payloads were partitioned into 32 logical 64 KiB pages, with non-FF counts, occupied extent and SHA-256. These are **logical image pages, not proven erase sectors**. For ordinary DM3068, assuming the previously identified 0x20000000 mapping, the following observations follow:

| Payload offset | Candidate address | Observation |
|---|---|---|
| 0x050000 | 0x20050000 | LZMA application begins at file offset 0x50031 |
| 0x198000 | 0x20198000 | Chinese menu-like strings |
| 0x19B000 | 0x2019B000 | English menu-like strings |
| 0x19C11C | 0x2019C11C | Measurement labels DCV, DCI, ACV, ACI, 2WR; 20-byte spacing |
| 0x1A05A0 | 0x201A05A0 | English calibration prompts |
| 0x1CB000 | 0x201CB000 | FPGA preamble; sync at +4 |
| 0x1E0000 | 0x201E0000 | Identity/metadata template; 187 non-FF bytes in each DM3068 image |
| 0x1F0000 | 0x201F0000 | Entire page FF; candidate instrument calibration storage identified in V5–V6 |

In all three DM3068 builds the identity-like region has model text at +0x00, serial-like text at +0x10, version at +0x20, NONE markers at +0x35 and +0x45, date/calibration-like string at +0x55, DMCAL at +0x75, vendor at +0x7F and binary values at +0x89. Version and one binary byte differ between the ordinary images; the binary field meaning is unknown. DM3058 has related layout but its first field is non-ASCII and its occupied extent differs. The image template is not the actual instrument identity or calibration certificate. A firmware update may preserve, replace or transform these regions; no claim about real updater write/erase behavior is justified. Backup planning must distinguish these metadata from the 2112-byte coefficient block and avoid assuming firmware files are instrument backups.

The 01.11 application contains paired-immediate references to system update magic at 0x000C1FC8, FPGA update magic at 0x000C233E and Update fail! at 0x000C2462. Their 01.10 equivalents are 0x000C0644, 0x000C09BA, 0x000C0ADE. These are useful seeds for tracing the updater, not decoded checksums or verified validation routines. No repacking, flashing or cross-flashing is proposed.

## Evidence and next completion gates

`function_candidates.csv` and version-specific `*_calls.csv` are the initial whole-program inventory. `address_references.csv` and `address_counts.csv` provide literal sites and counts. `library_strings.csv`, `subsystem_strings.csv`, `subsystem_string_references.csv`, `flash_pages.csv` and `metadata_fields.csv` support the new subsystem observations. `summary.json` has input and local ELF hashes. Earlier V1–V9 files remain intact.

Next: obtain real Blackfin disassembly; validate instruction boundaries and control flow; classify functions by SCPI, update, RTOS/network, flash, measurement, display and FPGA; identify MMIO operations with data-flow analysis; reconstruct ADC-to-result math and calibration data layout; verify backup and restore on hardware. Never probe undocumented address ranges or destructive commands from this static evidence. The separate DM858 study is retained but not advanced in V10. No GitHub changes were made in this phase.
