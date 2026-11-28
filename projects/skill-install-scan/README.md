# Skill install scan

Run from this directory with `python3 -B -m skill_install_scan TARGET`. The tool reads SKILL.md and installer scripts offline. It reports locations only, never line contents. This is a pattern scan, not a malware verdict. A `curl | bash` line can be a legitimate install step; the tool only reports it.

Matching is per line. Combined curl flags such as `-fsSLo` are missed. Heading classification uses a substring test, so `Uninstall` counts as an install heading. The four patterns follow the categories in the paper (arXiv:2611.30932), not its unpublished regexes. The paper reported 95.0% precision (192 of 202) for install-section findings and 48.2% for findings elsewhere. These figures are not guarantees for this tool.

The patterns omit `chmod 777`, `eval "$(curl ...)"`, and `export NAME_KEY=` because the paper found them "almost never genuine (0 of 93)" in `SKILL.md`.

Run tests and sample checks with `bash projects/skill-install-scan/check` from the repository root. Exit codes are 0 for no findings, 1 for findings including files not scanned, and 2 for errors.
