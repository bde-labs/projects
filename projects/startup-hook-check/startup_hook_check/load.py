import io
import os
import re
import zipfile
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple
from .report import DETAILS, Finding

LIMIT = 1048576
MEMBER = re.compile(r'(?:[^/]+\.data/(?:purelib|platlib)/)?[^/]+\.(?:pth|start)', re.IGNORECASE)


@dataclass
class Snapshot:
    files: List[Tuple[str, str, bytes]]
    notes: List[Finding]
    wheel_prefix: Optional[str] = None


def kind_for(name: str) -> str:
    return 'start' if name.lower().endswith('.start') else 'pth'


def add_data(snapshot: Snapshot, path: str, data: bytes) -> None:
    if len(data) > LIMIT:
        snapshot.notes.append(Finding(path, 0, 'too-large', DETAILS['too-large']))
    else:
        snapshot.files.append((path, kind_for(path), data))


def load_wheel(name: str, data: bytes) -> Snapshot:
    snapshot = Snapshot([], [], name + '!')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for info in archive.infolist():
            if not info.is_dir() and MEMBER.fullmatch(info.filename):
                with archive.open(info) as stream:
                    add_data(snapshot, name + '!' + info.filename, stream.read(LIMIT + 1))
    return snapshot


def load_folder(root: str, is_symlink: Callable[[str], bool] = os.path.islink) -> Snapshot:
    snapshot = Snapshot([], [])

    def scan_files(folder: str, relative: str) -> None:
        with os.scandir(folder) as entries:
            for entry in entries:
                if not entry.name.lower().endswith(('.pth', '.start')):
                    continue
                display = relative + entry.name
                if is_symlink(entry.path):
                    snapshot.notes.append(Finding(display, 0, 'symlink', DETAILS['symlink']))
                elif entry.is_file(follow_symlinks=False):
                    with open(entry.path, 'rb') as stream:
                        add_data(snapshot, display, stream.read(LIMIT + 1))

    def folder_link(path: str, display: str) -> bool:
        if is_symlink(path):
            snapshot.notes.append(Finding(display, 0, 'symlink', 'folder is a symlink; not read'))
            return True
        return False

    scan_files(root, '')
    with os.scandir(root) as entries:
        for entry in entries:
            if not entry.name.lower().endswith('.data'):
                continue
            if folder_link(entry.path, entry.name):
                continue
            if not entry.is_dir(follow_symlinks=False):
                continue
            with os.scandir(entry.path) as children:
                for child in children:
                    if child.name.lower() not in ('purelib', 'platlib'):
                        continue
                    display = entry.name + '/' + child.name
                    if folder_link(child.path, display):
                        continue
                    if child.is_dir(follow_symlinks=False):
                        scan_files(child.path, display + '/')
    return snapshot
