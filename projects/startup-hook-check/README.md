# Startup hook check

This offline tool reports Python start-up code and lines it cannot classify. It is not a malware scanner. It never installs, imports, unpacks, or runs anything it scans.

From this directory, run `python3 -B -m startup_hook_check.cli samples/hook`. Pass a wheel file, an unpacked wheel folder, or a site-packages folder. Use `python3 -B -m startup_hook_check.cli --allow samples/allow.txt samples/hook` to apply an allowlist. Exit status is 0 for no findings, 1 for findings, and 2 for errors.

Allowlist entries contain the startup file's base name, one space, and the lowercase SHA-256 of the exact UTF-8 line. They apply only to import and start entry lines. Line numbers use Python's `splitlines()`, including its handling of line separators beyond newline. Findings never print line content.

Run `bash check` to run the tests and sample checks.
