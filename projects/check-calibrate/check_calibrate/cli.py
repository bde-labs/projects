import argparse
import sys
from pathlib import Path
from typing import Optional, List

from .manifest import ManifestError, load
from .report import format_results
from .runner import run


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description='Test a project check against known controls.')
    parser.add_argument('target', type=Path)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--timeout-seconds', type=int)
    args = parser.parse_args(argv)
    try:
        manifest = load(args.target, args.manifest, args.timeout_seconds)
        results = run(args.target, manifest)
    except (ManifestError, OSError) as exc:
        print('error: {}'.format(exc), file=sys.stderr)
        return 2
    output, code = format_results(results)
    print(output)
    return code


if __name__ == '__main__':
    sys.exit(main())
