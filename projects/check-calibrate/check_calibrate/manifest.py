import json
import os
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


class ManifestError(Exception):
    pass


@dataclass(frozen=True)
class Control:
    name: str
    expect: str
    overlay: Optional[Path]
    delete: List[Path]


@dataclass(frozen=True)
class Manifest:
    controls: List[Control]
    timeout_seconds: int


def relative_path(value: object) -> Path:
    if not isinstance(value, str) or not value or value == '.':
        raise ManifestError('path must be a non-empty relative path')
    parts = value.split('/')
    if value.startswith('/') or '..' in parts:
        raise ManifestError('invalid relative path: ' + value)
    path = Path(value)
    if not path.parts:
        raise ManifestError('path must be a non-empty relative path')
    return path


def timeout_value(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ManifestError('timeout must be a positive integer')
    return value


def load(target: Path, manifest_path: Path, override: Optional[int]) -> Manifest:
    try:
        target = target.resolve(strict=True)
        if not target.is_dir() or not (target / 'check').is_file():
            raise ManifestError('target must contain a check file')
        temp_parent = Path(tempfile.gettempdir()).resolve()
        if temp_parent == target or target in temp_parent.parents:
            raise ManifestError('temporary directory is inside target')
        checkout = Path(__file__).resolve().parents[3]
        if temp_parent == checkout or checkout in temp_parent.parents:
            raise ManifestError('temporary directory is inside checkout')
        with manifest_path.open(encoding='utf-8') as stream:
            data = json.load(stream)
        if not isinstance(data, dict) or set(data) - {'controls', 'timeout_seconds'}:
            raise ManifestError('invalid manifest keys')
        manifest_timeout = timeout_value(data.get('timeout_seconds', 60))
        timeout = timeout_value(override) if override is not None else manifest_timeout
        entries = data.get('controls')
        if not isinstance(entries, list) or not entries:
            raise ManifestError('controls must be a non-empty list')
        controls = []
        names = set()
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) - {'name', 'expect', 'overlay', 'delete'}:
                raise ManifestError('invalid control keys')
            name = entry.get('name')
            if not isinstance(name, str) or not name.strip() or name in names:
                raise ManifestError('control names must be unique and non-empty')
            names.add(name)
            expect = entry.get('expect')
            if expect not in ('pass', 'fail'):
                raise ManifestError('invalid expectation')
            overlay = None
            if 'overlay' in entry:
                overlay = manifest_path.parent / relative_path(entry['overlay'])
                if not overlay.is_dir() or overlay.is_symlink():
                    raise ManifestError('overlay must be a directory')
                for root, dirs, files in os.walk(overlay, followlinks=False):
                    for item in dirs + files:
                        path = Path(root) / item
                        mode = path.lstat().st_mode
                        if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                            raise ManifestError('overlay contains a non-regular entry')
                        if path.relative_to(overlay) == Path('check'):
                            raise ManifestError('overlay cannot touch check')
            deletes = entry.get('delete', [])
            if not isinstance(deletes, list):
                raise ManifestError('delete must be a list')
            paths = []
            for item in deletes:
                path = relative_path(item)
                if path.parts[0] == 'check':
                    raise ManifestError('delete cannot touch check')
                full = target / path
                if not os.path.lexists(full):
                    raise ManifestError('delete target does not exist')
                # Do not traverse a target symlink outside the copied tree.
                if any((target.joinpath(*path.parts[:i])).is_symlink() for i in range(1, len(path.parts))):
                    raise ManifestError('delete cannot traverse symlinks')
                paths.append(path)
            controls.append(Control(name, expect, overlay, paths))
        return Manifest(controls, timeout)
    except ManifestError:
        raise
    except (OSError, ValueError, TypeError) as exc:
        raise ManifestError(str(exc)) from exc
