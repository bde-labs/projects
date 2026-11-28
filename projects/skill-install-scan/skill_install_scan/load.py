import os
from typing import Callable, List, NamedTuple, Optional, Tuple
from .report import Finding


class Snapshot(NamedTuple):
    files: List[Tuple[str, str, str]]
    notes: List[Finding]


class SkillFolderError(Exception):
    pass


def is_installer_name(name: str) -> bool:
    return name in ('install.sh', 'setup.sh') or (name.startswith('install-') and name.endswith('.sh') and len(name) > len('install-.sh'))


def load_skill(root: str, is_symlink: Callable[[str], bool] = os.path.islink, read_bytes: Optional[Callable[[str], bytes]] = None) -> Snapshot:
    skill = os.path.join(root, 'SKILL.md')
    if is_symlink(skill) or not os.path.isfile(skill):
        raise SkillFolderError('no SKILL.md in {}'.format(root))
    files = []  # type: List[Tuple[str, str, str]]
    notes = []  # type: List[Finding]

    def read(path: str, display: str, kind: str) -> None:
        if read_bytes is None:
            with open(path, 'rb') as stream:
                data = stream.read(1048577)
        else:
            data = read_bytes(path)
        if len(data) > 1048576:
            notes.append(Finding(display, 0, 'not-scanned', 'too-large'))
            return
        if data.startswith(b'\xef\xbb\xbf'):
            data = data[3:]
        try:
            text = data.decode('utf-8')
        except UnicodeDecodeError:
            notes.append(Finding(display, 0, 'not-scanned', 'not-utf8'))
            return
        files.append((display, kind, text))

    def walk(directory: str, prefix: str) -> None:
        with os.scandir(directory) as entries:
            for entry in entries:
                display = prefix + entry.name
                if is_symlink(entry.path):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    walk(entry.path, display + '/')
                elif entry.is_file(follow_symlinks=False):
                    if not prefix and entry.name == 'SKILL.md':
                        read(entry.path, display, 'skill-md')
                    elif is_installer_name(entry.name):
                        read(entry.path, display, 'installer')
    walk(root, '')
    return Snapshot(files, notes)
