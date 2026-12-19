# 01 — Hardware architecture, firmware and boot

Current technical reference, V17 (2026-12-19). All addresses unless stated refer to ordinary DM3068 firmware 01.01.00.01.11.00.00. Static offline analysis only. A decoded instruction or literal is not proof of runtime reachability. The original revision reports are retained under [old/revision_reports](../old/revision_reports/).

## Platform and memory

- Analog Devices Blackfin executable, exact chip variant not established. Firmware application contains VDK-like and lwIP references. FPGA configuration IDCODE `0x01C10093` identifies Spartan-3E XC3S100E. Ordinary 01.10 and 01.11 FPGA configuration payloads match; U differs.
- 2 MiB flash payload with a 49-byte external update header. Boot at offset 0, compressed application at 0x50000 (LZMA header at file 0x50031), resources near 0x198000, FPGA sync at file 0x1CB035, metadata at 0x1E0000, calibration at 0x1F0000. NOR is mapped at 0x20000000. File offsets and runtime addresses are distinct. Flash sector geometry and update checksum remain unverified.
- Application loader records reconstruct main code 0x00000004–0x00110628 (exclusive), initialized data/working RAM 0x00180000–0x00300000, tables/strings 0x00A00000–0x00A94E52, zero-initialized areas, L1 data and code near 0xFF800000/0xFF900000/0xFFA00000. This is not a complete runtime RAM dump.
- Ethernet ID checks match DM9000; external bus 0x20380000 is consistent with a 7210-type GPIB interface. See [communications](06_communications_and_scpi.md).

## Boot and analysis scope

GNU Binutils 2.44 was built with `bfin-elf`; V11 linear application listings and V12 expanded boot listings cover four application variants and three boot variants. V12 verified 82,747 direct application call sites and resolved 4,977 immediate-register call sites; 1,114 register calls remain unresolved by that strict method. LINK-bounded function discovery and linear disassembly do not imply full decompilation. Boot and app are distinct address spaces at different stages. Firmware updates, resource packing, boot copy/decompression and board configuration are documented in the historical reports below.

## Evidence and deeper detail

- [Firmware format and original inventory (V3)](../old/revision_reports/firmware_analysis.md)
- [Whole firmware inventory and ELF exporter (V10)](../old/revision_reports/whole_firmware_inventory.md)
- [Disassembly methodology (V11)](../old/revision_reports/blackfin_disassembly_and_calibration_v11.md)
- [V12 subsystem analysis, sections 1–3, 9–12](../old/revision_reports/DM3068_firmware_subsystems_v12.md)
- [FPGA, diagnostics and hardware (V8)](../old/revision_reports/diagnostics_memory_and_hardware.md)
- Evidence: `evidence/firmware_v3`, `firmware_v8`, `firmware_v10`, `firmware_v11`, `firmware_v12`. See [reproduction](07_reproduction_and_status.md) for packed CSVs.
