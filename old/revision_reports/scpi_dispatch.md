# DM3068 firmware SCPI dictionary and dispatch — revision 4

This is an offline structural analysis of the supplied firmware, dated 2026-12-18. It extends the previous firmware chapter; it does not replace the SWALLOW calibration protocol in the technical reference. No instrument was connected, no firmware executed, no calibration changed. A complete Blackfin disassembly and verified coefficient backup remain open.

## 1. Reproduction

Run from the project directory using Python 3 (standard library only). Supply the original extracted LDR files, not the outer ZIP containers. Keep the originals privately. The SHA-256 in the previous firmware manifest and the new dispatch manifest identify the input files precisely.

```sh
python tools/extract_scpi_tree.py --output evidence/dispatch_v4 path/to/DM3068_System.ldr path/to/other/DM3068_System.ldr
python tools/trace_calibration_calls.py --output evidence/dispatch_v4 path/to/DM3068_System.ldr path/to/other/DM3068_System.ldr
```

Add `--memory` to the first command to export the reconstructed sparse memory regions as binary files. They are not part of this distribution. Run with all four extracted DM3 LDRs (two ordinary DM3068, DM3068U and DM3058) to reproduce the supplied inventories; the trace tool can be run on the three accepted images. Each firmware version gets its own subdirectory. `memory_map.csv` contains base addresses, exclusive ends, lengths and hashes. `scpi_tree.csv` lists nodes in original order, full long and short paths, child and sibling links, flags, candidate dispatch index and candidate wrapper addresses. `dispatch_manifest.json` records table lengths and possible handler vectors. `calibration_call_candidates.csv` contains candidate direct call sites and targets, and `cross_tree_comparison.csv` compares independently recovered dictionaries.

## 2. Reconstructing application memory

The LDR application records are loaded in stream order at their declared addresses. Zero-fill blocks are represented by zeros; ignored blocks are skipped; later blocks overwrite earlier bytes. Adjacent or overlapping regions are merged, but gaps remain unmapped. This is a reconstruction of the application load image, not a dump of the runtime instrument. Initializer execution, peripheral accesses, runtime relocations and persistent calibration memory are not modeled. The optional binary regions must be loaded at their listed address, never concatenated or treated as a flat file at zero. Retain the original boot stream separately.

The ordinary 01.11 image gives the following ten mapped ranges (end exclusive):

| Start | End | Bytes |
|---|---|---:|
| 0x00000004 | 0x00110628 | 1,115,684 |
| 0x00180000 | 0x00300000 | 1,572,864 |
| 0x00a00000 | 0x00a94e52 | 609,874 |
| 0x00a94e54 | 0x00b509a0 | 768,844 |
| 0xff804000 | 0xff8040ac | 172 |
| 0xff804110 | 0xff8053d0 | 4,800 |
| 0xff904830 | 0xff907a84 | 12,884 |
| 0xffa08000 | 0xffa080e6 | 230 |
| 0xffa080e8 | 0xffa0ffe4 | 32,508 |
| 0xffa10000 | 0xffa10b32 | 2,866 |

Total 4,120,726 mapped bytes, including zero-filled data. No executable/data permission classification is asserted by the loader records.

## 3. Dictionary structure

A table is detected using a `*CLS` name pair and its observed first record, then parsed as `<IIHHHH` (little endian). Candidate names must resolve to printable, NUL-terminated ASCII, all child and sibling links must be in bounds or 0xffff, the traversal must be acyclic, and every record must be reachable exactly once. Traversal starts at index 0; child extends the current path and next links to a sibling. The full path is a colon-delimited reconstruction; common commands starting with `*` should normally be sent without the synthetic leading colon. Duplicate prefix nodes are retained, not merged.

| Offset | Width | Inferred field |
|---|---:|---|
| 0 | 4 | Long name pointer |
| 4 | 4 | Short name pointer |
| 8 | 2 | First child index |
| 10 | 2 | Next sibling index |
| 12 | 2 | Dispatch vector index |
| 14 | 2 | Flags |

