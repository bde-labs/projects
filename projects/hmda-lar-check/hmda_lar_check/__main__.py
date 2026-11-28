import sys
from hmda_lar_check.cli import main

sys.exit(main(sys.argv[1:], sys.stdout, sys.stderr))
