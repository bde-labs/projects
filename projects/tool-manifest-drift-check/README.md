# Tool manifest drift check

Compare offline MCP tools/list JSON snapshots from this directory:

```sh
python3 -B -m tool_manifest_drift_check [--strict] PINNED CURRENT
```

The samples are synthetic only. Canonical JSON (sorted keys, no spaces) is this tool's own choice; the MCP spec defines none. The four hint defaults are the MCP 2026-07-28 defaults. This detects metadata changes only, not changed server behavior behind an unchanged definition. It does not scan description text for injection; `agent-file-scan` does that. The study's scanner `mcpvenom` and the third-party pinning tool `mcp-scan` were not opened or compared.

Exit codes: 0 for no findings (warnings are allowed), 1 for findings, and 2 for input or command-line errors. The tool reads files only and never connects to a server.