Flag 0x0100 consistently identifies terminal/executable dictionary entries in accepted tables. Other observed bits include 0x0001 and 0x0010; their meaning is unresolved. Parent nodes also carry an index, often copied from the first child; that is not proof that a bare parent command executes. The extraction script deliberately rejects unknown flag bits, cyclic/out-of-bounds links and unreachable nodes. This is an observed-format parser, not a complete SCPI grammar validator. Optional/default headers, argument types, authorization, transport gating and actual behavior still require parser analysis or hardware confirmation.

## 4. Three dictionaries per ordinary instrument

Names A, C, B below are local research labels (ordered by their memory location). They are not confirmed firmware names or assignments to RIGOL/AGILENT/FLUKE command sets. The mode selection routine has not been located.

| Version | Table | Dictionary base | Nodes | Terminal nodes | Vector base | Entries |
|---|---|---|---:|---:|---|---:|
| DM3068 01.10 | A | 0xa827c0 | 553 | 417 | 0xa84ad0 | 417 |
| DM3068 01.10 | C | 0xa854e8 | 101 | 97 | 0xa877f8 | 97 |
| DM3068 01.10 | B | 0xa88918 | 318 | 249 | 0xa8ac28 | 249 |
| DM3068 01.11 | A | 0xa82aac | 556 | 419 | 0xa84d6c | 419 |
| DM3068 01.11 | C | 0xa85778 | 101 | 97 | 0xa87a38 | 97 |
| DM3068 01.11 | B | 0xa88b50 | 318 | 249 | 0xa8ae10 | 249 |
| DM3058 02.03.01 | first | 0xa786f8 | 406 | 308 | 0xa7b918 | 308 |
| DM3058 02.03.01 | second | 0xa7c70c | 116 | 107 | 0xa7f92c | 107 |
| DM3058 02.03.01 | third | 0xa80e14 | 325 | 252 | 0xa84034 | 252 |

The candidate vector is an aligned run of 32-bit pointers to mapped, even code addresses with initial halfword 0xe800 (Blackfin LINK). For each accepted table, exactly one observed run has length equal to maximum dispatch index + 1. In 01.11, vector A begins immediately after its dictionary. Common IEEE commands also select identical wrapper addresses across the dictionaries. Across DM3068 A and B, all 24 common terminal paths starting with `:CALIbration:` select identical candidate wrapper addresses in both versions. These independent constraints make the dictionary-to-vector mapping high confidence. The instruction-level indirect dispatch has not yet been traced, so the vector association remains a structural inference, not execution evidence.

DM3068U (special 04.24.29.00): a candidate begins at 0x002fd61c with 561 recognizable records; all can be traversed, but two links point to indices 561 and 562 outside those records. The following bytes at 0x002ff92c instead form a 423-entry candidate function pointer run. The strict tool rejects the tree rather than inventing the missing records. This is a format/interpretation anomaly, not proof of a defect in the actual firmware. Do not assign the ordinary addresses or commands to DM3068U. It is not included in the validated tree CSVs.

## 5. Calibration entry points and resolved hierarchy

| Full SCPI path | DM3068 01.10 wrapper | DM3068 01.11 wrapper |
|---|---|---|
| :CALIbration:STEP | 0x000b959c | 0x000baf0a |
| :CALIbration:STATus? | 0x000b9624 | 0x000baf92 |
| :CALIbration:DATA:STEP | 0x000ba0d4 | 0x000bba42 |
| :CALIbration:DATA:LINEar:STEP | 0x000ba10e | 0x000bba7c |
| :DISPlay:DATA? (table B) | 0x000ba460 | 0x000bbdce |

Additional 01.11 paths and candidate wrappers:

| Path | Address |
|---|---|
| :CALIbration:VOLTage:DC:ZERO | 0x000bafe6 |
| :CALIbration:VOLTage:DC:GAIN | 0x000bb082 |
| :CALIbration:DATA:RESet | 0x000bbab6 |
| :CALIbration:DATA:RESet:ZERO | 0x000bbb52 |
| :CALIbration:DATA:RESet:GAIN | 0x000bbbee |
| :SYSTem:CALibration:SETInformation? (B) | 0x000b8c66 |
| :BOARdtest:MEMory:FLASh? (B) | 0x000bbe22 |
| :BOARdtest:MEMory:SDRAM? (B) | 0x000bbe76 |
| :BOARdtest:MEMory:FRAM? (B) | 0x000bbeca |

