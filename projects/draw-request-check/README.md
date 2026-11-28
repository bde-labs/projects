# Draw request check

Use synthetic data only. This offline tool provides decision support for arithmetic and column rules; it does not inspect work or replace lender or inspector review. The CSV layout is this project's own, not a HUD or lender format.

`pct_complete` is cumulative percent complete, this project's inference from HUD's first-draw examples. `waived` is the user's declaration; the tool cannot see inspector acceptance or lien waivers. Limited draws are counted per contractor and checked only when `--program` is supplied. The form's page-2 certification says "a 110% holdback", while every other line says 10%; this tool uses the 10% figure from the release block and instructions.

From this directory, run:

```
python3 -B -m draw_request_check [--program limited|standard] FILE
```

Use `-` for standard input. Exit 0 means no findings, 1 means findings, and 2 means an input or command error.

References: [HUD Mortgagee Letter 2026-06](https://www.hud.gov/sites/default/files/hudclips/documents/2026-06hsgml.pdf), [HUD Handbook 4000.1 Update 18](https://www.hud.gov/sites/default/files/Housing/documents/40001-hsgh-Update-18.pdf), and [form HUD-9746-A](https://www.hud.gov/sites/dfiles/OCHCO/documents/9746-A.pdf).
