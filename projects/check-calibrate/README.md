# check-calibrate

Check a project's `check` script against known good and bad variants. From this folder, run:

```sh
python3 -m check_calibrate.cli fixtures/strong fixtures/controls/controls.json
```

The arguments are a target folder and a JSON manifest. Each control copies the target into a temporary folder, deletes the listed paths, applies the overlay, and runs `bash check`. For example:

```json
{
  "timeout_seconds": 60,
  "controls": [
    {"name": "unchanged", "expect": "fail"},
    {"name": "fixed", "expect": "pass", "overlay": "fixed", "delete": ["old-file"]}
  ]
}
```

`name` is unique and non-empty. `expect` is `pass` or `fail`. `overlay` is an optional directory relative to the manifest. `delete` is an optional list of paths relative to the target copy. `timeout_seconds` is an optional positive integer; `--timeout-seconds N` overrides it, and the default is 60 seconds. Paths must be relative and cannot contain `..`. Controls cannot touch `check`.

Each result reports the expected and actual outcome. Mismatches include up to the last 20 lines of output. The exit code is 0 if all controls match, 1 if any mismatch, and 2 for an input error. Timeouts are mismatches.

This tool is POSIX only and is not a security sandbox. The check must stay inside its own folder.