**Correction to revision 3:** the `DATA?` token at 0x00a88aec is in `:DISPlay:DATA?`, not a calibration-data query. The calibration DATA subtree contains STEP, LINEar:STEP and RESet variants, not a DATA? leaf. `:BOARdtest:MEMory:FRAM?` is a board-test path; it must not be treated as a read-only calibration dump. A question mark does not guarantee the absence of side effects. `SETInformation?` may concern metadata, not coefficients. No coefficient backup has been found. No undocumented command should be run solely on the basis of its name.

The full CSV is a **static dictionary inventory**, not a tested command manual. In particular, arguments, permitted modes, response lengths and effect on persistent data are unknown for these additional commands. Retain the host-derived SWALLOW numbered steps separately from the dictionary node and dispatch indices: they are three unrelated numbering systems.

## 6. First direct-call candidates

A restricted instruction-pattern scanner now examines each candidate calibration wrapper between its entry and the next greater entry in the same candidate vector (maximum 4096 bytes). It tests the Blackfin CALLa encoding on each even address: first halfword 0xe3xx for CALL; low eight bits and second halfword form a signed 24-bit displacement, scaled by 2 and added to the call instruction address. Both versions show the same call order and relative offsets within the four wrappers below. Each listed target begins with a LINK pattern. Full instruction boundaries, basic blocks, indirect calls, arguments and function extents are not decoded, so these remain high-confidence candidates, not a complete call graph.

| Command wrapper | 01.10 candidate targets (in order) | 01.11 candidate targets (in order) |
|---|---|---|
| STEP | 0x7e90, 0x8d276, 0xda0a | 0x8348, 0x8e604, 0xdf66 |
| STATus? | 0x77fe, 0x8d28c, 0xda0a | 0x7cb6, 0x8e61a, 0xdf66 |
| DATA:STEP | 0x8d552, 0xda0a | 0x8e8e0, 0xdf66 |
| DATA:LINEar:STEP | 0x8d568, 0xda0a | 0x8e8f6, 0xdf66 |

For 01.11, the STEP wrapper candidate calls are at 0xbaf34, 0xbaf6a, 0xbaf82. The status wrapper call sites are 0xbafaa, 0xbafbe, 0xbafd6. The common routine 0xdf66 may be shared response or error handling, but its role is not established. The 0x8e604 and 0x8e61a targets are particularly good next analysis points; these short adjacent functions might be additional wrappers. Do not label them as the actual step dispatcher before following their internal control flow.

References for instruction encoding (independent of Rigol): Linux Blackfin hardware-trace decoder `CALLa_opcode`, https://gbmc.googlesource.com/linux/+/refs/heads/dev-4.7/arch/blackfin/kernel/trace.c ; GNU simulator `decode_CALLa_0`, https://sources.debian.org/src/gdb/10.1-2/sim/bfin/bfin-sim.c ; GNU disassembler https://sources.debian.org/src/gdb/13.1-3/opcodes/bfin-dis.c . The scanner is original Python, not a full port of those decoders.

## 7. Next disassembly session

The available local objdump supports x86 only; no Blackfin instruction-level disassembler was installed for this analysis. For a full project, install a Blackfin-capable GNU toolchain (`bfin-elf-objdump` or equivalent) or a third-party Ghidra language module such as https://github.com/sualk/ghidra-blackfin ; check compatibility and accuracy independently. Export memory regions with `--memory`, load them at their CSV addresses, select little-endian classic Blackfin and use the CSV wrapper addresses as labels. For GNU objdump with binary input, use an appropriate Blackfin machine selector and `--adjust-vma` equal to the region base, then restrict disassembly to the candidate functions. Do not assume all bytes in the region are code. Full Ghidra import and disassembly have not been tested here.

Priority: follow STEP wrapper -> 0x8e604 -> internal dispatcher -> numbered SWALLOW step handling and persistent storage. Cross-check 01.10 to avoid hardcoding relocation-dependent addresses. Identify integer parsing, vector count and units, especially the FRES issue in revision 2. Trace status separately. Locate storage routines via actual control flow and distinguish factory/user working RAM/nonvolatile data. Determine any safe export/restore operation before adjustment. Hardware testing is still necessary to establish which commands work on LAN/GPIB/USB and verify that any queries do not change data. Do not run the board memory tests merely to explore them.
