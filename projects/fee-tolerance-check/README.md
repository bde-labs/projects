# Fee tolerance check

Use synthetic data only. This is decision support for test data only, not legal advice or a compliance determination. The tool does not decide whether shopping was permitted, whether a changed circumstance occurred, or whether an estimate met the best information reasonably available standard; these are inputs. Timing and business-day rules under 12 CFR 1026.19(e)(4) and state rules are out of scope.

Run from this directory:

```sh
python3 -B -m fee_tolerance_check [--explain] [--stated-excess AMOUNT] FILE
```

Use `-` for standard input. Exit 0 means no findings or excess mismatch, 1 means findings or totals were reported, and 2 means invalid input or command arguments. Enter lender_credit amounts as positive credit amounts. The 10 percent excess is rounded up to the cent. A fee paid to government whose kind is neither recording_fee nor transfer_tax is treated as unlimited.

See [12 CFR 1026.19(e)(3)](https://www.ecfr.gov/current/title-12/chapter-X/part-1026/section-1026.19) and the [official interpretations](https://www.ecfr.gov/current/title-12/chapter-X/part-1026/appendix-Supplement%20I%20to%20Part%201026), comments 19(e)(3)(i)-1, -5, -7; 19(e)(3)(ii)-1 to -6; and 19(e)(3)(iv)-1, -2.
