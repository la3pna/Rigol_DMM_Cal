# SnipeCalVER / DM3068 – static analysis record

Date: 2026-12-17. Scope: archive the preceding investigation and enable reproducibility. Evidence is from the supplied package, its decoded spreadsheets and static .NET/firmware inspection. No hardware testing. Earlier chat findings are preserved with explicit qualifications below.

## Package architecture

The reduced ZIP includes SnipeCalVER.exe, PDB debug symbols, NI VisaNS/NI4882 and Office/COM libraries, configuration, registry file, CHM help, wiring illustrations, parameter.vpf, 16 CAS files, DM3068_Standard_Point.xls and two DM3068_System.ldr firmware files. The supplied README (2026-04-02) describes .NET Framework 2.0, NI drivers, Office/WPS and Access Database Engine. The large original download (~1.3 GB) is mostly drivers. The CAS files themselves are not Access databases.

The official program supports Fluke 5520/5560 and DM3058/DM3068/DM858/DM858E. CAL and VER are separate workflows. The official connection uses USB for the DUT and GPIB for the calibrator; support for undocumented calibration commands over LAN/GPIB is not tested.

## Decoding

The executable contains `DecryptCaseFile`, `DecryptFile`, `EncryptFile`, DES-related metadata, and key `COYOTE85`. Single DES in CBC mode, key and IV ASCII `COYOTE85`, PKCS#7 padding (8-byte blocks). The decoder independently reproduced all 16 CAS files plus parameter.vpf byte-for-byte against the preceding decoded archive. All decoded files have OLE/BIFF8 workbook structure. The standard-point XLS is already unencrypted. See manifest and extraction tool. The decoded archive contains 18 XLS files (16 case files, parameter and standard points).

## Firmware

Both firmware files are 2,097,201 bytes. Earlier header analysis identified ordinary DM3068 version `01.01.00.01.11.00.00` and DM3068U version `01.01.00.04.24.29.00`. The README explicitly instructs DM3068U users to load its special firmware before calibration and restore the standard firmware afterwards; other models may skip this. Strings identified in firmware include Offset Calibration, Gain Calibration, Half-Scale Calibration, Calibration Save, Calibration Comeback and calibration on/off/password functionality. Actual access method to local menus is unknown. Do not interchange firmware images without verifying model and official instructions.

## Workbook selection: critical unresolved discrepancy

English 5520 DM3068 case has sheets CVCSNIPE (2825 populated rows), CVCSWALLOW (2867), documentation, msgbox, and command template. English 5560 case additionally contains CVCDM, CVCOLDDM, CVCGHDM; CVCSNIPE has 2825 populated rows, CVCSWALLOW 2860. Application strings include queries for `CVCSNIPE_OLD` and `CVCSNIPE_NEW`, whereas these exact names are absent from the two inspected English workbooks. Earlier analysis associated DM3068/DM3068U/DM3068A with SNIPE, but this does not establish which sheet or protocol actually executes on any specific revision. Resolve this before using commands. Legacy command paths (416–418) also exist.

The case worksheets contain step index, operation label, target (DMM/FLUKE/SYSTEM), command and comments. SYSTEM commands are interpreter instructions, not instrument SCPI. `VAL_CMD_SEND n;delay` sends a step and checks acknowledgment; `VAL_DMCAL_STATE 0;1000` polls completion, with zero indicating an unlimited loop count in worksheet comments. Delays appear to be milliseconds, despite comments referring to seconds; verify code. `Sleep 60000` means 60 s if milliseconds; one comment says 6 minutes. Do not treat comments as authoritative. FLUKE OUT/OPER/STBY and connection prompts are source actions. A safe independent interpreter must substitute bounded waits, source interlocks and explicit user confirmation where necessary.

## Candidate DC voltage steps

The following table is a static worksheet-derived map, not a runnable sequence. Range and gain steps alone are insufficient: intermediate points, setup, reference vector upload, settling, polling and persistence are required.

| Range | SNIPE zero | SNIPE positive gain | SNIPE negative gain | SWALLOW zero | SWALLOW positive gain | SWALLOW negative gain |
|---|---:|---:|---:|---:|---:|---:|
|200 mV|0|34|367|100|110|120|
|2 V|1|35|368|101|111|121|
|20 V|2|36|369|102|112|122|
|200 V|3|37|370|103|113|123|
|1000 V|4|38|371|104|114|124|

