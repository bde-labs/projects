import os
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


@dataclass
class Snapshot:
    files: Dict[str, bytes]
    symlinks: List[str]
    symlink_folders: List[str] = field(default_factory=list)


def select_scanned(paths: List[str]) -> List[Tuple[str, str]]:
    selected = []  # type: List[Tuple[str, str]]
    for path in paths:
        name = path.rsplit('/', 1)[-1]
        if path in ('.mcp.json', '.cursor/mcp.json'):
            selected.append((path, 'mcp'))
        elif (('/' not in path and name.lower() == 'readme.md') or
              name in ('AGENTS.md', 'CLAUDE.md') or path in ('.cursorrules', '.cursor/rules') or
              path.startswith('.cursor/rules/')):
            selected.append((path, 'text'))
    return sorted(selected)


def load_snapshot(root: str) -> Snapshot:
    files = {}  # type: Dict[str, bytes]
    symlinks = []  # type: List[str]
    symlink_folders = []  # type: List[str]

    def onerror(error: OSError) -> None:
        raise error

    for directory, folders, names in os.walk(root, followlinks=False, onerror=onerror):
        if '.git' in folders:
            folders.remove('.git')
        for folder in list(folders):
            full = os.path.join(directory, folder)
            path = os.path.relpath(full, root).replace(os.sep, '/')
            if os.path.islink(full):
                folders.remove(folder)
                if path in ('.cursor', '.cursor/rules'):
                    symlinks.append(path)
                    symlink_folders.append(path)
                elif select_scanned([path]):
                    symlinks.append(path)
        paths = [os.path.relpath(os.path.join(directory, name), root).replace(os.sep, '/') for name in names]
        for path, _ in select_scanned(paths):
            full = os.path.join(root, *path.split('/'))
            if os.path.islink(full):
                symlinks.append(path)
            else:
                with open(full, 'rb') as source:
                    files[path] = source.read()
    return Snapshot(files, symlinks, symlink_folders)
