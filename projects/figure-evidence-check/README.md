# Figure evidence check

This offline Python 3 tool checks extracted figure answers against supplied page text. It uses only the standard library and makes no network or AI calls. The examples are synthetic.

Run from this directory:

```sh
python3 -B -m figure_evidence_check.cli samples/passing-pages.json samples/passing-answers.json
bash check
```

The first JSON file maps page numbers as strings to page text. The second is a list of answers. Each answer contains `value`, `scale`, `page`, `quote`, `units_quote`, and `column_quote`. The scale is thousands, millions, or billions. Either quote for units or column may be null. An answer can instead be `"not_found"`, `{"status":"not_found"}`, or `{"not_found":true}`.

The tool checks each answer in order: parse, page shown, verbatim quote with whitespace collapsed, exact value in the quote, units, and column evidence. It reports the first failure or ambiguity, or `pass`. Missing units on a page yields `ambiguous:units_unstated`; a quote with multiple numbers and no column evidence yields `ambiguous:column`. Other failures identify their check. The final line counts each verdict. Exit code 0 means all pass, 1 means at least one failure or ambiguity, and 2 means invalid input or usage.

## Limits

These are deterministic quote, units, and column checks only. The tool does not resolve column layout geometry, read PDFs or XBRL, or give financial advice. A column quote appearing on the page does not prove that it identifies the selected number.

Parenthesized numbers are negative, even immediately after text. A leading plus or minus is a sign only at the start of a quote or after whitespace, `(`, `[`, `:`, or `=`. When a sign follows another character, its digits are not extracted. The same token rules determine the number count for the column check.
