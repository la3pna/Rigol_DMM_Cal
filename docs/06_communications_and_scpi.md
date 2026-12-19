# 06 — Communications, SCPI and services

The project prioritizes LAN and native GPIB. The current analysis is offline, no instrument transport verified. SCPI tables exist in several compatibility variants. Ordinary 01.11 has 975 nodes / 765 executable entries / 664 distinct long paths by V7 counting. V12 recovered the U table despite malformed sibling links. Executable entries and paths do not guarantee operative behavior; command stubs and shared targets exist.

- SCPI dictionary entries are 16 bytes (long/short name pointers, child/sibling, dispatch index and flags). V4 maps function targets; V5 traces calibration step dispatch. V12 links wrapper/services and documents standard measurement and trigger functions.
- Ethernet: DM9000 family ID check; lwIP, DHCP, AutoIP, ARP, IPv4, TCP/UDP, sockets and mDNS evidence. Service ports and exact output framing not fully verified.
- GPIB: candidate 7210-compatible register layout at `0x20380000+2*n`, 8-bit access; helper read/write 0x1AA9C/0x1AAC8. Exact controller chip not verified. USB/RS232 paths not fully traced.
- Diagnostic output helper 0xDABA in 01.11 has per-channel state and buffer-like structures; output to each transport and acknowledgements remain open. Do not equate SCPI syntax acceptance with verified results.

Detailed reports: [V4 SCPI dispatch](../old/revision_reports/scpi_dispatch.md), [V7 inventory and output](../old/revision_reports/output_defaults_and_scpi_inventory.md), [V12 sections 3, 7, 9](../old/revision_reports/DM3068_firmware_subsystems_v12.md), [V13 GPIB and stubs](../old/revision_reports/DM3068_math_acquisition_v13.md).

Evidence: `evidence/dispatch_v4`, `calibration_v7/scpi_inventory.csv`, `firmware_v12`, `firmware_v13`.
