# pain001-check

Run from this directory: `python3 -B -m pain001_check.cli FILE`. Use `-` for standard input. Exit 0 means no findings, 1 means findings, and 2 means an input or command-line error. Run the tests with `bash check`.

A clean result means the file is internally consistent, not that a bank will accept it. The EPC guidelines say total validation depends on pre-agreed customer-to-PSP conditions. This is not financial advice. Use synthetic data only: made-up names, no IBANs, banks or companies.

EPC132-08 is acknowledged; iso20022.org is the official source. No text or table is copied from the EPC document. The ISO external reason codes AM10 and AM18 are not cited. Non-EUR and non-SEPA use is not modeled. The IBAN checksum is left out on purpose. There is no XSD or network access; a DOCTYPE or entity declaration is refused.
