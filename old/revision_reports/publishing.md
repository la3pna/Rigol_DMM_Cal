# Publishing the cumulative research snapshot

The GitHub main branch was read successfully at `41bb99b1e357607542eb4b023512d83a955a0618`. The linked installation lists `la3pna/Rigol_DMM_Cal`, but the tools offered in this session are read-only. The container's `git ls-remote` failed with `Could not resolve host: github.com`. This snapshot has **not** been pushed.

Unzip the publication package. With Git and Python 3 installed, open a terminal in the extracted folder and run:

```
python publish_documentation.py
```

This clones the existing main branch into a new sibling directory, overlays the files from the cumulative snapshot (no remote-only deletions), stages the snapshot paths and creates a local commit. Existing files of the same path are replaced by the cumulative research versions; review the diff before pushing. The script prints the push command. You can also supply `--push` to commit, push (never force) and verify the remote head in one operation, or `--destination` to choose a fresh clone location. Git's own credential manager handles authentication; the script never collects tokens. If Git requires author identity, configure it locally first. The default remote is the existing project repository.

The public snapshot omits `evidence/full_il.txt` (bulk decompilation of manufacturer software), original firmware, manufacturer spreadsheets, full disassembly archives and compiled binaries. The private cumulative documentation archive retains the earlier IL research file. The public snapshot contains all authored Markdown reports, offline tools, tests and remaining derived evidence. Rights to redistribute the original manufacturer material have not been established.