Source: `DM3068_5520_EN.xls`, CVCSNIPE and CVCSWALLOW; derived full step index includes Excel row references for cross-checking. Some operations have additional linearity steps. A prior related DM3058E reverse-engineering project uses similar command syntax, but its numbers must not be transplanted to DM3068.

## Calibration state and persistence (static interpretation)

| Operation | SNIPE candidate | SWALLOW candidate | Legacy candidate |
|---|---|---|---|
|Save|CALI:STEP 487|CALI:STEP 1000|CALI:STEP 416|
|Restore factory|CALI:STEP 488|CALI:STEP 1001|CALI:STEP 417|
|Restore user|CALI:STEP 489|CALI:STEP 1002|CALI:STEP 418|
|Status query|CALI:STATUS?|CALI:STATE?|Unresolved|

Persistence and restore interpretations are from application code/worksheet analysis, not hardware. Other identified application strings: `CALIbration:ACC`, `CALIbration:ACC:SAVe`, `CALI:STEP 990`, `CALI:STEP 40,`. Meaning not established. A candidate step 490 for reading constants was reported for DM3058E only; no DM3068 backup or export has been verified. Do not invoke restore or save to test communication.

## Arbitrary reference values

`DM3068_Standard_Point.xls` has `Test Result` and `IbisMarkPoint` sheets with identical visible reference points; columns Function, Range, Real, Date and FlukeSerial. `Real` is a comma-separated vector. The program has ImportParameter, ImportParameter_auto, DCVCalStep, DCICalStep, FRESCalStep, LINEAR_VAL_SEND, VAL_CMD_SEND, VAL_DMCAL_STATE, FR_CAL, beforeStartRun and ResetAsDefault methods. Earlier static analysis identified a DM3068 branch of beforeStartRun that constructs the following command prefixes:

|Prefix|Previously inferred vector size|
|---|---:|
|CALI:STEP 0,|6|
|CALI:STEP 199,|10|
|CALI:STEP 299,|12|
|CALI:STEP 20,|12|
|CALI:STEP 399,|4|

The strings are present in metadata. Exact parameter ordering, units, firmware gating and the interpretation of individual vectors still need tracing. In particular the standard point DCI section contains only eight nominal values, so do not assume that the 12-element vector is the DCI vector. The `Real` column and vector construction support the hypothesis of user-defined reference values, but accepting arbitrary values on hardware is not yet proven. See derived reference table for every point, including DCV_LINE labelled 10V although its values span ±2.2 V, and FRES_LINE labelled 200ohm with values 0–4.4; these labels/units must not be silently corrected.

## Architecture proposal

A Python application should separate transport (VISA USBTMC/LAN/GPIB, Prologix serial), DUT model/firmware profile, reference source interface, reference DMM, manual source prompts, dry-run command planner, and immutable measurement log. Use CR LF where required by the instrument/transport; do not assume a common terminator for all transports. Maintain source value, actual value, uncertainty, units, range, timestamp, settling time and raw response. Start with read-only identification and low-voltage verification. Preserve as-found readings, verify all reference uncertainties and independent as-left points. Require explicit confirmation before writes, enforce voltage/current limits and source standby on errors. Factory restore is not an established backup strategy.

## Comparison and purchase rationale

DM3068 combines 6½ digits, LAN and native GPIB; this investigation makes independent adjustment plausible. Siglent SDM3065X has documented user reference-value adjustment but requires an adapter for GPIB. DM3058E hacking work is helpful background; model compatibility is not established. The recommendation remains conditional on hardware verification and backup/restore capability.

## Remaining work

- Trace actual worksheet selection, registry/firmware gates and any sheet renaming.
- Decode the exact method calls and reference vector construction using ILSpy or equivalent full IL disassembly; the included metadata inspector is experimental.
- Record protocol on a real DM3068 via official software; determine command mode, acknowledgment, status and error semantics.
- Find non-destructive calibration data export, prove restore strategy, then test low-risk read-only queries.
- Implement offline simulator and dry run before controlled adjustment. Do not infer correctness from successful command acknowledgment alone.
- Compare calibration uncertainty and linearity before and after adjustment, with independently verified sources.

## Preservation

Private archive retains the original reduced package and all previously decoded files, experimental metadata output, worksheet previews and complete cell-value exports (limited custom BIFF8 parser, originals remain authoritative). SHA-256 manifest documents input and decoded files. Proprietary binaries, decoded manufacturer workbooks and full derived exports are not intended for public Git distribution without checking permissions. No rights/license for redistribution have been verified.
