# Agent file scan

This is a rule-based, offline pre-open check for files that coding agents may read. It is not proof of safety and cannot catch every hidden instruction. Open untrusted repositories in a sandbox with no credentials and auto-run off.

From this directory, run:

```sh
python3 -B -m agent_file_scan.cli /path/to/repository
```

The command reports selected instruction files and MCP configuration risks. Exit codes are 0 for no findings, 1 for findings, and 2 for errors. Run the tests and clean sample with `bash check`.
