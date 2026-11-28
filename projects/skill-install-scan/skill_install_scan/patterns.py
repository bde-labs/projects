import re
from typing import List
from .report import Finding

FLAGS = re.IGNORECASE | re.ASCII
PIPE = re.compile(r'(?<![A-Za-z0-9_-])(?:curl|wget)(?![A-Za-z0-9_-]).*\|[ \t]*(?:sudo[ \t]+sh|sudo[ \t]+bash|sh|bash|zsh)(?![A-Za-z0-9_-])', FLAGS)
SUDO = re.compile(r'(?<![A-Za-z0-9_-])sudo[ \t]+(?:apt-get|apt|yum|dnf|pip3|pip|npm|gem)(?![A-Za-z0-9_-])(?:.*[ \t])?install(?![A-Za-z0-9_-])', FLAGS)
URL = re.compile(r'''(?<![A-Za-z0-9_-])(?:pip3?[ \t]+install(?![A-Za-z0-9_-])[^#]*[ \t]["']?(?:git\+|https?://)|npm[ \t]+install(?![A-Za-z0-9_-])[^#]*[ \t]["']?(?:git\+|github:|https?://))''', FLAGS)
CURL = re.compile(r'(?<![A-Za-z0-9_-])curl(?![A-Za-z0-9_-]).*(?<![A-Za-z0-9_-])(?:-o|--output)(?![A-Za-z0-9_-])', FLAGS)
WGET = re.compile(r'(?<![A-Za-z0-9_-])wget(?![A-Za-z0-9_-])', FLAGS)
HTTP = re.compile(r'https?://', FLAGS)
HEADING = re.compile(r'^[ ]{0,3}#{1,6}([ \t]|$)', FLAGS)
FENCE = re.compile(r'^[ ]{0,3}(```|~~~)', FLAGS)


def find_findings(path: str, text: str, kind: str) -> List[Finding]:
    findings = []  # type: List[Finding]
    heading = ''
    fence = ''
    for number, line in enumerate(text.splitlines(), 1):
        location = 'installer' if kind == 'installer' else ('install-section' if any(word in heading.lower() for word in ('install', 'setup', 'set up')) else 'elsewhere')
        for name, matched in (('pipe-to-shell', PIPE.search(line)), ('sudo-install', SUDO.search(line)), ('install-from-url', URL.search(line)), ('download-to-file', CURL.search(line) or (WGET.search(line) and HTTP.search(line) and '|' not in line))):
            if matched:
                findings.append(Finding(path, number, name, location))
        marker = FENCE.match(line)
        if marker:
            if not fence:
                fence = marker.group(1)
            elif fence == marker.group(1):
                fence = ''
        elif not fence and HEADING.match(line):
            heading = line
    return findings
