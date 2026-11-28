# HMDA LAR format pre-check

Use invented data only. This offline tool is a format pre-check only; the official HMDA Platform remains the authority. It targets the 2026 FIG only. Every other FIG edit is out of scope. See the [2026 FIG](https://ffiec.cfpb.gov/documentation/fig/2026/overview) and [Regulation C Appendix C](https://www.ecfr.gov/current/title-12/chapter-X/part-1003/appendix-Appendix%20C%20to%20Part%201003).

From this directory, run `python3 -B -m hmda_lar_check [--strict-lei] FILE`. Exit 0 means no failures (warnings allowed unless strict); 1 means failures or strict LEI warnings; 2 means an input or command error.

The rule assigned to each edit ID and the de-duplication of LEI-CHECKDIGIT are this tool's own choices: S300 checks record identifiers; field-count checks row length; S304 checks entry count; V600 checks LEI form; S301 checks LEI agreement; LEI-CHECKDIGIT checks the LEI digit once for matching LEIs; V608 checks identifier form and ULI digit; V609 checks reserved NULIs; S306 checks repeated originated ULIs; V610 checks application dates; V619 checks the calendar year and action dates.
