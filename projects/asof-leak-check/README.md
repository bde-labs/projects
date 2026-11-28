# As-of leak check

This offline data hygiene tool flags feature values used before publication and related data problems. It provides no trading signal, performance claim, or investment advice. Samples are synthetic only. A clean result does not prove a backtest is free of leakage.

From this project directory, run:

```sh
python3 -B -m asof_leak_check samples/clean/vintages.csv samples/clean/features.csv
```

A date-only availability (for example SEC `filed`) needs an end-of-day rule chosen by the user and converted to a full timestamp first. A date-only `period_end` means 00:00:00 UTC of that day. Whether a same-instant match is leakage depends on the pipeline; use `--allow-same-instant` to allow it.

Exit codes: 0 means no findings, 1 means findings, and 2 means an input or command error.
