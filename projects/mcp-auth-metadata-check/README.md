# MCP authorization metadata check

This offline tool checks saved OAuth discovery documents for four identity problems. Run it from this project directory:

```sh
python3 -B -m mcp_auth_metadata_check samples/clean.json
python3 -B -m mcp_auth_metadata_check - < samples/clean.json
bash check
```

It checks saved documents, not a live sign-in. It does not fetch anything, follow redirects, validate tokens, or check DNS. A clean result does not mean a server is trustworthy. Comparisons are exact. `fetched_from` is accepted but not used. Duplicate JSON keys keep the last value.

The RFC 9728, RFC 8414, RFC 9207 and MCP specification citations and SDK advisory IDs GHSA-qx49-fqc8-xw99, GHSA-6qxp-vccf-f47h, GHSA-33f5-2c5q-wgwj, GHSA-c9xm-49cp-xcr9, and GHSA-5p52-q7pq-9fq2 come from the factory research notes and were not re-fetched.

Output lists findings in check order. Exit status is 0 for no findings, 1 for findings, and 2 for an input error. Input is limited to 1 MiB.
