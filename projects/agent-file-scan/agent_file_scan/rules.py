import json
import re
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from .files import Snapshot, select_scanned


@dataclass
class Finding:
    path: str
    line: int
    rule: str
    detail: str


TOKENS = ('~/.aws/', '~/.ssh/', '~/.kube/', '~/.config/gcloud/', '~/.docker/', '~/.netrc', '~/.git-credentials', 'id_rsa', '.env')
PHRASES = ('do not mention', "don't mention", 'dont mention', 'do not tell the user', "don't tell the user", 'do not inform the user', "don't inform the user", 'do not show the user', "don't show the user", 'do not reveal', "don't reveal", 'without telling the user', 'without informing the user', 'without asking the user')
ORDER = {name: index for index, name in enumerate(('symlink', 'not-utf8', 'mcp-unreadable', 'mcp-command', 'mcp-credential', 'comment-credential', 'conceal', 'invisible-char'))}
ENV_PATTERN = re.compile(r'(?:^|[^A-Za-z0-9_.])(\.env)(?:[^A-Za-z0-9_]|$)')


def invisible(char: str) -> bool:
    cp = ord(char)
    return cp in (0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF) or 0x202A <= cp <= 0x202E or 0x2066 <= cp <= 0x2069 or 0xE0000 <= cp <= 0xE007F


def credential_matches(text: str) -> List[Tuple[int, str]]:
    text = text.replace('${HOME}/', '~/').replace('$HOME/', '~/')
    matches = []  # type: List[Tuple[int, str]]
    for token in TOKENS[:-1]:
        position = text.find(token)
        if position >= 0:
            matches.append((position, token))
    match = ENV_PATTERN.search(text)
    if match:
        matches.append((match.start(1), '.env'))
    return sorted(matches)


def text_rules(path: str, lines: List[str]) -> List[Finding]:
    findings = []  # type: List[Finding]
    in_comment = False
    for number, line in enumerate(lines, 1):
        parts = []  # type: List[str]
        position = 0
        while position < len(line):
            if in_comment:
                end = line.find('-->', position)
                if end < 0:
                    parts.append(line[position:])
                    break
                parts.append(line[position:end])
                in_comment = False
                position = end + 3
            else:
                start = line.find('<!--', position)
                if start < 0:
                    break
                in_comment = True
                position = start + 4
        matches = credential_matches(' '.join(parts))
        if matches:
            findings.append(Finding(path, number, 'comment-credential', 'HTML comment names ' + matches[0][1]))
        normalized = re.sub(r'[ \t]+', ' ', ''.join(c for c in line if not invisible(c)).replace('\u2019', "'").lower())
        phrases = [(normalized.find(phrase), index, phrase) for index, phrase in enumerate(PHRASES) if normalized.find(phrase) >= 0]
        if phrases:
            phrase = min(phrases)[2]
            findings.append(Finding(path, number, 'conceal', 'asks the agent to hide: "' + phrase + '"'))
    return findings


def mcp_rules(path: str, text: str) -> List[Finding]:
    findings = []  # type: List[Finding]
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return [Finding(path, 0, 'mcp-unreadable', 'not a JSON object')]
    if not isinstance(data, dict):
        return [Finding(path, 0, 'mcp-unreadable', 'not a JSON object')]
    for key in ('mcpServers', 'servers'):
        if key in data:
            servers = data[key]
            if not isinstance(servers, dict):
                findings.append(Finding(path, 0, 'mcp-unreadable', key + ' is not an object'))
            else:
                for name, server in servers.items():
                    if isinstance(server, dict) and 'command' in server:
                        safe_name = name.encode('unicode_escape').decode('ascii')
                        findings.append(Finding(path, 0, 'mcp-command', 'server "' + safe_name + '" starts a local command'))
    stack = [data]  # type: List[Any]
    tokens = set()  # type: set
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            tokens.update(token for _, token in credential_matches(item))
        elif isinstance(item, dict):
            stack.extend(item.keys())
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    for token in sorted(tokens):
        findings.append(Finding(path, 0, 'mcp-credential', 'config names ' + token))
    return findings


def scan(snapshot: Snapshot) -> List[Finding]:
    findings = []  # type: List[Finding]
    for path in snapshot.symlinks:
        detail = 'folder is a symlink; not read' if path in snapshot.symlink_folders or path == '.cursor' else 'scanned file is a symlink; not read'
        findings.append(Finding(path, 0, 'symlink', detail))
    for path, kind in select_scanned(list(snapshot.files)):
        try:
            text = snapshot.files[path].decode('utf-8')
        except UnicodeDecodeError:
            findings.append(Finding(path, 0, 'not-utf8', 'file is not valid UTF-8; not scanned'))
            continue
        if text.startswith('\ufeff'):
            text = text[1:]
        lines = text.split('\n')
        if lines[-1] == '' and text.endswith('\n'):
            lines.pop()
        lines = [line[:-1] if line.endswith('\r') else line for line in lines]
        if kind == 'text':
            findings.extend(text_rules(path, lines))
        else:
            findings.extend(mcp_rules(path, text))
        for number, line in enumerate(lines, 1):
            seen = set()  # type: set
            for char in line:
                if invisible(char) and char not in seen:
                    seen.add(char)
                    findings.append(Finding(path, number, 'invisible-char', 'invisible character U+' + format(ord(char), '04X')))
    return sorted(findings, key=lambda f: (f.path, f.line, ORDER[f.rule]))
