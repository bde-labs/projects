# run-band-check

Check saved agent-task runs offline. This tool reads logs; it never runs agents.
From this directory, run:

```sh
python3 -B -m run_band_check [--min-runs N] samples/clean.jsonl
```

The samples are synthetic only. The tool uses pass/fail only. The Trust Layer paper's partial-score `crossed` rule was not read and is not implemented. The default of 5 runs follows that paper and is a choice, not a standard.

Configurations are compared across valid runs only, using top-level keys and canonical JSON values. For example, `600` and `600.0` differ. There are no statistics or confidence intervals. A thin or varied result says nothing about whether a pass was earned.

Exit 0 means all tasks are stable-pass or stable-fail; stable-fail does not set exit 1. Exit 1 means at least one task is varied, insufficient-runs, or mixed-config. Exit 2 means an input or command-line error.
